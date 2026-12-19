
import sys
import threading
import traceback
from datetime import datetime, timezone


def collect_thread_stacks():
    """Capture Python stack traces for threads in this process."""

    current_frames = sys._current_frames()
    active_threads = threading.enumerate()

    results = []

    for thread in active_threads:
        frame = current_frames.get(thread.ident)

        if frame is None:
            continue

        stack = traceback.extract_stack(frame)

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

        results.append({
            "thread_id": thread.ident,
            "thread_name": thread.name,
            "is_alive": thread.is_alive(),
            "is_daemon": thread.daemon,
            "stack_depth": len(stack_frames),
            "current_function": current_location.get("function"),
            "current_file": current_location.get("file"),
            "current_line": current_location.get("line"),
            "stack": stack_frames,
        })

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_threads": len(results),
        "threads": results,
    }
