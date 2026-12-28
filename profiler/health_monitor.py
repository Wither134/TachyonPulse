from collections import deque
from datetime import datetime, timezone
import threading
from typing import Literal, Optional

from pydantic import BaseModel, Field

HealthStatus = Literal["HEALTHY", "DEGRADED", "UNHEALTHY"]
CollectorName = Literal["metrics", "threads", "async_tasks"]


class HealthThresholds(BaseModel):
    """Configurable thresholds for determining profiler self-health."""

    degraded_duration_ms: float = Field(default=100.0, gt=0)
    unhealthy_duration_ms: float = Field(default=500.0, gt=0)
    degraded_consecutive_failures: int = Field(default=1, ge=1)
    unhealthy_consecutive_failures: int = Field(default=3, ge=1)
    degraded_on_missing_metrics: bool = True


class CollectorDurations(BaseModel):
    """Most recent measured collection durations in milliseconds."""

    metrics: Optional[float] = None
    threads: Optional[float] = None
    async_tasks: Optional[float] = None


class FailureRecord(BaseModel):
    """Recorded profiler collection failure."""

    timestamp: str
    collector: CollectorName
    error: str


class HealthHistoryRecord(BaseModel):
    """Bounded historical record of a single profiler collection event."""

    timestamp: str
    collector: CollectorName
    success: bool
    duration_ms: float
    missing_fields: list[str] = Field(default_factory=list)
    error: Optional[str] = None
    status_after: HealthStatus


class ProfilerHealthResponse(BaseModel):
    """Response model for GET /profiler/health."""

    timestamp: str
    status: HealthStatus
    status_reasons: list[str] = Field(default_factory=list)
    last_success_timestamp: Optional[str] = None
    durations_ms: CollectorDurations
    total_collections: int
    total_failures: int
    consecutive_failures: int
    missing_metric_events: int
    last_missing_fields: list[str] = Field(default_factory=list)
    recent_failures: list[FailureRecord] = Field(default_factory=list)
    thresholds: HealthThresholds


class ProfilerHealthHistoryResponse(BaseModel):
    """Response model for GET /profiler/health/history."""

    timestamp: str
    max_history: int
    total_records: int
    records: list[HealthHistoryRecord] = Field(default_factory=list)


def check_missing_metrics(collector: CollectorName, payload: Optional[dict]) -> list[str]:
    """Inspect a collector payload for missing or None required fields."""
    if payload is None or not isinstance(payload, dict):
        return ["payload"]

    missing: list[str] = []

    if collector == "metrics":
        process = payload.get("process")
        system = payload.get("system")
        if not isinstance(process, dict):
            missing.append("process")
        else:
            for key in ("pid", "cpu_percent", "memory_mb", "thread_count"):
                if process.get(key) is None:
                    missing.append(f"process.{key}")
        if not isinstance(system, dict):
            missing.append("system")
        else:
            for key in ("cpu_percent", "memory_percent"):
                if system.get(key) is None:
                    missing.append(f"system.{key}")
    elif collector == "threads":
        for key in ("timestamp", "summary", "threads"):
            if payload.get(key) is None:
                missing.append(key)
    elif collector == "async_tasks":
        for key in ("timestamp", "summary", "tasks"):
            if payload.get(key) is None:
                missing.append(key)

    return missing


