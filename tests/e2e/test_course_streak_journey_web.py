"""The streak journey on both learner web hosts, with the real page and a mocked server.

The same steps run in the Telegram Mini App and in the PWA: the streak window,
the way back to a lost streak, the renewed flame, the goals after 50 days and
the day of a return. Closed or unreachable, the streak has to stay what it was.
No account data, no production request. `STREAK_REVIEW_DIR` keeps the screenshots.
"""
import copy
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from tests.e2e.sounds import heard, listen, wait_heard
from tests.e2e.test_course_quests_web import Web, browser  # noqa: F401

TODAY, WEEK = "2026-12-24", ["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"]
XP = {str(n): xp for n, xp in ((7, 35), (14, 140), (30, 210), (50, 350), (75, 525), (100, 700), (150, 1050))}
HOSTS = ("telegram", "pwa")


def goal(current, *choices):
    return {"current": current, "choices": list(choices), "xp": {str(n): XP[str(n)] for n in choices}}


def journey(**parts):
    return {"version": 1, "earnback": None, "goal": goal(75, 75, 100, 150), "boost": None, **parts}


def lost(done, left=2, streak=12):
    return {"lost": streak, "done": done, "need": 3, "until": "2026-12-26", "days_left": left}


def days(*numbers):
    return [f"2026-12-{n:02d}" for n in numbers]


FULL = {"studied": days(*[n for n in range(1, 25) if n not in (8, 17)]),
        "covered": [{"date": d, "kind": "freeze"} for d in days(8, 17)]}
BROKEN = {"studied": days(*range(9, 21), 23, 24), "covered": []}
RUN = dict(streak=52, longest_streak=52, week_activity_dates=WEEK, streak_freezes={"count": 1, "max": 2, "days": []})
BACK = dict(streak=2, longest_streak=12, week_activity_dates=WEEK[2:], streak_freezes={"count": 0, "max": 2, "days": []})


class Journey(Web):
    """One course page whose map has the streak journey (or has not)."""

    def __init__(self, browser, host, progress=None, month=None, *, journey_=None, asset=True, **options):
        self.progress = {**(progress or RUN), "streak_repair": None, "moment": (progress or {}).get("moment")}
        self.journey, self.days, self.asked, self.sent, self.refuse = journey_, month or FULL, [], [], None
        self.streak_assets, self.streak_asset = [], asset
        super().__init__(browser, host, open_=False, **options)
        if journey_ and asset:
            self.page.wait_for_function("window.HskStreak && HskStreak.shown()")

    def map(self):
        payload = super().map()
        payload["progress"].update(copy.deepcopy(self.progress), local_date=TODAY)
        if self.journey:
            payload["progress"]["streak_journey"] = copy.deepcopy(self.journey)
        payload["study_setup"] = {"streak_target_days": 14, "daily_goal_xp": 40, "preferred_focus": "course", "goal_chosen": True}
        payload["quests"] = None
        return payload

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if "course-streak" in path:
            self.streak_assets.append(path)
            if not self.streak_asset:
                route.abort()
                return
        if path in ("/api/v3/streak/month", "/api/v3/pwa/streak/month"):
            assert ("/pwa/" in path) == (self.host == "pwa")
            month = json.loads(route.request.post_data)["month"]
            self.asked.append(month)
            if self.refuse == "month":
                route.fulfill(status=503, json={"ok": False})
                return
            found = self.days if month == "2026-12" else {"studied": ["2026-11-30"], "covered": []}
            route.fulfill(json={"ok": True, "month": {"month": month, "today": TODAY, "first_month": "2026-11", **found}})
        elif path in ("/api/v3/preferences", "/api/v3/pwa/preferences"):
            body = {k: v for k, v in json.loads(route.request.post_data).items() if k != "initData"}
            self.sent.append(body)
            days_ = body.get("streak_target_days")
            route.fulfill(status=503 if self.refuse == "save" else 200,
                          json={"ok": self.refuse != "save", "profile": {"streak_target_days": days_}})
        else:
            super().serve(route)

    # The server's answer to a finished lesson, then the button of the result screen.
    def lesson(self, *, now, extended=True, prev=0, moment=None, counted=False, **award):
        self.page.evaluate("""g => {
          document.querySelector('#flow').classList.add('on');
          applyStudyAward({ok: true, gamification: g});
          App.showLevelUp('lesson', {ok: true, gamification: g}, {src: 1});
        }""", {"awarded_xp": 20, "xp": 2400, "streak": now, "previous_streak": prev, "streak_updated": extended,
               "moment": moment, "local_date": TODAY, "week_start": WEEK[0], "week_activity_dates": self.progress["week_activity_dates"],
               "streak_freezes": self.progress["streak_freezes"], **award,
               "streak_journey": {**self.journey, "counted": counted} if self.journey else None})
        self.page.locator("#levelup.on #lu-cta").click()

    def shot(self, name):
        folder = os.getenv("STREAK_REVIEW_DIR")
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(Path(folder) / f"{name}-{self.host}-{self.lang}.png"))

    def done(self):
        assert self.errors == []
        self.page.close()


