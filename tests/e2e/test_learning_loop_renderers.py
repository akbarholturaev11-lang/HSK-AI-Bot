"""Learning Loop 3.3: the real course page renders scene, mission, result and words.

The same course-v3.html runs as the Telegram Mini App and the iPhone PWA. The
server owns admission, receipts and grading (tests/test_course_learning_loop_*);
here synthetic server replies go through each host's real transport and the
learner-visible behaviour is checked on mobile Chromium and WebKit.

Production pages are HTTPS, where crypto.randomUUID exists; these fixtures are
served from an http test origin, so the capable cases add only that function.
"""
import json
import os
import re
import struct
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from test_miniapp_smoke import (
    STATIC_ROOT, app_url, json_response, mock_course_map, mock_learning_audio,
    mock_price_preview, mock_telegram_ready, route_static_files,
)
from tests.e2e.test_pwa_learning_parity import LearningPage
from tests.e2e.test_pwa_progressive_sections import ORIGIN

ROOT = STATIC_ROOT.parent.parent
# CI installs one engine per matrix job and names it in PWA_E2E_ENGINE.
ENGINES = [os.environ["PWA_E2E_ENGINE"]] if os.getenv("PWA_E2E_ENGINE") else ["chromium", "webkit"]
HOSTS = ["telegram", "pwa"]
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
ANCHOR = "lesson:hsk1:1:section:2:card:2"
SHOTS = os.getenv("LEARNING_LOOP_E2E_SHOTS")
UUID_POLYFILL = """
if (window.crypto && typeof crypto.randomUUID !== 'function') {
  Object.defineProperty(crypto, 'randomUUID', {configurable: true, value: function () {
    var b = crypto.getRandomValues(new Uint8Array(16)); b[6] = b[6] & 15 | 64; b[8] = b[8] & 63 | 128;
    var h = Array.prototype.map.call(b, function (x) { return (x + 256).toString(16).slice(1); }).join('');
    return h.slice(0, 8) + '-' + h.slice(8, 12) + '-' + h.slice(12, 16) + '-' + h.slice(16, 20) + '-' + h.slice(20);
  }});
}
"""
TR = {
    "friend": {"uz": "U mening do‘stim.", "ru": "Она моя подруга.", "tj": "Ӯ дӯсти ман аст."},
    "who": {"uz": "U kim?", "ru": "Кто она?", "tj": "Ӯ кист?"},
    "hello": {"uz": "Salom!", "ru": "Привет!", "tj": "Салом!"},
    "fine": {"uz": "Hechqisi yo‘q!", "ru": "Ничего страшного!", "tj": "Ҳеҷ гап не!"},
    "scene": {"uz": "Kafeda", "ru": "В кафе", "tj": "Дар қаҳвахона"},
    "prompt": {"uz": "Do‘stingiz kechirim so‘radi. Nima deysiz?",
               "ru": "Друг извинился. Что вы скажете?", "tj": "Дӯстатон узр пурсид. Чӣ мегӯед?"},
    "statement": {"uz": "Kechirimga javob bera olaman", "ru": "Могу ответить на извинение",
                  "tj": "Ба узрхоҳӣ ҷавоб дода метавонам"},
    "question": {"uz": "Do‘stingizni qanday tanishtirasiz?", "ru": "Как представить друга?",
                 "tj": "Дӯстатонро чӣ тавр муаррифӣ мекунед?"},
}
SCENE_TOKENS = ["我", "她", "朋友", "是"]
SCENE_ANSWER = ["她", "是", "我", "朋友"]
MISSION_OPTIONS = ["谢谢！", "你好！", "没关系！"]
# 0.1 s of silence: a real WAV body like the role-voice route returns for the Gemini preset.
_PCM = b"\x00\x00" * 800
ROLE_CLIP = (b"RIFF" + struct.pack("<I", 36 + len(_PCM)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 16000, 2, 16)
             + b"data" + struct.pack("<I", len(_PCM)) + _PCM)



@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("host", HOSTS)
def test_paced_group_changes_preserve_the_next_material_and_official_cursor(engine, host):
    server = LoopServer("uz", "mission")
    segment_ref = "lesson:hsk1:1:section:2:card:1"
    paced = {"version": 1, "learning_loop": {"delivery_version": "paced_words_v1",
             "segment_starts": [segment_ref], "items": []}}
    fixture = make_host(host, server, paced, "uz")
    with sync_playwright() as pw:
        browser, context = launch(pw, engine, 320)
        try:
            page = fixture.open(context, "uz")
            errors = watch_errors(page)
            result = page.evaluate("""({ref,plan}) => {
              const q = Flow.queue, boundary = q.findIndex(c=>c._materialRef===ref);
              if(boundary<1)throw Error('missing boundary');
              Flow.i=boundary;renderFlowCard();
              const counter=document.querySelector('#f-count').textContent;
              const invalid=studySegments({learning_loop:{delivery_version:'paced_words_v1',segment_starts:[ref,ref]}},q);
              const base=studySegments({learning_loop:{items:[]}},q);
              const at=q.findIndex(c=>c._sPurpose==='practice'&&c._materialRef);
              if(at<0)throw Error('missing practice');
              Flow.i=at;saveLessonResume();
              const expected=q[at+1]._materialRef;
              const changed=q.slice();changed.splice(at,1);
              Flow.queue=changed;
              const resumed=loadLessonResume('hsk1',1,changed.length);
              Flow.queue=q;Flow.i=boundary;
              const progress=document.querySelector('#f-prog').style.width;
              return {counter,invalid,base,found:changed[resumed]._materialRef===expected,
                      progress,whole:Math.round(boundary/q.length*100)+'%',
                      fits:document.documentElement.scrollWidth<=window.innerWidth};
            }""", {"ref": segment_ref, "plan": paced})
            assert result["counter"].startswith("2/2 · 1/")
            assert result["invalid"] is None and result["base"] is None
            assert result["found"] and result["fits"]
            assert result["progress"] == result["whole"]
            assert not errors
        finally:
            context.close()
            browser.close()


def copy(lang):
    return json.loads((ROOT / f"localization/ui/{lang}/course.json").read_text("utf-8"))["messages"]


def plan(family):
    item = {"item_id": f"hsk1.e2e_friend.v1.{family}", "family": family, "objective_id": "hsk1.e2e_friend",
            "response_mode": "tiles" if family == "scene" else "choice"}
    return {"version": 1, "learning_loop": {"items": [item], "anchor": {"after_ref": ANCHOR}, "retrieval_ref": ANCHOR}}


PROBE_ITEM = "hsk1.e2e_friend.v1.probe.3"
PROBE_OPTIONS = {"uz": ["do‘st", "o‘qituvchi", "talaba", "kitob"], "ru": ["друг", "учитель", "студент", "книга"],
                 "tj": ["дӯст", "муаллим", "донишҷӯ", "китоб"]}


def probe_plan(family=None):
    """Common measurement (4.1): the same probe block in both arms; treatment follows it."""
    ref = "probe:" + PROBE_ITEM
    loop = {"items": [], "non_delivery": None, "retrieval_ref": ref, "probe": {
        "item_id": PROBE_ITEM, "purpose": "probe_immediate", "level": "hsk1", "lesson_order": 1, "ref": ref,
        "policy": "learning_loop_probe_v1", "anchor": {"after_ref": ANCHOR}}}
    if family:
        loop.update(plan(family)["learning_loop"], anchor={"after_ref": ref}, retrieval_ref=ref)
    return {"version": 1, "learning_loop": loop}


def turn(speaker, zh, pinyin, key, lang):
    return {"speaker": speaker, "zh": zh, "pinyin": pinyin, "translation": TR[key][lang]}


