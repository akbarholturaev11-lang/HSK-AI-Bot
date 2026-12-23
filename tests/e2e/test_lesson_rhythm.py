"""The rhythm of a lesson (owner, 2026-12-22), only in the shared card shell.

- the bar warms at 3, 5 and 10 correct in a row and cools on a mistake;
- every fifth one gets a short line that never covers or locks the button;
- one quiet line when a long run breaks, one calm line on a new learner's
  first mistake, one record a lesson, one Panda card in the middle;
- the run continues through the day and the lesson reports it to the server;
- leaving says how many minutes are left; listening can be put off;
- with the shell off nothing of this exists and the previous effects stay.

Chromium or WebKit (PWA_E2E_ENGINE).
"""
import pytest

pytest.importorskip("playwright.sync_api")

from tests.e2e.sounds import heard, listen, wait_heard  # noqa: E402
from tests.e2e.test_card_shell import HOSTS, cards, opened  # noqa: E402
from tests.e2e.test_pwa_practice_entry import browser, close_contexts  # noqa: E402,F401

START = """o => {
  Object.assign(MAP.progress, {completed: 9, local_date: browserLocalIso(), last_activity_date: browserLocalIso()}, o.progress || {});
  if (o.run) MAP.run = o.run;
  Object.assign(Flow, {queue: o.cards, i: o.at || 0, correct: 0, graded: 0, streak: 0, mistakes: [], lessonIdx: 0,
    test: null, challenge: null, exitRequired: [], pilotFailures: {}, _cheered: false, _wrongPending: false, startedAt: Date.now()});
  const lesson = Object.assign({}, allLessons()[0], {status: 'current', preview_half: false}, o.lesson || {});
  rhythmStart(lesson);
  HP = 5; document.querySelector('#flow').classList.add('on'); renderFlowCard();
}"""
STATE = """() => {
  const q = s => document.querySelector(s), text = s => (q(s) || {textContent: ''}).textContent;
  return {heat: Number(q('#flow .fpbar').dataset.heat || 0), beat: text('.rh-beat b'), record: text('.rh-beat small'),
    lost: text('.rh-lost'), calm: text('.rh-calm span'), run: Flow.streak, glow: getComputedStyle(q('#edgeglow')).display,
    combo: q('#combo').classList.contains('on')};
}"""


def begin(browser, host="pwa", kind="meaning_guess", count=14, language="uz", width=390, height=844, shell=True, **options):
    fixture, page = opened(browser, host, language=language, width=width, height=height, shell=shell)
    pool = cards(kind, 1, 3, 8)
    page.evaluate(START, {"cards": options.pop("queue", None) or [pool[i % len(pool)] for i in range(count)], **options})
    page.wait_for_selector("#f-body .opt")
    return fixture, page


def reply(page, ok=True, on=True):
    page.evaluate("ok => { const c = Flow.queue[Flow.i], k = ok ? c.correct_index : (c.correct_index + 1) % c.options.length;"
                  " document.querySelectorAll('#f-body .opt')[k].click(); }", ok)
    page.wait_for_selector("#f-bar.show")
    seen = page.evaluate(STATE)
    if on:
        page.click("#f-barbtn")
        page.wait_for_selector("#f-bar:not(.show)", state="attached")
    return seen


