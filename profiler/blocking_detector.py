import asyncio
from collections import deque
from datetime import datetime, timezone
import threading
import time
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

BlockingSeverity = Literal["normal", "warning", "critical"]
BlockingStatusLevel = Literal["unavailable", "normal", "warning", "critical"]


class BlockingThresholds(BaseModel):
    """Configurable thresholds for event-loop lag monitoring."""

    warning_ms: float = Field(default=50.0, gt=0)
    critical_ms: float = Field(default=200.0, gt=0)
    sample_interval_ms: float = Field(default=100.0, gt=0)

    @model_validator(mode="after")
    def validate_order(self) -> "BlockingThresholds":
        if self.critical_ms <= self.warning_ms:
            raise ValueError("critical_ms must be greater than warning_ms")
        return self


class BlockingIncident(BaseModel):
    """Recorded event-loop stall incident."""

    timestamp: str
    observed_lag_ms: float
    threshold_exceeded_ms: float
    severity: Literal["warning", "critical"]
    attribution_note: str


class BlockingStatusResponse(BaseModel):
    """Response model for GET /blocking/status."""

    timestamp: str
    monitoring_active: bool
    status: BlockingStatusLevel
    latest_lag_ms: Optional[float] = None
    max_observed_lag_ms: Optional[float] = None
    last_sample_timestamp: Optional[str] = None
    total_samples: int
    incident_count: int
    warning_count: int
    critical_count: int
    thresholds: BlockingThresholds
    latest_incident: Optional[BlockingIncident] = None
    note: str


class BlockingHistoryResponse(BaseModel):
    """Response model for GET /blocking/history."""

    timestamp: str
    max_history: int
    total_incidents: int
    returned_records: int
    incidents: list[BlockingIncident] = Field(default_factory=list)


