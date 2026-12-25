"""Task 2.8: the panda only for a slow session start; skeletons for the hubs.

Chromium or WebKit (PWA_E2E_ENGINE), with the production-like course document
and the practice pages served the way app/api/pwa_auth.py serves them.

- Recognition, Pronunciation and Memorize: for the first 300 ms the course
  shows only Back. A page ready by then opens with no panda; otherwise the
  panda appears at 300 ms and stays at least 300 ms. Starts inside an open
  page (again, retry, an exam, a review) follow the same rule.
- Test and Mistakes centres: no panda. Until the child paints, the course
  draws the hub's first viewport (title and Back at once, bars after 150 ms);
  the Mistakes list loads under row placeholders, not a spinner.
- One loader at a time: the course entry and the child's loader are never
  on screen together.
- Lesson entry: both web hosts pass 300/300 to the existing component
  (NXT-019); the component's own default stays at once, 720 ms minimum.
"""
import ast
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import sync_playwright

from tests.e2e.test_pwa_learning_parity import ORIGIN, STATIC
from tests.e2e.test_pwa_screen_alignment import ScreenPage

ROOT = Path(__file__).resolve().parents[2]
PAGES = {kind: f"course_v3_{kind}.html" for kind in ("recognition", "pronunciation", "memorize", "test", "mistakes")}
GATE = "/api/v3/pwa/practice/daily-gate"
LIST = "/api/v3/pwa/mistakes"
EXAM = "/api/v3/pwa/exams/start"
REVIEW = "/api/v3/pwa/mistakes/review/start"
# The first usable state of each page (the lab's PRACTICE_READY).
# `child` returns before the page's own script ran, so a list may not be there yet when it is asked for.
READY = {
    "recognition": "typeof quiz !== 'undefined' && quiz.length > 0 && document.querySelectorAll('.tile').length === 4",
    "pronunciation": "typeof list !== 'undefined' && list.length > 0 && document.getElementById('ctrl').style.display === 'flex'",
    "memorize": "typeof deck !== 'undefined' && deck.length > 0 && document.querySelector('#body').innerText !== '…'",
    "test": "document.querySelectorAll('#ex-list .ex').length > 0",
    "mistakes": "!!document.querySelector('#content .item')",
}


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        instance = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        yield instance
        instance.close()


@pytest.fixture(autouse=True)
def close_contexts(browser):
    yield
    for context in list(browser.contexts):
        context.close()


def messages(lang):
    return json.loads((ROOT / f"localization/ui/{lang}/course.json").read_text(encoding="utf-8"))["messages"]


def inline_pro_html():
    tree = ast.parse((ROOT / "app/api/pwa_auth.py").read_text(encoding="utf-8"))
    value = next(node.value for node in tree.body if isinstance(node, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == "_PWA_INLINE_PRO_HTML" for t in node.targets))
    return ast.literal_eval(value.func.value).encode("utf-8")


class PracticePage(ScreenPage):
    """ScreenPage plus the five practice pages and their APIs; any path can be held or failed."""

    def __init__(self, language="uz"):
        super().__init__(language)
        self.hold = set()
        self.held = {}
        self.fail = set()
        self.requests = []

    def serve(self, route):
        path = urlsplit(route.request.url).path
        self.requests.append(path)
        if path in self.hold:
            self.held.setdefault(path, []).append(route)
        elif path in self.fail:
            route.abort()
        else:
            self.answer(path, route)

    def answer(self, path, route):
        kind = path.rsplit("/", 1)[-1]
        if path.startswith("/iphone-pwa/practice/") and kind in PAGES:
            source = (STATIC / PAGES[kind]).read_bytes()
            # As the route: the shared checkout presentation, then the sheet.
            presentation = b"" if b"/hsk-subscription-presentation.js?" in source else \
                b'<script src="/course_v3_data/hsk-subscription-presentation.js?v=e2e"></script>\n'
            route.fulfill(content_type="text/html; charset=utf-8",
                          body=source.replace(b"</body>", presentation + inline_pro_html() + b"</body>", 1),
                          headers={"X-Frame-Options": "SAMEORIGIN", "Content-Security-Policy": "frame-ancestors 'self'"})
        elif path == "/api/v3/pwa/practice/profile":
            route.fulfill(json={"ok": True, "level": "hsk1", "completed_lessons": 40})
        elif path == GATE:
            route.fulfill(json={"ok": True, "allowed": True})
        elif path == "/api/v3/pwa/practice/words":
            route.fulfill(json={"ok": True, "words": [{"zh": "你", "kind": "new", "box": 0},
                                                      {"zh": "好", "kind": "new", "box": 0}]})
        elif path in ("/api/v3/pwa/practice/report", "/api/v3/clientlog"):
            route.fulfill(json={"ok": True})
        elif path == "/api/v3/tts":
            route.fulfill(path=str(STATIC / "audio/tts_fallback/nihao-cc-by-sa.mp3"), content_type="audio/mpeg")
        elif path == EXAM:
            # No exam to build here: the start fails and the page shows its own empty state.
            route.fulfill(status=503, json={"ok": False})
        elif path == REVIEW:
            route.fulfill(status=403, json={"ok": False, "error": "free_feature_limit_reached"})
        else:
            super().serve(route)

    def release(self, path):
        self.hold.discard(path)
        for route in self.held.pop(path, []):
            self.answer(path, route)


