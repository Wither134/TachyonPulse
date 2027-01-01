# TachyonPulse

## Internship
Infotact Solutions

## Domain
Python Development

## Project
Production Async & Thread Profiler

## Team
Group No 7

## Technologies
- Python
- FastAPI & Uvicorn
- Threading & Asyncio Profiling
- React & Vite (Dark Monitoring Dashboard)

---

## Performance Regression Detection

TachyonPulse includes lightweight performance regression detection in `profiler/regression_detector.py` that compares live runtime metrics against a captured baseline using configurable percentage-increase thresholds.

### Monitored Metrics & Default Thresholds
- **Process CPU Usage (`process_cpu_percent`):** `+20%`
- **Process RSS Memory (`process_memory_mb`):** `+15%`
- **OS Process Thread Count (`thread_count`):** `+25%`
- **Active Async Tasks (`active_async_tasks`):** `+30%`
- **Metric Collection Overhead (`profiler_overhead_ms`):** `+20%`

Results are reported as **potential regressions** with severity levels (`none`, `low`, `medium`, `high`). Missing metrics, insufficient samples, and zero/non-positive baselines are skipped cleanly to avoid false alerts.

### Regression API Endpoints

#### `POST /regressions/baseline`
Captures a baseline from live runtime measurements.

Example response:
```json
{
  "baseline_available": true,
  "baseline": {
    "captured_at": "2026-12-27T17:45:00+00:00",
    "sample_count": 1,
    "metrics": {
      "process_cpu_percent": 1.2,
      "process_memory_mb": 42.5,
      "thread_count": 6,
      "active_async_tasks": 3,
      "profiler_overhead_ms": 0.45
    }
  },
  "message": "Baseline captured from current runtime measurements."
}
```

#### `GET /regressions/baseline`
Retrieves the active baseline (or returns `baseline_available: false` when none has been captured).

#### `GET /regressions`
Analyzes current runtime metrics against the stored baseline. Supports optional query parameters: `cpu_threshold`, `memory_threshold`, `thread_threshold`, `async_task_threshold`, and `overhead_threshold`.

Example response:
```json
{
  "timestamp": "2026-12-27T17:46:00+00:00",
  "status": "potential_regression",
  "severity": "low",
  "baseline_available": true,
  "sample_count": 1,
  "current_metrics": {
    "process_cpu_percent": 1.2,
    "process_memory_mb": 52.0,
    "thread_count": 6,
    "active_async_tasks": 3,
    "profiler_overhead_ms": 0.45
  },
  "baseline_metrics": {
    "process_cpu_percent": 1.2,
    "process_memory_mb": 42.5,
    "thread_count": 6,
    "active_async_tasks": 3,
    "profiler_overhead_ms": 0.45
  },
  "baseline_captured_at": "2026-12-27T17:45:00+00:00",
  "thresholds": {
    "process_cpu_percent": 20.0,
    "process_memory_mb": 15.0,
    "thread_count": 25.0,
    "active_async_tasks": 30.0,
    "profiler_overhead_ms": 20.0
  },
  "potential_regressions": [
    {
      "metric": "process_memory_mb",
      "label": "Process RSS Memory",
      "unit": "MB",
      "baseline_value": 42.5,
      "current_value": 52.0,
      "percent_increase": 22.35,
      "threshold_percent": 15.0,
      "severity": "low",
      "message": "Potential regression: Process RSS Memory increased by 22.35% (42.5 MB -> 52.0 MB, threshold +15.0%)."
    }
  ],
  "skipped_metrics": [],
  "summary": "Detected 1 potential regression(s) [low severity]: Process RSS Memory."
}
```

---

## Profiler Health Monitoring

TachyonPulse monitors its own profiler health in `profiler/health_monitor.py` using real measured collection durations, payload completeness checks, and failure tracking.

### Tracked Signals & Health Statuses
- **Statuses:** `HEALTHY`, `DEGRADED`, `UNHEALTHY`
- **Default Thresholds:**
  - `degraded_duration_ms`: `100.0` ms (`unhealthy_duration_ms`: `500.0` ms)
  - `degraded_consecutive_failures`: `1` (`unhealthy_consecutive_failures`: `3`)
  - `degraded_on_missing_metrics`: `true`
- **History Bounds:** Stores a bounded rolling history (`max_history=50` by default) in thread-safe memory.

### Profiler Health Endpoints

#### `GET /profiler/health`
Returns the current profiler health status, status reasons, last successful collection timestamp, latest per-collector durations, failure counts, and recent failures.

