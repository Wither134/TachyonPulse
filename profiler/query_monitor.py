from collections import deque
from contextlib import contextmanager
from datetime import datetime, timezone
import math
import threading
import time
from typing import Iterator, Literal, Optional

from pydantic import BaseModel, Field

QuerySource = Literal["captured", "demo"]


class QueryRecord(BaseModel):
    """Single recorded database query execution."""

    timestamp: str
    query_type: str
    duration_ms: float
    is_slow: bool
    threshold_ms: float
    source: QuerySource = "captured"
    query_summary: Optional[str] = None


class QueryPerformanceSummary(BaseModel):
    """Aggregated database query performance statistics."""

    total_queries: int
    slow_queries: int
    average_duration_ms: Optional[float] = None
    max_duration_ms: Optional[float] = None


class QueryPerformanceResponse(BaseModel):
    """Response model for GET /query-performance."""

    timestamp: str
    monitoring_enabled: bool
    slow_query_threshold_ms: float
    max_history: int
    summary: QueryPerformanceSummary
    queries: list[QueryRecord] = Field(default_factory=list)
    note: str


class QueryPerformanceMonitor:
    """Lightweight, optional, thread-safe database query execution-time monitor."""

    def __init__(
        self,
        slow_query_threshold_ms: float = 500.0,
        max_history: int = 100,
        enabled: bool = True,
    ) -> None:
        if slow_query_threshold_ms <= 0 or not math.isfinite(slow_query_threshold_ms):
            raise ValueError("slow_query_threshold_ms must be a finite number > 0")
        if max_history < 1:
            raise ValueError("max_history must be >= 1")

        self._lock = threading.Lock()
        self._slow_query_threshold_ms = float(slow_query_threshold_ms)
        self._max_history = max_history
        self._enabled = enabled

        self._total_queries = 0
        self._slow_queries = 0
        self._total_duration_ms = 0.0
        self._max_duration_ms: Optional[float] = None
        self._history: deque[QueryRecord] = deque(maxlen=max_history)

    def record_query(
        self,
        duration_ms: float,
        query_type: str = "OTHER",
        query_summary: Optional[str] = None,
        source: QuerySource = "captured",
    ) -> Optional[QueryRecord]:
        """Record a measured database query execution duration in milliseconds."""
        if not self._enabled:
            return None

        if isinstance(duration_ms, bool) or not isinstance(duration_ms, (int, float)):
            raise ValueError("duration_ms must be a number")
        dur = float(duration_ms)
        if not math.isfinite(dur) or dur < 0:
            raise ValueError("duration_ms must be a finite non-negative number")

        cleaned_type = (query_type or "").strip().upper()
        if not cleaned_type:
            raise ValueError("query_type must not be empty")

        if source not in ("captured", "demo"):
            raise ValueError("source must be 'captured' or 'demo'")

        rounded_dur = round(dur, 3)
        now_iso = datetime.now(timezone.utc).isoformat()

        with self._lock:
            is_slow = rounded_dur >= self._slow_query_threshold_ms
            self._total_queries += 1
            if is_slow:
                self._slow_queries += 1
            self._total_duration_ms += rounded_dur
            if self._max_duration_ms is None or rounded_dur > self._max_duration_ms:
                self._max_duration_ms = rounded_dur

            record = QueryRecord(
                timestamp=now_iso,
                query_type=cleaned_type,
                duration_ms=rounded_dur,
                is_slow=is_slow,
                threshold_ms=self._slow_query_threshold_ms,
                source=source,
                query_summary=query_summary.strip() if query_summary else None,
            )
            self._history.appendleft(record)
            return record

    @contextmanager
    def track_query(
        self,
        query_type: str = "SELECT",
        query_summary: Optional[str] = None,
        source: QuerySource = "captured",
    ) -> Iterator[None]:
        """Lightweight context manager to time a database query when instrumentation is enabled."""
        if not self._enabled:
            yield
            return

        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self.record_query(
                duration_ms=elapsed_ms,
                query_type=query_type,
                query_summary=query_summary,
                source=source,
            )

    def get_performance(
        self,
        threshold_ms: Optional[float] = None,
        limit: Optional[int] = None,
    ) -> QueryPerformanceResponse:
        """Return bounded query history and aggregated performance statistics."""
        if threshold_ms is not None:
            if not math.isfinite(threshold_ms) or threshold_ms <= 0:
                raise ValueError("threshold_ms must be a finite number > 0")
        if limit is not None and limit < 1:
            raise ValueError("limit must be >= 1")

        with self._lock:
            active_threshold = (
                float(threshold_ms)
                if threshold_ms is not None
                else self._slow_query_threshold_ms
            )
            records = list(self._history)

            # Re-evaluate slow status against requested threshold if overridden.
            if threshold_ms is not None:
                records = [
                    r.model_copy(
                        update={
                            "is_slow": r.duration_ms >= active_threshold,
                            "threshold_ms": active_threshold,
                        }
                    )
                    for r in records
                ]
                slow_count = sum(1 for r in records if r.is_slow)
            else:
                slow_count = self._slow_queries

            if limit is not None:
                records = records[:limit]

            avg_ms = (
                round(self._total_duration_ms / self._total_queries, 3)
                if self._total_queries > 0
                else None
            )

            note = (
                f"Tracking {self._total_queries} recorded query execution(s)."
                if self._total_queries > 0
                else "No database queries have been captured yet. Attach query_monitor.track_query() or record_query() to instrument real queries."
            )

            return QueryPerformanceResponse(
                timestamp=datetime.now(timezone.utc).isoformat(),
                monitoring_enabled=self._enabled,
                slow_query_threshold_ms=active_threshold,
                max_history=self._max_history,
                summary=QueryPerformanceSummary(
                    total_queries=self._total_queries,
                    slow_queries=slow_count,
                    average_duration_ms=avg_ms,
                    max_duration_ms=self._max_duration_ms,
                ),
                queries=records,
                note=note,
            )

    def reset(self) -> None:
        """Reset recorded query history and counters (for tests)."""
        with self._lock:
            self._total_queries = 0
            self._slow_queries = 0
            self._total_duration_ms = 0.0
            self._max_duration_ms = None
            self._history.clear()


query_monitor = QueryPerformanceMonitor()

