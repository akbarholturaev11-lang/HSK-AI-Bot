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
)

KEY = "ignite:2026-12-15"


def moment(trigger="first", ask_goal=True, current=None):
    return {"kind": "ignite", "key": KEY, "trigger": trigger,
            "previous_streak": 0 if trigger == "first" else 9, "ask_goal": ask_goal,
            "goal": {"current": current, "choices": [7, 14, 30, 50]}}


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


def finish_lesson(page, given_moment, *, checkpoint=False):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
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
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("""(index) => {
        Flow.lessonIdx = index; Flow.exitRequired = [];
        Flow.graded = 1; Flow.correct = 1; Flow.startedAt = Date.now() - 20000;
        flowDone();
    }""", 2 if checkpoint else 0)
    expect(page.locator("#lu-cta")).to_be_visible(timeout=7000)
    page.locator("#lu-cta").click()
    return completed


def swipe_up(page):
    box = page.locator(".mo-flamebox").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y + 60)
    page.mouse.down()
    page.mouse.move(x, y - 20, steps=6)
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
    expect(page.locator(".mo-hint")).to_have_text("Yuqoriga suring — o'qish olovini yoqing!")
    expect(page.locator("#lu-cta")).to_contain_text("Olovni yoqish")
    page.wait_for_timeout(600)  # the result stage fades in over 0.4 s
    page.screenshot(path=str(tmp_path / "ignite_before.png"))
    swipe_up(page)
    expect(page.locator("#lu-stage .mo")).to_have_class(re.compile(r"\blit\b"))
    expect(page.locator(".mo-bubble")).to_have_text(
        "Seriya shunday boshlanadi! Har kuni o'qing — olov o'chmaydi.", timeout=7000)
    expect(page.locator(".mo .sk-day")).to_have_count(7)
    expect(page.locator("#lu-cta")).to_contain_text("Maqsad qo'yish")
    settle(page)
    page.screenshot(path=str(tmp_path / "ignite_lit.png"))
    assert calls[0]["moment"] == {"key": KEY, "action": "shown"}

    page.locator("#lu-cta").click()
    options = page.locator(".mo-opt")
    expect(options).to_have_count(4)
    expect(page.locator("#lu-cta")).to_be_disabled()
    # Each choice shows its real end date: 7 days from 15 December ends on the 21st.
    expect(options.nth(0)).to_contain_text("21-dekabrgacha")
    expect(options.nth(3)).to_contain_text("2-fevralgacha")
    options.nth(1).click()
    expect(options.nth(1)).to_have_attribute("aria-checked", "true")
    expect(page.locator("#lu-cta")).to_be_enabled()
    settle(page)
    page.screenshot(path=str(tmp_path / "goal_pick.png"))
    page.locator("#lu-cta").click()
    expect(page.locator(".mo-goal .mo-bubble")).to_have_text("Kelishdik! 14 kun — har kuni birga.", timeout=7000)
    goal_call = calls[-1]
    assert goal_call["streak_target_days"] == 14 and goal_call["moment"] == {"key": KEY, "action": "goal"}
    expect(page.locator("#lu-cta")).to_contain_text("Davom etish")
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#s-course")).to_be_visible()
    # Reported exactly: shown, then the goal; nothing after the learner continues.
    assert [c["moment"]["action"] for c in calls] == ["shown", "goal"]
    assert len(completed) == 1
    assert not errors


def test_tap_fallback_and_no_goal_question_when_onboarding_set_it(page):
    calls = record_preferences(page)
    finish_lesson(page, moment(ask_goal=False, current=30))
    expect(page.locator(".mo-chip")).to_have_count(1)
    page.locator("#lu-cta").click()
    expect(page.locator("#lu-stage .mo")).to_have_class(re.compile(r"\blit\b"))
    expect(page.locator(".mo-chip")).to_have_text("Maqsad: 30 kun · 1/30")
    expect(page.locator("#lu-cta")).to_contain_text("Davom etish")
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    assert [c["moment"]["action"] for c in calls] == ["shown", "close"]


def test_a_failed_save_keeps_the_choice_and_says_so(page):
    record_preferences(page, fail_goal=True)
    finish_lesson(page, moment(trigger="comeback", current=7))
    page.locator("#lu-cta").click()
    expect(page.locator(".mo-bubble")).to_have_text(
        "Xush kelibsiz! Olovni qaytadan yoqdik. Har kuni ozgina — va u o'chmaydi.", timeout=7000)
    page.locator("#lu-cta").click()
    # The previous goal is preselected on a comeback.
    expect(page.locator('.mo-opt[data-goal="7"]')).to_have_attribute("aria-checked", "true")
    page.locator("#lu-cta").click()
    expect(page.locator(".mo-err")).to_have_text("Saqlanmadi. Yana bir bor urinib ko'ring.")
    expect(page.locator("#lu-cta")).to_be_enabled()
    expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"))


@pytest.mark.parametrize("lang,hint,cont", [
    ("uz", "Yuqoriga suring — o'qish olovini yoqing!", "Davom etish"),
    ("ru", "Смахните вверх — зажгите огонь учёбы!", "Продолжить"),
    ("tj", "Ба боло кашед — оташи омӯзишро даргиронед!", "Идома"),
])
def test_course_home_shows_a_streak_started_elsewhere_once(page, lang, hint, cont):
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
    page.locator("#lu-cta").click()
    expect(page.locator("#lu-cta")).to_contain_text(cont)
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
    page.locator("#lu-cta").click()
    expect(page.locator("#lu-cta")).to_contain_text("Davom etish")
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    expect(page.locator(".caa-ov.limit")).to_have_class(re.compile(r"\bon\b"))
    assert [c["moment"]["action"] for c in calls] == ["shown", "close"]
    assert len(completed) == 1
