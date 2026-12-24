"""A character drawn with the finger inside a lesson (course-lesson-formats).

The server's `lesson_plan.writing` puts a drawing in the place of an ordinary
card. On the PWA and in Telegram alike:

- strokes drawn in order finish the card, a wrong one fades and is not lost;
- after three wrong tries the card writes the stroke itself and goes on;
- a skipped card comes back once, later, and is never a mistake;
- the card is not graded: score, hearts and the run stay as they were;
- without the file, the look or the plan the ordinary card is shown;
- a word is typed on the phone's keyboard: compared exactly, never graded, and
  a phone without a pinyin keyboard gets the ordinary card;
- blocks are a listening card: graded, muted and reported as that card.

Chromium or WebKit (PWA_E2E_ENGINE).
"""
import json

import pytest

pytest.importorskip("playwright.sync_api")

from app.services.course_lesson_mistake_material_service import CourseLessonMistakeMaterialService  # noqa: E402
from app.services.course_lesson_plan_service import writing_cards  # noqa: E402
from tests.e2e.test_card_shell import HOSTS, LAYOUT, lesson, opened  # noqa: E402
from tests.e2e.test_pwa_practice_entry import browser, close_contexts  # noqa: E402,F401

FILES = ("hsk-writing-card.css", "hsk-writing-card.js")
# A real lesson through the page's own queue; the drawing stands on card `at`.
START = """([lesson, at, wait]) => {
  const queue = buildQueue(lesson, {});
  Object.assign(Flow, {queue, i: at === null ? queue.findIndex(c => c._write) : at, correct: 0, graded: 0, streak: 3, mistakes: [],
    lessonIdx: 0, test: null, challenge: null, exitRequired: [], pilotFailures: {}, rhythm: null});
  HP = 5; window.__events = [];
  const track = window.trackCourseEvent; window.trackCourseEvent = (name, data) => { __events.push([name, data]); };
  window.__said = []; window.speak = (text, slow) => __said.push(slow === true ? [text, 'slow'] : text);
  const draw = () => { document.querySelector('#flow').classList.add('on'); renderFlowCard(); };
  if (!wait) { draw(); return; }
  return new Promise(done => { (function look() { window.HSKWriting ? (draw(), done()) : setTimeout(look, 20); })(); });
}"""
SCORE = "[Flow.graded, Flow.correct, Flow.streak, HP, Flow.mistakes.length]"


def planned(number=12, level="nhsk1", minutes=20, modes=("trace", "recall")):
    data = lesson(number, level)
    found = writing_cards(data, None, level=level, lesson_order=number, minutes=minutes)
    found = [card for card in found if card["mode"] in modes]
    assert found, (level, number)
    data["lesson_plan"] = {"version": 1, "daily_minutes": minutes, "omit": [], "writing": {"version": 1, "cards": found}}
    return data, found


def with_mode(mode):
    for number in range(8, 40):
        data = lesson(number, "nhsk1")
        found = [card for card in writing_cards(data, None, level="nhsk1", lesson_order=number, minutes=20) if card["mode"] == mode]
        if found and 4 <= len(found[0]["strokes"]) <= 7:
            return planned(number, modes=(mode,))
    raise AssertionError(mode)


def with_kind(mode, level="nhsk1"):
    """A real lesson with a typed word or with blocks: (lesson, its card, the ordinary card behind it)."""
    for number in range(8, 60):
        data = lesson(number, level)
        found = [card for card in writing_cards(data, None, level=level, lesson_order=number, minutes=20) if card["mode"] == mode]
        if found and len(found[0]["zh"]) >= 2:
            data["lesson_plan"] = {"version": 1, "daily_minutes": 20, "omit": [], "writing": {"version": 1, "cards": found}}
            section = next(s for i, s in enumerate(data["sections"], 1) if (s.get("section_no") or i) == found[0]["section_no"])
            return data, found[0], section["cards"][found[0]["card_no"] - 1]
    raise AssertionError(mode)


