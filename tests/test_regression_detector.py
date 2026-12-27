import asyncio
import unittest

import main
from profiler.regression_detector import (
    BaselineRecord,
    MetricSnapshot,
    RegressionThresholds,
    analyze_regressions,
    baseline_store,
)


def _baseline(
    cpu=20.0,
    mem=100.0,
    threads=8,
    async_tasks=10,
    overhead=1.0,
    sample_count=1,
) -> BaselineRecord:
    return BaselineRecord(
        captured_at="2026-12-27T17:00:00+00:00",
        sample_count=sample_count,
        metrics=MetricSnapshot(
            process_cpu_percent=cpu,
            process_memory_mb=mem,
            thread_count=threads,
            active_async_tasks=async_tasks,
            profiler_overhead_ms=overhead,
        ),
    )


class TestRegressionDetector(unittest.TestCase):
    def setUp(self):
        baseline_store.clear()

    def test_normal_performance_no_regression(self):
        base = _baseline()
        current = MetricSnapshot(
            process_cpu_percent=21.0,
            process_memory_mb=105.0,
            thread_count=8,
            active_async_tasks=11,
            profiler_overhead_ms=1.1,
        )
        res = analyze_regressions(current, base)
        self.assertEqual(res.status, "ok")
        self.assertEqual(res.severity, "none")
        self.assertEqual(res.potential_regressions, [])
        self.assertIn("No potential regressions", res.summary)

    def test_cpu_regression(self):
        base = _baseline(cpu=20.0)
        current = MetricSnapshot(
            process_cpu_percent=30.0,  # +50% (> 20%)
            process_memory_mb=100.0,
            thread_count=8,
            active_async_tasks=10,
            profiler_overhead_ms=1.0,
        )
        res = analyze_regressions(current, base)
        self.assertEqual(res.status, "potential_regression")
        self.assertEqual(len(res.potential_regressions), 1)
        alert = res.potential_regressions[0]
        self.assertEqual(alert.metric, "process_cpu_percent")
        self.assertEqual(alert.percent_increase, 50.0)
        self.assertEqual(res.severity, "high")

    def test_memory_regression(self):
        base = _baseline(mem=100.0)
        current = MetricSnapshot(
            process_cpu_percent=20.0,
            process_memory_mb=120.0,  # +20% (> 15%)
            thread_count=8,
            active_async_tasks=10,
            profiler_overhead_ms=1.0,
        )
        res = analyze_regressions(current, base)
        self.assertEqual(res.status, "potential_regression")
        self.assertEqual([a.metric for a in res.potential_regressions], ["process_memory_mb"])
        self.assertEqual(res.severity, "low")

    def test_thread_count_increase(self):
        base = _baseline(threads=8)
        current = MetricSnapshot(
            process_cpu_percent=20.0,
            process_memory_mb=100.0,
            thread_count=12,  # +50% (> 25%)
            active_async_tasks=10,
            profiler_overhead_ms=1.0,
        )
        res = analyze_regressions(current, base)
        self.assertEqual(res.status, "potential_regression")
        self.assertEqual([a.metric for a in res.potential_regressions], ["thread_count"])
        self.assertEqual(res.severity, "high")

    def test_async_task_increase(self):
        base = _baseline(async_tasks=10)
        current = MetricSnapshot(
            process_cpu_percent=20.0,
            process_memory_mb=100.0,
            thread_count=8,
            active_async_tasks=15,  # +50% (> 30%)
            profiler_overhead_ms=1.0,
        )
        res = analyze_regressions(current, base)
        self.assertEqual(res.status, "potential_regression")
        self.assertEqual([a.metric for a in res.potential_regressions], ["active_async_tasks"])
        self.assertEqual(res.severity, "medium")

    def test_overhead_increase(self):
        base = _baseline(overhead=1.0)
        current = MetricSnapshot(
            process_cpu_percent=20.0,
            process_memory_mb=100.0,
            thread_count=8,
            active_async_tasks=10,
            profiler_overhead_ms=1.3,  # +30% (> 20%)
        )
        res = analyze_regressions(current, base)
        self.assertEqual(res.status, "potential_regression")
        self.assertEqual([a.metric for a in res.potential_regressions], ["profiler_overhead_ms"])
        self.assertEqual(res.severity, "medium")

    def test_missing_baseline(self):
        current = MetricSnapshot(process_cpu_percent=50.0)
        res = analyze_regressions(current, None)
        self.assertFalse(res.baseline_available)
        self.assertEqual(res.status, "no_baseline")
        self.assertEqual(res.severity, "none")
        self.assertEqual(res.potential_regressions, [])

    def test_missing_metrics(self):
        base = _baseline()
        current = MetricSnapshot(
            process_cpu_percent=None,
            process_memory_mb=100.0,
            thread_count=None,
            active_async_tasks=10,
            profiler_overhead_ms=1.0,
        )
        res = analyze_regressions(current, base)
        self.assertEqual(res.status, "ok")
        self.assertEqual(res.potential_regressions, [])
        skipped_names = {s.metric for s in res.skipped_metrics}
        self.assertEqual(skipped_names, {"process_cpu_percent", "thread_count"})

    def test_zero_baseline_values_no_false_alert(self):
        base = _baseline(cpu=0.0, overhead=0.0)
        current = MetricSnapshot(
            process_cpu_percent=25.0,
            process_memory_mb=100.0,
            thread_count=8,
            active_async_tasks=10,
            profiler_overhead_ms=2.0,
        )
        res = analyze_regressions(current, base)
        self.assertEqual(res.status, "ok")
        self.assertEqual(res.potential_regressions, [])
        reasons = {s.metric: s.reason for s in res.skipped_metrics}
        self.assertEqual(reasons["process_cpu_percent"], "zero_or_nonpositive_baseline")
        self.assertEqual(reasons["profiler_overhead_ms"], "zero_or_nonpositive_baseline")

    def test_insufficient_samples(self):
        base = _baseline(sample_count=1)
        current = MetricSnapshot(process_cpu_percent=99.0)
        res = analyze_regressions(current, base, sample_count=1, min_samples=3)
        self.assertEqual(res.status, "insufficient_samples")
        self.assertEqual(res.severity, "none")
        self.assertEqual(res.potential_regressions, [])

    def test_endpoint_baseline_and_regression_flow(self):
        async def run_flow():
            before = await main.get_regression_baseline()
            self.assertFalse(before.baseline_available)

            captured = await main.capture_regression_baseline()
            self.assertTrue(captured.baseline_available)
            self.assertIsNotNone(captured.baseline)

            after = await main.get_regression_baseline()
            self.assertTrue(after.baseline_available)

            analysis = await main.check_regressions()
            self.assertTrue(analysis.baseline_available)
            self.assertIn(analysis.status, ("ok", "potential_regression"))

        asyncio.run(run_flow())


if __name__ == "__main__":
    unittest.main()