# Samples every frame in the course page: what the learner can see.
PROBE_JS = """() => {
  const P = window.__p = {panda: [], loader: [], revealed: null, both: 0, together: 0};
  const shown = el => {
    if (!el || !el.isConnected) return false;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const s = n.ownerDocument.defaultView.getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity) < 0.05) return false;
    }
    return true;
  };
  let panda = false, loader = false;
  (function tick() {
    const layer = document.getElementById('pwa-practice-layer'), now = Date.now();
    if (layer) {
      const entry = layer.querySelector('.pwa-practice-entry'), frame = layer.querySelector('iframe');
      const entryOn = !!entry && !entry.hidden, frameOn = !!frame && !frame.hidden;
      const p = entryOn && [...entry.querySelectorAll('.hsk-study-preparing-panda')].some(shown);
      let l = false;
      if (frameOn) try { l = shown(frame.contentDocument.getElementById('hsk-pwa-practice-loader')); } catch (e) {}
      if (entryOn && frameOn) P.both++;
      if (entryOn && l) P.together++;
      if (p !== panda) { P.panda.push([p, now]); panda = p; }
      if (l !== loader) { P.loader.push([l, now]); loader = l; }
      if (frameOn && P.revealed === null) P.revealed = now;
    }
    requestAnimationFrame(tick);
  })();
}"""


def probe(page):
    return page.evaluate("window.__p")


SAMPLING_SLACK_MS = 100


def first_on(events):
    return next((t for on, t in events if on), None)


def first_off_after(events, start):
    return next((t for on, t in events if not on and t >= start), None)


def open_practice(fixture, browser, kind, width=390):
    page = fixture.open(browser, width)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.evaluate(PROBE_JS)
    opened = page.evaluate(
        "k => { const t = Date.now(); RESOURCE.openPractice('/course_v3_' + k + '.html?lang=' + LANG + '&level=hsk1'); return t; }",
        kind)
    return page, opened, errors


def child(page, kind):
    page.wait_for_function("() => { const f = document.querySelector('#pwa-practice-layer iframe');"
                           " return f && f.contentWindow && f.contentWindow.HskPwaPracticeBoot; }")
    return page.frame(url=lambda url: f"/iphone-pwa/practice/{kind}" in url)


def wait_revealed(page):
    page.wait_for_function("window.__p.revealed !== null")


def assert_one_loader(page):
    p = probe(page)
    assert p["both"] == 0 and p["together"] == 0, p


# ----------------------------------------------------------------- word pages

@pytest.mark.parametrize("kind", ["recognition", "pronunciation", "memorize"])
def test_a_slow_word_start_shows_the_panda_after_300_ms_for_at_least_300_ms(browser, kind):
    fixture = PracticePage()
    fixture.hold.add(GATE)
    page, opened, errors = open_practice(fixture, browser, kind)
    page.wait_for_function("window.__p.panda.some(e => e[0])")
    frame = child(page, kind)
    page.wait_for_timeout(50)
    fixture.release(GATE)
    wait_revealed(page)
    frame.wait_for_function(READY[kind])
    p = probe(page)
    shown_at = first_on(p["panda"])
    assert shown_at - opened >= 299, p
    assert p["revealed"] - shown_at >= 290, p  # the panda stays at least 300 ms (one frame of sampling)
    assert first_on(p["loader"]) is None, "the child's own loader never shows on the first open"
    assert_one_loader(page)
    assert errors == []


