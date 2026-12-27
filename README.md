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

## Running Tests

Run the regression detection test suite using the project's `.venv` Python interpreter:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
