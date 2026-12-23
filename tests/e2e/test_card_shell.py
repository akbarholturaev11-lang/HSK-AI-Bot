"""One look for every lesson, practice and test card (owner, 2026-12-22).

The server's `card_shell` in the course map switches it on; without it the
course asks for none of its files and draws the previous cards. With it, on
the PWA and in Telegram alike:

- every real card kind gets one instruction, the Panda, answers without
  letters and one main button that keeps its place, inside the screen;
- a sentence card is graded by «Tekshirish», never by its last tile;
- a pinyin question shows neither the pinyin nor a play button;
- the look never changes inside an open lesson;
- practice pages take the look from the course that opened them, and in an
  exam the Panda stays calm whatever is answered.

Chromium or WebKit (PWA_E2E_ENGINE).
"""
import json
import re

import pytest

pytest.importorskip("playwright.sync_api")

from tests.e2e.test_miniapp_practice_voice_layer import TelegramPractice  # noqa: E402
from tests.e2e.test_pwa_learning_parity import STATIC  # noqa: E402
from tests.e2e.test_pwa_practice_entry import READY, browser, child, close_contexts  # noqa: E402,F401
from tests.e2e.test_pwa_session_back import SessionPage  # noqa: E402

SHELL_FILES = ("hsk-lesson-shell.css", "hsk-panda-scenes.js", "hsk-lesson-shell.js", "hsk-lesson-rhythm.js")
START = """cards => {
  Object.assign(Flow, {queue: cards, i: 0, correct: 0, graded: 0, streak: 0, mistakes: [], lessonIdx: null,
    test: null, challenge: null, exitRequired: [], pilotFailures: {}});
  HP = 5; document.querySelector('#flow').classList.add('on'); renderFlowCard();
}"""
LAYOUT = """() => {
  const W = innerWidth, flow = document.querySelector('#flow'), seen = e => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && Number(s.opacity) > .05;
  };
  const cta = document.querySelector('#f-cta'), box = cta.getBoundingClientRect(), mic = document.querySelector('.pr-mic');
  return {
    title: (document.querySelector('#f-stage .sh-ttl') || {}).textContent || '',
    letters: [...flow.querySelectorAll('.opt .k')].filter(seen).length,
    others: [...flow.querySelectorAll('svg[data-character], [data-character]')].map(e => e.dataset.character).filter(c => c !== 'panda'),
    wide: [...flow.querySelectorAll('*')].filter(e => !e.closest('svg') && !e.closest('.pic-stack') && seen(e))
      .filter(e => { const r = e.getBoundingClientRect(); return r.right > W + 1 || r.left < -1; }).map(e => e.className || e.id),
    cta: seen(cta) ? [Math.round(box.left + box.width), Math.round(box.bottom)] : null,
    mic: mic && seen(mic) ? Math.round(mic.getBoundingClientRect().bottom) : null,
    height: innerHeight,
  };
}"""


def lesson(number, level="hsk1"):
    return json.loads((STATIC / f"course_v3_data/{level}/lesson_{number:02d}.json").read_text(encoding="utf-8"))


def cards(kind, *numbers):
    found = [card for number in numbers for section in lesson(number)["sections"]
             for card in section["cards"] if card.get("type") == kind]
    assert found, kind
    return found


def one_of_each():
    picked = {}
    for number in (1, 3, 8):
        for section in lesson(number)["sections"]:
            for card in section["cards"]:
                picked.setdefault(card["type"], card)
    grammar = next(iter(lesson(8).get("grammar") or lesson(1)["grammar"]), None)
    picked.setdefault("_grammar", {"type": "_grammar", "g": grammar})
    return picked


class PwaHost(SessionPage):
    name = "pwa"

    def __init__(self, language, shell):
        super().__init__(language)
        if shell:
            self.data["card_shell"] = 2

    def start(self, browser, width, height):
        page = self.open(browser, width)
        page.set_viewport_size({"width": width, "height": height})
        return page

    def asked(self):
        return [name for name in SHELL_FILES if any(path.endswith("/" + name) for path in self.requests)]


class TelegramHost(TelegramPractice):
    name = "telegram"

    def __init__(self, language, shell):
        super().__init__(language)
        self.files = []
        if shell:
            self.map["card_shell"] = 2

    def start(self, browser, width, height):
        browser_page = {}

        def remember(context):
            context.on("request", lambda request: self.files.append(request.url))
        original = browser.new_context

        class Wrapped:
            def new_context(_, **options):
                context = original(**options)
                remember(context)
                browser_page["context"] = context
                return context
        page = self.open(Wrapped())
        page.set_viewport_size({"width": width, "height": height})
        return page

    def asked(self):
        return [name for name in SHELL_FILES if any(f"/{name}?" in url for url in self.files)]


HOSTS = {"pwa": PwaHost, "telegram": TelegramHost}


def opened(browser, host, language="uz", shell=True, width=390, height=844):
    fixture = HOSTS[host](language, shell)
    page = fixture.start(browser, width, height)
    page.failures = []
    page.on("pageerror", lambda error: page.failures.append(str(error)))
    if shell:
        page.wait_for_function("window.shellOn && shellOn()")
    return fixture, page


@pytest.mark.parametrize("host", list(HOSTS))
def test_without_the_switch_nothing_is_loaded_and_the_cards_are_the_previous_ones(browser, host):
    fixture, page = opened(browser, host, shell=False)
    page.evaluate(START, cards("meaning_guess", 1)[:1])
    page.wait_for_timeout(150)
    assert fixture.asked() == []
    assert not page.evaluate("document.documentElement.classList.contains('hsk-shell')")
    assert page.locator("#f-body .opt .k").first.is_visible()
    assert page.locator("#f-coach-bubble").inner_text().strip()
    assert page.locator(".sh-ttl").count() == 0
    # The last tile still grades at once.
    builder = cards("sentence_builder", 8)[0]
    page.evaluate(START, [builder])
    for token in builder["answer_tokens"]:
        page.locator("#bld-bank button.tok", has_text=re.compile(f"^{re.escape(token)}$")).first.click()
    assert page.evaluate("Flow.answered")
    assert page.failures == []


@pytest.mark.parametrize("host, language, width, height", [
    ("pwa", "ru", 320, 568), ("telegram", "tj", 390, 844)])
def test_every_card_kind_shares_one_shell_and_stays_on_the_screen(browser, host, language, width, height):
    fixture, page = opened(browser, host, language, width=width, height=height)
    assert fixture.asked() == list(SHELL_FILES)
    places = set()
    for kind, card in one_of_each().items():
        page.evaluate(START, [card, card])
        page.wait_for_timeout(980 if kind == "active_word" else 120)
        layout = page.evaluate(LAYOUT)
        assert layout["title"].strip(), (kind, layout)
        assert not re.search(r"[:：]$", layout["title"]), (kind, layout["title"])
        assert layout["letters"] == 0 and layout["others"] == [] and layout["wide"] == [], (kind, layout)
        if kind == "pronunciation":
            assert layout["cta"] is None and layout["mic"] <= height, (kind, layout)
        else:
            places.add(tuple(layout["cta"]))
    assert len(places) == 1, places
    assert page.failures == []


@pytest.mark.parametrize("host", list(HOSTS))
def test_a_sentence_is_graded_by_the_button_not_by_the_last_tile(browser, host):
    _, page = opened(browser, host)
    builder = next(card for card in cards("sentence_builder", 8) if len(card["tokens"]) > len(card["answer_tokens"]))
    choice = cards("meaning_guess", 1)[0]
    page.evaluate(START, [builder, choice, choice])
    cta = page.locator("#f-cta")
    tile = lambda token: page.locator("#bld-bank button.tok", has_text=re.compile(f"^{re.escape(token)}$")).first
    page.wait_for_timeout(100)
    assert cta.is_disabled()
    for token in builder["answer_tokens"]:
        assert not page.evaluate("Flow.answered")
        tile(token).click()
    assert not page.evaluate("Flow.answered") and cta.is_enabled()
    # A full line takes no more tiles, and a tile can still go back.
    page.evaluate("document.querySelectorAll('#bld-bank button.tok')[0].click()")
    assert page.locator("#bld-line .tok").count() == len(builder["answer_tokens"])
    page.locator("#bld-line .tok").last.click()
    page.wait_for_timeout(50)
    assert cta.is_disabled()
    tile(builder["answer_tokens"][-1]).click()
    cta.click()
    assert page.evaluate("[Flow.answered, Flow.graded, Flow.correct]") == [True, 1, 1]
    assert page.locator("#f-bar.show.ok").is_visible()
    # One press, one card: the button is Continue again and does not skip.
    page.locator("#f-barbtn").click()
    page.wait_for_function("Flow.i === 1")
    page.wait_for_timeout(120)
    assert cta.is_disabled() and page.evaluate("[Flow.i, Flow.answered, Flow.graded]") == [1, False, 1]
    page.evaluate("document.querySelector('#f-cta').click()")
    assert page.evaluate("Flow.i") == 1
    page.locator("#f-body .opt").nth(choice["correct_index"]).click()
    assert page.evaluate("[Flow.graded, Flow.correct]") == [2, 2]
    assert page.failures == []