def draw(page, points, steps=4):
    """One stroke with a real pointer, given in the character's own grid."""
    box = page.locator(".hw-box svg").bounding_box()
    scale = box["width"] / 1144
    spots = [(box["x"] + (x + 60) * scale, box["y"] + (900 - y + 60) * scale) for x, y in points]
    page.mouse.move(*spots[0])
    page.mouse.down()
    for spot in spots[1:]:
        page.mouse.move(*spot, steps=steps)
    page.mouse.up()


def left(page):
    return int(page.locator(".hw-box").get_attribute("data-left"))


@pytest.mark.parametrize("host", list(HOSTS))
def test_the_strokes_in_order_finish_the_card_and_nothing_is_graded(browser, host):
    data, (card,) = with_mode("trace")
    _, page = opened(browser, host)
    page.evaluate(START, [data, None, True])
    before = page.evaluate(SCORE)
    assert page.locator("#f-stage .sh-ttl").inner_text().strip()
    assert page.locator("#f-cta").is_disabled() and page.locator("#f-bar.show").count() == 0
    assert page.locator(".hw-zh").inner_text() == card["zh"]
    for index, median in enumerate(card["medians"]):
        assert left(page) == len(card["strokes"]) - index
        # The marker stands where this stroke starts.
        assert [float(page.locator(".hw-start").get_attribute(axis)) for axis in ("cx", "cy")] == median[0]
        draw(page, median)
    page.wait_for_selector("#f-bar.show.ok")
    assert page.locator(".hw-start").count() == 0 and left(page) == 0
    assert page.evaluate(SCORE) == before
    shown = page.evaluate("Flow.i")
    page.locator("#f-barbtn").click()
    assert page.evaluate("Flow.i") == shown + 1
    assert page.locator(".hw").count() == 0
    events = page.evaluate("__events.filter(e => String((e[1] || {}).card_type || '').startsWith('writing_'))")
    assert [name for name, _ in events] == ["card_seen", "interaction_completed"]
    assert events[1][1]["correct"] is True and events[1][1]["strokes_shown"] == 0
    assert page.failures == []


def test_a_wrong_stroke_is_refused_and_the_third_one_is_written_for_the_learner(browser):
    data, (card,) = with_mode("trace")
    _, page = opened(browser, "pwa")
    page.evaluate(START, [data, None, True])
    total, first = len(card["strokes"]), card["medians"][0]
    draw(page, list(reversed(first)))
    assert left(page) == total and page.locator(".hw-hint").inner_text().strip(), "the wrong end is named"
    draw(page, [[900, -80], [940, 60]])
    assert left(page) == total and page.locator(".hw-hint").inner_text().strip() == ""
    draw(page, [[900, -80], [940, 60]])
    page.wait_for_selector(".hw-s.told")
    # Nothing is taken while the card writes.
    draw(page, card["medians"][1])
    page.wait_for_function("n => document.querySelector('.hw-box').dataset.left == n", arg=total - 1)
    for median in card["medians"][1:]:
        draw(page, median)
    page.wait_for_selector("#f-bar.show.ok")
    done = page.evaluate("__events.filter(e => e[0] === 'interaction_completed')[0][1]")
    assert done["correct"] is False and done["strokes_shown"] == 1 and done["strokes_missed"] == 3
    assert page.evaluate(SCORE) == [0, 0, 3, 5, 0]
    assert page.failures == []


def test_a_tap_or_a_second_finger_is_not_a_try(browser):
    data, (card,) = with_mode("trace")
    _, page = opened(browser, "pwa")
    page.evaluate(START, [data, None, True])
    for _ in range(4):
        draw(page, [[500, 400], [503, 402]])
    assert left(page) == len(card["strokes"]) and page.locator(".hw-s.told").count() == 0
    # A cancelled touch (a system gesture took it) leaves no line behind.
    page.evaluate("""() => { const b = document.querySelector('.hw-box'), r = b.getBoundingClientRect();
      const send = (type, dx) => b.dispatchEvent(new PointerEvent(type, {pointerId: 7, clientX: r.x + 60 + dx, clientY: r.y + 60, bubbles: true, cancelable: true}));
      send('pointerdown', 0); send('pointermove', 80); send('pointercancel', 80); }""")
    assert page.locator(".hw-pen").get_attribute("d") == "" and left(page) == len(card["strokes"])
    assert page.failures == []


