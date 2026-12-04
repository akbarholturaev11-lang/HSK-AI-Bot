"""Keep the PWA Lava cancellation confirmation localized and single-flight."""
import unittest
from pathlib import Path


HTML = Path("app/static/subscription.html").read_text(encoding="utf-8")


class SubscriptionCancelDialogContractTests(unittest.TestCase):
    def test_backdrop_label_comes_from_the_active_locale(self):
        dialog = HTML.split('id="lavaCancelDialog"', 1)[1].split(
            '<div class="qr-preview"', 1,
        )[0]
        self.assertNotIn('id="lavaCancelBackdrop" aria-label="Close"', dialog)
        confirmation = HTML.split("function confirmLava(message){", 1)[1].split(
            "async function cancelLavaRenewal()", 1,
        )[0]
        self.assertIn('setAttribute("aria-label",tr().close)', confirmation)
        self.assertIn("backButton.focus()", confirmation)

    def test_duplicate_cancel_prompts_do_not_issue_duplicate_requests(self):
        cancel = HTML.split("async function cancelLavaRenewal(){", 1)[1].split(
            "function renderLava(", 1,
        )[0]
        self.assertIn("state.busy||state.preview||lavaCancelPromptOpen", cancel)
        self.assertIn("finally{lavaCancelPromptOpen=false}", cancel)
