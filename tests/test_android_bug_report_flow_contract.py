"""Regression guardrails for the Android shake-to-report UX and screenshot flow."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / "android/app/src/main/java/com/pomp/hskai"


class AndroidBugReportFlowContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = (ANDROID / "MainActivity.kt").read_text(encoding="utf-8")
        cls.form = (ANDROID / "feature/feedback/BugReportDialog.kt").read_text(encoding="utf-8")
        cls.intro = (ANDROID / "feature/feedback/BugReportIntroSheet.kt").read_text(encoding="utf-8")
        cls.capture = (ANDROID / "feature/feedback/ReportScreenCapture.kt").read_text(encoding="utf-8")
        cls.profile = (ANDROID / "feature/profile/ProfileScreen.kt").read_text(encoding="utf-8")
        cls.assistant = (ANDROID / "feature/assistant/AssistantHost.kt").read_text(encoding="utf-8")
        cls.modal = (ANDROID / "core/design/components/HskModal.kt").read_text(encoding="utf-8")

    def test_shake_confirmation_precedes_report_form(self):
        self.assertIn("bugReportIntroVisible = true", self.main)
        self.assertIn("BugReportIntroSheet(", self.main)
        self.assertIn("onContinue = {", self.main)
        self.assertIn("bugReportOpen = true", self.main)
        self.assertIn("ShakeToReport(", self.main)
        self.assertIn("enabled = shakeToReportEnabled &&", self.main)
        self.assertIn("onShakeChanged", self.intro)

    def test_initial_sheet_stays_visible_during_capture_and_has_fallback(self):
        self.assertLess(
            self.main.index("bugReportIntroVisible = true"),
            self.main.index("val snapshot = captureReportScreen(bugReportRootView)"),
        )
        self.assertIn("loading = bugReportCapturing", self.main)
        self.assertIn("enabled = !loading", self.intro)
        self.assertIn("CircularProgressIndicator(", self.intro)
        self.assertIn("if (!bugReportCapturing) {", self.main)
        self.assertIn("captureGeneration == introCaptureGeneration", self.main)
        self.assertIn("PixelCopy.request(", self.capture)
        self.assertIn("root.draw(canvas)", self.capture)
        self.assertIn("FLAG_SECURE", self.capture)
        self.assertIn("val screenshot = captureReportScreen(visibleDialogView)", self.profile)

    def test_existing_bug_report_defaults_screenshot_on_and_ai_report_defaults_off(self):
        self.assertIn('val aiContentReport = screen == "ai_assistant" || screen == "ai_voice"', self.form)
        self.assertIn('var attachScreenshot by remember(screen) { mutableStateOf(!aiContentReport) }', self.form)
        self.assertIn("initialDescription: String = \"\"", self.form)
        self.assertIn("checked = attachScreenshot", self.form)
        self.assertIn("onCheckedChange", self.form)
        self.assertIn("screenshotDataUrl = encoded.orEmpty()", self.form)
        self.assertIn('picker.launch("image/*")', self.form)

    def test_ai_report_is_in_per_answer_more_menu_with_working_copy_share(self):
        self.assertIn('AssistantAnswerActions(\n                                                    turn = turn,', self.assistant)
        self.assertIn("onReport = { reportTurn = turn }", self.assistant)
        self.assertNotIn("onClick = { reportTurn = turn }", self.assistant)
        self.assertNotIn("TextButton(onClick = { reportTurn", self.assistant)
        actions = self.assistant.split("private fun AssistantAnswerActions(", 1)[1].split(
            "private fun AssistantAnswerBubble(", 1
        )[0]
        self.assertIn("clipboard.setText(AnnotatedString(turn.text))", actions)
        self.assertIn("Intent(Intent.ACTION_SEND)", actions)
        self.assertIn("putExtra(Intent.EXTRA_TEXT, turn.text)", actions)
        self.assertIn("Intent.createChooser(send,", actions)
        self.assertIn("Icons.Default.ContentCopy", actions)
        self.assertIn("Icons.Default.Share", actions)
        self.assertIn("Icons.Default.MoreHoriz", actions)
        self.assertIn("DropdownMenu(", actions)
        self.assertIn("R.string.assistant_report_answer", actions)
        self.assertIn("menuExpanded = false\n                        onReport()", actions)
        self.assertGreaterEqual(actions.count("Modifier.size(48.dp)"), 3)
        self.assertIn("remember(turn.clientMessageId)", actions)
        self.assertIn('if (aiContentReport) R.string.assistant_report_answer', self.form)
        self.assertIn('screen = "ai_assistant"', self.assistant)
        self.assertIn("turn.clientMessageId.take(80)", self.assistant)
        self.assertIn("turn.text.take(350)", self.assistant)
        for locale in ("values", "values-ru", "values-tg"):
            original = (ROOT / "localization/android/main" / locale / "play_policy.xml").read_text(encoding="utf-8")
            bundled = (ROOT / "android/app/src/main/res" / locale / "play_policy.xml").read_text(encoding="utf-8")
            self.assertEqual(original, bundled)
            self.assertIn('name="assistant_more_actions"', original)

    def test_success_requires_server_ok_and_closes_entire_report(self):
        self.assertIn("sent = response is ApiResult.Success && response.value.ok", self.form)
        self.assertIn("failed = !sent", self.form)
        success = self.form.split("\n    if (sent) {", 1)[1].split("\n    HskCenteredModal(", 1)[0]
        self.assertIn("HskCenteredModal(", success)
        self.assertIn("R.string.bug_report_thanks_title", success)
        self.assertIn("tone = HskModalTone.SUCCESS", success)
        self.assertIn("centeredHeader = true", success)
        self.assertIn("onDismissRequest = onDismiss", success)
        self.assertIn("return", success)
        effect = self.form.split("LaunchedEffect(sent) {", 1)[1].split("val picker =", 1)[0]
        for token in ("if (sent)", "focusManager.clearFocus(force = true)",
                      "keyboardController?.hide()", "delay(1200)", "onDismiss()"):
            self.assertIn(token, effect)
        self.assertLess(effect.index("delay(1200)"), effect.index("onDismiss()"))
        for locale in ("values", "values-ru", "values-tg"):
            strings = (ROOT / "android/app/src/main/res" / locale / "strings.xml").read_text(encoding="utf-8")
            self.assertIn('name="bug_report_thanks_title"', strings)

    def test_fixed_send_action_is_not_inside_scroll_column(self):
        body, footer = self.form.split("        body = {", 1)[1].split("        footer = {", 1)
        self.assertNotIn("HskModalPrimaryButton(", body)
        self.assertIn("HskModalPrimaryButton(", footer)
        self.assertIn("enabled = description.trim().length >= 5 && !busy", footer)
        self.assertIn("loading = busy", footer)
        self.assertIn("if (busy || sent) return@HskModalPrimaryButton", footer)
        container = self.modal.split("fun HskCenteredModal(", 1)[1].split("fun HskModalBadge(", 1)[0]
        scroll_body, pinned_footer = container.split("                        if (body != null) {", 1)[1].split("                        if (footer != null) {", 1)
        self.assertIn(".verticalScroll(scrollState)", scroll_body)
        self.assertIn("content = body", scroll_body)
        self.assertIn("content = footer", pinned_footer)
        self.assertNotIn(".verticalScroll(", pinned_footer)
        self.assertIn(".defaultMinSize(minHeight = 52.dp)", self.modal.split("fun HskModalPrimaryButton(", 1)[1])
        self.assertIn("adjustResize = true", self.form)
        self.assertIn(".imePadding()", container)
        self.assertIn("SOFT_INPUT_ADJUST_RESIZE", container)
        for token in ("dismissOnBackPress = !busy", "dismissOnClickOutside = !busy",
                      "closeEnabled = !busy", "onDismissRequest = { if (!busy) onDismiss() }"):
            self.assertIn(token, self.form)


if __name__ == "__main__":
    unittest.main()