@pytest.mark.parametrize("host", list(HOSTS))
def test_the_missing_strokes_are_added_to_the_given_ones(browser, host):
    data, (card,) = with_mode("recall")
    _, page = opened(browser, host, language="ru")
    page.evaluate(START, [data, None, True])
    assert card["given"] == len(card["strokes"]) // 2 == page.locator(".hw-s.on").count()
    assert page.locator(".hw-start, .hw-dots").count() == 0, "no arrow here"
    assert page.locator(".hw-blank").count() >= 1, "the character is hidden in its word"
    for median in card["medians"][card["given"]:]:
        draw(page, median)
    page.wait_for_selector("#f-bar.show.ok")
    assert page.locator(".hw-blank").count() == 0
    assert page.failures == []


@pytest.mark.parametrize("host", list(HOSTS))
def test_a_skipped_card_comes_back_once_and_the_lesson_goes_on(browser, host):
    data, (card,) = with_mode("trace")
    _, page = opened(browser, host)
    page.evaluate("""() => { window.loopShow = () => false; }""")
    page.evaluate(START, [data, None, True])
    # Room for the return: ordinary cards follow the drawing.
    page.evaluate("() => { const c = Flow.queue[Flow.i], rest = Flow.queue.filter(x => !x._write && !adaptiveStop(x)); Flow.queue = [c, ...rest]; Flow.i = 0; renderFlowCard(); }")
    page.locator(".hw-skip").click()
    assert page.evaluate("Flow.i") == 1 and page.locator(".hw").count() == 0
    order = []
    for _ in range(5):
        if page.locator(".hw").count():
            break
        order.append(page.evaluate("Flow.i"))
        page.evaluate("Flow.answered = true; Flow.next()")
    assert order == [1, 2, 3] and page.evaluate("Flow.i") == 4, order
    for median in card["medians"]:
        draw(page, median)
    page.wait_for_selector("#f-bar.show.ok")
    page.locator("#f-barbtn").click()
    # The card that waited is the next one; the button is the lesson's own again.
    assert page.evaluate("[Flow.i, Flow.answered, document.querySelector('#f-barbtn').onclick === Flow.next]") == [4, False, True]
    assert page.locator(".hw").count() == 0
    assert page.evaluate(SCORE) == [0, 0, 3, 5, 0]
    # Skipped again, it is gone.
    page.evaluate("Flow.i = 0; renderFlowCard()")
    page.locator(".hw-skip").click()
    page.evaluate("Flow.i = 3; Flow.answered = true; Flow.next()")
    page.locator(".hw-skip").click()
    assert page.evaluate("[Flow.i, Writing.later]") == [4, None]
    # At the end of a lesson there is nowhere to come back to.
    page.evaluate("Flow.queue = Flow.queue.slice(0, 1); Flow.i = 0; window.flowDone = () => { window.__over = true; }; renderFlowCard()")
    page.locator(".hw-skip").click()
    assert page.evaluate("[window.__over, Writing.later]") == [True, None]
    assert page.failures == []


@pytest.mark.parametrize("host", list(HOSTS))
def test_without_the_file_or_the_look_the_ordinary_card_is_shown(browser, host):
    data, (card,) = with_mode("trace")
    fixture, page = opened(browser, host)
    page.route("**/hsk-writing-card.js*", lambda route: route.abort())
    page.evaluate(START, [data, None, False])
    page.wait_for_timeout(200)
    assert page.locator(".hw").count() == 0 and page.locator("#f-body .opt").count() >= 2
    # A damaged card is refused the same way.
    page.unroute("**/hsk-writing-card.js*")
    broken = json.loads(json.dumps(data))
    broken["lesson_plan"]["writing"]["cards"][0]["strokes"][0] = '"/><image href=x onerror=alert(1)>'
    page.evaluate(START, [broken, None, True])
    assert page.locator(".hw").count() == 0 and page.locator("#f-body .opt").count() >= 2
    # The previous look never asks for it.
    fixture, page = opened(browser, host, shell=False)
    page.evaluate(START, [data, 0, False])
    assert page.evaluate("[Flow.queue.some(c => c._write), WRITING_LOAD]") == [False, None]
    assert page.failures == []