def text(page, selector):
    return " ".join(page.locator(selector).first.inner_text().split())


def cells(page, name):
    return page.locator(f".stk-g s.{name}").all_inner_texts()


def wide(page, root):
    return page.evaluate("""root => [...document.querySelectorAll(root + ' *')].filter(e => {
      const r = e.getBoundingClientRect(), s = getComputedStyle(e);
      return r.width && !e.closest('svg') && !e.closest('.mo-hy-top') && !e.classList.contains('lu-conf') && !e.classList.contains('stk-heard')
        && (r.left < -1 || r.right > innerWidth + 1 || (e.scrollWidth > e.clientWidth + 2 && !['inline', 'contents'].includes(s.display)));
    }).map(e => e.className || e.tagName)""", root)


@pytest.mark.parametrize("host", HOSTS)
def test_closed_nothing_is_asked_and_the_window_is_the_previous_one(browser, host):  # noqa: F811
    web = Journey(browser, host, BACK)
    page = web.page
    assert page.locator(".stk-dock").count() == 0
    page.evaluate("HskPwaProgress.open('streak')")
    page.locator("#p45-progress .p45-calendar").wait_for()
    page.keyboard.press("Escape")
    web.lesson(now=2, prev=1)
    page.locator('.mo[data-hy="daily"]').wait_for()
    assert web.streak_assets == [] and web.asked == []
    web.done()


@pytest.mark.parametrize("host", HOSTS)
def test_without_the_module_the_previous_screens_stay(browser, host):  # noqa: F811
    web = Journey(browser, host, BACK, journey_=journey(earnback=lost(2)), asset=False)
    page = web.page
    page.wait_for_timeout(300)
    assert web.streak_assets and page.locator(".stk-dock").inner_text() == ""
    page.locator('[data-progress="streak"]').first.click()
    page.locator("#p45-progress .p45-calendar").wait_for()
    page.keyboard.press("Escape")
    web.lesson(now=2, prev=1, counted=True)
    page.locator('.mo[data-hy="daily"]').wait_for()
    page.locator("#lu-cta").click()
    page.wait_for_function("!document.querySelector('#levelup').classList.contains('on')")
    # A second lesson of the day has no streak screen of its own to fall back to.
    web.lesson(now=2, extended=False, counted=True)
    page.wait_for_function("!document.querySelector('#levelup').classList.contains('on')")
    web.done()


