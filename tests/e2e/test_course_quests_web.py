"""Quests on both learner web hosts, with the real page and a mocked server.

The same steps run in the Telegram Mini App and in the PWA: the tile on the
Course map, the plan of the day with its chests, opening a chest, Back, the
new day. Closed or unreachable, the map has to stay what it was. No account
data, no production request. `QUESTS_REVIEW_DIR` keeps the screenshots.
"""
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import sync_playwright

from tests.e2e.test_pwa_progressive_sections import pwa_document

STATIC = Path(__file__).resolve().parents[2] / "app/static"
ORIGIN = "http://hsk-ai.local"
PATHS = {"telegram": "/course-v3.html", "pwa": "/iphone-pwa/course"}
PLAN = (("continue_lesson", None, True), ("skill_drill", "characters", False), ("voice_dialog", None, False),
        ("mistake_review", None, False))


class Web:
    """One course page of one host with a small stateful quests server."""

    def __init__(self, playwright, host, *, lang="uz", width=390, open_=True, badge=False, plan=PLAN, done_xp=20,
                 seconds=12 * 3600 + 600, states=None, locked=(), theme=None, asset=True):
        self.host, self.lang, self.open, self.badge, self.plan = host, lang, open_, badge, plan
        self.done_xp, self.seconds, self.locked, self.asset = done_xp, seconds, locked, asset
        self.chests = {"goal": "ready" if done_xp >= 50 else "locked",
                       **{kind: "ready" if done else "locked" for kind, _, done in plan}, **(states or {})}
        self.reply, self.map_fails, self.calls, self.maps, self.errors = None, False, [], 0, []
        self.browser = getattr(playwright, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        self.page = page = self.browser.new_page(
            viewport={"width": width, "height": 568 if width == 320 else 844}, is_mobile=True, has_touch=True,
            reduced_motion="reduce", device_scale_factor=int(os.getenv("QUESTS_REVIEW_SCALE", "1")))
        page.set_default_timeout(15000)
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        page.route("**/*", self.serve)
        page.goto(f"{ORIGIN}{PATHS[host]}?lang={lang}", wait_until="domcontentloaded")
        page.wait_for_function("() => typeof MAP !== 'undefined' && MAP && MAP.units")
        if theme:
            page.evaluate("theme => { document.documentElement.dataset.hskTheme = theme }", theme)
        if open_ and asset:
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
                "version:'8.0',ready(){},expand(){},setHeaderColor(){},setBackgroundColor(){},onEvent(){},offEvent(){},"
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
            chest = json.loads(route.request.post_data)["chest"]
            self.calls.append((chest, url.path))
            if self.reply:
                route.fulfill(status=self.reply[0], json={"ok": False, "error": self.reply[1]})
            else:
                route.fulfill(json=self.give(chest))
        elif path.startswith("/api/"):
            route.fulfill(status=404, json={"ok": False, "error": "not_mocked"})
        elif "course-quests" in path and not self.asset:
            route.abort()
        else:
            file = (STATIC / path.lstrip("/")).resolve()
            if file.is_file() and file.is_relative_to(STATIC.resolve()):
                route.fulfill(path=str(file), content_type=mimetypes.guess_type(file)[0] or "application/octet-stream")
            else:
                route.fulfill(status=404, body="")

    def quests(self):
        return {"local_day": "2026-12-22", "seconds_left": self.seconds, "chests": dict(self.chests),
                "ready": list(self.chests.values()).count("ready")}

    def give(self, chest):
        freeze, first = chest == "goal", self.chests[chest] == "ready"
        self.chests[chest] = "opened"
        self.done_xp += 5 if first and not freeze else 0
        return {"ok": True, "chest": chest, "duplicate": not first, "awarded_xp": 5 if first and not freeze else 0,
                "reward": {"type": "freeze", "value": 1} if freeze else {"type": "xp", "value": 5},
                "xp": 2351 + self.done_xp, "daily_xp": self.done_xp, "weekly_xp": self.done_xp, "quests": self.quests()}

    def map(self):
        payload = json.loads((STATIC / "course_v3_data/hsk4.json").read_text(encoding="utf-8"))
        done = sum(ok for _, _, ok in self.plan)
        payload.update(ok=True, authenticated=True, level="hsk4", user={
            "name": "Akbar", "avatar": "阿", "language": self.lang, "is_paid": True, "state": "TRIAL_ACTIVE",
            "onboarding_completed": True})
        payload["progress"] = {**payload.get("progress", {}), "xp": 2351 + self.done_xp, "streak": 12, "completed": 18,
                               "daily_xp": self.done_xp, "local_date": "2026-12-22", "week_start": "2026-12-21"}
        if self.badge:
            payload["progress"]["recap_badge"] = {"kind": "year", "key": "year:2026", "days": 120, "lessons": 90,
                                                  "xp": 4200, "words": 600, "longest_streak": 21, "year": 2026}
        payload["today"] = {
            "goal_xp": 50, "done_xp": self.done_xp, "streak": 12, "total": len(self.plan), "done": done,
            "complete": done == len(self.plan), "level": "hsk4", "local_day": "2026-12-22",
            "tasks": [{"type": kind, "ref": "hsk4:19" if kind == "continue_lesson" else None, "skill": skill,
                       "role": None, "done": ok, "access": "locked" if kind in self.locked else "open",
                       "available": kind not in self.locked} for kind, skill, ok in self.plan]}
        if self.open:
            payload["quests"] = self.quests()
        return payload

    # ---- steps
    def open_page(self):
        self.page.locator(".qst").click()
        self.page.locator("#quests .qs-row").first.wait_for()

    def rows(self):
        return self.page.eval_on_selector_all("#quests .qs-row", """rows => rows.map(r => [
            r.dataset.chest, r.className.split(' ')[1], r.querySelector('.qs-name').innerText.trim(),
            r.querySelector('.qs-bar > span').innerText, r.tagName])""")

    def shot(self, name):
        folder = os.getenv("QUESTS_REVIEW_DIR")
        if folder:
            self.page.wait_for_timeout(250)
            self.page.screenshot(path=f"{folder}/{self.host}-{self.lang}-{name}.png")

    def close(self):
        assert self.errors == []
        self.browser.close()


@pytest.fixture(scope="module")
def playwright():
    with sync_playwright() as instance:
        yield instance


@pytest.fixture(params=list(PATHS))
def web(request, playwright):
    made = []

    def make(**kwargs):
        made.append(Web(playwright, request.param, **kwargs))
        return made[-1]

    yield make
    for item in made:
        item.close()


TEXTS = {
    "uz": ("Vazifa", "Vazifalar", "Bugungi reja", "12 soat", "50 XP to'plang", "Qism 19", "Ieroglif", "Suhbat", "Xatolar"),
    "ru": ("Задания", "Задания", "План на сегодня", "12 ч", "Набрать 50 XP", "Часть 19", "Иероглифы", "Диалог", "Ошибки"),
    "tj": ("Вазифа", "Вазифаҳо", "Нақшаи имрӯз", "12 соат", "50 XP ҷамъ кунед", "Қисм 19", "Ҳарфҳо", "Гуфтугӯ", "Хатоҳо"),
}


@pytest.mark.parametrize("lang", list(TEXTS))
def test_the_page_is_the_plan_of_the_map_with_chests(web, lang):
    it, (tile, title, day, left, goal, *names) = web(lang=lang), TEXTS[lang]
    assert it.page.locator(".qst b").inner_text() == tile
    assert it.page.locator(".qst-n").inner_text() == "1"
    card = it.page.eval_on_selector_all(".tplan .tlbl", "all => all.map(e => e.textContent)")
    it.shot("map")
    it.open_page()
    assert it.page.locator("#quests h1").inner_text() == title
    assert it.page.locator("#quests h2").text_content() == day
    assert it.page.locator(".qs-time").text_content() == left
    assert it.rows() == [
        ["goal", "locked", goal, "20 / 50", "DIV"], ["continue_lesson", "ready", names[0], "1 / 1", "BUTTON"],
        ["skill_drill", "locked", names[1], "0 / 1", "BUTTON"], ["voice_dialog", "locked", names[2], "0 / 1", "BUTTON"],
        ["mistake_review", "locked", names[3], "0 / 1", "BUTTON"]]
    assert card == names
    it.shot("page")


def test_a_chest_opens_once_and_the_numbers_follow_everywhere(web):
    it = web()
    it.open_page()
    it.page.locator('[data-chest="continue_lesson"]').click()
    it.page.locator("#levelup.on").wait_for()
    assert it.calls == [("continue_lesson", "/api/v3/pwa/quests/chest" if it.host == "pwa" else "/api/v3/quests/chest")]
    assert "+5 XP" in it.page.locator("#levelup").inner_text()
    it.shot("chest")
    it.page.locator("#lu-cta").click()
    it.page.wait_for_function("() => !document.querySelector('#levelup.on')")
    assert it.rows()[0][3] == "25 / 50"
    assert it.rows()[1][1:] == ["opened", "Qism 19", "1 / 1", "DIV"]
    it.shot("opened")
    it.page.evaluate("HskQuests.close()")
    assert it.page.locator(".qst-n").count() == 0
    assert it.page.locator(".tplan-h b").inner_text() == "25"


def test_the_goal_chest_shows_the_freeze(web):
    it = web(done_xp=55)
    it.open_page()
    assert it.rows()[0] == ["goal", "ready", "50 XP to'plang", "50 / 50", "BUTTON"]
    it.page.locator('[data-chest="goal"]').click()
    it.page.locator("#levelup.on").wait_for()
    text = it.page.locator("#chestxp").inner_text()
    assert text and "XP" not in text


def test_a_task_goes_where_the_card_goes_and_a_locked_one_nowhere(web):
    it = web(locked=("voice_dialog",))
    it.page.evaluate("() => { window.__went = []; App.openMistakes = () => __went.push('mistakes') }")
    it.open_page()
    assert it.rows()[3][4] == "DIV"
    it.page.locator('[data-chest="mistake_review"]').click()
    assert it.page.evaluate("__went") == ["mistakes"]
    assert it.page.locator("#quests").count() == 0


def test_back_closes_the_page_and_the_map_is_usable_again(web):
    it = web()
    before = it.page.evaluate("scrollY")
    it.open_page()
    if it.host == "telegram":
        assert it.page.evaluate("Telegram.WebApp.BackButton.isVisible") is True
        it.page.evaluate("Telegram.WebApp.BackButton.press()")
    else:
        it.page.go_back()
    it.page.locator("#quests").wait_for(state="detached")
    assert it.page.evaluate("[scrollY, SCREEN, document.querySelector('#s-course').inert]") == [before, "course", False]
    it.open_page()
    it.page.keyboard.press("Escape")
    it.page.locator("#quests").wait_for(state="detached")
    it.open_page()
    it.page.evaluate("HskQuests.close()")
    assert it.page.evaluate("document.activeElement.className") == "qst"


@pytest.mark.parametrize("status,code", [(409, "quest_day_over"), (404, "quests_closed")])
def test_an_answer_that_the_day_changed_reloads_the_map(web, status, code):
    it = web()
    it.open_page()
    it.reply, it.chests, it.open = (status, code), dict.fromkeys(it.chests, "locked"), status == 409
    maps = it.maps
    it.page.locator('[data-chest="continue_lesson"]').click()
    if status == 409:
        it.page.locator("#quests .continue_lesson, #quests [data-chest=continue_lesson].locked").wait_for()
    else:
        it.page.locator("#quests").wait_for(state="detached")
        assert it.page.locator(".qst").count() == 0
    assert it.maps == maps + 1
    assert it.page.locator("#levelup.on").count() == 0


def test_a_failed_chest_stays_ready_and_says_so(web):
    it = web()
    it.open_page()
    it.reply = (503, "quests_unavailable")
    it.page.locator('[data-chest="continue_lesson"]').click()
    it.page.locator("#toast.on").wait_for()
    assert it.rows()[1][1] == "ready"
    it.reply = None
    it.page.locator('[data-chest="continue_lesson"]').click()
    it.page.locator("#levelup.on").wait_for()


def test_after_midnight_the_page_asks_for_the_new_plan(web):
    it = web(seconds=2)
    it.page.wait_for_timeout(2100)
    maps, it.seconds = it.maps, 86400
    it.page.locator(".qst").click()
    it.page.wait_for_function("() => document.querySelector('.qs-time') && /24/.test(document.querySelector('.qs-time').textContent)")
    assert it.maps == maps + 1


def test_a_failed_plan_offers_the_same_retry_as_the_card(web):
    it = web()
    it.open_page()
    it.map_fails = True
    it.page.evaluate("refreshCourseProgress()")
    it.page.locator("#quests .tplan-retry").wait_for()
    it.map_fails = False
    it.page.locator("#quests .tplan-retry").click()
    it.page.locator("#quests .qs-row").first.wait_for()


def test_the_recap_badge_moves_below_the_tile(web):
    it = web(badge=True)
    it.page.locator(".rcb").wait_for()
    it.shot("badge")
    tile, badge = it.page.locator(".qst").bounding_box(), it.page.locator(".rcb").bounding_box()
    assert badge["y"] >= tile["y"] + tile["height"] + 8 and badge["x"] == tile["x"]
    # The path's own Panda stands clear of both.
    assert it.page.locator(".pmasc-bub").first.bounding_box()["y"] >= badge["y"] + badge["height"]


@pytest.mark.parametrize("kwargs", [{"open_": False}, {"asset": False}])
def test_closed_or_unreachable_the_map_is_as_before(web, kwargs):
    it = web(badge=True, **kwargs)
    it.page.locator(".rcb").wait_for()
    it.page.wait_for_timeout(300)
    assert it.page.locator(".qst").count() == 0
    dock = it.page.locator(".rcb-dock").bounding_box()
    assert round(it.page.locator(".rcb").bounding_box()["y"] - dock["y"]) == 54


@pytest.mark.parametrize("width", [320, 430, 1100])
def test_nothing_is_cut_off(web, width):
    it = web(width=width, lang="ru", theme="dark" if width == 430 else None)
    it.shot(f"map-{width}")
    it.open_page()
    it.shot(f"page-{width}")
    assert it.page.evaluate("""() => { const p = document.querySelector('#quests');
        return [p.scrollWidth <= p.clientWidth, [...p.querySelectorAll("button")].filter(b => b.offsetParent).every(b => b.offsetHeight >= 44)] }""") == [True, True]
