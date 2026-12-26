"""Every learner screen in a desktop window (from 900px), with the real pages and a mocked server.

Sign-in and onboarding stand beside a painting; the tabs, a lesson, its ending,
the practice pages, the dictionary and the AI Voice call use the whole window
instead of a phone's column. The course map itself: test_course_landscape_web.py.
The same files serve the PWA and Telegram, and a phone keeps its own look.
"""
import json
import mimetypes
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import pytest

pytest.importorskip("playwright.sync_api")

from tests.e2e.test_card_shell import LAYOUT, START, cards, lesson, one_of_each, opened  # noqa: E402
from tests.e2e.test_pwa_inline_pro_routes import _regional_overview  # noqa: E402
from tests.e2e.test_pwa_learning_parity import STATIC  # noqa: E402
from tests.e2e.test_pwa_practice_entry import READY, browser, close_contexts  # noqa: E402,F401

HOSTS = ("pwa", "telegram")
SIZES = [(900, 700), (1280, 720), (1440, 900)]
ORIGIN = "http://hsk-ai.local"
ENTRY = {"li": ("/iphone-pwa/onboarding/li", "course_v3_li_onboarding.html"),
         "track": ("/course_v3_onboarding.html", "course_v3_onboarding.html"),
         "login": ("/iphone-pwa", "iphone-pwa-login.html")}
BOX = "e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom] }"


@pytest.fixture(autouse=True)
def _closed(close_contexts):  # noqa: F811
    yield


def static_page(browser, path, file, size, *, telegram="", query=""):
    """One of the app's own pages from disk; the server answers like it does to a new visitor."""
    page = browser.new_page(viewport={"width": size[0], "height": size[1]}, reduced_motion="reduce")
    page.set_default_timeout(15000)
    page.failures, page.asked = [], []
    page.on("pageerror", lambda error: page.failures.append(str(error)))

    def serve(route):
        url = urlsplit(route.request.url)
        page.asked.append(url.path)
        if "telegram-web-app" in url.path or url.hostname != "hsk-ai.local":
            return route.fulfill(content_type="application/javascript", body=telegram if "telegram" in url.path else "")
        if url.path == path:
            return route.fulfill(content_type="text/html; charset=utf-8", body=(STATIC / file).read_text(encoding="utf-8"))
        if url.path.endswith("/session"):
            return route.fulfill(status=401, json={"ok": False, "error": "pwa_session_required"})
        if url.path.endswith("/providers"):
            return route.fulfill(json={"ok": True, "providers": ["google", "apple"], "telegram": True})
        if url.path.startswith("/api/"):
            return route.fulfill(json={"ok": True, "tracks": {"hsk20": {"track": "hsk20"}}, "hsk30_unlock": {}})
        target = STATIC / url.path.lstrip("/")
        if not target.is_file():
            return route.fulfill(status=404, body="")
        return route.fulfill(path=str(target), content_type=mimetypes.guess_type(target.name)[0] or "application/octet-stream")

    page.route("**/*", serve)
    page.goto(f"{ORIGIN}{path}?{query or 'lang=uz'}", wait_until="load")
    return page


def shot(page, name):
    folder = os.getenv("LANDSCAPE_REVIEW_DIR")
    if folder:
        os.makedirs(folder, exist_ok=True)
        page.wait_for_timeout(700)
        page.screenshot(path=f"{folder}/{name}.png")


# ---- sign-in and onboarding

@pytest.mark.parametrize("size", [(900, 600), (1440, 900)])
@pytest.mark.parametrize("kind", ENTRY)
def test_sign_in_and_onboarding_stand_beside_a_painting(browser, kind, size):
    page = static_page(browser, *ENTRY[kind], size)
    page.wait_for_function("document.body.dataset.screen")
    page.wait_for_timeout(300)
    assert any("/assets/landscape/" in path for path in page.asked)
    assert page.evaluate("document.documentElement.scrollWidth") == size[0]
    buttons = page.evaluate(f"""() => [...document.querySelectorAll('button,a[href]')]
      .filter(e => e.getClientRects().length && getComputedStyle(e).visibility === 'visible').map({BOX})""")
    assert buttons
    for left, top, right, bottom in buttons:
        assert left >= 0 and right <= size[0] and top >= 0, "a button is outside the window"
    # The answers are on the right, beside the painting, never a strip in the middle of the window.
    widest = max(buttons, key=lambda box: box[2] - box[0])
    assert (widest[0] + widest[2]) / 2 > size[0] * .55, widest
    shot(page, f"wide-entry-{kind}-{size[0]}")
    assert page.failures == []


