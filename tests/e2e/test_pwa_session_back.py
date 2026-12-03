"""Task 2.6: back during an active lesson, test exam or Mistakes review (PWA).

During a session an edge swipe must not drag the screen. A completed swipe,
browser back and (test, review) the ✕ open the exit confirmation. Cancel keeps
the same question and the answers so far; a confirmed exit leaves through the
existing path (`confirmExitFlow`, `exitExam`, `closeReview`) in one history
step, and the lesson's promised resume holds on both of its paths
(`saveLessonResume()` and `Foundation.pause()`). Outside a session the swipe
still drags as today, and Telegram keeps the test's immediate exit.

Chromium or WebKit (PWA_E2E_ENGINE). Touches are synthetic events dispatched
to the page that owns the gesture: the course for the lesson, the practice
page for the exam and the review.
"""
import json
from urllib.parse import urlsplit

import pytest

from tests.e2e.test_pwa_learning_parity import LearningPage, ORIGIN, STATIC
from tests.e2e.test_pwa_practice_entry import (  # noqa: F401  (fixtures)
    EXAM, READY, REVIEW, PracticePage, browser, child, close_contexts, open_practice, wait_revealed)

ROOT = STATIC.parent.parent

# A left-edge swipe on this document: touchstart at x0, eight moves to x1, an optional
# release. Returns whether a move was claimed and the largest transform seen on the
# watched elements during the moves.
SWIPE_JS = """([x0, x1, release, watched]) => {
  const target = document.elementFromPoint(Math.max(1, x0), 420) || document.body;
  const fire = (type, x) => { const ev = new Event(type, {bubbles: true, cancelable: true});
    const t = {clientX: x, clientY: 420, screenX: x, screenY: 420, target, identifier: 1};
    Object.defineProperty(ev, 'touches', {value: type === 'touchend' ? [] : [t]});
    Object.defineProperty(ev, 'changedTouches', {value: [t]}); target.dispatchEvent(ev); return ev; };
  const moved = sel => [...document.querySelectorAll(sel)].some(el => {
    const m = getComputedStyle(el).transform; return (m && m !== 'none' && m !== 'matrix(1, 0, 0, 1, 0, 0)')
      || el.classList.contains('nb-drag'); });
  fire('touchstart', x0); let claimed = false, dragged = false;
  for (let i = 1; i <= 8; i++) {
    claimed = fire('touchmove', x0 + (x1 - x0) * i / 8).defaultPrevented || claimed;
    dragged = dragged || watched.some(moved);
  }
  if (release) fire('touchend', x1);
  return {claimed, dragged};
}"""
# The release of a swipe left held by SWIPE_JS.
RELEASE_JS = """() => { const ev = new Event('touchend', {bubbles: true, cancelable: true});
  Object.defineProperty(ev, 'touches', {value: []}); Object.defineProperty(ev, 'changedTouches', {value: []});
  document.body.dispatchEvent(ev); }"""


def copy(lang, page):
    messages = json.loads((ROOT / f"localization/ui/{lang}/miniapp.json").read_text())["messages"]
    common = json.loads((ROOT / f"localization/ui/{lang}/common.json").read_text())["messages"]
    base = f"ui.course_v3_{page}.exitConfirm"
    return {"title": messages[base + ".title"], "body": messages[base + ".body"],
            "keep": messages[base + ".keep"], "exit": common["action.exit"]}


# ---------------------------------------------------------------- the lesson

class LessonPage(LearningPage):
    """The learning fixture plus a real lesson start and its content."""

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if path == "/api/v3/pwa/lesson/start":
            route.fulfill(json={"ok": True, "allowed": True}, headers={"X-HSK-PWA-User-ID": "31"})
        elif path.startswith("/api/v3/pwa/lesson/content/"):
            level, order = path.rstrip("/").split("/")[-2:]
            lesson = json.loads((STATIC / f"course_v3_data/{level}/lesson_{int(order):02d}.json").read_text())
            route.fulfill(json=lesson, headers={"X-HSK-PWA-User-ID": "31"})
        else:
            super().serve(route)


def open_lesson(browser, lang="uz"):
    page = LessonPage(lang=lang).open(browser)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.evaluate("startLesson(0)")
    page.wait_for_function("document.querySelector('#flow.on') && Flow.queue.length > 3")
    # A learner a few cards in: the save path must keep this exact card.
    page.evaluate("Flow.i = 2; renderFlowCard()")
    return page, errors


