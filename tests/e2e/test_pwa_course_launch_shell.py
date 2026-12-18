"""Chromium/WebKit: the PWA course launch skeleton is the real course screen.

Owner decision (2026-11-30): the first paint shows the course screen's own
parts (header with level, two chips and the goal ring, today's plan card, the
foundation card, the lesson bar and the path) where the real ones land, and
the swap to the real screen does not jump. The HSK 1 screen with a plan is the
shape the skeleton draws; it shows no learner values.
"""
import os

import pytest

from tests.e2e.test_pwa_initial_shell import launch, until
from tests.pwa_layout_geometry import assert_reserved_layout, capture_geometry

pw = pytest.importorskip("playwright.sync_api")

TASKS = [
    {"type": "continue_lesson", "ref": "hsk1:13", "done": True, "access": "open", "available": True},
    {"type": "mistake_review", "done": False, "access": "open", "available": True},
    {"type": "skill_drill", "skill": "characters", "done": False, "access": "ad", "available": True},
]
TODAY = {"goal_xp": 40, "done_xp": 25, "streak": 4, "total": 3, "done": 1, "complete": False,
         "tasks": TASKS, "level": "hsk1", "local_day": "2026-11-30"}

SKELETON = {
    "chip1": "#s-course .pcs-head .pcs-chip:nth-of-type(1)",
    "chip2": "#s-course .pcs-head .pcs-chip:nth-of-type(2)",
    "ring": "#s-course .pcs-head .pcs-ring",
    "plan": "#s-course .pcs-plan-c",
    "plan_step1": "#s-course .pcs-tstep:nth-child(1) .pcs-tnode",
    "plan_step2": "#s-course .pcs-tstep:nth-child(2) .pcs-tnode",
    "plan_step3": "#s-course .pcs-tstep:nth-child(3) .pcs-tnode",
    "plan_go": "#s-course .pcs-tgo",
    "foundation": "#s-course .pcs-found",
    "foundation_button": "#s-course .pcs-fb",
    "unit": "#s-course .pcs-uban",
    "node1": "#s-course .pcs-prow:nth-of-type(1) .pcs-node",
    "node2": "#s-course .pcs-prow:nth-of-type(2) .pcs-node",
    "node3": "#s-course .pcs-prow:nth-of-type(3) .pcs-node",
}
# The plan path's first child is its connecting line, so its steps start at 2.
READY = {
    "chip1": "#s-course .htop .chip:nth-of-type(1)",
    "chip2": "#s-course .htop .chip:nth-of-type(2)",
    "ring": "#s-course .htop .goalring",
    "plan": "#s-course .tplan-c",
    "plan_step1": "#s-course .tpath > .tstep:nth-child(2) .tnode",
    "plan_step2": "#s-course .tpath > .tstep:nth-child(3) .tnode",
    "plan_step3": "#s-course .tpath > .tstep:nth-child(4) .tnode",
    "plan_go": "#s-course .tgo",
    "foundation": "#s-course .foundation-entry",
    "foundation_button": "#s-course .foundation-entry > button",
    "unit": "#s-course .uban",
    "node1": "#s-course .path > .prow:nth-of-type(1) .node",
    "node2": "#s-course .path > .prow:nth-of-type(2) .node",
    "node3": "#s-course .path > .prow:nth-of-type(3) .node",
}


def _with_plan(fixture):
    fixture.data["today"] = dict(TODAY)
    return fixture


@pytest.mark.parametrize("width", [320, 390, 430])
def test_the_launch_skeleton_has_the_real_course_screen_parts_in_their_places(width):
    from tests.e2e import test_pwa_initial_shell as shell

    original = shell.held_launch
    shell.held_launch = lambda hold: (lambda pair: (_with_plan(pair[0]), pair[1]))(original(hold))
    with pw.sync_playwright() as playwright:
        try:
            browser, page, fixture, errors = launch(playwright, "map")
        finally:
            shell.held_launch = original
        try:
            page.set_viewport_size({"width": width, "height": 844})
            assert until(page, lambda: fixture.held), "the course map request never started"
            page.locator("#s-course .pwa-initial-shell .pcs-node").first.wait_for(state="visible")
            loading = capture_geometry(page, SKELETON)
            level_loading = capture_geometry(page, {"level": "#s-course .pcs-level"})["level"]
            fixture.release()
            page.locator("#s-course .tplan-c").wait_for(state="visible")
            page.locator("#s-course .node[data-lesson-order]").first.wait_for(state="attached")
            page.wait_for_timeout(400)
            page.evaluate("scrollTo(0, 0)")
            page.wait_for_timeout(100)
            ready = capture_geometry(page, READY)
            level_ready = capture_geometry(page, {"level": "#s-course .htop h1"})["level"]
            assert_reserved_layout(loading, ready)
            # The level is a text label: its ink sits where the label's text does.
            assert abs(level_loading["x"] - level_ready["x"]) <= 8
            assert abs(level_loading["width"] - level_ready["width"]) <= 16
            assert abs((level_loading["y"] + level_loading["height"] / 2)
                       - (level_ready["y"] + level_ready["height"] / 2)) <= 8
            assert not errors
        finally:
            browser.close()