@pytest.mark.parametrize("kind", ENTRY)
def test_a_phone_signs_in_as_before(browser, kind):
    page = static_page(browser, *ENTRY[kind], (390, 844))
    page.wait_for_timeout(300)
    assert not [path for path in page.asked if "/assets/landscape/" in path or path.endswith("course-wide-entry.js")]
    assert page.failures == []


# ---- a phone on its side

@pytest.mark.parametrize("size", [(844, 390), (932, 430), (956, 440)])
@pytest.mark.parametrize("host", HOSTS)
def test_a_phone_on_its_side_keeps_its_own_look(browser, host, size):
    """The largest phones are wider than 900 on their side, and too low for a desktop layout."""
    fixture, page = opened(browser, host, shell=False)
    asked = []
    page.on("request", lambda request: asked.append(request.url))
    page.set_viewport_size({"width": size[0], "height": size[1]})
    for tab in ("mashq", "voice", "rating", "profile", "course"):
        page.locator(f"#nav button[data-s={tab}]").click()
        page.wait_for_timeout(120)
        left, top, right, bottom = page.locator("#nav").evaluate(BOX)
        assert right - left > 2 * (bottom - top) and top > size[1] / 2, "the bottom bar became a rail"
    assert page.evaluate("[!!window.HskCourseLandscape, document.querySelectorAll('link[href*=\"course-wide\"],link[href*=landscape]').length]") == [False, 0]
    assert not [url for url in asked if "landscape" in url or "course-wide" in url]
    assert page.failures == []


def test_the_dictionary_of_a_phone_on_its_side_opens_one_word_at_a_time(browser):
    page = static_page(browser, "/hsk-lugat.html", "hsk-lugat.html", (932, 430), query="lang=uz&theme=light&embedded=1")
    page.wait_for_selector("#list .row")
    page.locator("#list .row").nth(1).click()
    page.locator("#view-detail").wait_for()
    assert not page.locator("#view-list").is_visible()
    page.evaluate("HSKResourceBack()")
    page.locator("#view-list").wait_for()
    assert not page.locator("#view-detail").is_visible()
    assert page.failures == []


# ---- the tabs

@pytest.mark.parametrize("size", [(900, 700), (1440, 900)])
@pytest.mark.parametrize("host", HOSTS)
def test_every_tab_fills_the_stage_beside_the_rail(browser, host, size):
    fixture, page = opened(browser, host, shell=False, width=size[0], height=size[1])
    for tab, screen in (("mashq", "s-mashq"), ("voice", "s-voice"), ("rating", "s-rating"), ("profile", "s-profile")):
        page.locator(f"#nav button[data-s={tab}]").click()
        page.wait_for_selector(f"#{screen}.on")
        page.wait_for_timeout(250)
        seen = page.evaluate("""id => { const W = innerWidth, s = document.getElementById(id), r = s.getBoundingClientRect();
          const rail = document.getElementById('nav').getBoundingClientRect().right;
          return {box: [r.left, r.right], rail, wide: document.documentElement.scrollWidth,
            out: [...s.querySelectorAll('button,h2,p,b')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 2 && getComputedStyle(e).visibility === 'visible' && (b.right > W + 1 || b.left < rail - 1) && !e.closest('[class*=scroll],[class*=chips],.hp-promo-track') }).map(e => e.className || e.tagName)}; }""", screen)
        assert seen["rail"] >= 84 and seen["box"] == [seen["rail"], size[0]] and seen["wide"] == size[0], (tab, seen)
        assert seen["out"] == [], (tab, seen)
        shot(page, f"wide-{host}-{tab}-{size[0]}")
    # Settings are a page of the stage; the rail leads out of them.
    page.evaluate("App.openSettings()")
    page.wait_for_selector("#s-settings.on")
    assert page.locator("#s-settings").evaluate(BOX)[0] == seen["rail"]
    page.locator("#nav button[data-s=mashq]").click()
    page.wait_for_selector("#s-mashq.on")
    assert page.failures == []