class LoopServer:
    """Synthetic server replies with the 3.2 receipt contract."""

    def __init__(self, lang, family="scene", *, owner=None):
        self.lang, self.family, self.owner = lang, family, owner
        self.calls = []
        self.issue_mode = "ok"
        self.probe_issue_mode = "ok"
        self.answer_mode = "ok"
        self.held = []
        self.collection_enabled = True
        self.completion = None
        self.completions = []
        # Role voice (2.3): "missing" is a server without the route; the page keeps its plain voice.
        self.audio_mode = "missing"
        # Passive observations (4.2): "error" keeps them in the page's outbox.
        self.observe_mode = "ok"
        # Reviewed place + cast partner (2026-12-07); a legacy snapshot has neither.
        self.stage = {"setting": "cafe", "partner": "rabbit"} if family == "scene" else {"setting": "street", "partner": "panda"}

    def headers(self):
        return {"Cache-Control": "no-store", **({"X-HSK-PWA-User-ID": str(self.owner)} if self.owner else {})}

    def reply(self, route, payload, status=200):
        route.fulfill(status=status, content_type="application/json", body=json.dumps(payload), headers=self.headers())

    def receipt(self, request_id):
        lang, scene = self.lang, self.family == "scene"
        question = ({"prompt": TR["friend"][lang], "pinyin": "Tā shì wǒ péngyou.", "translation": TR["friend"][lang],
                     "tokens": SCENE_TOKENS, "answer_tokens": SCENE_ANSWER, "explanation": ""}
                    if scene else {"prompt": TR["prompt"][lang], "options": MISSION_OPTIONS})
        turns = [turn("A", "她是谁？", "Tā shì shéi?", "who", lang)] if scene else []
        return {"ok": True, "enabled": True, "receipt": {
            "id": f"rcpt-{self.family}-1", "request_id": request_id, "purpose": "formative" if scene else "mission",
            "start_by": "2026-12-06T10:00:45Z", "expires_at": "2027-03-06T10:00:00Z",
            "started": False, "key_exposed": scene, "question": question,
            "presentation": {"family": self.family, "scene_label": TR["scene"][lang], **self.stage,
                             "learner_speaker": "B", "turns": turns}}}

    def probe_receipt(self, request_id, purpose):
        # No key, explanation or scene before an accepted answer.
        return {"ok": True, "enabled": True, "receipt": {
            "id": "rcpt-probe-1", "request_id": request_id, "purpose": purpose,
            "start_by": "2026-12-06T10:00:45Z", "expires_at": "2027-03-06T10:00:00Z", "started": False,
            "key_exposed": False, "question": {"prompt": "朋友", "pinyin": "péngyou", "translation": "",
                                               "options": PROBE_OPTIONS[self.lang]}}}

    def answer(self, body):
        lang = self.lang
        if body.get("receipt_id") == "rcpt-probe-1":
            correct = body.get("selected_index") == 0
            return {"ok": True, "correct": correct, "unaided": True, "verified": correct,
                    "feedback": {"correct_index": 0, "correct_answer": PROBE_OPTIONS[lang][0], "explanation": ""}}
        if self.family == "scene":
            correct = body.get("selected_tokens") == SCENE_ANSWER
            return {"ok": True, "correct": correct, "unaided": False, "verified": False,
                    "feedback": {"selected_tokens": body.get("selected_tokens"), "correct_answer": "".join(SCENE_ANSWER)},
                    "presentation": {"model": turn("B", "她是我朋友。", "Tā shì wǒ péngyou.", "friend", lang),
                                     "continuation": [turn("A", "你好！", "Nǐ hǎo!", "hello", lang)]}}
        correct = body.get("selected_index") == 2
        return {"ok": True, "correct": correct, "unaided": True, "verified": correct,
                "feedback": {"correct_index": 2, "correct_answer": MISSION_OPTIONS[2], "explanation": ""},
                "presentation": {"model": turn("B", "没关系！", "Méi guānxi!", "fine", lang), "continuation": []}}

    def collection(self):
        if not self.collection_enabled:
            return {"ok": True, "enabled": False}
        return {"ok": True, "enabled": True, "collection": {
            "scope": {"level": "hsk1", "levels": ["hsk1"], "kind": "current_level", "receipt_history": "complete",
                      "completion_history": "complete", "vocabulary_limit_reached": False},
            "vocabulary_words": 150, "exposed_words": 42,
            "skill_counts": {"recognition_choice": {"assessed_words": 7}}, "level_coverage": {},
            "items": [
                {"zh": "朋友", "pinyin": "péngyou", "translation": TR["friend"][self.lang],
                 "modes": {"recognition_choice": {"due_for_review": True}}},
                {"zh": "你好", "pinyin": "nǐ hǎo", "translation": TR["hello"][self.lang],
                 "modes": {"recognition_choice": {"due_for_review": False}}},
            ], "next_after": None}}

    def handle(self, route, action):
        request = route.request
        body = request.post_data_json or {}
        self.calls.append({"action": action, "body": body, "headers": request.headers})
        if action == "collection":
            return self.reply(route, self.collection())
        if action == "receipts/issue" and str(body.get("purpose", "")).startswith("probe_"):
            if self.probe_issue_mode == "disabled":
                return self.reply(route, {"ok": True, "enabled": False})
            return self.reply(route, self.probe_receipt(body["request_id"], body["purpose"]))
        if action == "receipts/issue":
            if self.issue_mode == "hold":
                return self.held.append(route)
            if self.issue_mode == "error":
                return self.reply(route, {"ok": False, "error": "learning_loop_unavailable"}, 503)
            if self.issue_mode == "disabled":
                return self.reply(route, {"ok": True, "enabled": False})
            return self.reply(route, self.receipt(body["request_id"]))
        if action == "receipts/start":
            return self.reply(route, {"ok": True, "started": True})
        if action == "receipts/shown":
            return self.reply(route, {"ok": True, "shown": True})
        if action == "receipts/answer":
            if self.answer_mode == "hold":
                return self.held.append(route)
            if self.answer_mode == "error":
                return self.reply(route, {"ok": False, "error": "temporary"}, 503)
            return self.reply(route, self.answer(body))
        if action == "receipts/observe":
            if self.observe_mode == "ok":
                return self.reply(route, {"ok": True, "recorded": True})
            return self.reply(route, {"ok": False, "error": "temporary"}, 503)
        if action == "receipts/audio" and self.audio_mode == "ok":
            return route.fulfill(status=200, content_type="audio/wav", body=ROLE_CLIP, headers=self.headers())
        if action == "receipts/audio" and self.audio_mode == "error":
            return self.reply(route, {"ok": False, "error": "learning_loop_audio_unavailable"}, 503)
        return self.reply(route, {"ok": False}, 404)

    def complete(self, route):
        self.completions.append(route.request.post_data_json)
        payload = {"ok": True, "completed_lessons_count": 1, "gamification": {"awarded_xp": 20}}
        if self.owner:
            payload["learning_result"] = {"review": None}
        if self.completion:
            payload["learning_loop_result"] = self.completion
        self.reply(route, payload)

    def actions(self):
        return [call["action"] for call in self.calls]

    def observed(self, since=0):
        return [call["body"] for call in self.calls[since:] if call["action"] == "receipts/observe"]

    def voiced(self):
        return [call["body"] for call in self.calls if call["action"] == "receipts/audio"]


def lesson_payload(lesson_plan):
    payload = json.loads((STATIC_ROOT / "course_v3_data/hsk1/lesson_01.json").read_text("utf-8"))
    if lesson_plan:
        payload["lesson_plan"] = lesson_plan
    return payload


