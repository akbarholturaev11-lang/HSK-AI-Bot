"""ALR-20: the week's recap on the course home, in the Telegram host and the PWA host."""
import json
import os
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import sync_playwright

from test_course_moments_ignition import record_preferences
from test_miniapp_smoke import (
    STATIC_ROOT,
    app_url,
    expect,
    json_response,
    mock_course_map,
    mock_price_preview,
    mock_telegram_ready,
    page,
)
from tests.e2e.test_pwa_learning_parity import LearningPage

RECAP = {"kind": "recap", "key": "week:2026-12-07", "period": "week", "start": "2026-12-07", "end": "2026-12-13",
         "days": 5, "lessons": 3, "xp": 210, "words": 12, "longest_streak": 4}
COPY = {
    "uz": ("O'tgan haftangizga nazar tashlaymiz!", "O'tgan hafta 5 kun o'qidingiz.", "Yangi haftada ham davom etamiz!"),
    "ru": ("Посмотрим на вашу прошлую неделю!", "На прошлой неделе вы занимались 5 дней.",
           "Продолжаем и на новой неделе!"),
    "tj": ("Ба ҳафтаи гузаштаатон назар мекунем!", "Ҳафтаи гузашта 5 рӯз хондед.", "Дар ҳафтаи нав ҳам идома медиҳем!"),
}


def walk(page, lang, shots):
    intro, days, closing = COPY[lang]
    expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"), timeout=7000)
    expect(page.locator(".mo-yr-big")).to_have_text("07.12–13.12")
    expect(page.locator(".mo-bubble")).to_have_text(intro, timeout=7000)
    expect(page.locator(".mo-yr-page")).to_have_text("1 / 7")
    page.screenshot(path=str(shots / f"recap_intro_{lang}.png"))
    page.locator("#lu-cta").click()
    expect(page.locator(".mo-yr-big")).to_have_text("5")
    expect(page.locator(".mo-bubble")).to_have_text(days, timeout=7000)
    for _ in range(5):
        page.locator("#lu-cta").click()
    expect(page.locator(".mo-yr-page")).to_have_text("7 / 7")
    expect(page.locator(".mo-bubble")).to_have_text(closing, timeout=7000)
    expect(page.locator(".mo-yr-tile b")).to_have_text(["5", "3", "210", "12"])
    page.screenshot(path=str(shots / f"recap_share_{lang}.png"))
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_telegram_course_home_shows_the_week_recap_once(page, lang, tmp_path):
    calls = record_preferences(page)
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page, language=lang)
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data.update({"authenticated": True, "level": "hsk1", "notify": {"enabled": True},
                 "user": {"name": "Recap", "avatar": "阿", "language": lang, "is_paid": False, "referral_code": ""}})
    data["progress"] = {"xp": 210, "streak": 0, "completed": 0, "local_date": "2026-12-14",
                        "week_start": "2026-12-14", "week_activity_dates": [], "moment": RECAP}
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');")
    page.goto(app_url(f"/course-v3.html?lang={lang}&level=hsk1&onboarded=1"), wait_until="networkidle")
    walk(page, lang, tmp_path)
    # Re-rendering the course never shows it again this session.
    page.evaluate("renderAll()")
    page.wait_for_timeout(1300)
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    assert [(c["moment"]["key"], c["moment"]["action"], c["moment"].get("card")) for c in calls] == [
        ("week:2026-12-07", "shown", "intro"), ("week:2026-12-07", "done", "share")]


class RecapPage(LearningPage):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.preferences = []
        self.data["progress"].update({"local_date": "2026-12-14", "week_start": "2026-12-14",
                                      "week_activity_dates": [], "moment": RECAP})

    def serve(self, route):
        if urlsplit(route.request.url).path == "/api/v3/pwa/preferences":
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            self.preferences.append(route.request.post_data_json)
            route.fulfill(json={"ok": True, "profile": {}})
            return
        super().serve(route)


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_pwa_course_home_shows_the_week_recap_through_the_pwa_transport(lang, tmp_path):
    fixture = RecapPage(lang=lang)
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            walk(page, lang, tmp_path)
            assert [p["moment"]["action"] for p in fixture.preferences] == ["shown", "done"]
            assert all("initData" not in p for p in fixture.preferences)
            assert not errors
        finally:
            browser.close()


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_pwa_course_home_monthly_recap_uses_month_key_and_reports_once(lang, tmp_path):
    fixture = RecapPage(lang=lang)
    key = "month:2026-11"
    fixture.data["progress"].update(
        local_date="2026-12-01", week_start="2026-11-30",
        moment={**RECAP, "key": key, "period": "month", "start": "2026-11-01", "end": "2026-11-30"},
    )
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            overlay = page.locator("#levelup")
            expect(overlay.locator(".mo-yr-big")).to_have_text("11.2026", timeout=7000)
            page.screenshot(path=str(tmp_path / f"recap_month_{lang}.png"))
            overlay.locator("#lu-cta").click()
            expect(overlay.locator(".mo-yr-big")).to_have_text("5")
            overlay.locator(".mo-yr-x").click()
            expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
            page.evaluate("renderAll()")
            page.wait_for_timeout(1100)
            expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
            assert [(body["moment"]["key"], body["moment"]["action"]) for body in fixture.preferences] == [
                (key, "shown"), (key, "close"),
            ]
        finally:
            browser.close()
