"""The first study day on both web hosts (owner, 2026-12-23).

Finishing Starter 0 shows the day-1 streak screen once, and only then the first
lesson opens. The very first finished lesson is never followed by an ad.
"""
import os

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.e2e.test_course_moments_ignition import finish_lesson, moment, record_preferences
from tests.e2e.test_miniapp_smoke import page  # noqa: F401  (the Mini App fixture)
from tests.e2e.test_pwa_session_back import LessonPage

KEY = "ignite:2026-12-21"


def award(*, streak=1, updated=True, given=None, duplicate=False):
    return {"duplicate": duplicate, "xp": 25, "daily_xp": 25, "awarded_xp": 0 if duplicate else 25,
            "streak": streak, "previous_streak": streak - 1 if updated else streak,
            "streak_updated": updated, "streak_reset": False, "local_date": "2026-12-21",
            "week_start": "2026-12-21", "week_activity_dates": ["2026-12-21"], "moment": given}


def day_one(**values):
    return {**moment(ask_goal=False), "key": KEY, **values}


def finish_starter(pw, answer, query="&lesson=1&autostart=1"):
    """Boot the PWA into the required Starter 0 and save it from its last card."""
    fixture = LessonPage(required=True)
    browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
    page = fixture.open(browser, query=query)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.wait_for_function("Foundation.active && Foundation.data")
    page.evaluate("""() => {
        window.lessonStarts = [];
        const start = startLesson;
        startLesson = function (index, options) { lessonStarts.push(index); return start(index, options); };
        Foundation.data.required_objectives.forEach(id => { Foundation.mastery[id] = true; });
        Foundation.i = Foundation.queue.findIndex(card => card.type === 'result');
        Foundation.render();
    }""")
    page.locator("#f-cta").click()
    page.wait_for_function("Foundation.finishing")
    fixture.data["foundation"].update(completed=True, status="completed")
    fixture.completions[0].fulfill(headers={"X-HSK-PWA-User-ID": "31"}, json={
        "ok": True, "foundation": fixture.data["foundation"], **answer})
    page.wait_for_function("!Foundation.active")
    return browser, page, errors


@pytest.mark.parametrize("duplicate", [False, True])
def test_day_one_streak_comes_between_starter_zero_and_the_first_lesson(duplicate):
    """``duplicate``: the first answer was lost; the resend still brings the screen."""
    with sync_playwright() as pw:
        browser, page, errors = finish_starter(pw, {
            "duplicate": duplicate, "gamification": award(given=day_one(), updated=not duplicate, duplicate=duplicate)})
        try:
            overlay = page.locator("#levelup.on.mo-mode")
            overlay.wait_for(state="visible")
            page.wait_for_timeout(400)
            assert page.evaluate("lessonStarts") == [], "the lesson waits for the streak screen"
            assert not page.locator("#flow.on").count()
            assert page.evaluate("[MAP.progress.streak, MAP.progress.xp, foundationIsComplete()]") == [1, 25, True]
            page.locator(".mo-hero").click()
            page.wait_for_function("!document.querySelector('#levelup').classList.contains('mo-nocta')")
            assert page.locator(".mo-dot.today.on").count() == 1
            # This context asks for reduced motion: the flame and the Panda are still there.
            for part in (".mo-lit", ".mo-pd"):
                assert page.locator(part).evaluate("node => getComputedStyle(node).opacity") == "1"
            page.locator("#lu-cta").click()
            overlay.wait_for(state="hidden")
            page.wait_for_function("lessonStarts.length === 1")
            assert page.evaluate("lessonStarts") == [0]
            page.locator("#flow.on").wait_for(state="visible")
            # Back on the course home the same day it is not shown again.
            page.evaluate("App.exitFlow(); HSKMoments.home()")
            page.wait_for_timeout(1300)
            assert not page.locator("#levelup.on").count()
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("picked", [None, "08:00"])
def test_the_study_time_is_kept_before_the_first_lesson_opens(picked):
    """ALR-31 after Starter 0: the screen's button names tomorrow's time, and the lesson still follows."""
    with sync_playwright() as pw:
        browser, page, errors = finish_starter(pw, {
            "duplicate": False, "gamification": award(given=day_one(study_time={"time": "19:40"}))})
        sent = []

        def preferences(route):
            body = route.request.post_data_json
            sent.append(body)
            change = body.get("study_time")
            route.fulfill(json={"ok": True, "profile": {}, **({"study_time": {
                "mode": "fixed" if change["mode"] == "fixed" else "auto",
                "source": "fixed" if change["mode"] == "fixed" else "saved", "time": change["time"]}} if change else {})})

        page.route("**/api/v3/pwa/preferences", preferences)
        try:
            page.locator("#levelup.on.mo-mode").wait_for(state="visible")
            page.locator(".mo-hero").click()
            expect(page.locator("#lu-cta")).to_have_text("Ertaga 19:40 da!")
            if picked:
                page.locator("#mo-time").click()
                page.locator(f'#mo-ts [data-time="{picked}"]').click()
                page.locator("#mo-ts .st-save").click()
                expect(page.locator("#lu-cta")).to_have_text(f"Ertaga {picked} da!")
            assert page.evaluate("lessonStarts") == []
            page.locator("#lu-cta").click()
            page.wait_for_function("lessonStarts.length === 1")
            page.locator("#flow.on").wait_for(state="visible")
            expect(page.locator("#mo-time")).not_to_be_visible()
            times = [(body["study_time"]["mode"], body["study_time"]["time"]) for body in sent if "study_time" in body]
            assert times == [("fixed", picked) if picked else ("keep", "19:40")]
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("answer", [
    {"duplicate": True, "gamification": award(updated=False, duplicate=True)},  # already shown elsewhere
    {"duplicate": False},                                                       # an older server
])
def test_without_a_day_one_moment_the_first_lesson_opens_at_once(answer):
    with sync_playwright() as pw:
        browser, page, errors = finish_starter(pw, answer)
        try:
            page.wait_for_function("lessonStarts.length === 1")
            assert not page.locator("#levelup.on").count()
            assert errors == []
        finally:
            browser.close()


def test_the_optional_starter_on_a_later_day_shows_that_days_streak():
    with sync_playwright() as pw:
        browser, page, errors = finish_starter(pw, {"duplicate": False, "gamification": award(streak=3)}, query="")
        try:
            page.locator("#levelup.on.mo-mode .mo-label.in").wait_for(state="visible")
            assert page.locator(".mo-count i").last.inner_text() == "3"
            page.wait_for_function("!document.querySelector('#levelup').classList.contains('mo-nocta')")
            page.locator("#lu-cta").click()
            page.locator("#levelup.on").wait_for(state="hidden")
            assert page.evaluate("SCREEN") == "course" and errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("trigger,pending", [("first", 0), ("restart", 1)])
def test_the_very_first_finished_lesson_is_not_followed_by_an_ad(page, trigger, pending):  # noqa: F811
    record_preferences(page)
    finish_lesson(page, moment(trigger=trigger, ask_goal=False))
    expect(page.locator("#levelup")).to_have_class("levelup on mo-mode mo-nocta")
    assert page.evaluate("Number(window._pendingLessonEndAd) || 0") == pending