def test_a_word_start_follows_the_rule_whatever_its_speed_and_a_ready_page_shows_no_panda(browser):
    fixture = PracticePage()
    page, opened, errors = open_practice(fixture, browser, "recognition")
    frame = child(page, "recognition")
    wait_revealed(page)
    frame.wait_for_function(READY["recognition"])
    page.wait_for_timeout(100)
    p = probe(page)
    shown_at = first_on(p["panda"])
    if shown_at is None:
        # A fast start; the probe sees the reveal on the next frame, which a slow runner draws late.
        assert p["revealed"] - opened < 300 + SAMPLING_SLACK_MS, p
    else:
        assert shown_at - opened >= 299 and p["revealed"] - shown_at >= 290, p
    assert_one_loader(page)
    # Again, inside the open page: the gate answers at once, so nothing new is drawn.
    frame.evaluate("replay()")
    frame.wait_for_function(READY["recognition"])
    page.wait_for_timeout(400)
    p = probe(page)
    assert first_on(p["loader"]) is None, p
    # Again with a held gate: the page stays under a transparent loader, then the panda.
    fixture.hold.add(GATE)
    started = frame.evaluate("() => { const t = Date.now(); replay(); return t; }")
    page.wait_for_timeout(150)
    state = frame.evaluate("""() => { const o = document.getElementById('hsk-pwa-practice-loader');
      return {waiting: o.classList.contains('is-waiting'), hidden: o.hidden,
              opacity: getComputedStyle(o).opacity, tiles: document.querySelectorAll('.tile').length}; }""")
    assert state == {"waiting": True, "hidden": False, "opacity": "0", "tiles": 4}, state
    page.wait_for_function("window.__p.loader.some(e => e[0])")
    fixture.release(GATE)
    frame.wait_for_function(READY["recognition"] + " && document.getElementById('hsk-pwa-practice-loader').hidden")
    page.wait_for_timeout(50)
    p = probe(page)
    on = first_on(p["loader"])
    off = first_off_after(p["loader"], on)
    assert on - started >= 299 and off - on >= 290, p
    assert_one_loader(page)
    assert errors == []


def test_pronunciation_again_keeps_the_finished_screen_until_the_new_start(browser):
    fixture = PracticePage()
    page, _, errors = open_practice(fixture, browser, "pronunciation")
    frame = child(page, "pronunciation")
    frame.wait_for_function(READY["pronunciation"])
    fixture.hold.add(GATE)
    frame.evaluate("""() => { document.getElementById('ctrl').style.display = 'none';
      document.getElementById('done').classList.add('on'); replay(); }""")
    page.wait_for_timeout(150)
    assert frame.evaluate("document.getElementById('done').classList.contains('on')"), \
        "the finished screen stays under the transparent loader"
    page.wait_for_function("window.__p.loader.some(e => e[0])")
    fixture.release(GATE)
    frame.wait_for_function(READY["pronunciation"] + " && !document.getElementById('done').classList.contains('on')")
    assert_one_loader(page)
    assert errors == []


def test_an_unheard_try_is_not_counted_against_the_word(browser):
    fixture = PracticePage()
    page, _, errors = open_practice(fixture, browser, "pronunciation")
    frame = child(page, "pronunciation")
    frame.wait_for_function(READY["pronunciation"])
    answer = """answer => { window.pronunciationUpload = () => Promise.resolve({ok: true, json: () => Promise.resolve(answer)});
      chunks = [new Blob([new Uint8Array(2000)])]; mediaRecorder = {mimeType: 'audio/webm', state: 'inactive'}; onStopped(); }"""
    for _ in range(4):
        frame.evaluate(answer, {"ok": True, "score": 0, "passed": False, "unclear": True, "heard": ""})
        frame.wait_for_function("!busy")
    assert frame.evaluate("[tries, RESULTS.length, document.getElementById('fb').textContent]") == [0, 0, ""]
    frame.evaluate(answer, {"ok": True, "score": 50, "passed": False, "heard": "卖"})
    frame.wait_for_function("tries === 1")
    assert errors == []


