
import os
import platform
import threading
import time
from datetime import datetime, timezone

import psutil

_process = psutil.Process(os.getpid())

# Prime psutil CPU counters at import time so the first API sample has a real baseline.
_process.cpu_percent(interval=None)
psutil.cpu_percent(interval=None)


def get_runtime_metrics():
    """Collect process and system performance metrics and report sampler overhead."""

    start = time.perf_counter()
    memory = _process.memory_info()
    system_memory = psutil.virtual_memory()
    process_cpu = _process.cpu_percent(interval=None)
    system_cpu = psutil.cpu_percent(interval=None)
    threads = threading.enumerate()
    active_threads = threading.active_count()
    daemon_threads = sum(1 for t in threads if t.daemon)
    overhead_ms = round((time.perf_counter() - start) * 1000, 3)

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "metric_collection_time_ms": overhead_ms,
        "profiler_overhead_ms": overhead_ms,
        "process": {
            "pid": _process.pid,
            "cpu_percent": process_cpu,
            "memory_mb": round(memory.rss / (1024 * 1024), 2),
            "thread_count": _process.num_threads(),
        },
        "system": {
            "cpu_percent": system_cpu,
            "memory_percent": system_memory.percent,
            "total_memory_gb": round(
                system_memory.total / (1024 ** 3), 2
            ),
            "available_memory_gb": round(
                system_memory.available / (1024 ** 3), 2
            ),
        },
        "python": {
            "version": platform.python_version(),
            "active_threads": active_threads,
            "daemon_threads": daemon_threads,
        },
    }
