"""NXT-019 package 4: Telegram opens practice and AI Voice V8 like the PWA.

The Telegram course opens the same practice pages and the same AI Voice V8
page in its practice layer. Recognition and Pronunciation show the panda from
300 ms (at least 300 ms); Test and Mistakes open under their skeleton and show
the panda when an exam or a review starts. The framed pages use the course's
Telegram WebApp (signed initData); a limit opens the course's Pro sheet, and
AI Voice talks to Telegram's own voice routes.
"""
import re
from urllib.parse import parse_qs, urlsplit

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
expect = playwright_api.expect

from tests.e2e.test_miniapp_pro_checkout_layer import (  # noqa: E402
    PARENT_INIT,
    STATIC_ROOT,
    TelegramLayer,
    browser,  # noqa: F401 - shared engine fixture
)
from tests.e2e.test_pwa_practice_entry import (  # noqa: E402
    PROBE_JS,
    first_off_after,
    first_on,
    probe,
)

GATE = "/api/v3/practice/daily-gate"
EXAM = "/api/v3/exams/start"
REVIEW = "/api/miniapp/mistakes/review/start"
OPEN = {"recognition": "App.openRecog()", "pronunciation": "App.openPron()",
        "test": "App.openTest()", "mistakes": "App.openMistakes()"}
READY = {
    "recognition": "quiz.length > 0 && document.querySelectorAll('.tile').length === 4",
    "pronunciation": "list.length > 0 && document.getElementById('ctrl').style.display === 'flex'",
}
WORDS = [{"zh": zh, "kind": "new", "box": 0} for zh in ("你", "好", "我", "是", "的", "人")]


class TelegramPractice(TelegramLayer):
    def __init__(self, language="ru", **kwargs):
        super().__init__(language, **kwargs)
        self.hold = set()
        self.held = {}
        self.voice = {"remaining_voice_limit": 3, "start_status": 200}

    def api(self, route):
        path = urlsplit(route.request.url).path
        if path in self.hold:
            self.held.setdefault(path, []).append(route)
            return None
        return self.answer(route)

    def answer(self, route):
        request = route.request
        path = urlsplit(request.url).path
        body = None
        if request.method == "POST" and "json" in (request.headers.get("content-type") or ""):
            body = request.post_data_json
        elif request.method == "POST" and "multipart" in (request.headers.get("content-type") or ""):
            data = request.post_data_buffer or b""
            body = {"_form": data.decode("utf-8", "replace")}
        query = parse_qs(urlsplit(request.url).query)
        initial = (body or {}).get("initData") if isinstance(body, dict) else None
        self.requests.append((path, initial or (query.get("initData") or [None])[0]
                              or request.headers.get("x-telegram-init-data"),
                              request.frame.parent_frame is not None, body))
        if path == GATE:
            return route.fulfill(json={"ok": True, "allowed": True})
        if path == "/api/v3/practice/words":
            return route.fulfill(json={"ok": True, "words": WORDS})
        if path in ("/api/v3/practice/report", "/api/v3/clientlog"):
            return route.fulfill(json={"ok": True})
        if path == "/api/voice-practice/me":
            return route.fulfill(json={"ok": True, "level": "hsk1", "completed_lessons": 40, "language": self.language,
                                       "remaining_voice_limit": self.voice["remaining_voice_limit"]})
        if path == "/api/miniapp/mistakes":
            return route.fulfill(json={"ok": True, "targets": [
                {"id": i, "kind": "word", "category": "word", "zh": "坚持", "pinyin": "jiānchí",
                 "meaning": "Упорно продолжать", "wrong": "Сомневаться", "sources": ["test"],
                 "passed": 0, "required": 3} for i in range(6)],
                "summary": {"total": 6, "categories": {"word": 6}}, "pagination": {"has_more": False}})
        if path == EXAM:
            return route.fulfill(status=503, json={"ok": False})
        if path == REVIEW:
            return route.fulfill(status=403, json={"ok": False, "error": "free_feature_limit_reached"})
        if path == "/api/v3/tts":
            return route.fulfill(path=str(STATIC_ROOT / "audio/tts_fallback/nihao-cc-by-sa.mp3"),
                                 content_type="audio/mpeg")
        if path == "/api/voice-practice/session/start":
            if self.voice["start_status"] != 200:
                return route.fulfill(status=self.voice["start_status"],
                                     json={"ok": False, "code": "LIMIT_EXCEEDED"})
            return route.fulfill(json={"ok": True, "session_id": "tg-voice-1", "max_dialogs": 5,
                                       "live_available": False, "opening_message": {
                                           "chinese_reply": "你好", "pinyin": "nǐ hǎo", "translation": "Привет"}})
        if path == "/api/voice-practice/message":
            return route.fulfill(json={"ok": True, "transcription": "你好", "chinese_reply": "很好",
                                       "pinyin": "hěn hǎo", "translation": "Хорошо"})
        if path in ("/api/voice-practice/session/end", "/api/voice-practice/session/mode"):
            return route.fulfill(json={"ok": True, "mode": "turn"})
        self.requests.pop()
        return TelegramLayer.api(self, route)

    def release(self, path):
        self.hold.discard(path)
        for route in self.held.pop(path, []):
            self.answer(route)

    def open(self, browser):
        page = super().open(browser)
        # The server serves AI Voice V8 to Telegram at this path (app/main.py).
        page.route("**/course_v3_ai_voice.html*", lambda route: route.fulfill(
            path=str(STATIC_ROOT / "iphone-pwa-voice.html"), content_type="text/html; charset=utf-8"))
        return page


