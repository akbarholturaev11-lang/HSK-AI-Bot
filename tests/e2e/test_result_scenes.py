"""A lesson, a drill, a test and a mistakes review end with a Panda scene
(owner, 2026-12-22), only in the shared card shell.

- the scene fits the outcome and the figures are the session's own;
- the main button works at once and the chain after a lesson is unchanged;
- a drill, an exam, a placement and a mistakes review end the same way, and
  every way out they had still works;
- a test that did not pass is encouraged, never celebrated;
- reduced motion gets one still pose; if the ending cannot load, or the shell is
  off, the previous ending is drawn.

Chromium or WebKit (PWA_E2E_ENGINE).
"""
import re

import pytest

pytest.importorskip("playwright.sync_api")

from tests.e2e.test_card_shell import HOSTS, START, cards, opened  # noqa: E402
from tests.e2e.test_pwa_practice_entry import READY, browser, child, close_contexts  # noqa: E402,F401

FINISH = """o => {
  localStorage.setItem('hsk_result_scenes:v1', JSON.stringify(o.shown || []));
  Object.assign(Flow, {correct: o.correct, graded: o.graded, startedAt: Date.now() - (o.seconds || 0) * 1000});
  window._pendingStreak = o.streak || null; window._pendingCheckpointNextIdx = null; window._pendingLessonEndAd = 0;
  App.showLevelUp(o.type || 'lesson', {ok: true, gamification: {awarded_xp: o.xp}, learning_result: o.learned || undefined}, o.extra || {src: 1});
}"""
SEEN = """() => ({
  scene: (document.querySelector('.rs-top') || {dataset: {}}).dataset.scene || '',
  drawn: !!document.querySelector('.rs-sn svg.hsk-panda-scene'),
  figures: [...document.querySelectorAll('.rs-c')].map(e => e.getAttribute('aria-label')),
  title: (document.querySelector('.rs-h, .rs-lu h2') || {}).textContent || '',
  wide: [...document.querySelectorAll('.rs-h, .rs-lu h2, .rs-c, .rs-foot button, #lu-cta')].filter(e => {
    const r = e.getBoundingClientRect(); return r.width && (r.left < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1);
  }).map(e => e.className || e.id),
})"""


def ending(browser, host="pwa", **options):
    fixture, page = opened(browser, host, **options)
    page.evaluate(START, cards("meaning_guess", 1)[:1])
    page.wait_for_function("window.HSKResult && window.HSKPandaResults")
    page.evaluate("document.querySelector('#flow').classList.remove('on')")
    return fixture, page


@pytest.mark.parametrize("host, language, width, height", [("pwa", "uz", 390, 844), ("telegram", "ru", 320, 568)])
def test_the_scene_fits_the_lesson_and_the_figures_are_its_own(browser, host, language, width, height):
    _, page = ending(browser, host, language=language, width=width, height=height)
    outcomes = [
        (dict(correct=12, graded=12, seconds=200, xp=42), {"trophy", "kick"}, "100%", "3:20"),
        (dict(correct=6, graded=10, seconds=100, xp=30), {"weights", "tea"}, "60%", "1:40"),
        (dict(correct=11, graded=12, seconds=100, xp=38), {"flight", "skate"}, "92%", "1:40"),
        (dict(correct=9, graded=12, seconds=400, xp=35), {"dance", "drum", "bamboo"}, "75%", "6:40"),
    ]
    for outcome, scenes, accuracy, time in outcomes:
        page.evaluate(FINISH, outcome)
        page.wait_for_selector(".rs-sn svg.hsk-panda-scene")
        page.wait_for_timeout(1900)
        seen = page.evaluate(SEEN)
        assert seen["scene"] in scenes and seen["title"] and seen["wide"] == [], seen
        assert [re.search(value, said) is not None for value, said in zip([rf": {outcome['xp']}\b", accuracy, time], seen["figures"])] == [True] * 3, seen
        assert page.locator("#lu-stage .lu-rw").count() == 3
        # The label on gold is dark; white would not read there.
        assert page.evaluate("getComputedStyle(document.querySelector('.rs-g small')).color") == "rgb(61, 42, 0)"
    # Three good lessons in a row: three different scenes.
    shown = []
    for _ in range(3):
        page.evaluate("""() => { Object.assign(Flow, {correct: 9, graded: 12, startedAt: Date.now() - 400000});
          App.showLevelUp('lesson', {ok: true, gamification: {awarded_xp: 35}}, {src: 1}); }""")
        shown.append(page.evaluate(SEEN)["scene"])
    assert sorted(shown) == ["bamboo", "dance", "drum"], shown
    assert page.failures == []


