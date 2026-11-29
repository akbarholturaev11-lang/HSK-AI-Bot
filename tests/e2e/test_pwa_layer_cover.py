"""Task 2.4: the PWA Dictionary and Phrases layers open under a skeleton cover.

Chromium or WebKit (PWA_E2E_ENGINE), with the production-like course document
and the layer pages built the way app/api/pwa_auth.py builds them: the
Telegram SDK removed and the first-paint signal added. Until the child page
paints, the course shows the real title (Dictionary), a working Back and,
after 150 ms, bars at the child's own positions. It never shows a loading
text. After 20 s without the child, it shows the existing error with Retry.
"""
import ast
import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from tests.e2e.test_pwa_installed_trial import browser  # noqa: F401  (fixture)
from tests.e2e.test_pwa_learning_parity import STATIC
from tests.e2e.test_pwa_screen_alignment import ScreenPage

ROOT = Path(__file__).resolve().parents[2]
LAYERS = {"dict": ("/iphone-pwa/dictionary", "hsk-lugat.html"),
          "phrases": ("/iphone-pwa/phrases", "hsk-gaplar.html")}
UZ = json.loads((ROOT / "localization/ui/uz/course.json").read_text(encoding="utf-8"))["messages"]
SDK = "/assets/telegram-web-app.js"


def pwa_constants():
    tree = ast.parse((ROOT / "app/api/pwa_auth.py").read_text(encoding="utf-8"))
    return {target.id: ast.literal_eval(node.value) for node in tree.body
            if isinstance(node, ast.Assign) for target in node.targets
            if isinstance(target, ast.Name)
            and target.id in ("_PWA_LAYER_READY_SCRIPT", "_PWA_TELEGRAM_SDK_SCRIPT")}


def layer_document(name):
    """The PWA layer response, rebuilt from the route's own constants."""
    constants = pwa_constants()
    source = (STATIC / name).read_bytes()
    sdk = constants["_PWA_TELEGRAM_SDK_SCRIPT"]
    assert source.count(sdk) == 1 and source.count(b"</body>") == 1
    return source.replace(sdk, b"", 1).replace(
        b"</body>", constants["_PWA_LAYER_READY_SCRIPT"] + b"</body>", 1)


# A page that paints at once: only the signal and the element the cover checks.
FAST_CHILD = b"<!doctype html><html><body><div id='list'>.</div></body></html>"


class LayerPage(ScreenPage):
    def __init__(self, language="uz"):
        super().__init__(language)
        self.mode = {}  # layer path -> "hold", "fail" or "fast"
        self.held = []
        self.hold_catalog = False
        self.catalog_held = []
        self.layer_requests = []
        self.sdk_requests = []

    def serve(self, route):
        path = urlsplit(route.request.url).path
        layer = next((key for key, (url, _) in LAYERS.items() if url == path), None)
        if path == SDK:
            self.sdk_requests.append(route.request.url)
        if layer:
            self.layer_requests.append(path)
            mode = self.mode.get(layer)
            if mode == "hold":
                self.held.append((layer, route))
            elif mode == "fail":
                route.abort()
            else:
                self.fulfill_layer(layer, route)
        elif path.endswith("/ready-phrases-v1.json") and self.hold_catalog:
            self.catalog_held.append(route)
        else:
            super().serve(route)

    def fulfill_layer(self, layer, route):
        body = FAST_CHILD.replace(b"</body>", pwa_constants()["_PWA_LAYER_READY_SCRIPT"] + b"</body>") \
            if self.mode.get(layer) == "fast" else layer_document(LAYERS[layer][1])
        route.fulfill(content_type="text/html; charset=utf-8", body=body, headers={
            "X-Frame-Options": "SAMEORIGIN", "Content-Security-Policy": "frame-ancestors 'self'"})

    def release(self):
        held, self.held = self.held, []
        for layer, route in held:
            self.mode.pop(layer, None)
            self.fulfill_layer(layer, route)


def open_layer(fixture, browser, width, layer):
    page = fixture.open(browser, width)
    page.locator('#nav [data-s="mashq"]').click()
    page.evaluate("k => RESOURCE.open(k)", layer)
    page.locator(f"#resource-{layer}").wait_for(state="visible")
    return page


def cover(layer):
    return f"#resource-{layer} .resource-cover"


