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
def test_single_shell_before_any_api_and_telegram_remains_unchanged(pwa):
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
            page.goto(target, wait_until="domcontentloaded")
            assert page.locator(".hsk-pwa-boot-shell").count() == 0
            assert page.locator("#s-course .pwa-initial-shell").count() == (1 if pwa else 0)
            if pwa:
                assert page.locator("#s-course .pwa-initial-shell").is_visible()
                assert page.locator("#hsk-launch-splash").is_hidden()
                assert page.locator("#nav button").count() == 5
                assert page.locator("#s-profile .pwa-initial-shell").count() == 1
                assert page.locator("#s-rating .pwa-initial-shell").count() == 1
                # Every existing primary PWA tab uses its own final-layout slots.
                assert page.locator("#s-mashq .pwa-practice-row").count() == 6
                assert page.locator("#s-mashq .mashq-group").count() == 2
                assert page.locator("#s-voice .pwa-voice-shell .voicebox").count() == 1
                assert page.locator("#s-profile .pwa-profile-shell .phero").count() == 1
                assert page.locator("#s-profile .pwa-profile-shell .accuracy-ring").count() == 2
                assert page.locator("#s-rating .pwa-rating-shell .rating-podium-item").count() == 3
                assert page.locator("#s-rating .pwa-rating-shell .rating-podium-meta").count() == 1
                assert page.locator("#s-rating .pwa-rating-shell .rating-podium-queue").count() == 1
                assert page.locator("#s-rating .pwa-rating-shell .pwa-rating-row").count() == 5
                for tab in ("mashq", "voice", "rating", "profile"):
                    assert page.locator(f"#s-{tab} .pwa-initial-shell[aria-busy='true']").count() == 1
                assert "Pro" not in page.locator("#s-course").inner_text()
                logo = page.locator("#s-course .pwa-first-logo")
                assert logo.get_attribute("loading") == "eager"
                assert logo.get_attribute("fetchpriority") == "high"
            else:
                assert page.locator("#s-course .pwa-initial-shell").is_hidden()
                assert page.locator("#hsk-launch-splash").is_visible()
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
    assert 'if(PWA_COURSE_HOST&&!PROFILE_DETAIL&&!PROFILE_DETAIL_FAILED)' in HTML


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
    if (!ready) requestAnimationFrame(tick);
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


def launch(playwright, hold):
    fixture, url = held_launch(hold)
    browser = getattr(playwright, os.environ.get("PWA_E2E_ENGINE", "chromium")).launch()
    page = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True).new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script(FRAMES)
    page.route("**/*", fixture.serve)
    page.goto(url, wait_until="commit")
    return browser, page, fixture, errors


def test_a_held_map_shows_the_shell_from_the_first_paint_until_the_course_is_ready():
    with pw.sync_playwright() as playwright:
        browser, page, fixture, errors = launch(playwright, "map")
        try:
            assert until(page, lambda: fixture.held), "the course map request never started"
            page.wait_for_timeout(800)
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
    with pw.sync_playwright() as playwright:
        browser, page, fixture, errors = launch(playwright, None)
        cdn = []
        page.on("request", lambda req: "cdnjs.cloudflare.com" in req.url and cdn.append(req.url))
        try:
            page.locator("#s-course .node[data-lesson-order]").first.wait_for(state="attached")
            widths = page.evaluate(DRAW_ICONS, used)
            assert ["tabler-icons-pwa", "loaded"] in page.evaluate(ICON_FACES)
            # Every Tabler glyph is 1 em wide: each icon is drawn by the font.
            assert set(widths) == {20.0}, dict(zip(used, widths))
            page.wait_for_timeout(300)
            assert cdn == [], cdn
            page.evaluate(DRAW_ICONS, ["abacus"])
            assert until(page, lambda: any(url.endswith("/fonts/tabler-icons.woff2?v3.30.0") for url in cdn), 5000), cdn
            assert not errors
        finally:
            browser.close()