@pytest.mark.parametrize("host", list(HOSTS))
def test_the_button_works_at_once_and_the_chain_is_unchanged(browser, host):
    _, page = ending(browser, host)
    streak = {"prev": 3, "now": 4, "extended": True, "reset": False}
    page.evaluate(FINISH, dict(correct=9, graded=12, seconds=400, xp=35, streak=streak))
    assert page.locator("#levelup.on #lu-cta").is_visible()
    assert "XP" in page.locator("#lu-cta").inner_text()
    page.locator("#lu-cta").click(timeout=700)
    page.wait_for_function("!document.querySelector('.rs-top')")
    assert page.locator("#levelup.on").is_visible(), "the daily streak follows the result"
    # A repeated completion credits nothing and offers nothing.
    page.evaluate(FINISH, dict(correct=9, graded=12, seconds=400, xp=0))
    assert "XP" not in page.locator("#lu-cta").inner_text()
    page.locator("#lu-cta").click()
    page.wait_for_function("!document.querySelector('#levelup').classList.contains('on')")
    # A finished level keeps its own screen.
    page.evaluate(FINISH, dict(correct=9, graded=12, seconds=400, xp=35, type="level"))
    assert page.locator(".rs-top").count() == 0 and page.locator("#levelup.on").is_visible()
    assert page.failures == []


def test_reduced_motion_gets_one_still_pose_at_once(browser):
    _, page = ending(browser)
    page.emulate_media(reduced_motion="reduce")
    page.evaluate(FINISH, dict(correct=12, graded=12, seconds=200, xp=42))
    first = page.locator(".rs-sn").inner_html()
    assert page.evaluate("getComputedStyle(document.querySelector('.rs-c')).opacity") == "1"
    page.wait_for_timeout(500)
    assert page.locator(".rs-sn").inner_html() == first and len(first) > 1500
    # Without it the scene moves.
    page.emulate_media(reduced_motion="no-preference")
    page.evaluate(FINISH, dict(correct=12, graded=12, seconds=200, xp=42))
    first = page.locator(".rs-sn").inner_html()
    page.wait_for_timeout(500)
    assert page.locator(".rs-sn").inner_html() != first
    assert page.failures == []


def test_if_the_ending_cannot_load_the_previous_one_is_drawn(browser):
    _, page = opened(browser, "pwa")
    page.route("**/hsk-result.js*", lambda route: route.abort())
    page.evaluate(START, cards("meaning_guess", 1)[:1])
    page.wait_for_function("window.HSKPandaResults")
    page.evaluate(FINISH, dict(correct=9, graded=12, seconds=400, xp=35))
    assert page.locator(".rs-top").count() == 0
    assert page.locator("#levelup.on .mo-hy-top").is_visible() and page.locator("#levelup.on .lu-rw").count() == 3
    page.locator("#lu-cta").click()
    page.wait_for_function("!document.querySelector('#levelup').classList.contains('on')")
    assert page.failures == []


def practice(browser, kind, shell=True, language="uz"):
    fixture, page = opened(browser, "pwa", shell=shell, language=language)
    page.evaluate("k => RESOURCE.openPractice('/course_v3_' + k + '.html?lang=' + LANG + '&level=hsk1')", kind)
    frame = child(page, kind)
    frame.wait_for_function(READY[kind])
    if shell:
        frame.wait_for_function("window.HSKResult && window.HSKPandaResults")
    return page, frame


@pytest.mark.parametrize("kind, finish", [
    ("recognition", "qi = quiz.length; score = %d; render()"), ("pronunciation", "okCount = %d; finish()")])
def test_a_drill_ends_like_a_lesson_and_both_ways_out_work(browser, kind, finish):
    page, frame = practice(browser, kind)
    total = frame.evaluate("(window.quiz || quiz).length" if kind == "recognition" else "list.length")
    frame.evaluate(finish % total)
    frame.wait_for_selector(".rs-page .rs-sn svg.hsk-panda-scene")
    seen = frame.evaluate(SEEN)
    assert seen["scene"] in ("trophy", "kick") and "dars" not in seen["title"].lower()
    assert seen["figures"] == [f"{total}/{total}", "100%"], seen  # no XP: the server credited none
    # The drill is over: Back leaves at once, it does not ask about a running one.
    assert frame.evaluate("HskPwaPracticeBoot.backCloses()")
    again = frame.locator(".rs-foot .rs-ghost")
    again.click()
    frame.wait_for_function("!document.querySelector('.rs-page')")
    frame.wait_for_function("!HskPwaPracticeBoot.backCloses()", timeout=9000)  # a new drill runs
    frame.evaluate(finish % 2)
    frame.wait_for_selector(".rs-page")
    assert frame.evaluate(SEEN)["scene"] in ("weights", "tea")
    frame.locator(".rs-foot .rs-main").click()
    page.wait_for_function("!document.querySelector('#pwa-practice-layer iframe')")
    assert page.failures == []