# Visible words in the cover; the Back arrow is an icon and its name is its aria-label.
VISIBLE_TEXT_JS = """sel => {
  const root = document.querySelector(sel); if (!root || root.hidden) return null;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); const out = [];
  while (walker.nextNode()) {
    const node = walker.currentNode, el = node.parentElement;
    if (!node.textContent.trim() || el.closest('.resource-cover-sr, .resource-cover-back')) continue;
    const box = el.getBoundingClientRect(), style = getComputedStyle(el);
    if (box.width && box.height && style.visibility !== 'hidden' && Number(style.opacity) > 0)
      out.push(node.textContent.trim());
  }
  return out;
}"""

BOXES_JS = """([root, selectors]) => {
  const scope = root ? document.querySelector(root) : document;
  const out = {};
  for (const [name, selector] of Object.entries(selectors)) {
    out[name] = [...scope.querySelectorAll(selector)].slice(0, 3).map(el => {
      const b = el.getBoundingClientRect(); return [b.x, b.y, b.width, b.height];
    });
  }
  return out;
}"""

COVER_PARTS = {
    "dict": {"back": ".resource-cover-back", "title": ".resource-cover-title",
             "field": ".resource-cover-field", "row": ".resource-cover-row"},
    "phrases": {"back": ".resource-cover-back", "field": ".resource-cover-field",
                "row": ".resource-cover-row", "text": ".resource-cover-row .rc-a",
                "actions": ".resource-cover-row .rc-d"},
}
CHILD_PARTS = {
    "dict": {"back": "#list-back-btn", "title": "#hero-title",
             "field": "#search-row .search-wrap", "row": "#list .row"},
    "phrases": {"back": "#back", "field": ".search", "row": "#list .phrase-skeleton",
                "text": "#list .phrase-skeleton-text", "actions": "#list .phrase-skeleton-actions"},
}


def assert_same_geometry(layer, parent, child):
    """The header and the first three rows agree within 2 px."""
    for name, boxes in parent.items():
        assert len(boxes) == len(child[name]) == (1 if name in ("back", "title", "field") else 3), name
        for got, want in zip(boxes, child[name]):
            # A title is text: its left edge and line box line up, its width is the text's own.
            compared = (0, 1, 3) if name == "title" else (0, 1, 2, 3)
            for i in compared:
                assert abs(got[i] - want[i]) <= 2, (layer, name, got, want)


def wait_revealed(page, layer):
    page.wait_for_function("sel => { const c = document.querySelector(sel); return c && c.hidden; }",
                           arg=cover(layer))


@pytest.mark.parametrize("width", [320, 390, 430])
def test_dictionary_cover_is_the_child_first_viewport(browser, width):
    fixture = LayerPage()
    fixture.mode["dict"] = "hold"
    page = open_layer(fixture, browser, width, "dict")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.locator(f"{cover('dict')}.is-bars").wait_for()
    assert page.evaluate(VISIBLE_TEXT_JS, cover("dict")) == [UZ["dictionaryPage.title"]], "no loading text"
    assert page.locator(f"{cover('dict')} .resource-cover-sr").text_content() == UZ["resourceFrame.loading"]
    assert page.locator(cover("dict")).get_attribute("aria-busy") == "true"
    parent = page.evaluate(BOXES_JS, [cover("dict"), COVER_PARTS["dict"]])
    fixture.release()
    wait_revealed(page, "dict")
    frame = page.frame_locator("#resource-dict iframe")
    frame.locator("#list .row").first.wait_for()
    child = page.frame(url=lambda url: "/iphone-pwa/dictionary" in url).evaluate(
        BOXES_JS, [None, CHILD_PARTS["dict"]])
    assert_same_geometry("dict", parent, child)
    assert fixture.sdk_requests == []
    assert not errors


@pytest.mark.parametrize("width", [320, 390, 430])
def test_phrases_cover_hands_over_to_the_same_child_skeleton(browser, width):
    fixture = LayerPage()
    fixture.mode["phrases"] = "hold"
    fixture.hold_catalog = True
    page = open_layer(fixture, browser, width, "phrases")
    page.locator(f"{cover('phrases')}.is-bars").wait_for()
    assert page.evaluate(VISIBLE_TEXT_JS, cover("phrases")) == [], "no loading text"
    parent = page.evaluate(BOXES_JS, [cover("phrases"), COVER_PARTS["phrases"]])
    fixture.release()
    wait_revealed(page, "phrases")
    child_frame = page.frame(url=lambda url: "/iphone-pwa/phrases" in url)
    child_frame.wait_for_selector("#list .phrase-skeleton")
    child = child_frame.evaluate(BOXES_JS, [None, CHILD_PARTS["phrases"]])
    assert_same_geometry("phrases", parent, child)
    for route in fixture.catalog_held:
        route.fulfill(path=str(STATIC / "course_v3_data/ready-phrases-v1.json"),
                      content_type="application/json")
    child_frame.wait_for_selector("#list .phrase:not(.phrase-skeleton)")
    assert fixture.sdk_requests == []


