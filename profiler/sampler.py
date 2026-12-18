
import os
import platform
import threading
from datetime import datetime, timezone

import psutil

_process = psutil.Process(os.getpid())


def get_runtime_metrics():
    """Collect process and system performance metrics."""

    memory = _process.memory_info()
    system_memory = psutil.virtual_memory()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "process": {
            "pid": _process.pid,
            "cpu_percent": _process.cpu_percent(interval=None),
            "memory_mb": round(memory.rss / (1024 * 1024), 2),
            "thread_count": _process.num_threads(),
        },
        "system": {
            "cpu_percent": psutil.cpu_percent(interval=None),
            "memory_percent": system_memory.percent,
            "total_memory_gb": round(
                system_memory.total / (1024 ** 3), 2
            ),
        },
        "python": {
            "version": platform.python_version(),
            "active_threads": threading.active_count(),
        },
    }