@pytest.mark.parametrize("host", HOSTS)
def test_the_window_shows_the_month_the_goal_and_the_reserve(browser, host):  # noqa: F811
    web = Journey(browser, host, journey_=journey())
    page = web.page
    chip = page.locator('#s-course [data-progress="streak"]')
    chip.click()
    page.locator("#streak .stk-g .f").first.wait_for()
    assert page.locator("#streak").get_attribute("data-mode") == "on"
    assert text(page, ".stk-n b") == "52" and "53" in text(page, ".stk-top .stk-card")
    assert cells(page, "f") == ["8", "17"] and cells(page, "t") == ["24"] and len(cells(page, "r")) == 24
    # Bands begin and end at the week's edges.
    assert cells(page, "a") == ["1", "7", "14", "21"] and cells(page, "z") == ["6", "13", "20", "24"]
    assert page.locator(".stk-r").get_attribute("aria-label") == "52 / 75" and text(page, ".stk-w") == "Yana 23 kun, olov yangilanadi!"
    assert [t.split("\n")[0] for t in page.locator(".stk-two b").all_inner_texts()] == ["52 kun", "1 / 2"]
    assert page.locator(".wrap").evaluate("e => e.inert") and wide(page, "#streak") == []
    # Telegram has a back button of its own.
    assert page.locator('[data-stk="close"]').is_visible() == (host == "pwa")
    web.shot("window")
    page.locator('[data-stk="previous"]').click()
    page.wait_for_function("document.querySelectorAll('.stk-g s.r').length === 1")
    assert text(page, ".stk-m b") == "Noyabr 2026" and web.asked == ["2026-12", "2026-11"]
    assert page.locator('[data-stk="previous"]').is_disabled()
    # A fresh answer of the server draws the window again and leaves the finger's place alone.
    page.evaluate("HskStreak.refresh()")
    assert text(page, ".stk-m b") == "Noyabr 2026"
    page.locator('[data-stk="next"]').click()
    assert text(page, ".stk-m b") == "Dekabr 2026" and page.locator('[data-stk="next"]').is_disabled()
    assert web.asked == ["2026-12", "2026-11"], "a month that is here is not asked again"
    page.evaluate("NavBack.goBack()")
    assert page.locator("#streak").count() == 0 and not page.locator(".wrap").evaluate("e => e.inert")
    assert chip.evaluate("e => e === document.activeElement")
    web.done()


def test_the_window_before_today_and_without_the_month(browser):  # noqa: F811
    web = Journey(browser, "pwa", {**RUN, "streak": 51, "longest_streak": 60, "week_activity_dates": WEEK[:3]}, journey_=journey())
    page = web.page
    web.refuse = "month"
    page.locator('#s-course [data-progress="streak"]').click()
    page.locator('[data-stk="retry"]').wait_for()
    assert page.locator("#streak").get_attribute("data-mode") == "off"
    # This week is known without the request.
    assert cells(page, "r") == ["21", "22", "23"] and cells(page, "n") == ["24"]
    web.refuse = None
    page.locator('[data-stk="retry"]').click()
    page.wait_for_function("document.querySelectorAll('.stk-g s.r').length > 20")
    assert page.locator('[data-stk="retry"]').count() == 0
    page.locator('.stk-top [data-stk="study"]').click()
    page.locator("#sheet.on").wait_for()
    assert page.locator("#streak").count() == 0
    web.done()


@pytest.mark.parametrize("host", HOSTS)
def test_the_goal_is_changed_in_the_window(browser, host):  # noqa: F811
    web = Journey(browser, host, journey_=journey())
    page = web.page
    page.evaluate("loadCues()")
    listen(page)
    page.evaluate("HskPwaProgress.open('streak')")
    page.locator('[data-stk="goal"]').click()
    options = page.locator(".stk-goals .o")
    assert [" ".join(t.split()) for t in options.all_inner_texts()] == ["75 kun +525 XP", "100 kun +700 XP", "150 kun +1050 XP"]
    assert options.first.get_attribute("aria-checked") == "true"
    page.evaluate("NavBack.goBack()")
    assert page.locator(".stk-goals").count() == 0 and page.locator("#streak").count() == 1, "back closes the goals first"
    page.locator('[data-stk="goal"]').click()
    options.nth(1).click()
    web.refuse = "save"
    page.locator('[data-stk="save"]').click()
    page.wait_for_function("document.querySelector('.stk-goals .e').textContent")
    assert page.locator(".stk-r").get_attribute("aria-label") == "52 / 75"
    web.refuse = None
    page.locator('[data-stk="save"]').click()
    page.wait_for_function("!document.querySelector('.stk-goals')")
    assert page.locator(".stk-r").get_attribute("aria-label") == "52 / 100" and web.sent == [{"streak_target_days": 100}] * 2
    assert page.evaluate("MAP.study_setup.streak_target_days") == 100
    assert heard(page) == ["tick", "set"]
    web.done()


