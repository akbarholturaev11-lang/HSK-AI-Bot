"""NXT-017 event-loop stall evidence: real blocking, no data in logs."""
import asyncio
import logging
import time
import unittest

from app.services.monitoring.loop_watchdog import LoopWatchdog, stack_summary


class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


def blocking_call_with_secret(token="do-not-log-this-value"):
    time.sleep(0.6)  # Synchronous work on the event-loop thread.
    return token


class LoopWatchdogTests(unittest.IsolatedAsyncioTestCase):
    def watchdog(self, **options):
        self.capture = Capture()
        log = logging.getLogger(f"test.loop_watchdog.{id(self)}")
        log.addHandler(self.capture)
        log.propagate = False
        return LoopWatchdog(stall_after=0.2, beat=0.02, log=log, **options)

    async def test_a_blocking_call_is_reported_with_its_code_location_and_length(self):
        dog = self.watchdog().start()
        await asyncio.sleep(0.1)
        blocking_call_with_secret()
        await asyncio.sleep(0.15)
        await dog.stop()
        stalled = [m for m in self.capture.messages if m.startswith("Event loop stalled")]
        resumed = [m for m in self.capture.messages if m.startswith("Event loop resumed")]
        self.assertEqual(len(stalled), 1, self.capture.messages)
        self.assertIn("blocking_call_with_secret", stalled[0])
        self.assertIn("tests/test_loop_watchdog.py:", stalled[0])
        self.assertEqual(len(resumed), 1)
        self.assertGreaterEqual(int(resumed[0].split("stalled_ms=")[1]), 400)
        # Code locations only: no argument values, locals or source text.
        joined = " ".join(self.capture.messages)
        self.assertNotIn("do-not-log-this-value", joined)
        self.assertNotIn("time.sleep(0.6)", joined)
        self.assertNotIn("/Users/", joined)

    async def test_a_responsive_loop_logs_nothing(self):
        dog = self.watchdog().start()
        for _ in range(10):
            await asyncio.sleep(0.03)
        await dog.stop()
        self.assertEqual(self.capture.messages, [])

    async def test_reports_are_rate_limited(self):
        dog = self.watchdog(max_reports_per_hour=1).start()
        await asyncio.sleep(0.05)
        for _ in range(2):
            time.sleep(0.35)
            await asyncio.sleep(0.1)
        await dog.stop()
        self.assertEqual(sum(m.startswith("Event loop stalled") for m in self.capture.messages), 1)


class SettingsTests(unittest.TestCase):
    def test_invalid_thresholds_are_refused(self):
        for stall_after, beat in ((0, 0.1), (0.1, 0), (0.1, 0.1), (0.05, 0.1)):
            with self.subTest(stall_after=stall_after, beat=beat), self.assertRaises(ValueError):
                LoopWatchdog(stall_after=stall_after, beat=beat)

    def test_stack_summary_uses_relative_locations(self):
        import sys
        summary = stack_summary(sys._getframe())
        self.assertTrue(summary.startswith("tests/test_loop_watchdog.py:"), summary)
        self.assertNotIn("/Users/", summary)


if __name__ == "__main__":
    unittest.main()
