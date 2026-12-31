from collections import deque
from datetime import datetime, timezone
import os
import platform
import threading
import time
from typing import Literal, Optional

import psutil
from pydantic import BaseModel, Field

SamplingStatus = Literal["initializing", "active", "unavailable"]


class HotspotThresholds(BaseModel):
    """Configurable thresholds for potential CPU hotspot detection."""

    thread_cpu_percent: float = Field(default=50.0, gt=0)
    process_cpu_percent: float = Field(default=80.0, gt=0)


class ThreadCpuInfo(BaseModel):
    """CPU usage details for an individual thread."""

    thread_id: int
    native_id: Optional[int] = None
    thread_name: str
    cpu_percent: Optional[float] = None
    cpu_time_seconds: Optional[float] = None
    is_potential_hotspot: bool = False
    classification: Optional[Literal["potential_hotspot"]] = None
    reason: Optional[str] = None


class HotspotHistoryRecord(BaseModel):
    """Bounded historical record of a CPU hotspot sampling pass."""

    timestamp: str
    sampling_status: SamplingStatus
    process_cpu_percent: Optional[float] = None
    per_thread_cpu_available: bool
    hotspot_count: int
    hotspots: list[ThreadCpuInfo] = Field(default_factory=list)
    process_hotspot: bool = False
    note: str


class HotspotAnalysisResponse(BaseModel):
    """Response model for GET /hotspots."""

    timestamp: str
    operating_system: str
    sampling_status: SamplingStatus
    per_thread_cpu_available: bool
    process_cpu_percent: Optional[float] = None
    process_hotspot: bool = False
    hotspot_count: int
    thresholds: HotspotThresholds
    hotspots: list[ThreadCpuInfo] = Field(default_factory=list)
    threads: list[ThreadCpuInfo] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    note: str


class HotspotHistoryResponse(BaseModel):
    """Response model for GET /hotspots/history."""

    timestamp: str
    max_history: int
    total_records: int
    records: list[HotspotHistoryRecord] = Field(default_factory=list)


