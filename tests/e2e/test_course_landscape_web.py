"""The wide course screen on both learner web hosts, with the real page and a mocked server.

From 900px on, the lesson is a painted landscape: the map's own buttons stand on
its road, a chosen part shows its card, and the bottom bar is a side rail. A
phone never asks for any of it. No account data, no production request.
`LANDSCAPE_REVIEW_DIR` keeps the screenshots.
"""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import sync_playwright

from tests.e2e.test_course_quests_web import PATHS, ORIGIN, STATIC, Web

HOSTS = tuple(PATHS)
NODE = "#s-course .path:not([hidden]) .node"


class Desk(Web):
    """One course page of one host in a desktop window."""

    def __init__(self, browser, host="telegram", *, lang="uz", size=(1440, 900), level="hsk4", current=22, free=False,
                 foundation=None, quests=False, badge=False, today=True, asset=True, motion="reduce", theme=None, limit=None):
        self.level, self.current, self.free, self.today, self.limit = level, current, free, today, limit
        self.started, self.wide_asset, self.asked = [], asset, []
        self.host, self.lang, self.open, self.badge, self.asset = host, lang, quests, badge, True
        self.plan = (("continue_lesson", None, True), ("skill_drill", "characters", False), ("mistake_review", None, False))
        self.chest = {"day": "2026-12-22", "chest": "first", "yesterday": False}
        self.opened, self.full, self.locked, self.month = 12, False, (), "2026-12"
        self.foundation, self.week_seconds, self.xp = foundation, 5 * 86400, 20
        self.week = {"start": "2026-12-21", "goal": 390, "me": 290, "panda": 100, "pace": 20, "chest": "locked"}
        self.reply, self.map_fails, self.calls, self.maps, self.errors, self.assets = None, False, [], 0, [], []
        self.page = page = browser.new_page(viewport={"width": size[0], "height": size[1]}, reduced_motion=motion,
                                            device_scale_factor=int(os.getenv("LANDSCAPE_REVIEW_SCALE", "1")))
        page.set_default_timeout(15000)
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        page.route("**/*", self.serve)
        page.goto(f"{ORIGIN}{PATHS[host]}?lang={lang}", wait_until="domcontentloaded")
        page.wait_for_function("() => typeof MAP !== 'undefined' && MAP && MAP.units && document.querySelector('#s-course .node')")
        if theme:
            page.evaluate("theme => { document.documentElement.dataset.hskTheme = theme }", theme)

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if "landscape" in path:
            self.asked.append(path)
            if not self.wide_asset:
                return route.abort()
        return super().serve(route)

    def map(self):
        payload = json.loads((STATIC / f"course_v3_data/{self.level}.json").read_text(encoding="utf-8"))
        foundation, self.foundation = self.foundation, None  # the level is ours, not the fixture's
        payload = {**super().map(), "units": payload["units"], "level": self.level}
        self.foundation = foundation
        if foundation:
            payload["foundation"] = foundation
        lessons = [lesson for unit in payload["units"] for lesson in unit["lessons"]]
        for order, lesson in enumerate(lessons, 1):
            lesson["status"] = "done" if order < self.current else "current" if order == self.current else "locked"
            if lesson["status"] == "done":
                lesson["stars"] = 3
            if self.free and order > 3:
                lesson["locked_premium"] = True
        for unit in payload["units"]:
            states = {lesson["status"] for lesson in unit["lessons"]}
            unit["status"] = "done" if states == {"done"} else "locked" if states == {"locked"} else "current"
        payload["user"]["is_paid"] = not self.free
        if not self.today:
            del payload["today"]
        if self.limit:
            payload["lesson_limit"] = self.limit
        return payload

    # ---- steps
    def node(self, index):
        return self.page.locator(NODE).nth(index)

    def card(self):
        return self.page.locator("#s-course .cl-card")

    def passed(self):
        """What the page does with its map once the server has kept a finished part."""
        self.page.evaluate("""() => {
          const all = allLessons(), now = all.findIndex(l => l.status === 'current');
          Object.assign(all[now], {status: 'done', stars: 3}); all[now + 1].status = 'current';
          renderCourse();
        }""")

    def spy(self, *names):
        """Record the page's own actions in place of running them."""
        self.page.evaluate("names => { window.__did = []; names.forEach(name => { window[name] = (...a) => { __did.push([name, ...a.filter(x => typeof x !== 'object')]) } }) }", list(names))

    def did(self):
        return self.page.evaluate("() => __did")

    def shot(self, name):
        folder = os.getenv("LANDSCAPE_REVIEW_DIR")
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
            self.page.wait_for_timeout(900)
            self.page.screenshot(path=str(Path(folder) / f"{name}.png"))


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        browser = getattr(playwright, os.getenv("PWA_E2E_ENGINE", "chromium")).launch(headless=True)
        yield browser
        browser.close()