def child(page, name):
    page.wait_for_function("() => { const f = document.querySelector('#pwa-practice-layer iframe');"
                           " return f && f.contentWindow && f.contentWindow.HskPwaPracticeBoot; }")
    return page.frame(url=re.compile(r"/course_v3_%s\.html\?" % name))


def framed_reads(fixture, path):
    return [r for r in fixture.requests if r[0] == path and r[2]]


@pytest.mark.parametrize("kind", ["recognition", "pronunciation"])
def test_telegram_word_practice_shows_the_panda_from_300_ms_with_the_course_telegram(browser, kind):
    fixture = TelegramPractice("ru")
    page = fixture.open(browser)
    page.locator('#nav [data-s="mashq"]').click()
    page.evaluate(PROBE_JS)
    fixture.hold.add(GATE)
    opened = page.evaluate("s => { const t = Date.now(); eval(s); return t; }", OPEN[kind])
    src = page.locator("#pwa-practice-layer iframe").get_attribute("src")
    assert src.startswith(f"/course_v3_{kind}.html?") or f"/course_v3_{kind}.html?" in src, src
    assert parse_qs(urlsplit(src).query)["embedded"] == ["1"]
    page.wait_for_function("window.__p.panda.some(e => e[0])")
    page.wait_for_timeout(250)
    fixture.release(GATE)
    frame = child(page, kind)
    frame.wait_for_function(READY[kind])
    page.wait_for_function("window.__p.revealed !== null")
    page.wait_for_timeout(200)
    p = probe(page)
    on = first_on(p["panda"])
    assert on - opened >= 299, p
    assert first_off_after(p["panda"], on) - on >= 290, p
    assert frame.evaluate("document.documentElement.classList.contains('hsk-pwa-practice')")
    gates = framed_reads(fixture, GATE)
    assert gates and all(r[1] == PARENT_INIT for r in gates)
    # The framed page leaves Telegram's chrome and BackButton to the course.
    assert frame.evaluate("window.__tgCalls") == []
    assert page.evaluate("Telegram.WebApp.BackButton.visible") is True
    assert page.errors == []


def test_telegram_recognition_back_asks_first_then_leaves_the_layer(browser):
    fixture = TelegramPractice("uz")
    page = fixture.open(browser)
    page.evaluate(OPEN["recognition"])
    frame = child(page, "recognition")
    frame.wait_for_function(READY["recognition"])
    page.evaluate("Telegram.WebApp.BackButton.handlers.forEach(function(h){h()})")
    expect(frame.locator(".hsk-pwa-exit:not([hidden])")).to_be_visible()
    frame.locator(".hsk-pwa-exit-leave").click()
    expect(page.locator("#pwa-practice-layer")).to_have_count(0)
    assert page.errors == []


HUB = {
    "test": ("#ex-list [onclick^='openExam(']", EXAM, "#empty.on"),
    "mistakes": ("#content button[onclick='startReview()']", REVIEW, None),
}