def test_a_mistakes_review_names_what_was_fixed(browser):
    page, frame = practice(browser, "mistakes", language="ru")
    frame.locator("#content button[onclick='startReview()']").click()
    frame.wait_for_selector("#review:not([hidden]) .rv-opt")
    frame.evaluate("renderResult({ok: true, score: 4, total: 5, cleared: 2, remaining: 28, reward: {awarded_xp: 5}})")
    frame.wait_for_selector(".rs-page .rs-sn svg.hsk-panda-scene")
    seen = frame.evaluate(SEEN)
    assert seen["title"] == "Ошибки исправлены!" and seen["figures"] == ["+5", "4/5", "80%"], seen
    assert "28" in frame.locator(".rs-p").inner_text() and "2" in frame.locator(".rs-p").inner_text()
    assert frame.locator(".rs-foot button").count() == 1
    assert page.failures == []


def test_an_exam_is_celebrated_only_when_it_is_passed(browser):
    page, frame = practice(browser, "test")
    frame.locator("#ex-list [onclick^='openExam(']").first.click()
    frame.wait_for_selector("#exam.on .ptop")
    result = """([percent, passed, xp]) => renderExamResult({ok: true, percent, passed,
      section_scores: {listening: {total: 5, percent: 80}, reading: {total: 5, percent: 40}},
      wrong_items: [{question: '我是学生', correct_answer: 'Men talabaman'}], reward: {awarded_xp: xp}})"""
    frame.evaluate(result, [42, False, 0])
    frame.wait_for_selector("#exam .rs-page .rs-sn svg.hsk-panda-scene")
    seen = frame.evaluate(SEEN)
    assert seen["scene"] == "encourage" and seen["figures"] == ["42%"], seen
    assert frame.locator(".rs-c small").inner_text() == "To'g'ri", "no praise beside a failed test"
    assert frame.locator(".rs-rays").count() == 0
    assert "Men talabaman" in frame.locator(".rs-extra").inner_text()
    frame.evaluate(result, [78, True, 10])
    seen = frame.evaluate(SEEN)
    assert seen["scene"] in ("dance", "drum", "bamboo") and seen["figures"] == ["+10", "78%"], seen
    assert frame.locator(".rs-page").count() == 1
    # The way on from a passed test is the list; it stays usable afterwards.
    frame.locator(".rs-foot .rs-main").click()
    frame.wait_for_function("document.getElementById('hub').style.display === 'block' && !document.querySelector('.rs-page')")
    frame.evaluate("runPlacement()")
    frame.evaluate("pans = [true, true, true, false, false, false]; pResult()")
    frame.wait_for_selector("#placement .rs-page .rs-sn svg.hsk-panda-scene")
    seen = frame.evaluate(SEEN)
    # Three of six is a level, not a failure.
    assert seen["scene"] in ("dance", "drum", "bamboo") and seen["figures"] == ["3/6"] and "HSK 2" in seen["title"], seen
    assert page.failures == []


def test_without_the_shell_every_ending_is_the_previous_one(browser):
    fixture, page = opened(browser, "pwa", shell=False)
    page.evaluate(FINISH, dict(correct=9, graded=12, seconds=400, xp=35))
    assert page.locator(".rs-top").count() == 0 and page.locator("#levelup.on .mo-hy-top").is_visible()
    page.evaluate("App.closeLevelUp()")
    page.evaluate("RESOURCE.openPractice('/course_v3_recognition.html?lang=uz&level=hsk1')")
    frame = child(page, "recognition")
    frame.wait_for_function(READY["recognition"])
    frame.evaluate("qi = quiz.length; score = 7; render()")
    frame.wait_for_function("((document.querySelector('.done h3') || {}).innerText || '').startsWith('7 / ')")
    assert frame.locator(".rs-page").count() == 0
    assert not any(name in path for path in fixture.requests for name in ("hsk-result.js", "hsk-panda-results.js"))
    assert page.failures == []


WAY = {"title": "7-dars · 你好", "done": 3, "from": 2, "total": 5}
LOOP = {"version": 1, "mission": {
    "status": "practised", "statement": "Я узнаю китайское слово со значением «изначально, вообще-то».",
    "example": {"zh": "本来", "pinyin": "běnlái", "translation": "изначально, вообще-то"}},
    "goal": {"emphasis": "demonstrated_tasks", "demonstrated_by_mode": {"choice": 4},
             "recognition_coverage": {"level": "hsk4", "exposed_words": 142, "vocabulary_words_total": 600}}}
