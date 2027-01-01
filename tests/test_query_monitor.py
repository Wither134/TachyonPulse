import asyncio
import time
import unittest

from fastapi import HTTPException

import main
from profiler.query_monitor import QueryPerformanceMonitor, query_monitor


class TestQueryPerformanceMonitor(unittest.TestCase):
    def setUp(self):
        query_monitor.reset()

    def test_empty_history(self):
        monitor = QueryPerformanceMonitor()
        res = monitor.get_performance()
        self.assertTrue(res.monitoring_enabled)
        self.assertEqual(res.slow_query_threshold_ms, 500.0)
        self.assertEqual(res.summary.total_queries, 0)
        self.assertEqual(res.summary.slow_queries, 0)
        self.assertIsNone(res.summary.average_duration_ms)
        self.assertIsNone(res.summary.max_duration_ms)
        self.assertEqual(res.queries, [])

    def test_normal_queries(self):
        monitor = QueryPerformanceMonitor(slow_query_threshold_ms=500.0)
        r1 = monitor.record_query(12.5, query_type="SELECT", query_summary="SELECT * FROM users")
        r2 = monitor.record_query(27.5, query_type="insert", source="captured")
        self.assertIsNotNone(r1)
        self.assertFalse(r1.is_slow)
        self.assertEqual(r2.query_type, "INSERT")
        self.assertFalse(r2.is_slow)

        res = monitor.get_performance()
        self.assertEqual(res.summary.total_queries, 2)
        self.assertEqual(res.summary.slow_queries, 0)
        self.assertEqual(res.summary.average_duration_ms, 20.0)
        self.assertEqual(res.summary.max_duration_ms, 27.5)

    def test_slow_queries_and_threshold_override(self):
        monitor = QueryPerformanceMonitor(slow_query_threshold_ms=500.0)
        monitor.record_query(120.0, query_type="SELECT")
        monitor.record_query(500.0, query_type="SELECT")  # exact threshold
        monitor.record_query(820.0, query_type="UPDATE")

        res = monitor.get_performance()
        self.assertEqual(res.summary.total_queries, 3)
        self.assertEqual(res.summary.slow_queries, 2)
        self.assertEqual(res.summary.max_duration_ms, 820.0)

        # Override threshold to 700ms
        res_override = monitor.get_performance(threshold_ms=700.0)
        self.assertEqual(res_override.slow_query_threshold_ms, 700.0)
        self.assertEqual(res_override.summary.slow_queries, 1)

    def test_bounded_history_and_context_manager(self):
        monitor = QueryPerformanceMonitor(slow_query_threshold_ms=500.0, max_history=3)
        for i in range(5):
            monitor.record_query(10.0 + i, query_type="SELECT")

        with monitor.track_query(query_type="DELETE", query_summary="DELETE FROM temp"):
            time.sleep(0.01)

        res = monitor.get_performance()
        self.assertEqual(res.summary.total_queries, 6)
        self.assertEqual(len(res.queries), 3)
        self.assertEqual(res.queries[0].query_type, "DELETE")
        self.assertGreater(res.queries[0].duration_ms, 0.0)

    def test_optional_disabled_monitoring(self):
        monitor = QueryPerformanceMonitor(enabled=False)
        self.assertIsNone(monitor.record_query(100.0, query_type="SELECT"))
        with monitor.track_query(query_type="SELECT"):
            pass
        res = monitor.get_performance()
        self.assertFalse(res.monitoring_enabled)
        self.assertEqual(res.summary.total_queries, 0)

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            QueryPerformanceMonitor(slow_query_threshold_ms=0)
        with self.assertRaises(ValueError):
            QueryPerformanceMonitor(max_history=0)

        monitor = QueryPerformanceMonitor()
        with self.assertRaises(ValueError):
            monitor.record_query(-1.0, query_type="SELECT")
        with self.assertRaises(ValueError):
            monitor.record_query(float("nan"), query_type="SELECT")
        with self.assertRaises(ValueError):
            monitor.record_query(True, query_type="SELECT")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            monitor.record_query(10.0, query_type="   ")
        with self.assertRaises(ValueError):
            monitor.record_query(10.0, query_type="SELECT", source="invalid")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            monitor.get_performance(threshold_ms=-5)
        with self.assertRaises(ValueError):
            monitor.get_performance(limit=0)

    def test_api_endpoint_query_performance(self):
        async def run_checks():
            empty = await main.get_query_performance()
            self.assertEqual(empty.summary.total_queries, 0)

            query_monitor.record_query(45.0, query_type="SELECT", source="captured")
            query_monitor.record_query(650.0, query_type="UPDATE", source="demo")
            res = await main.get_query_performance(limit=10)
            self.assertEqual(res.summary.total_queries, 2)
            self.assertEqual(res.summary.slow_queries, 1)
            self.assertEqual(len(res.queries), 2)

            with self.assertRaises(HTTPException):
                await main.get_query_performance(threshold_ms=0)
            with self.assertRaises(HTTPException):
                await main.get_query_performance(limit=0)

        asyncio.run(run_checks())


if __name__ == "__main__":
    unittest.main()

