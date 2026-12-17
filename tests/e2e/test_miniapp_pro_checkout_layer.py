"""NXT-019 8.2/8.3: the Telegram Mini App opens Pro like the PWA.

Profile Pro first offers an unused trial (Li's trial scenes) and otherwise
opens Telegram's own subscription page in the course's in-page checkout layer.
The framed pages use the parent's Telegram WebApp: its signed initData, its
payment-link opening and its BackButton. The course refreshes access on close,
and Profile fetches the checkout prices quietly once it settles.
"""
import json
import os
import re
from urllib.parse import parse_qs, urlsplit

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
expect = playwright_api.expect
sync_playwright = playwright_api.sync_playwright

from tests.e2e.test_miniapp_smoke import (  # noqa: E402
    STATIC_ROOT,
    TELEGRAM_SDK_ROUTE,
    app_url,
    json_response,
    route_static_files,
)

PARENT_INIT = "query_id=layer-parent"
CHILD_INIT = "query_id=child-sdk"
OWNER = 4242
PRO = '.hp-promo-slide[data-promo-kind="pro"] .hp-promo-action'
LAVA_URL = "https://app.lava.top/pay/layer-qa"

# Every frame gets this stub; a framed page that used its own SDK would send
# CHILD_INIT and record its own calls in its own window.__tgCalls.
TELEGRAM_SDK = """(function(){
  var child=window.parent!==window,calls=[];window.__tgCalls=calls;
  function rec(name){return function(){calls.push([name].concat([].slice.call(arguments)))}}
  var back={handlers:[],visible:false,
    show:function(){this.visible=true;calls.push(["BackButton.show"])},
    hide:function(){this.visible=false;calls.push(["BackButton.hide"])},
    onClick:function(h){this.handlers.push(h);calls.push(["BackButton.onClick"])},
    offClick:function(h){this.handlers=this.handlers.filter(function(x){return x!==h})}};
  window.Telegram={WebApp:{
    initData:child?"%s":"%s",initDataUnsafe:{user:{id:child?999:%d}},platform:"ios",version:"8.0",
    ready:rec("ready"),expand:rec("expand"),close:rec("close"),
    setHeaderColor:rec("setHeaderColor"),setBackgroundColor:rec("setBackgroundColor"),
    HapticFeedback:{impactOccurred:rec("impact"),notificationOccurred:rec("notify"),selectionChanged:rec("selection")},
    openLink:rec("openLink"),openTelegramLink:rec("openTelegramLink"),
    showConfirm:function(message,done){if(done)done(true)},
    onEvent:function(){},offEvent:function(){},BackButton:back}};
})();""" % (CHILD_INIT, PARENT_INIT, OWNER)


def course_map(language):
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data.update(authenticated=True, level="hsk1")
    progress = data.setdefault("progress", {})
    progress.setdefault("xp", 0)
    progress.setdefault("streak", 0)
    progress["completed"] = 0
    data["user"] = {"name": "Layer QA", "avatar": "阿", "language": language, "is_paid": False,
                    "state": "FREE", "plan": "free", "access_ends_at": None, "referral_code": "",
                    "onboarding_completed": True}
    data["notify"] = {"enabled": True}
    return data


def overview(language):
    plans = [{"plan_type": "1_month", "amount": "7.90", "currency": "USD"},
             {"plan_type": "12_months", "amount": "64.90", "currency": "USD"}]
    manual = {t: {"base_amount": a, "final_amount": a, "currency": "TJS", "discount_applied": False}
              for t, a in [("1_month", 49), ("10_days", 19), ("3_months", 149)]}
    return {"ok": True, "language": language, "mode": "subscription", "checkout_allowed": True,
            "analytics_user_id": 7, "attempt_id": "layer-qa-attempt", "pending_payment": None,
            "access": {"is_paid": False}, "payment_details": "", "payment_details_configured": True,
            "prices": {"visa": manual}, "card_prices": {},
            "lava": {"mode": "lava_only", "currency": "USD", "plans": plans, "email": "buyer@example.com"}}