@pytest.mark.parametrize("host", HOSTS)
def test_the_lost_streak_after_a_lesson_and_on_the_course(browser, host):  # noqa: F811
    web = Journey(browser, host, BACK, BROKEN, journey_=journey(earnback=lost(2), goal=goal(None, 7, 14, 30)), motion="no-preference")
    page = web.page
    assert "12 kunlik seriyani qaytaring!" in text(page, ".stk-card") and "Yana 1 ta dars, 2 kun qoldi" in text(page, ".stk-card")
    page.evaluate("loadCues()")
    listen(page)
    web.lesson(now=2, prev=1, counted=True)
    page.locator(".stk-earn").wait_for()
    assert text(page, ".stk-earn .mo-count") == "12" and page.locator(".stk-three .on").count() == 2
    assert page.locator("#lu-cta").is_enabled(), "the button is there from the first frame"
    page.locator(".stk-three .new.pop").wait_for()
    assert heard(page)[-1] == "stoke" and wide(page, "#levelup") == []
    web.shot("second")
    page.locator(".stk-later").click()
    page.wait_for_function("!document.querySelector('#levelup').classList.contains('on')")
    page.wait_for_timeout(600)
    assert page.locator("#sheet.on").count() == 0, "later means later"
    # The same day again: the day's flame has been shown, only the way back is left.
    web.lesson(now=2, extended=False, counted=True)
    page.locator(".stk-earn").wait_for()
    page.locator("#lu-cta").click()
    page.locator("#sheet.on").wait_for()
    page.evaluate("App.closeSheet()")
    page.locator('#s-course [data-progress="streak"]').click()
    page.locator("#streak[data-mode=dark]").wait_for()
    assert page.locator('[data-stk="goal"]').count() == 0
    web.done()


def test_after_the_first_lesson_the_ignition_comes_first(browser):  # noqa: F811
    web = Journey(browser, "pwa", {**BACK, "streak": 1, "week_activity_dates": [TODAY]}, BROKEN,
                  journey_=journey(earnback=lost(1, 3)))
    page = web.page
    web.lesson(now=1, counted=True, moment={"kind": "ignite", "key": f"ignite:{TODAY}", "trigger": "restart", "ask_goal": False,
                                          "goal": goal(None, 7, 14, 30)})
    page.locator(".mo-hero").press("Enter")
    page.wait_for_function("!document.querySelector('#lu-cta').disabled")
    assert page.locator(".stk-earn").count() == 0
    page.locator("#lu-cta").click()
    page.locator(".stk-earn").wait_for()
    assert text(page, ".stk-heard") == "Taslim bo'lmang!" and page.locator(".stk-three .on").count() == 1
    assert "Yana 2 ta dars, 3 kun qoldi" in text(page, ".stk-left")
    web.done()


@pytest.mark.parametrize("host", HOSTS)
def test_the_lost_streak_is_back(browser, host):  # noqa: F811
    kept = {"count": 0, "max": 2, "days": WEEK[:2]}
    web = Journey(browser, host, {**BACK, "streak": 14, "longest_streak": 14, "streak_freezes": kept}, journey_=journey(),
                  motion="no-preference")
    page = web.page
    page.evaluate("loadCues()")
    listen(page)
    web.lesson(now=14, prev=2, extended=False, counted=True, moment={
        "kind": "earnback_done", "key": f"earnback-done:{TODAY}", "streak": 14, "lost": 12, "returned": WEEK[:2]})
    page.locator(".stk-won").wait_for()
    page.wait_for_function("!document.querySelector('#levelup').classList.contains('mo-nocta')")
    assert page.locator(".stk-won .mo-count i").all_inner_texts() == ["2", "14"]
    assert page.locator(".stk-won .mo-dot.stk-back.in").count() == 2 and page.locator(".stk-won .mo-dot.on").count() == 2
    assert page.locator(".stk-won .stk-big.cold").count() == 0
    assert heard(page)[-2:] == ["regain", "today"]
    web.shot("back")
    page.locator("#lu-cta").click()
    page.wait_for_function("!document.querySelector('#levelup').classList.contains('on')")
    key = f"earnback-done:{TODAY}"
    assert [b["moment"] for b in web.sent] == [{"key": key, "action": "shown"}, {"key": key, "action": "close"}]
    web.done()


