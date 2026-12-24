"""Course friends on both learner web hosts, with the real page and a mocked server.

The same steps run in the Telegram Mini App and in the PWA: ask from the
rating, answer a request, switch Friends off, invite, enter a code, remove.
Closed or unreachable, every screen has to stay what it was. No account data,
no production request. `FRIENDS_REVIEW_DIR` keeps the screenshots.
"""
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from playwright.sync_api import sync_playwright

from tests.e2e.sounds import heard, listen
from tests.e2e.test_pwa_progressive_sections import pwa_document
from tests.pwa_layout_geometry import assert_reserved_layout, capture_geometry

STATIC = Path(__file__).resolve().parents[2] / "app/static"
ORIGIN = "http://hsk-ai.local"
PATHS = {"telegram": "/course-v3.html", "pwa": "/iphone-pwa/course"}
CODE = "7f3a9c21"
LINK = f"https://hskai.app/i/{CODE}"
NAMES = ["Madina", "Sherzod", "Дилноза", "Bobur", "Farhod", "Akbar", "Сабрина", "Jasur", "Ҷамшед", "Nilufar"]
ME = 5


def qr_rows():
    try:
        import segno
    except ImportError:  # the browser jobs install no backend packages
        return ["10" * 14 + "1", "01" * 14 + "0"] * 14 + ["1" * 29]
    return ["".join(str(int(bool(cell))) for cell in row) for row in segno.make(LINK, error="m", micro=False).matrix]


def card(index, state, **more):
    row = {"person_ref": f"r{index}", "name": NAMES[index], "avatar_key": "", "state": state, **more}
    if state == "friend":
        row = {"streak": 0, "studied_today": False, "weekly_xp": 980 - index * 85, **row}
    return row


def full():
    return [card(8, "asks_you"),
            card(1, "friend", avatar_key="panda_cheer", streak=12, studied_today=True, invite="active"),
            card(6, "friend", streak=3), card(7, "friend"),
            card(3, "asked"), card(9, "none", invite="pending"), card(4, "blocked")]