def lesson_state(page):
    return page.evaluate("""() => ({on: document.getElementById('flow').classList.contains('on'), i: Flow.i,
      card: (Flow.queue[Flow.i] || {}).card_id || '', sheet: !!document.querySelector('#sheet.on.lesson-exit-confirm')})""")


def test_a_lesson_does_not_follow_the_finger_and_a_swipe_asks_first(browser):
    page, errors = open_lesson(browser)
    before = lesson_state(page)
    gesture = page.evaluate(SWIPE_JS, [4, 300, False, ["#flow"]])
    assert gesture == {"claimed": True, "dragged": False}, "the lesson screen must not follow the finger"
    assert page.evaluate("getComputedStyle(document.getElementById('flow')).transform") == "none"
    assert not page.locator(".nb-scrim").count()
    page.evaluate(RELEASE_JS)
    page.locator("#sheet.on.lesson-exit-confirm").wait_for()
    assert lesson_state(page) == {**before, "sheet": True}
    # Cancel keeps the same card.
    page.locator("#sheet.on .scta:not(.ghost)").click()
    page.wait_for_function("!document.querySelector('#sheet.on')")
    assert lesson_state(page) == before
    # A short swipe asks nothing and moves nothing.
    assert page.evaluate(SWIPE_JS, [4, 30, True, ["#flow"]])["dragged"] is False
    page.wait_for_timeout(300)
    assert lesson_state(page) == before
    assert errors == []


def test_browser_back_in_a_lesson_asks_then_closes_the_question_in_one_step(browser):
    page, errors = open_lesson(browser)
    before = lesson_state(page)
    page.evaluate("history.back()")
    page.locator("#sheet.on.lesson-exit-confirm").wait_for()
    page.evaluate("history.back()")
    page.wait_for_function("!document.querySelector('#sheet.on')")
    assert lesson_state(page) == before
    assert page.evaluate("NavBack._guarded")
    assert errors == []


def test_a_confirmed_lesson_exit_keeps_the_promised_resume(browser):
    page, errors = open_lesson(browser)
    before = lesson_state(page)
    page.evaluate(SWIPE_JS, [4, 300, True, ["#flow"]])
    page.locator("#sheet.on.lesson-exit-confirm .lex-leave").click()
    page.wait_for_function("!document.querySelector('#flow.on')")
    assert page.evaluate("SCREEN") == "course"
    saved = page.evaluate("JSON.parse(localStorage.getItem(lessonResumeKey(MAP.level, allLessons()[0].n)))")
    assert saved["i"] == before["i"]
    # The resume it promised: the same card when the part opens again.
    page.evaluate("startLesson(0)")
    page.wait_for_function("document.querySelector('#flow.on') && Flow.queue.length > 3")
    assert lesson_state(page)["i"] == before["i"]
    assert errors == []


def foundation_step(page):
    card = page.evaluate("Foundation.queue[Foundation.i]")
    if card.get("_guided"):
        page.locator('[onclick="Foundation.guidedCorrect()"]').click()
        page.locator("#f-barbtn").click()
    elif card["type"] in ("choice", "listen_choice"):
        page.locator(f'#f-body .opt[data-k="{card["correct_index"]}"]').click()
        page.locator("#f-barbtn").click()
    elif card["type"] == "builder":
        for token in card["answer_tokens"]:
            page.locator("#foundation-bank button").filter(has_text=token).first.click()
        page.locator("#f-barbtn").click()
    elif card["type"] == "speak":
        page.locator('[onclick="Foundation.skipSpeak()"]').click()
    else:
        page.locator("#f-cta").click()


def test_a_confirmed_foundation_exit_pauses_and_resumes_where_it_left(browser):
    fixture = LessonPage(required=True)
    page = fixture.open(browser)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.wait_for_function("Foundation.active && Foundation.data")
    while page.evaluate("Foundation.i") < 2:
        foundation_step(page)
    at = page.evaluate("Foundation.i")
    gesture = page.evaluate(SWIPE_JS, [4, 300, True, ["#flow"]])
    assert gesture["dragged"] is False
    page.locator("#sheet.on.lesson-exit-confirm .lex-leave").click()
    page.wait_for_function("!document.querySelector('#flow.on') && !Foundation.active")
    saved = page.evaluate("foundationCachedState(Foundation.data.id, Foundation.data.version)")
    assert saved["i"] == at
    page.evaluate("startLesson(0)")
    page.wait_for_function("Foundation.active && document.querySelector('#flow.on')")
    assert page.evaluate("Foundation.i") == at
    assert errors == []


