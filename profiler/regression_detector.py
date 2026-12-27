from datetime import datetime, timezone
import threading
from typing import Literal, Optional

from pydantic import BaseModel, Field


class MetricSnapshot(BaseModel):
    """Normalized runtime metric snapshot used for baseline comparison."""

    process_cpu_percent: Optional[float] = None
    process_memory_mb: Optional[float] = None
    thread_count: Optional[int] = None
    active_async_tasks: Optional[int] = None
    profiler_overhead_ms: Optional[float] = None


class RegressionThresholds(BaseModel):
    """Configurable percentage-increase thresholds for potential regression alerts."""

    process_cpu_percent: float = Field(default=20.0, gt=0)
    process_memory_mb: float = Field(default=15.0, gt=0)
    thread_count: float = Field(default=25.0, gt=0)
    active_async_tasks: float = Field(default=30.0, gt=0)
    profiler_overhead_ms: float = Field(default=20.0, gt=0)


class PotentialRegressionItem(BaseModel):
    """Details for a single metric that exceeded its configured threshold."""

    metric: str
    label: str
    unit: str
    baseline_value: float
    current_value: float
    percent_increase: float
    threshold_percent: float
    severity: Literal["low", "medium", "high"]
    message: str


class SkippedMetricItem(BaseModel):
    """Metric skipped during regression analysis due to missing or zero baseline."""

    metric: str
    label: str
    reason: Literal["missing_current", "missing_baseline", "zero_or_nonpositive_baseline"]


class BaselineRecord(BaseModel):
    """Stored baseline measurement and metadata."""

    captured_at: str
    sample_count: int = 1
    metrics: MetricSnapshot


class BaselineResponse(BaseModel):
    """Response model for baseline retrieval and capture."""

    baseline_available: bool
    baseline: Optional[BaselineRecord] = None
    message: str


class RegressionAnalysisResponse(BaseModel):
    """Response model for GET /regressions."""

    timestamp: str
    status: Literal["no_baseline", "insufficient_samples", "ok", "potential_regression"]
    severity: Literal["none", "low", "medium", "high"]
    baseline_available: bool
    sample_count: int
    current_metrics: Optional[MetricSnapshot] = None
    baseline_metrics: Optional[MetricSnapshot] = None
    baseline_captured_at: Optional[str] = None
    thresholds: RegressionThresholds
    potential_regressions: list[PotentialRegressionItem] = Field(default_factory=list)
    skipped_metrics: list[SkippedMetricItem] = Field(default_factory=list)
    summary: str


_METRIC_SPECS = (
    ("process_cpu_percent", "Process CPU Usage", "%"),
    ("process_memory_mb", "Process RSS Memory", "MB"),
    ("thread_count", "OS Process Thread Count", "threads"),
    ("active_async_tasks", "Active Async Tasks", "tasks"),
    ("profiler_overhead_ms", "Metric Collection Overhead", "ms"),
)


def extract_metric_snapshot(
    runtime_metrics: dict,
    async_tasks_data: Optional[dict] = None,
) -> MetricSnapshot:
    """Build a MetricSnapshot from existing sampler and async collector outputs."""
    process = (runtime_metrics or {}).get("process") or {}
    overhead = (runtime_metrics or {}).get("metric_collection_time_ms")
    if overhead is None:
        overhead = (runtime_metrics or {}).get("profiler_overhead_ms")

    active_tasks = None
    if async_tasks_data is not None:
        active_tasks = async_tasks_data.get("total_tasks")
        if active_tasks is None:
            active_tasks = (async_tasks_data.get("summary") or {}).get("total_tasks")

    return MetricSnapshot(
        process_cpu_percent=process.get("cpu_percent"),
        process_memory_mb=process.get("memory_mb"),
        thread_count=process.get("thread_count"),
        active_async_tasks=active_tasks,
        profiler_overhead_ms=overhead,
    )


def _classify_item_severity(
    percent_increase: float,
    threshold_percent: float,
) -> Literal["low", "medium", "high"]:
    ratio = percent_increase / threshold_percent
    if ratio >= 2.0 or percent_increase >= 100.0:
        return "high"
    if ratio >= 1.5:
        return "medium"
    return "low"


def _overall_severity(
    items: list[PotentialRegressionItem],
) -> Literal["none", "low", "medium", "high"]:
    if not items:
        return "none"
    if any(item.severity == "high" for item in items):
        return "high"
    if any(item.severity == "medium" for item in items) or len(items) >= 2:
        return "medium"
    return "low"


