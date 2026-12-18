"""Chromium/WebKit: old response-injected skeleton must not duplicate main's native first paint.

This tests the actual unified course HTML with API requests stalled. Backend
cookie/session acceptance and data validation are tested separately.
"""
import os
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
HTML = Path("app/static/course-v3.html").read_text(encoding="utf-8")
ORIGIN = "https://hsk.test"


@pytest.mark.parametrize("pwa", [True, False])
def test_single_shell_before_any_api_on_both_hosts(pwa):
    engine = os.environ.get("PWA_E2E_ENGINE", "chromium")
    with pw.sync_playwright() as playwright:
        browser = getattr(playwright, engine).launch()
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            target = ORIGIN + ("/iphone-pwa/course" if pwa else "/course-v3.html")
            page.route("**/*", lambda route: route.fulfill(
                body="", content_type=(
                    "text/css" if route.request.url.split("?")[0].endswith(".css")
                    else "application/javascript"
                ),
            ))
            page.route("**/api/**", lambda route: None)
            page.route(target, lambda route: route.fulfill(
                body=HTML, content_type="text/html; charset=utf-8",
            ))
            if not pwa:
                # A signed Mini App launch (the course map request stays held).
                page.add_init_script(
                    "window.Telegram={WebApp:{initData:'query_id=shell',initDataUnsafe:{},"
                    "ready(){},expand(){},close(){},setHeaderColor(){},setBackgroundColor(){},"
                    "HapticFeedback:{impactOccurred(){}},BackButton:{show(){},hide(){},onClick(){}}}};")
            page.goto(target, wait_until="domcontentloaded")
            assert page.locator(".hsk-pwa-boot-shell").count() == 0
            # NXT-019: both hosts paint the same shells; the Mini App plays its
            # one-second launch logo over them (owner, 2026-12-16).
            assert page.locator("#s-course .pwa-initial-shell").count() == 1
            assert page.locator("#s-course > .loading").is_hidden()
            assert page.locator("#s-course .pwa-initial-shell").is_visible()
            assert page.locator("#hsk-launch-splash").is_visible() == (not pwa)
            assert page.locator("#nav button").count() == 5
            assert page.locator("#s-profile .pwa-initial-shell").count() == 1
            assert page.locator("#s-rating .pwa-initial-shell").count() == 1
            # Every existing primary PWA tab uses its own final-layout slots.
            assert page.locator("#s-mashq .pwa-practice-row").count() == 6
            assert page.locator("#s-mashq .mashq-group").count() == 2
            assert page.locator("#s-voice .pwa-voice-shell .voicebox").count() == 1
            assert page.locator("#s-profile .pwa-profile-shell .phero").count() == 1
            # 2026-12-07: the promo slot sits under the hero, where a non-paid learner's carousel paints
            # (owner: carousel first unless Pro); the accuracy rings are gone.
            assert page.locator("#s-profile .pwa-profile-shell .phero + .pwa-profile-promo-slot").count() == 1
            assert page.locator("#s-profile .pwa-profile-shell .pwa-profile-promo-slot").count() == 1
            assert page.locator("#s-profile .pwa-profile-shell .accuracy-ring").count() == 0
            assert page.locator("#s-rating .pwa-rating-shell .rating-podium-item").count() == 3
            assert page.locator("#s-rating .pwa-rating-shell .rating-podium-meta").count() == 1
            assert page.locator("#s-rating .pwa-rating-shell .rating-podium-queue").count() == 1
            assert page.locator("#s-rating .pwa-rating-shell .pwa-rating-row").count() == 5
            for tab in ("mashq", "voice", "rating", "profile"):
                assert page.locator(f"#s-{tab} .pwa-initial-shell[aria-busy='true']").count() == 1
            assert "Pro" not in page.locator("#s-course").inner_text()
            # The course shell is the real screen's shape, not a logo card.
            assert page.locator("#s-course .pwa-first-logo").count() == 0
            assert page.locator("#s-course .pcs-chip").count() == 2
            assert page.locator("#s-course .pcs-node").count() == 6
            if not pwa:
                # The logo never waits for the course map: the shell does.
                page.locator("#hsk-launch-splash").wait_for(state="detached", timeout=2500)
                assert page.locator("#s-course .pwa-initial-shell").is_visible()
        finally:
            browser.close()