class TelegramHost:
    name = "telegram"

    def __init__(self, server, lesson_plan):
        self.server, self.plan, self.content_headers = server, lesson_plan, []

    def open(self, context, lang, capable=True):
        page = context.new_page()
        page.set_default_timeout(15000)
        route_static_files(page)
        mock_price_preview(page)
        mock_telegram_ready(page)
        mock_course_map(page, language=lang)
        mock_learning_audio(page)
        self.events = []
        page.route("**/api/miniapp/event",
                   lambda r: (self.events.append(r.request.post_data_json), json_response(r, {"ok": True})))

        def content(route):
            self.content_headers.append(route.request.headers)
            json_response(route, lesson_payload(self.plan), headers={"Cache-Control": "no-store"})

        page.route(re.compile(r".*/api/v3/lesson/content/hsk1/1(?:\?.*)?$"), content)
        page.route(re.compile(r".*/api/v3/learning-loop/(receipts/\w+|collection)$"),
                   lambda route: self.server.handle(route, re.search(r"learning-loop/(.+)$", urlsplit(route.request.url).path)[1]))
        page.route("**/api/v3/lesson/complete", self.server.complete)
        page.add_init_script("localStorage.setItem('hsk_v3_tour','1');localStorage.setItem('hsk_v3_onb','1');"
                             + (UUID_POLYFILL if capable else ""))
        page.goto(app_url(f"/course-v3.html?lang={lang}&level=hsk1&lesson=1&autostart=1&onboarded=1"),
                  wait_until="networkidle")
        expect(page.locator("#flow")).to_have_class(re.compile(r"\bon\b"))
        page.evaluate("App.closeSheet()")
        return page


class PwaHost(LearningPage):
    name = "pwa"

    def __init__(self, server, lesson_plan, lang):
        super().__init__(lang=lang)
        self.server, self.plan, self.content_headers = server, lesson_plan, []
        server.owner = self.owner_id

    def serve(self, route):
        path = urlsplit(route.request.url).path
        loop = re.match(r"^/api/v3/pwa/learning-loop/(receipts/\w+|collection)$", path)
        if loop:
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            return self.server.handle(route, loop[1])
        # Profile also loads authenticated metadata independently of the words.
        # An ownerless 200 from the fixture's generic API fallback is treated
        # as an account switch, and its sign-in navigation can cancel WebKit fetches.
        if path == "/api/v3/pwa/profile":
            return route.fulfill(json={"ok": True, "stats": {}},
                                 headers={"X-HSK-PWA-User-ID": str(self.owner_id)})
        if path == "/api/v3/pwa/lesson/content/hsk1/1":
            self.content_headers.append(route.request.headers)
            return route.fulfill(json=lesson_payload(self.plan),
                                 headers={"X-HSK-PWA-User-ID": str(self.owner_id), "Cache-Control": "no-store"})
        if path == "/api/v3/pwa/lesson/start":
            return route.fulfill(json={"ok": True, "allowed": True, "completion_proof": "proof"},
                                 headers={"X-HSK-PWA-User-ID": str(self.owner_id)})
        if path == "/api/v3/pwa/lesson/complete":
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            return self.server.complete(route)
        return super().serve(route)

    def open(self, context, lang, capable=True):
        page = context.new_page()
        page.set_default_timeout(15000)
        if capable:
            page.add_init_script(UUID_POLYFILL)
        page.route("**/*", self.serve)
        page.goto(ORIGIN + "/iphone-pwa/course?lang=" + lang + "&onboarded=1", wait_until="networkidle")
        page.wait_for_function("window.MAP && MAP.authenticated && window.PWA_COURSE_USER_ID")
        page.locator("#hsk-launch-splash:not(.is-done)").wait_for(state="hidden")
        page.evaluate("Foundation.stopAudio(); Foundation.scheduleAudio=function(){}; narrate=function(){}; foundationSpeak=function(){}")
        page.evaluate("startLesson(0)")
        page.wait_for_function("document.querySelector('#flow').classList.contains('on') && Flow.queue.length > 0")
        return page


def make_host(host, server, lesson_plan, lang):
    return TelegramHost(server, lesson_plan) if host == "telegram" else PwaHost(server, lesson_plan, lang)


def launch(pw, engine, width, *, reduced=True):
    try:
        browser = getattr(pw, engine).launch()
    except Exception as exc:  # playwright.Error; the engine is not installed here
        if "Executable doesn't exist" in str(exc):
            pytest.skip(f"Playwright {engine} is not installed")
        raise
    context = browser.new_context(viewport={"width": width, "height": 844}, is_mobile=engine == "chromium",
                                  has_touch=True, reduced_motion="reduce" if reduced else "no-preference")
    return browser, context


def watch_errors(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error"
            and "favicon" not in message.text and "Failed to load resource" not in message.text else None)
    return errors


def go_to_anchor(page, server):
    """Render the planned anchor card (the issue happens here), then wait for the receipt."""
    at = page.evaluate("""(ref) => {
      var i = Flow.queue.findIndex(c => c && c._materialRef === ref);
      if (i < 0) throw Error('no anchor card');
      Flow.i = i; renderFlowCard(); return i;
    }""", ANCHOR)
    return at


def voice_recovered(event):
    """The page's own recovered-voice diagnostic (`tts_fallback`), never an error or a lesson event."""
    rows = (event or {}).get("events") if (event or {}).get("event") == "app_error" else None
    return bool(rows) and all((row or {}).get("feature_code") == "voice_practice"
                              and (row or {}).get("failure_code") == "load_failed"
                              and (row or {}).get("site_code") == "tts_fallback"
                              and (row or {}).get("outcome") == "recovered" for row in rows)