def test_outside_a_session_the_swipe_still_drags(browser):
    page, errors = open_lesson(browser)
    page.evaluate(SWIPE_JS, [4, 300, True, ["#flow"]])
    page.locator("#sheet.on.lesson-exit-confirm .lex-leave").click()
    page.wait_for_function("!document.querySelector('#flow.on')")
    # The part's start sheet, over the course: it follows the finger and one swipe closes it.
    page.evaluate("openLessonSheet(0)")
    page.locator("#sheet.on").wait_for()
    page.wait_for_timeout(400)
    assert page.evaluate(SWIPE_JS, [4, 300, True, ["#sheet"]])["dragged"] is True
    page.wait_for_function("!document.querySelector('#sheet.on')")
    assert page.evaluate("SCREEN") == "course"
    assert errors == []


# ------------------------------------------------------- the test and review

QUESTIONS = [("你好", ["salom", "rahmat", "xayr", "ha"]), ("谢谢", ["rahmat", "salom", "yo'q", "ha"]),
             ("再见", ["xayr", "salom", "rahmat", "yo'q"])]


class SessionPage(PracticePage):
    """The practice pages with a real three-question exam and review."""

    def __init__(self, language="uz"):
        super().__init__(language)
        self.completes = []

    def answer(self, path, route):
        if path == EXAM:
            route.fulfill(json={"ok": True, "session": {"id": "exam:e2e", "level": "hsk1", "duration_min": 10,
                "questions": [{"id": f"q{i}", "section": "reading", "sentence": zh, "options": options}
                              for i, (zh, options) in enumerate(QUESTIONS)]}})
        elif path == REVIEW:
            route.fulfill(json={"ok": True, "session": {"id": "review:e2e", "questions": [
                {"id": f"r{i}", "format": "meaning_choice", "category": "word", "prompt": "Ma'noni tanlang",
                 "sentence": zh, "options": options} for i, (zh, options) in enumerate(QUESTIONS)]}})
        elif path == "/api/v3/pwa/mistakes/review/answer":
            chosen = route.request.post_data_json["selected_index"]
            route.fulfill(json={"ok": True, "selected_index": chosen, "correct_index": 0,
                                "correct": chosen == 0, "correct_answer": "salom"})
        elif path in ("/api/v3/pwa/exams/complete", "/api/v3/pwa/mistakes/review/complete"):
            self.completes.append(path)
            route.fulfill(status=503, json={"ok": False})
        else:
            super().answer(path, route)


EXAM_STATE = """() => ({on: document.getElementById('exam').classList.contains('on'), ei, answers: JSON.stringify(eans),
  lead: (document.querySelector('#exam .qlead') || {}).textContent || '',
  sheet: !!document.querySelector('#exam-exit:not([hidden])')})"""
REVIEW_STATE = """() => ({on: !document.getElementById('review').hidden, idx: RV && RV.idx,
  answers: RV && JSON.stringify(RV.answers), text: (document.querySelector('#rv-body') || {}).textContent || '',
  sheet: !!document.querySelector('#review-exit:not([hidden])')})"""
SESSION = {
    "test": {"start": "#ex-list [onclick^='openExam(']", "ready": "#exam.on .ptop", "state": EXAM_STATE,
             "sheet": "#exam-exit", "keep": "#exam-exit .cta", "exit": "#exam-exit .ghost",
             "close": "#exam .ix2", "watched": ["#exam", ".wrap", "body"]},
    "mistakes": {"start": "#content button[onclick='startReview()']", "ready": "#review:not([hidden]) .rv-opt",
                 "state": REVIEW_STATE, "sheet": "#review-exit", "keep": "#review-exit .go",
                 "exit": "#review-exit .lt", "close": "#review .rv-top .ix", "watched": ["#review", ".wrap", "body"]},
}


def answer_one(frame, kind):
    if kind == "test":
        frame.locator("#exam .opt").first.click()
        frame.wait_for_function("ei === 1 && !!document.querySelector('#exam .ptop')")
    else:
        frame.locator("#rv-opts .rv-opt").first.click()
        frame.locator("#rv-foot button").click()
        frame.wait_for_function("RV && RV.idx === 1 && !RV.locked")


def open_session(browser, kind, lang="uz"):
    fixture = SessionPage(lang)
    page, _, errors = open_practice(fixture, browser, kind)
    frame = child(page, kind)
    wait_revealed(page)
    case = SESSION[kind]
    frame.locator(case["start"]).first.click()
    frame.wait_for_selector(case["ready"])
    answer_one(frame, kind)
    return fixture, page, frame, errors


