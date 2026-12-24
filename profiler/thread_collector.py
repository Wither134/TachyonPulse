
import sys
import threading
import traceback
from datetime import datetime, timezone


def collect_thread_stacks(
    include_stack=True,
    thread_name=None,
    max_frames=None
):
    """Capture Python thread stacks with optional filtering and frame limits."""

    current_frames = sys._current_frames()
    active_threads = threading.enumerate()

    results = []

    for thread in active_threads:

        # Filter threads by name
        if thread_name and thread_name.lower() not in thread.name.lower():
            continue

        frame = current_frames.get(thread.ident)

        if frame is None:
            continue

        stack = traceback.extract_stack(frame)

        # Limit the number of returned stack frames
        if max_frames is not None:
            stack = stack[-max_frames:]

        stack_frames = [
            {
                "file": item.filename,
                "line": item.lineno,
                "function": item.name,
                "code": item.line,
            }
            for item in stack
        ]

        current_location = stack_frames[-1] if stack_frames else {}

        thread_data = {
            "thread_id": thread.ident,
            "thread_name": thread.name,
            "is_alive": thread.is_alive(),
            "is_daemon": thread.daemon,
            "stack_depth": len(stack_frames),
            "current_function": current_location.get("function"),
            "current_file": current_location.get("file"),
            "current_line": current_location.get("line"),
        }

        if include_stack:
            thread_data["stack"] = stack_frames

        results.append(thread_data)

    summary = {
        "total_threads": len(results),
        "alive_threads": sum(1 for t in results if t["is_alive"]),
        "daemon_threads": sum(1 for t in results if t["is_daemon"]),
        "total_stack_frames": sum(t["stack_depth"] for t in results),
    }

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "total_threads": len(results),
        "threads": results,
    }