def test_the_boot_fallback_offers_retry_after_20_s_and_retry_recovers(browser):
    fixture = PracticePage()
    fixture.hold.add(GATE)
    page, _, errors = open_practice(fixture, browser, "recognition")
    frame = child(page, "recognition")
    page.wait_for_timeout(19000)
    assert frame.evaluate("document.querySelectorAll('#hsk-pwa-practice-loader button').length") == 0, \
        "not before 20 s"
    frame.wait_for_selector("#hsk-pwa-practice-loader .hsk-pwa-practice-retry", timeout=3000)
    copy = messages("uz")
    texts = frame.evaluate("[...document.querySelectorAll('#hsk-pwa-practice-loader p, "
                           "#hsk-pwa-practice-loader button')].map(e => e.textContent)")
    assert texts == [copy["practiceGateError.body"], copy["practiceGateError.retry"], copy["practiceGate.back"]]
    wait_revealed(page)
    stale = fixture.held.pop(GATE, [])
    fixture.hold.discard(GATE)
    frame.click("#hsk-pwa-practice-loader .hsk-pwa-practice-retry")
    page.wait_for_function("() => { const f = document.querySelector('#pwa-practice-layer iframe');"
                           " try { return f.contentWindow.quiz && f.contentWindow.quiz.length > 0"
                           " && f.contentDocument.querySelectorAll('.tile').length === 4; } catch (e) { return false; } }")
    assert_one_loader(page)
    for route in stale:
        route.abort()
    assert errors == []


# ----------------------------------------------------------------------- hubs

COVER = "#pwa-practice-layer .pc-hub"
# Words a learner can read: no transparent, hidden or zero-opacity text.
VISIBLE_TEXT_JS = """sel => {
  const root = document.querySelector(sel); if (!root) return null;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), out = [];
  const seen = el => {
    for (let n = el; n && n !== root.parentElement; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity) === 0) return false;
    }
    const c = getComputedStyle(el).color;
    return !(c === 'transparent' || /rgba\\([^)]*,\\s*0\\)$/.test(c));
  };
  while (walker.nextNode()) {
    const node = walker.currentNode, el = node.parentElement;
    if (!node.textContent.trim() || el.closest('.resource-cover-sr, .mk-skel-sr')) continue;
    const box = el.getBoundingClientRect();
    if (box.width && box.height && seen(el)) out.push(node.textContent.trim());
  }
  return out;
}"""
# Animations a learner could see. Reduced motion shortens every transition to
# 0.01 ms in the course CSS; those are not motion.
MOVING_JS = """s => document.querySelector(s).getAnimations({subtree: true})
  .filter(a => Number(a.effect.getComputedTiming().duration) > 1).length"""
# Boxes relative to a root's own origin (the cover's entry, or the child's viewport).
BOXES_JS = """([root, selectors]) => {
  const scope = root ? document.querySelector(root) : document.documentElement;
  const o = root ? scope.getBoundingClientRect() : {x: 0, y: 0}, out = {};
  for (const [name, selector] of Object.entries(selectors))
    out[name] = [...scope.querySelectorAll(selector)].slice(0, 3).map(el => {
      const b = el.getBoundingClientRect(); return [b.x - o.x, b.y - o.y, b.width, b.height]; });
  return out;
}"""
# name -> (cover selector, child selector, compared box fields, count)
PARTS = {
    "test": {
        "back": (".pc-top .pwa-practice-back", ".top .ix", (0, 1, 2, 3), 1),
        "title": (".pc-title", "h1", (0, 1, 3), 1),
        "sub": (".pc-text:not(.is-head)", "#t-sub", (0, 1, 2, 3), 1),
        "place": (".pc-place", "#hub .place", (0, 1, 2, 3), 1),  # NXT-019 7.4
        "head": (".pc-text.is-head", "#ex-head", (0, 1, 2, 3), 1),
        "card": (".pc-card", "#ex-list .ex", (0, 1, 2), 1),
    },
    "mistakes": {
        "back": (".pc-top .pwa-practice-back", ".top .ix", (0, 1, 2, 3), 1),
        "title": (".pc-title", "h1", (0, 1, 3), 1),
        "sub": (".pc-text", "#m-sub", (0, 1, 2, 3), 1),
        "cta": (".pc-cta", "#content .cta", (0, 1, 2, 3), 1),
        "chips": (".pc-chips", "#content .chips", (0, 1, 2), 1),
        "rows": (".pc-row", "#content .item", (0, 1, 2, 3), 3),
    },
}
TITLES = {"test": "testHub.title", "mistakes": "mistakesPage.title"}