def test_a_pinyin_question_gives_away_neither_the_pinyin_nor_the_sound(browser):
    _, page = opened(browser, "pwa")
    teach = cards("active_word", 1)
    for card in cards("pinyin_choice", 1):
        page.evaluate(START, [card, *teach])
        page.wait_for_timeout(80)
        assert page.locator("#f-coach-slot .sh-bub").inner_text().strip()
        assert page.locator("#f-coach-slot .sh-py, #f-coach-slot .sh-au").count() == 0
    # The same word as a meaning question does show both.
    page.evaluate(START, [cards("meaning_guess", 1)[0], *teach])
    page.wait_for_timeout(80)
    assert page.locator("#f-coach-slot .sh-py").count() == page.locator("#f-coach-slot .sh-au").count() == 1
    # The learner's pinyin setting still rules.
    page.evaluate("document.querySelector('#flow').classList.add('pyoff')")
    assert not page.locator("#f-coach-slot .sh-py").is_visible()


def test_the_look_changes_only_between_lessons(browser):
    fixture, page = opened(browser, "pwa")
    page.evaluate(START, cards("meaning_guess", 1)[:2])
    on = "document.documentElement.classList.contains('hsk-shell')"
    page.evaluate("cardShellSync({units: []})")
    page.wait_for_timeout(80)
    assert page.evaluate(on), "switched off on the server while a lesson is open"
    page.evaluate("document.querySelector('#flow').classList.remove('on'); cardShellSync({units: []})")
    page.wait_for_function("!" + on)
    page.evaluate("cardShellSync({units: [], card_shell: 2})")
    page.wait_for_function(on)
    assert page.failures == []


@pytest.mark.parametrize("shell", [True, False])
def test_practice_pages_take_the_look_from_the_course(browser, shell):
    fixture, page = opened(browser, "pwa", shell=shell)
    # Closing a practice page may ask for feedback; on a slow machine that sheet
    # comes when the next page is already open and takes its clicks.
    page.route("**/api/v3/pwa/feedback/**", lambda route: route.fulfill(json={"ok": False}))
    for kind in ("recognition", "pronunciation", "mistakes"):
        page.evaluate("k => RESOURCE.openPractice('/course_v3_' + k + '.html?lang=uz&level=hsk1')", kind)
        frame = child(page, kind)
        frame.wait_for_function(READY[kind])
        if kind == "mistakes":
            frame.locator("#content button[onclick='startReview()']").click()
            frame.wait_for_selector("#review:not([hidden]) .rv-opt")
        if shell:
            frame.wait_for_function("document.documentElement.classList.contains('hsk-shell')")
            frame.wait_for_selector(".sh-ttl:not(:empty)")
            frame.wait_for_selector(".pcoach .hsk-panda-scene")
            assert frame.locator(".rv-opt .rk:visible").count() == 0
            assert frame.locator(".pcoach").get_attribute("data-character") == "panda"
        else:
            assert not frame.evaluate("document.documentElement.classList.contains('hsk-shell')")
            assert frame.locator(".sh-ttl, .hsk-panda-scene").count() == 0
            assert frame.locator(".pcoach").get_attribute("data-character") != "panda"
        page.evaluate("RESOURCE.closePracticeFrame(document.querySelector('#pwa-practice-layer iframe').contentWindow)")
        page.wait_for_function("!document.querySelector('#pwa-practice-layer iframe')")
    assert page.failures == []


def test_in_an_exam_the_panda_never_reacts_to_an_answer(browser):
    fixture, page = opened(browser, "pwa")
    page.evaluate("RESOURCE.openPractice('/course_v3_test.html?lang=uz&level=hsk1')")
    frame = child(page, "test")
    frame.wait_for_function(READY["test"])
    frame.locator("#ex-list [onclick^='openExam(']").first.click()
    frame.wait_for_selector("#exam.on .pcoach .hsk-panda-scene")
    looks = []
    for option in (0, 3):  # a right answer, then a wrong one
        frame.locator("#exam .opt").nth(option).click()
        looks.append(frame.evaluate("""() => [document.querySelector('.pcoach svg').dataset.scene,
          !!document.querySelector('[data-panda-scene]'),
          getComputedStyle(document.querySelector('#exam .opt.sel')).borderColor]"""))
        frame.wait_for_function("n => ei === n", arg=len(looks))
    assert looks[0] == looks[1] and looks[0][:2] == ["ask", False], looks
    # Leaving rebuilds the page around the Panda; nothing may break.
    frame.evaluate("showHub()")
    frame.wait_for_function("document.getElementById('hub').style.display === 'block'")
    assert page.failures == []
