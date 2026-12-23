
import time
import threading
import platform
import os

from profiler.async_collector import collect_async_tasks
from profiler.thread_collector import collect_thread_stacks
from profiler.sampler import get_runtime_metrics
from fastapi import FastAPI

# Initialize FastAPI application
app = FastAPI(
    title="TachyonPulse",
    version="0.1.0",
    description="Zero-Overhead Production Async & Thread Profiler"
)


# Home endpoint
@app.get("/")
def home():
    return {
        "message": "Welcome to TachyonPulse",
        "service": "TachyonPulse",
        "version": "0.1.0"
    }


# Health check endpoint
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "TachyonPulse",
        "version": "0.1.0"
    }


# Detailed system information endpoint
@app.get("/system")
def system_info():
    return {
        "operating_system": platform.system(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_cores": os.cpu_count(),
        "python_version": platform.python_version()
    }


# Basic multithreading system monitor
def monitor_system():
    print("=" * 45)
    print("       TACHYONPULSE SYSTEM MONITOR")
    print("=" * 45)

    print("Operating System:", platform.system())
    print("Platform:", platform.platform())
    print("Processor:", platform.processor())
    print("CPU Cores:", os.cpu_count())
    print("Python Version:", platform.python_version())

    start_time = time.time()

    def worker(task_id):
        print(f"Thread {task_id} started")
        time.sleep(2)
        print(f"Thread {task_id} completed")

    threads = []

    for i in range(1, 4):
        thread = threading.Thread(
            target=worker,
            args=(i,)
        )

        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join()

    execution_time = time.time() - start_time

    print("-" * 45)
    print("Total execution time:", round(execution_time, 2), "seconds")
    print("All tasks completed successfully!")
    print("=" * 45)


# Run monitor when executing this file directly
if __name__ == "__main__":
    monitor_system()
@app.get("/metrics")
def runtime_metrics():
    return get_runtime_metrics()


@app.get("/threads")
def thread_stacks(
    include_stack: bool = True,
    name: str = None,
    max_frames: int = None
):
    """Return thread stacks with optional filtering and frame limits."""

    return collect_thread_stacks(
        include_stack=include_stack,
        thread_name=name,
        max_frames=max_frames
    )

@app.get("/async-tasks")
async def async_tasks(
    include_stack: bool = True,
    max_frames: int = None
):
    """Return active asyncio task information."""

    return collect_async_tasks(
        include_stack=include_stack,
        max_frames=max_frames
    )