def wait_for(page, predicate, message):
    for _ in range(200):
        if predicate():
            return
        page.wait_for_timeout(50)
    raise AssertionError(message)


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("host", HOSTS)
@pytest.mark.parametrize("lang,width", [("uz", 320), ("ru", 390), ("tj", 430)])
def test_scene_builds_the_missing_line_without_touching_lesson_state(engine, host, lang, width):
    server = LoopServer(lang, "scene")
    fixture = make_host(host, server, plan("scene"), lang)
    text = copy(lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, engine, width)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            capability = fixture.content_headers[-1].get("x-hsk-course-capabilities")
            assert capability == "learning_loop_v1"
            voiced = []
            page.on("request", lambda request: voiced.append(unquote(request.url)))
            at = go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "receipt was not bound")
            # The partner's line loads in the background while the learner is still on the anchor
            # card, so the item never waits for its voice.
            line, clip = "她是谁？", "_".join(str(ord(c)) for c in "她是谁？") + ".mp3"
            wait_for(page, lambda: any(line in url or clip in url for url in voiced), "the line was not preloaded")
            assert page.locator("#f-body .loop-card").count() == 0
            issue = server.calls[0]
            assert issue["action"] == "receipts/issue"
            assert UUID.match(issue["body"]["request_id"])
            assert {k: issue["body"][k] for k in ("level", "lesson_order", "language", "item_id", "purpose")} == {
                "level": "hsk1", "lesson_order": 1, "language": lang,
                "item_id": "hsk1.e2e_friend.v1.scene", "purpose": "formative"}
            assert issue["headers"].get("x-hsk-course-capabilities") == "learning_loop_v1"
            if host == "telegram":
                assert issue["headers"].get("x-telegram-init-data")
            before = page.evaluate("({hp: $('#f-hp').textContent, graded: Flow.graded, correct: Flow.correct,"
                                   " queue: Flow.queue.length, events: 0})")
            events_before = len(fixture.events)
            page.evaluate("Flow.next()")
            card = page.locator("#f-body .loop-card")
            expect(card).to_be_visible()
            assert page.locator("#f-stage .foundation-step").inner_text().strip() == text["learningLoop.scene"]
            # The reviewed place and the cast partner stage the talk; the backdrop only decorates.
            stage = card.locator(".ls-stage")
            expect(stage).to_have_attribute("aria-label", TR["scene"][lang])
            expect(stage).not_to_have_class(re.compile(r"\bplain\b"))
            assert stage.locator(".ss-back").count() == 1
            expect(stage.locator(".ls-chip")).to_have_text(TR["scene"][lang])
            expect(stage.locator("#lp-actor .hsk-character--rabbit")).to_have_count(1)
            first = card.locator("#lp-talk .ls-say").first
            expect(first.locator(".z3")).to_have_text("她是谁？")
            assert first.locator(".p3").inner_text() == "Tā shì shéi?"
            assert first.locator(".t3").inner_text() == TR["who"][lang]
            name = page.evaluate("String(lessonCharacterLabel('rabbit')).split(' · ')[0]")
            assert name and first.locator(".ls-who b").inner_text() == name
            expect(card.locator("#lp-gap .ls-who")).to_have_text(text["learningLoop.yourTurn"])
            expect(card.locator(".qq")).to_have_text(text["learningLoop.sceneTiles"])
            # One action at a time: no lesson CTA and no verdict bar before an answer.
            assert not page.locator("#f-cta").is_visible()
            assert not page.locator("#f-bar.show").count()
            wait_for(page, lambda: "receipts/shown" in server.actions(), "shown was not acknowledged")
            start = next(c for c in server.calls if c["action"] == "receipts/start")
            shown = next(c for c in server.calls if c["action"] == "receipts/shown")
            assert start["body"] == {"receipt_id": "rcpt-scene-1", "purpose": "formative"}
            assert UUID.match(shown["body"]["session_id"])
            for token in SCENE_ANSWER:
                card.locator("#lp-bank button.tok").filter(has_text=re.compile("^" + token + "$")).click()
            expect(page.locator("#f-bar.show.ok")).to_be_visible()
            assert page.locator("#f-msg").inner_text().strip() == text["correct"]
            # The server model replaces the gap; the continuation follows.
            expect(card.locator("#lp-talk .ls-me.ok .z3")).to_have_text("她是我朋友。")
            assert card.locator("#lp-talk .ls-tag").count() == 0, "a correct own line is not labelled a model"
            expect(card.locator("#lp-after .ls-say .z3")).to_have_text("你好！")
            assert card.locator("#lp-gap").count() == 0
            answer = next(c for c in server.calls if c["action"] == "receipts/answer")
            assert answer["body"] == {"receipt_id": "rcpt-scene-1", "purpose": "formative",
                                      "selected_tokens": SCENE_ANSWER}
            box = page.locator("#f-barbtn").bounding_box()
            assert box["height"] >= 44 and box["x"] >= 0 and box["x"] + box["width"] <= width + 1
            assert page.evaluate("document.documentElement.scrollWidth") <= width
            for moving in (".ls-stage", ".ls-actor", "#lp-talk .ls-me"):
                assert card.locator(moving).first.evaluate("e => getComputedStyle(e).animationName") == "none", moving
            if SHOTS:
                page.screenshot(path=str(Path(SHOTS) / f"scene-{host}-{engine}-{lang}-{width}.png"))
            # Flow.next itself closes the anchor's section (the existing lesson event);
            # the interstitial adds no event of its own.
            page.wait_for_timeout(200)
            # A browser without audio output (CI Linux WebKit) falls back to the system voice and the
            # page reports that recovery as a diagnostic; it is not a lesson event.
            posted = [e or {} for e in fixture.events[events_before:] if not voice_recovered(e)]
            names = [e.get("event") or e.get("event_name") for e in posted]
            assert set(names) <= {"section_completed"} and len(names) <= 1, posted
            page.locator("#f-barbtn").click()
            expect(card).to_have_count(0)
            after = page.evaluate("({hp: $('#f-hp').textContent, graded: Flow.graded, correct: Flow.correct,"
                                  " queue: Flow.queue.length, events: 0, i: Flow.i})")
            assert after.pop("i") == at + 1
            assert after == before
            assert server.actions().count("receipts/issue") == 1
            assert server.actions().count("receipts/answer") == 1
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("host", HOSTS)
def test_mission_waits_for_the_server_verdict_and_shows_the_model(engine, host):
    lang = "ru"
    server = LoopServer(lang, "mission")
    server.answer_mode = "hold"
    fixture = make_host(host, server, plan("mission"), lang)
    text = copy(lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, engine, 390)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "receipt was not bound")
            page.evaluate("Flow.next()")
            card = page.locator("#f-body .loop-card")
            expect(card).to_be_visible()
            assert page.locator("#f-stage .foundation-step").inner_text().strip() == text["learningLoop.mission"]
            # The task is the gold goal card; nobody speaks before the answer, so no line can hint the key.
            expect(card.locator(".ls-task")).to_have_text(TR["prompt"][lang])
            assert card.locator(".qq").count() == 0 and card.locator("#lp-talk .ls-say").count() == 0
            expect(card.locator(".ls-stage #lp-actor .hsk-character--panda")).to_have_count(1)
            expect(card.locator("#lp-gap .ls-who")).to_have_text(text["learningLoop.yourTurn"])
            assert card.locator(".opt").all_inner_texts() == [f"{k}{o}" for k, o in zip("ABC", MISSION_OPTIONS)] or \
                [t.replace("\n", "") for t in card.locator(".opt").all_inner_texts()] == [f"{k}{o}" for k, o in zip("ABC", MISSION_OPTIONS)]
            card.locator('.opt[data-k="0"]').click()
            # No key on the device: a neutral status until the server decides.
            expect(card.locator("#lp-status")).to_have_text(text["learningLoop.checking"])
            assert not page.locator("#f-bar.show").count()
            # A previous card's delayed CTA timer (e.g. the new-word card's 900 ms reveal) cannot add a second action.
            page.evaluate("document.querySelector('#f-cta').style.display = 'flex'")
            assert not page.locator("#f-cta").is_visible()
            card.locator('.opt[data-k="1"]').click(force=True)
            wait_for(page, lambda: len(server.held) == 1, "answer was not sent")
            assert server.held[0].request.post_data_json == {"receipt_id": "rcpt-mission-1", "purpose": "mission",
                                                             "selected_index": 0}
            server.answer_mode = "ok"
            server.reply(server.held[0], server.answer(server.held[0].request.post_data_json))
            expect(page.locator("#f-bar.show.no")).to_be_visible()
            assert page.locator("#f-msg").inner_text().strip() == text["wrong"]
            expect(card.locator('.opt[data-k="2"]')).to_have_class(re.compile(r"\bsel\b"))
            expect(card.locator('.opt[data-k="0"]')).to_have_class(re.compile(r"\bbad\b"))
            model = card.locator("#lp-talk .ls-me.no")
            expect(model.locator(".ls-tag")).to_have_text(text["learningLoop.model"])
            expect(model.locator(".z3")).to_have_text("没关系！")
            assert card.locator("#lp-gap").count() == 0
            low, top = model.bounding_box(), card.locator('.opt[data-k="0"]').bounding_box()
            assert top["y"] - (low["y"] + low["height"]) >= 12, "the model line and the choices never touch"
            assert server.actions().count("receipts/answer") == 1
            if SHOTS:
                page.screenshot(path=str(Path(SHOTS) / f"mission-{host}-{engine}.png"))
            page.locator("#f-barbtn").click()
            expect(card).to_have_count(0)
            assert page.evaluate("document.querySelector('#flow').classList.contains('loop-on')") is False
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("host", HOSTS)
@pytest.mark.parametrize("lang,width,arm", [("uz", 320, "control"), ("ru", 390, "treatment"), ("tj", 430, "control")])
def test_common_probe_is_neutral_until_the_server_verdict_and_the_treatment_follows_it(engine, host, lang, width, arm):
    server = LoopServer(lang, "mission")
    server.answer_mode = "hold"
    fixture = make_host(host, server, probe_plan("mission" if arm == "treatment" else None), lang)
    text = copy(lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, engine, width)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            at = go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Probe.receipt"), "probe receipt was not bound")
            issue = server.calls[0]
            assert {k: issue["body"][k] for k in ("level", "lesson_order", "language", "item_id", "purpose")} == {
                "level": "hsk1", "lesson_order": 1, "language": lang, "item_id": PROBE_ITEM, "purpose": "probe_immediate"}
            # One unstarted item at a time: the treatment is not even requested yet.
            assert server.actions() == ["receipts/issue"]
            before = page.evaluate("({hp: $('#f-hp').textContent, graded: Flow.graded, correct: Flow.correct,"
                                   " queue: Flow.queue.length})")
            page.evaluate("Flow.next()")
            card = page.locator("#f-body .loop-card.loop-probe")
            expect(card).to_be_visible()
            # The lesson's own word-meaning question: Hanzi, pinyin, four meanings, one action.
            expect(card.locator(".qq")).to_have_text(text["lessonFlow.meaningQuestion"])
            expect(card.locator(".qh")).to_have_text("朋友")
            expect(card.locator(".qpy")).to_have_text("péngyou")
            assert [t.split("\n")[-1] for t in card.locator(".opt").all_inner_texts()] == PROBE_OPTIONS[lang]
            assert card.locator(".ls-stage, .ls-task, #lp-talk").count() == 0
            assert not page.locator("#f-cta").is_visible()
            assert not page.locator("#f-bar.show").count()
            wait_for(page, lambda: "receipts/start" in server.actions(), "probe was not started")
            if arm == "treatment":
                wait_for(page, lambda: server.actions().count("receipts/issue") == 2, "treatment was not requested")
                assert [action for action in server.actions() if action != "receipts/shown"][:3] == ["receipts/issue", "receipts/start", "receipts/issue"]
                assert [call for call in server.calls if call["action"] == "receipts/issue"][1]["body"]["purpose"] == "mission"
            card.locator('.opt[data-k="1"]').click()
            # Pending is neutral: no mark, colour, bar or second answer before the server decides.
            expect(card.locator("#lp-status")).to_have_text(text["learningLoop.checking"])
            assert card.locator(".opt.sel, .opt.bad, .opt.ok, .opt.no").count() == 0
            assert not page.locator("#f-bar.show").count()
            card.locator('.opt[data-k="2"]').click(force=True)
            wait_for(page, lambda: len(server.held) == 1, "probe answer was not sent")
            assert server.held[0].request.post_data_json == {"receipt_id": "rcpt-probe-1", "purpose": "probe_immediate",
                                                             "selected_index": 1}
            # No key anywhere on the device before the verdict: memory, DOM, storage or caches.
            leaked = page.evaluate("""async () => {
              var stores = [JSON.stringify(Probe.receipt), document.getElementById('flow').outerHTML];
              for (var s of [localStorage, sessionStorage]) for (var k = 0; k < s.length; k++) stores.push(s.key(k) + (s.getItem(s.key(k)) || ''));
              var cached = [];
              if (window.caches) for (var name of await caches.keys()) for (var r of await (await caches.open(name)).keys()) cached.push(r.url);
              return {text: stores.filter(x => /answer_index|correct_index|correct_answer/.test(x)).length,
                      storage: stores.slice(2).filter(x => x.indexOf('rcpt-probe-1') >= 0).length,
                      cached: cached.filter(u => u.indexOf('learning-loop') >= 0).length};
            }""")
            assert leaked == {"text": 0, "storage": 0, "cached": 0}, leaked
            server.answer_mode = "ok"
            server.reply(server.held[0], server.answer(server.held[0].request.post_data_json))
            expect(page.locator("#f-bar.show.no")).to_be_visible()
            assert page.locator("#f-msg").inner_text().strip() == text["wrong"]
            expect(card.locator('.opt[data-k="0"]')).to_have_class(re.compile(r"\bsel\b"))
            expect(card.locator('.opt[data-k="1"]')).to_have_class(re.compile(r"\bbad\b"))
            assert server.actions().count("receipts/answer") == 1
            wait_for(page, lambda: any(c["action"] == "receipts/shown" and c["body"].get("receipt_id") == "rcpt-probe-1"
                                      for c in server.calls), "probe was not acknowledged after rendering")
            box = page.locator("#f-barbtn").bounding_box()
            assert box["height"] >= 44 and box["x"] + box["width"] <= width + 1
            assert page.evaluate("document.documentElement.scrollWidth") <= width
            if SHOTS:
                page.screenshot(path=str(Path(SHOTS) / f"probe-{arm}-{host}-{engine}-{lang}-{width}.png"))
            page.locator("#f-barbtn").click()
            expect(card).to_have_count(0)
            if arm == "treatment":
                # The mission takes its place right after the probe, in the same slot.
                mission = page.locator("#f-body .loop-card")
                expect(mission.locator(".ls-task")).to_have_text(TR["prompt"][lang])
                assert page.evaluate("Flow.i") == at + 1
                mission.locator('.opt[data-k="2"]').click()
                expect(page.locator("#f-bar.show.ok")).to_be_visible()
                page.locator("#f-barbtn").click()
                expect(mission).to_have_count(0)
            assert page.locator("#f-body .loop-card").count() == 0
            after = page.evaluate("({hp: $('#f-hp').textContent, graded: Flow.graded, correct: Flow.correct,"
                                  " queue: Flow.queue.length, i: Flow.i})")
            assert after.pop("i") == at + 1
            assert after == before
            assert server.actions().count("receipts/issue") == (2 if arm == "treatment" else 1)
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("host", HOSTS)
def test_a_probe_the_server_declines_leaves_the_treatment_in_its_place(host):
    lang = "uz"
    server = LoopServer(lang, "mission")
    server.probe_issue_mode = "disabled"
    fixture = make_host(host, server, probe_plan("mission"), lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 390)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            at = go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "treatment was not requested after the probe")
            assert [c["body"]["purpose"] for c in server.calls if c["action"] == "receipts/issue"] == [
                "probe_immediate", "mission"]
            page.evaluate("Flow.next()")
            mission = page.locator("#f-body .loop-card")
            expect(mission.locator(".ls-task")).to_have_text(TR["prompt"][lang])
            assert page.locator("#f-body .loop-probe").count() == 0
            assert page.evaluate("Flow.i") == at + 1
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("failure", ["issue_error", "issue_disabled", "offline", "exit_before_reply", "answer_error"])
@pytest.mark.parametrize("host", HOSTS)
def test_failures_skip_or_close_the_item_without_blocking_the_lesson(host, failure):
    lang = "tj"
    family = "mission" if failure == "answer_error" else "scene"
    server = LoopServer(lang, family)
    server.issue_mode = {"issue_error": "error", "issue_disabled": "disabled", "exit_before_reply": "hold"}.get(failure, "ok")
    server.answer_mode = "error" if failure == "answer_error" else "ok"
    fixture = make_host(host, server, plan(family), lang)
    text = copy(lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 390)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            at = go_to_anchor(page, server)
            if failure == "exit_before_reply":
                wait_for(page, lambda: len(server.held) == 1, "issue was not sent")
                page.evaluate("App.exitFlow()")
                server.reply(server.held[0], server.receipt(server.held[0].request.post_data_json["request_id"]))
                page.wait_for_timeout(300)
                assert page.evaluate("Loop.item === null && Loop.receipt === null")
                assert server.actions() == ["receipts/issue"]
                assert errors == []
                return
            wait_for(page, lambda: page.evaluate("Loop.done || !!Loop.receipt"), "issue did not settle")
            if failure == "offline":
                context.set_offline(True)
                page.wait_for_function("navigator.onLine === false")
                context.set_offline(False)
                page.wait_for_function("navigator.onLine === true")
                # Reconnecting never revives a receipt issued before the actual browser loss.
            page.evaluate("Flow.next()")
            if failure == "answer_error":
                card = page.locator("#f-body .loop-card")
                card.locator('.opt[data-k="2"]').click()
                expect(page.locator("#f-bar.show")).to_be_visible()
                assert page.locator("#f-msg").inner_text().strip() == text["learningLoop.unchecked"]
                assert not page.locator("#f-bar.show.ok, #f-bar.show.no").count()
                page.locator("#f-barbtn").click()
                expect(card).to_have_count(0)
            else:
                assert page.locator("#f-body .loop-card").count() == 0
                assert "receipts/start" not in server.actions()
            assert page.evaluate("Flow.i") == at + 1
            assert page.locator("#flow.on").count() == 1
            assert errors == []
        finally:
            browser.close()