REACHED = {"kind": "goal_reached", "key": f"goal-reached:{TODAY}:50", "streak": 50, "xp": 350, "goal": goal(None, 75, 100, 150)}


@pytest.mark.parametrize("host", HOSTS)
def test_the_finger_renews_the_flame_and_the_goals_go_on(browser, host):  # noqa: F811
    web = Journey(browser, host, {**RUN, "streak": 50}, journey_=journey(goal=goal(None, 75, 100, 150)), motion="no-preference")
    page = web.page
    page.evaluate("loadCues()")
    listen(page)
    web.lesson(now=50, prev=49, moment=REACHED)
    page.locator(".stk-renew .stk-up").wait_for()
    assert text(page, ".stk-up") == "Yuqoriga suring"
    assert not page.locator("#lu-cta").is_visible() and text(page, ".stk-renew .mo-xp") == "+350 XP"
    old = page.locator(".stk-big").inner_html()
    box = page.locator(".stk-big").bounding_box()
    x, y = box["x"] + box["width"] / 3, box["y"] + box["height"] / 2

    def drag(far):
        page.locator(".stk-renew").evaluate("""(el, [x, y, far]) => ['pointerdown', 'pointermove', 'pointerup'].forEach((type, i) =>
          el.dispatchEvent(new PointerEvent(type, {bubbles: true, clientX: x, clientY: y - (i ? far : 0)})))""", [x, y, far])

    drag(20)
    page.wait_for_timeout(120)
    assert page.locator(".stk-renew.soar").count() == 0, "a small move is not a swipe"
    drag(80)
    page.locator(".stk-renew.landed").wait_for()
    assert text(page, ".stk-heard") == "Olov yangilandi!"
    assert page.locator(".stk-big").inner_html() != old and page.locator(".stk-up").count() == 0
    page.locator("#lu-cta").wait_for(state="visible")
    assert heard(page)[-2:] == ["soar", "evolve"]
    web.shot("renewed")
    page.locator("#lu-cta").click()
    assert [" ".join(t.split()) for t in page.locator(".mo-opt").all_inner_texts()] == ["75 kun +525 XP", "100 kun +700 XP", "150 kun +1050 XP"]
    assert "Yangi maqsad qo'ying!" in text(page, ".mo-title")
    page.locator('.mo-opt[data-goal="75"]').click()
    page.locator("#lu-cta").click()
    page.wait_for_function("!document.querySelector('#levelup').classList.contains('on')")
    assert web.sent[-1] == {"moment": {"key": REACHED["key"], "action": "goal"}, "streak_target_days": 75}
    web.done()


def test_the_year_by_keyboard_and_without_motion(browser):  # noqa: F811
    web = Journey(browser, "pwa", {**RUN, "streak": 365}, journey_=journey(goal=goal(None)))
    page = web.page
    web.lesson(now=365, prev=364, moment={**REACHED, "key": f"goal-reached:{TODAY}:365", "streak": 365, "xp": 2555, "goal": goal(None)})
    page.locator(".stk-up").press("Enter")
    page.locator(".stk-renew.landed").wait_for()
    assert text(page, ".stk-heard") == "Roppa-rosa bir yil!"
    page.locator("#lu-cta").click()
    page.wait_for_function("!document.querySelector('#levelup').classList.contains('on')")
    assert [b["moment"]["action"] for b in web.sent] == ["shown", "close"]
    web.done()