class CpuHotspotDetector:
    """Thread-safe CPU hotspot detector comparing consecutive process and thread samples."""

    def __init__(
        self,
        thresholds: Optional[HotspotThresholds] = None,
        max_history: int = 50,
    ) -> None:
        if max_history < 1:
            raise ValueError("max_history must be >= 1")

        self._lock = threading.Lock()
        self._thresholds = thresholds or HotspotThresholds()
        self._max_history = max_history

        self._process = psutil.Process(os.getpid())
        self._prev_sample_perf: Optional[float] = None
        self._prev_thread_times: dict[int, float] = {}
        self._history: deque[HotspotHistoryRecord] = deque(maxlen=max_history)

    def _read_os_thread_times(self) -> Optional[dict[int, float]]:
        """Read cumulative user+system CPU time per OS thread ID, or None if unavailable."""
        try:
            raw_threads = self._process.threads()
            return {
                int(t.id): float(t.user_time) + float(t.system_time)
                for t in raw_threads
            }
        except (psutil.Error, NotImplementedError, AttributeError, OSError):
            return None

    def _read_process_cpu(self) -> Optional[float]:
        try:
            return float(self._process.cpu_percent(interval=None))
        except (psutil.Error, NotImplementedError, AttributeError, OSError):
            return None

    def sample(
        self,
        process_cpu_percent: Optional[float] = None,
        os_thread_times: Optional[dict[int, float]] = None,
        python_threads: Optional[list[dict]] = None,
        sample_perf: Optional[float] = None,
        thresholds: Optional[HotspotThresholds] = None,
        use_live_os_threads: bool = True,
    ) -> HotspotAnalysisResponse:
        """Collect a CPU sample and compare against the previous sample to detect potential hotspots."""
        now_iso = datetime.now(timezone.utc).isoformat()
        now_perf = sample_perf if sample_perf is not None else time.perf_counter()

        with self._lock:
            active_thresholds = thresholds or self._thresholds

            proc_cpu = (
                process_cpu_percent
                if process_cpu_percent is not None
                else self._read_process_cpu()
            )

            if os_thread_times is not None:
                current_os_times: Optional[dict[int, float]] = os_thread_times
            elif use_live_os_threads:
                current_os_times = self._read_os_thread_times()
            else:
                current_os_times = None

            # Map OS thread IDs to Python thread names/IDs without fabricating names.
            if python_threads is None:
                py_threads = [
                    {
                        "thread_id": t.ident,
                        "native_id": getattr(t, "native_id", None),
                        "thread_name": t.name,
                    }
                    for t in threading.enumerate()
                    if t.ident is not None
                ]
            else:
                py_threads = python_threads

            by_native: dict[int, dict] = {}
            for pt in py_threads:
                nid = pt.get("native_id")
                tid = pt.get("thread_id")
                if nid is not None:
                    by_native[int(nid)] = pt
                elif tid is not None:
                    by_native[int(tid)] = pt

            warnings: list[str] = []
            per_thread_available = current_os_times is not None

            if not per_thread_available:
                warnings.append(
                    "Per-thread OS CPU times are unavailable on this platform or process; "
                    "only process-level CPU is evaluated."
                )

            if proc_cpu is None:
                warnings.append("Process CPU measurement is unavailable.")

            # First sample: record baseline and avoid false positives from missing comparison.
            if self._prev_sample_perf is None:
                self._prev_sample_perf = now_perf
                if current_os_times is not None:
                    self._prev_thread_times = dict(current_os_times)
                else:
                    self._prev_thread_times = {}

                status: SamplingStatus = (
                    "unavailable"
                    if (proc_cpu is None and not per_thread_available)
                    else "initializing"
                )
                note = (
                    "First CPU sample captured as baseline; consecutive sample required "
                    "to compute per-thread CPU deltas."
                )

                thread_infos: list[ThreadCpuInfo] = []
                if current_os_times is not None:
                    for os_tid, total_s in current_os_times.items():
                        pt = by_native.get(os_tid)
                        thread_infos.append(
                            ThreadCpuInfo(
                                thread_id=int(pt["thread_id"]) if pt and pt.get("thread_id") is not None else os_tid,
                                native_id=os_tid,
                                thread_name=pt["thread_name"] if pt else f"OS-Thread-{os_tid}",
                                cpu_percent=None,
                                cpu_time_seconds=round(total_s, 4),
                            )
                        )

                record = HotspotHistoryRecord(
                    timestamp=now_iso,
                    sampling_status=status,
                    process_cpu_percent=proc_cpu,
                    per_thread_cpu_available=per_thread_available,
                    hotspot_count=0,
                    hotspots=[],
                    process_hotspot=False,
                    note=note,
                )
                self._history.appendleft(record)

                return HotspotAnalysisResponse(
                    timestamp=now_iso,
                    operating_system=platform.system(),
                    sampling_status=status,
                    per_thread_cpu_available=per_thread_available,
                    process_cpu_percent=proc_cpu,
                    process_hotspot=False,
                    hotspot_count=0,
                    thresholds=active_thresholds,
                    hotspots=[],
                    threads=thread_infos,
                    warnings=warnings,
                    note=note,
                )

            dt = now_perf - self._prev_sample_perf
            self._prev_sample_perf = now_perf

            thread_infos = []
            hotspots: list[ThreadCpuInfo] = []

            if current_os_times is not None:
                for os_tid, total_s in current_os_times.items():
                    pt = by_native.get(os_tid)
                    t_id = int(pt["thread_id"]) if pt and pt.get("thread_id") is not None else os_tid
                    t_name = pt["thread_name"] if pt else f"OS-Thread-{os_tid}"

                    prev_total = self._prev_thread_times.get(os_tid)
                    cpu_pct: Optional[float] = None
                    is_hotspot = False
                    classification: Optional[Literal["potential_hotspot"]] = None
                    reason: Optional[str] = None

                    if prev_total is not None and dt > 0:
                        delta_cpu = max(0.0, total_s - prev_total)
                        cpu_pct = round((delta_cpu / dt) * 100.0, 2)
                        if cpu_pct >= active_thresholds.thread_cpu_percent:
                            is_hotspot = True
                            classification = "potential_hotspot"
                            reason = (
                                f"Thread '{t_name}' (ID {t_id}) consumed {cpu_pct}% CPU "
                                f"(>= {active_thresholds.thread_cpu_percent}% threshold)."
                            )

                    info = ThreadCpuInfo(
                        thread_id=t_id,
                        native_id=os_tid,
                        thread_name=t_name,
                        cpu_percent=cpu_pct,
                        cpu_time_seconds=round(total_s, 4),
                        is_potential_hotspot=is_hotspot,
                        classification=classification,
                        reason=reason,
                    )
                    thread_infos.append(info)
                    if is_hotspot:
                        hotspots.append(info)

                # Replace previous map so disappeared threads are pruned cleanly.
                self._prev_thread_times = dict(current_os_times)
            else:
                self._prev_thread_times = {}

            thread_infos.sort(
                key=lambda item: (item.cpu_percent is not None, item.cpu_percent or 0.0),
                reverse=True,
            )

            process_hotspot = (
                proc_cpu is not None
                and proc_cpu >= active_thresholds.process_cpu_percent
            )

            if proc_cpu is None and not per_thread_available:
                status = "unavailable"
                note = "CPU measurements are unavailable."
            else:
                status = "active"
                if hotspots:
                    note = f"Detected {len(hotspots)} potential CPU hotspot thread(s)."
                elif process_hotspot:
                    note = (
                        f"Process CPU ({proc_cpu}%) exceeded threshold "
                        f"({active_thresholds.process_cpu_percent}%)."
                    )
                else:
                    note = "No potential CPU hotspots detected."

            record = HotspotHistoryRecord(
                timestamp=now_iso,
                sampling_status=status,
                process_cpu_percent=proc_cpu,
                per_thread_cpu_available=per_thread_available,
                hotspot_count=len(hotspots),
                hotspots=hotspots,
                process_hotspot=process_hotspot,
                note=note,
            )
            self._history.appendleft(record)

            return HotspotAnalysisResponse(
                timestamp=now_iso,
                operating_system=platform.system(),
                sampling_status=status,
                per_thread_cpu_available=per_thread_available,
                process_cpu_percent=proc_cpu,
                process_hotspot=process_hotspot,
                hotspot_count=len(hotspots),
                thresholds=active_thresholds,
                hotspots=hotspots,
                threads=thread_infos,
                warnings=warnings,
                note=note,
            )

    def get_history(self, limit: Optional[int] = None) -> HotspotHistoryResponse:
        """Return bounded recent CPU hotspot history."""
        with self._lock:
            records = list(self._history)
            if limit is not None and limit > 0:
                records = records[:limit]
            return HotspotHistoryResponse(
                timestamp=datetime.now(timezone.utc).isoformat(),
                max_history=self._max_history,
                total_records=len(records),
                records=records,
            )

    def reset(self) -> None:
        """Reset stored sample baseline and history (for tests)."""
        with self._lock:
            self._prev_sample_perf = None
            self._prev_thread_times.clear()
            self._history.clear()


hotspot_detector = CpuHotspotDetector()