def result_frame(lang, statement=None):
    return {"version": 1,
            "mission": {"statement": statement or TR["statement"][lang], "scene": TR["scene"][lang],
                        "response_mode": "choice", "status": "demonstrated_in_task_mode",
                        "example": {"zh": "没关系！", "pinyin": "Méi guānxi!", "translation": TR["fine"][lang]}},
            "goal": {"kind": "exam", "emphasis": "recognition_coverage",
                     "recognition_coverage": {"level": "hsk1", "exposed_words": 42, "vocabulary_words_total": 150,
                                              "skill_counts": {"recognition_choice": {"assessed_words": 7}}},
                     "demonstrated_by_mode": {"choice": 1}},
            "collection": {"current": {"exposed_words": 42}, "change": {"exposed_words": 6}},
            "continue": {"question": TR["question"][lang], "fallback": "title"}}


STORED_OBSERVATIONS = """() => Object.keys(localStorage).filter(k => k.indexOf('hsk_v3_loop_obs:v1:') === 0)
  .map(k => JSON.parse(localStorage.getItem(k))).flat()"""
OBSERVED = [("audio", "plain"), ("exit", "lesson_closed"), ("fallback", "answer_unavailable")]


@pytest.mark.parametrize("host", HOSTS)
def test_exit_voice_and_fallback_wait_in_the_outbox_and_survive_a_closed_page(host):
    """4.2: passive facts about a started item; a refused send waits, the next lesson sends it once."""
    lang = "ru"
    server = LoopServer(lang, "scene")
    server.answer_mode = "error"
    server.observe_mode = "error"
    fixture = make_host(host, server, plan("scene"), lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 390)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            page.evaluate("() => { speak = function () {}; }")
            page.wait_for_timeout(600)
            go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "receipt was not bound")
            assert server.observed() == [], "nothing is observed before the item starts"
            page.evaluate("Flow.next()")
            card = page.locator("#f-body .loop-card")
            expect(card).to_be_visible()
            wait_for(page, lambda: page.evaluate("!!(Loop.card && Loop.card.isStarted)"), "start was not accepted")
            # No role route here: the partner's line falls back to the plain voice, and that is a fact.
            wait_for(page, lambda: any(b["kind"] == "audio" for b in server.observed()), "voice was not observed")
            for token in SCENE_ANSWER:
                card.locator("#lp-bank button.tok").filter(has_text=re.compile("^" + token + "$")).click()
            # A scene shows its own verdict at once; the server's check failing is a fact, not a new verdict.
            expect(page.locator("#f-bar.show")).to_be_visible()
            wait_for(page, lambda: page.evaluate("(" + STORED_OBSERVATIONS + ")().some(e => e.body.reason === 'answer_unavailable')"),
                     "the unavailable check was not observed")
            assert page.evaluate("NavBack.goBack()") is True
            page.locator("#sheet.on .lex-leave").click()
            expect(page.locator("#flow.on")).to_have_count(0)
            # Every send was refused: the outbox keeps closed words only, no text, answer or URL.
            wait_for(page, lambda: len(page.evaluate(STORED_OBSERVATIONS)) == 3, "observations were not kept")
            stored = page.evaluate(STORED_OBSERVATIONS)
            assert sorted((e["body"]["kind"], e["body"]["reason"]) for e in stored) == OBSERVED
            for entry in stored:
                assert set(entry) == {"body", "at"}
                assert entry["body"]["receipt_id"] == "rcpt-scene-1" and entry["body"]["purpose"] == "formative"
                assert set(entry["body"]) == {"receipt_id", "purpose", "kind", "reason"}
            assert server.actions().count("receipts/answer") == 1, "an observation never repeats the answer"
            assert errors == []
            # The page dies; the next lesson in the same browser sends what waited, once each.
            page.close()
            server.observe_mode = "ok"
            since = len(server.calls)
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            wait_for(page, lambda: len(server.observed(since)) >= 3, "the outbox was not sent")
            wait_for(page, lambda: page.evaluate(STORED_OBSERVATIONS) == [], "the outbox was not cleared")
            page.wait_for_timeout(300)
            sent = server.observed(since)
            assert sorted((b["kind"], b["reason"]) for b in sent) == OBSERVED
            for body in sent:
                assert set(body) == {"receipt_id", "purpose", "kind", "reason", "pending_ms"}
                assert body["receipt_id"] == "rcpt-scene-1"
                assert 0 < body["pending_ms"] < 120000, "the client sends only how long it waited"
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("host", HOSTS)
@pytest.mark.parametrize("lang,width", [("uz", 320), ("tj", 430)])
def test_result_composes_mission_goal_words_and_next_question(engine, host, lang, width):
    server = LoopServer(lang, "mission")
    # Quoted markup must stay text.
    server.completion = result_frame(lang, TR["statement"][lang] + ' <b id="x">&</b>')
    fixture = make_host(host, server, plan("mission"), lang)
    text = copy(lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, engine, width)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            page.evaluate("""() => {
                Object.assign(Flow, {lessonIdx: 0, exitRequired: [], graded: 2, correct: 2, startedAt: Date.now() - 21000});
                flowDone();
            }""")
            result = page.locator("#levelup.on")
            cta = result.locator("#lu-cta")
            # Step 1 (owner, 2026-12-07): heading and reward tiles only; what was learned waits for step 2.
            expect(result.locator("#lu-stage .mo-hy")).to_be_visible(timeout=7000)
            rewards = result.locator(".lu-rewards").inner_text()
            assert "+6" in rewards and text["learningLoop.tileWords"].lower() in rewards.lower()
            assert result.locator(".lu-loop-mission").count() == 0
            assert cta.locator("small").count() == 0
            assert result.get_by_role("button").count() == 1
            assert page.evaluate("document.documentElement.scrollWidth") <= width
            if SHOTS:
                page.screenshot(path=str(Path(SHOTS) / f"result1-{host}-{engine}-{lang}-{width}.png"))
            cta.click()
            mission = result.locator(".lu-loop-mission")
            expect(mission).to_be_visible()
            assert server.completions[0]["session_id"] and UUID.match(server.completions[0]["session_id"])
            status = mission.locator(".lu-loop-status")
            expect(status).to_have_class(re.compile(r"\bok\b"))
            assert status.inner_text().strip() == text["learningLoop.statusDemonstrated"]
            assert mission.locator(".lu-loop-mode").inner_text() == text["learningLoop.modeChoice"]
            assert mission.locator("strong").inner_text() == server.completion["mission"]["statement"]
            assert mission.locator("b#x").count() == 0
            assert mission.locator(".han").inner_text() == "没关系！"
            assert mission.locator(".lu-loop-py").inner_text() == "Méi guānxi!"
            goal = page.evaluate("(t) => t.replace('{level}', courseLevelLabel('hsk1'))", text["learningLoop.goalExam"])
            assert mission.locator(".lu-goal > span > span").inner_text() == goal
            assert mission.locator(".lu-goal > span > b").inner_text() == "42 / 150"
            if cta.locator("small").count():
                assert cta.locator("small").inner_text() == TR["question"][lang]
            assert result.get_by_role("button").count() == 1
            assert page.evaluate("document.documentElement.scrollWidth") <= width
            if SHOTS:
                page.screenshot(path=str(Path(SHOTS) / f"result-{host}-{engine}-{lang}-{width}.png"))
            has_question = cta.locator("small").count() == 1
            cta.click()
            result.wait_for(state="hidden")
            if has_question:
                sheet = page.locator("#sheet.on .loop-next-q")
                expect(sheet.locator("b")).to_have_text(TR["question"][lang])
                expect(sheet.locator("small")).to_have_text(text["learningLoop.nextLearn"])
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("host", HOSTS)
@pytest.mark.parametrize("enabled", [True, False])
def test_profile_words_block_reads_once_on_profile_and_hides_when_off(engine, host, enabled):
    lang = "uz"
    server = LoopServer(lang)
    server.collection_enabled = enabled
    fixture = make_host(host, server, None, lang)
    text = copy(lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, engine, 390)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            sign_in_requests = []

            def record_sign_in(request):
                if request.is_navigation_request() and urlsplit(request.url).path == "/iphone-pwa":
                    sign_in_requests.append(request.url)

            if host == "pwa":
                page.on("request", record_sign_in)
            page.evaluate("App.exitFlow()")
            assert "collection" not in server.actions(), "no read before Profile is on screen"
            page.evaluate("App.show('profile')")
            if host == "pwa":
                page.wait_for_function("PROFILE_DETAIL_SETTLED && !PROFILE_DETAIL_PENDING")
                assert not sign_in_requests, "Profile must not redirect a verified learner to sign-in"
                assert page.evaluate("Boolean(PROFILE_DETAIL && PROFILE_DETAIL.ok)")
            wait_for(page, lambda: "collection" in server.actions(), "collection was not read")
            assert server.calls[-1]["body"] == {"limit": 50}
            root = page.locator("#loop-words-root")
            if not enabled:
                page.wait_for_function("LOOP_WORDS.state === 'off'")
                assert root.inner_html() == ""
                assert page.locator(".loop-words").count() == 0
            else:
                block = root.locator(".loop-words")
                expect(block).to_be_visible()
                assert root.locator(".loop-words-head span").inner_text() == text["learningLoop.wordsTitle"]
                # One main number with the level total, a progress bar and one secondary line (owner, 2026-12-07).
                assert block.locator(".loop-words-hero b").inner_text().replace("\n", "") == "42 / 150"
                scope = page.evaluate("(t) => t.replace('{scope}', courseLevelLabel('hsk1'))", text["learningLoop.scope"])
                assert block.locator(".loop-words-hero span").inner_text() == text["learningLoop.wordsSeen"] + " · " + scope
                assert block.locator(".loop-words-bar i").get_attribute("style") == "width:28%"
                assert block.locator(".loop-words-meta").inner_text().strip() == text["learningLoop.wordsChecked"].replace("{count}", "7")
                words = block.locator(".loop-word")
                assert words.count() == 1
                assert words.locator(".han").inner_text() == "朋友"
                assert words.locator(".py").inner_text() == "péngyou"
                assert words.locator(".tr").inner_text() == TR["friend"][lang]
                if SHOTS:
                    block.scroll_into_view_if_needed()
                    page.screenshot(path=str(Path(SHOTS) / f"words-{host}-{engine}.png"))
                page.evaluate("() => { App.openRecog = function(){ window.__recog = (window.__recog || 0) + 1; }; }")
                block.locator(".loop-words-review").click()
                assert page.evaluate("window.__recog") == 1
            page.evaluate("App.show('course'); App.show('profile')")
            page.wait_for_timeout(200)
            assert server.actions().count("collection") == 1, "one read per account/level until a lesson result"
            if enabled:
                page.locator("#loop-words-root .loop-words-refresh").click()
                wait_for(page, lambda: server.actions().count("collection") == 2, "refresh did not read again")
                expect(page.locator("#loop-words-root .loop-words")).to_be_visible()
            assert not sign_in_requests
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("host", HOSTS)
def test_without_the_lease_capability_the_page_is_the_base_course(host):
    lang = "uz"
    server = LoopServer(lang)
    fixture = make_host(host, server, plan("scene"), lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 390)
        try:
            page = fixture.open(context, lang, capable=False)
            errors = watch_errors(page)
            assert "x-hsk-course-capabilities" not in fixture.content_headers[-1]
            go_to_anchor(page, server)
            page.evaluate("Flow.next()")
            page.evaluate("App.exitFlow(); App.show('profile')")
            page.wait_for_timeout(300)
            assert server.calls == []
            assert page.locator("#loop-words-root, .loop-card").count() == 0
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("host", HOSTS)
def test_partner_line_plays_once_by_itself_and_leaving_resumes_after_the_item_without_repeat(host):
    lang = "uz"
    server = LoopServer(lang, "scene")
    fixture = make_host(host, server, plan("scene"), lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 390)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            page.evaluate("() => { window.__spoken = []; speak = function (zh) { window.__spoken.push(zh); }; }")
            # The first card's own delayed word audio finishes before we move on.
            page.wait_for_timeout(600)
            at = go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "receipt was not bound")
            page.evaluate("() => { window.__spoken = []; }")
            page.evaluate("Flow.next()")
            card = page.locator("#f-body .loop-card")
            expect(card).to_be_visible()
            # Like the lesson's own cards, the partner's line plays once by itself (owner, 2026-12-07);
            # 🔊 replays it.
            wait_for(page, lambda: page.evaluate("window.__spoken.length") > 0, "the partner's line did not play")
            page.wait_for_timeout(300)
            assert page.evaluate("window.__spoken") == ["她是谁？"]
            card.locator("#lp-talk .ls-say .au").first.click()
            assert page.evaluate("window.__spoken") == ["她是谁？", "她是谁？"]
            # Back (button, Telegram BackButton or edge swipe) asks the lesson's own exit question.
            assert page.evaluate("NavBack.goBack()") is True
            expect(page.locator("#sheet.on .lex-leave")).to_be_visible()
            page.locator("#sheet.on .lex-leave").click()
            expect(page.locator("#flow.on")).to_have_count(0)
            assert page.evaluate("Loop.card === null && Loop.item === null")
            page.evaluate("startLesson(0)")
            page.wait_for_function("document.querySelector('#flow').classList.contains('on') && Flow.queue.length > 0")
            assert page.evaluate("Flow.i") == at + 1
            assert page.evaluate("Loop.item") is None, "a passed anchor adds no work on resume"
            assert page.locator("#f-body .loop-card").count() == 0
            assert server.actions().count("receipts/issue") == 1
            assert "receipts/answer" not in server.actions()
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("case", ["legacy_receipt", "unknown_place", "backdrops_unavailable"])
@pytest.mark.parametrize("host", HOSTS)
def test_a_place_the_page_cannot_draw_gets_a_plain_stage_never_another_place(host, case):
    lang = "ru"
    server = LoopServer(lang, "scene")
    # A stored pre-2026-12-07 snapshot has no place or partner; a newer place may reach an older page.
    server.stage = {"legacy_receipt": {}, "unknown_place": {"setting": "airport", "partner": "owl"}}.get(case, server.stage)
    fixture = make_host(host, server, plan("scene"), lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 390)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "receipt was not bound")
            if case == "backdrops_unavailable":
                page.evaluate("delete window.HSKSceneSettings")
            page.evaluate("Flow.next()")
            card = page.locator("#f-body .loop-card")
            stage = card.locator(".ls-stage")
            expect(stage).to_have_class(re.compile(r"\bplain\b"))
            assert stage.locator(".ss-layer").count() == 0
            expect(stage).to_have_attribute("aria-label", TR["scene"][lang])
            expect(stage.locator(".ls-chip")).to_have_text(TR["scene"][lang])
            partner = "rabbit" if case == "backdrops_unavailable" else "monkey"
            expect(stage.locator("#lp-actor .hsk-character--" + partner)).to_have_count(1)
            expect(card.locator("#lp-talk .ls-say .z3").first).to_have_text("她是谁？")
            for token in SCENE_ANSWER:
                card.locator("#lp-bank button.tok").filter(has_text=re.compile("^" + token + "$")).click()
            expect(page.locator("#f-bar.show.ok")).to_be_visible()
            assert errors == []
        finally:
            browser.close()