@pytest.mark.parametrize("host, language, width, height", [
    ("pwa", "ru", 320, 568), ("pwa", "uz", 390, 844), ("telegram", "tj", 390, 660), ("pwa", "tj", 820, 1100)])
def test_the_card_fits_the_screen(browser, host, language, width, height):
    data, _ = with_mode("trace")
    _, page = opened(browser, host, language, width=width, height=height)
    page.evaluate(START, [data, None, True])
    page.wait_for_timeout(150)
    layout = page.evaluate(LAYOUT)
    assert layout["title"].strip() and layout["wide"] == [], layout
    box, skip, cta = (page.locator(name).bounding_box() for name in (".hw-box", ".hw-skip", "#f-cta"))
    assert box["width"] >= 180 and abs(box["width"] - box["height"]) < 1, box
    assert box["y"] + box["height"] <= skip["y"] + 1 and skip["y"] + skip["height"] <= cta["y"] + 1 <= height, (box, skip, cta)
    # A finger that draws neither scrolls the page nor starts a swipe back.
    held = page.evaluate("""() => { const b = document.querySelector('.hw-box'); let out = 0;
      document.addEventListener('touchstart', () => out++, {once: true});
      const e = new Event('touchstart', {bubbles: true, cancelable: true}); b.dispatchEvent(e);
      return [e.defaultPrevented, out, getComputedStyle(b).touchAction]; }""")
    assert held == [True, 0, "none"]
    assert page.failures == []


def answered(page):
    return page.evaluate("__events.filter(e => String((e[1] || {}).card_type || '').startsWith('writing_')).map(e => [e[0], e[1].card_type, e[1].correct])")


@pytest.mark.parametrize("host", list(HOSTS))
def test_a_typed_word_is_compared_exactly_and_never_graded(browser, host):
    data, card, _ = with_kind("type")
    _, page = opened(browser, host)
    page.evaluate(START, [data, None, True])
    before, field, check = page.evaluate(SCORE), page.locator(".ht-in"), page.locator("#f-cta")
    assert page.locator(".ht-word b").inner_text() == card["zh"]
    assert page.locator(".ht-word .sh-py").is_hidden() and check.is_disabled()
    # A keyboard that is not switched yet is no wrong word.
    field.fill("abc")
    check.click()
    assert page.locator(".hw-hint").inner_text() and not page.evaluate("Flow.answered")
    # A wrong word: the pinyin helps, the field keeps what was typed.
    field.fill(card["zh"][::-1] + "一")
    check.click()
    assert page.locator(".ht-in.no").count() == 1 and page.locator(".ht-word .sh-py").is_visible()
    assert page.evaluate("[Flow.answered, document.activeElement.className]")[0] is False
    # Spaces and marks do not matter; Enter checks too.
    field.fill(" " + " ".join(card["zh"]) + "。")
    field.press("Enter")
    page.wait_for_selector("#f-bar.show.ok")
    assert page.evaluate(SCORE) == before
    assert page.locator(".hw-skip").is_disabled()
    assert answered(page) == [["card_seen", "writing_type", None], ["interaction_completed", "writing_type", True]]
    shown = page.evaluate("Flow.i")
    page.locator("#f-barbtn").click()
    assert page.evaluate("Flow.i") == shown + 1
    assert page.failures == []


def test_the_third_wrong_word_is_written_for_the_learner(browser):
    data, card, _ = with_kind("type")
    _, page = opened(browser, "pwa")
    page.evaluate(START, [data, None, True])
    before = page.evaluate(SCORE)
    for _ in range(3):
        assert not page.evaluate("Flow.answered")
        page.locator(".ht-in").fill("错")
        page.locator("#f-cta").click()
    page.wait_for_selector("#f-bar.show.ok")
    assert page.locator(".ht-in").input_value() == card["zh"]
    assert page.evaluate(SCORE) == before
    assert answered(page)[-1] == ["interaction_completed", "writing_type", False]


