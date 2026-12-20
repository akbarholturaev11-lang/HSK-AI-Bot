"""ALR-20/30: the month's recap on the course home, in the Telegram host and the PWA host.

Owner 2026-12-15: it opens by itself once, its cards change with a vertical
swipe (no Next button), every card shares a ready image, and afterwards it
stays on the course map as a badge until the month ends.
"""
import json
import os
import re
from pathlib import Path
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

MONTH = {"kind": "recap", "key": "month:2026-11", "period": "month", "start": "2026-11-01", "end": "2026-11-25",
         "days": 5, "lessons": 3, "xp": 210, "words": 12, "longest_streak": 4}
COPY = {
    "uz": ("Noyabr", "Oyingizni ko'rib chiqamiz!", "Noyabrda 5 kun o'qidingiz.", "Oyingizni ulashing!"),
    "ru": ("Ноябрь", "Посмотрим ваш месяц!", "В ноябре вы занимались 5 дней.", "Поделитесь итогами месяца!"),
    "tj": ("Ноябр", "Моҳи шуморо мебинем!", "Дар ноябр 5 рӯз хондед.", "Натиҷаи моҳро мубодила кунед!"),
}
SHARE_STUB = """
window.__shared = [];
Object.defineProperty(navigator, 'canShare', {configurable: true, value: function (d) { return !!(d && d.files); }});
Object.defineProperty(navigator, 'share', {configurable: true, value: function (d) {
  window.__shared.push({files: (d.files || []).map(function (f) { return [f.type, f.size > 20000]; }), text: d.text});
  return Promise.resolve();
}});
"""


def shot(page, tmp_path, name):
    target = Path(os.environ.get("ALR30_SHOTS") or tmp_path)
    target.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(target / f"{name}.png"))


def swipe_up(page):
    page.mouse.move(195, 640)
    page.mouse.down()
    page.mouse.move(195, 520, steps=4)
    page.mouse.move(195, 360, steps=4)
    page.mouse.up()


def walk(page, lang, tmp_path, host):
    month, intro, days, summary = COPY[lang]
    overlay = page.locator("#levelup")
    expect(overlay).to_have_class(re.compile(r"\bon\b"), timeout=7000)
    page.locator("#hsk-launch-splash:not(.is-done)").wait_for(state="hidden")
    expect(overlay.locator(".mo-st-big")).to_have_text(month)
    expect(overlay.locator(".mo-st-line")).to_have_text(intro)
    # No Next button: only the swipe hint and the arrow.
    expect(overlay.locator("#lu-cta")).to_be_hidden()
    expect(overlay.locator(".mo-st-hint")).to_be_visible()
    expect(overlay.locator(".mo-st-pd svg")).to_be_visible()
    page.wait_for_timeout(1300)
    shot(page, tmp_path, f"{host}_month_intro_{lang}")
    swipe_up(page)
    expect(overlay.locator(".mo-st-line")).to_have_text(days)
    expect(overlay.locator(".mo-st-next .pg")).to_have_text("2 / 7")
    page.wait_for_timeout(1300)
    shot(page, tmp_path, f"{host}_month_days_{lang}")
    # A swipe down goes back; the keyboard works too.
    page.mouse.move(195, 360)
    page.mouse.down()
    page.mouse.move(195, 640, steps=6)
    page.mouse.up()
    expect(overlay.locator(".mo-st-big")).to_have_text(month)
    for _ in range(6):
        page.keyboard.press("ArrowDown")
    expect(overlay.locator(".mo-st-title")).to_have_text(summary)
    expect(overlay.locator(".mo-st-next .pg")).to_have_text("7 / 7")
    expect(overlay.locator(".mo-st-prev")).to_be_visible(timeout=7000)
    page.wait_for_timeout(700)
    shot(page, tmp_path, f"{host}_month_share_{lang}")
    overlay.locator(".mo-st-main").click()
    page.wait_for_function("window.__shared && window.__shared.length === 1")
    shared = page.evaluate("window.__shared[0]")
    assert shared["files"] == [["image/png", True]]
    page.keyboard.press("ArrowDown")
    expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
    # Shown once: it stays on the course map as a badge and reopens from there.
    badge = page.locator(".rcb")
    expect(badge).to_be_visible()
    expect(badge.locator(".rcb-lb")).to_have_text(month)
    shot(page, tmp_path, f"{host}_month_badge_{lang}")
    badge.click()
    expect(overlay).to_have_class(re.compile(r"\bon\b"))
    expect(overlay.locator(".mo-st-big")).to_have_text(month)
    overlay.locator(".mo-st-x").click()
    expect(overlay).not_to_have_class(re.compile(r"\bon\b"))