def assert_close(label, parts, parent, child_boxes, tolerance=8):
    for name, (_, _, fields, count) in parts.items():
        got, want = parent[name][:count], child_boxes[name][:count]
        assert len(got) == len(want) == count, (label, name, got, want)
        for a, b in zip(got, want):
            for i in fields:
                assert abs(a[i] - b[i]) <= tolerance, (label, name, a, b)


@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
@pytest.mark.parametrize("width", [320, 390, 430])
def test_the_hub_cover_is_the_hub_first_viewport_with_no_panda(browser, language, width):
    fixture = PracticePage(language)
    copy = messages(language)
    page = fixture.open(browser, width)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.evaluate(PROBE_JS)
    for kind in ("test", "mistakes"):
        path = f"/iphone-pwa/practice/{kind}"
        fixture.hold.add(path)
        page.evaluate("k => RESOURCE.openPractice('/course_v3_' + k + '.html?lang=' + LANG + '&level=hsk1')", kind)
        page.locator(f"{COVER}.is-bars").wait_for()
        assert page.evaluate(VISIBLE_TEXT_JS, COVER) == [copy[TITLES[kind]]], "title only, no loading text"
        assert page.locator(f"{COVER} .pwa-practice-back svg path").count() == 1
        assert page.locator(f"{COVER} .resource-cover-sr").text_content() == copy["resourceFrame.loading"]
        # The fixture runs under reduced motion: the same timing, no pulse.
        assert page.evaluate(MOVING_JS, COVER) == 0
        parent = page.evaluate(BOXES_JS, ["#pwa-practice-layer .pwa-practice-entry",
                                          {k: v[0] for k, v in PARTS[kind].items()}])
        entry = page.locator("#pwa-practice-layer .pwa-practice-entry").bounding_box()
        fixture.release(path)
        frame = child(page, kind)
        wait_revealed(page)
        frame.wait_for_function(READY[kind])
        frame_box = page.locator("#pwa-practice-layer iframe").bounding_box()
        assert abs(frame_box["x"] - entry["x"]) <= 1 and abs(frame_box["y"] - entry["y"]) <= 1
        child_boxes = frame.evaluate(BOXES_JS, [None, {k: v[1] for k, v in PARTS[kind].items()}])
        assert_close(f"{kind}-{language}-{width}", PARTS[kind], parent, child_boxes)
        assert frame.locator(".top button.ix svg path").first.is_visible()
        p = probe(page)
        assert first_on(p["panda"]) is None and first_on(p["loader"]) is None, p
        assert_one_loader(page)
        page.evaluate("RESOURCE.practiceBack()")
        page.wait_for_function("!document.getElementById('pwa-practice-layer')")
        page.evaluate("window.__p.revealed = null")
    assert errors == []


def test_hub_back_and_title_are_there_at_once_and_the_bars_wait_150_ms(browser):
    fixture = PracticePage()
    fixture.hold.add("/iphone-pwa/practice/test")
    page = fixture.open(browser, 390)
    first = page.evaluate("""() => { RESOURCE.openPractice('/course_v3_test.html?lang=' + LANG);
      const c = document.querySelector('#pwa-practice-layer .pc-hub');
      return {bars: c.classList.contains('is-bars'), title: c.querySelector('.pc-title').textContent,
              back: !!c.querySelector('.pwa-practice-back'),
              opacity: getComputedStyle(c.querySelector('.resource-cover-bars')).opacity}; }""")
    assert first == {"bars": False, "title": messages("uz")["testHub.title"], "back": True, "opacity": "0"}
    page.locator(f"{COVER}.is-bars").wait_for()
    page.locator(f"{COVER} .pwa-practice-back").click()
    page.wait_for_function("!document.getElementById('pwa-practice-layer')")
    for route in fixture.held.pop("/iphone-pwa/practice/test", []):
        route.abort()


