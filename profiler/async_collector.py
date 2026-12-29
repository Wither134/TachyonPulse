import asyncio
import linecache
import time
from collections import deque
from datetime import datetime, timezone

_FRAMEWORK_MARKERS = (
    "uvicorn",
    "starlette",
    "anyio",
    "fastapi",
    "\\asyncio\\",
    "/asyncio/",
)


def _classify_task(coroutine) -> str:
    """Distinguish application tasks from framework/internal event-loop tasks."""
    code = getattr(coroutine, "cr_code", None)
    filename = (code.co_filename if code else "").lower()
    qualname = getattr(coroutine, "__qualname__", type(coroutine).__name__).lower()

    for marker in _FRAMEWORK_MARKERS:
        if marker in filename or marker in qualname:
            return "framework"
    return "application"


class _TaskLifecycleRegistry:
    """Tracks asyncio task creation, completion, cancellation, and duration."""

    def __init__(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop
        self.created_total = 0
        self.completed_total = 0
        self.cancelled_total = 0

        self.app_created = 0
        self.app_completed = 0
        self.app_cancelled = 0

        self.fw_created = 0
        self.fw_completed = 0
        self.fw_cancelled = 0

        self.active_start_times: dict[int, float] = {}
        self.active_created_at: dict[int, str] = {}
        self.active_categories: dict[int, str] = {}
        self.recent_finished: deque[dict] = deque(maxlen=40)

    def wrap_factory(self, prev_factory):
        def factory(loop, coro, **kwargs):
            if prev_factory is not None:
                task = prev_factory(loop, coro, **kwargs)
            else:
                task = asyncio.Task(coro, loop=loop, **kwargs)

            task_id = id(task)
            category = _classify_task(coro)
            start_perf = time.perf_counter()

            self.created_total += 1
            if category == "application":
                self.app_created += 1
            else:
                self.fw_created += 1

            self.active_start_times[task_id] = start_perf
            self.active_created_at[task_id] = datetime.now(timezone.utc).isoformat()
            self.active_categories[task_id] = category

            finalized = False

            def on_done(done_task: asyncio.Task):
                nonlocal finalized
                if finalized:
                    return
                finalized = True

                duration_ms = round((time.perf_counter() - start_perf) * 1000, 3)
                self.active_start_times.pop(task_id, None)
                self.active_created_at.pop(task_id, None)
                self.active_categories.pop(task_id, None)

                was_cancelled = done_task.cancelled()
                if was_cancelled:
                    self.cancelled_total += 1
                    if category == "application":
                        self.app_cancelled += 1
                    else:
                        self.fw_cancelled += 1
                    status = "cancelled"
                else:
                    self.completed_total += 1
                    if category == "application":
                        self.app_completed += 1
                    else:
                        self.fw_completed += 1
                    status = "done"

                self.recent_finished.appendleft(
                    {
                        "task_id": task_id,
                        "task_name": done_task.get_name(),
                        "coroutine": getattr(
                            done_task.get_coro(),
                            "__qualname__",
                            type(done_task.get_coro()).__name__,
                        ),
                        "category": category,
                        "status": status,
                        "duration_ms": duration_ms,
                        "finished_at": datetime.now(timezone.utc).isoformat(),
                    }
                )

            task.add_done_callback(on_done)
            return task

        return factory


_loop_registries: dict[int, _TaskLifecycleRegistry] = {}


def install_task_lifecycle_tracker(
    loop: asyncio.AbstractEventLoop | None = None,
) -> _TaskLifecycleRegistry:
    """Install the lifecycle task factory on the target event loop if not already active."""
    target_loop = loop or asyncio.get_running_loop()
    loop_id = id(target_loop)

    if loop_id in _loop_registries:
        return _loop_registries[loop_id]

    registry = _TaskLifecycleRegistry(target_loop)
    prev_factory = target_loop.get_task_factory()
    target_loop.set_task_factory(registry.wrap_factory(prev_factory))
    _loop_registries[loop_id] = registry
    return registry


def get_task_lifecycle_registry(
    loop: asyncio.AbstractEventLoop | None = None,
) -> _TaskLifecycleRegistry | None:
    """Return the lifecycle registry for the given or current running loop, if installed."""
    target_loop = loop or asyncio.get_running_loop()
    return _loop_registries.get(id(target_loop))


def collect_async_tasks(include_stack=True, max_frames=None):
    """Collect active asyncio tasks on the monitored event loop and lifecycle statistics."""

    if max_frames is not None and max_frames < 1:
        raise ValueError("max_frames must be greater than 0")

    start_perf = time.perf_counter()
    loop = asyncio.get_running_loop()
    registry = get_task_lifecycle_registry(loop)
    tasks = asyncio.all_tasks(loop)

    results = []
    active_app = 0
    active_fw = 0

    for task in tasks:
        task_id = id(task)
        coroutine = task.get_coro()
        coroutine_name = getattr(
            coroutine,
            "__qualname__",
            type(coroutine).__name__,
        )

        category = (
            registry.active_categories.get(task_id)
            if registry is not None
            else None
        ) or _classify_task(coroutine)

        if category == "application":
            active_app += 1
        else:
            active_fw += 1

        elapsed_ms = None
        created_at = None
        if registry is not None and task_id in registry.active_start_times:
            elapsed_ms = round(
                (time.perf_counter() - registry.active_start_times[task_id]) * 1000,
                3,
            )
            created_at = registry.active_created_at.get(task_id)

        frames = task.get_stack(limit=max_frames)
        stack_frames = [
            {
                "file": frame.f_code.co_filename,
                "line": frame.f_lineno,
                "function": frame.f_code.co_name,
                "code": linecache.getline(
                    frame.f_code.co_filename,
                    frame.f_lineno,
                ).strip(),
            }
            for frame in frames
        ]

        current_location = stack_frames[-1] if stack_frames else {}

        task_data = {
            "task_id": task_id,
            "task_name": task.get_name(),
            "coroutine": coroutine_name,
            "category": category,
            "status": "cancelled" if task.cancelled() else (
                "done" if task.done() else "pending"
            ),
            "created_at": created_at,
            "elapsed_ms": elapsed_ms,
            "stack_depth": len(stack_frames),
            "current_function": current_location.get("function"),
            "current_file": current_location.get("file"),
            "current_line": current_location.get("line"),
        }

        if include_stack:
            task_data["stack"] = stack_frames

        results.append(task_data)

    lifecycle_enabled = registry is not None
    collection_time_ms = round((time.perf_counter() - start_perf) * 1000, 3)

    summary = {
        "lifecycle_tracking_enabled": lifecycle_enabled,
        "total_tasks": len(results),
        "pending_tasks": sum(1 for task in results if task["status"] == "pending"),
        "completed_tasks": registry.completed_total if lifecycle_enabled else None,
        "cancelled_tasks": registry.cancelled_total if lifecycle_enabled else None,
        "application_active_tasks": active_app,
        "framework_active_tasks": active_fw,
        "total_stack_frames": sum(task["stack_depth"] for task in results),
    }

    lifecycle_payload = (
        {
            "tracking_enabled": True,
            "total_created": registry.created_total,
            "completed_tasks": registry.completed_total,
            "cancelled_tasks": registry.cancelled_total,
            "application": {
                "active": active_app,
                "created": registry.app_created,
                "completed": registry.app_completed,
                "cancelled": registry.app_cancelled,
            },
            "framework": {
                "active": active_fw,
                "created": registry.fw_created,
                "completed": registry.fw_completed,
                "cancelled": registry.fw_cancelled,
            },
            "recent_finished": list(registry.recent_finished),
        }
        if lifecycle_enabled
        else {
            "tracking_enabled": False,
            "total_created": None,
            "completed_tasks": None,
            "cancelled_tasks": None,
            "application": None,
            "framework": None,
            "recent_finished": [],
        }
    )

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "collection_time_ms": collection_time_ms,
        "summary": summary,
        "lifecycle": lifecycle_payload,
        "total_tasks": len(results),
        "tasks": results,
    }