@pytest.mark.parametrize("host", HOSTS)
def test_the_lesson_is_a_landscape_and_the_parts_stand_on_its_road(browser, host):
    desk = Desk(browser, host)
    page = desk.page
    assert page.locator("#s-course .path:not([hidden])").count() == 1
    assert page.locator(NODE).count() == 9
    assert page.locator(".cl-zi").inner_text() == "经理对我印象不错"
    assert page.locator(".cl-of b").inner_text() == "3-dars"
    # The current part is chosen, and its card says what the phone's sheet says.
    card = desk.card()
    assert "4-qism" in card.inner_text() and "lǜshī" in card.inner_text()
    assert card.locator("button.cl-cta").inner_text().strip() == "Davom etish"
    # Nothing is outside the window, and no part lies under the card or beside the road.
    boxes = page.evaluate("""() => {
      const r = s => [...document.querySelectorAll(s)].map(e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom] });
      return {nodes: r('#s-course .path:not([hidden]) .node'), card: r('.cl-card')[0], bar: r('.cl .ctop')[0], strip: r('.crail')[0], nav: r('#nav')[0],
        wide: document.documentElement.scrollWidth, high: document.documentElement.scrollHeight};
    }""")
    assert (boxes["wide"], boxes["high"]) == (1440, 900)
    assert boxes["nav"] == [0, 0, 104, 900]
    left, top, right, bottom = boxes["card"]
    assert top > boxes["bar"][3]
    for a, b, c, d in boxes["nodes"]:
        assert a >= 104 and c <= 1440 and d <= boxes["strip"][1]
        assert c <= left or a >= right or d <= top or b >= bottom, "the card covers a part"
    title = page.locator(".cl-zi").bounding_box()
    assert title["x"] + title["width"] <= left or title["y"] + title["height"] <= top
    # A gap in a paint mask would show the ink picture behind the first parts.
    assert 40 < float(page.evaluate("getComputedStyle(document.querySelector('.path:not([hidden]) .cl-paint')).getPropertyValue('--at')").strip("% ")) < 43
    desk.shot(f"{host}-day")
    assert not desk.errors


@pytest.mark.parametrize("host", HOSTS)
def test_a_phone_asks_for_nothing_and_keeps_its_map(browser, host):
    desk = Desk(browser, host, size=(390, 844))
    page = desk.page
    assert desk.asked == []
    assert page.locator("#s-course .cl, .cl-card").count() == 0
    assert page.locator("#s-course .path").first.is_visible()
    nav = page.locator("#nav").bounding_box()
    assert nav["y"] > 700 and nav["width"] > 300
    assert not desk.errors


@pytest.mark.parametrize("host", HOSTS)
def test_the_card_does_what_the_part_allows(browser, host):
    desk = Desk(browser, host)
    desk.spy("startLesson", "openLockedLessonSheet", "offerSkipTest", "warmLessonPreviewAudio")
    desk.card().locator("button.cl-cta").click()
    assert ["startLesson", 21] in desk.did()
    # A passed part: the stars and a repeat. A click on the chosen part does the same as its button.
    desk.node(1).click()
    assert "2-qism" in desk.card().inner_text() and desk.card().locator(".cl-stars").count() == 1
    assert desk.card().locator("button.cl-cta").inner_text().strip() == "Takrorlash"
    assert desk.node(1).get_attribute("aria-pressed") == "true" and desk.node(3).get_attribute("aria-pressed") == "false"
    desk.node(1).click()
    assert ["startLesson", 19] in desk.did()
    # A closed part can be read, not opened.
    count = len(desk.did())
    desk.node(5).click()
    assert desk.card().locator("button").count() == 0
    assert "Avvalgi darsni tugating" in desk.card().inner_text()
    desk.node(5).click()
    assert len(desk.did()) == count
    # The review of the lesson says its sentence.
    desk.node(8).click()
    assert "经理对我印象不错" in desk.card().inner_text() and "9-qism" in desk.card().inner_text()
    # The first part of a closed lesson offers the skip test.
    desk.page.locator(".cl-next").click()
    assert desk.page.locator(".cl-of b").inner_text() == "4-dars"
    desk.card().locator("button.cl-cta").click()
    assert desk.did()[-1][0] == "offerSkipTest"
    assert not desk.errors


