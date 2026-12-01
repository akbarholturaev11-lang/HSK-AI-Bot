"""NXT-001 2.12 (decision 16): the PWA checkout and trial layers open under a cover.

Chromium or WebKit (PWA_E2E_ENGINE), with the production-like course document
and the checkout page built the way app/api/pwa_auth.py builds it (the inline
Pro assets and the layers' first-paint signal added). Until the child page
paints, the course shows that page's header (its title and a working close at
the child's place) and, after 150 ms, bars shaped like its first screen. It
never shows a loading text. The checkout reveals at its first paint after its
prices answer (`hsk-checkout-pending`, so no interim step shows), the trial
when its page drops `li-trial-pending`. After 20 s without the child, the
existing error with Retry appears. Payment start, return and polling keep their
own suites (test_pwa_inline_pro.py, test_pwa_lava_link.py,
test_pwa_checkout_navigation.py, test_pwa_installed_trial.py).
"""
import ast
import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from tests.e2e.test_pwa_installed_trial import STATIC, browser  # noqa: F401
from tests.e2e.test_pwa_layer_cover import pwa_constants
from tests.e2e.test_pwa_pro_sheet import ProPage
from tests.e2e.test_subscription_plan_layout import overview as plans_overview

ROOT = Path(__file__).resolve().parents[2]
CHECKOUT = "/iphone-pwa/checkout"
HELD_IMAGE = "/__checkout-cover-held.png"
COVER = "#pwa-checkout-layer .pco-cover"
CASES = [("uz", 320), ("ru", 390), ("tj", 430)]


def messages(language, name):
    path = ROOT / f"localization/ui/{language}/{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))["messages"]


def checkout_document(extra=b""):
    """The PWA checkout response, rebuilt from the route's own constants."""
    tree = ast.parse((ROOT / "app/api/pwa_auth.py").read_text(encoding="utf-8"))
    value = next(node.value for node in tree.body if isinstance(node, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "_PWA_INLINE_PRO_HTML" for t in node.targets))
    pro = ast.literal_eval(value.func.value).encode("utf-8")
    source = (STATIC / "subscription.html").read_bytes()
    assert source.count(b"</body>") == 1 and b"layerPainted" not in source
    constants = pwa_constants()
    sdk, ready = constants["_PWA_TELEGRAM_SDK_SCRIPT"], constants["_PWA_LAYER_READY_SCRIPT"]
    # The route drops the Telegram SDK: the page sets `tg` to null on the PWA path.
    assert source.count(sdk) == 1
    return source.replace(sdk, b"", 1).replace(b"</body>", pro + extra + ready + b"</body>", 1)


class CoverPage(ProPage):
    """The course with a controllable checkout page."""

    def __init__(self, language="uz"):
        super().__init__(language)
        self.checkout_mode = None  # None, "hold" or "fail"
        self.checkout_held = []
        self.checkout_requests = 0
        self.extra = b""
        self.images = []
        self.requested = []

    def serve(self, route):
        self.requested.append(route.request.url)
        path = urlsplit(route.request.url).path
        if path == CHECKOUT:
            self.checkout_requests += 1
            if self.checkout_mode == "hold":
                self.checkout_held.append(route)
            elif self.checkout_mode == "fail":
                route.abort()
            else:
                self.fulfill_checkout(route)
        elif path == HELD_IMAGE:
            self.images.append(route)
        else:
            super().serve(route)

    def fulfill_checkout(self, route):
        route.fulfill(content_type="text/html; charset=utf-8", body=checkout_document(self.extra),
                      headers={"X-Frame-Options": "SAMEORIGIN", "Content-Security-Policy": "frame-ancestors 'self'"})

    def release_checkout(self):
        held, self.checkout_held = self.checkout_held, []
        self.checkout_mode = None
        for route in held:
            self.fulfill_checkout(route)

    def release_onboarding(self):
        held, self.onboarding_status_held = self.onboarding_status_held, []
        self.hold_onboarding_status = False
        for route in held:
            self.serve(route)


def open_checkout(page, language):
    page.evaluate("l => App.openPwaCheckout(new URLSearchParams({lang: l, source: 'profile_subscription', mode: 'subscription'}))",
                  language)
    page.locator("#pwa-checkout-layer").wait_for()


def open_trial(page):
    page.locator('#nav [data-s="profile"]').click()
    page.wait_for_function("TRIAL_LOADED && TRIAL_STATE?.eligible === true")
    assert page.evaluate("HskPwaTrialOffer.open('profile_subscription')") is True
    page.locator("#pwa-checkout-layer").wait_for()


# Visible words in the cover; the close icon is an icon and its name is its aria-label.
VISIBLE_TEXT_JS = """sel => {
  const root = document.querySelector(sel); if (!root) return null;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); const out = [];
  while (walker.nextNode()) {
    const node = walker.currentNode, el = node.parentElement;
    if (!node.textContent.trim() || el.closest('.resource-cover-sr')) continue;
    const box = el.getBoundingClientRect(), style = getComputedStyle(el);
    if (box.width && box.height && style.visibility !== 'hidden' && Number(style.opacity) > 0)
      out.push(node.textContent.trim());
  }
  return out;
}"""

# Boxes in the course's viewport; text parts are measured by their text, not their block.
BOXES_JS = """([inFrame, parts]) => {
  let doc = document, dx = 0, dy = 0;
  if (inFrame) { const f = document.querySelector('#pwa-checkout-layer iframe'); const r = f.getBoundingClientRect();
    doc = f.contentDocument; dx = r.x; dy = r.y; }
  const out = {};
  for (const [name, [selector, text]] of Object.entries(parts)) {
    out[name] = [...doc.querySelectorAll(selector)].filter(el => el.getBoundingClientRect().width).slice(0, 3).map(el => {
      let b = el.getBoundingClientRect();
      if (text) { const range = doc.createRange(); range.selectNodeContents(el); b = range.getBoundingClientRect(); }
      return [b.x + dx, b.y + dy, b.width, b.height];
    });
  }
  return out;
}"""

CHECKOUT_COVER = {"title": [".pco-title", True], "back": [".pco-back", False],
                  "help": [".pco-help", False], "steps": [".pco-step", False],
                  "plans": [".pco-plan", False], "select": [".pco-select", False],
                  "pay": [".pco-pay", False], "foot": [".pco-foot", False]}
CHECKOUT_CHILD = {"title": [".top h1", True], "back": ["#pwaCheckoutBackBtn", False],
                  "help": ["#helpBtn", False], "steps": ["#steps i", False],
                  "plans": ["[data-screen].active .plan", False], "select": ["[data-screen].active select", False],
                  "pay": ["#nextBtn", False], "foot": [".bottom", False]}
TRIAL_COVER = {"brand": [".pco-brand", True], "close": [".pco-x", False],
               "cta": [".pco-cta", False], "panda": [".pco-panda", False]}
TRIAL_CHILD = {"brand": [".li-trial-brand", True], "close": [".li-trial-close", False],
               "cta": ["#footer .cta", False], "panda": [".li-pro-welcome-panda .hip-pd-core", False]}


def assert_same(parent, child, *, limit=2):
    for name, boxes in parent.items():
        assert len(boxes) == len(child[name]) and boxes, (name, parent, child)
        for got, want in zip(boxes, child[name]):
            assert all(abs(a - b) <= limit for a, b in zip(got, want)), (name, got, want)


def wait_revealed(page):
    page.wait_for_function(f"!document.querySelector('{COVER}')")