def test_unified_first_paint_preserves_server_auth_transport_boundaries():
    source = Path("app/api/pwa_auth.py").read_text(encoding="utf-8")
    assert "_add_pwa_course_initial_shell" not in source
    assert "_PWA_COURSE_SKELETON_OLD" not in source
    assert "def _pwa_inline_html" in source
    assert 'X-HSK-PWA-User-ID' in source
    assert "PWA_PREBOOT_TAB=s;" in HTML
    assert "function boundedSectionRequest(" in HTML
    # 2026-12-07: no Profile region waits on the profile detail read any more (accuracy rings removed);
    # the read only re-renders Profile when the paid state it reports differs.
    assert 'function updateProfileAfterDetail(){if(SCREEN==="profile"&&profileAccess().paid!==PROFILE_RENDERED_PAID)' in HTML


# Task 2.9 (design decision 13): the real PWA document, whose four character
# scripts left <head>. Every frame from the first paint until the course is
# ready shows the shell, and no app code runs before those scripts arrive.
FRAMES = """(() => {
  window.__frames = [];
  const shown = el => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
  (function tick() {
    const ready = !!document.querySelector('#s-course .node[data-lesson-order]');
    window.__frames.push({t: performance.now(), body: !!document.body, ready,
      shell: shown(document.querySelector('#s-course .pwa-initial-shell')),
      dots: shown(document.querySelector('#s-course > .loading'))});
    if (!ready) {
      // Observe every initial frame through FCP; a throttled sample must not
      // misclassify the synchronous pre-body init sample as the first paint.
      if (window.__shellObserverDelay && performance.getEntriesByName('first-contentful-paint').length)
        setTimeout(() => requestAnimationFrame(tick), window.__shellObserverDelay);
      else requestAnimationFrame(tick);
    }
  })();
})();"""
FCP = "(performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime ?? null"


def held_launch(hold):
    from tests.e2e.test_pwa_learning_parity import ORIGIN as PWA_ORIGIN, LearningPage

    class HeldLaunch(LearningPage):
        def __init__(self):
            super().__init__()
            self.held = []

        def serve(self, route):
            path = route.request.url.split("?", 1)[0].split(PWA_ORIGIN, 1)[-1]
            if (hold == "map" and path == "/api/v3/pwa/map") or (
                    hold == "characters" and path.startswith("/assets/characters/") and path.endswith(".js")):
                self.held.append(route)
            else:
                super().serve(route)

        def release(self):
            held, self.held = self.held, []
            for route in held:
                LearningPage.serve(self, route)

    return HeldLaunch(), PWA_ORIGIN + "/iphone-pwa/course?lang=uz&onboarded=1"


def until(page, ready, timeout_ms=10000):
    for _ in range(timeout_ms // 50):
        if ready():
            return True
        page.wait_for_timeout(50)
    return bool(ready())


def launch(playwright, hold, *init_scripts, observer_delay=0):
    fixture, url = held_launch(hold)
    browser = getattr(playwright, os.environ.get("PWA_E2E_ENGINE", "chromium")).launch()
    page = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True).new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script(f"window.__shellObserverDelay = {int(observer_delay)}")
    for script in (FRAMES,) + init_scripts:
        page.add_init_script(script)
    page.route("**/*", fixture.serve)
    page.goto(url, wait_until="commit")
    return browser, page, fixture, errors