def test_a_paid_part_leads_to_the_same_offer(browser):
    desk = Desk(browser, free=True)
    desk.spy("startLesson", "openLockedLessonSheet", "offerSkipTest", "warmLessonPreviewAudio")
    desk.node(6).click()
    button = desk.card().locator("button.cl-cta")
    assert button.inner_text().strip() == "Pro olish"
    # The page's own .pro rules must not move the button out of the card.
    box, card = button.bounding_box(), desk.card().bounding_box()
    assert abs((box["x"] - card["x"]) - (card["x"] + card["width"] - box["x"] - box["width"])) < 1
    button.click()
    assert [call[0] for call in desk.did()] == ["openLockedLessonSheet"]
    assert not desk.errors


def test_the_keyboard_reaches_a_part_and_then_its_button(browser):
    desk = Desk(browser)
    desk.spy("startLesson", "warmLessonPreviewAudio")
    desk.node(0).focus()
    desk.page.keyboard.press("Enter")
    assert "1-qism" in desk.card().inner_text()
    desk.page.keyboard.press("Tab")
    assert desk.page.evaluate("document.activeElement.className") == "cl-cta"
    desk.page.keyboard.press("Enter")
    assert ["startLesson", 18] in desk.did()


@pytest.mark.parametrize("level,current,parts", [("hsk1", 1, 3), ("hsk4", 43, 11), ("nhsk1", 1, 4), ("nhsk3", 30, None)])
@pytest.mark.parametrize("size", [(900, 700), (1024, 768), (1366, 768), (1920, 950)])
def test_every_count_of_parts_fits_every_window(browser, level, current, parts, size):
    """Lessons have 2-12 places; every one keeps a tap's size and its own room."""
    desk = Desk(browser, level=level, current=current, size=size, lang="ru")
    page = desk.page
    if parts:
        assert page.locator(NODE).count() == parts
    bad = page.evaluate("""async () => {
      const bad = [], box = e => e.getBoundingClientRect(), $ = s => document.querySelector(s);
      const hit = (a, b, gap) => a.left < b.right - gap && a.right > b.left + gap && a.top < b.bottom - gap && a.bottom > b.top + gap;
      // Reduced motion shortens every transition to a frame; measure what is left after it.
      const frame = () => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
      const drawn = async () => { do await frame(); while (document.getAnimations().some(a => a instanceof CSSTransition)); };
      for (let unit = 0; unit < MAP.units.length; unit++) {
        HskCourseLandscape.go(unit);
        await drawn();
        const nodes = [...document.querySelectorAll('#s-course .path:not([hidden]) .node')], stage = box($('.cl'));
        nodes.forEach((n, i) => {
          const b = box(n), next = nodes[i + 1] && box(nodes[i + 1]);
          if (b.width < 36) bad.push([unit, i, 'small', b.width]);
          if (b.left < stage.left || b.right > stage.right || b.bottom > stage.bottom) bad.push([unit, i, 'outside']);
          if (next && Math.hypot(b.left + b.width / 2 - next.left - next.width / 2, b.top + b.height / 2 - next.top - next.height / 2) < (b.width + next.width) / 2) bad.push([unit, i, 'touch']);
          const word = n.querySelector('.cl-zh');
          if (word && box(word).width > b.width - 4) bad.push([unit, i, 'word', word.textContent]);
        });
        const title = $('.cl-zi') && box($('.cl-zi'));
        if (title && title.bottom > stage.bottom) bad.push([unit, 'title']);
        if (title && hit(box($('.cl-title')), box($('.cl .ctop')), 0)) bad.push([unit, 'title under the bar']);
        for (const n of nodes.filter(n => n.dataset.idx)) {
          if (n.getAttribute('aria-pressed') !== 'true') n.click();
          const card = box($('.cl-card'));
          if (card.top < stage.top || card.left < stage.left || card.right > stage.right || card.bottom > stage.bottom) bad.push([unit, n.dataset.idx, 'card outside', card.top]);
          if (hit(card, box($('.cl .ctop')), 1) || hit(card, box($('.cl-of')), 1) || hit(card, box($('.cl-zi')), 1)) bad.push([unit, n.dataset.idx, 'card over the title']);
          nodes.forEach((m, i) => { if (hit(card, box(m), 6)) bad.push([unit, n.dataset.idx, 'covers', i]); });
        }
      }
      return bad;
    }""")
    assert bad == []
    assert page.evaluate("document.documentElement.scrollWidth") == size[0]
    assert not desk.errors