def test_a_phone_has_the_column_and_none_of_the_wide_files(browser):
    fixture, page = opened(browser, "pwa", shell=False)
    page.locator("#nav button[data-s=mashq]").click()
    assert not [path for path in fixture.requests if "course-wide" in path or "landscape" in path]
    page.evaluate(START, [cards("meaning_guess", 1)[0]])
    page.wait_for_selector("#f-body .opt")
    page.keyboard.press("1")
    assert page.locator("#f-body .opt.sel, #f-body .opt.bad").count() == 0
    assert page.locator("#flow").evaluate("e => getComputedStyle(e).maxWidth") == "480px"


# ---- a lesson

@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("shell", [False, True], ids=["cards", "shell"])
@pytest.mark.parametrize("host", HOSTS)
def test_every_lesson_card_uses_the_window(browser, host, shell, size):
    fixture, page = opened(browser, host, shell=shell, width=size[0], height=size[1])
    page.wait_for_function("window.HskWideLesson")
    for kind, card in one_of_each().items():
        page.evaluate(START, [card, card])
        page.wait_for_timeout(350)
        seen = page.evaluate(LAYOUT)
        assert seen["wide"] == [], (kind, seen["wide"])
        assert page.evaluate("innerWidth === document.documentElement.scrollWidth"), kind
        flow = page.evaluate("""() => { const r = s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom] };
          return {flow: r('#flow'), cta: r('#f-cta'), body: r('#f-body'), top: r('.ftop'), opts: [...document.querySelectorAll('#f-body>.opt')].map(e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom] })}; }""")
        assert flow["flow"] == [0, 0, *size], kind
        if flow["cta"]:  # the next step keeps its place at the lower right
            assert flow["cta"][2] == size[0] - 44 and flow["cta"][3] <= size[1] and flow["body"][3] <= flow["cta"][1] + 1, (kind, flow)
        if flow["opts"]:
            assert len({round(box[1]) for box in flow["opts"]}) <= 2, (kind, "answers stand in one row or two")
            assert flow["opts"][0][1] > flow["top"][3], kind
        if kind in ("active_word", "meaning_guess"):
            shot(page, f"wide-{host}-{'shell' if shell else 'cards'}-{kind}-{size[0]}")
    assert page.failures == []


@pytest.mark.parametrize("shell", [False, True], ids=["cards", "shell"])
def test_a_new_word_hangs_on_a_scroll_and_a_question_is_asked_once(browser, shell):
    fixture, page = opened(browser, "pwa", shell=shell, width=1440, height=900)
    page.wait_for_function("window.HskWideLesson")
    ask = next(card for card in cards("hanzi_choice", 1, 3, 8) if len(card["options"]) == 4)
    page.evaluate(START, [cards("active_word", 1)[0], ask])
    page.wait_for_selector("#nwinfo.on")
    scroll, info = page.locator(".nw-card").evaluate(BOX), page.locator("#nwinfo").evaluate(BOX)
    assert scroll[2] < 1440 * .46 < info[0] and scroll[1] > 0 and scroll[3] < 900 - 108
    assert page.locator(".fstage:visible, .nw-label:visible").count() == 1  # «Yangi so'z» once
    page.keyboard.press("Enter")
    page.wait_for_selector("#f-body>.opt")
    if not shell:
        # «… qaysi ieroglif?» already asks: the panda does not ask again beside it.
        assert page.locator("#f-body .qask").inner_text().rstrip()[-1] in "?:"
        assert not page.locator("#f-coach-bubble").is_visible()
    assert page.evaluate("getComputedStyle(document.querySelector('#f-body')).gridTemplateColumns").count("px") == 4
    assert page.failures == []


