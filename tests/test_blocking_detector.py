import asyncio
import time
import unittest

from fastapi import HTTPException

import main
from profiler.blocking_detector import (
    BlockingThresholds,
    EventLoopBlockingDetector,
    blocking_detector,
)


class TestBlockingDetector(unittest.TestCase):
    def setUp(self):
        blocking_detector.reset()

    def test_missing_data_unavailable_status(self):
        detector = EventLoopBlockingDetector()
        status = detector.get_status()
        self.assertEqual(status.status, "unavailable")
        self.assertIsNone(status.latest_lag_ms)
        self.assertIsNone(status.last_sample_timestamp)
        self.assertEqual(status.incident_count, 0)

        # Recording None should not fabricate a sample
        self.assertIsNone(detector.record_lag(None))
        self.assertEqual(detector.get_status().total_samples, 0)

    def test_normal_operation(self):
        detector = EventLoopBlockingDetector(
            thresholds=BlockingThresholds(warning_ms=50.0, critical_ms=200.0)
        )
        inc = detector.record_lag(5.25)
        self.assertIsNone(inc)
        status = detector.get_status()
        self.assertEqual(status.status, "normal")
        self.assertEqual(status.latest_lag_ms, 5.25)
        self.assertEqual(status.incident_count, 0)
        self.assertEqual(status.total_samples, 1)

    def test_threshold_boundaries(self):
        detector = EventLoopBlockingDetector(
            thresholds=BlockingThresholds(warning_ms=50.0, critical_ms=200.0)
        )
        # Just below warning
        self.assertIsNone(detector.record_lag(49.999))
        self.assertEqual(detector.get_status().status, "normal")

        # Exact warning boundary
        w_inc = detector.record_lag(50.0)
        self.assertIsNotNone(w_inc)
        self.assertEqual(w_inc.severity, "warning")
        self.assertEqual(w_inc.threshold_exceeded_ms, 50.0)
        self.assertEqual(detector.get_status().status, "warning")

        # Exact critical boundary
        c_inc = detector.record_lag(200.0)
        self.assertIsNotNone(c_inc)
        self.assertEqual(c_inc.severity, "critical")
        self.assertEqual(c_inc.threshold_exceeded_ms, 200.0)
        self.assertEqual(detector.get_status().status, "critical")
        self.assertEqual(detector.get_status().warning_count, 1)
        self.assertEqual(detector.get_status().critical_count, 1)
        self.assertEqual(detector.get_status().incident_count, 2)

    def test_invalid_threshold_order_raises(self):
        with self.assertRaises(ValueError):
            BlockingThresholds(warning_ms=100.0, critical_ms=100.0)
        with self.assertRaises(ValueError):
            BlockingThresholds(warning_ms=200.0, critical_ms=100.0)

    def test_history_limits(self):
        detector = EventLoopBlockingDetector(
            thresholds=BlockingThresholds(warning_ms=10.0, critical_ms=50.0),
            max_history=4,
        )
        for i in range(7):
            detector.record_lag(20.0 + i)

        hist_all = detector.get_history()
        self.assertEqual(hist_all.max_history, 4)
        self.assertEqual(hist_all.total_incidents, 7)
        self.assertEqual(hist_all.returned_records, 4)
        self.assertEqual(len(hist_all.incidents), 4)

        hist_limited = detector.get_history(limit=2)
        self.assertEqual(hist_limited.returned_records, 2)

    def test_simulated_event_loop_lag_detection(self):
        async def run_sim():
            detector = EventLoopBlockingDetector(
                thresholds=BlockingThresholds(
                    warning_ms=30.0,
                    critical_ms=120.0,
                    sample_interval_ms=20.0,
                )
            )
            detector.start()
            try:
                # Allow one normal tick, then block the event loop synchronously
                await asyncio.sleep(0.05)
                time.sleep(0.08)
                await asyncio.sleep(0.05)
            finally:
                await detector.stop()

            status = detector.get_status()
            self.assertGreaterEqual(status.total_samples, 2)
            self.assertGreaterEqual(status.incident_count, 1)
            self.assertGreaterEqual(status.max_observed_lag_ms, 30.0)

        asyncio.run(run_sim())

    def test_api_endpoints_blocking(self):
        async def run_checks():
            blocking_detector.record_lag(75.0)
            status_res = await main.get_blocking_status()
            self.assertEqual(status_res.status, "warning")
            self.assertEqual(status_res.incident_count, 1)

            hist_res = await main.get_blocking_history(limit=5)
            self.assertEqual(hist_res.returned_records, 1)

            with self.assertRaises(HTTPException):
                await main.get_blocking_history(limit=0)

        asyncio.run(run_checks())


if __name__ == "__main__":
    unittest.main()

