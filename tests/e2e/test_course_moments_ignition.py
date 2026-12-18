"""ALR-16/17: the streak ignition and the goal, after a lesson and on the course home."""
import json
import re

import pytest

from test_miniapp_smoke import (
    STATIC_ROOT,
    app_url,
    expect,
    json_response,
    mock_course_map,
    mock_learning_audio,
    mock_price_preview,
    mock_telegram_ready,
    page,
    route_static_files,
    sync_playwright,
)

KEY = "ignite:2026-12-15"


def moment(trigger="first", ask_goal=True, current=None):
    return {"kind": "ignite", "key": KEY, "trigger": trigger,
            "previous_streak": 0 if trigger == "first" else 9, "ask_goal": ask_goal,
            "goal": {"current": current, "choices": [7, 14, 30, 50],
                     "xp": {"7": 35, "14": 140, "30": 210, "50": 350}}}


def record_preferences(page, *, fail_goal=False):
    calls = []

    def reply(route):
        body = json.loads(route.request.post_data)
        calls.append(body)
        target = body.get("streak_target_days")
        if fail_goal and target:
            json_response(route, {"ok": False, "error": "unavailable"}, status=503)
            return
        json_response(route, {"ok": True, "profile": {"streak_target_days": target}})

    page.route("**/api/v3/preferences", reply)
    return calls


def settle(page):
    page.locator("#levelup").evaluate("""async el => {
        await Promise.all(el.getAnimations({subtree: true})
            .filter(a => a.effect.getTiming().iterations !== Infinity)
            .map(a => a.finished.catch(() => {})));
    }""")


