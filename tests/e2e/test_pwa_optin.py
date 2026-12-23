"""Reminder asks of the installed iPhone app, against the server's own rules.

The page is the real course page and module; the fake server answers with
``app.services.course_optin`` itself, so a decision, a report and the next
decision are the same as in production. Only the phone's permission is a stub.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from app.services import course_optin as rules
from tests.e2e.sounds import heard, listen  # noqa: E402
from tests.e2e.test_card_shell import START, cards
from tests.e2e.test_ending_status_strip import one_colour
from tests.e2e.test_pwa_learning_parity import LearningPage
from tests.e2e.test_result_scenes import FINISH
from tests.test_hsk_cues_contract import ROOT

COPY = {
    "uz": {"banner": "Pandaning eslatmalari sizga yetmayapti!", "on": "Yoqish", "enable": "Eslatmani yoqish",
           "later": "Hozir emas", "never": "Kerak emas", "steps": "Eslatmalar telefonda o‘chiq",
           "freeze": "Muzlatish tugasa, Panda aytib tursinmi?"},
    "ru": {"banner": "Вы пропускаете напоминания Панды!", "on": "Включить", "enable": "Включить напоминания",
           "later": "Не сейчас", "never": "Не нужно", "steps": "Напоминания выключены на телефоне",
           "freeze": "Сказать вам, когда закончится заморозка?"},
    "tj": {"banner": "Ёдрасҳои Панда ба шумо намерасанд!", "on": "Фаъол", "enable": "Фаъол кардани ёдрас",
           "later": "Ҳоло не", "never": "Лозим нест", "steps": "Ёдрасҳо дар телефон хомӯшанд",
           "freeze": "Яхкунӣ тамом шавад, Панда хабар диҳад?"},
}
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
          "Version/18.5 Mobile/15E148 Safari/604.1")
# The phone: what iOS allows, and how the learner answers its window. "denied" is a person who reads the
# window first; "silent" is a phone that refused before: iOS says "default" again after every start of the
# app and then refuses at once, with no window (the owner's iPhone, 2026-12-23: 38 ms).
PHONE = """(() => {
  const saved = sessionStorage.getItem('phone'), phone = window.PHONE = saved ? JSON.parse(saved)
    : {permission: '%s', answer: '%s', windows: 0, gestures: [], subscription: false};
  phone.set = value => { phone.permission = value; };
  Object.defineProperty(navigator, 'standalone', {configurable: true, value: true});
  Object.defineProperty(navigator, 'vendor', {configurable: true, value: 'Apple Computer, Inc.'});
  class Notification { static get permission() { return phone.permission; }
    static requestPermission() {
      if (phone.answer === 'silent') { phone.permission = 'denied'; return Promise.resolve('denied'); }
      phone.windows += 1; phone.gestures.push(navigator.userActivation.isActive);
      return new Promise(done => setTimeout(() => { phone.permission = phone.answer; done(phone.answer); },
        phone.answer === 'denied' ? 1000 : 0));
    } }
  Object.defineProperty(window, 'Notification', {configurable: true, value: Notification});
  Object.defineProperty(window, 'PushManager', {configurable: true, value: class {}});
  const subscription = {toJSON: () => ({endpoint: 'https://push.example.test/1', keys: {p256dh: 'p', auth: 'a'}}),
                        unsubscribe: () => { phone.subscription = false; return Promise.resolve(true); }};
  const registration = {pushManager: {getSubscription: () => Promise.resolve(phone.subscription ? subscription : null),
    subscribe: () => { phone.subscription = true; return Promise.resolve(subscription); }}, addEventListener() {}};
  Object.defineProperty(navigator, 'serviceWorker', {configurable: true, value: {
    getRegistration: () => Promise.resolve(registration), register: () => Promise.resolve(registration),
    ready: Promise.resolve(registration), addEventListener() {}, controller: null}});
})()"""


class OptinPage(LearningPage):
    """The PWA home of an account opened ``age`` days ago, with the feature open."""

    def __init__(self, *, age=3, permission="default", answer="granted", enabled=True, off=False, **kwargs):
        super().__init__(**kwargs)
        self.phone = PHONE % (permission, answer)
        self.now = datetime.now(timezone.utc)
        self.opened = self.now - timedelta(days=age, minutes=5)
        self.profile = SimpleNamespace(moment_state=None)
        self.reports, self.events, self.subscribed = [], [], False
        self.enabled, self.off, self.push = enabled, off, []
        self.data["progress"].update(streak=0)
        self.paint()

    @property
    def faults(self):
        """Page errors; WebKit also reports a request that the page itself left behind on a reload."""
        return [error for error in self.errors if "due to access control checks" not in error]

    def facts(self, **values):
        return rules.Facts(now=self.now, day=self.now.date(), opened_at=self.opened, opened_day=self.opened.date(), **values)

    def home(self):
        if not self.enabled:
            return None
        if self.off:
            return {"banner": None, "sheet": None}
        kept = rules._kept(self.profile, "pwa")
        return {"banner": rules.banner(kept, self.facts()), "sheet": rules.sheet(kept, self.facts())}

    def paint(self):
        self.data.pop("optin", None)
        if self.home() is not None:
            self.data["optin"] = self.home()

    def ask(self, **values):
        return {"ask": rules.ask(rules._kept(self.profile, "pwa"), self.facts(**values)), "widget": None}

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if path == "/api/v3/pwa/preferences":
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            body = route.request.post_data_json
            reply = {"ok": True, "profile": {}}
            if "optin" in body:
                report = rules.OptinReport.model_validate(body["optin"])
                self.reports.append((report.key, report.action, *([report.permission] if report.permission else [])))
                self.events += rules.apply_report(self.profile, "pwa", report, self.facts(), device_id="pwa-1")
                self.paint()
                if self.home() is not None:
                    reply["optin"] = self.home()
            return route.fulfill(json=reply)
        if path == "/api/v3/pwa/push/status":
            return route.fulfill(json={"ok": True, "user_id": self.owner_id, "enabled": True, "subscribed": self.subscribed,
                                       "subscription_id": 7 if self.subscribed else None, "public_key": "QUJD"})
        if path in ("/api/v3/pwa/push/subscribe", "/api/v3/pwa/push/revoke"):
            self.push.append(path.rsplit("/", 1)[1])
            self.subscribed = path.endswith("subscribe")
            return route.fulfill(json={"ok": True})
        return super().serve(route)

    def open(self, browser, width=390, height=844, motion="reduce"):
        context = browser.new_context(viewport={"width": width, "height": height}, is_mobile=True, has_touch=True,
                                      reduced_motion=motion, user_agent=IPHONE)
        context.add_init_script(self.phone)
        page = context.new_page()
        page.set_default_timeout(15000)
        self.errors = []
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        page.route("**/*", self.serve)
        page.goto(f"https://pwa.example.test/iphone-pwa/course?lang={self.lang}&onboarded=1", wait_until="networkidle")
        page.wait_for_function("window.MAP && MAP.authenticated && window.PWA_COURSE_USER_ID")
        page.locator("#hsk-launch-splash:not(.is-done)").wait_for(state="hidden")
        return page

    def finish(self, page, **facts):
        """A finished lesson, up to the last screen before the course home."""
        page.evaluate("""optin => { App.closeSheet(); optinLesson({optin}); }""", self.ask(**facts))
        page.wait_for_function("window.HskPwaOptin")
        page.wait_for_timeout(300)
        page.evaluate("document.querySelector('#levelup').classList.add('on'); App.closeLevelUp()")


@pytest.fixture
def browser():
    with sync_playwright() as pw:
        engine = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            yield engine
        finally:
            engine.close()


def until(page, check, message):
    for _ in range(60):
        if check():
            return
        page.wait_for_timeout(100)
    raise AssertionError(message)


def no_sheet(fixture):
    """The learner has had the sheet: only the banner is left on the home."""
    rules.apply_report(fixture.profile, "pwa", rules.OptinReport(key="sheet:1", action="shown"), fixture.facts())
    fixture.paint()
    return fixture


@pytest.mark.parametrize("lang,width", [("uz", 390), ("ru", 320), ("tj", 430), ("tj", 320)])
def test_the_banner_asks_from_its_own_button_and_leaves_with_the_permission(browser, lang, width):
    fixture = no_sheet(OptinPage(lang=lang))
    page = fixture.open(browser, width)
    bar = page.locator("#hsk-optin-bar")
    expect(bar.locator("p")).to_have_text(COPY[lang]["banner"])
    expect(bar).to_be_in_viewport(ratio=1)
    assert bar.bounding_box()["y"] == 0, "the band starts at the very top"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.locator('meta[name="theme-color"]').get_attribute("content") == "#2F6F9E"
    until(page, lambda: ("banner:1", "shown") in fixture.reports, "the viewing was not counted")
    # The path scrolls under the band and the course's own header, and both stay.
    page.evaluate("window.scrollTo(0, 900)")
    tops = page.evaluate("['#hsk-optin-bar', '.ctop'].map(s => document.querySelector(s).getBoundingClientRect().top)")
    assert tops == [0, 72], tops
    # The status bar follows the band only while the course is on top.
    tint = 'document.querySelector("meta[name=theme-color]").content'
    page.evaluate("App.show('profile')")
    page.wait_for_function(tint + ' !== "#2F6F9E"')
    page.evaluate("App.show('course')")
    page.wait_for_function(tint + ' === "#2F6F9E"')
    # Taps elsewhere never open the system window.
    page.locator(".ctop h1").first.dispatch_event("pointerup")
    page.wait_for_timeout(2800)
    page.mouse.click(5, 400)
    assert page.evaluate("PHONE.windows") == 0
    bar.get_by_role("button", name=COPY[lang]["on"]).click()
    expect(bar).to_have_count(0)
    assert page.evaluate("[PHONE.windows, PHONE.gestures]") == [1, [True]]
    until(page, lambda: ("banner:1", "result", "granted") in fixture.reports, "the answer was not told")
    assert fixture.push == ["subscribe"]
    assert page.locator('meta[name="theme-color"]').get_attribute("content") != "#2F6F9E"
    assert [row["event"] for row in fixture.events] == [
        "optin_shown", "optin_answered", "optin_system_result", "reminder_state_changed"]
    assert fixture.faults == []


def test_quests_take_the_status_bar_from_the_band_and_give_it_back(browser):
    fixture = no_sheet(OptinPage())
    fixture.data["quests"] = {
        "local_day": "2026-12-23", "chest": None,
        "week": {"start": "2026-12-21", "goal": 390, "me": 30, "panda": 60, "pace": 20, "chest": "locked", "seconds_left": 400000},
        "month": {"month": "2026-12", "opened": 1, "goal": 20, "seconds_left": 700000}}
    page = fixture.open(browser)
    page.locator("#hsk-optin-bar").wait_for()
    tint = "colour => document.querySelector('meta[name=theme-color]').content === colour"
    page.wait_for_function(tint, arg="#2F6F9E")
    page.wait_for_function("window.HskQuests")
    for _ in range(2):
        page.evaluate("HskQuests.open()")
        page.wait_for_function(tint, arg="#B5322B")
        # Any sheet over the page makes the band look again; it must not take the colour now.
        page.evaluate("document.querySelector('#sheet').classList.toggle('on')")
        page.evaluate("document.querySelector('#sheet').classList.toggle('on')")
        page.wait_for_timeout(50)
        page.wait_for_function(tint, arg="#B5322B")
        page.evaluate("HskQuests.close()")
        page.wait_for_function(tint, arg="#2F6F9E")
    page.evaluate("App.show('profile')")
    page.wait_for_function(tint, arg="#FDF9F0")
    assert fixture.faults == []


def test_the_band_takes_the_status_bar_back_after_an_ending(browser):
    page = no_sheet(OptinPage()).open(browser)
    page.locator("#hsk-optin-bar").wait_for()
    tint = "colour => document.querySelector('meta[name=theme-color]').content === colour"
    page.wait_for_function(tint, arg="#2F6F9E")
    page.evaluate("window._pendingStreak = null; App.showLevelUp('level', {ok: true, gamification: {awarded_xp: 5}}, {src: 1})")
    page.locator("#levelup.on").wait_for()
    assert one_colour(page) != "#2F6F9E"
    page.evaluate("document.querySelector('#levelup').classList.remove('on')")
    page.wait_for_function(tint, arg="#2F6F9E")


def test_a_refused_phone_is_shown_the_way_and_everything_goes_when_it_is_allowed(browser):
    fixture = no_sheet(OptinPage(permission="denied"))
    page = fixture.open(browser)
    page.locator("#hsk-optin-bar button").click()
    card = page.locator("#hsk-optin .oi-card")
    expect(card.locator("h2")).to_have_text(COPY["uz"]["steps"])
    expect(card.locator("li")).to_have_text(["iPhone sozlamalari → Bildirishnomalar → HSK AI", "Bildirishnomalarga ruxsat ni yoqing"])
    assert page.evaluate("PHONE.windows") == 0
    # iOS settings, then back in the app.
    page.evaluate("PHONE.set('granted'); document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator("#hsk-optin")).to_have_count(0)
    expect(page.locator("#hsk-optin-bar")).to_have_count(0)
    until(page, lambda: fixture.push == ["subscribe"], "the phone was not subscribed")
    until(page, lambda: ("banner:1", "result", "granted") in fixture.reports, "the answer was not told")
    assert page.evaluate("PHONE.windows") == 0, "nothing but iOS settings was opened"
    assert ("reminder_state_changed", "blocked", "granted") in [
        (row["event"], row["payload"].get("previous"), row["payload"].get("state")) for row in fixture.events]
    assert fixture.faults == []


@pytest.mark.parametrize("ask", ["banner", "sheet", "lesson_end"])
def test_a_phone_that_refuses_without_a_window_still_shows_the_way(browser, ask):
    fixture = OptinPage(answer="silent", age=1 if ask == "lesson_end" else 3)
    if ask != "sheet":
        no_sheet(fixture)
    page = fixture.open(browser)
    if ask == "lesson_end":
        fixture.finish(page, streak=5)
    button = page.locator("#hsk-optin-bar button" if ask == "banner" else "#hsk-optin [data-optin-main]")
    button.click()
    card = page.locator("#hsk-optin[data-optin=steps] .oi-card")
    expect(card.locator("h2")).to_have_text(COPY["uz"]["steps"])
    assert page.evaluate("PHONE.windows") == 0
    # Allowed in iOS settings, then back: subscribed at once, with nothing more to tap.
    page.evaluate("PHONE.set('granted'); document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator("#hsk-optin")).to_have_count(0)
    until(page, lambda: fixture.push == ["subscribe"], "the phone was not subscribed")
    assert fixture.faults == []


@pytest.mark.parametrize("asks", [True, False], ids=["asks-open", "asks-closed"])
@pytest.mark.parametrize("phone", ["denied", "silent"])
def test_the_push_switch_of_settings_shows_the_way_on_a_refused_phone(browser, phone, asks):
    fixture = OptinPage(permission="denied") if phone == "denied" else OptinPage(answer="silent")
    fixture.enabled = asks
    if asks:
        no_sheet(fixture)
    fixture.paint()
    page = fixture.open(browser)
    page.evaluate("App.pwaNotifSheet()")
    switch = page.locator("#sheet .pwa-sheet-row[role=switch]").first
    expect(switch).to_be_enabled()
    switch.click()
    card = page.locator("#hsk-optin[data-optin=steps] .oi-card")
    expect(card.locator("h2")).to_have_text(COPY["uz"]["steps"])
    expect(card).to_be_in_viewport(ratio=1)
    # «Tushunarli» leaves the learner where they were, and the switch still leads there.
    card.locator("[data-optin-main]").click()
    expect(page.locator("#hsk-optin")).to_have_count(0)
    expect(page.locator("#sheet.on")).to_have_count(1)
    expect(switch).to_have_attribute("aria-checked", "false")
    switch.click()
    expect(card).to_have_count(1)
    page.evaluate("PHONE.set('granted'); document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator("#hsk-optin")).to_have_count(0)
    until(page, lambda: fixture.push == ["subscribe"], "the phone was not subscribed")
    expect(switch).to_have_attribute("aria-checked", "true")
    assert page.evaluate("[PHONE.windows, localStorage.hsk_pwa_optin_wait || null]") == [0, None]
    if not asks:
        assert fixture.reports == [], "an account without the asks reports nothing"
    assert fixture.faults == []


@pytest.mark.parametrize("asks", [True, False], ids=["asks-open", "asks-closed"])
@pytest.mark.parametrize("phone", ["denied", "silent"])
def test_the_push_switch_is_off_while_the_phone_blocks_an_old_subscription(browser, phone, asks):
    """The server still has this phone, but iOS settings have switched it off (owner's iPhone, 2026-12-23)."""
    fixture = OptinPage(permission="granted", answer="silent")
    fixture.enabled, fixture.subscribed = asks, True
    fixture.paint()
    page = fixture.open(browser)
    page.evaluate("PHONE.subscription = true; App.pwaNotifSheet()")
    switch = page.locator("#sheet .pwa-sheet-row[role=switch]").first
    expect(switch).to_have_attribute("aria-checked", "true")
    # Switched off in iOS settings with the sheet open; a new start of the app calls that «default».
    back = "document.dispatchEvent(new Event('visibilitychange'))"
    page.evaluate(f"PHONE.set('{'denied' if phone == 'denied' else 'default'}'); {back}")
    expect(switch).to_have_attribute("aria-checked", "false")
    switch.click()
    expect(page.locator("#hsk-optin[data-optin=steps] h2")).to_have_text(COPY["uz"]["steps"])
    assert "revoke" not in fixture.push, "a tap to turn it on must not turn it off"
    page.evaluate(f"PHONE.set('granted'); {back}")
    expect(page.locator("#hsk-optin")).to_have_count(0)
    expect(switch).to_have_attribute("aria-checked", "true")
    # On again, one tap turns it off as before.
    switch.click()
    until(page, lambda: fixture.push[-1:] == ["revoke"], "the switch no longer turns it off")
    expect(switch).to_have_attribute("aria-checked", "false")
    assert fixture.faults == []


def test_a_refused_phone_is_not_told_as_askable_at_every_start(browser):
    fixture = no_sheet(OptinPage(answer="silent"))
    page = fixture.open(browser)
    page.locator("#hsk-optin-bar button").click()
    expect(page.locator("#hsk-optin[data-optin=steps]")).to_have_count(1)
    until(page, lambda: ("state", "changed", "blocked") in fixture.reports, "the refusal was not told")
    page.wait_for_function("Object.keys(localStorage).some(k => k.startsWith('hsk_pwa_optin_state:') && localStorage[k] === 'blocked')")
    before = len(fixture.reports)
    # A new start of the app: iOS says "default" again.
    page.evaluate("PHONE.set('default'); document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(400)
    assert ("state", "changed", "askable") not in fixture.reports[before:]


def test_a_refusal_or_a_swipe_puts_the_banner_away_for_an_hour(browser):
    fixture = no_sheet(OptinPage(answer="denied"))
    page = fixture.open(browser)
    page.locator("#hsk-optin-bar button").click()
    expect(page.locator("#hsk-optin-bar")).to_have_count(0)
    until(page, lambda: ("banner:1", "close") in fixture.reports, "the closing was not told")
    assert ("banner:1", "result", "blocked") in fixture.reports
    page.evaluate("renderAll()")
    page.wait_for_timeout(400)
    expect(page.locator("#hsk-optin-bar")).to_have_count(0)
    # An answer that comes late still holds the banner the learner has put away.
    late = no_sheet(OptinPage(answer="denied"))
    page = late.open(browser)
    expect(page.locator("#hsk-optin-bar")).to_have_count(1)
    page.evaluate("""() => { const send = savePreferences;
        savePreferences = (body, opts) => send(body, opts).then(reply => (body.optin || {}).action === 'accept'
            ? new Promise(done => setTimeout(() => { window.lateAnswer = !!reply.optin.banner; done(reply); }, 900)) : reply); }""")
    page.locator("#hsk-optin-bar button").click()
    page.wait_for_function("window.lateAnswer === true")
    page.wait_for_timeout(200)
    expect(page.locator("#hsk-optin-bar")).to_have_count(0)
    swiped = no_sheet(OptinPage())
    page = swiped.open(browser)
    # WebKit lets no page build a Touch, so the event only carries what the banner reads.
    page.evaluate("""() => { const bar = document.querySelector('#hsk-optin-bar');
        [['touchstart', 'touches', 60], ['touchend', 'changedTouches', 10]].forEach(([type, list, clientY]) =>
            bar.dispatchEvent(Object.assign(new Event(type), {[list]: [{clientY}]}))); }""")
    expect(page.locator("#hsk-optin-bar")).to_have_count(0)
    until(page, lambda: ("banner:1", "close") in swiped.reports, "the swipe was not told")


@pytest.mark.parametrize("lang,width,height", [("uz", 390, 844), ("ru", 320, 568), ("tj", 430, 932), ("tj", 320, 568)])
def test_the_sheet_never_comes_back_only_after_its_own_words(browser, lang, width, height):
    fixture = OptinPage(lang=lang)
    page = fixture.open(browser, width, height)
    card = page.locator("#hsk-optin[data-optin=sheet] .oi-card")
    for name in ("enable", "never"):
        expect(card.get_by_role("button", name=COPY[lang][name])).to_be_in_viewport(ratio=1)
    until(page, lambda: ("sheet:1", "shown") in fixture.reports, "the sheet was not counted")
    assert page.evaluate("[document.querySelector('.wrap').inert, !!NavBack.top()]") == [True, True]
    # Outside is only "later".
    page.mouse.click(width / 2, 20)
    expect(page.locator("#hsk-optin")).to_have_count(0)
    assert page.evaluate("document.querySelector('.wrap').inert") is False
    until(page, lambda: ("sheet:1", "close") in fixture.reports, "closing was not told")
    assert not rules._kept(fixture.profile, "pwa")["sheet"].get("never")
    # Six days later its own words end it.
    fixture.now += timedelta(days=6)
    fixture.paint()
    page.reload(wait_until="networkidle")
    card.get_by_role("button", name=COPY[lang]["never"]).click()
    until(page, lambda: ("sheet:2", "never") in fixture.reports, "the refusal was not told")
    fixture.now += timedelta(days=60)
    assert fixture.home()["sheet"] is None
    assert fixture.faults == []


@pytest.mark.parametrize("lang,width,height", [("uz", 390, 844), ("ru", 320, 568), ("tj", 430, 932), ("ru", 390, 640)])
def test_a_lesson_ends_with_one_reason_and_then_the_course(browser, lang, width, height):
    fixture = no_sheet(OptinPage(lang=lang, age=1, answer="denied"))
    page = fixture.open(browser, width, height)
    expect(page.locator("#hsk-optin-bar, #hsk-optin")).to_have_count(0)
    fixture.finish(page, freezes=1)
    ask = page.locator("#hsk-optin[data-optin=page]")
    expect(ask.locator("h2")).to_have_text(COPY[lang]["freeze"])
    for part in ("h2", ".oi-note", "[data-optin-main]", "[data-optin-no]"):
        expect(ask.locator(part)).to_be_in_viewport(ratio=1)
    boxes = [ask.locator(part).bounding_box() for part in ("h2", ".oi-note", "[data-optin-main]", "[data-optin-no]")]
    assert all(a["y"] + a["height"] <= b["y"] + .5 for a, b in zip(boxes, boxes[1:])), boxes
    assert page.evaluate("document.querySelector('#hsk-optin .oi-card').scrollHeight <= innerHeight")
    ask.get_by_role("button", name=COPY[lang]["later"]).click()
    expect(ask).to_have_count(0)
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#s-course")).to_have_class(re.compile(r"\bon\b"))
    until(page, lambda: ("lesson_end:1:freeze", "later") in fixture.reports, "the answer was not told")
    # The same day's next lesson ends as before.
    fixture.finish(page, freezes=1)
    page.wait_for_timeout(300)
    expect(page.locator("#hsk-optin")).to_have_count(0)
    # Two days later the next reason comes, and accepting opens the system window once.
    fixture.now += timedelta(days=2)
    fixture.finish(page, freezes=1)
    page.locator("#hsk-optin [data-optin-main]").click()
    expect(page.locator("#hsk-optin")).to_have_count(0)
    until(page, lambda: ("lesson_end:2:streak", "result", "blocked") in fixture.reports, "the answer was not told")
    assert page.evaluate("[PHONE.windows, PHONE.gestures]") == [1, [True]]
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    assert fixture.faults == []


def test_the_hand_feels_the_sample_notification_land_and_nothing_sounds(browser):
    """The reference app has a pulse and no sound where it asks for the permission."""
    fixture = no_sheet(OptinPage(age=1))
    page = fixture.open(browser)
    page.emulate_media(reduced_motion="no-preference")
    page.evaluate("loadCues()")
    listen(page)
    page.evaluate("() => { window.FELT = []; const cue = HSKCues.cue; HSKCues.cue = name => { FELT.push(name); cue(name); }; }")
    fixture.finish(page, freezes=1)
    expect(page.locator("#hsk-optin[data-optin=page] .oi-note")).to_be_visible()
    page.wait_for_function("FELT.includes('nudge')")
    assert "nudge" not in heard(page)
    assert fixture.faults == []


def test_the_new_lesson_ending_and_the_streak_come_before_the_reason(browser):
    """The card shell's own ending (`card_shell`) keeps the order: result, streak, one reason, the course."""
    fixture = no_sheet(OptinPage(age=1))
    fixture.data["card_shell"] = 2
    page = fixture.open(browser)
    page.evaluate(START, cards("meaning_guess", 1)[:1])
    page.wait_for_function("window.HSKResult && window.HSKPandaResults")
    page.evaluate("document.querySelector('#flow').classList.remove('on')")
    page.evaluate("optin => optinLesson({optin})", fixture.ask(freezes=1))
    page.wait_for_function("window.HskPwaOptin")
    page.evaluate(FINISH, dict(correct=9, graded=12, seconds=400, xp=35,
                               streak={"prev": 3, "now": 4, "extended": True, "reset": False}))
    result, ask = page.locator("#levelup.on .rs-top"), page.locator("#hsk-optin[data-optin=page]")
    expect(result).to_be_visible()
    expect(ask).to_have_count(0)
    page.locator("#lu-cta").click()
    expect(result).to_have_count(0)
    expect(ask).to_have_count(0)
    page.locator("#lu-cta").click()
    expect(ask.locator("h2")).to_have_text(COPY["uz"]["freeze"])
    ask.locator("[data-optin-main]").click()
    expect(page.locator("#hsk-optin, #levelup.on")).to_have_count(0)
    expect(page.locator("#s-course")).to_have_class(re.compile(r"\bon\b"))
    assert page.evaluate("PHONE.windows") == 1
    assert fixture.faults == []


@pytest.mark.parametrize("state", ["allowed", "own_off", "turned_off", "not_installed", "closed"])
def test_nothing_is_asked_where_there_is_nothing_to_ask(browser, state):
    fixture = OptinPage(permission="granted" if state in ("allowed", "own_off") else "default",
                        off=state == "turned_off", enabled=state != "closed")
    fixture.subscribed = state == "allowed"
    if state == "not_installed":
        fixture.phone = fixture.phone.replace("Object.defineProperty(navigator, 'standalone', {configurable: true, value: true});", "")
    page = fixture.open(browser)
    page.wait_for_timeout(3200)
    if state != "closed":
        fixture.finish(page, freezes=1) if state != "turned_off" else None
    page.wait_for_timeout(300)
    expect(page.locator("#hsk-optin-bar, #hsk-optin")).to_have_count(0)
    assert not [row for row in fixture.reports if row[0] != "state"]
    if state == "closed":
        assert page.evaluate("typeof HskPwaOptin") == "undefined", "the module is not even loaded"
        # Today's app: the first tap asks once.
        page.mouse.click(5, 400)
        until(page, lambda: page.evaluate("PHONE.windows") == 1, "today's first tap changed")
    else:
        page.mouse.click(5, 400)
        page.wait_for_timeout(300)
        assert page.evaluate("PHONE.windows") == 0
    assert fixture.faults == []


def test_the_module_is_the_page_the_course_names():
    page = (ROOT / "app/static/course-v3.html").read_text(encoding="utf-8")
    assert page.count("paintOptin()") == 2 and page.count("HskPwaOptin.lessonEnd(") == 1
    assert "if(MAP&&MAP.optin)optinModule()" in page, "the server alone opens it, and never for Telegram"


ASKED_EARLIER = [{"key": "onboarding:1", "action": "shown"}, {"key": "onboarding:1", "action": "accept"}]


def after_onboarding(answer, **kwargs):
    """The course right after an onboarding that asked (E1), before anything was told."""
    view = OptinPage(age=0, permission={"granted": "granted", "blocked": "denied"}[answer], **kwargs)
    kept = ASKED_EARLIER + [{"key": "onboarding:1", "action": "result", "permission": answer}]
    view.phone += f"""; if (!localStorage.getItem('seeded')) {{ localStorage.setItem('seeded', '1');
      localStorage.setItem('hsk_pwa_optin_onboarding', JSON.stringify({json.dumps(kept)})); }}"""
    return view


KEPT = "localStorage.getItem('hsk_pwa_optin_onboarding')"
TOLD = [("onboarding:1", "shown"), ("onboarding:1", "accept")]


def about_onboarding(view):
    return [item for item in view.reports if item[0] == "onboarding:1"]


def test_a_permission_given_in_the_onboarding_is_told_and_subscribed(browser):
    view = after_onboarding("granted")
    page = view.open(browser)
    page.wait_for_function(f"{KEPT} === null")
    assert about_onboarding(view) == TOLD + [("onboarding:1", "result", "granted")]
    assert view.push == ["subscribe"] and page.evaluate("PHONE.windows") == 0
    assert [event["event"] for event in view.events] == ["optin_shown", "optin_answered", "optin_system_result"]
    page.reload(wait_until="networkidle")
    assert len(about_onboarding(view)) == 3 and view.push == ["subscribe"], "once"
    assert not view.errors, view.errors


def test_a_refusal_in_the_onboarding_is_told_and_nothing_is_asked_the_same_day(browser):
    view = after_onboarding("blocked")
    page = view.open(browser)
    page.wait_for_function(f"{KEPT} === null")
    page.wait_for_timeout(2000)
    assert about_onboarding(view) == TOLD + [("onboarding:1", "result", "blocked")]
    assert view.push == [] and page.locator("#hsk-optin,#hsk-optin-bar").count() == 0
    assert rules._kept(view.profile, "pwa")["on"] == view.now.date().isoformat()


def test_a_refused_subscription_is_made_at_the_next_tap(browser):
    view = after_onboarding("granted")
    view.phone += """; { const manager = navigator.serviceWorker, first = manager.getRegistration;
      let tries = 0; const real = PushManager;
      manager.getRegistration = () => first().then(found => ({...found, pushManager: {...found.pushManager,
        subscribe: () => tries++ ? found.pushManager.subscribe() : Promise.reject(new Error('gesture'))}}));
      manager.register = manager.getRegistration; }"""
    page = view.open(browser)
    page.wait_for_timeout(800)
    assert view.push == [] and page.evaluate(KEPT) == "[]"
    page.locator("#s-course").click(position={"x": 4, "y": 200})
    page.wait_for_function(f"{KEPT} === null")
    assert view.push == ["subscribe"]


def test_what_the_server_did_not_hear_is_told_at_the_next_opening(browser):
    view = after_onboarding("granted")
    down, serve = [True], view.serve
    view.serve = lambda route: route.abort() if down[0] and "pwa/preferences" in route.request.url else serve(route)
    page = view.open(browser)
    page.wait_for_timeout(500)
    assert view.reports == [] and len(page.evaluate(f"JSON.parse({KEPT})")) == 3
    down[0] = False
    page.reload(wait_until="networkidle")
    page.wait_for_function(f"{KEPT} === null")
    assert about_onboarding(view) == TOLD + [("onboarding:1", "result", "granted")] and view.push == ["subscribe"]
