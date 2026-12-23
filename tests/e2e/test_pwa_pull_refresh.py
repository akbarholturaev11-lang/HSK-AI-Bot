"""NXT-001 2.10 (decision 14): PWA pull-to-refresh refreshes the tab in place.

Chromium or WebKit (PWA_E2E_ENGINE), with the production-like course document
and isolated API fixtures that can answer, hold or fail. One exact finger
distance (140 px) arms the ring; a shorter release asks nothing. Released armed,
the ring spins for at least 600 ms while the tab's regions show their existing
skeletons in place and the header and nav stay real. Success renders the new
content where the old one was; a failure puts the old content back with one
`courseLoadError.body` toast. The page reloads only when its HTML is newer.
"""
import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from tests.e2e.test_pwa_installed_trial import browser, real_pwa_document  # noqa: F401
from tests.e2e.test_pwa_learning_parity import ORIGIN
from tests.e2e.test_pwa_pro_sheet import ProPage

ROOT = Path(__file__).resolve().parents[2]
MODIFIED = "Mon, 23 Nov 2026 09:15:45 GMT"
NEWER = "Mon, 23 Nov 2026 10:02:11 GMT"
APIS = {"/api/v3/pwa/map": "map", "/api/v3/pwa/gamification": "rating",
        "/api/v3/pwa/profile": "profile", "/api/v3/pwa/invite": "friends"}
RING = "document.getElementById('hsk-pwa-refresh-ring')"


def board(prefix, count=8):
    return {"ok": True, "league": "Bronze", "league_size": count,
            "leaderboard": [{"name": f"{prefix} {i}", "rank": i, "xp": 100 - i * 10, "total_xp": 900 - i * 25}
                            for i in range(1, count + 1)]}


def accuracy(overall, today):
    return {"ok": True, "stats": {"answer_accuracy": {"overall": {"percent": overall}, "today": {"percent": today}}}}


class RefreshPage(ProPage):
    """The course; its map, rating, profile and friends reads answer, wait or fail."""

    def __init__(self, language="ru"):
        super().__init__(language)
        self.modified = MODIFIED
        self.documents = []
        self.reads = []
        self.held = []
        self.mode = {}
        self.round = "A"
        self.data["progress"]["xp"] = 120

    def reply(self, name, route):
        if name == "map":
            route.fulfill(json=self.data, headers={"X-HSK-PWA-User-ID": str(self.owner_id)})
        elif name == "rating":
            route.fulfill(json=board(self.round))
        elif name == "profile":
            route.fulfill(headers={"X-HSK-PWA-User-ID": str(self.owner_id)},
                          json=accuracy(77, 50) if self.round == "A" else accuracy(64, 31))
        else:
            route.fulfill(json={"ok": True, "joined_count": 1 if self.round == "A" else 2,
                                "active_count": 0, "required": 2, "referrals": []})

    def serve(self, route):
        request = route.request
        path = urlsplit(request.url).path
        if path == "/iphone-pwa/course":
            self.documents.append((request.resource_type, request.url))
            route.fulfill(content_type="text/html", body=real_pwa_document(),
                          headers={"Last-Modified": self.modified, "Cache-Control": "private, no-cache"})
        elif path in APIS:
            name = APIS[path]
            self.reads.append(name)
            mode = self.mode.get(name, "ok")
            if mode == "hold":
                self.held.append((name, route))
            elif mode == "fail":
                route.fulfill(status=503, json={"ok": False})
            else:
                self.reply(name, route)
        else:
            super().serve(route)

    def release_held(self):
        while self.held:
            name, route = self.held.pop(0)
            if self.mode.get(name) == "fail_held":
                route.fulfill(status=503, json={"ok": False})
            else:
                self.reply(name, route)

    def open(self, browser, width=390, reduced=True):
        context = browser.new_context(viewport={"width": width, "height": 844}, is_mobile=True, has_touch=True,
                                      reduced_motion="reduce" if reduced else "no-preference")
        page = context.new_page()
        page.set_default_timeout(15000)
        page.errors = []
        page.on("pageerror", lambda error: page.errors.append(str(error)))
        page.route("**/*", self.serve)
        page.goto(ORIGIN + "/iphone-pwa/course?lang=" + self.lang + "&onboarded=1", wait_until="networkidle")
        page.wait_for_function("window.MAP && MAP.authenticated && window.PWA_COURSE_USER_ID")
        page.locator("#hsk-launch-splash:not(.is-done)").wait_for(state="hidden")
        return page