Example response:
```json
{
  "timestamp": "2026-12-28T16:15:00+00:00",
  "status": "HEALTHY",
  "status_reasons": [
    "All profiler collectors operating within configured thresholds."
  ],
  "last_success_timestamp": "2026-12-28T16:14:59+00:00",
  "durations_ms": {
    "metrics": 0.42,
    "threads": 1.15,
    "async_tasks": 0.31
  },
  "total_collections": 12,
  "total_failures": 0,
  "consecutive_failures": 0,
  "missing_metric_events": 0,
  "last_missing_fields": [],
  "recent_failures": [],
  "thresholds": {
    "degraded_duration_ms": 100.0,
    "unhealthy_duration_ms": 500.0,
    "degraded_consecutive_failures": 1,
    "unhealthy_consecutive_failures": 3,
    "degraded_on_missing_metrics": true
  }
}
```

#### `GET /profiler/health/history`
Returns bounded recent profiler collection events (supports optional `?limit=<n>`).

---

## Hung Async Task Detection

TachyonPulse includes hung async task detection in `profiler/hung_task_detector.py` to identify asyncio tasks on the monitored event loop that remain pending beyond a configurable threshold without observed progress.

### Detection Logic & Limitations
- **Default Threshold:** `30.0` seconds (`threshold_seconds`).
- **Distinguishing Old vs. Stalled Tasks:** A task is only marked `potentially_stalled` if it is `pending`, its age exceeds `threshold_seconds`, **and** no progress has been observed for longer than `threshold_seconds`.
- **Progress Limitation:** Python's `asyncio.Task` does not expose native coroutine-step/yield timestamps. TachyonPulse tracks stack-location changes across snapshots via `TaskProgressObserver` and does **not** fabricate progress timestamps or flag tasks as hung based solely on age when progress or creation timestamps are unavailable.

### Hung Tasks API Endpoint

#### `GET /hung-tasks`
Supports optional query parameter `threshold_seconds` (default `30.0`, must be `> 0`).

Example response:
```json
{
  "detection_timestamp": "2026-12-29T18:00:00+00:00",
  "threshold_seconds": 30.0,
  "active_task_count": 3,
  "potentially_stalled_count": 1,
  "tasks": [
    {
      "task_id": 140234567890,
      "task_name": "stalled-worker",
      "coroutine": "fetch_remote",
      "category": "application",
      "status": "pending",
      "created_at": "2026-12-29T17:59:10+00:00",
      "last_progress_at": null,
      "age_seconds": 50.0,
      "stalled_seconds": 45.0,
      "classification": "potentially_stalled",
      "reason": "Task remained pending for 50.0s with no observed progress for 45.0s (threshold: 30.0s).",
      "stack_depth": 1,
      "current_function": "fetch_remote",
      "current_file": "worker.py",
      "current_line": 22,
      "stack": []
    }
  ],
  "warnings": []
}
```

---

## Async Blocking Call Detection

TachyonPulse monitors asyncio event-loop responsiveness in `profiler/blocking_detector.py` using a lightweight background lag sampler (`sample_interval_ms=100.0`).

### Detection Logic & Limitations
- **Default Thresholds:** `warning_ms = 50.0` ms, `critical_ms = 200.0` ms, `sample_interval_ms = 100.0` ms.
- **Bounded History:** Stores up to `max_history = 50` recent incidents in thread-safe memory.
- **Attribution Limitation:** Measuring event-loop lag detects when the main loop was blocked without blocking the loop itself, and does not claim to identify the exact blocking function unless synchronous stack evidence is separately captured.

### Blocking Detection API Endpoints

#### `GET /blocking/status`
Returns current event-loop lag status (`unavailable`, `normal`, `warning`, `critical`), latest and max observed lag, incident counts, and configured thresholds.

Example response:
```json
{
  "timestamp": "2026-12-30T17:45:00+00:00",
  "monitoring_active": true,
  "status": "warning",
  "latest_lag_ms": 64.25,
  "max_observed_lag_ms": 64.25,
  "last_sample_timestamp": "2026-12-30T17:44:59+00:00",
  "total_samples": 24,
  "incident_count": 1,
  "warning_count": 1,
  "critical_count": 0,
  "thresholds": {
    "warning_ms": 50.0,
    "critical_ms": 200.0,
    "sample_interval_ms": 100.0
  },
  "latest_incident": {
    "timestamp": "2026-12-30T17:44:59+00:00",
    "observed_lag_ms": 64.25,
    "threshold_exceeded_ms": 50.0,
    "severity": "warning",
    "attribution_note": "Event-loop lag detected; exact blocking function cannot be identified without synchronous stack evidence."
  },
  "note": "Latest event-loop lag (64.25 ms) exceeded warning threshold (50.0 ms)."
}
```