def finish_lesson(page, given_moment, *, checkpoint=False, language="uz"):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page, language=language)
    mock_learning_audio(page)
    page.route("**/api/miniapp/event", lambda r: json_response(r, {"ok": True}))
    completed = []

    def reply(route):
        completed.append(json.loads(route.request.post_data))
        json_response(route, {
            "ok": True, "duplicate": False, "completed_lessons_count": 3 if checkpoint else 1,
            "gamification": {
                "duplicate": False, "streak": 1, "previous_streak": 0, "streak_updated": True,
                "streak_reset": given_moment["trigger"] != "first", "awarded_xp": 25,
                "local_date": "2026-12-15", "week_start": "2026-12-14",
                "week_activity_dates": ["2026-12-15"], "moment": given_moment,
            },
        })

    page.route("**/api/v3/lesson/complete", reply)
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');")
    page.goto(app_url(f"/course-v3.html?lang={language}&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("""(index) => {
        Flow.lessonIdx = index; Flow.exitRequired = [];
        Flow.graded = 1; Flow.correct = 1; Flow.startedAt = Date.now() - 20000;
        flowDone();
    }""", 2 if checkpoint else 0)
    expect(page.locator("#lu-cta")).to_be_visible(timeout=7000)
    page.locator("#lu-cta").click()
    return completed


def swipe_up(page, *, place_confetti_at_release=False):
    box = page.locator(".mo-hero").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    if place_confetti_at_release:
        # Keep a particle at the exact release point instead of relying on
        # randomly falling confetti. Use the same class and parent as luRain.
        page.locator("#levelup").evaluate("""(overlay, [x, y]) => {
            const rect = overlay.getBoundingClientRect();
            const confetti = document.createElement('span');
            confetti.className = 'lu-conf fall';
            confetti.style.left = (x - rect.left - 4) + 'px';
            confetti.style.top = (y - rect.top - 6) + 'px';
            overlay.appendChild(confetti);
        }""", [x, y - 40])
    page.mouse.move(x, y + 40)
    page.mouse.down()
    page.mouse.move(x, y, steps=6)
    page.mouse.move(x, y - 40, steps=4)
    page.mouse.up()


def test_first_streak_ignites_by_swipe_then_saves_the_goal(page, tmp_path):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    calls = record_preferences(page)
    completed = finish_lesson(page, moment())
    # The ignition replaces that day's flame screen: no ordinary flame stage.
    expect(page.locator("#lu-stage .mo")).to_be_visible(timeout=7000)
    expect(page.locator("#lu-stage .sk-num")).to_have_count(0)
    expect(page.locator(".mo-hint")).to_have_text("Yuqoriga suring")
    # Like Duolingo: nothing to press before the flame is lit.
    expect(page.locator("#lu-cta")).to_be_hidden()
    page.wait_for_timeout(600)  # the result stage fades in over 0.4 s
    page.screenshot(path=str(tmp_path / "ignite_before.png"))
    swipe_up(page)
    expect(page.locator("#lu-stage .mo")).to_have_class(re.compile(r"\blit\b"))
    # The panda types one short line, then the week marks today and the button appears.
    expect(page.locator(".mo-bubble")).to_have_text("Kuniga bitta dars yetadi!", timeout=7000)
    expect(page.locator(".mo-dot.today")).to_have_class(re.compile(r"\bon\b"), timeout=7000)
    expect(page.locator(".mo-wd")).to_have_count(7)
    expect(page.locator("#lu-cta")).to_be_visible(timeout=7000)
    expect(page.locator("#lu-cta")).to_have_text("Ertagacha!")
    settle(page)
    page.screenshot(path=str(tmp_path / "ignite_lit.png"))
    assert calls[0]["moment"] == {"key": KEY, "action": "shown"}

    page.locator("#lu-cta").click()
    options = page.locator(".mo-opt")
    expect(options).to_have_count(4)
    expect(page.locator(".mo-title")).to_have_text("Keling, seriyaga maqsad qo'yamiz — hammasi jiddiy bo'lsin!")
    expect(page.locator("#lu-cta")).to_be_disabled()
    # XP, not gems: the real amounts the server credits on reaching the goal.
    expect(options.nth(0)).to_contain_text("+35 XP")
    expect(options.nth(3)).to_contain_text("+350 XP")
    expect(page.locator(".mo-later")).to_be_hidden()
    options.nth(1).click()
    expect(options.nth(1)).to_have_attribute("aria-checked", "true")
    expect(page.locator(".mo-title")).to_have_text("Seriyangiz 14 barobar uzayadi!")
    expect(page.locator("#lu-cta")).to_be_enabled()
    page.wait_for_timeout(700)
    page.screenshot(path=str(tmp_path / "goal_pick.png"))
    page.locator(".mo-opt[data-goal='50']").click()
    page.wait_for_timeout(700)
    page.screenshot(path=str(tmp_path / "goal_pick_50.png"))
    options.nth(1).click()
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"), timeout=7000)
    expect(page.locator("#s-course")).to_be_visible()
    goal_call = calls[-1]
    assert goal_call["streak_target_days"] == 14 and goal_call["moment"] == {"key": KEY, "action": "goal"}
    assert [c["moment"]["action"] for c in calls] == ["shown", "goal"]
    assert len(completed) == 1
    assert not errors


def test_swipe_ignites_when_confetti_covers_the_release_point(page):
    record_preferences(page)
    finish_lesson(page, moment(ask_goal=False, current=30))
    stage = page.locator("#lu-stage .mo")
    expect(stage).to_be_visible(timeout=7000)
    expect(page.locator("#lu-cta")).to_be_hidden()
    settle(page)
    swipe_up(page, place_confetti_at_release=True)
    expect(stage).to_have_class(re.compile(r"\blit\b"))


def test_tap_fallback_and_no_goal_question_when_onboarding_set_it(page):
    calls = record_preferences(page)
    finish_lesson(page, moment(ask_goal=False, current=30))
    page.locator(".mo-hero").click()
    expect(page.locator("#lu-stage .mo")).to_have_class(re.compile(r"\blit\b"))
    expect(page.locator("#lu-cta")).to_have_text("Ertagacha!", timeout=7000)
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    assert [c["moment"]["action"] for c in calls] == ["shown", "close"]


def test_a_failed_save_keeps_the_choice_and_offers_later(page):
    calls = record_preferences(page, fail_goal=True)
    finish_lesson(page, moment(trigger="comeback", current=7))
    page.keyboard.press("Enter")
    expect(page.locator(".mo-bubble")).to_have_text("Qaytganingiz yaxshi!", timeout=7000)
    expect(page.locator("#lu-cta")).to_be_visible(timeout=7000)
    page.locator("#lu-cta").click()
    # The previous goal is preselected on a comeback.
    expect(page.locator('.mo-opt[data-goal="7"]')).to_have_attribute("aria-checked", "true")
    page.locator("#lu-cta").click()
    expect(page.locator(".mo-err")).to_have_text("Saqlanmadi, qayta bosing")
    expect(page.locator("#lu-cta")).to_be_enabled()
    expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"))
    page.locator(".mo-later").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    assert [c["moment"]["action"] for c in calls] == ["shown", "goal", "close"]


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
@pytest.mark.parametrize("language,width,height", [
    ("uz", 320, 568), ("ru", 390, 640), ("tj", 390, 715), ("tj", 430, 732),
])
def test_comeback_goal_keeps_continue_inside_the_mobile_viewport(engine, language, width, height, tmp_path):
    """A short Telegram WebView must not clip the only way to save a goal.

    Check geometry before clicking: Playwright's visibility/click checks alone
    can pass for a button below an overflow-hidden parent.
    """
    with sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        try:
            context = browser.new_context(viewport={"width": width, "height": height},
                                          is_mobile=True, reduced_motion="reduce")
            goal_page = context.new_page()
            route_static_files(goal_page)
            errors = []
            goal_page.on("pageerror", lambda error: errors.append(str(error)))
            calls = record_preferences(goal_page)
            completed = finish_lesson(goal_page, moment(trigger="comeback", current=7), language=language)
            goal_page.locator(".mo-hero").click()
            cta = goal_page.locator("#lu-cta")
            expect(cta).to_be_visible()
            cta.click()
            goal_page.screenshot(path=str(tmp_path / f"goal_{engine}_{language}_{width}.png"))
            expect(cta).to_be_in_viewport(ratio=1)
            for days in (7, 14, 30, 50):
                option = goal_page.locator(f'.mo-opt[data-goal="{days}"]')
                option.scroll_into_view_if_needed()
                expect(cta).to_be_in_viewport(ratio=1)
                option.click()
                expect(option).to_have_attribute("aria-checked", "true")
                expect(cta).to_be_in_viewport(ratio=1)
                expect(cta).to_be_enabled()
            cta.click()
            expect(goal_page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
            assert [c["moment"]["action"] for c in calls] == ["shown", "goal"]
            assert calls[-1]["streak_target_days"] == 50
            assert len(completed) == 1
            assert not errors
        finally:
            browser.close()


@pytest.mark.parametrize("lang,hint,tomorrow", [
    ("uz", "Yuqoriga suring", "Ertagacha!"),
    ("ru", "Смахните вверх", "До завтра!"),
    ("tj", "Ба боло кашед", "То фардо!"),
])
def test_course_home_shows_a_streak_started_elsewhere_once(page, lang, hint, tomorrow):
    calls = record_preferences(page)
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page, language=lang)
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data.update({"authenticated": True, "level": "hsk1", "notify": {"enabled": True},
                 "user": {"name": "Moments", "avatar": "阿", "language": lang, "is_paid": False, "referral_code": ""}})
    data["progress"] = {"xp": 25, "streak": 1, "completed": 0, "local_date": "2026-12-15",
                        "week_start": "2026-12-14", "week_activity_dates": ["2026-12-15"],
                        "moment": moment(trigger="restart", ask_goal=False, current=14)}
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');")
    page.goto(app_url(f"/course-v3.html?lang={lang}&level=hsk1&onboarded=1"), wait_until="networkidle")
    expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"), timeout=7000)
    expect(page.locator(".mo-hint")).to_have_text(hint)
    page.locator(".mo-hero").click()
    expect(page.locator("#lu-cta")).to_have_text(tomorrow, timeout=7000)
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    # Re-rendering the course (e.g. a tab switch) never shows it again this session.
    page.evaluate("renderAll()")
    page.wait_for_timeout(1300)
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    assert [c["moment"]["action"] for c in calls] == ["shown", "close"]


def test_checkpoint_ignition_keeps_the_existing_next_step(page):
    """After the moment the learner lands exactly where the flame screen led:
    for this free map that is the part-4 access boundary, never bypassed."""
    calls = record_preferences(page)
    completed = finish_lesson(page, moment(ask_goal=False, current=7), checkpoint=True)
    page.locator(".mo-hero").click()
    expect(page.locator("#lu-cta")).to_have_text("Ertagacha!", timeout=7000)
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    # NXT-019 (package 3): the shared inline Pro sheet is the access boundary.
    expect(page.locator("#hsk-inline-pro")).to_be_visible()
    assert [c["moment"]["action"] for c in calls] == ["shown", "close"]
    assert len(completed) == 1