class TelegramLayer:
    def __init__(self, language="uz", *, eligible=False):
        self.language = language
        self.trial = {"eligible": eligible, "active": False, "ends_at": None, "days": 7}
        self.map = course_map(language)
        self.map_reads = 0
        self.requests = []  # (path, X-Telegram-Init-Data, from a framed page, JSON body)
        self.starts = []
        self.events = []

    def api(self, route):
        request = route.request
        path = urlsplit(request.url).path
        body = None
        if request.method == "POST":
            try:
                body = request.post_data_json
            except Exception:  # noqa: BLE001 - not every request body is JSON
                body = None
        self.requests.append((path, request.headers.get("x-telegram-init-data"),
                              request.frame.parent_frame is not None, body))
        if path == "/api/v3/map":
            self.map_reads += 1
            return json_response(route, self.map)
        if path == "/api/v3/trial/status":
            return json_response(route, {"ok": True, "trial": self.trial})
        if path == "/api/v3/trial/start":
            self.starts.append(request.headers.get("x-telegram-init-data"))
            self.trial.update(eligible=False, active=True, ends_at="2026-12-24T00:00:00+00:00")
            self.map["user"].update(state="TRIAL_ACTIVE", plan="trial", is_paid=True,
                                    access_ends_at=self.trial["ends_at"])
            return json_response(route, {"ok": True, "days": 7, "ends_at": self.trial["ends_at"]})
        if path == "/api/miniapp/onboarding/status":
            return json_response(route, {"ok": True, "saved": True, "level": "hsk1", "profile": {
                "goal": "hsk_exam", "goals": ["hsk_exam"], "daily_minutes": 20,
                "streak_target_days": 14, "preferred_focus": "listening", "start_mode": "lesson",
            }, "foundation_required": False})
        if path == "/api/subscription-miniapp/overview":
            return json_response(route, overview(self.language))
        if path == "/api/subscription-miniapp/lava/start":
            return json_response(route, {"ok": True, "checkout_id": 77, "payment_url": LAVA_URL})
        if path == "/api/subscription-miniapp/lava/status":
            return json_response(route, {"ok": True, "status": "pending"})
        if path == "/api/miniapp/event":
            self.events.append(body or {})
        return json_response(route, {"ok": True})

    def reads(self, path, *, framed=None):
        return [r for r in self.requests if r[0] == path and (framed is None or r[2] is framed)]

    def open(self, browser):
        context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True,
                                      reduced_motion="reduce")
        page = context.new_page()
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.errors = errors
        route_static_files(page)
        page.route(TELEGRAM_SDK_ROUTE, lambda route: route.fulfill(
            status=200, content_type="application/javascript", body=TELEGRAM_SDK))
        page.route(re.compile(r"^http://hsk-ai\.local/api/.*"), self.api)
        page.add_init_script(
            "if(window.top===window){localStorage.clear();localStorage.setItem('hsk_v3_onb','1')}")
        page.goto(app_url(f"/course-v3.html?lang={self.language}&level=hsk1"), wait_until="networkidle")
        page.wait_for_function("window.MAP&&MAP.authenticated&&window.HskPwaTrialOffer")
        return page


@pytest.fixture
def browser():
    with sync_playwright() as pw:
        try:
            browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch(headless=True)
        except playwright_api.Error as exc:
            if "Executable doesn't exist at" in str(exc):
                pytest.skip(f"Playwright browser is not installed: {exc}")
            raise
        yield browser
        browser.close()


def open_profile(page):
    page.locator('#nav [data-s="profile"]').click()
    page.locator(PRO).wait_for()
    page.evaluate("HskProfileCarousel.pause()")


def framed(page, pattern):
    for _ in range(100):
        frame = page.frame(url=re.compile(pattern))
        if frame:
            return frame
        page.wait_for_timeout(50)
    raise AssertionError(f"no framed page matching {pattern}")


