"""Quests hub Stage 1: the shared web page records each opened Practice section
once, on the Telegram Mini App and on the PWA, and never waits for the record."""
import re

import pytest

pytest.importorskip("playwright.sync_api")

from tests.e2e.test_miniapp_practice_voice_layer import TelegramPractice  # noqa: E402
from tests.e2e.test_pwa_practice_entry import PracticePage, browser  # noqa: E402,F401

PATHS = {"telegram": "/api/miniapp/event", "pwa": "/api/v3/pwa/event"}
OPENING_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
CLOSE_PAGE = "RESOURCE.closePracticeFrame(document.querySelector('#pwa-practice-layer iframe').contentWindow)"


def practice_page(host, browser):  # noqa: F811
    """The open course page and the list its opened sections arrive in."""
    fixture = (TelegramPractice if host == "telegram" else PracticePage)("ru")
    page, seen = fixture.open(browser), []

    def record(route):
        body = route.request.post_data_json
        if body.get("event") == "practice_section_opened":
            seen.append(body)
        route.fulfill(json={"ok": True, "recorded": True})

    page.route(f"**{PATHS[host]}", record)
    return page, seen


def opened(page, seen):
    page.wait_for_timeout(250)
    return [(body["section"], body["entry"]) for body in seen]


@pytest.mark.parametrize("host", ["telegram", "pwa"])
def test_each_opened_section_is_recorded_once_with_its_entry(browser, host):  # noqa: F811
    page, seen = practice_page(host, browser)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    expected = [("hub", "tab")]
    page.locator('#nav [data-s="mashq"]').click()
    page.locator('#nav [data-s="mashq"]').click()  # the open tab again
    assert opened(page, seen) == expected

    for card, section in (("#m-dict", "dictionary"), ("#m-ready-phrases", "phrases")):
        page.locator(card).click()
        expected.append((section, "hub"))
        assert opened(page, seen) == expected
        page.evaluate("RESOURCE.close()")
    page.locator("#m-dict").click()  # a new opening of the same section
    expected.append(("dictionary", "hub"))
    page.evaluate("RESOURCE.open('dict')")  # already open
    page.evaluate("RESOURCE.close()")
    assert opened(page, seen) == expected

    for call, section in (("App.openRecog()", "recognition"), ("App.openPron()", "pronunciation"),
                          ("App.openTest()", "tests"), ("App.openMistakes()", "mistakes")):
        page.evaluate(f"() => {{ {call}; {call} }}")  # a double tap mounts one page
        expected.append((section, "hub"))
        assert opened(page, seen) == expected
        page.evaluate(CLOSE_PAGE)
        page.wait_for_function("!document.querySelector('#pwa-practice-layer')")
    assert opened(page, seen) == expected  # returning to the hub is not an opening

    # Not a tap: the PWA may offer its own feedback sheet after closed practice pages.
    page.evaluate("App.show('course')")
    page.evaluate("App.openMistakes()")
    expected.append(("mistakes", "course"))
    assert opened(page, seen) == expected
    assert all(OPENING_ID.fullmatch(body["event_id"]) for body in seen)
    assert len({body["event_id"] for body in seen}) == len(seen)
    assert errors == []


@pytest.mark.parametrize("host", ["telegram", "pwa"])
def test_a_step_back_a_link_and_a_soon_screen(browser, host):  # noqa: F811
    page, seen = practice_page(host, browser)
    page.locator('#nav [data-s="mashq"]').click()
    page.locator('#nav [data-s="profile"]').click()
    page.evaluate("NavBack.goBack()")
    page.wait_for_function("SCREEN === 'mashq'")
    assert opened(page, seen) == [("hub", "tab")]
    # HSK 3.0 has no tests yet: the notice is not the section.
    page.evaluate("() => { const level = MAP.level; MAP.level = 'nhsk1'; App.openTest(); MAP.level = level; }")
    assert opened(page, seen) == [("hub", "tab")]


@pytest.mark.parametrize("host", ["telegram", "pwa"])
def test_a_failing_record_never_blocks_the_section(browser, host):  # noqa: F811
    page, _ = practice_page(host, browser)
    page.unroute(f"**{PATHS[host]}")
    page.route(f"**{PATHS[host]}", lambda route: route.abort())
    page.locator('#nav [data-s="mashq"]').click()
    page.locator("#m-dict").click()
    assert page.locator("#resourceov.on").count() == 1


@pytest.mark.parametrize("host", ["telegram", "pwa"])
def test_quests_and_friends_are_recorded_when_they_are_opened(browser, host):  # noqa: F811
    from tests.e2e.test_course_quests_web import Web
    it = Web(browser, host)
    seen = []

    def record(route):
        body = route.request.post_data_json
        if body.get("event") == "practice_section_opened":
            seen.append(body)
        route.fulfill(json={"ok": True, "recorded": True})

    it.page.route(f"**{PATHS[host]}", record)
    it.page.locator("#s-course .qst").click()
    it.page.locator("#quests").wait_for()
    assert opened(it.page, seen) == [("quests", "course")]
    it.page.evaluate("HskQuests.close()")
    # Friends counts only for a learner who has it, and not again while it is open.
    it.page.evaluate("App.openFriends()")
    assert len(opened(it.page, seen)) == 1
    it.page.evaluate("""() => { window.friendsReady = () => true;
      App.show = (screen, tab) => { SCREEN = screen; ratingTabCur = tab || 'league'; };
      App.show('profile'); App.openFriends(); App.openFriends(); }""")
    assert opened(it.page, seen)[1:] == [("friends", "profile")]
    it.page.close()
