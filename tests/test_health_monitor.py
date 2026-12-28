import asyncio
import unittest

from fastapi import HTTPException

import main
from profiler.health_monitor import (
    HealthThresholds,
    ProfilerHealthMonitor,
    health_monitor,
)


def _valid_metrics_payload():
    return {
        "timestamp": "2026-12-28T16:00:00+00:00",
        "process": {
            "pid": 1234,
            "cpu_percent": 2.5,
            "memory_mb": 45.0,
            "thread_count": 6,
        },
        "system": {
            "cpu_percent": 15.0,
            "memory_percent": 50.0,
        },
    }


class TestProfilerHealthMonitor(unittest.TestCase):
    def setUp(self):
        health_monitor.reset()

    def test_healthy_profiler(self):
        monitor = ProfilerHealthMonitor()
        monitor.record_collection("metrics", 1.2, payload=_valid_metrics_payload())
        monitor.record_collection(
            "threads",
            3.4,
            payload={"timestamp": "t", "summary": {}, "threads": []},
        )
        monitor.record_collection(
            "async_tasks",
            0.8,
            payload={"timestamp": "t", "summary": {}, "tasks": []},
        )
        health = monitor.get_health()
        self.assertEqual(health.status, "HEALTHY")
        self.assertEqual(health.total_collections, 3)
        self.assertEqual(health.total_failures, 0)
        self.assertEqual(health.consecutive_failures, 0)
        self.assertIsNotNone(health.last_success_timestamp)
        self.assertEqual(health.durations_ms.metrics, 1.2)
        self.assertEqual(health.durations_ms.threads, 3.4)
        self.assertEqual(health.durations_ms.async_tasks, 0.8)

    def test_degraded_profiler_by_duration(self):
        monitor = ProfilerHealthMonitor(
            thresholds=HealthThresholds(degraded_duration_ms=50.0, unhealthy_duration_ms=200.0)
        )
        monitor.record_collection("metrics", 75.0, payload=_valid_metrics_payload())
        health = monitor.get_health()
        self.assertEqual(health.status, "DEGRADED")

    def test_unhealthy_profiler_by_duration(self):
        monitor = ProfilerHealthMonitor(
            thresholds=HealthThresholds(degraded_duration_ms=50.0, unhealthy_duration_ms=200.0)
        )
        monitor.record_collection("threads", 250.0, payload={"timestamp": "t", "summary": {}, "threads": []})
        health = monitor.get_health()
        self.assertEqual(health.status, "UNHEALTHY")

    def test_missing_metrics_triggers_degraded(self):
        monitor = ProfilerHealthMonitor()
        incomplete = {
            "timestamp": "2026-12-28T16:00:00+00:00",
            "process": {"pid": 1234, "cpu_percent": None, "memory_mb": 40.0, "thread_count": 4},
            "system": {"cpu_percent": 10.0, "memory_percent": 50.0},
        }
        monitor.record_collection("metrics", 1.0, payload=incomplete)
        health = monitor.get_health()
        self.assertEqual(health.status, "DEGRADED")
        self.assertEqual(health.missing_metric_events, 1)
        self.assertIn("process.cpu_percent", health.last_missing_fields)

    def test_collection_failures_and_recovery(self):
        monitor = ProfilerHealthMonitor()
        monitor.record_collection("metrics", 2.0, error="psutil AccessDenied")
        h1 = monitor.get_health()
        self.assertEqual(h1.status, "DEGRADED")
        self.assertEqual(h1.total_failures, 1)
        self.assertEqual(h1.consecutive_failures, 1)
        self.assertEqual(len(h1.recent_failures), 1)

        # Next success resets consecutive failures
        monitor.record_collection("metrics", 1.5, payload=_valid_metrics_payload())
        h2 = monitor.get_health()
        self.assertEqual(h2.status, "HEALTHY")
        self.assertEqual(h2.total_failures, 1)
        self.assertEqual(h2.consecutive_failures, 0)

    def test_consecutive_failures_triggers_unhealthy(self):
        monitor = ProfilerHealthMonitor(
            thresholds=HealthThresholds(degraded_consecutive_failures=1, unhealthy_consecutive_failures=3)
        )
        monitor.record_collection("metrics", 1.0, error="err 1")
        self.assertEqual(monitor.get_health().status, "DEGRADED")
        monitor.record_collection("metrics", 1.0, error="err 2")
        self.assertEqual(monitor.get_health().status, "DEGRADED")
        monitor.record_collection("metrics", 1.0, error="err 3")
        h = monitor.get_health()
        self.assertEqual(h.status, "UNHEALTHY")
        self.assertEqual(h.consecutive_failures, 3)

    def test_history_limits(self):
        monitor = ProfilerHealthMonitor(max_history=5)
        for i in range(10):
            monitor.record_collection("metrics", float(i), payload=_valid_metrics_payload())
        hist_all = monitor.get_history()
        self.assertEqual(hist_all.max_history, 5)
        self.assertEqual(hist_all.total_records, 5)
        self.assertEqual(len(hist_all.records), 5)

        hist_limited = monitor.get_history(limit=2)
        self.assertEqual(hist_limited.total_records, 2)
        self.assertEqual(len(hist_limited.records), 2)

    def test_api_endpoints_and_instrumentation(self):
        async def run_checks():
            main.runtime_metrics()
            await main.async_tasks(include_stack=False)

            health_res = await main.get_profiler_health()
            self.assertEqual(health_res.status, "HEALTHY")
            self.assertGreaterEqual(health_res.total_collections, 2)
            self.assertIsNotNone(health_res.durations_ms.metrics)
            self.assertIsNotNone(health_res.durations_ms.async_tasks)

            history_res = await main.get_profiler_health_history(limit=10)
            self.assertGreaterEqual(history_res.total_records, 2)

            with self.assertRaises(HTTPException):
                await main.get_profiler_health_history(limit=0)

        asyncio.run(run_checks())


if __name__ == "__main__":
    unittest.main()