@pytest.mark.parametrize("observer_delay", [0, 120])
def test_a_held_map_shows_the_shell_from_the_first_paint_until_the_course_is_ready(observer_delay):
    with pw.sync_playwright() as playwright:
        browser, page, fixture, errors = launch(playwright, "map", observer_delay=observer_delay)
        try:
            assert until(page, lambda: fixture.held), "the course map request never started"
            page.wait_for_timeout(800)
            # Wall time is not a frame count on a busy WebKit runner. Keep
            # the request held until the original ten painted-frame samples
            # really exist; retain the >=10 and every-frame shell assertions.
            page.wait_for_function("""() => {
              const paint = performance.getEntriesByName('first-contentful-paint')[0];
              if (!paint) return false;
              const frames = window.__frames || [];
              let first = -1;
              frames.forEach((frame, i) => { if (frame.t <= paint.startTime) first = i; });
              return first >= 0 && frames.slice(first).filter(frame => !frame.ready).length >= 10;
            }""", timeout=15000)
            fixture.release()
            page.locator("#s-course .node[data-lesson-order]").first.wait_for(state="attached")
            fcp = page.evaluate(FCP)
            frames = page.evaluate("window.__frames")
            assert fcp is not None
            # A frame's rAF runs just before its paint, so the first painted
            # frame is the last one that starts before the paint time.
            first = max(i for i, frame in enumerate(frames) if frame["t"] <= fcp)
            painted = [frame for frame in frames[first:] if not frame["ready"]]
            assert len(painted) >= 10, "the held map kept the shell on screen"
            assert all(frame["body"] and frame["shell"] and not frame["dots"] for frame in painted), painted
            assert page.evaluate("typeof HSKLessonPresentation.beginLessonEntry") == "function"
            assert not errors
        finally:
            browser.close()


def test_slow_character_scripts_hold_no_first_paint_and_no_app_code_runs_before_them():
    with pw.sync_playwright() as playwright:
        browser, page, fixture, errors = launch(playwright, "characters")
        try:
            assert until(page, lambda: len(fixture.held) == 4)
            # The shell paints while all four are still on their way...
            assert until(page, lambda: page.evaluate(FCP) is not None), "first paint waited for them"
            assert page.locator("#s-course .pwa-initial-shell").is_visible()
            page.wait_for_timeout(800)
            # ...and the app code after them has not run.
            assert page.evaluate("typeof window.App") == "undefined"
            assert page.locator("#s-course .node[data-lesson-order]").count() == 0
            fixture.release()
            page.locator("#s-course .node[data-lesson-order]").first.wait_for(state="attached")
            assert page.evaluate("typeof window.App") == "object"
            assert page.evaluate("""[typeof HSKCharacters.render, typeof HSKCharacterMotion.play,
                typeof HSKStudyPreparing.render, typeof HSKLessonPresentation.beginLessonEntry]""") == ["function"] * 4
            assert not errors
        finally:
            browser.close()


def icon_builder():
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_pwa_icon_subset", "scripts/build_pwa_icon_subset.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


ICON_FACES = """() => { const out = []; document.fonts.forEach(f => out.push([f.family.replace(/"/g, ''), f.status]));
  return out; }"""
DRAW_ICONS = """async names => {
  const box = document.createElement('div');
  box.id = 'icon-probe';
  box.style.cssText = 'position:fixed;left:0;top:0;font-size:20px;line-height:1;white-space:nowrap';
  box.innerHTML = names.map(n => '<i class="ti ti-' + n + '"></i>').join('');
  document.body.appendChild(box);
  await document.fonts.ready;
  await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
  return [...box.children].map(i => Math.round(i.getBoundingClientRect().width * 10) / 10);
}"""


def test_every_learner_icon_draws_from_the_app_subset_and_a_missing_one_falls_back():
    # Task 2.14: no request to cdnjs for any icon the learner pages use; an
    # icon outside the subset still asks for the full cdnjs font.
    builder = icon_builder()
    rules = dict(builder.RULE.findall(builder.OUT_CSS.read_text(encoding="utf-8")))
    classes, quoted = builder.used_icons(set(rules))
    used = sorted(set(classes) | quoted)
    assert len(classes) >= 70 and "abacus" not in used
    assert "transform" not in quoted  # An SVG attribute, not a learner icon.
    with pw.sync_playwright() as playwright:
        browser, page, fixture, errors = launch(playwright, None)
        cdn = []
        page.on("request", lambda req: "cdnjs.cloudflare.com" in req.url and cdn.append(req.url))
        try:
            page.locator("#s-course .node[data-lesson-order]").first.wait_for(state="attached")
            widths = page.evaluate(DRAW_ICONS, used)
            assert ["tabler-icons-pwa", "loaded"] in page.evaluate(ICON_FACES)
            # Every Tabler glyph is 1 em wide: each icon is drawn by the font.
            assert set(widths) == {20.0}, [(icon, width) for icon, width in zip(used, widths) if width != 20.0]
            page.wait_for_timeout(300)
            assert cdn == [], cdn
            page.evaluate(DRAW_ICONS, ["abacus"])
            assert until(page, lambda: any(url.endswith("/fonts/tabler-icons.woff2?v3.30.0") for url in cdn), 5000), cdn
            assert not errors
        finally:
            browser.close()