@pytest.mark.parametrize("host", HOSTS)
def test_the_chest_the_quests_and_the_year_keep_their_actions(browser, host):
    desk = Desk(browser, host, current=43, quests=True, badge=True)
    page = desk.page
    page.locator(".cl .ctop .qst").wait_for()
    assert page.locator(".cl .ctop .rcb").is_visible()
    # Reduced motion gives every change a 0.01ms transition: the old height may last one frame.
    page.wait_for_function("""() => { const all = [...document.querySelectorAll('.cl .ctop :is(.qst,.rcb,.htop,.cl-pager)')];
      return all.length === 4 && all.every(e => Math.round(e.getBoundingClientRect().height) === 48) }""")
    desk.shot(f"{host}-bar")
    page.evaluate("() => { window.__chest = 0; App.openChest = () => { __chest++ } }")
    page.locator(f"{NODE}.chest").click()
    assert page.evaluate("__chest") == 1
    boss = page.locator(f"{NODE}.boss")
    assert boss.is_disabled() and boss.get_attribute("aria-label") == "1–5-darslar takrori"
    page.locator(".cl .ctop .qst").click()
    page.locator("#quests").wait_for()
    desk.shot(f"{host}-quests")
    assert not desk.errors


def test_nothing_is_said_twice(browser):
    """One place each (owner, 2026-12-25): the streak in the bar, the lesson on the road, the rest of the plan below."""
    desk = Desk(browser)
    page = desk.page
    strip = page.locator(".crail")
    assert strip.inner_text().split() == ["Bugun", "20/50", "XP", "Ieroglif", "Xatolar"]
    assert page.locator("#s-course [data-progress=streak]:visible, #s-course .cal:visible").count() == 1
    assert page.locator("#s-course").inner_text().count("Davom etish") == 1
    assert page.locator("#s-course").inner_text().count("-dars") == 1
    assert strip.bounding_box()["height"] <= 80
    # The chest is the one thing the plan's own button still opens.
    desk = Desk(browser, quests=True)
    desk.page.locator(".cl .ctop .qst").wait_for()
    assert desk.page.locator(".crail .tgo-chest").is_visible()
    # Without a plan there is no empty strip.
    desk = Desk(browser, today=False)
    assert desk.page.locator(".crail").is_hidden()
    assert not desk.errors


def test_the_basics_from_zero_stay_within_reach(browser):
    first = {"id": "starter0_hsk1", "version": 1, "status": "required", "completed": False}
    desk = Desk(browser, level="hsk1", current=1, foundation=first)
    page = desk.page
    assert page.locator(".crail .rl-task").count() == 0
    page.evaluate("() => { window.__did = 0; startFoundationFromMap = () => { __did++ } }")
    page.locator(".crail .foundation-entry button").click()
    assert page.evaluate("__did") == 1
    # Once passed, it is the first of the lessons.
    desk = Desk(browser, level="hsk1", current=1, foundation={**first, "status": "completed", "completed": True})
    page = desk.page
    assert page.locator("#s-course .foundation-entry").count() == 0
    page.evaluate("() => { window.__did = 0; startFoundationFromMap = () => { __did++ } }")
    page.locator(".cl-list").click()
    row = page.locator(".cl-all button").first
    assert "0 dan asoslar" in row.inner_text()
    row.click()
    assert page.evaluate("__did") == 1
    assert not desk.errors


@pytest.mark.parametrize("host", HOSTS)
def test_all_lessons_open_from_one_place(browser, host):
    desk = Desk(browser, host, lang="tj")
    page = desk.page
    page.locator(".cl-list").click()
    rows = page.locator(".cl-all button")
    assert rows.count() == 20 and page.locator(".cl-all h2").inner_text() == "Дарсҳо"
    assert page.locator(".cl-all [aria-current]").count() == 1
    desk.shot(f"{host}-lessons")
    rows.nth(6).click()
    page.wait_for_function("!document.querySelector('#sheet').classList.contains('on')")
    assert page.locator(".cl-of b").inner_text() == "Дарси 7"
    # A new map keeps the learner where they look; a new current part brings them to it.
    page.evaluate("renderCourse()")
    assert page.locator(".cl-of b").inner_text() == "Дарси 7"
    desk.passed()
    page.wait_for_function("document.querySelector('.cl-of b').textContent === 'Дарси 3'")
    assert "Қисми 5" in desk.card().inner_text()
    assert not desk.errors


