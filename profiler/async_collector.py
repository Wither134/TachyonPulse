
import asyncio
import linecache
from datetime import datetime, timezone


def collect_async_tasks(include_stack=True, max_frames=None):
    """Collect active asyncio tasks and their stack information."""

    if max_frames is not None and max_frames < 1:
        raise ValueError("max_frames must be greater than 0")

    tasks = asyncio.all_tasks()

    results = []

    for task in tasks:
        coroutine = task.get_coro()

        coroutine_name = getattr(
            coroutine,
            "__qualname__",
            type(coroutine).__name__
        )

        frames = task.get_stack(limit=max_frames)

        stack_frames = [
            {
                "file": frame.f_code.co_filename,
                "line": frame.f_lineno,
                "function": frame.f_code.co_name,
                "code": linecache.getline(
                    frame.f_code.co_filename,
                    frame.f_lineno
                ).strip(),
            }
            for frame in frames
        ]

        current_location = stack_frames[-1] if stack_frames else {}

        task_data = {
            "task_id": id(task),
            "task_name": task.get_name(),
            "coroutine": coroutine_name,
            "status": "cancelled" if task.cancelled() else (
                "done" if task.done() else "pending"
            ),
            "stack_depth": len(stack_frames),
            "current_function": current_location.get("function"),
            "current_file": current_location.get("file"),
            "current_line": current_location.get("line"),
        }

        if include_stack:
            task_data["stack"] = stack_frames

        results.append(task_data)

    summary = {
        "total_tasks": len(results),
        "pending_tasks": sum(
            1 for task in results if task["status"] == "pending"
        ),
        "completed_tasks": sum(
            1 for task in results if task["status"] == "done"
        ),
        "cancelled_tasks": sum(
            1 for task in results if task["status"] == "cancelled"
        ),
        "total_stack_frames": sum(
            task["stack_depth"] for task in results
        ),
    }

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "total_tasks": len(results),
        "tasks": results,
    }