class ProfilerHealthMonitor:
    """Thread-safe tracker for TachyonPulse profiler health, timings, and failures."""

    def __init__(
        self,
        thresholds: Optional[HealthThresholds] = None,
        max_history: int = 50,
        max_failures: int = 20,
    ) -> None:
        if max_history < 1:
            raise ValueError("max_history must be >= 1")
        if max_failures < 1:
            raise ValueError("max_failures must be >= 1")

        self._lock = threading.Lock()
        self._thresholds = thresholds or HealthThresholds()
        self._max_history = max_history

        self._last_success_timestamp: Optional[str] = None
        self._durations: dict[CollectorName, Optional[float]] = {
            "metrics": None,
            "threads": None,
            "async_tasks": None,
        }
        self._total_collections = 0
        self._total_failures = 0
        self._consecutive_failures = 0
        self._missing_metric_events = 0
        self._last_missing_fields: list[str] = []

        self._recent_failures: deque[FailureRecord] = deque(maxlen=max_failures)
        self._history: deque[HealthHistoryRecord] = deque(maxlen=max_history)

    def _compute_status_locked(self) -> tuple[HealthStatus, list[str]]:
        reasons: list[str] = []
        status: HealthStatus = "HEALTHY"
        t = self._thresholds

        if self._consecutive_failures >= t.unhealthy_consecutive_failures:
            status = "UNHEALTHY"
            reasons.append(
                f"Consecutive collection failures ({self._consecutive_failures}) "
                f"reached unhealthy threshold ({t.unhealthy_consecutive_failures})."
            )
        elif self._consecutive_failures >= t.degraded_consecutive_failures:
            status = "DEGRADED"
            reasons.append(
                f"Consecutive collection failures ({self._consecutive_failures}) "
                f"reached degraded threshold ({t.degraded_consecutive_failures})."
            )

        for name, dur in self._durations.items():
            if dur is None:
                continue
            if dur >= t.unhealthy_duration_ms:
                status = "UNHEALTHY"
                reasons.append(
                    f"{name} collection duration ({dur} ms) >= unhealthy threshold ({t.unhealthy_duration_ms} ms)."
                )
            elif dur >= t.degraded_duration_ms:
                if status != "UNHEALTHY":
                    status = "DEGRADED"
                reasons.append(
                    f"{name} collection duration ({dur} ms) >= degraded threshold ({t.degraded_duration_ms} ms)."
                )

        if t.degraded_on_missing_metrics and self._last_missing_fields:
            if status == "HEALTHY":
                status = "DEGRADED"
            reasons.append(
                f"Missing or incomplete metric fields: {', '.join(self._last_missing_fields)}."
            )

        if not reasons:
            reasons.append("All profiler collectors operating within configured thresholds.")

        return status, reasons

    def record_collection(
        self,
        collector: CollectorName,
        duration_ms: float,
        payload: Optional[dict] = None,
        error: Optional[str] = None,
    ) -> HealthHistoryRecord:
        """Record a real profiler collection attempt (success or failure)."""
        now_iso = datetime.now(timezone.utc).isoformat()
        rounded_duration = round(max(0.0, float(duration_ms)), 3)

        with self._lock:
            self._total_collections += 1

            if error is not None:
                self._total_failures += 1
                self._consecutive_failures += 1
                self._durations[collector] = rounded_duration
                self._recent_failures.appendleft(
                    FailureRecord(
                        timestamp=now_iso,
                        collector=collector,
                        error=error,
                    )
                )
                missing_fields: list[str] = []
                success = False
            else:
                missing_fields = check_missing_metrics(collector, payload)
                self._durations[collector] = rounded_duration
                self._consecutive_failures = 0
                self._last_success_timestamp = now_iso
                if missing_fields:
                    self._missing_metric_events += 1
                    self._last_missing_fields = missing_fields
                else:
                    self._last_missing_fields = []
                success = True

            status, _ = self._compute_status_locked()
            record = HealthHistoryRecord(
                timestamp=now_iso,
                collector=collector,
                success=success,
                duration_ms=rounded_duration,
                missing_fields=missing_fields,
                error=error,
                status_after=status,
            )
            self._history.appendleft(record)
            return record

    def get_health(self) -> ProfilerHealthResponse:
        """Return the current profiler health status and diagnostics."""
        with self._lock:
            status, reasons = self._compute_status_locked()
            return ProfilerHealthResponse(
                timestamp=datetime.now(timezone.utc).isoformat(),
                status=status,
                status_reasons=reasons,
                last_success_timestamp=self._last_success_timestamp,
                durations_ms=CollectorDurations(
                    metrics=self._durations["metrics"],
                    threads=self._durations["threads"],
                    async_tasks=self._durations["async_tasks"],
                ),
                total_collections=self._total_collections,
                total_failures=self._total_failures,
                consecutive_failures=self._consecutive_failures,
                missing_metric_events=self._missing_metric_events,
                last_missing_fields=list(self._last_missing_fields),
                recent_failures=list(self._recent_failures),
                thresholds=self._thresholds,
            )

    def get_history(self, limit: Optional[int] = None) -> ProfilerHealthHistoryResponse:
        """Return bounded recent health history records."""
        with self._lock:
            records = list(self._history)
            if limit is not None and limit > 0:
                records = records[:limit]
            return ProfilerHealthHistoryResponse(
                timestamp=datetime.now(timezone.utc).isoformat(),
                max_history=self._max_history,
                total_records=len(records),
                records=records,
            )

    def reset(self) -> None:
        """Reset all tracked health state (intended for tests)."""
        with self._lock:
            self._last_success_timestamp = None
            self._durations = {
                "metrics": None,
                "threads": None,
                "async_tasks": None,
            }
            self._total_collections = 0
            self._total_failures = 0
            self._consecutive_failures = 0
            self._missing_metric_events = 0
            self._last_missing_fields = []
            self._recent_failures.clear()
            self._history.clear()


health_monitor = ProfilerHealthMonitor()