def test_leaving_before_the_partner_speaks_keeps_the_phone_silent():
    lang = "uz"
    server = LoopServer(lang, "scene")
    fixture = make_host("telegram", server, plan("scene"), lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 390, reduced=False)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            page.evaluate("() => { window.__spoken = []; speak = function (zh) { window.__spoken.push(zh); }; }")
            page.wait_for_timeout(600)
            go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "receipt was not bound")
            # The item opens and is left in the same task, well inside the line's typing delay.
            page.evaluate("() => { window.__spoken = []; Flow.next(); App.exitFlow(); }")
            expect(page.locator("#flow.on")).to_have_count(0)
            assert page.evaluate("Loop.card === null")
            page.wait_for_timeout(1000)
            assert page.evaluate("window.__spoken") == [], "a line scheduled for a closed item is never spoken"
            assert errors == []
        finally:
            browser.close()


# Role clips go through the page's one voice channel; a fake Audio keeps headless playback out of the verdict.
LISTEN = """() => {
  window.__spoken = []; window.__played = [];
  speak = function (zh) { window.__spoken.push(zh); };
  window.Audio = function (src) { window.__played.push(String(src)); this.play = function () { return Promise.resolve(); };
    this.pause = function () {}; };
}"""


@pytest.mark.parametrize("host", HOSTS)
def test_scene_lines_speak_in_their_role_voice_loaded_once_by_position(host):
    lang = "ru"
    server = LoopServer(lang, "scene")
    server.audio_mode = "ok"
    fixture = make_host(host, server, plan("scene"), lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 390)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            page.evaluate(LISTEN)
            page.wait_for_timeout(600)
            fetched = []
            page.on("request", lambda request: fetched.append(unquote(request.url)))
            go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "receipt was not bound")
            # Preloaded while the learner is still on the anchor card. The page names a line position only;
            # text and voice come from the frozen receipt on the server.
            wait_for(page, lambda: server.voiced(), "the partner's role voice was not preloaded")
            first = next(c for c in server.calls if c["action"] == "receipts/audio")
            assert first["body"] == {"receipt_id": "rcpt-scene-1", "purpose": "formative", "part": "turn", "index": 0}
            assert first["headers"].get("x-hsk-course-capabilities") == "learning_loop_v1"
            wait_for(page, lambda: page.evaluate("Object.keys(LOOP_VOICE_URL).length") == 1, "the clip was not kept")
            page.evaluate("() => { window.__spoken = []; window.__played = []; }")
            page.evaluate("Flow.next()")
            card = page.locator("#f-body .loop-card")
            expect(card).to_be_visible()
            wait_for(page, lambda: page.evaluate("window.__played.length") > 0, "the partner's line did not play")
            page.wait_for_timeout(300)
            assert [src[:5] for src in page.evaluate("window.__played")] == ["blob:"]
            assert page.evaluate("window.__spoken") == [], "a ready role clip never falls back to the plain voice"
            card.locator("#lp-talk .ls-say .au").first.click()
            assert len(page.evaluate("window.__played")) == 2 and page.evaluate("window.__spoken") == []
            assert server.voiced() == [first["body"]], "one download per line; replay uses the kept clip"
            # One voice per line: the plain voice is not downloaded as well.
            clip = "_".join(str(ord(c)) for c in "她是谁？") + ".mp3"
            assert not any("她是谁？" in url or clip in url for url in fetched)
            for token in SCENE_ANSWER:
                card.locator("#lp-bank button.tok").filter(has_text=re.compile("^" + token + "$")).click()
            expect(card.locator("#lp-after .ls-say .z3")).to_have_text("你好！")
            wait_for(page, lambda: len(page.evaluate("window.__played")) == 3, "the continuation did not play")
            bodies = server.voiced()[1:]
            assert {"receipt_id": "rcpt-scene-1", "purpose": "formative", "part": "continuation", "index": 0} in bodies
            assert {"receipt_id": "rcpt-scene-1", "purpose": "formative", "part": "model", "index": 0} in bodies
            card.locator("#lp-talk .ls-me.ok .au").click()
            assert len(page.evaluate("window.__played")) == 4 and page.evaluate("window.__spoken") == []
            assert len(server.voiced()) == 3
            page.evaluate("App.exitFlow()")
            assert page.evaluate("Object.keys(LOOP_VOICE_URL).length + Object.keys(LOOP_VOICE).length") == 0
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("host", HOSTS)
def test_mission_model_voice_is_never_requested_before_the_answer_and_a_failed_voice_falls_back(host):
    lang = "uz"
    server = LoopServer(lang, "mission")
    server.audio_mode = "error"
    server.answer_mode = "hold"
    fixture = make_host(host, server, plan("mission"), lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 390)
        try:
            page = fixture.open(context, lang)
            errors = watch_errors(page)
            page.evaluate(LISTEN)
            go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "receipt was not bound")
            page.evaluate("Flow.next()")
            card = page.locator("#f-body .loop-card")
            expect(card).to_be_visible()
            card.locator('.opt[data-k="2"]').click()
            wait_for(page, lambda: len(server.held) == 1, "answer was not sent")
            page.wait_for_timeout(300)
            assert server.voiced() == [], "nothing may voice the mission model before the server verdict"
            server.answer_mode = "ok"
            server.reply(server.held[0], server.answer(server.held[0].request.post_data_json))
            expect(page.locator("#f-bar.show.ok")).to_be_visible()
            wait_for(page, lambda: server.voiced(), "the model voice was not preloaded after the verdict")
            assert server.voiced() == [{"receipt_id": "rcpt-mission-1", "purpose": "mission", "part": "model", "index": 0}]
            # The provider failed: the line keeps its text and its plain voice.
            page.evaluate("() => { window.__spoken = []; window.__played = []; }")
            page.wait_for_timeout(200)
            card.locator("#lp-talk .ls-me .au").click()
            assert page.evaluate("window.__spoken") == ["没关系！"] and page.evaluate("window.__played") == []
            assert len(server.voiced()) == 1
            assert errors == []
        finally:
            browser.close()