def layer_moved(page):
    return page.evaluate("getComputedStyle(document.getElementById('pwa-practice-layer')).transform") != "none"


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("kind", ["test", "mistakes"])
def test_a_swipe_during_a_session_asks_and_cancel_keeps_the_question(browser, kind, lang):
    fixture, page, frame, errors = open_session(browser, kind, lang)
    case = SESSION[kind]
    before = frame.evaluate(case["state"])
    gesture = frame.evaluate(SWIPE_JS, [4, 300, False, case["watched"]])
    assert gesture == {"claimed": True, "dragged": False}, "the session screen must not follow the finger"
    assert not layer_moved(page)
    frame.evaluate(RELEASE_JS)
    frame.wait_for_selector(case["sheet"] + ":not([hidden])")
    sheet = frame.locator(case["sheet"])
    expected = copy(lang, kind)
    assert sheet.locator("h3").inner_text() == expected["title"]
    assert sheet.locator("p").inner_text() == expected["body"]
    assert frame.locator(case["keep"]).inner_text() == expected["keep"]
    assert frame.locator(case["exit"]).inner_text() == expected["exit"]
    assert frame.evaluate(case["state"]) == {**before, "sheet": True}
    frame.locator(case["keep"]).click()
    assert frame.evaluate(case["state"]) == before
    assert fixture.completes == []
    assert errors == []


@pytest.mark.parametrize("kind", ["test", "mistakes"])
def test_the_close_and_browser_back_ask_and_exit_is_one_step(browser, kind):
    fixture, page, frame, errors = open_session(browser, kind)
    case = SESSION[kind]
    before = frame.evaluate(case["state"])
    # Its ✕ asks.
    frame.locator(case["close"]).click()
    frame.wait_for_selector(case["sheet"] + ":not([hidden])")
    # Browser back is one step: it closes the question, not the session.
    page.evaluate("history.back()")
    frame.wait_for_selector(case["sheet"], state="hidden")
    assert frame.evaluate(case["state"]) == before
    page.evaluate("history.back()")
    frame.wait_for_selector(case["sheet"] + ":not([hidden])")
    assert frame.evaluate(case["state"]) == {**before, "sheet": True}
    # A confirmed exit returns to the hub through the existing path, nothing saved.
    frame.locator(case["exit"]).click()
    if kind == "test":
        frame.wait_for_function("!document.getElementById('exam').classList.contains('on')"
                                " && getComputedStyle(document.getElementById('hub')).display !== 'none'")
    else:
        frame.wait_for_function("document.getElementById('review').hidden && RV === null")
    assert page.locator("#pwa-practice-layer").count() == 1, "the exit is one step: the hub stays"
    assert fixture.completes == []
    # The next back leaves the hub, as today.
    page.evaluate("history.back()")
    page.wait_for_function("!document.getElementById('pwa-practice-layer') || document.getElementById('pwa-practice-layer').hidden")
    assert errors == []


@pytest.mark.parametrize("kind", ["test", "mistakes"])
def test_outside_a_session_a_hub_swipe_still_leaves_at_once(browser, kind):
    fixture = SessionPage()
    page, _, errors = open_practice(fixture, browser, kind)
    frame = child(page, kind)
    wait_revealed(page)
    frame.wait_for_selector(SESSION[kind]["start"])
    # Owner, 2026-11-30: the hub follows the finger as it leaves, as the
    # Dictionary and checkout do (the course's own NavBack drag).
    assert frame.evaluate(SWIPE_JS, [4, 300, False, []])["claimed"] is True
    assert layer_moved(page), "the hub follows the finger"
    frame.evaluate(RELEASE_JS)
    page.wait_for_function("!document.getElementById('pwa-practice-layer') || document.getElementById('pwa-practice-layer').hidden")
    assert errors == []


# ----------------------------------- Recognition and Pronunciation (owner, 2026-11-30)

WORD_STATE = {"recognition": "() => ({body: document.getElementById('body').innerHTML, sheet: !!document.querySelector('.hsk-pwa-exit:not([hidden])')})",
              "pronunciation": "() => ({body: document.getElementById('stage').innerHTML + document.getElementById('cnt').textContent,"
                               " sheet: !!document.querySelector('.hsk-pwa-exit:not([hidden])')})"}


