"""Quests on both learner web hosts, with the real page and a mocked server.

The same steps run in the Telegram Mini App and in the PWA: the chest of the
plan card, its opening, the tile on the Course map, the month and the week
behind it, Back, the end of a week. Closed or unreachable, the map has to stay
what it was. No account data, no production request. `QUESTS_REVIEW_DIR`
keeps the screenshots.
"""
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import sync_playwright

from tests.e2e.sounds import heard, listen, wait_heard
from tests.e2e.status_strip import behind_the_clock
from tests.e2e.test_pwa_progressive_sections import pwa_document

STATIC = Path(__file__).resolve().parents[2] / "app/static"
ORIGIN = "http://hsk-ai.local"
PATHS = {"telegram": "/course-v3.html", "pwa": "/iphone-pwa/course"}
PLAN = (("continue_lesson", None, True), ("skill_drill", "characters", False), ("voice_dialog", None, False),
        ("mistake_review", None, False))
DAY, MONDAY = "2026-12-22", "2026-12-21"
FIRST = {"day": DAY, "chest": "first", "yesterday": False}
XP = {"first": 5, "all": 10, "week": 20}


class Web:
    """One course page of one host with a small stateful quests server."""

    def __init__(self, browser, host, *, lang="uz", width=390, open_=True, badge=False, plan=PLAN, chest=FIRST,
                 week="locked", opened=12, month="2026-12", full=False, locked=(), theme=None, asset=True,
                 week_seconds=5 * 86400 + 3600, foundation=None, motion="reduce", film=None):
        self.host, self.lang, self.open, self.badge, self.plan = host, lang, open_, badge, plan
        self.chest, self.opened, self.full, self.locked, self.asset = chest, opened, full, locked, asset
        self.month, self.foundation, self.week_seconds, self.xp = month, foundation, week_seconds, 20
        self.week = {"start": MONDAY, "goal": 390, "me": 290 if week != "locked" else 165, "panda": 100, "pace": 20,
                     "chest": week}
        self.reply, self.map_fails, self.calls, self.maps, self.errors, self.assets = None, False, [], 0, [], []
        self.page = page = browser.new_page(
            viewport={"width": width, "height": 568 if width == 320 else 844}, is_mobile=True, has_touch=True,
            reduced_motion=motion, device_scale_factor=int(os.getenv("QUESTS_REVIEW_SCALE", "1")), record_video_dir=film)
        page.set_default_timeout(15000)
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        page.route("**/*", self.serve)
        page.goto(f"{ORIGIN}{PATHS[host]}?lang={lang}", wait_until="domcontentloaded")
        page.wait_for_function("() => typeof MAP !== 'undefined' && MAP && MAP.units")
        if theme:
            page.evaluate("theme => { document.documentElement.dataset.hskTheme = theme }", theme)
        if open_ and asset and not foundation:
            page.locator(".qst").wait_for()

    def serve(self, route):
        url = urlsplit(route.request.url)
        path = url.path.replace("/api/v3/pwa/", "/api/v3/")
        owner = {"X-HSK-PWA-User-ID": "31"}
        if url.path in PATHS.values():
            html = pwa_document() if self.host == "pwa" else (STATIC / "course-v3.html").read_text(encoding="utf-8")
            route.fulfill(content_type="text/html", body=html)
        elif path.endswith("/telegram-web-app.js"):
            route.fulfill(content_type="application/javascript", body=(
                "window.Telegram={WebApp:{initData:'query_id=quests',initDataUnsafe:{user:{id:31}},platform:'ios',"
                "version:'8.0',ready(){},expand(){},setHeaderColor(colour){this.header=colour},setBackgroundColor(){},onEvent(){},offEvent(){},"
                "BackButton:{show(){this.isVisible=true},hide(){this.isVisible=false},onClick(f){this.press=f}}}};"))
        elif path == "/api/v3/pwa-auth/session":
            route.fulfill(json={"ok": True, "user_id": 31, "csrf": "test-csrf"})
        elif path == "/api/v3/map":
            self.maps += 1
            if self.map_fails:
                route.fulfill(status=500, json={"ok": False})
            else:
                route.fulfill(json=self.map(), headers=owner)
        elif path == "/api/v3/quests/chest":
            asked = json.loads(route.request.post_data)
            self.calls.append((asked["chest"], asked["day"], url.path))
            if self.reply:
                route.fulfill(status=self.reply[0], json={"ok": False, "error": self.reply[1]})
            else:
                route.fulfill(json=self.give(asked["chest"], asked["day"]))
        elif path.startswith("/api/"):
            route.fulfill(status=404, json={"ok": False, "error": "not_mocked"})
        elif "course-quests" in path and not self.asset:
            self.assets.append(path)
            route.abort()
        else:
            if "course-quests" in path:
                self.assets.append(path)
            file = (STATIC / path.lstrip("/")).resolve()
            if file.is_file() and file.is_relative_to(STATIC.resolve()):
                route.fulfill(path=str(file), content_type=mimetypes.guess_type(file)[0] or "application/octet-stream")
            else:
                route.fulfill(status=404, body="")

    def quests(self):
        return {"local_day": DAY, "chest": self.chest, "week": {**self.week, "seconds_left": self.week_seconds},
                "month": {"month": self.month, "opened": self.opened, "goal": 20, "seconds_left": 9 * 86400 + 3600}}

    def give(self, chest, day):
        parts = {"both": ("first", "all")}.get(chest, (chest,))
        rewards = [{"type": "freeze", "value": 1} if part == "all" and not self.full else {"type": "xp", "value": XP[part]}
                   for part in parts]
        if chest == "week":
            self.week["chest"] = "opened"
        else:
            self.chest, self.opened = None, self.opened + len(parts)
        self.xp += sum(r["value"] for r in rewards if r["type"] == "xp")
        return {"ok": True, "chest": chest, "day": day, "duplicate": False, "rewards": rewards,
                "awarded_xp": sum(r["value"] for r in rewards if r["type"] == "xp"),
                "badge": self.month if chest != "week" and self.opened - len(parts) < 20 <= self.opened else None,
                "xp": 2351 + self.xp, "daily_xp": self.xp, "weekly_xp": self.xp, "quests": self.quests()}

    def map(self):
        level = "hsk1" if self.foundation else "hsk4"
        payload = json.loads((STATIC / f"course_v3_data/{level}.json").read_text(encoding="utf-8"))
        done = sum(ok for _, _, ok in self.plan)
        payload.update(ok=True, authenticated=True, level=level, user={
            "name": "Akbar", "avatar": "阿", "language": self.lang, "is_paid": True, "state": "TRIAL_ACTIVE",
            "onboarding_completed": True})
        payload["progress"] = {**payload.get("progress", {}), "xp": 2351 + self.xp, "streak": 12, "completed": 18,
                               "daily_xp": self.xp, "local_date": DAY, "week_start": MONDAY}
        if self.foundation:
            payload["foundation"] = self.foundation
        if self.badge:
            payload["progress"]["recap_badge"] = {"kind": "year", "key": "year:2026", "days": 120, "lessons": 90,
                                                  "xp": 4200, "words": 600, "longest_streak": 21, "year": 2026}
        payload["today"] = {
            "goal_xp": 50, "done_xp": self.xp, "streak": 12, "total": len(self.plan), "done": done,
            "complete": done == len(self.plan), "level": level, "local_day": DAY,
            "tasks": [{"type": kind, "ref": "hsk4:19" if kind == "continue_lesson" else None, "skill": skill,
                       "role": None, "done": ok, "access": "locked" if kind in self.locked else "open",
                       "available": kind not in self.locked} for kind, skill, ok in self.plan]}
        if self.open:
            payload["quests"] = self.quests()
        return payload

    # ---- steps
    def open_page(self):
        self.page.locator(".qst").click()
        self.page.locator("#quests .qs-week").wait_for()

    def button(self):
        """The main button of the plan card, or the line that stands there."""
        return self.page.locator(".tplan :is(.tgo,.tdone)").inner_text().strip()

    def opened_text(self):
        self.page.locator("#qs-over .qs-btn").wait_for()
        return self.page.eval_on_selector_all("#qs-over .qs-txt b", "all => all.map(e => e.innerText)")

    def steps(self):
        return self.page.eval_on_selector_all(".tplan .tnode", """all => all.map(e => e.classList.contains('gift')
            ? 'chest' : [...e.classList].find(c => /^(done|now|next|lock)$/.test(c)))""")

    def shot(self, name):
        folder = os.getenv("QUESTS_REVIEW_DIR")
        if folder:
            self.page.wait_for_timeout(250)
            self.page.screenshot(path=f"{folder}/{self.host}-{self.lang}-{name}.png")

    def close(self):
        assert self.errors == []
        self.page.close()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        instance = getattr(playwright, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        yield instance
        instance.close()


@pytest.fixture(params=list(PATHS))
def web(request, browser):
    made = []

    def make(**kwargs):
        made.append(Web(browser, request.param, **kwargs))
        return made[-1]

    yield make
    for item in made:
        item.close()


def done(*kinds, plan=PLAN):
    return tuple((kind, skill, kind in kinds) for kind, skill, _ in plan)


EVERY = done(*(kind for kind, _, _ in PLAN))
TEXTS = {
    "uz": ("Sandiqni ochish", "Kechagi sandiq", "Vazifa", "Dekabr vazifalari", "9 kun", "20 ta sandiq oching",
           "Hafta vazifasi", "5 kun", "Panda bilan 390 XP to'plang", "Siz", "har kuni 20 XP", "Dekabr nishoni!"),
    "ru": ("Открыть сундук", "Вчерашний сундук", "Задания", "Задания декабря", "9 дней", "Откройте 20 сундуков",
           "Задание недели", "5 дней", "Наберите с Пандой 390 XP", "Вы", "20 XP каждый день", "Значок декабря!"),
    "tj": ("Кушодани сандуқ", "Сандуқи дирӯза", "Вазифа", "Вазифаҳои декабр", "9 рӯз", "20 сандуқ кушоед",
           "Вазифаи ҳафта", "5 рӯз", "Бо Панда 390 XP ҷамъ кунед", "Шумо", "ҳар рӯз 20 XP", "Нишони декабр!"),
}


@pytest.mark.parametrize("lang", list(TEXTS))
def test_the_chest_waits_on_the_finished_step_and_the_page_holds_only_month_and_week(web, lang):
    it, texts = web(lang=lang), TEXTS[lang]
    assert it.page.locator(".qst-in > b").inner_text() == texts[2]
    assert it.page.locator(".qst-n").count() == 0  # the card itself calls for the day's chest
    assert it.steps() == ["chest", "next", "next", "next"]
    assert it.page.locator(".tplan .tgo").count() == 1 and it.button() == texts[0]
    names = it.page.eval_on_selector_all(".tplan .tlbl", "all => all.map(e => e.textContent)")
    it.shot("map")
    it.open_page()
    page = it.page.locator("#quests")
    assert page.locator("h1").inner_text() == texts[3]
    assert page.locator(".qs-time").evaluate_all("all => all.map(e => e.textContent)") == [texts[4], texts[7]]
    assert page.locator(".qs-goal").all_inner_texts() == [texts[5], texts[8]]
    assert page.locator("h2").text_content() == texts[6]
    assert page.locator("[role=progressbar]").evaluate_all(
        "all => all.map(e => [e.querySelectorAll('i').length, e.getAttribute('aria-valuenow'), e.getAttribute('aria-valuemax')])"
    ) == [[1, "12", "20"], [2, "265", "390"]]
    shares = page.locator(".qs-share").all_inner_texts()
    assert texts[9] in shares[0] and "165 XP" in shares[0]
    assert texts[10] in shares[1] and "100 XP" in shares[1]
    # The day's tasks and the day's XP live in the card only.
    text = page.inner_text()
    assert not [name for name in names if name in text] and "/ 50" not in text
    assert page.locator(".qs-btn").count() == 0
    it.shot("page")


def test_the_chest_opens_once_and_the_card_goes_on(web):
    it = web()
    it.page.locator(".tplan .tgo").click()
    assert it.opened_text() == ["+5 XP"]
    assert it.calls == [("first", DAY, "/api/v3/pwa/quests/chest" if it.host == "pwa" else "/api/v3/quests/chest")]
    it.shot("chest-xp")
    it.page.locator("#qs-over .qs-btn").click()
    assert it.page.locator("#qs-over").count() == 0 and it.page.locator("#quests").count() == 0
    assert it.steps() == ["done", "now", "next", "next"]
    assert it.page.locator(".tplan-h b").inner_text() == "25"
    assert it.page.locator('#s-course [data-progress="xp"]').count() == 0
    it.shot("after")
    # The same button now leads to the next task.
    assert it.page.locator(".tplan .tgo").get_attribute("onclick") == it.page.evaluate("todayTaskAction(MAP.today.tasks[1])")
    it.open_page()
    assert it.page.locator("[role=progressbar]").first.get_attribute("aria-valuenow") == "13"


def test_the_chest_on_the_step_does_the_same(web):
    it = web(plan=done("continue_lesson", "skill_drill"))
    assert it.steps() == ["done", "chest", "next", "next"]
    it.page.locator(".tnode.gift").click()
    assert it.opened_text() == ["+5 XP"]


@pytest.mark.parametrize("full,text", [(False, "freeze"), (True, "+10 XP")])
def test_a_finished_plan_still_offers_its_chest(web, full, text):
    it = web(plan=EVERY, chest={**FIRST, "chest": "all"}, full=full)
    assert it.steps() == ["done", "done", "done", "chest"]
    assert it.button() == TEXTS["uz"][0]
    it.shot("all-ready")
    it.page.locator(".tplan .tgo").click()
    assert it.opened_text() == [it.page.evaluate("chestT().freeze") if text == "freeze" else text]
    assert it.page.locator("#qs-over").get_attribute("class") == ("ice" if text == "freeze" else "")
    it.shot(f"chest-{text.strip('+ ').split()[0]}")
    it.page.locator("#qs-over .qs-btn").click()
    assert it.page.locator(".tplan .tdone").count() == 1 and it.page.locator(".tplan .tgo").count() == 0


def test_a_plan_of_one_task_gives_both_in_one_opening(web):
    it = web(plan=(("continue_lesson", None, True),), chest={**FIRST, "chest": "both"})
    it.page.locator(".tplan .tgo").click()
    assert it.opened_text() == ["+5 XP", it.page.evaluate("chestT().freeze")]
    it.shot("chest-both")
    assert it.calls[0][0] == "both"


def test_a_locked_task_does_not_hide_the_chest(web):
    it = web(plan=done("continue_lesson", "skill_drill"), locked=("voice_dialog", "mistake_review"),
             chest={**FIRST, "chest": "all"})
    assert it.steps() == ["done", "chest", "lock", "lock"]
    it.page.locator(".tplan .tgo").click()
    it.opened_text()
    assert it.calls[0][:2] == ("all", DAY)


@pytest.mark.parametrize("lang", list(TEXTS))
def test_yesterdays_chest_is_only_a_button(web, lang):
    it = web(lang=lang, plan=done(), chest={"day": "2026-12-21", "chest": "all", "yesterday": True})
    assert it.steps() == ["next"] * 4
    assert it.button() == TEXTS[lang][1]
    it.shot("yesterday")
    it.page.locator(".tplan .tgo").click()
    it.opened_text()
    assert it.calls[0][:2] == ("all", "2026-12-21")
    it.page.locator("#qs-over .qs-btn").click()
    assert it.steps() == ["now", "next", "next", "next"]


@pytest.mark.parametrize("lang", list(TEXTS))
def test_the_twentieth_chest_brings_the_month_badge(web, lang):
    it = web(lang=lang, opened=19)
    it.page.locator(".tplan .tgo").click()
    assert it.opened_text() == ["+5 XP"]
    it.page.locator("#qs-over .qs-btn").click()
    assert it.opened_text() == [TEXTS[lang][11]]
    assert it.page.locator("#qs-over .qs-medal.earned text").text_content() == "十二月"
    it.shot("badge")
    it.page.locator("#qs-over .qs-btn").click()
    assert it.page.locator("#qs-over").count() == 0
    it.open_page()
    assert it.page.locator("#quests .qs-medal.earned").count() == 1
    it.shot("page-badge")


def test_the_week_chest_calls_from_the_tile_and_opens_on_the_page(web):
    it = web(week="ready", chest=None)
    assert it.page.locator(".qst-n").inner_text() == "1"
    it.shot("map-week")
    it.open_page()
    it.shot("page-week")
    it.page.locator("#quests .qs-btn").click()
    assert it.opened_text() == ["+20 XP"]
    assert it.calls[0][:2] == ("week", MONDAY)
    it.page.locator("#qs-over .qs-btn").click()
    assert it.page.locator("#quests .qs-end.opened").count() == 1 and it.page.locator("#quests .qs-btn").count() == 0
    assert it.page.locator("[role=progressbar]").first.get_attribute("aria-valuenow") == "12"  # not a month chest
    it.shot("page-week-opened")
    it.page.evaluate("NavBack.goBack()")
    assert it.page.locator("#quests").count() == 0 and it.page.locator(".qst-n").count() == 0


def test_back_closes_one_layer_at_a_time(web):
    it = web(week="ready")
    before = it.page.evaluate("scrollY")

    def back():
        if it.host == "telegram":
            assert it.page.evaluate("Telegram.WebApp.BackButton.isVisible") is True
            it.page.evaluate("Telegram.WebApp.BackButton.press()")
        else:
            it.page.go_back()

    it.open_page()
    it.page.locator("#quests .qs-btn").click()
    it.opened_text()
    assert it.page.evaluate("document.activeElement.className") == "qs-btn"
    assert it.page.evaluate("[document.querySelector('#quests').inert, document.querySelector('#nav').inert]") == [True, True]
    back()
    it.page.locator("#qs-over").wait_for(state="detached")
    assert it.page.locator("#quests").count() == 1
    back()
    it.page.locator("#quests").wait_for(state="detached")
    assert it.page.evaluate("[scrollY, SCREEN, document.querySelector('#s-course').inert]") == [before, "course", False]
    it.open_page()
    it.page.keyboard.press("Escape")
    it.page.locator("#quests").wait_for(state="detached")
    assert it.page.evaluate("document.activeElement.className") == "qst"


def test_what_is_above_the_page_has_the_colour_of_its_top(web):
    """The strip with the clock (installed app) and Telegram's header stayed cream over the red page (owner's iPhone, 2026-12-23)."""
    it = web(week="ready", width=320)

    def above(colour):
        it.page.wait_for_function("""([colour, telegram]) => (telegram ? Telegram.WebApp.header
            : document.querySelector('meta[name=theme-color]').content) === colour""", arg=[colour, it.host == "telegram"])

    above("#FDF9F0")
    it.open_page()
    above("#B5322B")
    assert behind_the_clock(it.page) == "#B5322B"
    assert it.page.evaluate("getComputedStyle(document.querySelector('.qs-band')).backgroundColor") == "rgb(181, 50, 43)"
    # The red part is scrolled away: the strip goes on with the page below it.
    it.page.evaluate("document.querySelector('#quests .qs-week').style.minHeight = '900px'")
    it.page.evaluate("document.querySelector('#quests').scrollTo(0, 400)")
    above("#FDF9F0")
    assert behind_the_clock(it.page) == "#FDF9F0"
    it.page.evaluate("document.querySelector('#quests').scrollTo(0, 0)")
    above("#B5322B")
    if it.host == "telegram":  # coming back to the app sets the course's header again
        it.page.evaluate("syncCourseTelegramChrome()")
        above("#B5322B")
    it.page.locator("#quests .qs-btn").click()
    it.opened_text()
    above("#FFD873")
    assert behind_the_clock(it.page) == "#FFD873"
    it.page.locator("#qs-over .qs-btn").click()
    above("#B5322B")
    it.page.locator("#quests .qs-back").dispatch_event("click")
    it.page.locator("#quests").wait_for(state="detached")
    above("#FDF9F0")
    assert behind_the_clock(it.page) == "#FDF9F0"


def test_a_swipe_back_shows_the_course_as_it_was(web):
    """The swipe uncovered a red path without its header (owner's iPhone, 2026-12-23)."""
    it = web()
    it.page.evaluate("document.querySelector('.wrap').style.minHeight = '3000px'; scrollTo(0, 700)")
    course = """() => { const top = document.querySelector('.ctop'), r = top.getBoundingClientRect();
      return {scroll: scrollY, header: Math.round(r.top), ground: [document.documentElement, document.body, top].map(e => getComputedStyle(e).backgroundColor)} }"""
    before = it.page.evaluate(course)
    assert before["scroll"] == 700 and before["header"] == 0
    it.open_page()
    it.page.evaluate("document.querySelector('#quests').style.transform = 'translateX(200px)'")
    assert it.page.evaluate(course) == before


def test_the_closed_chest_shakes_while_the_server_answers(web):
    it = web(motion="no-preference")
    it.page.locator(".tplan .tgo").click()
    it.page.locator("#qs-over .qs-shake").wait_for()
    it.page.evaluate("NavBack.goBack()")  # nothing to leave to before the answer
    assert it.page.locator("#qs-over .qs-shake").count() == 1
    it.page.get_by_text("+5 XP", exact=True).wait_for()  # the number climbs with the coins
    assert it.opened_text() == ["+5 XP"] and len(it.calls) == 1


def test_a_chest_knocks_opens_and_pours_then_the_tile_takes_it(web):
    it = web(motion="no-preference")
    listen(it.page)
    it.page.locator(".tplan .tgo").click()
    wait_heard(it.page, "rattle")
    assert it.page.locator("#qs-over.wait .qs-star").count() == 12
    wait_heard(it.page, "rattle", "open", "pour")
    assert it.page.evaluate("STOPPED") == ["rattle"], "the knocking ends with the lid"
    assert it.page.locator("#qs-over.go .qs-coin").count() == 5
    it.page.locator("#qs-over .qs-btn").click()
    it.page.locator(".qst.bump .qst-plus").wait_for()
    assert heard(it.page) == ["rattle", "open", "pour", "gain"]
    it.page.locator(".qst-plus").wait_for(state="hidden")  # a passing thought, nothing stays on the tile


@pytest.mark.parametrize("chest,badge,sounds", [
    ("all", False, ["rattle", "open", "ice"]), ("first", True, ["rattle", "open", "pour", "badge"])])
def test_ice_and_the_badge_have_their_own_sound(web, chest, badge, sounds):
    it = web(motion="no-preference", chest={**FIRST, "chest": chest}, opened=19 if badge else 12)
    listen(it.page)
    it.page.locator(".tplan .tgo").click()
    wait_heard(it.page, *sounds[:3])
    if badge:
        it.page.locator("#qs-over .qs-btn").click()
        it.page.locator("#qs-over.red.go .qs-stamp").wait_for()
        wait_heard(it.page, *sounds)


def test_a_refused_chest_stops_knocking(web):
    it = web(motion="no-preference")
    it.reply = (503, "unavailable")
    listen(it.page)
    it.page.locator(".tplan .tgo").click()
    it.page.locator("#toast.on").wait_for()
    assert heard(it.page) == ["rattle"] and it.page.evaluate("STOPPED") == ["rattle"]


def test_the_bars_move_from_where_the_learner_saw_them(web):
    it = web(motion="no-preference", week="ready", chest=None)
    listen(it.page)
    it.open_page()
    assert it.page.locator("#quests .qs-line.grow").count() == 2
    wait_heard(it.page, "fill", "full")  # the month moves on, the week reaches its end
    it.page.locator("#quests .qs-back, #quests").first.wait_for()
    it.page.evaluate("HskQuests.close()")
    it.open_page()
    it.page.wait_for_timeout(700)
    assert it.page.locator("#quests .qs-line.grow").count() == 0
    assert heard(it.page) == ["fill", "full"], "nothing new, nothing moves"


def test_calm_phones_get_the_prize_at_once(web):
    it = web()
    listen(it.page)
    it.page.locator(".tplan .tgo").click()
    assert it.opened_text() == ["+5 XP"]
    wait_heard(it.page, "open", "pour")
    assert it.page.locator("#qs-over .qs-fx").count() == 0


@pytest.mark.parametrize("status,code", [(409, "quest_chest_not_ready"), (404, "quests_closed")])
def test_an_answer_that_the_day_changed_reloads_the_map(web, status, code):
    it = web()
    it.reply, it.chest, it.open = (status, code), None, status == 409
    maps = it.maps
    it.page.locator(".tplan .tgo").click()
    it.page.wait_for_function("() => !document.querySelector('.tgo-chest, #qs-over')")
    assert it.maps == maps + 1 and it.steps() == ["done", "now", "next", "next"]
    assert it.page.locator(".qst").count() == (1 if status == 409 else 0)


def test_a_failed_opening_keeps_the_chest_and_says_so(web):
    it = web()
    it.reply = (503, "quests_unavailable")
    it.page.locator(".tplan .tgo").click()
    it.page.locator("#toast.on").wait_for()
    assert it.page.locator("#qs-over").count() == 0 and it.steps()[0] == "chest"
    it.reply = None
    it.page.locator(".tplan .tgo").click()
    assert it.opened_text() == ["+5 XP"]


def test_when_the_week_ends_the_page_asks_what_is_true(web):
    it = web(week_seconds=2)
    it.page.wait_for_timeout(2100)
    maps, it.week_seconds = it.maps, 7 * 86400 - 60
    it.page.locator(".qst").click()
    it.page.wait_for_function("() => /6/.test((document.querySelector('.qs-sec .qs-time') || {}).textContent)")
    assert it.maps == maps + 1


@pytest.mark.parametrize("lang,texts", [
    ("uz", ["10 daqiqa", "23 soat", "1 kun", "2 kun"]), ("ru", ["10 мин", "23 ч", "1 день", "2 дня"]),
    ("tj", ["10 дақиқа", "23 соат", "1 рӯз", "2 рӯз"])])
def test_the_time_left_reads_right(web, lang, texts):
    it = web(lang=lang)
    it.open_page()
    for seconds, text in zip((600, 86399, 86400 + 9, 2 * 86400 + 9), texts):
        it.page.evaluate("left => { MAP.quests.week.seconds_left = left; MAP.quests.seenAt = Date.now(); HskQuests.refresh() }", seconds)
        assert it.page.locator(".qs-sec .qs-time").text_content() == text


@pytest.mark.parametrize("kwargs", [{"open_": False}, {"asset": False}, {"foundation": {"status": "required", "completed": False}}])
def test_closed_or_unreachable_everything_is_as_before(web, kwargs):
    """The card, the map, the menu and the 2026 block equal the ones of a map without quests."""
    look = """() => { const box = e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height].map(Math.round) };
        const course = document.querySelector('#s-course').cloneNode(true);
        return { html: course.innerHTML, nav: document.querySelector('#nav').innerHTML,
            boxes: [...document.querySelectorAll('#s-course :is(.tplan-c,.tnode,.tgo,.uban,.node,.nlabel,.pmasc,.rcb,.decor),#nav button')].map(box) } }"""
    before = web(badge=True, open_=False, chest=None, foundation=kwargs.get("foundation"))
    it = web(badge=True, **kwargs)
    for one in (before, it):
        one.page.locator(".rcb").wait_for()
        one.page.wait_for_timeout(400)
    assert it.page.locator(".qst, .qst-dock, .qst-side, .tgo-chest, .tnode.gift").count() == 0
    assert it.page.evaluate(look) == before.page.evaluate(look)
    assert before.assets == [] and (it.assets == [] or not it.asset)
    dock = it.page.locator(".rcb-dock").bounding_box()
    assert round(it.page.locator(".rcb").bounding_box()["y"] - dock["y"]) == 54


CLEAR = """() => {
    const box = e => { const r = e.getBoundingClientRect(); return { l: r.left, r: r.right, t: r.top, b: r.bottom } };
    const column = box(document.querySelector('.qst')).r, width = document.documentElement.clientWidth, bad = [];
    document.querySelectorAll('.qst-side :is(.uban,.node,.nlabel,.pmasc,.pmasc-bub,.decor,.bubble)').forEach(e => {
        const b = box(e);
        if (b.l < column) bad.push(['under the tile', e.className, b.l]);
        if (b.r > width) bad.push(['cut off', e.className, b.r]);
    });
    document.querySelectorAll('.qst-side .prow').forEach(row => {
        const panda = row.querySelector('.pmasc'), node = row.querySelector('.node'), label = row.querySelector('.nlabel');
        [node, label].forEach(e => { if (panda && e) { const p = box(panda), b = box(e);
            if (p.l < b.r && b.l < p.r && p.t < b.b && b.t < p.b) bad.push(['panda over', e.className, row.innerText]) } });
    });
    return bad }"""


@pytest.mark.parametrize("width,lang", [(320, "uz"), (320, "ru"), (320, "tj"), (390, "uz"), (430, "ru")])
def test_the_tile_and_2026_cover_nothing_of_the_path(web, width, lang):
    it = web(width=width, lang=lang, badge=True)
    it.page.locator(".rcb").wait_for()
    it.shot(f"2026-{width}")
    tile, badge = it.page.locator(".qst").bounding_box(), it.page.locator(".rcb").bounding_box()
    assert badge["y"] >= tile["y"] + tile["height"] + 8 and badge["x"] == tile["x"]
    assert it.page.evaluate(CLEAR) == []
    assert it.page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


@pytest.mark.parametrize("width,theme,lang", [
    (320, None, "uz"), (320, None, "ru"), (320, None, "tj"), (390, "dark", "ru"), (1100, None, "uz")])
def test_nothing_is_cut_off(web, width, theme, lang):
    it = web(width=width, lang=lang, theme=theme, week="ready")
    if width == 1100:  # the wide course shows the plan in its side rail
        assert it.page.locator(".rl-card .tgo-chest").inner_text().strip() == TEXTS[lang][0]
    it.shot(f"map-{width}")
    it.open_page()
    it.shot(f"page-{width}")
    fits = """selector => { const p = document.querySelector(selector); return [p.scrollWidth <= p.clientWidth,
        [...p.querySelectorAll("button")].filter(b => b.offsetParent).every(b => b.offsetHeight >= 44)] }"""
    assert it.page.evaluate(fits, "#quests") == [True, True]
    it.page.locator("#quests .qs-btn").click()
    it.opened_text()
    it.shot(f"reward-{width}")
    assert it.page.evaluate("""() => { const o = document.querySelector('#qs-over'), box = s => o.querySelector(s).getBoundingClientRect();
        const text = box('.qs-txt b'), art = box('.qs-art'), button = box('.qs-btn');
        return text.top >= 0 && text.bottom <= art.top + 1 && art.bottom <= button.top && button.bottom <= innerHeight }""")
