"""«Yangi» beside a new entry: out, a moment, back in; twice in all and never again (owner, 2026-12-23)."""
import pytest

from tests.e2e import test_course_quests_web as quests
from tests.e2e.test_course_quests_web import browser  # noqa: F401

COUNTS = "JSON.parse(Object.entries(localStorage).filter(([key]) => key.startsWith('hsk_new_label_v1:')).map(([, v]) => v)[0] || '{}')"
OUT = "[...document.querySelectorAll('.nw.on')].filter(e => e.getClientRects().length).map(e => e.dataset.nw)"


def told(page, key):
    """Waits for the word to come out and to go back in."""
    page.wait_for_function(f"key => {OUT}.includes(key)", arg=key, timeout=9000)
    before = page.evaluate(COUNTS).get(key, 0)
    page.wait_for_function(f"key => ({COUNTS})[key] === {before} + 1", arg=key)
    page.wait_for_function("key => !document.querySelector(`[data-nw='${key}']`)", arg=key)


@pytest.fixture(params=["pwa", "telegram"])
def course(request, browser):  # noqa: F811
    page = quests.Web(browser, request.param, motion="no-preference")
    yield page
    page.close()


def reopen(web):
    web.page.reload(wait_until="domcontentloaded")
    web.page.locator(".qst").wait_for()


def test_a_new_tile_speaks_on_two_openings_and_then_stays_quiet(course):
    page = course.page
    told(page, "quests")
    page.evaluate("renderCourse()")
    assert page.locator("[data-nw]").count() == 0, "once each time the app is opened"
    reopen(course)
    told(page, "quests")
    assert page.evaluate(COUNTS) == {"quests": 2}
    reopen(course)
    page.wait_for_timeout(1500)
    assert page.locator("[data-nw]").count() == 0


def test_the_word_is_beside_the_tile_on_the_screen_and_takes_no_tap(course):
    page = course.page
    page.wait_for_function(f"{OUT}.length === 1", timeout=9000)
    page.wait_for_timeout(500)
    tile, word = (page.locator(selector).bounding_box() for selector in (".qst", ".qst .nw b"))
    assert word["x"] >= tile["x"] + tile["width"] and word["x"] + word["width"] <= 390
    assert tile["y"] <= word["y"] and word["y"] + word["height"] <= tile["y"] + tile["height"] + 1
    assert page.locator(".qst .nw").get_attribute("aria-hidden") == "true"
    course.open_page()


def test_nobody_is_told_behind_a_sheet_and_a_redraw_does_not_count(course):
    page = course.page
    page.evaluate("App.openSheet('<p>sheet</p>')")
    page.wait_for_timeout(1700)
    assert page.evaluate(f"[{OUT}.length, {COUNTS}]") == [0, {}]
    page.evaluate("App.closeSheet()")
    page.wait_for_function(f"{OUT}.length === 1", timeout=9000)
    page.evaluate("renderCourse()")
    assert page.evaluate(COUNTS) == {}
    told(page, "quests")


def test_a_calm_phone_shows_the_word_without_moving_it(browser):  # noqa: F811
    web = quests.Web(browser, "pwa", motion="reduce")
    told(web.page, "quests")
    web.close()


@pytest.mark.parametrize("lang, word", [("uz", "Yangi"), ("ru", "Новое"), ("tj", "Нав")])
def test_the_word_speaks_the_learners_language(browser, lang, word):  # noqa: F811
    web = quests.Web(browser, "pwa", lang=lang, width=320)
    assert web.page.locator("[data-nw=quests] b").text_content() == word
    web.close()