def test_the_colour_grows_to_the_next_part_after_a_lesson(browser):
    desk = Desk(browser, motion="no-preference")
    at = "getComputedStyle(document.querySelector('.path:not([hidden]) .cl-paint')).getPropertyValue('--at')"
    before = float(desk.page.evaluate(at).strip("% "))
    desk.passed()
    desk.page.wait_for_function(f"parseFloat({at}) > {before} + 5")
    # The end of a part shows no second sheet over the same card.
    desk.page.evaluate("() => { window.__closed = 0; openNextPartSheet(22, false, () => { __closed++ }) }")
    desk.page.wait_for_function("__closed === 1")
    assert not desk.page.evaluate("document.querySelector('#sheet').classList.contains('on')")
    assert not desk.errors


@pytest.mark.parametrize("host", HOSTS)
def test_the_window_can_change_its_width(browser, host):
    desk = Desk(browser, host, size=(700, 900))
    page = desk.page
    assert desk.asked == []
    page.set_viewport_size({"width": 1200, "height": 800})
    page.locator(".cl-card").wait_for()
    # The stylesheets are asked for only now: wait for the rail.
    page.wait_for_function("() => { const b = document.querySelector('#nav').getBoundingClientRect(); return b.x === 0 && b.height === innerHeight }")
    page.set_viewport_size({"width": 700, "height": 900})
    page.wait_for_function("!document.querySelector('#s-course .cl')")
    assert page.locator("#s-course .path").count() == 20 and page.locator("#s-course .bubble").is_visible()
    assert page.locator("#nav").bounding_box()["y"] > 700
    assert not desk.errors


@pytest.mark.parametrize("host", HOSTS)
def test_without_the_module_the_map_stays_in_its_column(browser, host):
    desk = Desk(browser, host, asset=False)
    page = desk.page
    assert desk.asked
    assert page.locator("#s-course .cl").count() == 0
    assert page.locator("#s-course .cmain").bounding_box()["width"] <= 480
    assert page.locator("#s-course .crail").is_visible()
    page.locator("#s-course .node.current").click()
    page.locator("#sheet.on .scta").wait_for()
    assert not desk.errors


@pytest.mark.parametrize("host", HOSTS)
@pytest.mark.parametrize("theme", [None, "dark"])
def test_the_rail_serves_every_tab(browser, host, theme):
    desk = Desk(browser, host, theme=theme)
    page = desk.page
    for tab in ("mashq", "rating", "profile", "voice", "course"):
        page.locator(f'#nav button[data-s="{tab}"]').click()
        page.locator(f"#s-{tab}").wait_for()
        assert page.locator(f'#nav button[data-s="{tab}"]').get_attribute("aria-current") == "page"
        assert page.locator("#s-course").is_visible() == (tab == "course")
        if tab != "course":
            box = page.locator(f"#s-{tab}").bounding_box()
            assert (box["x"], box["width"]) == (104, 1336)  # the whole stage; its look: test_wide_screens_web.py
        assert page.evaluate("document.documentElement.scrollWidth") == 1440
    if theme:
        page.wait_for_function("getComputedStyle(document.querySelector('.path:not([hidden]) .cl-paint')).backgroundImage.includes('-night.svg')")
    desk.shot(f"{host}-{theme or 'day'}-back")
    assert not desk.errors


def test_an_open_lesson_hides_the_screen_behind_it(browser):
    desk = Desk(browser)
    page = desk.page
    page.evaluate("document.querySelector('#flow').classList.add('on')")
    page.wait_for_function("!document.querySelector('#hsk-launch-splash:not(.is-done)')")  # Telegram's one-second logo
    # Nothing of the course can be reached or seen beside the lesson.
    assert page.locator("#flow").bounding_box() == {"x": 0, "y": 0, "width": 1440, "height": 900}
    assert page.evaluate("[[2, 2], [52, 300], [1400, 880]].every(([x, y]) => document.elementFromPoint(x, y).closest('#flow'))")