@pytest.mark.parametrize("host, language, width, height", [("pwa", "uz", 390, 844), ("telegram", "ru", 320, 568)])
def test_the_bar_warms_and_every_fifth_answer_gets_a_line_that_locks_nothing(browser, host, language, width, height):
    _, page = begin(browser, host, language=language, width=width, height=height, count=30, lesson={"preview_half": True})
    seen = [reply(page, on=index != 4) for index in range(5)]
    assert [s["heat"] for s in seen] == [0, 0, 1, 1, 2]
    word = {"uz": "5 ketma-ket!", "ru": "5 подряд!"}[language]
    assert [s["beat"] for s in seen] == ["", "", "", "", word]
    assert all(s["glow"] == "none" and not s["combo"] and not s["record"] for s in seen)
    page.wait_for_timeout(350)
    box = page.evaluate("""() => { const b = document.querySelector('.rh-beat').getBoundingClientRect(), p = document.querySelector('#f-bar').getBoundingClientRect(),
      n = document.querySelector('#f-barbtn').getBoundingClientRect(), top = document.elementFromPoint(n.left + n.width / 2, n.top + n.height / 2);
      return {over: b.bottom <= p.top + 1, inside: b.left >= 0 && b.right <= innerWidth && b.top >= 0, button: top.id}; }""")
    assert box == {"over": True, "inside": True, "button": "f-barbtn"}
    page.wait_for_function("!document.querySelector('.rh-beat')", timeout=2000)
    page.click("#f-barbtn")
    seen = [reply(page) for _ in range(5)]
    assert [s["heat"] for s in seen] == [2, 2, 2, 2, 3] and [bool(s["beat"]) for s in seen] == [False] * 4 + [True]
    broken = reply(page, ok=False)
    assert broken["heat"] == 0 and broken["run"] == 0 and broken["lost"].startswith({"uz": "10 ta", "ru": "Было 10"}[language])
    assert reply(page, ok=False)["lost"] == ""
    assert page.failures == []


def test_a_new_learners_first_mistake_is_calm_once_and_the_lesson_goes_on(browser):
    _, page = begin(browser, progress={"completed": 1})
    for _ in range(5):
        reply(page)
    first = reply(page, ok=False, on=False)
    assert first["calm"] == "Xato qilish ham o'rganish." and first["lost"] == ""
    page.wait_for_selector(".rh-pd svg.hsk-panda-scene")
    page.click("#f-barbtn")
    assert page.evaluate("Flow.i") == 6 and page.locator("#f-body .cheer").count() == 0
    # The same bar serves the personal review: the line does not stay in it.
    assert page.locator("#f-bar .rh-calm").count() == 0
    assert reply(page, ok=False)["calm"] == ""


@pytest.mark.parametrize("progress, calm", [
    ({"completed": 3}, False), ({"completed": 40, "last_activity_date": "2026-01-02", "local_date": "2026-01-10"}, False),
    ({"completed": 40, "last_activity_date": "2026-01-02", "local_date": "2026-01-11"}, True)])
def test_the_calm_line_is_for_the_first_three_lessons_and_for_a_return(browser, progress, calm):
    _, page = begin(browser, progress=progress)
    assert bool(reply(page, ok=False)["calm"]) is calm


def test_the_run_goes_on_from_the_days_last_lesson_and_beats_the_record_once(browser):
    _, page = begin(browser, run={"n": 8, "best": 12}, count=30, lesson={"preview_half": False}, at=16)
    assert page.evaluate(STATE)["heat"] == 2
    seen = [reply(page) for _ in range(7)]
    assert [s["run"] for s in seen] == list(range(9, 16))
    assert [s["beat"] for s in seen] == ["", "10 ketma-ket!", "", "", "13 ketma-ket!", "", "15 ketma-ket!"]
    assert [s["record"] for s in seen] == ["", "", "", "", "Yangi rekord", "", ""]


def test_a_run_climbs_sparks_and_rings_at_the_record(browser):
    _, page = begin(browser, run={"n": 2, "best": 12}, count=30, lesson={"preview_half": False}, at=16)
    listen(page)
    for ok in (True, True, True, False, True):
        reply(page, ok)
    assert heard(page) == ["right3", "right4", "run5", "no", "right1"]
    page.evaluate("PLAYED.length = 0; Flow.rhythm.run = 9")
    for _ in range(4):
        reply(page)
    assert heard(page) == ["run10", "right5", "right5", "record"]