@pytest.mark.parametrize("host", HOSTS)
def test_large_text_scene_stays_inside_320px_and_keeps_the_action_reachable(host):
    lang = "tj"
    server = LoopServer(lang, "scene")
    fixture = make_host(host, server, plan("scene"), lang)
    with sync_playwright() as pw:
        browser, context = launch(pw, ENGINES[0], 320)
        try:
            page = fixture.open(context, lang)
            page.set_viewport_size({"width": 320, "height": 568})
            errors = watch_errors(page)
            go_to_anchor(page, server)
            wait_for(page, lambda: page.evaluate("!!Loop.receipt"), "receipt was not bound")
            page.evaluate("Flow.next()")
            card = page.locator("#f-body .loop-card")
            expect(card).to_be_visible()
            # Double every text size inside the item, the way the existing large-text checks do.
            page.evaluate("""() => {
                const rules = [];
                for (const el of document.querySelectorAll('#f-body .loop-card *, #f-stage *')) {
                    if (el.tagName === 'I') continue;
                    el.dataset.big = rules.length;
                    rules.push('[data-big="' + rules.length + '"]{font-size:' + parseFloat(getComputedStyle(el).fontSize) * 2 + 'px!important}');
                }
                const style = document.createElement('style'); style.textContent = rules.join(''); document.head.appendChild(style);
            }""")
            overflow = page.evaluate("""() => [...document.querySelectorAll('#f-body .loop-card .ls-bub, #f-body .loop-card .ls-chip, #f-body .loop-card .qq, #f-body .loop-card .tok')]
                .filter(el => el.scrollWidth > el.clientWidth + 1 || el.getBoundingClientRect().right > innerWidth + 1)
                .map(el => el.className)""")
            assert overflow == []
            assert page.evaluate("document.documentElement.scrollWidth") <= 320
            for token in SCENE_ANSWER:
                button = card.locator("#lp-bank button.tok").filter(has_text=re.compile("^" + token + "$"))
                button.scroll_into_view_if_needed()
                button.click()
            action = page.locator("#f-barbtn")
            expect(action).to_be_visible()
            box = action.bounding_box()
            assert box["y"] + box["height"] <= 568 and box["height"] >= 44
            action.click()
            expect(card).to_have_count(0)
            assert errors == []
        finally:
            browser.close()
