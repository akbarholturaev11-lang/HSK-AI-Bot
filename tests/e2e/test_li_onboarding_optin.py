"""E1 of the iPhone onboarding: the reminder permission between two questions.

The page, its texts and its runtime are the real ones. Only the phone (what iOS
allows and how its window is answered) and the server's open/closed word are stubs.
"""
from __future__ import annotations

import json

import pytest

from tests.e2e.test_li_onboarding_runtime import ORIGIN, _page, pw
from tests.e2e.test_pwa_optin import IPHONE, PHONE

KEPT = "hsk_pwa_optin_onboarding"
COPY = {
    "uz": ("Eslatib turaman, odatga aylanadi!", "Eslatib tur"),
    "ru": ("Буду напоминать — и учёба войдёт в привычку!", "Напоминай мне"),
    "tj": ("Ёдрас мекунам, ки дарс одат шавад!", "Ба ман ёдрас кун"),
}
TRACKS = {"ok": True, "tracks": {"hsk20": {"track": "hsk20"}, "hsk30": {
    "access": {"feature_enabled": False, "allowed": False}, "live_levels": []}}, "hsk30_unlock": {}}


@pytest.fixture
def browser():
    with pw.sync_playwright() as driver:
        engine = driver.chromium.launch()
        try:
            yield engine
        finally:
            engine.close()


def _open(browser, *, optin=True, permission="default", answer="granted", installed=True, guest=True, pwa=True, lang="uz"):
    page, captured = _page(browser, guest=guest, pwa=pwa)
    word = {"optin": True} if optin else {}
    page.route("**/api/v3/pwa/onboarding/public-tracks", lambda route: route.fulfill(json={**TRACKS, **word}))
    page.route("**/api/v3/pwa/onboarding/status", lambda route: route.fulfill(
        json={"ok": True, "saved": False, "level": "", "profile": None, **word}))
    page.add_init_script(PHONE % (permission, answer))
    if not installed:
        page.add_init_script("Object.defineProperty(navigator, 'standalone', {configurable: true, value: false})")
    page.reload()
    page.wait_for_function("window.LiRuntime && document.querySelector('#footer .cta')")
    if lang != "uz":
        page.locator("select.language").select_option(lang)
    return page, captured


def _to_minutes(page):
    for _ in range(3):  # first time, hello, intro
        page.locator("#footer .cta").first.click()
    page.locator(".track-switch").wait_for(state="visible")
    page.locator("#footer .cta").click()
    for question in range(3):  # level, goal, minutes
        page.locator(".choices .lv").nth(1).click()
        if question < 2:
            page.locator("#footer .cta").click()
    assert page.evaluate("window.screen") == "time"


def _kept(page):
    return json.loads(page.evaluate(f"localStorage.getItem('{KEPT}')") or "null")


@pytest.mark.parametrize("answer,told,permission", [
    ("granted", "granted", "granted"), ("denied", "blocked", "denied"), ("default", "askable", "default")])
def test_it_stands_after_the_minutes_and_any_answer_goes_on(browser, answer, told, permission):
    page, captured = _open(browser, answer=answer)
    _to_minutes(page)
    bar = page.locator(".pbar").get_attribute("aria-valuenow")
    page.locator("#footer .cta").click()
    assert page.evaluate("window.screen") == "remind"
    assert page.locator(".guide .bub").inner_text() == COPY["uz"][0]
    # One button and no "later"; the drawn window is a picture, not a second control.
    assert page.locator("#footer button").all_inner_texts() == [COPY["uz"][1]]
    assert page.locator("#stage button").count() == 0
    assert page.locator(".ask-win").get_attribute("aria-hidden") == "true"
    assert page.locator(".pbar").get_attribute("aria-valuenow") == bar == "4"
    assert page.evaluate("PHONE.windows") == 0, "nothing opens by itself"
    assert _kept(page) == [{"key": "onboarding:1", "action": "shown"}]

    page.locator("#footer .cta").click()
    page.wait_for_function("window.screen === 'focus'")
    assert page.evaluate("[PHONE.windows, PHONE.gestures, Notification.permission]") == [1, [True], permission]
    assert _kept(page) == [{"key": "onboarding:1", "action": "shown"}, {"key": "onboarding:1", "action": "accept"},
                           {"key": "onboarding:1", "action": "result", "permission": told}]
    # Back is the minutes, and forward does not ask again.
    page.locator(".bk").click()
    assert page.evaluate("window.screen") == "time"
    page.locator("#footer .cta").click()
    assert page.evaluate("[window.screen, PHONE.windows]") == ["focus", 1]
    # The rest of the journey is what it was.
    page.locator(".choices .lv").nth(0).click()
    page.locator("#footer .cta").click()
    page.wait_for_function("window.screen === 'habit'")
    page.locator("#footer .cta").click()
    page.locator(".choices .lv").nth(1).click()
    page.locator("#footer .cta").click()
    assert page.evaluate("window.screen") == "signup"
    assert not captured["pageerrors"], captured["pageerrors"]


@pytest.mark.parametrize("case", [
    {"optin": False}, {"installed": False}, {"permission": "denied"}, {"permission": "granted"},
    {"guest": False, "optin": False}, {"guest": False, "pwa": False}])
def test_the_questions_follow_each_other_where_it_is_not_due(browser, case):
    page, captured = _open(browser, **case)
    _to_minutes(page)
    page.locator("#footer .cta").click()
    assert page.evaluate("window.screen") == "focus"
    assert page.evaluate("PHONE.windows") == 0 and _kept(page) is None
    assert not captured["pageerrors"], captured["pageerrors"]


def test_back_without_an_answer_leaves_it_due(browser):
    page, _ = _open(browser, guest=False)
    _to_minutes(page)
    page.locator("#footer .cta").click()
    page.locator(".bk").click()
    assert page.evaluate("[window.screen, PHONE.windows]") == ["time", 0]
    page.locator("#footer .cta").click()
    assert page.evaluate("window.screen") == "remind"
    assert _kept(page) == [{"key": "onboarding:1", "action": "shown"}], "seen twice, told once"


@pytest.mark.parametrize("lang", list(COPY))
@pytest.mark.parametrize("width,height", [(320, 568), (390, 844), (430, 932)])
def test_it_fits_three_languages_and_widths(browser, lang, width, height):
    page, _ = _open(browser, lang=lang)
    page.set_viewport_size({"width": width, "height": height})
    _to_minutes(page)
    page.locator("#footer .cta").click()
    page.wait_for_timeout(300)
    assert page.locator(".guide .bub").inner_text() == COPY[lang][0]
    assert page.locator("#footer .cta").inner_text() == COPY[lang][1]
    fits = page.evaluate("""() => {
      const box = node => node.getBoundingClientRect(), stage = box(document.querySelector('#stage'));
      const yes = box(document.querySelector('.ask-two .yes')), arrow = box(document.querySelector('.ask-arrow'));
      const cut = [...document.querySelectorAll('.guide .bub,.ask-card>b,.ask-card>p,.ask-two>span,#footer .cta')]
        .filter(node => node.scrollWidth > node.clientWidth + 1).length;
      return {cut, wide: document.documentElement.scrollWidth - innerWidth, below: arrow.top >= yes.bottom,
        aimed: Math.abs(arrow.left + arrow.width / 2 - (yes.left + yes.width / 2)) < 12,
        inside: arrow.bottom <= stage.bottom + 1 || document.querySelector('#stage').scrollHeight > stage.height};
    }""")
    assert fits == {"cut": 0, "wide": 0, "below": True, "aimed": True, "inside": True}