# A finger on the page: touchstart at y=200, then each offset in turn, one per frame.
# Returns the ring's state before the release (the release itself is optional).
PULL_JS = """([offsets, release]) => new Promise(resolve => {
  const x = 195, target = (window.__ptrTarget && document.querySelector(window.__ptrTarget)) || document.elementFromPoint(x, 240) || document.body;
  const fire = (type, y) => { const ev = new Event(type, {bubbles: true, cancelable: true});
    const t = {clientX: x, clientY: y, screenX: x, screenY: y, target, identifier: 1};
    Object.defineProperty(ev, 'touches', {value: type === 'touchend' ? [] : [t]});
    Object.defineProperty(ev, 'changedTouches', {value: [t]}); target.dispatchEvent(ev); };
  fire('touchstart', 200); let i = 0;
  (function step() {
    if (i < offsets.length) { fire('touchmove', 200 + offsets[i++]); requestAnimationFrame(step); return; }
    const ring = document.getElementById('hsk-pwa-refresh-ring');
    const state = ring ? ring.getAttribute('data-state') : null, color = ring ? ring.style.color : '';
    if (release) { window.__ptr.release = performance.now(); fire('touchend', 200 + offsets[offsets.length - 1]); }
    resolve({state, color}); })(); })"""

# Every frame after the release: when the tab's skeleton was first visible, and the
# ring's visible spin from its start to its end.
PROBE_JS = """skeleton => { const p = window.__ptr = {release: null, skeleton: null, spinFrom: null, spinTo: null,
    toasts: 0, run: true};
  const toast = document.getElementById('toast');
  new MutationObserver(() => { if (toast.classList.contains('on') && !p.toastOn) p.toasts++;
    p.toastOn = toast.classList.contains('on'); }).observe(toast, {attributes: true, attributeFilter: ['class']});
  (function tick() {
    const now = performance.now(), ring = document.getElementById('hsk-pwa-refresh-ring');
    if (p.release !== null && p.skeleton === null
        && [...document.querySelectorAll(skeleton)].some(n => n.getClientRects().length)) p.skeleton = now;
    const spinning = !!ring && ring.getAttribute('data-state') === 'spin';
    if (spinning && p.spinFrom === null) p.spinFrom = now;
    if (!spinning && p.spinFrom !== null && p.spinTo === null) p.spinTo = now;
    if (p.run) requestAnimationFrame(tick); })(); }"""

BOXES_JS = """sels => Object.fromEntries(Object.entries(sels).map(([k, s]) => {
  const e = [...document.querySelectorAll(s)].find(n => n.getClientRects().length);
  if (!e) return [k, null]; const r = e.getBoundingClientRect();
  return [k, [Math.round(r.top), Math.round(r.left), Math.round(r.width)]]; }))"""