def test_a_composing_keyboard_is_not_checked_by_enter(browser):
    data, card, _ = with_kind("type")
    _, page = opened(browser, "pwa")
    page.evaluate(START, [data, None, True])
    page.locator(".ht-in").fill("错")
    page.evaluate("""() => document.querySelector('.ht-in').dispatchEvent(
      new KeyboardEvent('keydown', {key: 'Enter', isComposing: true, bubbles: true, cancelable: true}))""")
    assert page.locator(".ht-in.no").count() == 0 and not page.evaluate("Flow.answered")


@pytest.mark.parametrize("host", list(HOSTS))
def test_without_a_pinyin_keyboard_the_ordinary_card_comes_and_the_phone_is_not_asked_again(browser, host):
    data, card, ordinary = with_kind("type")
    _, page = opened(browser, host)
    page.evaluate(START, [data, None, True])
    before, at = page.evaluate(SCORE), page.evaluate("Flow.i")
    page.locator(".hw-skip").click()
    assert page.locator(".hw").count() == 0
    assert page.evaluate("[Flow.i, Flow.answered, Flow.queue[Flow.i].type]") == [at, False, ordinary["type"]]
    assert page.locator("#f-body .opt").count() == len(ordinary["options"])
    assert page.evaluate(SCORE) == before
    # The next lesson starts with the ordinary card, and a month later it asks once more.
    page.evaluate(START, [data, None, True])
    assert page.locator(".hw").count() == 0 and page.locator("#f-body .opt").count()
    page.evaluate("localStorage.setItem('hsk_v3_no_pinyin_keys', String(Date.now() - 31 * 864e5))")
    page.evaluate(START, [data, None, True])
    assert page.locator(".ht-in").count() == 1
    # A phone that remembers nothing is not caught in a circle either.
    page.evaluate("() => { Storage.prototype.setItem = () => { throw new Error('full'); }; localStorage.removeItem('hsk_v3_no_pinyin_keys'); }")
    page.locator(".hw-skip").click()
    assert page.locator(".hw").count() == 0 and page.locator("#f-body .opt").count()


def test_the_button_stays_above_the_keyboard(browser):
    """A phone's keyboard shrinks only what is in sight: 844 px of page, 480 px left."""
    data, card, _ = with_kind("type")
    _, page = opened(browser, "pwa")
    page.evaluate("""() => { const view = new EventTarget(); Object.assign(view, {height: innerHeight, offsetTop: 0});
      Object.defineProperty(window, 'visualViewport', {value: view, configurable: true}); }""")
    page.evaluate(START, [data, None, True])
    page.locator(".ht-in").click()
    page.evaluate("() => { visualViewport.height = 480; visualViewport.offsetTop = 30; visualViewport.dispatchEvent(new Event('resize')); }")
    page.wait_for_function("getComputedStyle(document.querySelector('#flow')).bottom === '334px'")
    edge = page.evaluate("""() => { const box = q => document.querySelector(q).getBoundingClientRect(); return [box('#f-cta').bottom, box('.ht-in').top, box('.hw-skip').bottom, box('#f-cta').top]; }""")
    assert edge[0] <= 510 and edge[1] >= 30 and edge[2] <= edge[3] + 1, edge
    # The tap on the button takes the focus away first; the button must not move under the finger.
    assert page.evaluate("() => { document.activeElement.blur(); return document.querySelector('#flow').style.bottom; }") == "334px"
    page.evaluate("() => { visualViewport.height = innerHeight; visualViewport.offsetTop = 0; visualViewport.dispatchEvent(new Event('resize')); }")
    assert page.evaluate("document.querySelector('#flow').style.bottom") == ""
    page.locator(".ht-in").click()
    page.evaluate("() => { visualViewport.height = 480; visualViewport.dispatchEvent(new Event('resize')); }")
    page.locator(".ht-in").fill(card["zh"])
    page.locator("#f-cta").click()
    page.wait_for_selector("#f-bar.show.ok")
    assert page.evaluate("[document.querySelector('#flow').style.bottom, document.querySelector('#flow').classList.contains('ht-keys')]") == ["", False]


def pick(page, chars):
    for char in chars:
        page.locator(".hb-bank .hb:not(.ghost)").filter(has=page.locator(f'b:text-is("{char}")')).first.click()