@pytest.mark.parametrize("kind", ["test", "mistakes"])
def test_telegram_hubs_open_under_their_skeleton_and_a_start_shows_the_panda(browser, kind):
    start, api, done = HUB[kind]
    fixture = TelegramPractice("tj")
    page = fixture.open(browser)
    page.evaluate(PROBE_JS)
    page.evaluate(OPEN[kind])
    # The hub opens under its skeleton, not the panda.
    expect(page.locator(f"#pwa-practice-layer .pwa-practice-entry .pc-hub.pc-{kind}")).to_have_count(1)
    frame = child(page, kind)
    page.wait_for_function("window.__p.revealed !== null")
    assert first_on(probe(page)["panda"]) is None
    frame.wait_for_selector(start)
    fixture.hold.add(api)
    clicked = frame.evaluate("s => { const t = Date.now(); document.querySelector(s).click(); return t; }", start)
    page.wait_for_function("window.__p.loader.some(e => e[0])")
    page.wait_for_timeout(200)
    fixture.release(api)
    if done:
        frame.wait_for_selector(done)
    else:
        # A refused review opens the course's Pro sheet at once (8.1 on Telegram).
        expect(page.locator("#hsk-inline-pro")).to_be_visible()
    page.wait_for_timeout(400)
    p = probe(page)
    on = first_on(p["loader"])
    assert on - clicked >= 299 and first_off_after(p["loader"], on) - on >= 290, p
    assert page.errors == []


def test_telegram_practice_limit_opens_the_course_pro_sheet_and_leaving_closes_the_page(browser):
    fixture = TelegramPractice("ru")
    page = fixture.open(browser)
    page.evaluate(OPEN["mistakes"])
    frame = child(page, "mistakes")
    frame.wait_for_selector("#content button[onclick='startReview()']").click()
    sheet = page.locator("#hsk-inline-pro")
    expect(sheet).to_be_visible()
    opened = [r for r in fixture.requests if r[0] == "/api/subscription-miniapp/inline-opened"]
    assert opened and opened[0][3]["source"] == "v3_mistake_review"
    page.keyboard.press("Escape")
    expect(sheet).to_be_hidden()
    expect(page.locator("#pwa-practice-layer")).to_have_count(0)
    assert page.errors == []


@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
def test_telegram_ai_voice_tab_and_call_run_v8_on_telegram_routes(browser, language):
    fixture = TelegramPractice(language)
    page = fixture.open(browser)
    page.locator('#nav [data-s="voice"]').click()
    expect(page.locator("#s-voice .voicebox .v8-home-orb")).to_have_count(1)
    page.evaluate("App.openVoiceCall()")
    src = page.locator("#pwa-practice-layer iframe").get_attribute("src")
    assert src.startswith("/course_v3_ai_voice.html?") or "/course_v3_ai_voice.html?" in src, src
    query = parse_qs(urlsplit(src).query)
    assert query["lang"] == [language] and query["level"] == ["hsk1"] and query["embedded"] == ["1"]
    assert page.locator("#pwa-practice-layer iframe").get_attribute("allow") == "microphone 'self'"
    frame = page.frame_locator("#pwa-practice-layer iframe")
    frame.locator("#prompt").wait_for()
    page.wait_for_function("document.querySelector('#pwa-practice-layer .pwa-practice-entry').hidden")
    frame.locator("#prompt").fill("你好")
    frame.locator("#send").click()
    frame.locator("#dialogue").get_by_text("很好").wait_for()
    starts = framed_reads(fixture, "/api/voice-practice/session/start")
    assert len(starts) == 1 and starts[0][1] == PARENT_INIT
    assert starts[0][3]["level"] == "hsk1" and starts[0][3]["language"] == language
    messages = framed_reads(fixture, "/api/voice-practice/message")
    assert len(messages) == 1 and PARENT_INIT in messages[0][3]["_form"]
    assert all(r[1] == PARENT_INIT for r in framed_reads(fixture, "/api/voice-practice/me"))
    assert not [r for r in fixture.requests if r[0].startswith("/api/v3/pwa/")]
    assert page.errors == []


def test_telegram_ai_voice_limit_opens_the_course_pro_sheet(browser):
    fixture = TelegramPractice("ru")
    fixture.voice["start_status"] = 403
    page = fixture.open(browser)
    page.evaluate("App.openVoiceCall()")
    frame = page.frame_locator("#pwa-practice-layer iframe")
    frame.locator("#prompt").wait_for()
    frame.locator("#prompt").fill("你好")
    frame.locator("#send").click()
    expect(page.locator("#hsk-inline-pro")).to_be_visible()
    opened = [r for r in fixture.requests if r[0] == "/api/subscription-miniapp/inline-opened"]
    assert opened and opened[0][3]["source"] == "v3_voice_limit"
    assert page.errors == []