TABS = {
    # tab: (skeleton selector, real anchors kept during the refresh,
    #       {skeleton part: settled part} that must line up, new-content check)
    "course": ("#s-course .pwa-ptr-skel",
               {"header": "#s-course .htop", "nav": "#nav"},
               {"#s-course .pwa-ptr-skel>:first-child": "#s-course .cmain>:first-child"},
               "document.querySelector('#s-course [data-progress=xp]').textContent.includes('345')"),
    "rating": ("#s-rating .hsk-pwa-section-loading",
               {"title": "#s-rating h1", "nav": "#nav"},
               {"#s-rating .rating-podium-list": "#s-rating .rating-podium-list",
                "#s-rating .lr": "#s-rating .lr"},
               "document.querySelector('#s-rating .lr .nm').textContent === 'B 1'"),
    # 2026-12-07: the free learner's carousel sits under the hero (owner); the accuracy rings are gone,
    # so the refreshed detail is checked in memory rather than on screen.
    "profile": ("#s-profile .pwa-ptr-skel",
                {"header": "#s-profile .htop", "hero": "#s-profile .phero", "nav": "#nav"},
                {"#s-profile .pwa-ptr-skel .pwa-profile-promo-slot": "#s-profile #hsk-profile-promo-root",
                 "#s-profile .pwa-ptr-skel .sech": "#s-profile .sech",
                 "#s-profile .pwa-ptr-skel .card2": "#s-profile .card2"},
                "PROFILE_DETAIL && PROFILE_DETAIL.stats.answer_accuracy.overall.percent === 64"
                " && MAP.progress.xp === 345"),
}
HELD = {"course": ["map"], "rating": ["rating"], "profile": ["map", "profile"]}


def messages(language):
    return json.loads((ROOT / f"localization/ui/{language}/course.json").read_text(encoding="utf-8"))["messages"]


def on_tab(page, tab):
    page.evaluate(f"App.show('{tab}')")
    if tab == "rating":
        page.wait_for_function("ratingMeta.loaded && !ratingMeta.loading && !ratingPending")
    if tab == "profile":
        page.wait_for_function("PROFILE_DETAIL && PROFILE_DETAIL.stats.answer_accuracy.overall.percent === 77")
        page.locator("#s-profile .phero + #hsk-profile-promo-root").wait_for()
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(300)


def wait_idle(page):
    page.wait_for_function(f"{RING} && {RING}.getAttribute('data-state') === 'idle'")


def assert_close(before, after, limit, label):
    for name, box in before.items():
        assert box is not None and after[name] is not None, (label, name, before, after)
        assert all(abs(a - b) <= limit for a, b in zip(box, after[name])), (label, name, box, after[name])


def test_one_exact_distance_arms_and_a_short_release_asks_nothing(browser):
    fixture = RefreshPage()
    page = fixture.open(browser)
    page.evaluate(PROBE_JS, TABS["course"][0])
    reads = len(fixture.reads)
    short = page.evaluate(PULL_JS, [[40, 90, 139], True])
    assert short == {"state": "pull", "color": ""}
    page.wait_for_timeout(700)
    assert fixture.reads[reads:] == []
    assert page.evaluate(f"{RING}.getAttribute('data-state')") == "idle"
    # Past the threshold and back short of it: un-armed, nothing asked.
    back = page.evaluate(PULL_JS, [[60, 120, 150, 130], True])
    assert back["state"] == "pull" and back["color"] == ""
    page.wait_for_timeout(700)
    assert fixture.reads[reads:] == []
    # Exactly 140 px: armed, in the accent colour; the release refreshes.
    armed = page.evaluate(PULL_JS, [[60, 120, 140], True])
    assert armed["state"] == "armed" and "--cin" in armed["color"]
    wait_idle(page)
    assert fixture.reads[reads:] == ["map"]
    assert page.errors == []