def open_words(browser, kind, lang="uz"):
    fixture = SessionPage(lang)
    page, _, errors = open_practice(fixture, browser, kind)
    frame = child(page, kind)
    frame.wait_for_function(READY[kind])
    wait_revealed(page)
    page.wait_for_timeout(300)
    return fixture, page, frame, errors


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("kind", ["recognition", "pronunciation"])
def test_a_word_practice_swipe_asks_and_keep_stays_on_the_word(browser, kind, lang):
    fixture, page, frame, errors = open_words(browser, kind, lang)
    before = frame.evaluate(WORD_STATE[kind])
    gesture = frame.evaluate(SWIPE_JS, [4, 300, False, ["body"]])
    assert gesture == {"claimed": True, "dragged": False}, "a running practice does not follow the finger"
    assert not layer_moved(page)
    frame.evaluate(RELEASE_JS)
    sheet = frame.locator(".hsk-pwa-exit:not([hidden])")
    sheet.wait_for()
    expected = copy(lang, "practice")
    assert sheet.locator("h2").inner_text() == expected["title"]
    assert sheet.locator("p").inner_text() == expected["body"]
    assert sheet.locator(".hsk-pwa-exit-keep").inner_text() == expected["keep"]
    assert sheet.locator(".hsk-pwa-exit-leave").inner_text() == expected["exit"]
    assert sheet.locator(".hsk-pwa-exit-panda svg, .hsk-pwa-exit-panda img").count() >= 1
    assert frame.evaluate(WORD_STATE[kind]) == {**before, "sheet": True}
    sheet.locator(".hsk-pwa-exit-keep").click()
    assert frame.evaluate(WORD_STATE[kind]) == before
    # A swipe while it asks closes the question: one step.
    frame.evaluate(SWIPE_JS, [4, 300, True, ["body"]])
    sheet.wait_for()
    frame.evaluate(SWIPE_JS, [4, 300, True, ["body"]])
    frame.wait_for_selector(".hsk-pwa-exit", state="hidden")
    assert frame.evaluate(WORD_STATE[kind]) == before
    assert page.locator("#pwa-practice-layer").count() == 1
    assert errors == []


@pytest.mark.parametrize("kind", ["recognition", "pronunciation"])
def test_a_word_practice_arrow_and_browser_back_ask_and_exit_leaves(browser, kind):
    fixture, page, frame, errors = open_words(browser, kind)
    before = frame.evaluate(WORD_STATE[kind])
    frame.locator(".top .ix").click()
    frame.wait_for_selector(".hsk-pwa-exit:not([hidden])")
    page.evaluate("history.back()")
    frame.wait_for_selector(".hsk-pwa-exit", state="hidden")
    assert frame.evaluate(WORD_STATE[kind]) == before
    page.evaluate("history.back()")
    frame.wait_for_selector(".hsk-pwa-exit:not([hidden])")
    frame.locator(".hsk-pwa-exit-leave").click()
    page.wait_for_function("!document.getElementById('pwa-practice-layer') || document.getElementById('pwa-practice-layer').hidden")
    assert errors == []


def test_a_finished_word_practice_leaves_at_once_and_follows_the_finger(browser):
    fixture, page, frame, errors = open_words(browser, "recognition")
    frame.evaluate("finish()")
    frame.wait_for_selector("#body .done")
    assert frame.evaluate(SWIPE_JS, [4, 300, False, []])["claimed"] is True
    assert layer_moved(page)
    frame.evaluate(RELEASE_JS)
    page.wait_for_function("!document.getElementById('pwa-practice-layer') || document.getElementById('pwa-practice-layer').hidden")
    assert errors == []


def test_telegram_keeps_the_test_close_immediate(browser):
    """Outside the PWA route there is no boot and no question: ✕ leaves at once."""
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    page = context.new_page()
    page.route("**/*", lambda route: route.fulfill(path=str(STATIC / "course_v3_test.html"),
                                                    content_type="text/html")
               if urlsplit(route.request.url).path == "/course_v3_test.html"
               else SessionPage().answer(urlsplit(route.request.url).path, route))
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(ORIGIN + "/course_v3_test.html?lang=uz", wait_until="domcontentloaded")
    page.wait_for_function("typeof runExam === 'function' && typeof requestExitExam === 'function'")
    assert not page.evaluate("document.documentElement.classList.contains('hsk-pwa-practice')")
    page.evaluate("runExam({id: 'exam:tg', level: 'hsk1', duration_min: 10, questions: %s})" % json.dumps(
        [{"id": f"q{i}", "section": "reading", "sentence": zh, "options": options}
         for i, (zh, options) in enumerate(QUESTIONS)]))
    page.locator("#exam .ix2").click()
    page.wait_for_function("!document.getElementById('exam').classList.contains('on')")
    assert page.locator("#exam-exit").count() == 0
