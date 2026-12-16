"""ALR-16b: every streak day after a lesson uses the moments layout.

The server-confirmed streak follows the result, rolls from yesterday's count
to today's, the panda types the day's line, the week marks real active days
and today last, and the button keeps the existing next action.
"""
import json
import re

import pytest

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

WEEK = ["2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08"]


def complete_lesson(page, *, lang="uz", streak=6, checkpoint=False, updated=True,
                    duplicate=False, snapshot_duplicate=False, week=None):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page, language=lang)
    mock_learning_audio(page)
    page.route("**/api/miniapp/event", lambda r: json_response(r, {"ok": True}))
    preferences = []
    page.route("**/api/v3/preferences", lambda r: (preferences.append(r.request.post_data),
                                                   json_response(r, {"ok": True}))[1])
    completed = []

    def reply(route):
        completed.append(json.loads(route.request.post_data))
        json_response(route, {
            "ok": True,
            "duplicate": duplicate,
            "completed_lessons_count": 3 if checkpoint else 1,
            "gamification": {
                "duplicate": snapshot_duplicate,
                "streak": streak,
                "previous_streak": streak - 1 if updated else streak,
                "streak_updated": updated,
                "awarded_xp": 20,
                "local_date": "2026-10-08",
                "week_start": "2026-10-05",
                "week_activity_dates": WEEK if week is None else week,
            },
        })

    page.route("**/api/v3/lesson/complete", reply)
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');")
    page.goto(app_url(f'/course-v3.html?lang={lang}&level=hsk1&onboarded=1'), wait_until='networkidle')
    page.evaluate("""(index) => {
        Flow.lessonIdx = index; Flow.exitRequired = [];
        Flow.graded = 1; Flow.correct = 1; Flow.startedAt = Date.now() - 20000;
        flowDone();
    }""", 2 if checkpoint else 0)
    expect(page.locator('#levelup')).to_have_class(re.compile(r'\bon\b'))
    expect(page.locator('#lu-cta')).to_be_visible(timeout=7000)
    assert completed and completed[0]['lesson_id'] == (3 if checkpoint else 1)
    return completed, preferences


def settle(page):
    page.locator('#levelup').evaluate("""async el => {
        await Promise.all(el.getAnimations({subtree: true})
            .filter(a => a.effect.getTiming().iterations !== Infinity)
            .map(a => a.finished.catch(() => {})));
    }""")


def open_streak(page):
    page.locator('#lu-cta').click()
    expect(page.locator('#lu-stage .mo')).to_be_visible(timeout=7000)
    # Lit at once: no swipe, no hint, the old flame screen is not drawn.
    expect(page.locator('#lu-stage .mo')).to_have_class(re.compile(r'\blit\b'))
    expect(page.locator('#lu-stage .sk-num')).to_have_count(0)
    expect(page.locator('#levelup')).not_to_have_class(re.compile(r'\bcine\b'))


@pytest.mark.parametrize('checkpoint', [False, True])
def test_streak_day_follows_the_result_then_keeps_the_next_step(page, checkpoint, tmp_path):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    completed, preferences = complete_lesson(page, checkpoint=checkpoint)
    expect(page.locator('#lu-cta')).to_contain_text('Davom etish')
    expect(page.locator('#lu-stage .mo')).to_have_count(0)
    open_streak(page)
    # The count rolls from yesterday's 5 to today's 6.
    expect(page.locator('.mo-count i')).to_have_text(['5', '6'])
    expect(page.locator('.mo-count')).to_have_class(re.compile(r'\broll\b'), timeout=7000)
    expect(page.locator('.mo-label')).to_have_text('kun ketma-ket!')
    # 6 % 4 == 2: the panda is proud.
    expect(page.locator('.mo-bubble')).to_have_text('Sizdan faxrlanaman!', timeout=7000)
    expect(page.locator('.mo-wd')).to_have_count(7)
    # Real active days are checked; today pops last.
    expect(page.locator('.mo-dot.today')).to_have_class(re.compile(r'\bon\b'), timeout=7000)
    expect(page.locator('.mo-dot.on')).to_have_count(4)
    expect(page.locator('#lu-cta')).to_have_text('Qaytaman!', timeout=7000)
    settle(page)
    page.screenshot(path=str(tmp_path / 'streak_day6.png'))
    assert page.evaluate('window._pendingStreak') is None
    page.locator('#lu-cta').click()
    expect(page.locator('#levelup')).not_to_have_class(re.compile(r'\bon\b'))
    if checkpoint:
        # This free-user map protects part 4. The celebration must retain
        # the existing next-lesson access boundary: the shared inline Pro
        # sheet (NXT-019 package 3), not the former ads.js limit window.
        expect(page.locator('#hsk-inline-pro')).to_be_visible()
        expect(page.locator('.caa-ov.limit')).to_have_count(0)
    else:
        expect(page.locator('#s-course')).to_be_visible()
    assert len(completed) == 1
    # A daily streak day reports nothing: the server already counted it.
    assert preferences == []
    assert not errors