def test_a_slow_page_still_gets_the_keyboard(browser):
    """The head asks for the wide files, so they can run before the lesson's own markup has come."""
    html = (STATIC / "course-v3.html").read_bytes()
    cut = html.index(b'<nav class="nav" id="nav">')
    asked = threading.Event()

    class Slow(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            page = path == "/course-v3.html"
            found = STATIC / path.lstrip("/")
            body = html if page else found.read_bytes() if found.is_file() else b"{}"
            self.send_response(200 if page or found.is_file() else 404)
            self.send_header("Content-Type", mimetypes.guess_type(path)[0] or "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if page:
                self.wfile.write(body[:cut])
                self.wfile.flush()
                asked.wait(10)
                time.sleep(.7)  # the module has run by now
                body = body[cut:]
            self.wfile.write(body)
            if path.endswith("/course-wide-lesson.js"):
                asked.set()

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(f"http://127.0.0.1:{server.server_port}/course-v3.html?lang=uz&level=hsk1&onboarded=1", wait_until="domcontentloaded")
        assert asked.is_set()
        page.wait_for_function("window.HskWideLesson && window.HskCourseLandscape")
    finally:
        server.shutdown()
        server.server_close()


def test_the_keyboard_answers_hears_and_goes_on(browser):
    fixture, page = opened(browser, "pwa", shell=False, width=1440, height=900)
    page.wait_for_function("window.HskWideLesson")
    page.evaluate("window.__said = 0; window.speak = () => { __said++ }")
    ask, hear = cards("meaning_guess", 1)[0], cards("listening_choice", 1, 3, 8)[0]
    page.evaluate(START, [ask, hear, ask])
    page.wait_for_selector("#f-body>.opt")
    page.keyboard.press("9")  # there is no ninth answer
    page.keyboard.press("Control+1")
    assert page.locator("#f-bar.show").count() == 0
    page.keyboard.press(str(ask["correct_index"] + 1))
    page.wait_for_selector("#f-bar.show.ok")
    assert page.locator("#f-body .opt.sel").count() == 1
    page.keyboard.press("1")  # answered: another key changes nothing
    assert page.locator("#f-body .opt.sel, #f-body .opt.bad").count() == 1
    page.keyboard.press("Enter")
    page.wait_for_function("Flow.i === 1")
    page.wait_for_timeout(400)
    before = page.evaluate("__said")
    page.keyboard.press("Space")
    assert page.evaluate("__said") == before + 1
    # A window over the lesson keeps its own keys; Escape opens it and closes it.
    page.keyboard.press("Escape")
    page.wait_for_selector("#sheet.on")
    page.keyboard.press("1")
    assert page.locator("#f-bar.show").count() == 0
    page.keyboard.press("Escape")
    page.wait_for_selector("#sheet:not(.on)", state="attached")
    assert page.locator("#flow.on").count() == 1
    assert page.failures == []


@pytest.mark.parametrize("size", [(900, 700), (1440, 900)])
@pytest.mark.parametrize("shell", [False, True], ids=["cards", "shell"])
def test_the_ending_shows_the_celebration_beside_the_figures(browser, shell, size):
    fixture, page = opened(browser, "pwa", shell=shell, width=size[0], height=size[1])
    page.evaluate("Object.assign(Flow, {correct: 9, graded: 10, startedAt: Date.now() - 200000}); App.showLevelUp('lesson')")
    page.wait_for_selector("#levelup.on.mo-hy-on")
    page.wait_for_timeout(500)
    half = size[0] * .46
    hero = page.locator("#lu-stage :is(.mo-hy-top, .rs-top)").evaluate(BOX)
    assert [round(value) for value in hero] == [0, 0, round(half), size[1]]
    for part in ("#lu-stage h2", "#lu-stage .lu-rewards", "#lu-cta"):
        box = page.locator(part).first.evaluate(BOX)
        assert box[0] >= half and box[2] <= size[0] and box[3] <= size[1], (part, box)
    shot(page, f"wide-ending-{'shell' if shell else 'cards'}-{size[0]}")
    page.locator("#lu-cta").click()
    page.wait_for_selector("#levelup:not(.on)", state="attached")
    assert page.failures == []


# ---- practice

@pytest.mark.parametrize("host", HOSTS)
@pytest.mark.parametrize("shell", [False, True], ids=["cards", "shell"])
def test_practice_pages_use_the_window(browser, host, shell):
    fixture, page = opened(browser, host, shell=shell, width=1280, height=720)
    page.route("**/feedback/**", lambda route: route.fulfill(json={"ok": False}))
    for kind in ("recognition", "pronunciation", "memorize", "test", "mistakes"):
        page.evaluate("k => RESOURCE.openPractice('/course_v3_' + k + '.html?lang=uz&level=hsk1')", kind)
        frame = practice(page, kind)
        shown(frame, kind)
        frame.wait_for_timeout(300)
        seen = frame.evaluate("""() => { const W = innerWidth, H = innerHeight, b = document.querySelector('.wrap').getBoundingClientRect();
          return {wrap: [b.left, b.right], wide: document.documentElement.scrollWidth, w: W, h: H,
            out: [...document.querySelectorAll('button,h1,h2,p')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 2 && (r.right > W + 1 || r.left < -1) }).map(e => e.className)} }""")
        assert seen["wrap"] == [0, seen["w"]] and seen["wide"] == seen["w"] == 1280 and seen["out"] == [], (kind, seen)
        if kind == "recognition":
            tiles = frame.locator(".tile").evaluate_all(f"all => all.map({BOX})")
            assert len({round(box[1]) for box in tiles}) == 1 and all(box[3] <= seen["h"] for box in tiles)
        if kind in ("test", "mistakes"):
            plate = frame.locator("#hub>.place, #content .cta").first.evaluate(BOX)
            rows = frame.locator("#ex-list .ex, #content .item").evaluate_all(f"all => all.map({BOX})")
            assert all(row[0] > plate[2] for row in rows) and plate[3] <= seen["h"], (kind, plate, rows[:2])
        shot(page, f"wide-{host}-{'shell' if shell else 'cards'}-{kind}")
        page.evaluate("RESOURCE.closePracticeFrame(document.querySelector('#pwa-practice-layer iframe').contentWindow)")
        page.wait_for_function("!document.querySelector('#pwa-practice-layer iframe')")
    assert page.failures == []


def shown(frame, kind):
    """Ready and on the screen: the frame waits hidden, with no size at all, until its page asks to be shown."""
    frame.wait_for_function(READY[kind])
    frame.wait_for_function("innerWidth > 0")


def practice(page, kind):
    """The practice frame: the PWA and Telegram serve the same file under two addresses."""
    page.wait_for_function("() => { const f = document.querySelector('#pwa-practice-layer iframe');"
                           " return f && f.contentWindow && f.contentWindow.HskPwaPracticeBoot; }")
    return page.locator("#pwa-practice-layer iframe").element_handle().content_frame()


CUT = """selector => { const H = innerHeight, out = [];
  for (const e of document.querySelectorAll(selector)) { const r = e.getBoundingClientRect();
    if (!r.width || !r.height || getComputedStyle(e).visibility === 'hidden' || e.closest('svg,[hidden]')) continue;
    let top = 0, bottom = H; for (let p = e.parentElement; p && p !== document.documentElement; p = p.parentElement)
      if (getComputedStyle(p).overflowY !== 'visible') { const q = p.getBoundingClientRect(); top = Math.max(top, q.top); bottom = Math.min(bottom, q.bottom) }
    if (r.top < top - 1 || r.bottom > bottom + 1) out.push(e.id || e.className || e.tagName) }
  return out }"""


@pytest.mark.parametrize("shell", [False, True], ids=["cards", "shell"])
def test_a_laptops_low_window_cuts_nothing(browser, shell):
    """1366x768 less the browser's own bars: every answer and button is in sight without a scroll."""
    fixture, page = opened(browser, "pwa", "ru", shell=shell, width=1366, height=640)
    page.wait_for_function("window.HskWideLesson")
    for kind, card in one_of_each().items():
        page.evaluate(START, [card, card])
        page.wait_for_timeout(300)
        # The shell's grammar button stands on the foot bar, outside the text it belongs to.
        assert [name for name in page.evaluate(CUT, "#flow :is(button,.opt,.qask,.big)") if name != "gnext"] == [], kind
        if page.locator("#gnext:visible").count():
            assert page.locator("#gnext").evaluate(BOX)[3] <= 640
    for kind in ("recognition", "pronunciation", "memorize", "test"):
        page.evaluate("k => RESOURCE.openPractice('/course_v3_' + k + '.html?lang=ru&level=hsk1')", kind)
        frame = practice(page, kind)
        shown(frame, kind)
        frame.wait_for_timeout(300)
        assert frame.evaluate(CUT, "button,.opt,.tile,.word,.py,.mn,.bigchar,.pcoach-bubble") == [], kind
        page.evaluate("RESOURCE.closePracticeFrame(document.querySelector('#pwa-practice-layer iframe').contentWindow)")
        page.wait_for_function("!document.querySelector('#pwa-practice-layer iframe')")
    assert page.failures == []


def test_a_test_question_and_a_mistakes_review_fit_the_window(browser):
    fixture, page = opened(browser, "pwa", shell=False, width=900, height=700)
    page.evaluate("RESOURCE.openPractice('/course_v3_test.html?lang=uz&level=hsk1')")
    frame = practice(page, "test")
    shown(frame, "test")
    frame.evaluate("""runExam({id: 'e', level: 'hsk1', questions: [{id: 'q', format: 'text_choice', section: 'reading',
      prompt: 'Tarjimani tanlang', sentence: '你好', options: ['Salom', 'Xayr', 'Rahmat', 'Kechirasiz']}]})""")
    frame.wait_for_selector("#exam.on .opt")
    boxes = frame.locator("#exam .opt").evaluate_all(f"all => all.map({BOX})")
    assert len({round(box[0]) for box in boxes}) == 2 and all(box[3] <= 700 for box in boxes)
    frame.evaluate("showHub()")  # back to the list: still two columns
    assert frame.evaluate("getComputedStyle(document.getElementById('hub')).display") == "grid"
    page.evaluate("RESOURCE.closePracticeFrame(document.querySelector('#pwa-practice-layer iframe').contentWindow)")
    page.wait_for_function("!document.querySelector('#pwa-practice-layer iframe')")
    page.evaluate("RESOURCE.openPractice('/course_v3_mistakes.html?lang=uz&level=hsk1')")
    frame = practice(page, "mistakes")
    shown(frame, "mistakes")
    frame.locator("#content button[onclick='startReview()']").click()
    frame.wait_for_selector("#review:not([hidden]) .rv-opt")
    frame.locator(".rv-opt").first.click()
    frame.wait_for_selector(".rv-foot button")
    seen = frame.evaluate(f"() => ['.rv-top', '.pcoach-dock', '.rv-opts', '.rv-foot button'].map(s => ({BOX})(document.querySelector(s)))")
    assert seen[0][3] <= seen[1][1] and seen[1][3] <= seen[2][1] and seen[2][3] <= seen[3][1] and seen[3][3] <= 700, seen
    assert page.failures == []


# ---- the Pro window

@pytest.mark.parametrize("size", [(1366, 640), (1440, 900)])
def test_the_pro_window_shows_the_offer_beside_the_panda(browser, size):
    fixture, page = opened(browser, "pwa", shell=False, width=size[0], height=size[1])
    page.route("**/api/v3/pwa/subscription/overview**", lambda route: route.fulfill(json=_regional_overview()))
    page.evaluate("openLimitPro('v3_locked_lesson')")
    page.wait_for_selector("#hsk-inline-pro .hip-plan:not(.hip-skeleton) .price")
    page.wait_for_selector("#hsk-inline-pro .hip-panda svg")
    page.wait_for_timeout(300)
    half = size[0] * .46
    panda = page.locator("#hsk-inline-pro .hip-panda").evaluate(BOX)
    assert panda[0] >= 0 and panda[2] <= half and panda[3] <= size[1]
    for part in (".hip-close", ".hip-title", ".hip-benefits", ".hip-plans", ".hip-actions .hip-primary", ".hip-actions .hip-secondary"):
        box = page.locator(f"#hsk-inline-pro {part}").first.evaluate(BOX)
        assert box[0] >= half and box[2] <= size[0] and box[1] >= 0 and box[3] <= size[1], (part, box)
    shot(page, f"wide-pro-{size[0]}")
    page.set_viewport_size({"width": 390, "height": 844})  # a phone keeps the panda over the title
    panda, title = (page.locator(f"#hsk-inline-pro {part}").evaluate(BOX) for part in (".hip-panda", ".hip-title"))
    assert panda[3] <= title[1] and title[0] < 195 < title[2]
    assert page.failures == []


# ---- the dictionary, ready phrases, the AI Voice call

def test_the_dictionary_keeps_its_list_beside_the_word(browser):
    page = static_page(browser, "/hsk-lugat.html", "hsk-lugat.html", (1440, 900), query="lang=uz&theme=light&embedded=1")
    page.wait_for_selector("#list .row")
    page.locator("#list .row").nth(3).click()
    listed, word = page.locator("#view-list").evaluate(BOX), page.locator("#view-detail").evaluate(BOX)
    assert listed[0] == 0 and listed[2] == word[0] and word[2] == 1440
    chosen = page.locator("#list .row[aria-current=true] .h").inner_text()
    assert page.locator("#detail-hanzi").inner_text() == chosen
    assert page.locator("#detail-hanzi").evaluate(BOX)[1] >= 0, "the word starts above the window"
    page.locator("#list .row").nth(5).click()  # the next word needs no way back
    assert page.locator("#detail-hanzi").inner_text() != chosen and page.locator("#list .row[aria-current=true]").count() == 1
    assert page.locator("#back-btn:visible").count() == 0
    shot(page, "wide-dictionary")
    # On a phone Back returns from the word to the list, as before.
    page.set_viewport_size({"width": 390, "height": 844})
    assert not page.locator("#view-list").is_visible()
    # WebKit tells a kept matchMedia about the new width with the next frame.
    page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    page.evaluate("HSKResourceBack()")
    page.locator("#view-list").wait_for()
    assert not page.locator("#view-detail").is_visible()
    assert page.failures == []


def test_ready_phrases_stand_in_columns(browser):
    page = static_page(browser, "/hsk-gaplar.html", "hsk-gaplar.html", (1440, 900), query="lang=uz&theme=light&embedded=1")
    page.wait_for_selector(".phrase .phrase-toggle")
    boxes = page.locator(".phrase").evaluate_all(f"all => all.slice(0, 6).map({BOX})")
    assert len({round(box[0]) for box in boxes}) == 3
    assert page.evaluate("document.documentElement.scrollWidth") == 1440
    page.locator(".phrase .phrase-toggle").first.click()
    assert page.locator(".phrase.is-open .translation").first.is_visible()
    shot(page, "wide-phrases")
    assert page.failures == []


def test_the_voice_call_takes_the_window(browser):
    page = static_page(browser, "/voice-review.html", "iphone-pwa-voice.html", (1440, 900))
    app = page.locator("#app").evaluate(BOX)
    assert app == [0, 0, 1440, 900]
    page.evaluate("document.getElementById('app').classList.add('chat')")
    page.wait_for_timeout(200)
    orb, talk, foot = (page.locator(name).evaluate(BOX) for name in ("#orb", "#dialogue", ".footer"))
    assert orb[2] < talk[0] and talk[3] <= foot[1] and foot[3] <= 900, (orb, talk, foot)
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(200)
    assert page.locator("#dialogue").evaluate(BOX)[2] <= 390
    assert page.failures == []


def test_the_files_are_the_ones_the_lesson_data_expects():
    """The keyboard counts answers by their place; no lesson card has more than nine."""
    counts = [len(card.get("options") or []) for number in (1, 3, 8) for section in lesson(number)["sections"] for card in section["cards"]]
    assert max(counts) <= 9 and json.dumps(counts)
