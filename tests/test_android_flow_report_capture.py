"""CI must retain its test failures while collecting synthetic visual evidence."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / ".github/actions/android-flow-regressions/run-with-reports.sh"


class AndroidFlowReportCaptureTests(unittest.TestCase):
    def test_learning_loop_client_and_interruption_cases_run_in_both_flavors(self):
        action = SCRIPT.with_name("action.yml").read_text()
        suites = re.findall(
            r"run-with-reports\.sh (direct|play) [^\n]*"
            r"-Pandroid\.testInstrumentationRunnerArguments\.class=([^\s]+)", action,
        )
        self.assertCountEqual([flavor for flavor, _ in suites], ["direct", "play"])
        required = {
            "com.pomp.hskai.feature.lesson.LessonLearningLoopUiTest",
            "com.pomp.hskai.feature.lesson.LearningLoopLeaseGuardTest",
            "com.pomp.hskai.feature.lesson.LessonStreakCelebrationTest",
            "com.pomp.hskai.feature.profile.ProfileLearningWordsTest",
        }
        for flavor, selected in suites:
            with self.subTest(flavor=flavor):
                self.assertFalse(required - set(selected.split(",")),
                                 "Compiled Learning Loop tests must also execute in CI and release gates")

    def run_capture(self, test_status, capture_status, *, offline_once=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            adb = root / "adb"
            adb.write_text(
                "#!/bin/sh\nprintf called > capture-called\nprintf '%s\\n' \"$*\" >> adb-calls\n"
                + (
                    'case "$*" in\n'
                    '"get-state") if [ ! -f reconnected ]; then echo "error: device offline" >&2; exit 1; fi; echo device; exit 0;;\n'
                    '"reconnect offline") touch reconnected; exit 0;;\n'
                    '"wait-for-device") test -f reconnected; exit $?;;\n'
                    'pull*) if [ ! -f reconnected ]; then exit 1; fi;;\n'
                    'esac\n' if offline_once else ""
                ) +
                'case "$*" in\n'
                '"shell dumpsys window displays")\n'
                "  printf '  mCurrentFocus=Window{synthetic-fixture}\\n  mFocusedApp=ActivityRecord{synthetic-fixture}\\n  unrelated_window_details=omit-me\\n';;\n"
                '"shell dumpsys power")\n'
                "  printf '  mWakefulness=Awake\\n  mStayOn=true\\n  unrelated_power_details=omit-me\\n';;\n"
                f"esac\nexit {capture_status}\n"
            )
            adb.chmod(0o755)
            timeout = root / "timeout"
            timeout.write_text('#!/bin/sh\nshift\nexec "$@"\n')
            timeout.chmod(0o755)
            result = subprocess.run(
                ["bash", str(SCRIPT), "direct", "bash", "-c", f"exit {test_status}"],
                cwd=root, env={**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"]},
                capture_output=True,
            )
            diagnostics = root / "app/build/reports/androidTests/inbox-direct/host-diagnostics.txt"
            self.adb_calls = (root / "adb-calls").read_text().splitlines()
            return (result.returncode, (root / "capture-called").exists(), diagnostics.exists(),
                    diagnostics.read_text() if diagnostics.exists() else "")

    def test_success_keeps_screenshots(self):
        self.assertEqual(self.run_capture(0, 0)[:3], (0, True, False))

    def test_failed_test_still_collects_evidence_and_stays_failed(self):
        self.assertEqual(self.run_capture(7, 0)[:3], (7, True, True))

    def test_capture_cannot_mask_the_original_failure(self):
        self.assertEqual(self.run_capture(7, 4)[:3], (7, True, True))

    def test_missing_screenshots_are_not_a_successful_visual_check(self):
        self.assertEqual(self.run_capture(0, 4)[:3], (4, True, True))

    def test_post_test_offline_transport_recovers_before_collecting_required_images(self):
        self.assertEqual(self.run_capture(0, 0, offline_once=True)[:3], (0, True, False))
        self.assertIn("reconnect offline", self.adb_calls)
        self.assertEqual(sum(call.startswith("pull ") for call in self.adb_calls), 2)

    def test_transport_recovery_cannot_hide_a_test_or_capture_failure(self):
        self.assertEqual(self.run_capture(7, 0, offline_once=True)[:3], (7, True, True))
        self.assertEqual(self.run_capture(0, 4, offline_once=True)[:3], (4, True, True))

    def test_failure_retains_only_the_selected_window_and_power_fields(self):
        status, _, _, report = self.run_capture(7, 0)
        self.assertEqual(status, 7)
        self.assertIn("mCurrentFocus=Window{synthetic-fixture}", report)
        self.assertIn("mFocusedApp=ActivityRecord{synthetic-fixture}", report)
        self.assertIn("mWakefulness=Awake", report)
        self.assertIn("mStayOn=true", report)
        self.assertNotIn("unrelated_window_details", report)
        self.assertNotIn("unrelated_power_details", report)