def test_back_works_before_the_child_exists_and_bars_wait_150_ms(browser):
    fixture = LayerPage()
    fixture.mode["dict"] = "hold"
    page = fixture.open(browser, 390)
    page.locator('#nav [data-s="mashq"]').click()
    # Read the cover in the same task that creates it: title and Back are there, the bars are not.
    first = page.evaluate("""() => { RESOURCE.open('dict');
      const c = document.querySelector('#resource-dict .resource-cover');
      return {bars: c.classList.contains('is-bars'), title: !!c.querySelector('.resource-cover-title'),
              back: !!c.querySelector('.resource-cover-back'),
              opacity: getComputedStyle(c.querySelector('.resource-cover-bars')).opacity}; }""")
    assert first == {"bars": False, "title": True, "back": True, "opacity": "0"}
    page.locator(f"{cover('dict')}.is-bars").wait_for()
    page.locator(f"{cover('dict')} .resource-cover-back").click()
    page.wait_for_function("!document.getElementById('resourceov').classList.contains('on')")
    assert page.evaluate("SCREEN") == "mashq"
    fixture.release()


def test_a_fast_child_never_flashes_the_bars(browser):
    fixture = LayerPage()
    fixture.mode["phrases"] = "fast"
    page = fixture.open(browser, 390)
    page.locator('#nav [data-s="mashq"]').click()
    page.evaluate("""() => { window.__barsSeen = false; window.__coverMs = null;
      const box = document.getElementById('resourceov');
      new MutationObserver(() => {
        const c = box.querySelector('.resource-cover');
        if (c && !c.hidden && c.classList.contains('is-bars')) window.__barsSeen = true;
        if (c && c.hidden && window.__coverMs === null) window.__coverMs = performance.now() - window.__openedAt;
      }).observe(box, {subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'hidden']});
      window.__openedAt = performance.now(); RESOURCE.open('phrases'); }""")
    wait_revealed(page, "phrases")
    page.wait_for_timeout(300)
    revealed_ms = page.evaluate("window.__coverMs")
    # The fixture child paints well inside the 150 ms window on both engines.
    assert revealed_ms is not None and revealed_ms < 150, revealed_ms
    assert page.evaluate("window.__barsSeen") is False


def test_a_child_that_never_paints_shows_the_error_and_retry_recovers(browser):
    fixture = LayerPage()
    fixture.mode["dict"] = "hold"
    page = open_layer(fixture, browser, 390, "dict")
    page.locator(f"{cover('dict')}.is-bars").wait_for()
    page.wait_for_timeout(19000)
    assert page.locator(f"{cover('dict')} .resource-cover-error").count() == 0, "not before 20 s"
    error = page.locator(f"{cover('dict')} .resource-cover-error")
    error.wait_for(timeout=3000)
    assert error.locator("p").text_content() == UZ["courseLoadError.body"]
    retry = error.locator("[data-layer-retry='dict']")
    assert retry.text_content() == UZ["courseLoadError.btn"]
    assert page.evaluate(VISIBLE_TEXT_JS, cover("dict")) == [
        UZ["dictionaryPage.title"], UZ["courseLoadError.body"], UZ["courseLoadError.btn"]]
    assert page.locator(f"{cover('dict')} .resource-cover-bars").is_hidden()
    assert page.locator(f"{cover('dict')} .resource-cover-back").is_visible()
    held, fixture.held = fixture.held, []
    fixture.mode.pop("dict")
    retry.click()
    wait_revealed(page, "dict")
    page.frame_locator("#resource-dict iframe").locator("#list .row").first.wait_for()
    assert fixture.layer_requests.count("/iphone-pwa/dictionary") == 2
    for _, route in held:
        route.abort()


def test_a_failed_child_request_shows_the_error_at_once(browser):
    fixture = LayerPage()
    fixture.mode["phrases"] = "fail"
    page = open_layer(fixture, browser, 390, "phrases")
    error = page.locator(f"{cover('phrases')} .resource-cover-error")
    # The browser's own error page fires `load`, which is not our page.
    error.wait_for(timeout=21000)
    fixture.mode.pop("phrases")
    error.locator("[data-layer-retry='phrases']").click()
    wait_revealed(page, "phrases")
    page.frame_locator("#resource-phrases iframe").locator("#list .phrase").first.wait_for()
