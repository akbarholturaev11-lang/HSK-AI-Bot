"""The strip with the clock goes on with the colour of an ending (owner, 2026-12-23).

On an installed iPhone app that strip is outside the page (see status_strip.py);
in Telegram it is the app's own header. Both stayed cream over a green, gold or
black ending. Here the colour given to the strip is compared with the first row
of pixels that is really painted under it, and in the PWA with what iOS takes:

- a lesson's ending, its second step, the streak day and the goal after it;
- while the ending is scrolled, and after it is closed;
- an ending that a practice page draws inside the course, and a black call over one;
- every other screen has no edge at all and leaves the strip as it is.

Chromium or WebKit (PWA_E2E_ENGINE).
"""
import base64
import time

import pytest

pytest.importorskip("playwright.sync_api")

from tests.e2e.status_strip import behind_the_clock, wait_clock, watch_the_clock  # noqa: E402
from tests.e2e.test_card_shell import START, cards, opened  # noqa: E402
from tests.e2e.test_pwa_practice_entry import READY, browser, close_contexts  # noqa: E402,F401
from tests.e2e.test_result_scenes import FINISH, ending, practice  # noqa: E402

PAPER = "#FDF9F0"
HEARD = "() => { const app = window.Telegram && Telegram.WebApp; if (app) app.setHeaderColor = colour => { window.HEADER = colour; }; }"
STRIP = """telegram => telegram ? window.HEADER || '' : document.querySelector('meta[name=theme-color]').content"""

ROW = """async data => {
  const image = new Image(); image.src = 'data:image/png;base64,' + data; await image.decode();
  const c = document.createElement('canvas'); c.width = image.width; c.height = 1;
  const g = c.getContext('2d'); g.drawImage(image, 0, 0);
  const row = g.getImageData(0, 0, c.width, 1).data, seen = [];
  for (let x = 4; x < c.width - 4; x += 6) seen.push([row[x * 4], row[x * 4 + 1], row[x * 4 + 2]]);
  return seen;
}"""


def parts(colour):
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]


def painted(page):
    """The colour of the first row of pixels, beside the rays of the scene."""
    shot = page.screenshot(clip={"x": 0, "y": 0, "width": page.viewport_size["width"], "height": 2})
    return page.evaluate(ROW, base64.b64encode(shot).decode())


def one_colour(page, host="pwa", wait=6):
    """Waits for the entrance to end; returns the strip's colour, which the page goes on with."""
    watch_the_clock(page)
    until = time.monotonic() + wait
    while True:
        strip = page.evaluate(STRIP, host == "telegram")
        seen = painted(page)
        clock = behind_the_clock(page)
        if strip and min(max(abs(a - b) for a, b in zip(parts(strip), dot)) for dot in seen) <= 3 and clock == strip.upper():
            wait_clock(page, strip.upper())
            return strip.upper()
        assert time.monotonic() < until, f"strip {strip}, iOS {clock}, painted {seen[:4]}"
        page.wait_for_timeout(60)


@pytest.mark.parametrize("host", ["pwa", "telegram"])
def test_the_strip_goes_on_with_every_step_of_an_ending(browser, host):
    _, page = ending(browser, host)
    page.evaluate(HEARD)
    streak = {"prev": 3, "now": 4, "extended": True, "reset": False}
    colours = []
    for correct in (12, 4):  # celebrated, encouraged
        page.evaluate(FINISH, dict(correct=correct, graded=12, seconds=400, xp=35, streak=streak))
        page.locator("#levelup.on .rs-sn svg.hsk-panda-scene").wait_for()
        colours.append(one_colour(page, host))
        assert colours[-1] != PAPER
        # Half of the scene is scrolled away: the strip follows its gradient.
        page.locator("#lu-stage").evaluate("e => { e.lastElementChild.style.minHeight = '1600px'; }")
        page.locator("#lu-stage").evaluate("e => { e.scrollTop = e.querySelector('.rs-top').offsetHeight / 2; }")
        page.wait_for_function("([was, telegram]) => (%s)(telegram).toUpperCase() !== was" % STRIP, arg=[colours[-1], host == "telegram"])
        one_colour(page, host)
        page.locator("#lu-cta").click()
        page.wait_for_function("!document.querySelector('.rs-top')")
        one_colour(page, host)  # the streak day
        page.evaluate("document.querySelector('#levelup').classList.remove('on')")
        page.wait_for_function("(telegram) => (%s)(telegram).toUpperCase() === '%s'" % (STRIP, PAPER), arg=host == "telegram")
        wait_clock(page, PAPER)
        page.wait_for_function("!document.querySelector('.strip-edge')")
    assert page.failures == []


