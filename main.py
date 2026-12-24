
import asyncio
from contextlib import asynccontextmanager
import os
import platform
import threading
import time
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from profiler.async_collector import (
    collect_async_tasks,
    install_task_lifecycle_tracker,
)
from profiler.sampler import get_runtime_metrics
from profiler.thread_collector import collect_thread_stacks


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Install the asyncio task lifecycle tracker on the monitored event loop."""
    install_task_lifecycle_tracker()
    yield


# Initialize FastAPI application
app = FastAPI(
    title="TachyonPulse",
    version="0.1.0",
    description="Production Async & Thread Profiler",
    lifespan=lifespan,
)

# Enable CORS for local frontend dashboard development and preview
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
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


@app.get("/snapshot")
async def unified_snapshot(
    include_stack: bool = True,
    name: Optional[str] = None
) -> dict[str, Any]:
    """Return a unified diagnostic snapshot combining runtime, thread, and async task profiling."""

    start = time.perf_counter()
    thread_filter: Optional[str] = None
    if name is not None:
        stripped_name = name.strip()
        if not stripped_name:
            raise HTTPException(
                status_code=400,
                detail="Query parameter 'name' must not be empty or whitespace."
            )
        thread_filter = stripped_name

    # Offload synchronous CPU/memory and thread-stack collection to avoid blocking the event loop.
    runtime, threads = await asyncio.gather(
        asyncio.to_thread(get_runtime_metrics),
        asyncio.to_thread(
            collect_thread_stacks,
            include_stack=include_stack,
            thread_name=thread_filter,
        ),
    )
    async_tasks_data = collect_async_tasks(include_stack=include_stack)
    overhead_ms = round((time.perf_counter() - start) * 1000, 3)

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "snapshot_type": "unified",
        "total_profiling_overhead_ms": overhead_ms,
        "profiler_overhead_ms": overhead_ms,
        "runtime": runtime,
        "threads": threads,
        "async_tasks": async_tasks_data,
    }