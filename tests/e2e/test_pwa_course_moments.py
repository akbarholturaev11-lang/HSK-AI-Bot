"""ALR-15/16: the iPhone PWA host draws the same server moment (Chromium/WebKit, reduced motion)."""
import os
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.e2e.test_pwa_learning_parity import LearningPage

KEY = "ignite:2026-12-15"


class MomentPage(LearningPage):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.preferences = []
        self.data["progress"].update({
            "streak": 1, "local_date": "2026-12-15", "week_start": "2026-12-14",
            "week_activity_dates": ["2026-12-15"],
            "moment": {"kind": "ignite", "key": KEY, "trigger": "comeback", "previous_streak": 9,
                       "ask_goal": True, "goal": {"current": 7, "choices": [7, 14, 30, 50]}},
        })

    def serve(self, route):
        if urlsplit(route.request.url).path == "/api/v3/pwa/preferences":
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            body = route.request.post_data_json
            self.preferences.append(body)
            route.fulfill(json={"ok": True, "profile": {"streak_target_days": body.get("streak_target_days")}})
            return
        super().serve(route)


@pytest.mark.parametrize("lang,saved", [
    ("uz", "Kelishdik! 30 kun — har kuni birga."),
    ("ru", "Договорились! 30 дней — каждый день вместе."),
    ("tj", "Розӣ шудем! 30 рӯз — ҳар рӯз якҷоя."),
])
def test_pwa_course_home_ignites_and_saves_the_goal_through_the_pwa_transport(lang, saved, tmp_path):
    fixture = MomentPage(lang=lang)
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"), timeout=7000)
            expect(page.locator("#lu-stage .mo")).to_be_visible()
            page.locator("#lu-cta").click()
            # Reduced motion: lit at once, the line typed in full, no spark.
            expect(page.locator("#lu-stage .mo")).to_have_class(re.compile(r"\blit\b"))
            expect(page.locator(".mo-bubble")).not_to_be_empty()
            page.locator("#lu-cta").click()
            expect(page.locator('.mo-opt[data-goal="7"]')).to_have_attribute("aria-checked", "true")
            page.locator('.mo-opt[data-goal="30"]').click()
            page.screenshot(path=str(tmp_path / f"pwa_goal_{lang}.png"))
            page.locator("#lu-cta").click()
            expect(page.locator(".mo-goal .mo-bubble")).to_have_text(saved)
            page.locator("#lu-cta").click()
            expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
            assert [p["moment"]["action"] for p in fixture.preferences] == ["shown", "goal"]
            assert fixture.preferences[-1]["streak_target_days"] == 30
            # The PWA transport strips identity fields; only the learner's own choice is sent.
            assert all("initData" not in p for p in fixture.preferences)
            assert not errors
        finally:
            browser.close()