@pytest.mark.parametrize("tab", ["course", "rating", "profile"])
def test_the_tab_shows_its_skeletons_at_once_and_settles_in_place(browser, tab):
    fixture = RefreshPage()
    page = fixture.open(browser, reduced=False)
    on_tab(page, tab)
    skeleton, kept, pairs, fresh = TABS[tab]
    before_kept = page.evaluate(BOXES_JS, kept)
    before = page.evaluate(BOXES_JS, {settled: settled for settled in pairs.values()})
    page.evaluate(PROBE_JS, skeleton)
    for name in HELD[tab]:
        fixture.mode[name] = "hold"
    fixture.round, fixture.data["progress"]["xp"] = "B", 345
    reads = len(fixture.reads)
    assert page.evaluate(PULL_JS, [[60, 120, 180], True])["state"] == "armed"
    page.wait_for_function("window.__ptr.skeleton !== null")
    # The first frame after the release already shows the skeleton; the
    # header and nav stay real and in place.
    assert page.evaluate("window.__ptr.skeleton - window.__ptr.release") <= 200
    release = page.evaluate("window.__ptr.release")  # the next, ignored pull sets its own
    assert page.evaluate(f"{RING}.getAttribute('data-state')") == "spin"
    assert page.evaluate(f"{RING}.querySelector('svg').getAnimations()[0].effect.getTiming().duration") == 800
    assert_close(before_kept, page.evaluate(BOXES_JS, kept), 0, "kept while refreshing")
    during = page.evaluate(BOXES_JS, {skel: skel for skel in pairs})
    assert sorted(fixture.reads[reads:]) == sorted(HELD[tab])
    # Another pull while busy is ignored.
    page.evaluate(PULL_JS, [[60, 120, 180], True])
    page.wait_for_timeout(300)
    assert sorted(fixture.reads[reads:]) == sorted(HELD[tab])
    fixture.mode.clear()
    fixture.release_held()
    wait_idle(page)
    page.wait_for_function(fresh)
    after = page.evaluate(BOXES_JS, {settled: settled for settled in pairs.values()})
    # Each skeleton part sits where its content lands, the content where it was.
    assert_close({k: during[k] for k in pairs}, {k: after[v] for k, v in pairs.items()}, 8, "skeleton to content")
    assert_close(before, after, 1, "content before and after")
    assert_close(before_kept, page.evaluate(BOXES_JS, kept), 0, "kept after refresh")
    assert page.evaluate("window.scrollY") == 0
    assert page.locator("[data-pwa-ptr-hold], .pwa-ptr-skel").count() == 0
    probe = page.evaluate("window.__ptr")
    # The spin starts at the release itself (a loaded engine may draw its first frame
    # late) and lasts at least MIN_SPIN.
    assert probe["spinFrom"] - release <= 200
    assert probe["spinTo"] - release >= 600
    assert probe["toasts"] == 0
    assert page.errors == []


@pytest.mark.parametrize("tab", ["course", "rating", "profile"])
def test_a_failed_refresh_puts_the_old_content_back_with_one_toast(browser, tab):
    fixture = RefreshPage("uz")
    page = fixture.open(browser)
    on_tab(page, tab)
    region = f"document.getElementById('s-{tab}').innerText"
    old = page.evaluate(region)
    page.evaluate(PROBE_JS, TABS[tab][0])
    for name in HELD[tab]:
        fixture.mode[name] = "fail"
    page.evaluate(PULL_JS, [[60, 120, 180], True])
    wait_idle(page)
    page.wait_for_timeout(250)
    assert page.evaluate(region) == old
    assert page.locator("[data-pwa-ptr-hold], .pwa-ptr-skel").count() == 0
    assert page.evaluate("window.__ptr.toasts") == 1
    assert page.locator("#toast").inner_text() == messages("uz")["courseLoadError.body"]
    if tab == "profile":
        assert page.locator("#s-profile .hsk-pwa-profile-stats-error").count() == 0
    assert page.errors == []


def test_leaving_the_tab_hides_the_ring_and_its_regions_still_settle(browser):
    fixture = RefreshPage()
    page = fixture.open(browser)
    on_tab(page, "rating")
    page.evaluate(PROBE_JS, TABS["rating"][0])
    fixture.mode["rating"] = "hold"
    fixture.round = "B"
    page.evaluate(PULL_JS, [[60, 120, 180], True])
    page.evaluate("App.show('course')")
    page.wait_for_function(f"{RING}.style.opacity === '0'")
    assert page.evaluate(f"{RING}.getAttribute('data-state')") == "spin"
    fixture.mode.clear()
    fixture.release_held()
    wait_idle(page)
    page.evaluate("App.show('rating')")
    page.wait_for_function(TABS["rating"][3])
    assert page.errors == []