def telegram_page(page, lang, progress):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page, language=lang)
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data.update({"authenticated": True, "level": "hsk1", "notify": {"enabled": True},
                 "user": {"name": "Recap", "avatar": "阿", "language": lang, "is_paid": False, "referral_code": ""}})
    data["progress"] = {"xp": 210, "streak": 0, "completed": 0, "local_date": "2026-11-25",
                        "week_start": "2026-11-23", "week_activity_dates": [], **progress}
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');")
    page.add_init_script(SHARE_STUB)
    page.goto(app_url(f"/course-v3.html?lang={lang}&level=hsk1&onboarded=1"), wait_until="networkidle")
    return data


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_telegram_course_home_opens_the_month_recap_once_then_keeps_the_badge(page, lang, tmp_path):
    calls = record_preferences(page)
    telegram_page(page, lang, {"moment": MONTH, "recap_badge": MONTH})
    walk(page, lang, tmp_path, "telegram")
    # Re-rendering the course never opens it by itself again.
    page.evaluate("renderAll()")
    page.wait_for_timeout(1300)
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    expect(page.locator(".rcb")).to_be_visible()
    assert [(c["moment"]["key"], c["moment"]["action"], c["moment"].get("card")) for c in calls] == [
        ("month:2026-11", "shown", "intro"), ("month:2026-11", "share", "share"),
        ("month:2026-11", "done", "share"), ("month:2026-11", "shown", "intro"),
        ("month:2026-11", "close", "intro")]


def test_after_it_was_shown_only_the_badge_remains(page):
    calls = record_preferences(page)
    telegram_page(page, "uz", {"moment": None, "recap_badge": MONTH})
    page.wait_for_timeout(1500)
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    expect(page.locator(".rcb .rcb-lb")).to_have_text("Noyabr")
    assert calls == []


YEAR = {"kind": "year", "key": "year:2026"}


def assert_side_tile(page, label):
    """The badge is a 64x80 tile docked at the left, not a full-width button."""
    badge = page.locator(".rcb")
    expect(badge.locator(".rcb-lb")).to_have_text(label)
    box = badge.bounding_box()
    assert box and round(box["width"]) == 64 and round(box["height"]) == 80, box
    assert box["x"] <= 12, box
    assert page.evaluate("getComputedStyle(document.querySelector('.rcb')).position") == "absolute"


@pytest.mark.parametrize("badge,label", [(MONTH, "Noyabr"), (YEAR, "2026")])
def test_badge_is_a_side_tile_on_a_fresh_course_load(page, badge, label):
    """Regression (2026-12-20): with no moment opened in this load the badge was
    drawn before the moment rules were in the page, as a full-width panda button."""
    telegram_page(page, "uz", {"moment": None, "recap_badge": badge})
    assert_side_tile(page, label)


def test_no_badge_outside_the_window(page):
    telegram_page(page, "uz", {"moment": None, "recap_badge": None})
    page.wait_for_timeout(1200)
    expect(page.locator(".rcb")).to_have_count(0)


class RecapPage(LearningPage):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.preferences = []
        self.data["progress"].update({"local_date": "2026-11-25", "week_start": "2026-11-23",
                                      "week_activity_dates": [], "moment": MONTH, "recap_badge": MONTH})

    def open(self, browser, width=390):
        # The share stub must exist before the course scripts run.
        original = browser.new_context

        def with_stub(**kwargs):
            context = original(**kwargs)
            context.add_init_script(SHARE_STUB)
            return context

        browser.new_context = with_stub
        try:
            return super().open(browser, width)
        finally:
            browser.new_context = original

    def serve(self, route):
        if urlsplit(route.request.url).path == "/api/v3/pwa/preferences":
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            self.preferences.append(route.request.post_data_json)
            route.fulfill(json={"ok": True, "profile": {}})
            return
        super().serve(route)


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_pwa_course_home_month_recap_through_the_pwa_transport(lang, tmp_path):
    fixture = RecapPage(lang=lang)
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            walk(page, lang, tmp_path, "pwa")
            assert [p["moment"]["action"] for p in fixture.preferences] == ["shown", "share", "done", "shown", "close"]
            assert all("initData" not in p for p in fixture.preferences)
            assert not errors
        finally:
            browser.close()


class BadgeOnlyPage(RecapPage):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.data["progress"].update({"moment": None, "recap_badge": YEAR})


def test_pwa_year_badge_is_a_side_tile_on_a_fresh_course_load():
    fixture = BadgeOnlyPage(lang="ru")
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            assert_side_tile(page, "2026")
            assert not errors
        finally:
            browser.close()
