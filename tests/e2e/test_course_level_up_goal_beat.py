"""ALR-21: the HSK level-up moment and the daily goal beat, in the Telegram host and the PWA host."""
import json
import os
import re

import pytest
from playwright.sync_api import sync_playwright

from test_miniapp_smoke import (
    app_url,
    expect,
    json_response,
    mock_course_map,
    mock_learning_audio,
    mock_price_preview,
    mock_telegram_ready,
    page,
)
from tests.e2e.test_pwa_learning_parity import LearningPage

TITLES = {"uz": ("HSK 2 ochildi!", "Davom etish"), "ru": ("Открыт HSK 2!", "Продолжить"),
          "tj": ("HSK 2 кушода шуд!", "Идома")}
BEATS = {"uz": "Bugungi maqsad bajarildi!", "ru": "Цель на сегодня выполнена!", "tj": "Мақсади имрӯза иҷро шуд!"}


def level_up(page, lang, shots):
    title, cta = TITLES[lang]
    assert page.evaluate("HSKMoments.levelUp('HSK 2')") is True
    expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator('#lu-stage [data-card="level-up"] .mo-yr-big')).to_have_text(title)
    expect(page.locator("#lu-cta")).to_have_text(cta)
    page.screenshot(path=str(shots / f"level_up_{lang}.png"))
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_telegram_lesson_that_reaches_the_goal_shows_the_beat_once(page, lang, tmp_path):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page, language=lang)
    mock_learning_audio(page)
    page.route("**/api/miniapp/event", lambda r: json_response(r, {"ok": True}))
    page.route("**/api/v3/preferences", lambda r: json_response(r, {"ok": True}))

    def reply(route):
        json_response(route, {"ok": True, "duplicate": False, "completed_lessons_count": 1, "gamification": {
            "duplicate": False, "streak": 3, "previous_streak": 3, "streak_updated": False, "awarded_xp": 20,
            "daily_xp": 40, "local_date": "2026-12-16", "week_start": "2026-12-14",
            "week_activity_dates": ["2026-12-14", "2026-12-15", "2026-12-16"],
            "daily_goal_reached": {"goal": 30, "xp": 40}}})

    page.route("**/api/v3/lesson/complete", reply)
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');")
    page.goto(app_url(f"/course-v3.html?lang={lang}&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("""() => {
        Flow.lessonIdx = 0; Flow.exitRequired = [];
        Flow.graded = 1; Flow.correct = 1; Flow.startedAt = Date.now() - 20000;
        flowDone();
    }""")
    beat = page.locator("#mo-beat")
    expect(beat).to_contain_text(BEATS[lang], timeout=7000)
    expect(beat).to_contain_text("40 / 30 XP")
    expect(beat).to_have_attribute("role", "status")
    page.screenshot(path=str(tmp_path / f"goal_beat_{lang}.png"))
    expect(beat).to_have_count(0, timeout=5000)
    # The same day's beat is not shown twice.
    page.evaluate("HSKMoments.capture({local_date:'2026-12-16',daily_goal_reached:{goal:30,xp:60}})")
    page.wait_for_timeout(300)
    expect(beat).to_have_count(0)
    level_up(page, lang, tmp_path)
    assert not errors


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_pwa_shows_the_level_up_moment_and_the_goal_beat(lang, tmp_path):
    fixture = LearningPage(lang=lang)
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.evaluate("HSKMoments.capture({local_date:'2026-12-16',daily_goal_reached:{goal:30,xp:30}})")
            expect(page.locator("#mo-beat")).to_contain_text(BEATS[lang])
            expect(page.locator("#mo-beat")).to_contain_text("30 / 30 XP")
            expect(page.locator("#mo-beat")).to_have_count(0, timeout=5000)
            level_up(page, lang, tmp_path)
            assert not errors
        finally:
            browser.close()