def test_only_a_newer_page_reloads_once(browser):
    fixture = RefreshPage()
    page = fixture.open(browser)
    assert page.evaluate("Date.parse(document.lastModified)") == page.evaluate(f"Date.parse({json.dumps(MODIFIED)})")
    navigations = [kind for kind, _ in fixture.documents if kind == "document"]
    assert len(navigations) == 1
    page.evaluate(PROBE_JS, TABS["course"][0])
    page.evaluate(PULL_JS, [[60, 120, 180], True])
    wait_idle(page)
    # The same date: one conditional read of the page, no reload. It asks the address the
    # page was loaded from (the one in the browser's cache), not the rewritten current one.
    assert [kind for kind, _ in fixture.documents] == ["document", "fetch"]
    assert fixture.documents[1][1] == fixture.documents[0][1]
    assert fixture.documents[1][1] != page.url
    fixture.modified = NEWER
    on_tab(page, "profile")
    with page.expect_navigation(wait_until="domcontentloaded"):
        assert page.evaluate(PULL_JS, [[60, 120, 180], True])["state"] == "armed"
    page.wait_for_function("window.MAP && MAP.authenticated")
    page.wait_for_timeout(1500)
    kinds = [kind for kind, _ in fixture.documents]
    assert kinds == ["document", "fetch", "fetch", "document"]
    assert urlsplit(page.url).query.endswith("tab=profile")
    assert page.evaluate("SCREEN") == "profile"


def test_no_refresh_over_a_sheet_or_the_pro_sheet(browser):
    fixture = RefreshPage()
    page = fixture.open(browser)
    page.evaluate(PROBE_JS, TABS["course"][0])
    reads = len(fixture.reads)
    page.evaluate("App.openSheet('<p>sheet</p>')")
    page.wait_for_function("document.getElementById('sheet').classList.contains('on')")
    assert page.evaluate(PULL_JS, [[60, 120, 180], True])["state"] is None
    page.evaluate("App.closeSheet()")
    page.wait_for_function("!document.getElementById('sheet').classList.contains('on')")
    page.evaluate("App.openPaywall('lockedLesson')")
    page.wait_for_function("!document.getElementById('hsk-inline-pro').hidden")
    assert page.evaluate(PULL_JS, [[60, 120, 180], True])["state"] is None
    page.wait_for_timeout(500)
    assert "map" not in fixture.reads[reads:]
    assert page.errors == []


def test_reduced_motion_shows_a_still_full_ring(browser):
    fixture = RefreshPage()
    page = fixture.open(browser, reduced=True)
    page.evaluate(PROBE_JS, TABS["course"][0])
    fixture.mode["map"] = "hold"
    page.evaluate(PULL_JS, [[60, 120, 180], True])
    page.wait_for_function(f"{RING}.getAttribute('data-state') === 'spin'")
    assert page.evaluate(f"{RING}.querySelector('svg').getAnimations().length") == 0
    dash = page.evaluate(f"{RING}.querySelector('circle').style.strokeDasharray").split()
    assert float(dash[0].rstrip("px,")) == pytest.approx(float(dash[1].rstrip("px")))
    fixture.mode.clear()
    fixture.release_held()
    wait_idle(page)


def test_swipe_started_on_sticky_plan_reloads_only_verified_plan_data(browser):
    fixture = RefreshPage()
    fixture.data["today"] = {
        "goal_xp": 50, "done_xp": 0,
        "tasks": [{"type": "continue_lesson", "available": True, "done": False, "ref": "hsk1:2"}],
    }
    page = fixture.open(browser)
    page.locator("#s-course .tplan .tnode").wait_for()
    page.evaluate(PROBE_JS, TABS["course"][0])
    page.evaluate("window.__ptrTarget='#s-course .tplan .tnode'; window.scrollTo(0, 210)")
    page.wait_for_function("window.scrollY > 0")
    fixture.data["today"]["done_xp"] = 20
    fixture.data["today"]["tasks"][0]["done"] = True
    before = len(fixture.reads)
    assert page.evaluate(PULL_JS, [[65, 120, 150], True])["state"] == "armed"
    wait_idle(page)
    assert fixture.reads[before:] == ["map"]
    assert page.locator("#s-course .tplan .tplan-h b").inner_text() == "20"
    assert page.evaluate("MAP.today.tasks[0].done") is True
    assert not page.errors


