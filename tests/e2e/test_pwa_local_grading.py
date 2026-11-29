"""NXT-001 2.11: answers graded on the device (design decision 15), PWA only.

The in-lesson personal review and the Mistakes review show feedback within
one frame, whatever the answer request does. The answers are recorded in the
background: the personal review keeps a failed one in its outbox and sends it
once `lesson/complete` has settled; the Mistakes review sends them in order,
and its completion waits until they are committed. The server re-grades.
"""
import json
from urllib.parse import urlsplit

from tests.e2e.test_pwa_practice_entry import (  # noqa: F401  (fixtures)
    REVIEW, browser, child, close_contexts, open_practice, wait_revealed)
from tests.e2e.test_pwa_session_back import QUESTIONS, LessonPage, SessionPage

ANSWER = "/api/v3/pwa/mistakes/review/answer"
COMPLETE = "/api/v3/pwa/mistakes/review/complete"
PLAN = "/api/v3/pwa/adaptive/plan"
ADAPTIVE_ANSWER = "/api/v3/pwa/adaptive/answer"

# A tap, then the next animation frame: is the feedback painted by then?
TAP_JS = """sel => new Promise(done => { const t0 = performance.now();
  document.querySelector(sel).click();
  requestAnimationFrame(() => done({ms: performance.now() - t0,
    bar: (document.getElementById('f-bar') || {}).className || '',
    fb: (document.querySelector('#rv-fb .rv-fb') || {}).className || ''})); })"""


class GradedReviewPage(SessionPage):
    """The Mistakes review with keys, and answer requests the test controls."""

    def __init__(self, language="uz"):
        super().__init__(language)
        self.mode = "hold"
        self.held, self.answers, self.starts, self.completed = [], [], [], []

    def answer(self, path, route):
        if path == REVIEW:
            body = route.request.post_data_json
            self.starts.append(body)
            questions = [{"id": f"r{i}", "format": "meaning_choice", "category": "word",
                          "prompt": "Ma'noni tanlang", "sentence": zh, "options": options}
                         for i, (zh, options) in enumerate(QUESTIONS)]
            if body.get("local_grading") is True:
                for question in questions:
                    question["key"] = {"answer_index": 0, "correct_answer": question["options"][0],
                                       "explanation": ""}
            route.fulfill(json={"ok": True, "session": {"id": "review:e2e", "questions": questions}})
        elif path == ANSWER:
            body = route.request.post_data_json
            if self.mode == "hold":
                self.held.append((route, body))
            elif self.mode == "fail":
                route.fulfill(status=503, json={"ok": False})
            else:
                self.record(route, body)
        elif path == COMPLETE:
            self.completed.append([a["question_id"] for a in self.answers])
            route.fulfill(json={"ok": True, "score": 2, "total": 3, "remaining": 1, "cleared": 0,
                                "reward": {"awarded_xp": 5}})
        else:
            super().answer(path, route)

    def record(self, route, body):
        self.answers.append(body)
        chosen = body["selected_index"]
        route.fulfill(json={"ok": True, "selected_index": chosen, "correct_index": 0,
                            "correct": chosen == 0, "correct_answer": "salom"})

    def release(self):
        held, self.held = self.held, []
        for route, body in held:
            self.record(route, body)


def open_review(browser):
    fixture = GradedReviewPage()
    page, _, errors = open_practice(fixture, browser, "mistakes")
    frame = child(page, "mistakes")
    wait_revealed(page)
    frame.locator("#content button[onclick='startReview()']").first.click()
    frame.wait_for_selector("#review:not([hidden]) .rv-opt")
    return fixture, page, frame, errors


def answer_all(frame, picks):
    timings = []
    for k, pick in enumerate(picks):
        frame.wait_for_function(f"RV && RV.idx === {k} && !RV.locked")
        tap = frame.evaluate(TAP_JS, f"#rv-opts .rv-opt[data-i='{pick}']")
        assert tap["fb"].startswith("rv-fb "), tap
        timings.append(tap["ms"])
        frame.locator("#rv-foot button").click()
    return timings


def test_mistakes_review_feedback_comes_at_once_and_completion_waits_for_the_answers(browser):
    fixture, page, frame, errors = open_review(browser)
    assert fixture.starts[-1]["local_grading"] is True
    timings = answer_all(frame, [0, 1, 0])
    assert max(timings) <= 200, timings
    assert frame.evaluate("document.querySelector('#rv-opts .rv-opt.ok') !== null")
    # Every answer is still held: completion waits, the result is not shown.
    frame.wait_for_function("RV && RV.loading")
    page.wait_for_timeout(300)
    assert fixture.completed == [] and frame.locator(".rv-res").count() == 0
    fixture.mode = "ok"
    fixture.release()
    frame.wait_for_selector(".rv-res")
    assert [a["question_id"] for a in fixture.answers] == ["r0", "r1", "r2"], "recorded in order"
    assert [a["local_correct"] for a in fixture.answers] == [True, False, True]
    assert fixture.completed == [["r0", "r1", "r2"]], "completion after every answer is committed"
    assert not errors
    page.context.close()