def layer_query(page, prefix):
    src = page.locator("#pwa-checkout-layer iframe").get_attribute("src")
    assert src.startswith(prefix + "?"), src
    return parse_qs(urlsplit(src).query)


@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
def test_profile_pro_opens_telegram_checkout_in_the_layer_with_parent_auth_and_back(browser, language):
    fixture = TelegramLayer(language, eligible=False)
    page = fixture.open(browser)
    open_profile(page)

    # 8.3: once Profile settles, the shared sheet fetches its prices quietly
    # (inline_preview records no analytics) with the course's signed initData.
    page.wait_for_function("window.HSKPwaInlinePro&&!!HSKPwaInlinePro.prefetched('profile_subscription')")
    prefetch = [r for r in fixture.reads("/api/subscription-miniapp/overview", framed=False)
                if (r[3] or {}).get("inline_preview") is True]
    assert len(prefetch) == 1
    assert prefetch[0][1] == PARENT_INIT
    assert prefetch[0][3]["source"] == "profile_subscription"

    before = len(page.evaluate("window.__tgCalls"))
    page.locator(PRO).click()
    layer = page.locator("#pwa-checkout-layer")
    expect(layer).to_be_visible()
    query = layer_query(page, "/subscription.html")
    assert query["embedded"] == ["1"]
    assert query["source"] == ["profile_subscription"]
    assert query["mode"] == ["subscription"]
    assert query["lang"] == [language]
    assert re.search(r"/course-v3\.html\?", page.url)

    frame = page.frame_locator("#pwa-checkout-layer iframe")
    expect(frame.locator("html")).to_have_class(re.compile(r"\bhsk-checkout-embedded\b"))
    expect(frame.locator("#title")).to_have_text("HSK AI PRO")
    expect(frame.locator("#pwaCheckoutBackBtn")).to_be_visible()
    expect(frame.locator("#lavaPlans")).to_be_visible()
    expect(page.locator("#pwa-checkout-layer .pco-cover")).to_have_count(0)

    # The unused-trial check and the framed checkout both use the course's
    # signed initData, never the framed page's own SDK.
    statuses = fixture.reads("/api/v3/trial/status", framed=False)
    assert statuses and all(r[1] == PARENT_INIT for r in statuses)
    checkout_reads = fixture.reads("/api/subscription-miniapp/overview", framed=True)
    assert checkout_reads and all(r[1] == PARENT_INIT for r in checkout_reads)
    child = framed(page, r"/subscription\.html\?")
    assert child.evaluate("window.__tgCalls") == []
    # The framed page leaves Telegram's chrome to the course (no white header, no ready/expand).
    later = page.evaluate("window.__tgCalls")[before:]
    assert not any(call[0] in ("ready", "expand") or call[1:] == ["#ffffff"] for call in later)
    opened = [e for e in fixture.events if e.get("event") == "checkout_opened"]
    assert [e["source"] for e in opened] == ["profile_subscription"]

    # Telegram's BackButton belongs to the course: at the first step it closes
    # the layer, and the course refreshes server-owned access.
    assert page.evaluate("Telegram.WebApp.BackButton.visible") is True
    reads = fixture.map_reads
    page.evaluate("Telegram.WebApp.BackButton.handlers.forEach(function(h){h()})")
    expect(layer).to_have_count(0)
    for _ in range(100):
        if fixture.map_reads > reads:
            break
        page.wait_for_timeout(50)
    assert fixture.map_reads > reads

    # The page's own close control leaves the layer the same way.
    page.locator(PRO).click()
    expect(layer).to_be_visible()
    frame.locator("#pwaCheckoutBackBtn").click()
    expect(layer).to_have_count(0)
    assert page.errors == []