# Per animation frame: scroll position, whether the skeleton is still there,
# where the current lesson sits, and how many path lines are drawn.
FRAME_PROBE = """(() => { window.__launch = []; const tick = () => {
  const current = document.querySelector('#s-course .node.current');
  window.__launch.push({t: performance.now(), y: scrollY,
    shell: !!document.querySelector('#s-course > .pwa-initial-shell'),
    current: current ? Math.round(current.getBoundingClientRect().top) : null,
    trails: document.querySelectorAll('#s-course svg.trail').length,
    settle: !!document.querySelector('#s-course > .pwa-course-settle')});
  if (window.__launch.length < 400) requestAnimationFrame(tick); };
  requestAnimationFrame(tick); })();"""


def _mid_course(fixture):
    # The learner is on lesson 14, well below the first screen.
    order = 0
    for unit in fixture.data["units"]:
        first = order + 1
        for lesson in unit["lessons"]:
            order += 1
            lesson["status"] = "done" if order < 14 else ("current" if order == 14 else "locked")
        if first <= 14:
            unit["status"] = "unlocked"
    return fixture


@pytest.mark.parametrize("reduced", [False, True])
def test_the_real_course_replaces_the_skeleton_without_a_jump(reduced):
    from tests.e2e import test_pwa_initial_shell as shell

    original = shell.held_launch
    shell.held_launch = lambda hold: (lambda pair: (_mid_course(pair[0]), pair[1]))(original(hold))
    with pw.sync_playwright() as playwright:
        try:
            browser, page, fixture, errors = launch(playwright, "map", FRAME_PROBE)
        finally:
            shell.held_launch = original
        try:
            if reduced:
                page.emulate_media(reduced_motion="reduce")
            assert until(page, lambda: fixture.held), "the course map request never started"
            page.wait_for_timeout(500)
            fixture.release()
            page.locator("#s-course .node.current").first.wait_for(state="attached")
            page.wait_for_timeout(900)
            frames = page.evaluate("window.__launch")
            real = [frame for frame in frames if not frame["shell"]]
            assert real, "the course never replaced the skeleton"
            first, last = real[0], real[-1]
            # The first frame of the real screen already shows the current
            # lesson where it stays, with the path lines drawn.
            assert last["y"] > 300, "the current lesson is below the first screen"
            assert abs(first["y"] - last["y"]) <= 2, (first, last)
            assert abs(first["current"] - last["current"]) <= 8, (first, last)
            assert first["trails"] > 0, first
            # The swap fades in briefly, then the screen keeps no fade class.
            assert first["settle"]
            assert not last["settle"]
            animation = page.evaluate("""() => { const el = document.createElement('div');
              el.className = 'pwa-course-settle'; document.querySelector('#s-course').appendChild(el);
              const name = getComputedStyle(el).animationName; el.remove(); return name; }""")
            assert animation == ("none" if reduced else "hsk-pwa-rating-settle")
            assert not errors
        finally:
            browser.close()


# NXT-019 (package 2): the Telegram Mini App shows the same launch skeleton
# under its one-second logo, and the real course replaces it in place there too.
@pytest.mark.parametrize("width", [320, 390, 430])
def test_telegram_launch_skeleton_has_the_real_course_parts_in_their_places(width):
    from urllib.parse import urlsplit
    from tests.e2e.test_pwa_layer_cover import TelegramLayerPage
    from tests.e2e.test_pwa_learning_parity import ORIGIN

    class HeldTelegramLaunch(TelegramLayerPage):
        def __init__(self):
            super().__init__()
            self.map_held = []
            self.hold_map = True

        def serve(self, route):
            if self.hold_map and urlsplit(route.request.url).path == "/api/v3/map":
                self.map_held.append(route)
            else:
                super().serve(route)

        def release_map(self):
            self.hold_map = False
            held, self.map_held = self.map_held, []
            for route in held:
                TelegramLayerPage.serve(self, route)

    fixture = _with_plan(HeldTelegramLaunch())
    with pw.sync_playwright() as playwright:
        browser = getattr(playwright, os.environ.get("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = browser.new_context(viewport={"width": width, "height": 844}, is_mobile=True).new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/*", fixture.serve)
            page.goto(ORIGIN + "/course-v3.html?lang=uz&onboarded=1", wait_until="commit")
            assert until(page, lambda: fixture.map_held), "the course map request never started"
            page.locator("#s-course .pwa-initial-shell .pcs-node").first.wait_for(state="visible")
            # The logo closes on its own while the map is still held; the shell stays.
            page.locator("#hsk-launch-splash").wait_for(state="detached", timeout=2500)
            assert page.locator("#s-course .pwa-initial-shell").is_visible()
            loading = capture_geometry(page, SKELETON)
            level_loading = capture_geometry(page, {"level": "#s-course .pcs-level"})["level"]
            fixture.release_map()
            page.locator("#s-course .tplan-c").wait_for(state="visible")
            page.locator("#s-course .node[data-lesson-order]").first.wait_for(state="attached")
            page.wait_for_timeout(400)
            page.evaluate("scrollTo(0, 0)")
            page.wait_for_timeout(100)
            ready = capture_geometry(page, READY)
            level_ready = capture_geometry(page, {"level": "#s-course .htop h1"})["level"]
            assert_reserved_layout(loading, ready)
            assert abs(level_loading["x"] - level_ready["x"]) <= 8
            assert abs((level_loading["y"] + level_loading["height"] / 2)
                       - (level_ready["y"] + level_ready["height"] / 2)) <= 8
            assert not errors
        finally:
            browser.close()