def test_every_pair_knocks_and_the_last_one_is_the_answer(browser):
    first, pair = cards("meaning_guess", 1, 3, 8)[0], cards("match_pairs", 1, 3, 8)[0]
    _, page = begin(browser, run={"n": 3, "best": 12}, queue=[first, pair, first], lesson={"preview_half": False})
    reply(page)
    page.wait_for_selector("#mL .pcell")
    listen(page)
    page.evaluate("""() => { const last = Flow.queue[1].pairs.length - 1; _mL(0); _mR(last);
      for (let i = 0; i <= last; i++) { _mL(i); _mR(i); } }""")
    page.wait_for_selector("#f-bar.show.ok")
    assert heard(page) == ["no"] + ["tile"] * (len(pair["pairs"]) - 1) + ["run5"]


@pytest.mark.parametrize("options", [
    {"progress": {"local_date": "2026-01-02"}}, {"lesson": {"status": "done"}}])
def test_yesterdays_run_and_a_repeated_lesson_start_from_nothing(browser, options):
    _, page = begin(browser, run={"n": 8, "best": 12}, **options)
    assert page.evaluate("[Flow.streak, Flow.rhythm.saved]") == [0, "lesson" not in options]


def test_the_middle_card_comes_once_and_can_be_switched_off(browser):
    _, page = begin(browser, count=10)
    for _ in range(5):
        reply(page)
    page.wait_for_selector("#f-body .rh-half svg.hsk-panda-scene")
    assert page.text_content(".rh-half .cbub") == "Yarmi tugadi, zo'r!"
    page.click("#f-cta")
    page.wait_for_selector("#f-body .opt")
    assert page.evaluate("Flow.i") == 5
    page.evaluate("App.pinyinSheet()")
    row = page.locator("#sheet [role=switch]")
    assert row.get_attribute("aria-checked") == "true"
    row.click()
    assert page.locator("#sheet [role=switch]").get_attribute("aria-checked") == "false"
    page.evaluate("App.closeSheet()")
    pool = cards("meaning_guess", 1)
    page.evaluate(START, {"cards": [pool[i % len(pool)] for i in range(10)]})
    for _ in range(6):
        page.wait_for_selector("#f-body .opt")
        reply(page)
    assert page.evaluate("Flow.i") == 6


def test_leaving_says_the_minutes_left_and_staying_keeps_the_card(browser):
    _, page = begin(browser, count=8, at=2)
    page.evaluate("App.requestExitFlow()")
    page.wait_for_selector("#sheet .rh-quit svg")
    # Six cards left at 20 seconds each.
    assert page.text_content("#sheet h2") == "Yana 2 daqiqa qoldi!"
    page.wait_for_timeout(500)
    page.click("#sheet .scta")
    assert page.evaluate("[Flow.i, document.querySelector('#flow').classList.contains('on')]") == [2, True]
    page.evaluate("Flow.rhythm.times = [60, 60, 60]; App.requestExitFlow()")
    assert page.text_content("#sheet h2") == "Yana 6 daqiqa qoldi!"
    page.wait_for_timeout(500)
    page.click("#sheet .lex-leave")
    assert page.evaluate("[document.querySelector('#flow').classList.contains('on'), Flow.rhythm, document.querySelector('.fpbar').dataset.heat || '']") == [False, None, ""]


def test_listening_can_be_put_off_for_this_lesson_only(browser):
    heard, plain = cards("listening_choice", 1, 3), cards("meaning_guess", 1)
    free = next(card for card in heard if not card.get("objective_id"))
    needed = {**free, "objective_id": "exit"}
    queue = [plain[0], free, free, plain[0], needed, free, plain[0]]
    _, page = begin(browser, queue=queue, progress={"completed": 1})
    assert page.locator(".rh-mute").count() == 0
    reply(page)
    page.wait_for_selector(".rh-mute")
    assert page.text_content(".rh-mute") == "Hozir eshita olmayman"
    page.click(".rh-mute")
    page.wait_for_function("Flow.i === 3")
    assert page.evaluate("[Flow.graded, Flow.mistakes.length, HP, Flow.streak]") == [1, 0, 5, 1]
    reply(page)
    # The exit ticket's own listening card stays and offers no way round it.
    page.wait_for_function("Flow.i === 4")
    page.wait_for_timeout(100)
    assert page.locator(".rh-mute").count() == 0
    reply(page)
    page.wait_for_function("Flow.i === 6")
    page.evaluate(START, {"cards": queue, "at": 1})
    page.wait_for_selector(".rh-mute")


