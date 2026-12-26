"""Verify the direct Android payment picker matches the currency dialog's UX."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SUBSCRIPTION = ROOT / "android" / "app" / "src" / "direct" / "java" / "com" / "pomp" / "hskai" / "feature" / "subscription"


class PaymentMethodDialogContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = (SUBSCRIPTION / "SubscriptionCheckoutHost.kt").read_text(encoding="utf-8")
        cls.model = (SUBSCRIPTION / "SubscriptionCheckoutViewModel.kt").read_text(encoding="utf-8")
        cls.modal = (ROOT / "android/app/src/main/java/com/pomp/hskai/core/design/components/HskModal.kt").read_text(encoding="utf-8").split(
            "fun HskCenteredModal(", 1
        )[1].split("fun HskModalBadge(", 1)[0]

    def test_payment_method_and_country_are_centered_without_a_second_currency_picker(self):
        # The ViewModel owns the derived currency: choosing a card country
        # automatically selects its currency. The old separate currency
        # picker no longer exists and should not be required by this test.
        dialog = self.host.split("private fun PaymentMethodDialog(", 1)[1].split("private fun PayContent(", 1)[0]
        country = self.host.split("if (state.regionDialogOpen && !state.loading &&", 1)[1].split(
            "// Optional: only for users who want to change the default bank/wallet.", 1
        )[0]
        for block in (dialog, country):
            self.assertIn("HskCenteredModal(", block)
            self.assertIn("body = {", block)
            self.assertNotIn("ModalBottomSheet", block)
        # Centering, viewport bounds and platform dismissal belong to the shared
        # container after extraction; the call sites still own checkout state.
        for token in (
            "Dialog(", "usePlatformDefaultWidth = false",
            "contentAlignment = Alignment.Center", ".widthIn(max = maxWidth)",
            ".heightIn(max = maxHeight * 0.92f)", "RoundedCornerShape(24.dp)",
            "dismissOnBackPress = dismissOnBackPress",
            "dismissOnClickOutside = dismissOnClickOutside",
        ):
            self.assertIn(token, self.modal)
        self.assertIn("PaymentMethodsContent(state, copy, onBank, onMethod)", dialog)
        self.assertIn("onDismissRequest = onDismiss", dialog)
        self.assertIn("onCloseClick = onDismiss", dialog)
        self.assertIn("RegionContent(", country)
        self.assertIn("onDismissRequest = model::dismissRegionSelector", country)
        self.assertIn("dismissOnBackPress = !state.regionDialogRequired", country)
        self.assertIn("dismissOnClickOutside = !state.regionDialogRequired", country)
        self.assertIn("onCloseClick = if (!state.regionDialogRequired) model::dismissRegionSelector else null", country)
        self.assertIn("onRegion = { region ->", country)
        self.assertIn("model.chooseRegion(region)", country)
        self.assertIn("selectedRegion = region", country)
        self.assertNotIn("private fun CurrencyPreferenceDialog(", self.host)
        self.assertIn('else -> "USD"', self.model)
        self.assertIn("HskSceneSurface(modifier = Modifier.fillMaxSize())", self.host)

    def test_checkout_country_is_cleared_at_existing_account_boundaries(self):
        application = (ROOT / "android/app/src/main/java/com/pomp/hskai/HskAiApplication.kt").read_text(encoding="utf-8")
        for hook, end in (("onSessionCleared = {", "onSessionReplacing = {"),
                          ("onSessionReplacing = {", "onSessionLinked = {")):
            block = application.split(hook, 1)[1].split(end, 1)[0]
            self.assertIn("appSettings.clearPaymentRegion()", block)

    def test_inline_method_step_keeps_its_title_after_modal_extraction(self):
        step = self.host.split("CheckoutStep.METHOD -> {", 1)[1].split("CheckoutStep.PAY ->", 1)[0]
        self.assertIn("copy.getString(R.string.sub_method)", step)
        self.assertIn("PaymentMethodsContent(state, copy,", step)
        self.assertLess(step.index("R.string.sub_method"), step.index("PaymentMethodsContent("))
        choices = self.host.split("private fun PaymentMethodsContent(", 1)[1].split("private fun PayContent(", 1)[0]
        self.assertNotIn("R.string.sub_method", choices)

    def test_method_selection_is_optional_and_quote_follows_plan_continue(self):
        self.assertIn("listOf(CheckoutStep.PLANS, CheckoutStep.PAY)", self.model)
        self.assertIn("model.chooseBank(bank); methodOpen = false", self.host)
        self.assertIn("model.chooseMethod(method); methodOpen = false", self.host)
        self.assertIn("CheckoutStep.PLANS ->", self.model)
        self.assertIn("loadQuote()", self.model)

    def test_payment_choices_are_limited_to_priced_plan_and_region(self):
        self.assertRegex(self.host, r"availablePaymentOptions\(\s*state\.region,\s*state\.plan,\s*state\.overview\?\.prices\.orEmpty\(\)\s*\)")
        self.assertIn('if (region == "cn") CHINA_METHODS.filter { prices[it]?.containsKey(plan) == true }', self.model)
        self.assertIn('else if (region == "tj" && prices["visa"]?.containsKey(plan) == true) CARD_BANKS', self.model)


class FlavorParityCheckoutGuardTests(unittest.TestCase):
    def test_local_proof_name_is_not_a_shared_function_dependency(self):
        spec = importlib.util.spec_from_file_location(
            "check_flavor_parity", ROOT / "android/tools/check_flavor_parity.py"
        )
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)
            for flavour in ("main", "direct", "play"):
                (src / flavour).mkdir()
            direct = src / "direct" / "Checkout.kt"
            play = src / "play" / "Checkout.kt"
            main = src / "main" / "Shared.kt"
            direct.write_text("fun reporter() { fun proof() = 1 }")
            with patch.object(guard, "SRC", src):
                main.write_text("fun screen() { val proof = 1; println(proof) }")
                self.assertEqual(guard.main(), 0)
                # A real missing call/reference/import must still fail.
                for reference in (
                    "fun screen() { proof() }",
                    "fun screen() { proof<Int>() }",
                    "fun screen() { proof { 1 } }",
                    "fun screen() { val callback = ::proof }",
                    "import example.proof as checkProof",
                ):
                    with self.subTest(reference=reference):
                        main.write_text(reference)
                        self.assertEqual(guard.main(), 1)
                direct.write_text("fun proof(value: Int) = value")
                play.write_text("fun proof(other: Int) = other")
                main.write_text("fun screen() { proof(value = 1) }")
                self.assertEqual(guard.main(), 1)
                play.write_text("fun proof(value: Int) = value")
                self.assertEqual(guard.main(), 0)
                direct.write_text("class proof()")
                play.unlink()
                main.write_text("fun screen(value: proof) = value")
                self.assertEqual(guard.main(), 1)


if __name__ == "__main__":
    unittest.main()