# Every text on the light part of the stage, with the contrast of its colour on the nearest painted background.
READABLE = r"""() => {
  const rgb = text => (/rgba?\(([^)]*)\)/.exec(text) || ['', '0,0,0,0'])[1].split(',').map(Number);
  const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
  const under = el => { for (; el; el = el.parentElement) { const c = rgb(getComputedStyle(el).backgroundColor); if (c.length < 4 || c[3] > .5) return c.slice(0, 3); } return [255, 255, 255]; };
  return [...document.querySelectorAll('#lu-stage .lu-detail *, #lu-stage .ru-wrap *')].filter(el =>
    [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())).map(el => {
      const a = lum(rgb(getComputedStyle(el).color).slice(0, 3)), b = lum(under(el));
      return [el.textContent.trim(), Math.round(10 * (Math.max(a, b) + .05) / (Math.min(a, b) + .05)) / 10];
    });
}"""


@pytest.mark.parametrize("host, width, height", [("pwa", 390, 844), ("telegram", 320, 568)])
def test_progress_stands_under_the_figures_and_the_learned_step_is_light(browser, host, width, height):
    """Owner, 2026-12-25: no progress under the congratulations, and the second step had stayed in the old dark look."""
    _, page = ending(browser, host, language="ru", width=width, height=height)
    page.evaluate(FINISH, dict(correct=10, graded=12, seconds=180, xp=20, extra={"src": 7, "way": WAY, "loopResult": LOOP}))
    line = page.locator(".rs-way")
    line.wait_for()
    assert line.get_attribute("aria-label") == "7-dars · 你好, 3 / 5"
    assert line.locator("b").inner_text() == "3 / 5"
    page.wait_for_function("document.querySelector('.rs-way u').style.width === '60%'")
    assert page.locator("#lu-cta").inner_text().upper() == "ЗАБРАТЬ XP"
    page.locator("#lu-cta").click()
    page.locator(".lu-detail").wait_for()
    assert page.evaluate("document.querySelector('#levelup').classList.contains('mo-hy-on')")
    # The card says the word and its meaning; the sentence that repeats them is not drawn, and the XP is taken once.
    assert page.locator(".lu-loop-mission strong").count() == 0
    assert page.locator(".lu-example .han").inner_text() == "本来"
    assert page.locator(".lu-goal > span > b").inner_text() == "142 / 600"
    assert page.locator("#lu-cta").inner_text().upper() == "ПРОДОЛЖИТЬ"
    assert min(value for _, value in page.evaluate(READABLE)) >= 4.5, page.evaluate(READABLE)
    assert page.evaluate("(s => s.scrollHeight <= s.clientHeight)(document.querySelector('#lu-stage'))")
    assert page.failures == []


@pytest.mark.parametrize("way, width", [(dict(WAY, **{"from": 3}), "60%"), (dict(WAY, done=5, **{"from": 4}), "100%")])
def test_the_progress_line_moves_only_for_a_part_finished_now(browser, way, width):
    _, page = ending(browser)
    page.emulate_media(reduced_motion="no-preference")
    page.evaluate(FINISH, dict(correct=10, graded=12, seconds=180, xp=5, extra={"src": 7, "way": way}))
    assert page.evaluate("document.querySelector('.rs-way u').style.width") == ("60%" if way["from"] == 3 else "80%")
    page.wait_for_timeout(2300)
    assert page.evaluate("document.querySelector('.rs-way u').style.width") == width
    page.evaluate(FINISH, dict(correct=10, graded=12, seconds=180, xp=0, extra={"src": 7}))
    assert page.locator(".rs-way").count() == 0
    # No XP, no XP card: a finished lesson past the day's limit.
    assert page.locator(".rs-c").count() == 2


def test_the_league_board_after_a_result_is_readable(browser):
    """It was white on white when it came straight after the result, before the next part."""
    _, page = ending(browser, "telegram", language="uz")
    page.evaluate(FINISH, dict(correct=10, graded=12, seconds=180, xp=20))
    page.evaluate("""() => {
      const u = (rank, name, xp, me) => ({rank, name, display_name: name, weekly_xp: xp, league_points: xp, is_current_user: !!me});
      pendingRankUp = {before: 9, after: 7, board: [u(6, 'Aziz', 340), u(7, 'Siz', 320, true), u(8, 'Bek', 310)]};
      App.openCheckpointNext();
    }""")
    page.locator(".ru-row.me").wait_for()
    assert page.locator(".ru-row").count() == 3
    assert min(value for _, value in page.evaluate(READABLE)) >= 4, page.evaluate(READABLE)
    page.wait_for_function("!document.querySelector('#lu-cta').disabled")
    assert page.failures == []