def test_a_hub_that_never_paints_shows_the_error_after_20_s_and_retry_recovers(browser):
    fixture = PracticePage()
    path = "/iphone-pwa/practice/test"
    fixture.hold.add(path)
    page = fixture.open(browser, 390)
    page.evaluate("RESOURCE.openPractice('/course_v3_test.html?lang=' + LANG + '&level=hsk1')")
    page.locator(f"{COVER}.is-bars").wait_for()
    page.wait_for_timeout(19000)
    assert page.locator(f"{COVER} .resource-cover-error").count() == 0, "not before 20 s"
    error = page.locator(f"{COVER} .resource-cover-error")
    error.wait_for(timeout=3000)
    copy = messages("uz")
    assert page.evaluate(VISIBLE_TEXT_JS, COVER) == [
        copy["testHub.title"], copy["courseLoadError.body"], copy["courseLoadError.btn"]]
    assert page.locator(f"{COVER} .resource-cover-bars").is_hidden()
    assert page.locator(f"{COVER} .pwa-practice-back").is_visible()
    stale = fixture.held.pop(path, [])
    fixture.hold.discard(path)
    error.locator("[data-practice-retry='test']").click()
    page.wait_for_function("!document.querySelector('#pwa-practice-layer iframe').hidden")
    child(page, "test").wait_for_function(READY["test"])
    assert fixture.requests.count(path) == 2
    for route in stale:
        route.abort()


def test_a_failed_hub_request_shows_the_error_and_retry_recovers(browser):
    fixture = PracticePage()
    path = "/iphone-pwa/practice/mistakes"
    fixture.fail.add(path)
    page = fixture.open(browser, 390)
    page.evaluate("RESOURCE.openPractice('/course_v3_mistakes.html?lang=' + LANG)")
    error = page.locator(f"{COVER} .resource-cover-error")
    error.wait_for(timeout=21000)
    fixture.fail.discard(path)
    error.locator("[data-practice-retry='mistakes']").click()
    page.wait_for_function("!document.querySelector('#pwa-practice-layer iframe').hidden")
    child(page, "mistakes").wait_for_function(READY["mistakes"])


SKELETON = {"cta": (".mk-skel .mk-cta", "#content .cta", (0, 1, 2, 3), 1),
            "chips": (".mk-skel .mk-chips", "#content .chips", (0, 1, 2), 1),
            "rows": (".mk-skel .mk-row", "#content .item", (0, 1, 2, 3), 3)}


@pytest.mark.parametrize("width", [320, 390, 430])
def test_the_mistakes_list_loads_under_row_placeholders_on_open_and_on_a_category(browser, width):
    fixture = PracticePage("ru")
    fixture.hold.add(LIST)
    page, _, errors = open_practice(fixture, browser, "mistakes", width)
    frame = child(page, "mistakes")
    wait_revealed(page)  # the placeholders are the child's first paint
    frame.wait_for_selector("#content .mk-skel")
    assert frame.locator("#content .ti-loader-2").count() == 0, "no spinner"
    assert frame.evaluate(VISIBLE_TEXT_JS, "#content") == [], "no visible loading text"
    assert frame.evaluate(MOVING_JS, "#content .mk-skel") == 0, "no pulse under reduced motion"
    placeholder = frame.evaluate(BOXES_JS, [None, {k: v[0] for k, v in SKELETON.items()}])
    fixture.release(LIST)
    frame.wait_for_function(READY["mistakes"])
    assert_close(f"skeleton-{width}", SKELETON, placeholder,
                 frame.evaluate(BOXES_JS, [None, {k: v[1] for k, v in SKELETON.items()}]))
    fixture.hold.add(LIST)
    frame.click("#content .chips button:not(.on)")
    frame.wait_for_selector("#content .mk-skel")
    assert frame.locator("#content .ti-loader-2").count() == 0
    fixture.release(LIST)
    frame.wait_for_function(READY["mistakes"])
    p = probe(page)
    assert first_on(p["panda"]) is None and first_on(p["loader"]) is None, p
    assert_one_loader(page)
    assert errors == []