def test_mistakes_review_keeps_the_session_until_the_answers_are_committed(browser):
    fixture, page, frame, errors = open_review(browser)
    fixture.mode = "fail"
    dialogs = []
    frame.page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    answer_all(frame, [0, 0, 1])
    frame.wait_for_function("RV && !RV.loading && !!document.querySelector('#rv-foot button:not([disabled])')")
    assert dialogs, "the existing error is shown"
    assert fixture.completed == [] and frame.evaluate("RV.unsent.length") == 3
    fixture.mode = "ok"
    frame.locator("#rv-foot button").click()  # Finish again: the retry
    frame.wait_for_selector(".rv-res")
    assert [a["question_id"] for a in fixture.answers] == ["r0", "r1", "r2"]
    assert fixture.completed == [["r0", "r1", "r2"]]
    assert not errors
    page.context.close()


class AdaptiveLessonPage(LessonPage):
    """A lesson whose personal review plan carries keys."""

    def __init__(self, lang="uz"):
        super().__init__(lang=lang)
        self.mode = "hold"
        self.plans, self.held, self.adaptive_answers = [], [], []

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if path == PLAN:
            body = route.request.post_data_json
            self.plans.append(body)
            question = {"id": "t:11:meaning_choice", "format": "meaning_choice", "prompt": "Ma'noni tanlang",
                        "sentence": "你好", "options": ["salom", "rahmat", "xayr"]}
            if body.get("local_grading") is True:
                question["key"] = {"answer_index": 0, "correct_answer": "salom", "explanation": ""}
            route.fulfill(json={"ok": True, "enabled": True, "plan": {
                "id": 41, "version": 1, "level": body["level"], "lesson_order": body["lesson_order"],
                "items": [{"id": "a1:11:meaning_choice", "slot": 1, "kind": "review", "skill": "meaning",
                           "answered": False, "question": question}]}})
        elif path == ADAPTIVE_ANSWER:
            if self.mode == "hold":
                self.held.append(route)
            elif self.mode == "fail":
                route.abort()
            else:
                self.adaptive_answers.append(route.request.post_data_json)
                route.fulfill(json={"ok": True, "correct": False})
        else:
            super().serve(route)


def until(page, ready, timeout_ms=5000):
    """Poll a fixture list: route handlers run between Playwright calls."""
    for _ in range(timeout_ms // 100):
        if ready():
            return True
        page.wait_for_timeout(100)
    return bool(ready())


def open_adaptive_lesson(browser, fixture):
    page = fixture.open(browser)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.evaluate("startLesson(0)")
    page.wait_for_function("document.querySelector('#flow.on') && Flow.queue.length > 3 && !!Adaptive.plan")
    assert fixture.plans[-1]["local_grading"] is True
    # The review question at the current card, as at a slot boundary.
    page.evaluate("Flow.i = 2; renderFlowCard(); Adaptive.slots = {2: Adaptive.plan.items[0]}; adaptiveShow()")
    page.wait_for_selector("#f-body .opt")
    return page, errors


def test_personal_review_feedback_comes_at_once_and_the_lesson_continues(browser):
    fixture = AdaptiveLessonPage()
    page, errors = open_adaptive_lesson(browser, fixture)
    tap = page.evaluate(TAP_JS, "#f-body .opt[data-k='1']")
    assert tap["ms"] <= 200 and "show no" in tap["bar"], tap
    assert until(page, lambda: fixture.held), "the answer is still on its way"
    page.locator("#f-barbtn").click()
    page.wait_for_function("Adaptive.card === null && Flow.i === 2 && document.querySelector('#flow.on')")
    assert "Shaxsiy" not in (page.locator("#f-stage").text_content() or "")
    fixture.held.pop().fulfill(json={"ok": True, "correct": False})
    assert not errors
    page.context.close()


def test_personal_review_failure_is_sent_once_the_lesson_is_saved(browser):
    fixture = AdaptiveLessonPage()
    fixture.mode = "fail"
    page, errors = open_adaptive_lesson(browser, fixture)
    tap = page.evaluate(TAP_JS, "#f-body .opt[data-k='0']")
    assert tap["ms"] <= 200 and "show ok" in tap["bar"], tap
    page.locator("#f-barbtn").click()
    outbox = "JSON.parse(localStorage.getItem('hsk_v3_adaptive_outbox:v1:' + localUserScope()) || '[]')"
    page.wait_for_function(f"{outbox}.length === 1")
    assert page.evaluate(outbox)[0]["body"] == {"plan_id": 41, "item_id": "a1:11:meaning_choice",
                                                 "selected_index": 0, "local_correct": True}
    fixture.mode = "ok"
    page.evaluate("Flow.exitRequired = []; flowDone()")
    assert until(page, lambda: fixture.lesson_completions)
    page.wait_for_timeout(300)
    assert fixture.adaptive_answers == [], "nothing is sent before lesson/complete settles"
    route = fixture.lesson_completions.pop()
    route.fulfill(json={"ok": True, "completed_lessons_count": 1, "gamification": {
        "awarded_xp": 10, "streak": 1, "previous_streak": 1, "streak_updated": False}},
        headers={"X-HSK-PWA-User-ID": "31"})
    page.wait_for_function(f"{outbox}.length === 0")
    assert [a["item_id"] for a in fixture.adaptive_answers] == ["a1:11:meaning_choice"]
    assert not errors
    page.context.close()