def test_settings_has_no_profile_duplicate_and_course_goal_opens_locally(browser):
    fixture = RefreshPage()
    page = fixture.open(browser)
    page.evaluate("App.goalPicker()")
    assert page.locator("#sheet.on .daily-xp-options").is_visible()
    assert page.evaluate("SCREEN") == "course"
    page.keyboard.press("Escape")
    page.evaluate("App.show('profile'); App.openSettings()")
    assert page.locator("#s-settings.on .settings-section .srow").count() >= 4
    assert page.locator("#s-settings .pwa-set-profile, #s-settings [onclick*=pwaProfileEdit]").count() == 0
    assert not page.errors


def telegram_course_page(browser, swipes_can_be_disabled):
    """The bundled refresh script on the Telegram course, with an SDK that, like
    telegram-web-app.js, only turns its swipe to minimize off on Bot API 7.7+."""
    page = browser.new_page()
    supported = "true" if swipes_can_be_disabled else "false"
    doc = """<div id="s-course" class="scr on"><div class="tplan"><div class="tplan-c">
      <button id="step">Plan</button></div></div></div>
      <div id="s-rating" class="scr"><button id="rating-row">Rating</button></div>
      <div id="s-profile" class="scr"><button id="profile-row">Profile</button></div>
      <div id="s-mashq" class="scr"><button id="mashq-row">Practice</button></div>
      <script>window.INIT_DATA='test'; window.__ptr={}; window.__ptrTarget='#step'; window.calls=[];
      window.pwaPullRefresh = tab => { calls.push(tab); return Promise.resolve(true); };
      window.Telegram={WebApp:{isVerticalSwipesEnabled:true,
        disableVerticalSwipes(){ calls.push('disable'); if (SUPPORTED) this.isVerticalSwipesEnabled=false; },
        enableVerticalSwipes(){ calls.push('enable'); if (SUPPORTED) this.isVerticalSwipesEnabled=true; }}};
      </script><script src="/course_v3_data/iphone-pwa-refresh.js"></script>""".replace("SUPPORTED", supported)
    script = (ROOT / "app/static/course_v3_data/iphone-pwa-refresh.js").read_text()
    page.route("**/course-v3.html", lambda route: route.fulfill(content_type="text/html", body=doc))
    page.route("**/iphone-pwa-refresh.js", lambda route: route.fulfill(content_type="application/javascript", body=script))
    page.goto(ORIGIN + "/course-v3.html")
    return page


def test_telegram_course_swipe_refreshes_in_place_and_only_owns_course_gesture(browser):
    # Isolate the same bundled refresh script and the native SDK calls. The
    # existing shared map consumer is exercised by the sticky-plan test.
    page = telegram_course_page(browser, swipes_can_be_disabled=True)
    assert page.evaluate("Telegram.WebApp.isVerticalSwipesEnabled") is False
    assert page.evaluate(PULL_JS, [[60, 100, 150], True])["state"] == "armed"
    wait_idle(page)
    page.locator("#s-course").evaluate("(el) => el.classList.remove('on')")
    page.wait_for_function("calls.length === 3")
    assert page.evaluate("calls") == ["disable", "course", "enable"]
    assert page.url.endswith("/course-v3.html")