# The exam start fails here, so the centre shows its empty state; a refused
# review opens the PWA's own Pro surface, which hides the loader (the bridge).
HUB_STARTS = {
    "test": ("#ex-list [onclick^='openExam(']", EXAM, "#empty.on"),
    "mistakes": ("#content button[onclick='startReview()']", REVIEW, "#hsk-inline-pro:not([hidden])"),
}


@pytest.mark.parametrize("held", [False, True], ids=["fast", "held"])
@pytest.mark.parametrize("kind", ["test", "mistakes"])
def test_a_session_start_in_a_hub_follows_the_300_ms_rule(browser, kind, held):
    start, api, done = HUB_STARTS[kind]
    fixture = PracticePage()
    page, _, errors = open_practice(fixture, browser, kind)
    frame = child(page, kind)
    wait_revealed(page)
    frame.wait_for_selector(start)
    if held:
        fixture.hold.add(api)
    clicked = frame.evaluate("s => { const t = Date.now(); document.querySelector(s).click(); return t; }", start)
    if held:
        page.wait_for_function("window.__p.loader.some(e => e[0])")
        fixture.release(api)
    frame.wait_for_selector(done)
    page.wait_for_timeout(400)
    p = probe(page)
    on = first_on(p["loader"])
    if held:
        assert on - clicked >= 299 and first_off_after(p["loader"], on) - on >= 290, p
    else:
        assert on is None, "an answer within 300 ms shows no panda"
    assert_one_loader(page)
    assert errors == []


# --------------------------------------------------------------- lesson entry

ENTRY_PAGE = (b"<!doctype html><html><head><meta name='viewport' content='width=device-width'>"
              b"<link rel='stylesheet' href='/assets/characters/hsk-lesson-presentation.css'></head><body>"
              b"<script src='/assets/characters/hsk-lesson-presentation.js'></script></body></html>")
# Starts an entry, calls reveal() at revealAt ms, and reports when the overlay
# became visible, when build() ran and when the overlay left the page.
ENTRY_JS = """([options, revealAt]) => new Promise(resolve => {
  const t0 = Date.now(), e = HSKLessonPresentation.beginLessonEntry(options), root = e.root;
  const r = {waiting: root.classList.contains('is-waiting'), opacity: getComputedStyle(root).opacity,
             shown: null, built: null, removed: null};
  (function tick() {
    if (r.shown === null && root.isConnected && !root.classList.contains('is-waiting')
        && Number(getComputedStyle(root).opacity) > 0.05) r.shown = Date.now() - t0;
    if (!root.isConnected) { r.removed = Date.now() - t0; resolve(r); return; }
    requestAnimationFrame(tick);
  })();
  setTimeout(() => e.reveal(() => { r.built = Date.now() - t0; }), revealAt);
})"""


@pytest.fixture(params=["no-preference", "reduce"])
def entry_page(browser, request):
    context = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion=request.param)
    page = context.new_page()

    def serve(route):
        path = urlsplit(route.request.url).path
        file = STATIC / path.lstrip("/")
        if path == "/entry":
            route.fulfill(content_type="text/html", body=ENTRY_PAGE)
        elif file.is_file():
            route.fulfill(path=str(file))
        else:
            route.fulfill(status=204, body="")
    page.route("**/*", serve)
    page.goto(ORIGIN + "/entry")
    return page


PWA_ENTRY = {"lang": "uz", "character": "panda", "showAfterMs": 300, "minVisibleMs": 300}


def test_pwa_lesson_entry_ready_within_300_ms_opens_with_no_panda(entry_page):
    r = entry_page.evaluate(ENTRY_JS, [PWA_ENTRY, 120])
    assert r["waiting"] is True and r["opacity"] == "0"
    assert r["shown"] is None, r
    assert 115 <= r["built"] < 300 and r["removed"] < 300, r