class Web:
    """One course page of one host with a small stateful friends server."""

    def __init__(self, playwright, host, *, lang="uz", width=390, people=None, open_=True,
                 friends_on=True, child=False, query="", alias=None, waiting=None, switches=None):
        self.host, self.lang, self.open, self.friends_on, self.child = host, lang, open_, friends_on, child
        self.people = full() if people is None else people
        self.alias = alias or {}  # the rating's name of a protected learner
        # Who asked from the rating while this learner's age is unknown; None: it is known.
        self.waiting = waiting
        self.switches = switches  # friend quests and reminders, sent only to a learner who has Quests
        self.fail, self.hold, self.held = set(), set(), []
        self.calls, self.errors = [], []
        self.browser = getattr(playwright, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        self.page = page = self.browser.new_page(
            viewport={"width": width, "height": 568 if width == 320 else 844}, is_mobile=True, has_touch=True,
            reduced_motion="reduce",
            device_scale_factor=int(os.getenv("FRIENDS_REVIEW_SCALE", "1")))
        page.set_default_timeout(15000)
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        page.route("**/*", self.serve)
        page.add_init_script("window.__shared=[];navigator.share=d=>{__shared.push(d.url);return Promise.resolve()};")
        page.goto(f"{ORIGIN}{PATHS[host]}?lang={lang}{query}", wait_until="domcontentloaded")
        page.wait_for_function("() => typeof MAP !== 'undefined' && MAP && MAP.units")
        if open_:
            page.wait_for_function("() => MAP.friends !== true || window.HskFriends")

    # ---- server
    def serve(self, route):
        url = urlsplit(route.request.url)
        path = url.path.replace("/api/v3/pwa/", "/api/v3/")
        owner = {"X-HSK-PWA-User-ID": "31"}
        if url.path in PATHS.values():
            html = pwa_document() if self.host == "pwa" else (STATIC / "course-v3.html").read_text(encoding="utf-8")
            route.fulfill(content_type="text/html", body=html)
        elif path.endswith("/telegram-web-app.js"):
            route.fulfill(content_type="application/javascript", body=(
                "window.Telegram={WebApp:{initData:'query_id=friends',initDataUnsafe:{user:{id:31}},platform:'ios',"
                "version:'8.0',ready(){},expand(){},setHeaderColor(){},setBackgroundColor(){},onEvent(){},offEvent(){},"
                "openTelegramLink(u){__shared.push(u)},"
                "BackButton:{show(){this.isVisible=true},hide(){this.isVisible=false},onClick(f){this.press=f}}}};"))
        elif path == "/api/v3/pwa-auth/session":
            route.fulfill(json={"ok": True, "user_id": 31, "csrf": "test-csrf"})
        elif path in ("/api/v3/map", "/api/miniapp/course-map"):
            route.fulfill(json=self.map(), headers=owner)
        elif path in ("/api/miniapp/gamification", "/api/v3/gamification"):
            route.fulfill(json=self.rating(), headers=owner)
        elif path == "/api/v3/invite":
            self.calls.append(("invite", parse_qs(url.query)))
            route.fulfill(json=self.referrals(), headers=owner)
        elif path == "/api/v3/notifications":
            route.fulfill(json={"ok": True, "notifications": [
                {"id": 2, "key": "friend_request", "title": "Yangi do'stlik so'rovi", "action": "rating",
                 "body": "Do'stlar bo'limida javob bering.", "created_at": "2026-12-22T10:00:00+00:00"},
                {"id": 1, "key": "rating_overtaken", "title": "Reytingda o'zib ketishdi", "action": "rating",
                 "body": "Bitta dars yetadi.", "created_at": "2026-12-21T10:00:00+00:00"}]}, headers=owner)
        elif path == "/api/v3/account-notices":
            route.fulfill(json={"ok": True, "notices": [], "payment_reviews": [], "payment_action": None},
                          headers=owner)
        elif path.startswith("/api/v3/friends/"):
            self.friends(route, path.rsplit("/", 1)[1])
        elif path.startswith("/api/"):
            route.fulfill(status=404, json={"ok": False, "error": "not_mocked"})
        else:
            file = (STATIC / path.lstrip("/")).resolve()
            if file.is_file() and file.is_relative_to(STATIC.resolve()):
                route.fulfill(path=str(file), content_type=mimetypes.guess_type(file)[0] or "application/octet-stream")
            else:
                route.fulfill(status=404, body="")

    def map(self):
        payload = json.loads((STATIC / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
        payload.update(ok=True, authenticated=True, level="hsk1", user={
            "name": "Akbar", "avatar": "阿", "language": self.lang, "is_paid": True, "state": "TRIAL_ACTIVE",
            "onboarding_completed": True})
        if self.open:
            payload["friends"] = True
        return payload

    def rows(self):
        return [{"rank": i + 1, "name": self.alias.get(i, name), "telegram_id": 9000 + i, "username": "", "xp": 980 - i * 85,
                 "league_points": 980 - i * 85, "total_xp": 5400 - i * 300, "course_level": "hsk1",
                 "completed_lessons": 12, "is_paid": i in (0, 3), "is_current_user": i == ME, "league": "Silver",
                 **({"challenge_ref": f"r{i}"} if self.open else {})} for i, name in enumerate(NAMES)]

    def rating(self):
        return {"ok": True, "league": "Silver", "league_size": 191, "xp": 2400, "weekly_xp": 555, "daily_xp": 40,
                "streak": 5, "weekly_reset_seconds": 300000, "leaderboard": self.rows(), "week_activity_dates": []}

    def referrals(self):
        rows = self.rows()
        return {"ok": True, "link": f"https://hskai.app/apps?ref={CODE}", "share_text": "Salom!", "joined_count": 3,
                "active_count": 1, "required": 5,
                "referrals": [{**rows[1], "status": "active"}, {**rows[9], "status": "pending"}]}

    def friends(self, route, command):
        body = json.loads(route.request.post_data or "{}")
        self.calls.append((command, body))
        if command in self.hold:
            self.held.append((route, command, body))
        else:
            self.answer(route, command, body)

    def answer(self, route, command, body):
        if command in self.fail:
            return route.fulfill(status=500, json={"ok": False, "error": "server_error"})
        if command == "overview":
            answer = {"ok": True, "enabled": self.open}
            if self.open:
                answer.update(self.switches or {})
                order = {state: at for at, state in enumerate(("asks_you", "friend", "asked", "blocked", "none"))}
                answer.update(friends_on=self.friends_on, rating_add=not self.child,
                              age_needed=self.waiting is not None, waiting=len(self.waiting or []), invite={"code": CODE, "link": LINK, "qr": qr_rows()},
                              people=sorted(self.people, key=lambda p: order[p["state"]]) if self.friends_on else [])
            return route.fulfill(json=answer)
        if command == "settings" and "birth_year" in body:
            self.child = body["birth_year"] > 2013
            self.people += [] if self.child else self.waiting
            self.waiting = None
            return route.fulfill(json={"ok": True, "age_needed": False, "rating_add": not self.child})
        if command == "settings" and "friends_on" not in body:
            self.switches.update(body)
            return route.fulfill(json={"ok": True, **self.switches})
        if command == "settings":
            self.friends_on = body["friends_on"]
            return route.fulfill(json={"ok": True, "friends_on": self.friends_on})
        index = {"aaaaaaa2": 2, CODE: ME}.get(body.get("code")) if "code" in body else int(body["person_ref"][1:])
        if index is None:
            return route.fulfill(status=404, json={"ok": False, "error": "friend_not_found"})
        was = next((p for p in self.people if p["person_ref"] == f"r{index}"), card(index, "none"))
        if index == ME:
            return route.fulfill(json={"ok": True, "person": card(ME, "self")})
        if command == "action":
            if body["action"] in self.fail:
                return route.fulfill(status=409, json={"ok": False, "error": "friend_limit"})
            linked = "code" in body or was.get("invite") or was["state"] == "asks_you"
            if self.waiting is not None and body["action"] == "add" and not linked:
                return route.fulfill(status=409, json={"ok": False, "error": "friend_age_needed"})
            state = {"add": "friend" if was["state"] == "asks_you" else "asked", "remove": "none", "block": "blocked",
                     "unblock": "none"}[body["action"]]
            self.people = [p for p in self.people if p is not was]
            invite = {"invite": was["invite"]} if was.get("invite") else {}
            was = card(index, state)
            if state != "none" or invite:
                self.people.append({**was, **invite})
        route.fulfill(json={"ok": True, "person": {k: v for k, v in was.items() if k != "invite"}})

    # ---- steps
    def count(self, command):
        return sum(1 for name, _ in self.calls if name == command)

    def open_rating(self):
        self.page.evaluate("App.show('rating')")
        self.page.locator("#s-rating button.lr").first.wait_for()

    def open_friends(self):
        self.page.evaluate("App.openFriends()")
        self.page.locator("#s-rating .fr-screen").wait_for()

    def rated(self, index):
        self.page.locator("#s-rating button.lr").nth(index).click()
        self.page.locator("#upov.on #upov-friend > *:not(.fr-sk)").first.wait_for()

    def back(self):
        if self.host == "telegram":
            self.page.evaluate("Telegram.WebApp.BackButton.press()")
        else:
            self.page.evaluate("NavBack.goBack();NavBack.sync()")

    def shot(self, name):
        folder = os.getenv("FRIENDS_REVIEW_DIR")
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
            self.page.wait_for_timeout(300)
            self.page.screenshot(path=f"{folder}/{self.host}-{name}.png")

    def fits(self):
        """Nothing wider than the screen, every control at least 44 px high."""
        found = self.page.evaluate("""() => {
          const bad = [], roots = ['#s-rating .fr-screen', '#s-rating .fr-head', '#upov.on #upov-friend', '#upov.on .uptop #upov-more', '#sheet.on .fr-sheet'];
          if (document.documentElement.scrollWidth > innerWidth) bad.push('page is wider than the screen');
          for (const root of roots) for (const box of document.querySelectorAll(root)) {
            for (const el of box.querySelectorAll('button,input')) {
              const r = el.getBoundingClientRect();
              if (!r.width) continue;
              if (r.height < 43.5) bad.push('low ' + r.height + ' ' + el.outerHTML.slice(0, 90));
              if (r.left < 0 || r.right > innerWidth + .5) bad.push('outside ' + el.outerHTML.slice(0, 90));
            }
            for (const el of box.querySelectorAll('*')) if (!el.closest('svg') && !el.closest('.hsk-ntag') /* «Yangi» waits out of sight */ && el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).display !== 'inline')
              bad.push('clipped ' + el.outerHTML.slice(0, 90));
          }
          return bad; }""")
        assert found == []

    def done(self):
        assert self.errors == []
        self.browser.close()


@pytest.fixture
def web():
    pages = []
    with sync_playwright() as playwright:
        def start(host, **options):
            pages.append(Web(playwright, host, **options))
            return pages[-1]
        yield start
        for page in pages:
            page.done()


hosts = pytest.mark.parametrize("host", ["telegram", "pwa"])


@hosts
def test_add_from_the_rating_then_remove_with_one_question(web, host):
    w = web(host)
    page = w.page
    w.open_rating()
    page.locator("#s-rating .fr-count:not([hidden])").wait_for()
    assert page.locator("#s-rating .fr-count").inner_text() == "1"
    w.shot("rating")
    w.rated(2)
    w.shot("person-none")
    listen(page)
    page.locator("#upov-friend .fr-btn.pri").click()
    page.locator("#upov-friend .fr-is.wait").wait_for()
    assert heard(page) == ["ask"]
    assert w.calls[-1] == ("action", {"action": "add", "person_ref": "r2"})
    w.fits()
    page.locator("#upov-friend .fr-btn").click()  # cancel the request
    page.locator("#upov-friend .fr-btn.pri").wait_for()
    assert heard(page) == ["ask"], "taking a request back is quiet"
    w.back()
    page.wait_for_function("() => !document.querySelector('#upov.on')")

    w.rated(1)  # a friend: a quiet text, the rest behind "…"
    assert page.locator("#upov-friend .fr-btn").count() == 0
    assert page.locator("#upov .fr-chip").count() == 2
    w.shot("person-friend")
    page.locator("#upov-more .fr-ib").click()
    w.shot("person-menu")
    page.locator('[data-fr="askremove"]').click()
    page.locator("#sheet.friends-confirm").wait_for()
    w.fits()
    w.shot("confirm")
    before = w.count("action")
    page.locator('#sheet [data-fr="close"]').click()
    assert w.count("action") == before and page.locator("#sheet.on").count() == 0
    page.locator("#upov-more .fr-ib").click()
    page.locator('[data-fr="askremove"]').click()
    page.locator('#sheet [data-fr="confirm"]').click()
    page.locator("#upov-friend .fr-btn.pri").wait_for()
    assert w.calls[-1] == ("action", {"action": "remove", "person_ref": "r1"})
    # The Telegram id of another learner is never a name for this feature.
    assert not any("9001" in json.dumps(body) for name, body in w.calls if name == "action")


@hosts
def test_friends_screen_answers_requests_and_goes_back_one_step(web, host):
    w = web(host)
    page = w.page
    w.open_rating()
    page.locator("#s-rating .fr-head .fr-ib").click()
    page.locator('#s-rating [data-fr="add"][data-ref="r8"]').wait_for()
    w.fits()
    w.shot("friends")
    listen(page)
    page.locator('#s-rating [data-fr="add"][data-ref="r8"]').click()
    page.locator('#s-rating [data-fr="open"][data-ref="r8"] .fr-xp, #s-rating .fr-row:has([data-ref="r8"]) .fr-xp').wait_for()
    assert page.locator("#toast.on .fr-met .fr-av").count() == 2  # the learner and the new friend meet
    assert heard(page) == ["friends"]
    w.shot("now-friends")
    page.locator('#s-rating [data-fr="open"][data-ref="r1"]').click()
    page.locator("#upov.on .stats").wait_for()
    w.back()
    page.wait_for_function("() => !document.querySelector('#upov.on')")
    assert page.locator("#s-rating .fr-screen").count() == 1
    w.back()
    page.locator("#s-rating .rating-podium").wait_for()
    w.back()
    page.wait_for_function("() => SCREEN === 'course'")


def test_a_friend_notice_opens_friends_and_another_one_the_rating(web):
    page = web("pwa").page
    page.evaluate("() => HskPwaInbox.open()")
    page.locator(".hsk-pwa-notice-row", has_text="Yangi do'stlik so'rovi").click()
    page.locator('#s-rating .fr-screen [data-fr="add"][data-ref="r8"]').wait_for()
    page.evaluate("() => HskPwaInbox.open()")
    page.locator(".hsk-pwa-notice-row", has_text="Reytingda o'zib ketishdi").click()
    page.locator("#s-rating .rating-podium").wait_for()


@hosts
def test_person_outside_the_loaded_rating_and_a_failed_command(web, host):
    w = web(host, people=[card(8, "friend"), {**card(8, "friend"), "person_ref": "far", "name": "Умед"}, card(1, "asks_you")])
    page = w.page
    w.open_friends()
    page.locator('[data-fr="open"][data-ref="far"]').click()
    page.locator("#upov.on .fr-is").wait_for()
    page.wait_for_function("() => !document.querySelector('#upov-rest')")
    assert "Умед" in page.locator("#upov .uphero").inner_text()
    w.back()
    w.fail.add("add")
    page.locator('#s-rating [data-fr="add"][data-ref="r1"]').click()
    page.locator("#toast.on").wait_for()
    assert page.locator('#s-rating [data-fr="add"][data-ref="r1"]').count() == 1  # nothing pretended


@hosts
def test_invite_sheet_code_entry_and_a_scanned_code(web, host):
    w = web(host, query="&friend=aaaaaaa2")
    page = w.page
    page.locator("#sheet.on .fr-found").wait_for()  # the scanned QR opens the person
    assert "friend=" not in page.url
    w.fits()
    w.shot("found")
    page.locator('#sheet [data-fr="addfound"]').click()
    page.locator('#s-rating .fr-row:has([data-ref="r2"])').wait_for()
    assert ("action", {"action": "add", "code": "aaaaaaa2"}) in w.calls

    page.locator('#s-rating [data-fr="invite"]').click()
    page.locator("#sheet.on .fr-qr svg").wait_for()
    page.wait_for_function("() => document.querySelector('.fr-stats').textContent.includes('1/5')")
    w.fits()
    w.shot("invite")
    page.locator('#sheet [data-fr="share"]').click()
    shared = page.evaluate("__shared")
    assert len(shared) == 1 and (shared[0] == LINK if host == "pwa" else "hskai.app%2Fi%2F" + CODE in shared[0])
    w.back()

    page.locator('#s-rating [data-fr="code"]').click()
    listen(page)
    for text in ("salom", "00000000", CODE):
        page.locator("#fr-code").fill(text)
        page.locator('#sheet [data-fr="find"]').click()
        page.wait_for_function("() => document.querySelector('#fr-code-error').textContent && !document.querySelector('#sheet [data-fr=find]').disabled")
    w.fits()
    w.shot("code-error")
    assert heard(page) == ["no"] * 3
    page.locator("#fr-code").fill("https://hskai.app/i/AAAAAAA2")
    page.locator("#fr-code").press("Enter")
    page.locator("#sheet.on .fr-found").wait_for()
    assert heard(page) == ["no"] * 3 + ["found"]


@hosts
def test_switch_off_keeps_invites_and_switch_on_brings_everyone_back(web, host):
    w = web(host)
    page = w.page
    w.open_friends()
    page.locator('.fr-head [data-fr="settings"]:not([disabled])').click()
    assert page.locator('#sheet [data-fr="unblock"]').count() == 1
    w.fits()
    w.shot("settings")
    page.locator('#sheet [role="switch"]').click()
    page.locator('#sheet [role="switch"][aria-checked="false"]').wait_for()
    w.back()
    page.locator('#s-rating .fr-box [data-fr="on"]').wait_for()
    page.locator('#s-rating [data-fr="invited"]').first.wait_for()  # as today, without "add"
    assert page.locator('#s-rating [data-fr="add"], #s-rating [data-fr="code"]').count() == 0
    w.fits()
    w.shot("off")
    page.locator('#s-rating .fr-box [data-fr="on"]').click()
    page.locator('#s-rating [data-fr="open"][data-ref="r6"]').wait_for()


@hosts
@pytest.mark.parametrize("lang,rows", [
    ("uz", ["Do'stlar", "Do'st vazifasi", "Do'stlardan eslatma"]), ("ru", ["Друзья", "Задание с другом", "Напоминания от друзей"]),
    ("tj", ["Дӯстон", "Вазифа бо дӯст", "Ёдоварӣ аз дӯстон"])])
def test_the_two_switches_of_friend_quests_wait_for_the_first(web, host, lang, rows):
    w = web(host, lang=lang, width=320, switches={"quests_on": True, "reminders_on": True})
    page = w.page
    w.open_friends()
    page.locator('.fr-head [data-fr="settings"]:not([disabled])').click()
    switches = page.locator('#sheet [role="switch"]')
    state = "all => all.map(e => [e.getAttribute('aria-checked'), e.disabled])"
    assert page.eval_on_selector_all('#sheet [role="switch"] > span:first-child', "all => all.map(e => e.firstChild.textContent)") == rows
    assert switches.evaluate_all(state) == [["true", False]] * 3
    w.fits()
    w.shot("settings-quests")
    switches.nth(2).click()
    page.locator('#sheet [data-key="reminders_on"][aria-checked="false"]').wait_for()
    assert [body for name, body in w.calls if name == "settings"] == [{"reminders_on": False}]
    switches.nth(0).click()
    page.locator('#sheet [data-key="friends_on"][aria-checked="false"]').wait_for()
    assert switches.evaluate_all(state) == [["false", False], ["false", True], ["false", True]]
    switches.nth(0).click()
    page.locator('#sheet [data-key="quests_on"][aria-checked="true"]').wait_for()
    assert switches.evaluate_all(state) == [["true", False], ["true", False], ["false", False]]  # each keeps its own state


@hosts
@pytest.mark.parametrize("width", [320, 390, 430])
def test_loading_empty_and_failed_states_keep_the_frame(web, host, width):
    w = web(host, width=width, people=[])
    page = w.page
    page.evaluate("() => {const real = HskDiag.report; window.__reports = [];"
                  "HskDiag = {...HskDiag, report: (...a) => {__reports.push(a); return real(...a)}}}")
    w.hold.add("overview")
    page.evaluate("App.openFriends()")
    page.locator("#s-rating .fr-screen [aria-busy=true]").wait_for()
    frame = {"title": "#s-rating h1", "invite": '#s-rating [data-fr="invite"]', "settings": '#s-rating [data-fr="settings"]'}
    loading = capture_geometry(page, frame)
    w.shot(f"loading-{width}")
    assert len(w.held) == 1  # one read, whatever asked for it
    w.fail.add("overview")
    w.answer(*w.held.pop())
    page.locator('#s-rating [role="alert"] [data-fr="retry"]').wait_for()
    page.locator('#s-rating [data-fr="invited"]').first.wait_for()
    assert_reserved_layout(loading, capture_geometry(page, frame), max_anchor_shift_px=1, max_dimension_delta_px=1)
    w.fits()
    w.shot(f"failed-{width}")
    assert page.evaluate("__reports") == [["friends", "load_failed", "friends", 500]]
    w.fail.clear()
    w.hold.clear()
    page.locator('#s-rating [data-fr="retry"]').click()
    page.locator('#s-rating .fr-box [data-fr="rating"]').wait_for()
    assert_reserved_layout(loading, capture_geometry(page, frame), max_anchor_shift_px=1, max_dimension_delta_px=1)
    w.fits()
    w.shot(f"empty-{width}")
    page.locator('#s-rating .fr-box [data-fr="rating"]').click()
    page.locator("#s-rating .rating-podium").wait_for()


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("width", [320, 430])
def test_every_screen_fits_in_every_language(web, lang, width):
    w = web("pwa", lang=lang, width=width)
    page = w.page
    tag = f"{lang}-{width}"
    w.open_rating()
    w.fits()
    for index in (2, 8, 3, 1, 4):  # none, asks you, asked, friend, blocked
        w.rated(index)
        w.fits()
        w.shot(f"person{index}-{tag}")
        w.back()
    w.open_friends()
    page.locator('#s-rating [data-fr="add"]').first.wait_for()
    w.fits()
    w.shot(f"friends-{tag}")
    for opener in ("invite", "code", "settings"):
        page.locator(f'#s-rating [data-fr="{opener}"]').click()
        page.locator("#sheet.on .fr-sheet").wait_for()
        w.fits()
        w.shot(f"{opener}-{tag}")
        w.back()
    for action in ("askremove", "askblock"):
        page.locator('[data-fr="open"][data-ref="r1"]').click()
        page.locator("#upov-more .fr-ib").click()
        page.locator(f'[data-fr="{action}"]').click()
        w.fits()
        w.shot(f"{action}-{tag}")
        w.back()
        w.back()
    # Somebody asked while the age is unknown: the row, and the window with the wheel.
    w.waiting = [card(8, "asks_you")]
    page.evaluate("HskFriends.refresh()")
    page.locator("#fr-year").wait_for()
    w.fits()
    box = page.locator("#sheet.on .si").bounding_box()
    assert box["y"] >= 0 and box["y"] + box["height"] <= page.viewport_size["height"]
    w.shot(f"year-{tag}")
    w.back()
    page.locator('#s-rating [data-fr="age"]').wait_for()
    w.fits()
    w.shot(f"waiting-{tag}")
    heading = {"uz": "Do'stlar", "ru": "Друзья", "tj": "Дӯстон"}[lang]
    assert page.locator("#s-rating h1").inner_text() == heading


@hosts
def test_a_protected_learner_adds_by_code_instead_of_the_rating(web, host):
    w = web(host, people=[], child=True)
    page = w.page
    w.open_friends()
    page.locator("#s-rating .fr-glyph").wait_for()
    assert page.locator("#s-rating .fr-box p").inner_text() == "Do'stni kod yoki QR bilan qo'shing"
    assert page.locator('#s-rating [data-fr="rating"]').count() == 0
    w.open_rating()
    w.rated(2)
    w.fits()
    w.shot("person-child")
    assert page.locator('#upov-friend [data-fr="add"]').count() == 0
    page.locator('#upov-friend [data-fr="code"]').click()
    page.locator("#fr-code").fill("aaaaaaa2")
    page.locator('.fr-sheet [data-fr="find"]').click()
    page.locator('.fr-sheet [data-fr="addfound"]').click()
    page.locator("#upov-friend .fr-is.wait").wait_for()


def turn(page, year):
    """Turns the wheel like a finger does and waits until it rests on the year."""
    page.evaluate("""year => { const w = document.getElementById('fr-year');
        w.scrollTop = [...w.children].findIndex(el => el.textContent === String(year)) * w.children[0].offsetHeight }""", year)
    page.wait_for_function("year => document.querySelector('#fr-year .on').textContent === String(year)", arg=year)


@hosts
def test_an_unknown_age_is_asked_once_where_it_is_needed(web, host):
    w = web(host, people=[], waiting=[])
    page = w.page
    w.open_friends()
    page.locator("#s-rating .fr-glyph").wait_for()
    assert page.locator("#sheet.on").count() == 0  # nobody waits, nothing is asked
    w.open_rating()
    w.rated(2)
    page.locator('#upov-friend [data-fr="add"]').click()
    page.locator("#fr-year").wait_for()
    # One small window in the middle: the Panda, a title, the wheel and one button.
    box = page.locator("#sheet.on .si").bounding_box()
    height = page.viewport_size["height"]
    assert abs(box["y"] + box["height"] / 2 - height / 2) < 8 and box["height"] < height * .6
    assert page.locator(".fr-sheet .fr-panda svg").is_visible()
    assert page.locator(".fr-sheet button").count() == 1
    w.fits()
    w.shot("year")
    # The year it opens with is nobody's answer.
    go = page.locator('.fr-sheet [data-fr="tellage"]')
    assert go.is_disabled()
    page.locator("#fr-year").press("Enter")
    # Closing the question sends nothing; the next tap asks again.
    page.locator("#sheet .sx").click()
    assert w.count("action") == w.count("settings") == 0
    page.locator('#upov-friend [data-fr="add"]').click()
    listen(page)
    turn(page, 1995)
    assert set(heard(page)) == {"tick"}, "the wheel ticks under the finger"
    assert page.locator("#fr-year").get_attribute("aria-valuenow") == "1995"
    page.locator("#fr-year").press("ArrowDown")
    page.wait_for_function("document.querySelector('#fr-year .on').textContent === '1996'")
    page.locator("#fr-year").evaluate("""el => { for (let i = 0; i < 2; i++)
        el.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})) }""")
    page.locator("#upov-friend .fr-is.wait").wait_for()  # the tapped person was asked
    assert [body for name, body in w.calls if name == "settings"] == [{"birth_year": 1996}]


@hosts
def test_somebody_who_waits_opens_the_question_once(web, host):
    w = web(host, people=[], waiting=[card(8, "asks_you")])
    page = w.page
    w.open_friends()
    page.locator("#fr-year").wait_for()  # no step in between
    page.locator("#sheet .sx").click()
    # Closed: one row stays, without a name, and the screen does not ask by itself again.
    assert page.locator('#s-rating [data-fr="age"]').inner_text().strip().endswith("Kim ekanini ko'rish")
    assert NAMES[8] not in page.locator("#s-rating").inner_text()
    assert page.locator("#s-rating .fr-glyph").count() == 0
    w.fits()
    w.shot("waiting")
    w.open_rating()
    w.open_friends()
    page.locator('#s-rating [data-fr="age"]').wait_for()
    page.wait_for_timeout(200)
    assert page.locator("#sheet.on").count() == 0
    page.locator('#s-rating [data-fr="age"]').click()
    # The year in the middle is picked by a tap too.
    page.locator("#fr-year .on").click()
    page.locator('.fr-sheet [data-fr="tellage"]').click()
    page.locator('#s-rating [data-fr="add"][data-ref="r8"]').wait_for()  # the one who waited has a name
    assert page.locator('#s-rating [data-fr="age"]').count() == 0


@hosts
def test_a_child_who_tells_the_year_is_led_to_the_code(web, host):
    w = web(host, people=[], waiting=[card(8, "asks_you")])
    page = w.page
    w.open_friends()
    page.locator("#fr-year").wait_for()
    turn(page, 2016)
    page.locator('.fr-sheet [data-fr="tellage"]').click()
    page.locator("#s-rating .fr-glyph").wait_for()
    assert page.locator("#s-rating .fr-box p").inner_text() == "Do'stni kod yoki QR bilan qo'shing"
    assert NAMES[8] not in page.locator("#s-rating").inner_text()
    assert w.count("action") == 0


@hosts
def test_a_year_that_was_not_saved_can_be_sent_again(web, host):
    w = web(host, people=[], waiting=[card(8, "asks_you")])
    page = w.page
    w.fail.add("settings")
    w.open_friends()
    turn(page, 1995)
    go = page.locator('.fr-sheet [data-fr="tellage"]')
    go.click()
    page.wait_for_function("document.getElementById('fr-year-error').textContent")
    w.fail.clear()
    go.click()
    page.locator('#s-rating [data-fr="add"][data-ref="r8"]').wait_for()


@hosts
def test_a_page_opened_before_the_rule_asks_when_the_server_does(web, host):
    w = web(host, people=[])
    page = w.page
    w.open_rating()
    w.rated(2)
    w.waiting = []
    page.locator('#upov-friend [data-fr="add"]').click()
    page.locator("#fr-year").wait_for()
    turn(page, 1995)
    page.locator('.fr-sheet [data-fr="tellage"]').click()
    page.locator("#upov-friend .fr-is.wait").wait_for()


@hosts
def test_a_code_or_an_invitation_needs_no_age(web, host):
    w = web(host, people=[card(9, "none", invite="pending")], waiting=[])
    page = w.page
    w.open_friends()
    page.locator('#s-rating [data-fr="add"][data-ref="r9"]').click()
    page.locator('#s-rating [data-fr="remove"][data-ref="r9"]').wait_for()
    page.locator('#s-rating [data-fr="code"]').click()
    page.locator("#fr-code").fill("aaaaaaa2")
    page.locator('.fr-sheet [data-fr="find"]').click()
    page.locator('.fr-sheet [data-fr="addfound"]').click()
    page.locator('#s-rating [data-fr="remove"][data-ref="r2"]').wait_for()
    assert w.count("settings") == 0


def test_a_blocked_person_cannot_be_challenged(web):
    """The Mini App profile has the challenge and the chat; the PWA has neither."""
    w = web("telegram")
    page = w.page
    w.open_rating()
    w.rated(1)
    assert page.locator("#upov .upacts").is_visible()
    w.back()
    w.rated(4)
    page.locator('#upov-friend [data-fr="unblock"]').wait_for()
    assert not page.locator("#upov .upacts").is_visible()
    page.locator('#upov-friend [data-fr="unblock"]').click()
    page.locator('#upov-friend [data-fr="add"]').wait_for()
    assert page.locator("#upov .upacts").is_visible()


@hosts
def test_a_protected_friend_keeps_one_name(web, host):
    """The rating names Sherzod "Aziz" to everybody; a friend opens Sherzod from both places."""
    w = web(host, alias={1: "Aziz"})
    page = w.page
    name = page.locator("#upov .nm, #upov .uptop > span, #upov .riv .vn:first-of-type span:last-child")
    w.open_friends()
    page.locator('[data-fr="open"][data-ref="r1"]').click()
    page.locator("#upov .riv").wait_for()
    assert name.all_inner_texts() == ["Sherzod"] * 3
    w.back()
    w.open_rating()
    assert "Aziz" in page.locator("#s-rating").inner_text()
    w.rated(1)
    assert name.all_inner_texts() == ["Sherzod"] * 3
    w.back()
    w.rated(2)  # nobody this learner knows: the rating's own name
    assert name.all_inner_texts() == ["Дилноза"] * 3


@hosts
def test_closed_feature_changes_nothing_and_asks_nothing(web, host):
    w = web(host, open_=False, query="&friend=aaaaaaa2")
    page = w.page
    w.open_rating()
    assert page.locator("#s-rating .fr-head, #s-rating [data-fr-count]").count() == 0
    page.locator("#s-rating button.lr").nth(1).click()
    page.locator("#upov.on .stats").wait_for()
    assert page.locator("#upov-friend, #upov-more").count() == 0
    w.back()
    page.evaluate("App.openFriends()")
    page.locator("#s-rating .rt-invite button").wait_for()
    page.locator("#s-rating .rt-invite button").click()
    page.locator("#sheet.on .scta").wait_for()
    assert page.evaluate("typeof window.HskFriends") == "undefined"
    assert not [name for name, _ in w.calls if name != "invite"]


@hosts
def test_module_that_cannot_load_leaves_the_old_friends_screen(web, host):
    w = web(host, open_=False)
    page = w.page
    page.route("**/course_v3_data/course-friends.js*", lambda route: route.abort())
    page.evaluate("MAP.friends=true;App.openFriends()")
    page.locator("#s-rating .rt-invite button").wait_for()
    assert page.locator("#s-rating .ref-stat").count() == 1


@hosts
def test_the_new_label_is_told_once_wherever_the_entry_stands(web, host):
    from tests.e2e.test_new_label import COUNTS, told
    page = web(host).page
    page.evaluate("App.show('rating')")
    told(page, "friends")
    page.evaluate("App.show('profile')")
    page.locator(".profile-friends-link").wait_for()
    assert page.locator("[data-ntag=friends]").count() == 0
    page.evaluate("App.pwaStudySheet()")
    told(page, "study-time")
    assert page.evaluate(COUNTS) == {"friends": 1, "study-time": 1}