@pytest.mark.parametrize('lang,streak,count,label,line,cta', [
    ('uz', 2, ['1', '2'], 'kun ketma-ket!', 'Qaytishingizni bilardim! Ertaga ham kutaman.', 'Qaytaman!'),
    ('ru', 2, ['1', '2'], 'дня в ударе!', 'Я знал, что вы вернётесь! Жду вас и завтра.', 'Я вернусь!'),
    ('tj', 2, ['1', '2'], 'рӯз пайдарпай!', 'Медонистам, ки бармегардед! Фардо ҳам интизорам.', 'Бармегардам!'),
    ('ru', 6, ['5', '6'], 'дней в ударе!', 'Горжусь вами!', 'Я вернусь!'),
    ('ru', 7, ['6', '7'], 'дней в ударе!', 'Отличный темп! Завтра так же.', 'Я вернусь!'),
    ('ru', 8, ['7', '8'], 'дней в ударе!', 'Огонь разгорается!', 'Я вернусь!'),
    ('ru', 21, ['20', '21'], 'день в ударе!', 'Шаг за шагом — вот результат!', 'Я вернусь!'),
    ('ru', 1, ['0', '1'], 'день в ударе!', 'Хватит одного урока в день!', 'До завтра!'),
])
def test_streak_day_line_label_and_button(page, lang, streak, count, label, line, cta, tmp_path):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    complete_lesson(page, lang=lang, streak=streak)
    open_streak(page)
    expect(page.locator('.mo-count i')).to_have_text(count)
    expect(page.locator('.mo-label')).to_have_text(label)
    expect(page.locator('.mo-bubble')).to_have_text(line, timeout=7000)
    expect(page.locator('#lu-cta')).to_have_text(cta, timeout=7000)
    if streak in (2, 6):
        settle(page)
        page.screenshot(path=str(tmp_path / f'streak_{lang}_day{streak}.png'))
    page.locator('#lu-cta').click()
    expect(page.locator('#levelup')).not_to_have_class(re.compile(r'\bon\b'))
    assert not errors


def test_without_a_real_week_no_past_day_is_claimed(page):
    complete_lesson(page, streak=3, week=[])
    open_streak(page)
    expect(page.locator('#lu-cta')).to_be_visible(timeout=7000)
    # Only today, which this lesson just made active, is marked.
    expect(page.locator('.mo-dot.on')).to_have_count(1)
    expect(page.locator('.mo-dot.today')).to_have_class(re.compile(r'\bon\b'))


@pytest.mark.parametrize('updated,duplicate,snapshot_duplicate', [
    (False, False, False),
    (True, True, False),
    (True, False, True),
])
def test_already_counted_completion_returns_without_replaying_streak(page, updated, duplicate, snapshot_duplicate):
    complete_lesson(page, updated=updated, duplicate=duplicate, snapshot_duplicate=snapshot_duplicate)
    page.locator('#lu-cta').click()
    expect(page.locator('#levelup')).not_to_have_class(re.compile(r'\bon\b'))
    expect(page.locator('#s-course')).to_be_visible()
    expect(page.locator('#lu-stage .mo')).to_have_count(0)
    expect(page.locator('#lu-stage .sk-flame')).to_have_count(0)