def test_pwa_lesson_entry_shows_the_panda_at_300_ms_for_at_least_300_ms(entry_page):
    r = entry_page.evaluate(ENTRY_JS, [PWA_ENTRY, 380])
    assert r["waiting"] is True
    assert 300 <= r["shown"] < 400, r
    assert r["built"] >= 598, r  # 300 + 300 (Date.now() has 1 ms steps)


def test_component_default_lesson_entry_shows_its_overlay_at_once_for_720_ms(entry_page):
    r = entry_page.evaluate(ENTRY_JS, [{"lang": "uz", "character": "panda"}, 50])
    assert r["waiting"] is False and r["opacity"] == "1"
    assert r["shown"] is not None and r["shown"] < 100, r
    assert r["built"] >= 718, r


def test_the_course_passes_the_rule_to_the_lesson_entry_on_both_hosts():
    source = (STATIC / "course-v3.html").read_text(encoding="utf-8")
    assert source.count('beginLessonEntry({lang:LANG,character:"panda",showAfterMs:300,minVisibleMs:300})') == 1
    assert source.count("beginLessonEntry(") == 1  # no host-specific second call


# NXT-019 7.4 (reverse gap): the PWA Test centre offers the placement test, as
# the Mini App does, through the verified-actor free-attempt gate.
@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
def test_pwa_placement_test_opens_through_the_pwa_gate(browser, language):
    fixture = PracticePage(language)
    gates = []
    answer = fixture.answer

    def record(path, route):
        if path == GATE:
            gates.append((route.request.post_data_json, route.request.headers.get("x-hsk-pwa-csrf")))
        answer(path, route)

    fixture.answer = record
    page, _, errors = open_practice(fixture, browser, "test")
    frame = child(page, "test")
    wait_revealed(page)
    frame.wait_for_function(READY["test"])
    copy = messages(language)
    place = frame.locator("#hub .place")
    assert place.is_visible()
    assert frame.locator("#p-title").inner_text() == copy["testHub.pTitle"]
    place.locator("button").click()
    frame.wait_for_selector("#placement.on .opt")
    assert len(gates) == 1
    payload, csrf = gates[0]
    assert payload["feature"] == "placement" and set(payload) == {"feature", "ref"}
    assert csrf, "the PWA gate is CSRF-protected"
    assert errors == []


def test_pwa_placement_used_attempt_shows_the_limit_not_an_empty_state(browser):
    fixture = PracticePage("uz")
    answer = fixture.answer

    def refuse(path, route):
        if path == GATE:
            route.fulfill(status=403, json={"ok": False, "error": "free_feature_limit_reached",
                                            "limit_text": ""})
        else:
            answer(path, route)

    fixture.answer = refuse
    page, _, errors = open_practice(fixture, browser, "test")
    frame = child(page, "test")
    wait_revealed(page)
    frame.wait_for_function(READY["test"])
    frame.locator("#hub .place button").click()
    page.wait_for_function("() => { const f = document.querySelector('#pwa-practice-layer iframe');"
                           " const d = f && f.contentDocument; return !!d && (!!d.querySelector('#empty.on')"
                           " || !!document.querySelector('#hsk-inline-pro:not([hidden])')"
                           " || !!d.querySelector('#hsk-inline-pro:not([hidden])')); }")
    assert frame.locator("#empty.on").count() == 0, "a used attempt is a limit, not a failure"
    assert frame.locator("#placement.on").count() == 0
    assert errors == []


# NXT-019 (package 3): the real course sends its own limits to the inline Pro
# sheet from the shared course code (openLimitPro), never to a second paywall.
@pytest.mark.parametrize("invoke", ["App.openPaywall('lockedLesson')", "App.goPay('v3_recognition_limit')"])
def test_real_course_limits_open_the_inline_pro_sheet(browser, invoke):
    fixture = PracticePage("ru")
    page = fixture.open(browser, 390)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.evaluate(invoke)
    sheet = page.locator("#hsk-inline-pro")
    sheet.wait_for(state="visible")
    assert page.locator(".caa-ov.limit.on").count() == 0
    assert page.locator("#paywall.on").count() == 0
    assert page.locator("#pwa-checkout-layer").count() == 0, "a limit is not a checkout navigation"
    sheet.locator(".hip-close").click()
    sheet.wait_for(state="hidden")
    assert errors == []