def analyze_regressions(
    current_metrics: Optional[MetricSnapshot],
    baseline: Optional[BaselineRecord],
    thresholds: Optional[RegressionThresholds] = None,
    sample_count: int = 1,
    min_samples: int = 1,
) -> RegressionAnalysisResponse:
    """Compare current runtime metrics against a baseline and report potential regressions."""
    active_thresholds = thresholds or RegressionThresholds()
    now_iso = datetime.now(timezone.utc).isoformat()

    if baseline is None:
        return RegressionAnalysisResponse(
            timestamp=now_iso,
            status="no_baseline",
            severity="none",
            baseline_available=False,
            sample_count=sample_count,
            current_metrics=current_metrics,
            baseline_metrics=None,
            baseline_captured_at=None,
            thresholds=active_thresholds,
            potential_regressions=[],
            skipped_metrics=[],
            summary=(
                "No baseline has been captured yet. Capture a baseline via "
                "POST /regressions/baseline before analyzing potential regressions."
            ),
        )

    if sample_count < min_samples or baseline.sample_count < min_samples:
        return RegressionAnalysisResponse(
            timestamp=now_iso,
            status="insufficient_samples",
            severity="none",
            baseline_available=True,
            sample_count=sample_count,
            current_metrics=current_metrics,
            baseline_metrics=baseline.metrics,
            baseline_captured_at=baseline.captured_at,
            thresholds=active_thresholds,
            potential_regressions=[],
            skipped_metrics=[],
            summary=(
                f"Insufficient samples to evaluate potential regressions "
                f"(current={sample_count}, baseline={baseline.sample_count}, required={min_samples})."
            ),
        )

    if current_metrics is None:
        return RegressionAnalysisResponse(
            timestamp=now_iso,
            status="insufficient_samples",
            severity="none",
            baseline_available=True,
            sample_count=0,
            current_metrics=None,
            baseline_metrics=baseline.metrics,
            baseline_captured_at=baseline.captured_at,
            thresholds=active_thresholds,
            potential_regressions=[],
            skipped_metrics=[],
            summary="Current runtime metrics are unavailable.",
        )

    potential_regressions: list[PotentialRegressionItem] = []
    skipped_metrics: list[SkippedMetricItem] = []

    for field_name, label, unit in _METRIC_SPECS:
        current_raw = getattr(current_metrics, field_name)
        baseline_raw = getattr(baseline.metrics, field_name)
        threshold_pct = getattr(active_thresholds, field_name)

        if current_raw is None:
            skipped_metrics.append(
                SkippedMetricItem(
                    metric=field_name,
                    label=label,
                    reason="missing_current",
                )
            )
            continue

        if baseline_raw is None:
            skipped_metrics.append(
                SkippedMetricItem(
                    metric=field_name,
                    label=label,
                    reason="missing_baseline",
                )
            )
            continue

        baseline_val = float(baseline_raw)
        current_val = float(current_raw)

        if baseline_val <= 0.0:
            skipped_metrics.append(
                SkippedMetricItem(
                    metric=field_name,
                    label=label,
                    reason="zero_or_nonpositive_baseline",
                )
            )
            continue

        percent_increase = round(((current_val - baseline_val) / baseline_val) * 100.0, 2)

        if percent_increase > threshold_pct:
            item_severity = _classify_item_severity(percent_increase, threshold_pct)
            potential_regressions.append(
                PotentialRegressionItem(
                    metric=field_name,
                    label=label,
                    unit=unit,
                    baseline_value=round(baseline_val, 3),
                    current_value=round(current_val, 3),
                    percent_increase=percent_increase,
                    threshold_percent=threshold_pct,
                    severity=item_severity,
                    message=(
                        f"Potential regression: {label} increased by {percent_increase}% "
                        f"({round(baseline_val, 3)} {unit} -> {round(current_val, 3)} {unit}, "
                        f"threshold +{threshold_pct}%)."
                    ),
                )
            )

    overall_sev = _overall_severity(potential_regressions)

    if potential_regressions:
        triggered_labels = ", ".join(item.label for item in potential_regressions)
        status: Literal["no_baseline", "insufficient_samples", "ok", "potential_regression"] = (
            "potential_regression"
        )
        summary = (
            f"Detected {len(potential_regressions)} potential regression(s) "
            f"[{overall_sev} severity]: {triggered_labels}."
        )
    else:
        status = "ok"
        summary = "No potential regressions detected against the captured baseline."

    return RegressionAnalysisResponse(
        timestamp=now_iso,
        status=status,
        severity=overall_sev,
        baseline_available=True,
        sample_count=sample_count,
        current_metrics=current_metrics,
        baseline_metrics=baseline.metrics,
        baseline_captured_at=baseline.captured_at,
        thresholds=active_thresholds,
        potential_regressions=potential_regressions,
        skipped_metrics=skipped_metrics,
        summary=summary,
    )


class BaselineStore:
    """Thread-safe in-memory store for the active runtime performance baseline."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._baseline: Optional[BaselineRecord] = None

    def set_baseline(self, metrics: MetricSnapshot, sample_count: int = 1) -> BaselineRecord:
        record = BaselineRecord(
            captured_at=datetime.now(timezone.utc).isoformat(),
            sample_count=sample_count,
            metrics=metrics,
        )
        with self._lock:
            self._baseline = record
        return record

    def get_baseline(self) -> Optional[BaselineRecord]:
        with self._lock:
            return self._baseline

    def clear(self) -> None:
        with self._lock:
            self._baseline = None


baseline_store = BaselineStore()