@pytest.mark.parametrize("host", list(HOSTS))
def test_the_lesson_reports_its_run_and_a_confirmed_record_ends_it(browser, host):
    _, page = begin(browser, host, run={"n": 2, "best": 11}, count=30, at=17)
    page.emulate_media(reduced_motion="no-preference")
    page.wait_for_function("window.HSKResult && window.HSKPandaResults")
    page.evaluate("""() => { window.sent = null; window._apiPost = _apiPost = (path, body) => { sent = {path, run: body.run};
      const n = body.run.max; return Promise.resolve(new Response(JSON.stringify({ok: true, completed_lessons_count: 1, gamification:
        {awarded_xp: 20, xp: 20, streak: 1, previous_streak: 1, streak_updated: false, run: {n: body.run.end, best: n, record: n}}}), {status: 200})); };
      App.requestExitFlow = () => 0; Flow.queue = Flow.queue.slice(0, 29); }""")
    listen(page)
    for _ in range(12):
        reply(page)
    assert page.evaluate("sent.run") == {"graded": 12, "max": 14, "end": 14}
    page.wait_for_selector(".rs-top[data-scene=record]")
    assert page.text_content(".rs-lu h2") == "14 ketma-ket, rekord!"
    assert page.evaluate("MAP.run") == {"n": 14, "best": 14}
    page.wait_for_function("PLAYED.filter(name => name === 'tile').length === 3")
    assert heard(page)[-4:] == ["finish", "tile", "tile", "tile"]


def test_a_skip_test_warms_but_carries_nothing_and_a_challenge_stays_quiet(browser):
    _, page = begin(browser, run={"n": 9, "best": 12}, count=9)
    page.evaluate("() => { Flow.lessonIdx = null; Flow.test = {idx: 0}; Flow.i = 0; Flow.streak = 0; rhythmStart(null); renderFlowCard(); }")
    assert [reply(page)["heat"] for _ in range(5)] == [0, 0, 1, 1, 2]
    page.evaluate("App.requestExitFlow()")
    assert page.locator("#sheet .rh-quit").count() == 0
    page.evaluate("() => { App.closeSheet(); Flow.test = null; Flow.challenge = {id: 1, answers: []}; rhythmEnd(); Flow.i = 0; Flow.streak = 4; renderFlowCard(); }")
    page.wait_for_function("!document.querySelector('.rh-beat')")
    seen = reply(page)
    assert (seen["heat"], seen["beat"], seen["combo"]) == (0, "", False)


def test_reduced_motion_keeps_the_line_still(browser):
    _, page = begin(browser, count=30, lesson={"preview_half": True})
    page.emulate_media(reduced_motion="reduce")
    seen = [reply(page, on=index != 4) for index in range(5)]
    assert seen[-1]["beat"] == "5 ketma-ket!"
    assert page.evaluate("getComputedStyle(document.querySelector('.rh-beat')).animationName") == "none"


def test_without_the_shell_the_previous_effects_stay(browser):
    _, page = begin(browser, count=30, shell=False)
    assert page.evaluate("[Flow.rhythm, typeof HSKLessonRhythm]") == [None, "undefined"]
    seen = [reply(page, on=index != 4) for index in range(5)]
    assert seen[-1]["combo"] and seen[-1]["glow"] != "none" and seen[-1]["heat"] == 0 and seen[-1]["beat"] == ""
    page.evaluate("App.requestExitFlow()")
    assert page.text_content("#sheet h2") == "Darsdan chiqasizmi?"