class EventLoopBlockingDetector:
    """Lightweight, bounded event-loop lag monitor."""

    def __init__(
        self,
        thresholds: Optional[BlockingThresholds] = None,
        max_history: int = 50,
    ) -> None:
        if max_history < 1:
            raise ValueError("max_history must be >= 1")

        self._lock = threading.Lock()
        self._thresholds = thresholds or BlockingThresholds()
        self._max_history = max_history

        self._monitoring_active = False
        self._task: Optional[asyncio.Task] = None

        self._latest_lag_ms: Optional[float] = None
        self._max_observed_lag_ms: Optional[float] = None
        self._last_sample_timestamp: Optional[str] = None

        self._total_samples = 0
        self._incident_count = 0
        self._warning_count = 0
        self._critical_count = 0
        self._incidents: deque[BlockingIncident] = deque(maxlen=max_history)

    def set_thresholds(self, thresholds: BlockingThresholds) -> None:
        with self._lock:
            self._thresholds = thresholds

    def record_lag(
        self,
        lag_ms: Optional[float],
        stack_evidence: Optional[str] = None,
    ) -> Optional[BlockingIncident]:
        """Record a measured event-loop lag sample in milliseconds."""
        if lag_ms is None:
            return None

        now_iso = datetime.now(timezone.utc).isoformat()
        rounded_lag = round(max(0.0, float(lag_ms)), 3)

        with self._lock:
            self._total_samples += 1
            self._latest_lag_ms = rounded_lag
            self._last_sample_timestamp = now_iso

            if self._max_observed_lag_ms is None or rounded_lag > self._max_observed_lag_ms:
                self._max_observed_lag_ms = rounded_lag

            t = self._thresholds
            severity: Optional[Literal["warning", "critical"]] = None
            exceeded: Optional[float] = None

            if rounded_lag >= t.critical_ms:
                severity = "critical"
                exceeded = t.critical_ms
                self._critical_count += 1
            elif rounded_lag >= t.warning_ms:
                severity = "warning"
                exceeded = t.warning_ms
                self._warning_count += 1

            if severity is None or exceeded is None:
                return None

            self._incident_count += 1
            attribution = (
                f"Stack evidence: {stack_evidence}"
                if stack_evidence
                else "Event-loop lag detected; exact blocking function cannot be identified without synchronous stack evidence."
            )

            incident = BlockingIncident(
                timestamp=now_iso,
                observed_lag_ms=rounded_lag,
                threshold_exceeded_ms=exceeded,
                severity=severity,
                attribution_note=attribution,
            )
            self._incidents.appendleft(incident)
            return incident

    def get_status(self) -> BlockingStatusResponse:
        """Return current event-loop lag status and incident counters."""
        with self._lock:
            t = self._thresholds
            if self._latest_lag_ms is None:
                status: BlockingStatusLevel = "unavailable"
                note = "No event-loop lag samples recorded yet."
            elif self._latest_lag_ms >= t.critical_ms:
                status = "critical"
                note = f"Latest event-loop lag ({self._latest_lag_ms} ms) exceeded critical threshold ({t.critical_ms} ms)."
            elif self._latest_lag_ms >= t.warning_ms:
                status = "warning"
                note = f"Latest event-loop lag ({self._latest_lag_ms} ms) exceeded warning threshold ({t.warning_ms} ms)."
            else:
                status = "normal"
                note = "Event-loop responsiveness is within configured thresholds."

            latest_incident = self._incidents[0] if self._incidents else None

            return BlockingStatusResponse(
                timestamp=datetime.now(timezone.utc).isoformat(),
                monitoring_active=self._monitoring_active,
                status=status,
                latest_lag_ms=self._latest_lag_ms,
                max_observed_lag_ms=self._max_observed_lag_ms,
                last_sample_timestamp=self._last_sample_timestamp,
                total_samples=self._total_samples,
                incident_count=self._incident_count,
                warning_count=self._warning_count,
                critical_count=self._critical_count,
                thresholds=t,
                latest_incident=latest_incident,
                note=note,
            )

    def get_history(self, limit: Optional[int] = None) -> BlockingHistoryResponse:
        """Return bounded recent blocking incident history."""
        with self._lock:
            items = list(self._incidents)
            if limit is not None and limit > 0:
                items = items[:limit]
            return BlockingHistoryResponse(
                timestamp=datetime.now(timezone.utc).isoformat(),
                max_history=self._max_history,
                total_incidents=self._incident_count,
                returned_records=len(items),
                incidents=items,
            )

    async def _monitor_loop(self) -> None:
        while True:
            with self._lock:
                interval_s = self._thresholds.sample_interval_ms / 1000.0
            expected = time.perf_counter() + interval_s
            await asyncio.sleep(interval_s)
            lag_ms = max(0.0, (time.perf_counter() - expected) * 1000.0)
            self.record_lag(lag_ms)

    def start(self, loop: Optional[asyncio.AbstractEventLoop] = None) -> asyncio.Task:
        """Start the lightweight background lag-monitoring task."""
        with self._lock:
            if self._task is not None and not self._task.done():
                self._monitoring_active = True
                return self._task

            target_loop = loop or asyncio.get_running_loop()
            self._monitoring_active = True
            self._task = target_loop.create_task(
                self._monitor_loop(),
                name="tachyonpulse-blocking-monitor",
            )
            return self._task

    async def stop(self) -> None:
        """Stop the background lag-monitoring task cleanly."""
        with self._lock:
            task = self._task
            self._task = None
            self._monitoring_active = False

        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    def reset(self) -> None:
        """Reset all tracked lag samples and incident history (for tests)."""
        with self._lock:
            self._latest_lag_ms = None
            self._max_observed_lag_ms = None
            self._last_sample_timestamp = None
            self._total_samples = 0
            self._incident_count = 0
            self._warning_count = 0
            self._critical_count = 0
            self._incidents.clear()


blocking_detector = EventLoopBlockingDetector()