#### `GET /blocking/history`
Returns bounded recent blocking incidents (supports optional `?limit=<n>`).

---

## CPU Hotspot Detection

TachyonPulse detects potential CPU hotspots in `profiler/hotspot_detector.py` by comparing consecutive process-level and per-thread CPU time samples.

### Detection Logic & OS Limitations
- **Default Thresholds:** `thread_cpu_percent = 50.0%`, `process_cpu_percent = 80.0%`.
- **Consecutive Sample Deltas:** The first sample initializes the baseline (`sampling_status: "initializing"`) so it never triggers false positives. Subsequent samples compute per-thread CPU % from cumulative `user_time + system_time` deltas over elapsed wall time.
- **OS Limitations:** Per-thread OS CPU sampling via `psutil.Process.threads()` is not uniformly available on every operating system or restricted environment (for example, macOS or sandboxed containers). When unavailable, `per_thread_cpu_available` is `false` and TachyonPulse falls back to process-level CPU monitoring without fabricating thread data.
- **Bounded History:** Stores up to `max_history = 50` sampling records in thread-safe memory.

### CPU Hotspot API Endpoints

#### `GET /hotspots`
Analyzes process and per-thread CPU usage against configurable optional query parameters `thread_threshold` and `process_threshold`.

Example response:
```json
{
  "timestamp": "2026-12-31T17:20:00+00:00",
  "operating_system": "Windows",
  "sampling_status": "active",
  "per_thread_cpu_available": true,
  "process_cpu_percent": 24.5,
  "process_hotspot": false,
  "hotspot_count": 1,
  "thresholds": {
    "thread_cpu_percent": 50.0,
    "process_cpu_percent": 80.0
  },
  "hotspots": [
    {
      "thread_id": 12345,
      "native_id": 12345,
      "thread_name": "Worker-1",
      "cpu_percent": 62.5,
      "cpu_time_seconds": 3.45,
      "is_potential_hotspot": true,
      "classification": "potential_hotspot",
      "reason": "Thread 'Worker-1' (ID 12345) consumed 62.5% CPU (>= 50.0% threshold)."
    }
  ],
  "threads": [],
  "warnings": [],
  "note": "Detected 1 potential CPU hotspot thread(s)."
}
```

#### `GET /hotspots/history`
Returns bounded recent CPU hotspot sampling records (supports optional `?limit=<n>`).

---

## Database Query Performance Detection

TachyonPulse provides optional, lightweight database query execution-time tracking in `profiler/query_monitor.py` without requiring any database driver or ORM dependency.

### Features & Design
- **Default Slow-Query Threshold:** `500.0` ms (configurable).
- **Bounded History:** Stores up to `max_history = 100` recent query records in thread-safe memory (`collections.deque`).
- **Optional Instrumentation:** Applications can time real queries using `query_monitor.track_query(...)` or record measured durations via `query_monitor.record_query(...)`. Captured queries (`source: "captured"`) are distinguished from any demo entries (`source: "demo"`), and no query data is ever fabricated.

### Query Performance API Endpoint

#### `GET /query-performance`
Returns aggregated query statistics (`total_queries`, `slow_queries`, `average_duration_ms`, `max_duration_ms`) and recent query records. Supports optional query parameters `threshold_ms` and `limit`.

Example response:
```json
{
  "timestamp": "2027-01-01T18:25:00+00:00",
  "monitoring_enabled": true,
  "slow_query_threshold_ms": 500.0,
  "max_history": 100,
  "summary": {
    "total_queries": 2,
    "slow_queries": 1,
    "average_duration_ms": 347.5,
    "max_duration_ms": 650.0
  },
  "queries": [
    {
      "timestamp": "2027-01-01T18:24:59+00:00",
      "query_type": "UPDATE",
      "duration_ms": 650.0,
      "is_slow": true,
      "threshold_ms": 500.0,
      "source": "captured",
      "query_summary": "UPDATE orders SET status = ?"
    }
  ],
  "note": "Tracking 2 recorded query execution(s)."
}
```

---

## Running Tests

Run all unit tests (regression detection, profiler health monitoring, hung task detection, blocking detection, CPU hotspot detection, and query performance detection) using the project's `.venv` Python interpreter:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
