"""ALR-15/16: the iPhone PWA host draws the same server moment (Chromium/WebKit, reduced motion)."""
import os
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.e2e.test_pwa_learning_parity import LearningPage
from tests.e2e.test_pwa_progressive_sections import ORIGIN

KEY = "ignite:2026-12-15"


class MomentPage(LearningPage):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.preferences = []
        self.data["progress"].update({
            "streak": 1, "local_date": "2026-12-15", "week_start": "2026-12-14",
            "week_activity_dates": ["2026-12-15"],
            "moment": {"kind": "ignite", "key": KEY, "trigger": "comeback", "previous_streak": 9,
                       "ask_goal": True, "goal": {"current": 7, "choices": [7, 14, 30, 50],
                                                  "xp": {"7": 35, "14": 140, "30": 210, "50": 350}}},
        })

    def serve(self, route):
        if urlsplit(route.request.url).path == "/api/v3/pwa/preferences":
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            body = route.request.post_data_json
            self.preferences.append(body)
            route.fulfill(json={"ok": True, "profile": {"streak_target_days": body.get("streak_target_days")}})
            return
        super().serve(route)


@pytest.mark.parametrize("lang,title,width,height", [
    ("uz", "Seriyangiz 30 barobar uzayadi!", 320, 568),
    ("ru", "Ваш ударный режим вырастет в 30 раз!", 390, 640),
    ("tj", "Силсилаи шумо 30 баробар дароз мешавад!", 430, 732),
])
def test_pwa_course_home_ignites_and_saves_the_goal_through_the_pwa_transport(lang, title, width, height, tmp_path):
    fixture = MomentPage(lang=lang)
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser, width)
            page.set_viewport_size({"width": width, "height": height})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"), timeout=7000)
            expect(page.locator("#lu-stage .mo")).to_be_visible()
            page.locator(".mo-hero").click()
            # Reduced motion: lit at once, the line in full, the button at once.
            expect(page.locator("#lu-stage .mo")).to_have_class(re.compile(r"\blit\b"))
            expect(page.locator(".mo-bubble")).not_to_be_empty()
            expect(page.locator("#lu-cta")).to_be_visible()
            page.locator("#lu-cta").click()
            expect(page.locator("#lu-cta")).to_be_in_viewport(ratio=1)
            expect(page.locator('.mo-opt[data-goal="7"]')).to_have_attribute("aria-checked", "true")
            page.locator('.mo-opt[data-goal="30"]').click()
            expect(page.locator(".mo-title")).to_have_text(title)
            expect(page.locator('.mo-opt[data-goal="30"]')).to_contain_text("+210 XP")
            expect(page.locator("#lu-cta")).to_be_in_viewport(ratio=1)
            page.screenshot(path=str(tmp_path / f"pwa_goal_{lang}.png"))
            page.locator("#lu-cta").click()
            expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
            assert [p["moment"]["action"] for p in fixture.preferences] == ["shown", "goal"]
            assert fixture.preferences[-1]["streak_target_days"] == 30
            # The PWA transport strips identity fields; only the learner's own choice is sent.
            assert all("initData" not in p for p in fixture.preferences)
            assert not errors
        finally:
            browser.close()


def test_pwa_course_home_offers_moment_when_the_bundle_finishes_after_the_map():
    fixture = MomentPage(lang="uz")
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                                    reduced_motion="reduce")
            errors, paths, held = [], [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: paths.append(urlsplit(request.url).path))
            page.route("**/*", fixture.serve)
            bundle = "**/course_v3_data/course-moments.js?*"
            def hold_bundle(route):
                held.append(route)

            page.route(bundle, hold_bundle)
            with page.expect_request(bundle):
                page.goto(ORIGIN + "/iphone-pwa/course?lang=uz&onboarded=1", wait_until="commit")
            # Force the real verified map to render before the optional script.
            page.wait_for_function("window.MAP?.authenticated && window.PWA_COURSE_USER_ID === 31 && !window.HSKMoments")
            expect(page.locator("#s-course .htop")).to_be_visible()
            overlay = page.locator("#levelup")
            expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
            assert fixture.preferences == [] and len(held) == 1

            # No synthetic render or manual navigation should be required on release.
            fixture.serve(held.pop())
            expect(overlay).to_have_class(re.compile(r"\bon\b"), timeout=7000)
            page.locator(".mo-hero").click()
            page.locator("#lu-cta").click()
            page.locator('.mo-opt[data-goal="30"]').click()
            with page.expect_response("**/api/v3/pwa/preferences"):
                page.locator("#lu-cta").click()
            expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
            assert fixture.preferences == [
                {"moment": {"key": KEY, "action": "shown"}},
                {"moment": {"key": KEY, "action": "goal"}, "streak_target_days": 30},
            ]
            assert paths.count("/api/v3/pwa/map") == 1 and errors == []
        finally:
            browser.close()


DAILY = {
    "uz": ("kun ketma-ket!", "Sizdan faxrlanaman!", "Qaytaman!"),
    "ru": ("дней в ударе!", "Горжусь вами!", "Я вернусь!"),
    "tj": ("рӯз пайдарпай!", "Аз шумо фахр мекунам!", "Бармегардам!"),
}


class DailyMomentPage(LearningPage):
    def serve(self, route):
        if urlsplit(route.request.url).path != "/api/v3/pwa/lesson/complete":
            return super().serve(route)
        # Capture and answer from the same route handler, before waiting on the UI.
        super().serve(route)
        self.data["progress"]["completed"] = 1
        route.fulfill(json={
            "ok": True, "duplicate": False, "completed_lessons_count": 1,
            "gamification": {
                "duplicate": False, "streak": 6, "previous_streak": 5, "streak_updated": True,
                "awarded_xp": 20, "local_date": "2026-12-17", "week_start": "2026-12-14",
                "week_activity_dates": ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"],
            },
        })


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_pwa_lesson_completion_shows_the_daily_streak_moment(lang, tmp_path):
    """ALR-16b on the PWA host: a server-confirmed sixth day after a lesson."""
    fixture = DailyMomentPage(lang=lang)
    label, line, button = DAILY[lang]
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            errors = []
            preferences = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: preferences.append(request.url)
                    if urlsplit(request.url).path == "/api/v3/pwa/preferences" else None)
            with page.expect_response("**/api/v3/pwa/lesson/complete"):
                page.evaluate("""() => {
                    document.querySelector('#flow').classList.add('on');
                    Object.assign(Flow, {lessonIdx: 0, exitRequired: [], graded: 1, correct: 1,
                                         startedAt: Date.now() - 21000});
                    flowDone();
                }""")
            result = page.locator("#levelup.on")
            result.locator("#lu-cta").wait_for()
            for _ in range(3):
                if page.locator("#lu-stage .mo").count():
                    break
                page.locator("#lu-cta").click()
                page.wait_for_timeout(400)
            moment = page.locator("#lu-stage .mo")
            expect(moment).to_have_class(re.compile(r"\blit\b"))
            # Reduced motion: everything is in place at once.
            expect(page.locator(".mo-count i")).to_have_text(["5", "6"])
            expect(page.locator(".mo-label")).to_have_text(label)
            expect(page.locator(".mo-line")).to_have_text(line)
            expect(page.locator(".mo-dot.on")).to_have_count(4)
            expect(page.locator("#lu-cta")).to_have_text(button)
            page.screenshot(path=str(tmp_path / f"pwa_daily_{lang}.png"))
            page.locator("#lu-cta").click()
            expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
            # Nothing is reported for a daily streak day.
            assert preferences == []
            assert len(fixture.lesson_completions) == 1
            assert not errors
        finally:
            browser.close()