@pytest.mark.parametrize("kind, finish", [
    ("recognition", "qi = quiz.length; score = quiz.length; render()"), ("pronunciation", "okCount = 1; finish()")])
def test_the_ending_of_a_practice_page_colours_the_strip_of_the_course(browser, kind, finish):
    page, frame = practice(browser, kind)
    assert page.evaluate(STRIP, False) == PAPER
    frame.evaluate(finish)
    frame.wait_for_selector(".rs-page .rs-sn svg.hsk-panda-scene")
    assert one_colour(page) != PAPER
    frame.locator(".rs-foot .rs-ghost").click()  # once more: a drill is on paper again
    page.wait_for_function("(%s)(false) === '%s'" % (STRIP, PAPER))
    wait_clock(page, PAPER)  # the drill fills the screen, so iOS would keep the colour of the ending
    page.wait_for_function("!document.querySelector('.strip-edge')")
    frame.wait_for_function("!HskPwaPracticeBoot.backCloses()", timeout=9000)
    frame.evaluate(finish)
    frame.wait_for_selector(".rs-page")
    page.wait_for_function("(%s)(false) !== '%s'" % (STRIP, PAPER))
    page.evaluate("NavBack.goBack()")
    page.wait_for_function("!document.querySelector('#pwa-practice-layer iframe')")
    page.wait_for_function("(%s)(false) === '%s'" % (STRIP, PAPER))
    wait_clock(page, PAPER)
    assert page.failures == []


def test_a_black_voice_call_over_an_ending_keeps_its_own_colour(browser):
    _, page = ending(browser, "pwa")
    page.route("**/practice/voice?*", lambda route: route.fulfill(
        content_type="text/html", body="<script>onload = () => parent.RESOURCE.revealPracticeFrame(window)</script>"))
    page.evaluate(FINISH, dict(correct=12, graded=12, seconds=400, xp=35))
    page.locator("#levelup.on .rs-sn svg.hsk-panda-scene").wait_for()
    assert one_colour(page) != PAPER
    page.evaluate("RESOURCE.openVoice()")
    page.wait_for_function("document.documentElement.classList.contains('pwa-practice-voice')")
    page.evaluate("document.querySelector('#levelup').classList.remove('on')")  # the ending goes behind the call
    page.wait_for_timeout(150)
    assert page.evaluate(STRIP, False) == behind_the_clock(page) == "#000000"
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(0, 0, 0)"
    page.evaluate("RESOURCE.closePracticeFrame(document.querySelector('#pwa-practice-layer iframe').contentWindow)")
    assert page.evaluate(STRIP, False) == PAPER
    wait_clock(page, PAPER)
    assert page.failures == []


@pytest.mark.parametrize("host", ["pwa", "telegram"])
def test_no_other_screen_is_touched(browser, host):
    """The owner asked whether this could spoil the top of another screen (2026-12-23)."""
    _, page = opened(browser, host)
    watch_the_clock(page)
    page.evaluate("""() => { window.EDGES = 0; new MutationObserver(() => { EDGES += document.querySelectorAll('.strip-edge').length })
      .observe(document.body, {childList: true, subtree: true}); }""")
    for tab in ("mashq", "voice", "rating", "profile", "course"):
        page.evaluate("tab => App.show(tab)", tab)
        page.wait_for_timeout(120)
    page.evaluate("App.openSettings()")
    page.wait_for_timeout(120)
    page.evaluate("App.closeSheet()")
    page.evaluate(START, cards("meaning_guess", 1)[:1])
    page.wait_for_timeout(120)
    page.evaluate("document.querySelector('#flow').classList.remove('on')")
    page.evaluate("RESOURCE.openPractice('/course_v3_recognition.html?lang=' + LANG + '&level=hsk1')")
    page.wait_for_function("""ready => { const frame = document.querySelector('#pwa-practice-layer iframe');
      try { return frame && frame.contentWindow.eval(ready) } catch (e) { return false } }""", arg=READY["recognition"])
    page.wait_for_timeout(120)
    page.evaluate("RESOURCE.closePracticeFrame(document.querySelector('#pwa-practice-layer iframe').contentWindow)")
    page.wait_for_timeout(120)
    assert page.evaluate("[EDGES, CLOCK.colour]") == [0, PAPER]
    assert page.failures == []