@pytest.mark.parametrize("language,width", CASES)
def test_checkout_cover_is_the_child_first_viewport(browser, language, width):
    fixture = CoverPage(language)
    page = fixture.open(browser, width)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    fixture.checkout_mode = "hold"
    fixture.hold = True  # the child paints before its prices answer
    open_checkout(page, language)
    page.locator(f"{COVER}.is-bars").wait_for()
    assert page.evaluate(VISIBLE_TEXT_JS, COVER) == ["HSK AI PRO"], "no loading text"
    course = messages(language, "course")
    common = messages(language, "common")
    assert page.locator(f"{COVER} .resource-cover-sr").text_content() == course["resourceFrame.loading"]
    assert page.locator(COVER).get_attribute("aria-busy") == "true"
    # The checkout's first step closes, as the child's own header does (main, PR #363).
    assert page.locator(f"{COVER} .pco-back").get_attribute("aria-label") == common["action.close"]
    parent = page.evaluate(BOXES_JS, [False, CHECKOUT_COVER])
    back = page.evaluate(f"getComputedStyle(document.querySelector('{COVER} .pco-back')).color")
    fixture.release_checkout()
    page.wait_for_function("document.querySelector('#pwa-checkout-layer iframe').contentDocument.readyState === 'complete'")
    page.wait_for_timeout(300)
    # Its interim step stays under the cover: the plans screen is the first thing shown.
    assert page.locator(COVER).count() == 1
    fixture.release(plans_overview(language, 3), page=page)
    wait_revealed(page)
    frame = page.frame_locator("#pwa-checkout-layer iframe")
    assert frame.locator("[data-screen].active").get_attribute("data-screen") in ("plans", "lavaPlans")
    # The screen's own 0.36 s fade-in (8 px rise) ends where the bars were.
    page.wait_for_function("""() => !document.querySelector('#pwa-checkout-layer iframe').contentDocument
      .getAnimations().some(a => a.animationName === 'fade' && a.playState === 'running')""")
    child = page.evaluate(BOXES_JS, [True, CHECKOUT_CHILD])
    # The step bar is one row whatever the route's step count (1 for lava.top, 2-3 for a
    # receipt payment); desktop WebKit draws the country select at its own native height.
    for boxes in (parent, child):
        steps = boxes["steps"]
        boxes["steps"] = [[steps[0][0], steps[0][1], steps[-1][0] + steps[-1][2] - steps[0][0], steps[0][3]]]
        boxes["select"] = [box[:3] for box in boxes["select"]]
    assert_same(parent, child)
    assert frame.locator("#pwaCheckoutBackBtn").evaluate("el => getComputedStyle(el).color") == back
    assert not errors


def test_a_failed_prices_answer_reveals_the_checkout_error(browser):
    fixture = CoverPage("ru")
    page = fixture.open(browser, 390)
    fixture.hold = True
    open_checkout(page, "ru")
    page.wait_for_function("document.querySelector('#pwa-checkout-layer iframe')?.contentDocument?.readyState === 'complete'")
    page.wait_for_timeout(200)
    assert page.locator(COVER).count() == 1
    fixture.release({"ok": False}, status=500, page=page)
    wait_revealed(page)
    status = page.frame_locator("#pwa-checkout-layer iframe").locator("#status")
    assert "show" in status.get_attribute("class")
    assert status.text_content().strip()


@pytest.mark.parametrize("language,width", CASES)
def test_trial_cover_hands_over_to_the_trial_intro(browser, language, width):
    fixture = CoverPage(language)
    page = fixture.open(browser, width)
    fixture.hold_onboarding_status = True  # the trial page stays `li-trial-pending` until it reads this
    page.evaluate("""() => { window.__handoff = null; new MutationObserver(() => {
        const layer = document.getElementById('pwa-checkout-layer');
        if (!layer || layer.querySelector('.pco-cover') || window.__handoff) return;
        const d = layer.querySelector('iframe').contentDocument;
        window.__handoff = {pending: d.documentElement.classList.contains('li-trial-pending'),
                            intro: !!d.querySelector('.li-pro-welcome')};
      }).observe(document.body, {childList: true, subtree: true}); }""")
    open_trial(page)
    page.locator(f"{COVER}.is-trial.is-bars").wait_for()
    assert page.evaluate(VISIBLE_TEXT_JS, COVER) == ["HSK AI", "PRO"], "no loading text"
    assert page.locator(f"{COVER} .pco-x").get_attribute("aria-label") == messages(language, "common")["action.close"]
    page.wait_for_function("document.querySelector('#pwa-checkout-layer iframe').contentDocument.readyState === 'complete'")
    page.wait_for_timeout(200)
    assert page.locator(COVER).count() == 1, "the child's waiting screen stays under the cover"
    parent = page.evaluate(BOXES_JS, [False, TRIAL_COVER])
    fixture.release_onboarding()
    wait_revealed(page)
    assert page.evaluate("window.__handoff") == {"pending": False, "intro": True}
    child = page.evaluate(BOXES_JS, [True, TRIAL_CHILD])
    panda, char = parent.pop("panda")[0], child.pop("panda")[0]
    assert_same(parent, child)
    # The panda's place: a circle as wide as the character, centred on it.
    assert abs(panda[2] - char[2]) <= 4, (panda, char)
    assert abs(panda[0] + panda[2] / 2 - (char[0] + char[2] / 2)) <= 2, (panda, char)
    assert abs(panda[1] + panda[3] / 2 - (char[1] + char[3] / 2)) <= 4, (panda, char)
    assert fixture.starts == [] and fixture.onboarding_writes == []


