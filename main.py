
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
from profiler.blocking_detector import (
    BlockingHistoryResponse,
    BlockingStatusResponse,
    blocking_detector,
)
from profiler.health_monitor import (
    ProfilerHealthHistoryResponse,
    ProfilerHealthResponse,
    health_monitor,
)
from profiler.hotspot_detector import (
    HotspotAnalysisResponse,
    HotspotHistoryResponse,
    HotspotThresholds,
    hotspot_detector,
)
from profiler.query_monitor import (
    QueryPerformanceResponse,
    query_monitor,
)
from profiler.hung_task_detector import (
    HungTasksResponse,
    detect_hung_tasks,
)
from profiler.regression_detector import (
    BaselineResponse,
    RegressionAnalysisResponse,
    RegressionThresholds,
    analyze_regressions,
    baseline_store,
    extract_metric_snapshot,
)
from profiler.sampler import get_runtime_metrics
from profiler.thread_collector import collect_thread_stacks


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Install task lifecycle tracking and start event-loop lag monitoring."""
    install_task_lifecycle_tracker()
    blocking_detector.start()
    try:
        yield
    finally:
        await blocking_detector.stop()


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
    allow_methods=["GET", "POST"],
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
def _collect_metrics_monitored() -> dict[str, Any]:
    start = time.perf_counter()
    try:
        result = get_runtime_metrics()
        duration_ms = (time.perf_counter() - start) * 1000
        health_monitor.record_collection("metrics", duration_ms, payload=result)
        return result
    except Exception as exc:
        duration_ms = (time.perf_counter() - start) * 1000
        health_monitor.record_collection("metrics", duration_ms, error=str(exc))
        raise


def _collect_threads_monitored(
    include_stack: bool = True,
    thread_name: Optional[str] = None,
    max_frames: Optional[int] = None,
) -> dict[str, Any]:
    start = time.perf_counter()
    try:
        result = collect_thread_stacks(
            include_stack=include_stack,
            thread_name=thread_name,
            max_frames=max_frames,
        )
        duration_ms = (time.perf_counter() - start) * 1000
        health_monitor.record_collection("threads", duration_ms, payload=result)
        return result
    except Exception as exc:
        duration_ms = (time.perf_counter() - start) * 1000
        health_monitor.record_collection("threads", duration_ms, error=str(exc))
        raise


def _collect_async_monitored(
    include_stack: bool = True,
    max_frames: Optional[int] = None,
) -> dict[str, Any]:
    start = time.perf_counter()
    try:
        result = collect_async_tasks(
            include_stack=include_stack,
            max_frames=max_frames,
        )
        duration_ms = (time.perf_counter() - start) * 1000
        health_monitor.record_collection("async_tasks", duration_ms, payload=result)
        return result
    except Exception as exc:
        duration_ms = (time.perf_counter() - start) * 1000
        health_monitor.record_collection("async_tasks", duration_ms, error=str(exc))
        raise


@app.get("/metrics")
def runtime_metrics():
    return _collect_metrics_monitored()


@app.get("/threads")
def thread_stacks(
    include_stack: bool = True,
    name: str = None,
    max_frames: int = None
):
    """Return thread stacks with optional filtering and frame limits."""

    return _collect_threads_monitored(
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

    return _collect_async_monitored(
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
        asyncio.to_thread(_collect_metrics_monitored),
        asyncio.to_thread(
            _collect_threads_monitored,
            include_stack=include_stack,
            thread_name=thread_filter,
        ),
    )
    async_tasks_data = _collect_async_monitored(include_stack=include_stack)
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


@app.post("/regressions/baseline", response_model=BaselineResponse)
async def capture_regression_baseline() -> BaselineResponse:
    """Capture a runtime performance baseline from actual live measurements."""
    runtime = await asyncio.to_thread(_collect_metrics_monitored)
    async_data = _collect_async_monitored(include_stack=False)
    snapshot = extract_metric_snapshot(runtime, async_data)
    record = baseline_store.set_baseline(snapshot, sample_count=1)
    return BaselineResponse(
        baseline_available=True,
        baseline=record,
        message="Baseline captured from current runtime measurements.",
    )


@app.get("/regressions/baseline", response_model=BaselineResponse)
async def get_regression_baseline() -> BaselineResponse:
    """Retrieve the currently stored performance baseline, if any."""
    record = baseline_store.get_baseline()
    if record is None:
        return BaselineResponse(
            baseline_available=False,
            baseline=None,
            message="No baseline has been captured yet.",
        )
    return BaselineResponse(
        baseline_available=True,
        baseline=record,
        message="Active baseline retrieved.",
    )


@app.get("/regressions", response_model=RegressionAnalysisResponse)
async def check_regressions(
    cpu_threshold: Optional[float] = None,
    memory_threshold: Optional[float] = None,
    thread_threshold: Optional[float] = None,
    async_task_threshold: Optional[float] = None,
    overhead_threshold: Optional[float] = None,
) -> RegressionAnalysisResponse:
    """Analyze current runtime metrics against the stored baseline for potential regressions."""
    defaults = RegressionThresholds()
    try:
        thresholds = RegressionThresholds(
            process_cpu_percent=cpu_threshold if cpu_threshold is not None else defaults.process_cpu_percent,
            process_memory_mb=memory_threshold if memory_threshold is not None else defaults.process_memory_mb,
            thread_count=thread_threshold if thread_threshold is not None else defaults.thread_count,
            active_async_tasks=async_task_threshold if async_task_threshold is not None else defaults.active_async_tasks,
            profiler_overhead_ms=overhead_threshold if overhead_threshold is not None else defaults.profiler_overhead_ms,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    baseline = baseline_store.get_baseline()
    runtime = await asyncio.to_thread(_collect_metrics_monitored)
    async_data = _collect_async_monitored(include_stack=False)
    current = extract_metric_snapshot(runtime, async_data)

    return analyze_regressions(
        current_metrics=current,
        baseline=baseline,
        thresholds=thresholds,
        sample_count=1,
        min_samples=1,
    )


@app.get("/profiler/health", response_model=ProfilerHealthResponse)
async def get_profiler_health() -> ProfilerHealthResponse:
    """Return the current self-health status and diagnostics of the profiler."""
    return health_monitor.get_health()


@app.get("/profiler/health/history", response_model=ProfilerHealthHistoryResponse)
async def get_profiler_health_history(
    limit: Optional[int] = None,
) -> ProfilerHealthHistoryResponse:
    """Return bounded recent profiler health records."""
    if limit is not None and limit < 1:
        raise HTTPException(
            status_code=400,
            detail="Query parameter 'limit' must be greater than 0.",
        )
    return health_monitor.get_history(limit=limit)


@app.get("/hung-tasks", response_model=HungTasksResponse)
async def get_hung_tasks(
    threshold_seconds: float = 30.0,
) -> HungTasksResponse:
    """Detect potentially stalled asyncio tasks on the monitored event loop."""
    if threshold_seconds <= 0:
        raise HTTPException(
            status_code=400,
            detail="Query parameter 'threshold_seconds' must be greater than 0.",
        )

    async_data = _collect_async_monitored(include_stack=True)
    return detect_hung_tasks(
        async_tasks_payload=async_data,
        threshold_seconds=threshold_seconds,
    )


@app.get("/blocking/status", response_model=BlockingStatusResponse)
async def get_blocking_status() -> BlockingStatusResponse:
    """Return current event-loop lag status and blocking incident counters."""
    return blocking_detector.get_status()


@app.get("/blocking/history", response_model=BlockingHistoryResponse)
async def get_blocking_history(
    limit: Optional[int] = None,
) -> BlockingHistoryResponse:
    """Return bounded recent event-loop blocking incidents."""
    if limit is not None and limit < 1:
        raise HTTPException(
            status_code=400,
            detail="Query parameter 'limit' must be greater than 0.",
        )
    return blocking_detector.get_history(limit=limit)


@app.get("/hotspots", response_model=HotspotAnalysisResponse)
async def get_hotspots(
    thread_threshold: Optional[float] = None,
    process_threshold: Optional[float] = None,
) -> HotspotAnalysisResponse:
    """Analyze process and per-thread CPU usage for potential CPU hotspots."""
    defaults = HotspotThresholds()
    try:
        thresholds = HotspotThresholds(
            thread_cpu_percent=thread_threshold if thread_threshold is not None else defaults.thread_cpu_percent,
            process_cpu_percent=process_threshold if process_threshold is not None else defaults.process_cpu_percent,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return await asyncio.to_thread(hotspot_detector.sample, thresholds=thresholds)


@app.get("/hotspots/history", response_model=HotspotHistoryResponse)
async def get_hotspots_history(
    limit: Optional[int] = None,
) -> HotspotHistoryResponse:
    """Return bounded recent CPU hotspot sampling history."""
    if limit is not None and limit < 1:
        raise HTTPException(
            status_code=400,
            detail="Query parameter 'limit' must be greater than 0.",
        )
    return hotspot_detector.get_history(limit=limit)


@app.get("/query-performance", response_model=QueryPerformanceResponse)
async def get_query_performance(
    threshold_ms: Optional[float] = None,
    limit: Optional[int] = None,
) -> QueryPerformanceResponse:
    """Return recorded database query performance metrics and slow-query detection."""
    try:
        return query_monitor.get_performance(threshold_ms=threshold_ms, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc