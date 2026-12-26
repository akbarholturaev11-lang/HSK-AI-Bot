"""Regression contracts for replacing duplicate in-page Back with Telegram BackButton.

Keep the in-page fallback when running outside an authenticated Telegram Mini App.
"""
import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"
COURSE = (STATIC / "course-v3.html").read_text(encoding="utf-8")
DICT = (STATIC / "hsk-lugat.html").read_text(encoding="utf-8")


class TelegramBackDedupTests(unittest.TestCase):
    def test_five_section_buttons_are_marked(self):
        buttons = re.findall(r'<button class="[^"]*hsk-native-back-duplicate[^"]*"[^>]*>', COURSE)
        self.assertEqual(len(buttons), 5, buttons)
        for callback in ("closeUserProfile()", "RECOG.close()", "PRON.close()",
                         "MIST.close()", "TEST.close()"):
            self.assertTrue(any(callback in button for button in buttons), callback)

    def test_two_dictionary_buttons_are_marked(self):
        buttons = re.findall(r'<button class="[^"]*hsk-native-back-duplicate[^"]*"[^>]*>', DICT)
        self.assertEqual(len(buttons), 2, buttons)
        self.assertIn('id="list-back-btn"', DICT)
        self.assertIn('id="back-btn"', DICT)

    def test_only_hide_when_native_telegram_back_is_bound(self):
        self.assertIn("html.hsk-telegram-back-active .hsk-native-back-duplicate{display:none!important}", COURSE)
        self.assertIn("html.hsk-telegram-back-active .hsk-native-back-duplicate,", DICT)
        for source in (COURSE, DICT):
            self.assertIn("tg.initData", source)
            self.assertIn("BackButton.onClick", source)
            self.assertIn("classList.toggle", source)
        self.assertIn("NavBack._telegramBackBound=true", COURSE)
        self.assertIn("can&&NavBack._telegramBackBound&&tg.initData", COURSE)
        self.assertIn("nativeBackBound=true", DICT)
        self.assertIn("html.hsk-embedded:not(.hsk-pwa-embedded) .hsk-native-back-duplicate{display:none!important}", DICT)
        self.assertIn("html.hsk-pwa-embedded .hsk-native-back-duplicate{display:flex!important}", DICT)

    def test_course_checkout_preserves_safe_return_context(self):
        self.assertIn('function courseCheckoutReturnParams()', COURSE)
        self.assertIn('q.set("return_to","course")', COURSE)
        self.assertIn('q.set("return_tab",', COURSE)
        self.assertIn('q.set("return_level",level)', COURSE)
        self.assertIn('courseCheckoutReturnParams().toString()', COURSE)
        self.assertIn('courseCheckoutReturnParams().forEach(function(value,key){q.set(key,value)})', COURSE)

    def test_subscription_header_back_goes_to_course_not_wizard(self):
        subscription = (STATIC / "subscription.html").read_text(encoding="utf-8")
        self.assertIn('PARAMS.get("return_to")==="course"', subscription)
        # Inside the course's Pro layer (NXT-019 8.2) the course owns BackButton.
        self.assertIn('if(!RETURN_TO_COURSE||!INIT_DATA||TG_CHECKOUT_EMBEDDED)return;', subscription)
        self.assertIn('back.onClick(returnToCourseFromCheckout)', subscription)
        self.assertIn('back.show();', subscription)
        self.assertIn('window.location.replace(courseReturnUrl())', subscription)
        self.assertIn('return (PWA_CHECKOUT_HOST?"/iphone-pwa/course":"/course-v3.html")+"?"+query.toString()', subscription)
        self.assertIn('const tab=["course","mashq","stories","voice","rating","profile"].includes(requestedTab)?requestedTab:"course";', subscription)
        self.assertIn('if(/^(?:hsk[1-4]|nhsk[1-3])$/.test(level||""))query.set("level",level)', subscription)
        # The wizard's own step-back button remains independent of Telegram's Back.
        self.assertIn('$("#backBtn").addEventListener("click",()=>setStep(state.step-1))', subscription)

    def test_existing_nested_navigation_and_gates_remain(self):
        self.assertIn('if(inner()){showHub();return}', COURSE)
        self.assertIn('if(reviewOpen()){closeReview();return}', COURSE)
        self.assertIn('if(SECTION&&SECTION.close)SECTION.close()', COURSE)
        self.assertIn('BLOCK:["#paywall.on","#levelup.on",".caa-ov.on",".caa-app.on"]', COURSE)
        self.assertIn("if(!strokeModal.classList.contains('hidden')){ closeStrokeOrder(); return; }", DICT)
        self.assertIn("if(!viewDetail.classList.contains('hidden')){ closeDetailView(); return; }", DICT)
        self.assertIn('goBackToStudy()', DICT)


if __name__ == "__main__":
    unittest.main()
