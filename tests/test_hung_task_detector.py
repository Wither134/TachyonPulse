import asyncio
from datetime import datetime, timedelta, timezone
import unittest

from fastapi import HTTPException

import main
from profiler.hung_task_detector import (
    TaskProgressObserver,
    detect_hung_tasks,
    progress_observer,
)


def _iso_seconds_ago(seconds: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat()


class TestHungTaskDetector(unittest.TestCase):
    def setUp(self):
        progress_observer.reset()

    def test_empty_task_collection(self):
        res = detect_hung_tasks({"tasks": []}, threshold_seconds=30.0)
        self.assertEqual(res.active_task_count, 0)
        self.assertEqual(res.potentially_stalled_count, 0)
        self.assertEqual(res.tasks, [])
        self.assertEqual(res.warnings, [])

    def test_normal_pending_task_below_threshold(self):
        payload = {
            "tasks": [
                {
                    "task_id": 101,
                    "task_name": "worker-1",
                    "coroutine": "handle_request",
                    "status": "pending",
                    "created_at": _iso_seconds_ago(5.0),
                    "elapsed_ms": 5000.0,
                    "last_progress_at": _iso_seconds_ago(5.0),
                    "stack_depth": 1,
                    "stack": [{"file": "app.py", "line": 10, "function": "handle_request", "code": "await sleep()"}],
                }
            ]
        }
        res = detect_hung_tasks(payload, threshold_seconds=30.0, observer=None)
        self.assertEqual(res.active_task_count, 1)
        self.assertEqual(res.potentially_stalled_count, 0)
        self.assertEqual(res.tasks, [])

    def test_task_exceeding_threshold_with_stale_progress(self):
        payload = {
            "tasks": [
                {
                    "task_id": 102,
                    "task_name": "stalled-worker",
                    "coroutine": "fetch_remote",
                    "status": "pending",
                    "created_at": _iso_seconds_ago(45.0),
                    "elapsed_ms": 45000.0,
                    "last_progress_at": _iso_seconds_ago(40.0),
                    "stack_depth": 1,
                    "current_function": "fetch_remote",
                    "current_file": "worker.py",
                    "current_line": 22,
                    "stack": [{"file": "worker.py", "line": 22, "function": "fetch_remote", "code": "await sock.recv()"}],
                }
            ]
        }
        res = detect_hung_tasks(payload, threshold_seconds=30.0, observer=None)
        self.assertEqual(res.active_task_count, 1)
        self.assertEqual(res.potentially_stalled_count, 1)
        task = res.tasks[0]
        self.assertEqual(task.task_id, 102)
        self.assertEqual(task.classification, "potentially_stalled")
        self.assertGreater(task.age_seconds, 30.0)
        self.assertGreater(task.stalled_seconds, 30.0)
        self.assertEqual(len(task.stack), 1)

    def test_old_task_with_recent_progress_not_flagged(self):
        payload = {
            "tasks": [
                {
                    "task_id": 103,
                    "task_name": "long-running-healthy",
                    "coroutine": "stream_events",
                    "status": "pending",
                    "created_at": _iso_seconds_ago(120.0),
                    "elapsed_ms": 120000.0,
                    "last_progress_at": _iso_seconds_ago(2.0),
                    "stack_depth": 1,
                }
            ]
        }
        res = detect_hung_tasks(payload, threshold_seconds=30.0, observer=None)
        self.assertEqual(res.active_task_count, 1)
        self.assertEqual(res.potentially_stalled_count, 0)

    def test_missing_creation_timestamp_handled_safely(self):
        payload = {
            "tasks": [
                {
                    "task_id": 104,
                    "task_name": "preexisting-task",
                    "coroutine": "accept_loop",
                    "status": "pending",
                    "created_at": None,
                    "elapsed_ms": None,
                    "last_progress_at": _iso_seconds_ago(50.0),
                }
            ]
        }
        res = detect_hung_tasks(payload, threshold_seconds=30.0, observer=None)
        self.assertEqual(res.active_task_count, 1)
        self.assertEqual(res.potentially_stalled_count, 0)
        self.assertTrue(any("missing creation timestamps" in w for w in res.warnings))

    def test_missing_progress_info_not_flagged_by_age_alone(self):
        payload = {
            "tasks": [
                {
                    "task_id": 105,
                    "task_name": "old-without-progress",
                    "coroutine": "background_loop",
                    "status": "pending",
                    "created_at": _iso_seconds_ago(90.0),
                    "elapsed_ms": 90000.0,
                    "last_progress_at": None,
                }
            ]
        }
        res = detect_hung_tasks(payload, threshold_seconds=30.0, observer=None)
        self.assertEqual(res.active_task_count, 1)
        self.assertEqual(res.potentially_stalled_count, 0)
        self.assertTrue(any("do not yet have observed progress timestamps" in w for w in res.warnings))

    def test_completed_and_cancelled_tasks_excluded(self):
        payload = {
            "tasks": [
                {
                    "task_id": 106,
                    "task_name": "done-task",
                    "coroutine": "job",
                    "status": "done",
                    "elapsed_ms": 90000.0,
                    "last_progress_at": _iso_seconds_ago(90.0),
                },
                {
                    "task_id": 107,
                    "task_name": "cancelled-task",
                    "coroutine": "job",
                    "status": "cancelled",
                    "elapsed_ms": 90000.0,
                    "last_progress_at": _iso_seconds_ago(90.0),
                },
            ]
        }
        res = detect_hung_tasks(payload, threshold_seconds=30.0, observer=None)
        self.assertEqual(res.active_task_count, 0)
        self.assertEqual(res.potentially_stalled_count, 0)

    def test_invalid_threshold_raises(self):
        with self.assertRaises(ValueError):
            detect_hung_tasks({"tasks": []}, threshold_seconds=0)
        with self.assertRaises(ValueError):
            detect_hung_tasks({"tasks": []}, threshold_seconds=-5)

    def test_observer_tracks_stack_progress_across_checks(self):
        obs = TaskProgressObserver()
        t_old = _iso_seconds_ago(60.0)
        last_prog, unchanged = obs.observe(200, ("a.py", 10, "fn", 2), t_old)
        self.assertIsNone(last_prog)
        self.assertEqual(unchanged, t_old)

        # Same stack later -> unchanged_since stays t_old
        t_now = datetime.now(timezone.utc).isoformat()
        last_prog2, unchanged2 = obs.observe(200, ("a.py", 10, "fn", 2), t_now)
        self.assertIsNone(last_prog2)
        self.assertEqual(unchanged2, t_old)

        # Stack changes -> progress timestamp updated
        last_prog3, unchanged3 = obs.observe(200, ("a.py", 15, "fn", 2), t_now)
        self.assertEqual(last_prog3, t_now)
        self.assertEqual(unchanged3, t_now)

    def test_api_endpoint_hung_tasks(self):
        async def run_checks():
            res = await main.get_hung_tasks(threshold_seconds=30.0)
            self.assertEqual(res.threshold_seconds, 30.0)
            self.assertGreaterEqual(res.active_task_count, 1)
            self.assertGreaterEqual(res.potentially_stalled_count, 0)

            with self.assertRaises(HTTPException):
                await main.get_hung_tasks(threshold_seconds=0)

        asyncio.run(run_checks())


if __name__ == "__main__":
    unittest.main()