def test_telegram_checkout_layer_opens_the_payment_link_through_the_course_telegram(browser):
    fixture = TelegramLayer("uz", eligible=False)
    page = fixture.open(browser)
    open_profile(page)
    page.locator(PRO).click()
    frame = page.frame_locator("#pwa-checkout-layer iframe")
    expect(frame.locator("#lavaPlans")).to_be_visible()
    frame.locator("#nextBtn").click()
    for _ in range(100):
        if any(call[0] == "openLink" for call in page.evaluate("window.__tgCalls")):
            break
        page.wait_for_timeout(50)
    starts = fixture.reads("/api/subscription-miniapp/lava/start", framed=True)
    assert [r[1] for r in starts] == [PARENT_INIT]
    assert ["openLink", LAVA_URL] in page.evaluate("window.__tgCalls")
    assert framed(page, r"/subscription\.html\?").evaluate("window.__tgCalls") == []
    assert re.search(r"/course-v3\.html\?", page.url)
    expect(page.locator("#pwa-checkout-layer")).to_be_visible()
    assert page.errors == []


@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
def test_profile_pro_offers_an_unused_trial_with_li_scenes_and_starts_it_on_telegram(browser, language):
    fixture = TelegramLayer(language, eligible=True)
    page = fixture.open(browser)
    open_profile(page)
    page.locator(PRO).click()
    layer = page.locator("#pwa-checkout-layer")
    expect(layer).to_have_class(re.compile(r"\bpwa-checkout-trial\b"))
    query = layer_query(page, "/course_v3_li_onboarding.html")
    assert query["offer"] == ["trial"]
    assert query["embedded"] == ["1"]
    assert query["lang"] == [language]

    frame = page.frame_locator("#pwa-checkout-layer iframe")
    frame.locator(".li-pro-welcome").wait_for()
    expect(frame.locator(".li-trial-brand")).to_contain_text("PRO")
    expect(frame.locator(".li-trial-close")).to_be_visible()
    expect(frame.locator("#footer .cta")).to_have_count(1)
    li_reads = [r for r in fixture.requests if r[2] and r[0] in
                ("/api/miniapp/onboarding/status", "/api/v3/trial/status")]
    assert {r[0] for r in li_reads} == {"/api/miniapp/onboarding/status", "/api/v3/trial/status"}
    assert all(r[1] == PARENT_INIT for r in li_reads)

    for _ in range(3):
        frame.locator("#footer .cta").first.click()
    assert fixture.starts == []
    frame.locator("#footer .cta").first.click()
    frame.locator(".done-hero").wait_for()
    assert fixture.starts == [PARENT_INIT]
    frame.locator("#footer .cta").first.click()
    page.wait_for_function("MAP.user.state==='TRIAL_ACTIVE'")
    expect(layer).to_have_count(0)
    # Telegram keeps its trial_started course event (the Profile trial card's source).
    started = [e for e in fixture.events if e.get("event") == "trial_started"]
    assert [e["source"] for e in started] == ["profile"]
    assert page.evaluate("NavBack.top()") is None
    assert page.errors == []


def test_telegram_trial_offer_closes_without_starting_and_paywall_trial_uses_the_same_scenes(browser):
    fixture = TelegramLayer("ru", eligible=True)
    page = fixture.open(browser)
    open_profile(page)
    page.locator(PRO).click()
    frame = page.frame_locator("#pwa-checkout-layer iframe")
    frame.locator(".li-pro-welcome").wait_for()
    frame.locator(".li-trial-close").click()
    expect(page.locator("#pwa-checkout-layer")).to_have_count(0)
    assert fixture.starts == []

    # The paywall's free-trial button opens the same trial scenes (no direct start).
    page.evaluate("App.startTrial('paywall_lesson')")
    expect(page.locator("#pwa-checkout-layer.pwa-checkout-trial")).to_be_visible()
    frame.locator(".li-pro-welcome").wait_for()
    assert fixture.starts == []
    page.evaluate("Telegram.WebApp.BackButton.handlers.forEach(function(h){h()})")
    expect(page.locator("#pwa-checkout-layer")).to_have_count(0)
    assert page.errors == []