def test_telegram_rating_and_profile_refresh_like_the_pwa_and_other_tabs_keep_the_native_swipe(browser):
    # NXT-019: Rating and Profile refresh on Telegram too. The native swipe to
    # minimize stays off across the refreshable tabs and returns elsewhere.
    page = telegram_course_page(browser, swipes_can_be_disabled=True)
    show = "(id) => document.querySelectorAll('.scr').forEach(s => s.classList.toggle('on', s.id === id))"
    for tab in ("rating", "profile"):
        page.evaluate(show, "s-" + tab)
        page.evaluate("(sel) => { window.__ptrTarget = sel; }", "#" + tab + "-row")
        assert page.evaluate(PULL_JS, [[60, 100, 150], True])["state"] == "armed"
        wait_idle(page)
    assert page.evaluate("calls") == ["disable", "rating", "profile"]
    page.evaluate(show, "s-mashq")
    page.wait_for_function("calls.length === 4")
    assert page.evaluate("calls")[-1] == "enable"
    page.evaluate("(sel) => { window.__ptrTarget = sel; }", "#mashq-row")
    assert page.evaluate(PULL_JS, [[60, 100, 150], True])["state"] != "armed"
    page.wait_for_timeout(700)
    assert page.evaluate("calls") == ["disable", "rating", "profile", "enable"]


def test_telegram_before_bot_api_7_7_keeps_its_own_pull_and_never_refreshes(browser):
    # The owner's rule: pulling down must never minimize the Mini App while it
    # refreshes. An older client cannot turn its swipe off, so no refresh starts.
    page = telegram_course_page(browser, swipes_can_be_disabled=False)
    assert page.evaluate("Telegram.WebApp.isVerticalSwipesEnabled") is True
    assert page.evaluate(PULL_JS, [[60, 100, 150], True])["state"] is None
    page.wait_for_timeout(700)
    assert page.evaluate("calls") == ["disable"]
    assert page.evaluate(RING) is None


def seed_today(fixture):
    fixture.data["today"] = {
        "goal_xp": 50, "done_xp": 5,
        "tasks": [{"type": "continue_lesson", "available": True, "done": False, "ref": "hsk1:2"}],
    }


def test_missing_today_never_displays_stale_xp_or_steps_and_manual_retry_recovers(browser):
    fixture = RefreshPage()
    seed_today(fixture)
    page = fixture.open(browser)
    card = page.locator("#s-course .tplan")
    assert card.locator(".tplan-h b").inner_text() == "5"
    saved = fixture.data.pop("today")
    before = len(fixture.reads)
    assert page.evaluate("refreshCourseProgress(true)") is False
    assert fixture.reads[before:] == ["map", "map"]
    assert card.locator(".tplan-h b, .tnode").count() == 0
    assert page.locator("#s-course .crail .rl-task").count() == 0
    assert page.evaluate("MAP.today") is None
    assert page.locator("#s-course .htop [data-progress=xp]").is_visible()
    saved["done_xp"] = 30
    saved["tasks"][0]["done"] = True
    fixture.data["today"] = saved
    before = len(fixture.reads)
    card.locator(".tplan-retry").click()
    card.locator(".tnode.done").wait_for()
    assert card.locator(".tplan-h b").inner_text() == "30"
    assert fixture.reads[before:] == ["map"]
    assert not page.errors


def test_transient_today_refresh_failure_retries_once_and_recovers_automatically(browser):
    fixture = RefreshPage()
    seed_today(fixture)
    page = fixture.open(browser)
    path = "**/api/v3/pwa/map?*"
    reads = []

    def respond(route):
        reads.append(route.request.method)
        if len(reads) == 1:
            route.abort("internetdisconnected")
            return
        fixture.data["today"]["done_xp"] = 25
        fixture.reply("map", route)

    page.route(path, respond)
    assert page.evaluate("refreshCourseProgress(true)") is True
    assert reads == ["POST", "POST"]
    assert page.locator("#s-course .tplan .tplan-h b").inner_text() == "25"
    assert page.locator("#s-course .tplan-retry").count() == 0
    assert not page.errors