# Task 2.15: the worker's warm-up (and its registration) waits for the first
# launch: 3 s after load as before, the course ready and its icons drawn. The
# e2e origin is plain http, so the probe stands in for the worker API and
# records the moment the course asks to register the worker.
WARM_PROBE = """(() => {
  window.__warm = null; window.__loadAt = null;
  addEventListener('load', () => { window.__loadAt = performance.now(); }, {once: true});
  Object.defineProperty(window, 'isSecureContext', {get: () => true, configurable: true});
  const never = new Promise(() => {});
  const worker = {controller: null, ready: never, getRegistration: () => Promise.resolve(undefined),
    register() {
      let icons = false;
      try { document.fonts.forEach(f => { if (/tabler/i.test(f.family) && f.status === 'loaded') icons = true; }); } catch (e) {}
      window.__warm = {t: performance.now(), icons,
        ready: !!document.querySelector('#s-course .node[data-lesson-order]')};
      return never;
    }};
  Object.defineProperty(Navigator.prototype, 'serviceWorker', {get: () => worker, configurable: true});
})();"""


def warm_launch(playwright, hold):
    browser, page, fixture, errors = launch(playwright, hold, WARM_PROBE)
    assert until(page, lambda: page.evaluate("window.__loadAt") is not None, 15000), "no load event"
    return browser, page, fixture, errors


def test_the_warm_up_waits_for_a_held_map_and_the_icons():
    with pw.sync_playwright() as playwright:
        browser, page, fixture, errors = warm_launch(playwright, "map")
        try:
            load = page.evaluate("window.__loadAt")
            # Today's rule alone would start it 3 s after load.
            page.wait_for_timeout(max(0, int(load + 4500 - page.evaluate("performance.now()"))))
            assert page.evaluate("window.__warm") is None, "the warm-up started before the course was ready"
            fixture.release()
            page.locator("#s-course .node[data-lesson-order]").first.wait_for(state="attached")
            assert until(page, lambda: page.evaluate("window.__warm") is not None, 8000)
            warm = page.evaluate("window.__warm")
            assert warm["ready"] and warm["icons"], warm
            assert not errors
        finally:
            browser.close()


def test_the_warm_up_keeps_its_3_s_after_load_on_a_quick_launch():
    with pw.sync_playwright() as playwright:
        browser, page, fixture, errors = warm_launch(playwright, None)
        try:
            assert until(page, lambda: page.evaluate("window.__warm") is not None, 12000)
            warm, load = page.evaluate("window.__warm"), page.evaluate("window.__loadAt")
            assert warm["ready"] and warm["icons"], warm
            assert warm["t"] >= load + 3000, (warm, load)
            assert not errors
        finally:
            browser.close()


def test_a_launch_that_never_gets_ready_still_warms_30_s_after_load():
    with pw.sync_playwright() as playwright:
        browser, page, fixture, errors = warm_launch(playwright, "map")
        try:
            load = page.evaluate("window.__loadAt")
            page.wait_for_timeout(max(0, int(load + 8000 - page.evaluate("performance.now()"))))
            assert page.evaluate("window.__warm") is None
            assert until(page, lambda: page.evaluate("window.__warm") is not None, 26000)
            warm = page.evaluate("window.__warm")
            assert not warm["ready"] and warm["t"] >= load + 30000, (warm, load)
        finally:
            browser.close()