def test_checkout_reveals_at_its_first_paint_not_at_load(browser):
    fixture = CoverPage()
    fixture.extra = f'<img src="{HELD_IMAGE}" alt="">'.encode()
    page = fixture.open(browser, 390)
    open_checkout(page, "uz")
    wait_revealed(page)
    frame = page.frame(url=lambda url: CHECKOUT in url)
    assert frame.evaluate("document.readyState") != "complete", "revealed before the child's load"
    assert len(fixture.images) == 1
    fixture.images.pop().fulfill(status=404, body="")
    # No Telegram SDK request on the PWA path, and the page runs without it.
    assert frame.evaluate("typeof window.Telegram") == "undefined"
    assert not [url for url in fixture.requested if "telegram-web-app.js" in url]


def test_close_works_before_the_child_exists_and_bars_wait_150_ms(browser):
    fixture = CoverPage()
    page = fixture.open(browser, 390)
    fixture.checkout_mode = "hold"
    # Read the cover in the same task that creates it: title and Back are there, the bars are not.
    first = page.evaluate("""() => { App.openPwaCheckout(new URLSearchParams({lang: 'uz', source: 'profile_subscription'}));
      const c = document.querySelector('#pwa-checkout-layer .pco-cover');
      return {bars: c.classList.contains('is-bars'), title: !!c.querySelector('.pco-title'),
              back: !!c.querySelector('.pco-back'),
              opacity: getComputedStyle(c.querySelector('.resource-cover-bars')).opacity}; }""")
    assert first == {"bars": False, "title": True, "back": True, "opacity": "0"}
    page.locator(f"{COVER}.is-bars").wait_for()
    page.locator(f"{COVER} .pco-back").click()
    page.locator("#pwa-checkout-layer").wait_for(state="detached")
    assert not page.locator(".wrap").evaluate("el => el.inert")
    held, fixture.checkout_held = fixture.checkout_held, []
    for route in held:
        route.abort()
    # The trial cover's close leaves the course as its own close does.
    fixture.hold_runtime = True
    open_trial(page)
    page.locator(f"{COVER}.is-trial .pco-x").click()
    page.locator("#pwa-checkout-layer").wait_for(state="detached")
    assert page.locator(".pwa-trial-status-edge").count() == 0
    assert page.locator('meta[name="theme-color"]').get_attribute("content") == "#FDF9F0"
    assert fixture.starts == [] and fixture.onboarding_writes == []


def test_a_checkout_that_never_paints_shows_the_error_and_retry_recovers(browser):
    fixture = CoverPage()
    page = fixture.open(browser, 390)
    fixture.checkout_mode = "hold"
    open_checkout(page, "uz")
    page.locator(f"{COVER}.is-bars").wait_for()
    page.wait_for_timeout(19000)
    assert page.locator(f"{COVER} .resource-cover-error").count() == 0, "not before 20 s"
    error = page.locator(f"{COVER} .resource-cover-error")
    error.wait_for(timeout=3000)
    uz = messages("uz", "course")
    assert error.locator("p").text_content() == uz["courseLoadError.body"]
    retry = error.locator("[data-checkout-retry]")
    assert retry.text_content() == uz["courseLoadError.btn"]
    assert page.evaluate(VISIBLE_TEXT_JS, COVER) == ["HSK AI PRO", uz["courseLoadError.body"], uz["courseLoadError.btn"]]
    assert page.locator(f"{COVER} .resource-cover-bars").is_hidden()
    assert page.locator(f"{COVER} .pco-back").is_visible()
    held, fixture.checkout_held = fixture.checkout_held, []
    fixture.checkout_mode = None
    retry.click()
    wait_revealed(page)
    page.frame_locator("#pwa-checkout-layer iframe").locator("#helpBtn").wait_for()
    assert fixture.checkout_requests == 2
    for route in held:
        route.abort()


def test_a_failed_checkout_request_shows_the_error_and_retry_recovers(browser):
    fixture = CoverPage()
    page = fixture.open(browser, 390)
    fixture.checkout_mode = "fail"
    open_checkout(page, "uz")
    error = page.locator(f"{COVER} .resource-cover-error")
    # The browser's own error page is not our page.
    error.wait_for(timeout=21000)
    fixture.checkout_mode = None
    error.locator("[data-checkout-retry]").click()
    wait_revealed(page)
    page.frame_locator("#pwa-checkout-layer iframe").locator("#helpBtn").wait_for()