@pytest.mark.parametrize("host", HOSTS)
def test_the_day_of_the_return(browser, host):  # noqa: F811
    moment = {"kind": "comeback", "key": f"comeback:{TODAY}"}
    away = {**BACK, "streak": 0, "week_activity_dates": [], "moment": moment}
    web = Journey(browser, host, away, journey_=journey(boost={"factor": 2, "minutes": 10, "seconds_left": None}), motion="no-preference")
    page = web.page
    page.locator("#sheet.on .stk-hello").wait_for()
    assert text(page, ".stk-hello .stk-say") == "Qaytganingiz yaxshi!" and text(page, ".stk-hello h2") == "10 daqiqa 2× XP!"
    page.wait_for_timeout(1300)
    web.shot("return")
    page.locator(".stk-hello .stk-main").click()
    page.wait_for_function("document.querySelector('#sheet.on') && !document.querySelector('.stk-hello')")
    assert web.sent == [{"moment": {"key": moment["key"], "action": a}} for a in ("shown", "done")]
    page.evaluate("App.closeSheet()")
    page.evaluate("HSKMoments.home()")
    page.wait_for_timeout(1200)
    assert page.locator(".stk-hello").count() == 0, "once"
    # The first lesson has started the ten minutes; the chip counts them and goes.
    page.evaluate("b => { MAP.progress.streak_journey = b; renderCourse(); }", journey(boost={"factor": 2, "minutes": 10, "seconds_left": 3}))
    page.locator(".stk-boost").wait_for()
    assert text(page, ".stk-boost em") in ("0 daq 3 s", "0 daq 2 s")
    page.wait_for_function("!document.querySelector('.stk-boost')", timeout=5000)
    web.done()


@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
def test_every_screen_fits_the_smallest_phone(browser, language):  # noqa: F811
    web = Journey(browser, "telegram", BACK, BROKEN, lang=language, width=320,
                  journey_=journey(earnback=lost(2), goal=goal(None, 7, 14, 30), boost={"factor": 2, "minutes": 10, "seconds_left": 500}))
    page = web.page
    assert wide(page, ".stk-dock") == []
    # No plural notation and no placeholder reaches the learner.
    seen = [page.locator(".stk-dock").inner_text()]
    web.lesson(now=2, prev=1, counted=True)
    page.locator(".stk-earn").wait_for()
    seen.append(page.locator("#levelup").inner_text())
    assert wide(page, "#levelup") == [] and page.evaluate("(e => e.scrollHeight - e.clientHeight)(document.querySelector('#lu-stage'))") <= 1
    page.locator(".stk-later").click()
    page.evaluate("p => { Object.assign(MAP.progress, p); HskStreak.open(); }", {**RUN, "streak_journey": journey()})
    page.locator("#streak .stk-r").wait_for()
    seen.append(page.locator("#streak").inner_text())
    assert wide(page, "#streak") == []
    page.locator('[data-stk="goal"]').click()
    seen.append(page.locator(".stk-goals").inner_text())
    assert wide(page, ".stk-goals") == [] and page.locator(".stk-goals .in").evaluate("e => e.scrollHeight - e.clientHeight") <= 1
    for words in seen:
        assert words.strip() and not any(mark in words for mark in "{}[]|"), words
    web.done()


def test_russian_counts():
    from subprocess import run

    module = Path(__file__).resolve().parents[2] / "app/static/course_v3_data/course-streak.js"
    code = "globalThis.window={document:{}};require(process.argv[1]);const f=window.HskStreak._forms;" \
        "console.log([1,2,5,11,12,14,21,22,25,101,111].map(n=>f('[день|дня|дней]',n)).join(' '))"
    out = run(["node", "-e", code, str(module)], capture_output=True, text=True, check=True).stdout.split()
    assert out == ["день", "дня", "дней", "дней", "дней", "дней", "день", "дня", "дней", "день", "дней"]


def test_the_sounds_of_the_journey_are_in_the_score():
    from tests.test_hsk_cues_contract import web_score

    assert {"stoke", "regain", "soar", "evolve", "twice"} <= set(web_score())
    assert wait_heard
