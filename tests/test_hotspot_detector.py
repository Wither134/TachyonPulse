import asyncio
import unittest

from fastapi import HTTPException

import main
from profiler.hotspot_detector import (
    CpuHotspotDetector,
    HotspotThresholds,
    hotspot_detector,
)


def _py_threads(*ids_and_names):
    return [
        {"thread_id": tid, "native_id": tid, "thread_name": name}
        for tid, name in ids_and_names
    ]


class TestCpuHotspotDetector(unittest.TestCase):
    def setUp(self):
        hotspot_detector.reset()

    def test_first_sample_without_comparison(self):
        detector = CpuHotspotDetector()
        res = detector.sample(
            process_cpu_percent=12.0,
            os_thread_times={1: 1.5, 2: 0.2},
            python_threads=_py_threads((1, "MainThread"), (2, "Worker-1")),
            sample_perf=100.0,
        )
        self.assertEqual(res.sampling_status, "initializing")
        self.assertEqual(res.hotspot_count, 0)
        self.assertEqual(res.hotspots, [])
        self.assertTrue(res.per_thread_cpu_available)
        self.assertTrue(all(t.cpu_percent is None for t in res.threads))

    def test_normal_and_zero_cpu_usage(self):
        detector = CpuHotspotDetector(
            thresholds=HotspotThresholds(thread_cpu_percent=50.0, process_cpu_percent=80.0)
        )
        py = _py_threads((1, "MainThread"), (2, "IdleThread"))
        detector.sample(
            process_cpu_percent=5.0,
            os_thread_times={1: 1.0, 2: 0.5},
            python_threads=py,
            sample_perf=10.0,
        )
        res = detector.sample(
            process_cpu_percent=0.0,
            os_thread_times={1: 1.05, 2: 0.5},  # 5% and 0% over 1.0s
            python_threads=py,
            sample_perf=11.0,
        )
        self.assertEqual(res.sampling_status, "active")
        self.assertEqual(res.hotspot_count, 0)
        self.assertFalse(res.process_hotspot)
        by_name = {t.thread_name: t for t in res.threads}
        self.assertEqual(by_name["MainThread"].cpu_percent, 5.0)
        self.assertEqual(by_name["IdleThread"].cpu_percent, 0.0)

    def test_high_cpu_usage_and_threshold_boundary(self):
        detector = CpuHotspotDetector(
            thresholds=HotspotThresholds(thread_cpu_percent=50.0, process_cpu_percent=80.0)
        )
        py = _py_threads((1, "MainThread"), (2, "HotWorker"))
        detector.sample(
            process_cpu_percent=10.0,
            os_thread_times={1: 1.0, 2: 2.0},
            python_threads=py,
            sample_perf=20.0,
        )
        # Thread 2 uses exactly 0.5s over 1.0s -> 50.0% (exact boundary)
        res = detector.sample(
            process_cpu_percent=80.0,
            os_thread_times={1: 1.1, 2: 2.5},
            python_threads=py,
            sample_perf=21.0,
        )
        self.assertEqual(res.sampling_status, "active")
        self.assertTrue(res.process_hotspot)
        self.assertEqual(res.hotspot_count, 1)
        self.assertEqual(res.hotspots[0].thread_name, "HotWorker")
        self.assertEqual(res.hotspots[0].cpu_percent, 50.0)
        self.assertEqual(res.hotspots[0].classification, "potential_hotspot")

    def test_disappearing_and_new_threads(self):
        detector = CpuHotspotDetector()
        detector.sample(
            process_cpu_percent=10.0,
            os_thread_times={1: 1.0, 2: 5.0},
            python_threads=_py_threads((1, "MainThread"), (2, "ShortLived")),
            sample_perf=30.0,
        )
        # Thread 2 disappeared; Thread 3 is new
        res = detector.sample(
            process_cpu_percent=12.0,
            os_thread_times={1: 1.1, 3: 0.4},
            python_threads=_py_threads((1, "MainThread"), (3, "NewWorker")),
            sample_perf=31.0,
        )
        names = {t.thread_name: t for t in res.threads}
        self.assertNotIn("ShortLived", names)
        self.assertIn("NewWorker", names)
        self.assertIsNone(names["NewWorker"].cpu_percent)
        self.assertEqual(names["MainThread"].cpu_percent, 10.0)

    def test_missing_per_thread_cpu_measurements(self):
        detector = CpuHotspotDetector()
        detector.sample(
            process_cpu_percent=15.0,
            os_thread_times=None,
            python_threads=[],
            sample_perf=40.0,
            use_live_os_threads=False,
        )
        res = detector.sample(
            process_cpu_percent=20.0,
            os_thread_times=None,
            python_threads=[],
            sample_perf=41.0,
            use_live_os_threads=False,
        )
        self.assertFalse(res.per_thread_cpu_available)
        self.assertEqual(res.sampling_status, "active")
        self.assertEqual(res.threads, [])
        self.assertTrue(any("unavailable" in w.lower() for w in res.warnings))

    def test_history_limits(self):
        detector = CpuHotspotDetector(max_history=3)
        py = _py_threads((1, "MainThread"))
        for i in range(6):
            detector.sample(
                process_cpu_percent=float(i),
                os_thread_times={1: float(i)},
                python_threads=py,
                sample_perf=50.0 + i,
            )
        hist_all = detector.get_history()
        self.assertEqual(hist_all.max_history, 3)
        self.assertEqual(hist_all.total_records, 3)
        self.assertEqual(len(hist_all.records), 3)

        hist_lim = detector.get_history(limit=2)
        self.assertEqual(hist_lim.total_records, 2)

    def test_api_endpoints_hotspots(self):
        async def run_checks():
            first = await main.get_hotspots()
            self.assertEqual(first.sampling_status, "initializing")
            await asyncio.sleep(0.05)
            second = await main.get_hotspots()
            self.assertEqual(second.sampling_status, "active")

            hist = await main.get_hotspots_history(limit=5)
            self.assertEqual(hist.total_records, 2)

            with self.assertRaises(HTTPException):
                await main.get_hotspots(thread_threshold=0)
            with self.assertRaises(HTTPException):
                await main.get_hotspots_history(limit=0)

        asyncio.run(run_checks())


if __name__ == "__main__":
    unittest.main()

