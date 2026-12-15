"""Exercise server-backed year, milestone and freeze cards in the PWA host."""
import os
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.e2e.test_pwa_learning_parity import LearningPage

YEAR = {"year": 2026, "key": "year:2026", "days": 42, "lessons": 21, "xp": 1350, "words": 7}
MOMENTS = {
    "year": {"kind": "year", "key": YEAR["key"]},
    "goal_reached": {"kind": "goal_reached", "key": "goal-reached:2026-12-23:7", "streak": 7, "xp": 35,
                     "goal": {"current": 7, "choices": [14, 30, 50], "xp": {"14": 140, "30": 210, "50": 350}}},
    "freeze_used": {"kind": "freeze_used", "key": "freeze-used:2026-12-23", "streak": 5, "days": 1},
}
COPY = {
    "uz": ("Maqsadga yetdingiz!", "Muzlatish seriyangizni saqlab qoldi!"),
    "ru": ("Цель достигнута!", "Заморозка спасла ваш ударный режим!"),
    "tj": ("Ба мақсад расидед!", "Яхкунӣ силсилаи шуморо наҷот дод!"),
}


class EmotionalMomentPage(LearningPage):
    def __init__(self, *, lang, kind):
        super().__init__(lang=lang)
        self.reports = []
        self.year_requests = 0
        self.data["progress"].update(
            local_date="2026-12-23", week_start="2026-12-21",
            week_activity_dates=["2026-12-21", "2026-12-23"], moment=MOMENTS[kind],
        )
        if kind == "freeze_used":
            self.data["progress"]["streak_freezes"] = {"days": ["2026-12-22"]}

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if path == "/api/v3/pwa/preferences":
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            self.reports.append(route.request.post_data_json)
            route.fulfill(json={"ok": True, "profile": {
                "streak_target_days": route.request.post_data_json.get("streak_target_days"),
            }})
        elif path == "/api/v3/pwa/year-review":
            self.year_requests += 1
            route.fulfill(json={"ok": True, "review": YEAR})
        else:
            super().serve(route)


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("kind", MOMENTS)
def test_course_home_uses_server_moment_once(kind, lang, tmp_path):
    fixture = EmotionalMomentPage(lang=lang, kind=kind)
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            overlay = page.locator("#levelup")
            button = overlay.locator("#lu-cta")
            expect(overlay).to_have_class(re.compile(r"\bon\b"), timeout=7000)
            if kind == "year":
                expect(overlay.locator(".mo-yr-big")).to_have_text("2026")
                button.click()
                expect(overlay.locator(".mo-yr-big")).to_have_text("42")
                page.screenshot(path=str(tmp_path / f"{kind}_{lang}.png"))
                overlay.locator(".mo-yr-x").click()
                assert fixture.year_requests == 1
            elif kind == "goal_reached":
                expect(overlay.locator(".mo-bubble")).to_have_text(COPY[lang][0])
                expect(overlay.locator(".mo-xp")).to_have_text("+35 XP")
                page.screenshot(path=str(tmp_path / f"{kind}_{lang}.png"))
                button.click()
                expect(overlay.locator(".mo-opt[data-goal='14']")).to_be_visible()
                expect(button).to_be_disabled()
                overlay.locator(".mo-opt[data-goal='14']").click()
                expect(button).to_be_enabled()
                button.click()
            else:
                expect(overlay.locator(".mo-bubble")).to_have_text(COPY[lang][1])
                expect(overlay.locator(".mo-dot.ice")).to_have_count(1)
                page.screenshot(path=str(tmp_path / f"{kind}_{lang}.png"))
                button.click()
            expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
            page.evaluate("renderAll()")
            page.wait_for_timeout(1100)  # the actual (900 ms) home-moment scheduling interval
            expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
            expected = ["shown", "goal" if kind == "goal_reached" else "close"]
            assert [item["moment"]["action"] for item in fixture.reports] == expected
            assert all(item["moment"]["key"] == MOMENTS[kind]["key"] for item in fixture.reports)
            if kind == "goal_reached":
                assert fixture.reports[-1]["streak_target_days"] == 14
        finally:
            browser.close()
