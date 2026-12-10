"""CI must retain its test failures while collecting synthetic visual evidence."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / ".github/actions/android-flow-regressions/run-with-reports.sh"


class AndroidFlowReportCaptureTests(unittest.TestCase):
    def run_capture(self, test_status, capture_status):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            adb = root / "adb"
            adb.write_text(f"#!/bin/sh\nprintf called > capture-called\nexit {capture_status}\n")
            adb.chmod(0o755)
            result = subprocess.run(
                ["bash", str(SCRIPT), "direct", "bash", "-c", f"exit {test_status}"],
                cwd=root, env={**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"]},
                capture_output=True,
            )
            diagnostics = root / "app/build/reports/androidTests/inbox-direct/host-diagnostics.txt"
            return result.returncode, (root / "capture-called").exists(), diagnostics.exists()

    def test_success_keeps_screenshots(self):
        self.assertEqual(self.run_capture(0, 0), (0, True, False))

    def test_failed_test_still_collects_evidence_and_stays_failed(self):
        self.assertEqual(self.run_capture(7, 0), (7, True, True))

    def test_capture_cannot_mask_the_original_failure(self):
        self.assertEqual(self.run_capture(7, 4), (7, True, True))

    def test_missing_screenshots_are_not_a_successful_visual_check(self):
        self.assertEqual(self.run_capture(0, 4), (4, True, True))