@pytest.mark.parametrize("host", list(HOSTS))
def test_blocks_are_graded_like_their_listening_card(browser, host):
    data, card, ordinary = with_kind("blocks")
    _, page = opened(browser, host)
    page.evaluate(START, [data, None, True])
    page.wait_for_function("__said.length === 1")
    page.locator(".hb-slow").click()
    page.locator(".hb-say .sh-au").click()
    assert page.evaluate("__said") == [card["zh"], [card["zh"], "slow"], card["zh"]]
    assert page.locator(".hb-bank .hb").count() == len(card["blocks"])
    # A block taken back leaves the line; its place in the bank was kept.
    pick(page, card["answer"][:1])
    assert page.locator(".hb-bank .ghost").count() == 1 and page.locator("#f-cta").is_disabled()
    page.locator(".hb-line .hb").first.click()
    assert page.locator(".hb-bank .ghost").count() == 0
    pick(page, card["answer"])
    # A full line takes no more, and nothing is graded before the button.
    assert page.locator(".hb-line .hb").count() == len(card["answer"]) and not page.evaluate("Flow.answered")
    page.locator("#f-cta").click()
    page.wait_for_selector("#f-bar.show.ok")
    assert page.evaluate(SCORE) == [1, 1, 4, 5, 0]
    assert answered(page) == [["card_seen", "writing_blocks", None], ["interaction_completed", "writing_blocks", True]]
    # Wrong order: a heart, the end of the run, and a mistake the server can check.
    page.evaluate(START, [data, None, True])
    pick(page, card["answer"][::-1])
    page.locator("#f-cta").click()
    page.wait_for_selector("#f-bar.show.no")
    assert card["zh"] in page.locator("#f-msg").inner_text()
    assert page.locator(".hb-line .hb").first.is_visible()
    assert page.evaluate(SCORE) == [1, 0, 0, 4, 1]
    mistake = page.evaluate("Flow.mistakes[0]")
    assert mistake["selected_tokens"] == card["answer"][::-1]
    checked, = CourseLessonMistakeMaterialService.canonicalize_items(
        level="nhsk1", lesson_order=int(mistake["material_ref"].split(":")[2]), lang="uz", items=[mistake])
    assert checked["selected_answer"] == "".join(card["answer"][::-1]) and checked["format"] == "listening_choice"
    page.locator("#f-barbtn").click()
    assert page.locator(".hw").count() == 0
    assert page.failures == []


def test_a_learner_who_cannot_listen_passes_the_blocks_too(browser):
    data, card, _ = with_kind("blocks")
    _, page = opened(browser, "pwa")
    page.evaluate(START, [data, None, True])
    page.evaluate("() => { Flow.rhythm = HSKLessonRhythm.start({}); renderFlowCard(); }")
    before, at = page.evaluate(SCORE), page.evaluate("Flow.i")
    assert page.locator(".rh-mute").is_visible()
    page.locator(".rh-mute").click()
    assert page.evaluate("[Flow.i > %d, Flow.rhythm.mute]" % at) == [True, True]
    assert page.locator(".hw").count() == 0 and page.evaluate(SCORE) == before


@pytest.mark.parametrize("mode", ["type", "blocks"])
@pytest.mark.parametrize("language,width,height", [("uz", 390, 844), ("ru", 320, 568), ("tj", 360, 640)])
def test_the_new_cards_fit_the_screen(browser, mode, language, width, height):
    data, card, _ = with_kind(mode)
    _, page = opened(browser, "telegram", language, width=width, height=height)
    page.evaluate(START, [data, None, True])
    page.evaluate("() => { Flow.rhythm = HSKLessonRhythm.start({}); renderFlowCard(); }")
    page.wait_for_timeout(120)
    over = page.evaluate("""() => { const cta = document.querySelector('#f-cta').getBoundingClientRect(), body = document.querySelector('#f-body');
      return {side: body.scrollWidth - body.clientWidth, down: body.scrollHeight - body.clientHeight, cta: Math.round(cta.bottom) <= innerHeight,
        cut: [...document.querySelectorAll('.hw button, .hw input, .rh-mute')].filter(n => n.scrollWidth > n.clientWidth + 1).map(n => n.className)}; }""")
    assert over == {"side": 0, "down": 0, "cta": True, "cut": []}, over
