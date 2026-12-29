from datetime import datetime, timezone
import threading
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class HungTaskStackFrame(BaseModel):
    """Stack frame snapshot for an inspected asyncio task."""

    file: str
    line: int
    function: str
    code: str = ""


class HungTaskDetail(BaseModel):
    """Diagnostic details for a potentially stalled asyncio task."""

    task_id: int
    task_name: str
    coroutine: str
    category: Optional[str] = None
    status: str
    created_at: Optional[str] = None
    last_progress_at: Optional[str] = None
    age_seconds: Optional[float] = None
    stalled_seconds: Optional[float] = None
    classification: Literal["potentially_stalled"] = "potentially_stalled"
    reason: str
    stack_depth: int = 0
    current_function: Optional[str] = None
    current_file: Optional[str] = None
    current_line: Optional[int] = None
    stack: list[HungTaskStackFrame] = Field(default_factory=list)


class HungTasksResponse(BaseModel):
    """Response model for GET /hung-tasks."""

    detection_timestamp: str
    threshold_seconds: float
    active_task_count: int
    potentially_stalled_count: int
    tasks: list[HungTaskDetail] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class TaskProgressObserver:
    """Tracks observed stack-location changes across snapshots without fabricating progress."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        # task_id -> (signature, unchanged_since_iso, last_progress_iso)
        self._state: dict[int, tuple[tuple[Any, ...], str, Optional[str]]] = {}

    def observe(
        self,
        task_id: int,
        signature: tuple[Any, ...],
        now_iso: str,
    ) -> tuple[Optional[str], Optional[str]]:
        """Return (last_progress_iso, unchanged_since_iso) from observed stack snapshots."""
        with self._lock:
            prev = self._state.get(task_id)
            if prev is None:
                # First observation: no progress observed yet, record when this state was first seen.
                self._state[task_id] = (signature, now_iso, None)
                return None, now_iso

            prev_sig, unchanged_since_iso, prev_progress_iso = prev
            if signature != prev_sig:
                self._state[task_id] = (signature, now_iso, now_iso)
                return now_iso, now_iso

            return prev_progress_iso, unchanged_since_iso

    def prune(self, active_ids: set[int]) -> None:
        with self._lock:
            stale = [tid for tid in self._state if tid not in active_ids]
            for tid in stale:
                del self._state[tid]

    def reset(self) -> None:
        with self._lock:
            self._state.clear()


progress_observer = TaskProgressObserver()


def _parse_iso_seconds_since(iso_str: Optional[str], now_dt: datetime) -> Optional[float]:
    if not iso_str:
        return None
    try:
        parsed = datetime.fromisoformat(iso_str)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return max(0.0, (now_dt - parsed).total_seconds())
    except ValueError:
        return None


def detect_hung_tasks(
    async_tasks_payload: dict[str, Any],
    threshold_seconds: float = 30.0,
    observer: Optional[TaskProgressObserver] = progress_observer,
) -> HungTasksResponse:
    """Analyze active asyncio tasks to identify potentially stalled tasks."""
    if threshold_seconds <= 0:
        raise ValueError("threshold_seconds must be greater than 0")

    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat()

    raw_tasks = (async_tasks_payload or {}).get("tasks") or []
    active_tasks = [t for t in raw_tasks if t.get("status") == "pending"]

    if observer is not None:
        observer.prune({int(t["task_id"]) for t in active_tasks if t.get("task_id") is not None})

    warnings: list[str] = []
    missing_created_count = 0
    missing_progress_count = 0
    detected: list[HungTaskDetail] = []

    for task in active_tasks:
        task_id = int(task.get("task_id", 0))
        task_name = str(task.get("task_name") or "unnamed")
        coroutine = str(task.get("coroutine") or "unknown")
        status = str(task.get("status") or "pending")
        created_at = task.get("created_at")

        # Determine task age from elapsed_ms or created_at without fabricating timestamps.
        elapsed_ms = task.get("elapsed_ms")
        if elapsed_ms is not None:
            age_seconds: Optional[float] = round(max(0.0, float(elapsed_ms)) / 1000.0, 3)
        else:
            parsed_age = _parse_iso_seconds_since(created_at, now_dt)
            age_seconds = round(parsed_age, 3) if parsed_age is not None else None

        if age_seconds is None:
            missing_created_count += 1

        # Determine last observed progress timestamp if provided or observed across snapshots.
        last_progress_at = task.get("last_progress_at")
        unchanged_since = last_progress_at
        if last_progress_at is None and observer is not None:
            sig = (
                task.get("current_file"),
                task.get("current_line"),
                task.get("current_function"),
                task.get("stack_depth"),
            )
            last_progress_at, unchanged_since = observer.observe(task_id, sig, now_iso)

        if last_progress_at is None:
            missing_progress_count += 1

        # Do not label a task as hung based only on age or when timestamps are missing.
        if age_seconds is None or age_seconds <= threshold_seconds:
            continue

        if unchanged_since is None:
            # Progress/observation history is unavailable; avoid false positives from age alone.
            continue

        stalled_for = _parse_iso_seconds_since(unchanged_since, now_dt)
        if stalled_for is None:
            continue

        if stalled_for <= threshold_seconds:
            # Task is old, but recent progress was observed within the threshold.
            continue

        stalled_rounded = round(stalled_for, 3)
        raw_stack = task.get("stack") or []
        stack_frames = [HungTaskStackFrame(**frame) for frame in raw_stack]

        detected.append(
            HungTaskDetail(
                task_id=task_id,
                task_name=task_name,
                coroutine=coroutine,
                category=task.get("category"),
                status=status,
                created_at=created_at,
                last_progress_at=last_progress_at,
                age_seconds=age_seconds,
                stalled_seconds=stalled_rounded,
                classification="potentially_stalled",
                reason=(
                    f"Task remained pending for {age_seconds}s with no observed progress "
                    f"for {stalled_rounded}s (threshold: {threshold_seconds}s)."
                ),
                stack_depth=int(task.get("stack_depth") or len(stack_frames)),
                current_function=task.get("current_function"),
                current_file=task.get("current_file"),
                current_line=task.get("current_line"),
                stack=stack_frames,
            )
        )

    if missing_created_count > 0:
        warnings.append(
            f"{missing_created_count} active task(s) are missing creation timestamps "
            "(for example, tasks created before the lifecycle tracker was installed)."
        )

    if missing_progress_count > 0:
        warnings.append(
            f"{missing_progress_count} active task(s) do not yet have observed progress timestamps. "
            "Python asyncio.Task does not expose native yield/progress timestamps; TachyonPulse "
            "tracks stack-location changes across snapshots and avoids flagging tasks by age alone."
        )

    return HungTasksResponse(
        detection_timestamp=now_iso,
        threshold_seconds=threshold_seconds,
        active_task_count=len(active_tasks),
        potentially_stalled_count=len(detected),
        tasks=detected,
        warnings=warnings,
    )
