"""Trenirovka and Lenta's tab on both learner web hosts, with the real page and a mocked server
(openspec/changes/story-series-training-hub, stage 1). `QUESTS_REVIEW_DIR` keeps the screenshots."""
import json
from urllib.parse import urlsplit

import pytest

from tests.e2e import test_course_quests_web as quests
from tests.e2e.test_course_quests_web import STATIC, browser  # noqa: F401

NUMBERS = {"recognition": 12, "pronunciation": 1, "mistakes": 140}
NAV = "[...document.querySelectorAll('#nav button')].map(b => b.dataset.s)"
LABELS = "[...document.querySelectorAll('#nav [data-i]')].map(e => e.textContent)"
CARDS = ("#m-voice", "#m-dict", "#m-test", "#m-recog", "#m-pron", "#m-mist")


class Course(quests.Web):
    def __init__(self, browser, host, *, training=NUMBERS, module=True, level="hsk4", access=False, refused=False,
                 **kwargs):  # noqa: F811
        self.training, self.module, self.level, self.access, self.refused = training, module, level, access, refused
        self.opened_sections = []
        super().__init__(browser, host, open_=False, **kwargs)

    def map(self):
        payload = super().map()
        if self.training is not None:
            payload["training"] = self.training
        payload["level"] = self.level
        return payload

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if "course-training" in path and not self.module:
            route.abort()
        elif path.endswith("/map") and self.refused:
            route.fulfill(status=403, headers={"X-HSK-PWA-User-ID": "31"}, json={
                "ok": False, "error": "hsk30_locked", "level": self.level, "hsk30_access": {"allowed": False}, "training": {}})
        elif path.endswith("/course-tracks"):
            route.fulfill(json={"ok": True, "active_level": self.level, "tracks": {
                "hsk20": {"access": {"allowed": True}}, "hsk30": {"access": {"allowed": self.access}}}})
        elif path in ("/api/miniapp/event", "/api/v3/pwa/event"):
            body = json.loads(route.request.post_data)
            if body.get("event") == "practice_section_opened":
                self.opened_sections.append((body["section"], body["entry"]))
            route.fulfill(json={"ok": True, "recorded": True})
        else:
            super().serve(route)

    def tab(self, name):
        self.page.locator(f'#nav [data-s="{name}"]').click()

    def hub(self):
        self.tab("voice")
        self.page.locator("#s-voice .tn-hub").wait_for()

    def go(self, query):
        self.page.goto(f"{quests.ORIGIN}{quests.PATHS[self.host]}?lang={self.lang}&{query}", wait_until="domcontentloaded")
        self.page.wait_for_function("() => typeof MAP !== 'undefined' && MAP && MAP.units")

    def screen(self):
        return self.page.evaluate("[SCREEN, document.querySelector('.scr.on').id, document.querySelector('#nav button.on')?.dataset.s]")


@pytest.fixture(params=list(quests.PATHS))
def course(request, browser):  # noqa: F811
    made = []

    def make(**kwargs):
        made.append(Course(browser, request.param, **kwargs))
        return made[-1]

    yield make
    for item in made:
        item.close()


TEXTS = {
    "uz": (["Kurs", "Lenta", "Trenirovka", "Reyting", "Profil"], "AI bilan jonli suhbat", "Gaplashish",
           ["Lug'at", "HSK Test"], [["Ieroglif tanish", "12 so'z"], ["Talaffuz", "1 so'z"], ["Xatolarim", "99+ ta"]]),
    "ru": (["Курс", "Лента", "Тренировка", "Рейтинг", "Профиль"], "Живой разговор с AI", "Поговорить",
           ["Словарь", "Тест HSK"],
           [["Распознавание иероглифов", "12 слов"], ["Произношение", "1 слово"], ["Мои ошибки", "99+"]]),
    "tj": (["Курс", "Лента", "Тренировка", "Рейтинг", "Профил"], "Сӯҳбати зинда бо AI", "Гап задан",
           ["Луғат", "Тести HSK"],
           [["Шинохти иероглиф", "12 калима"], ["Талаффуз", "1 калима"], ["Хатоҳои ман", "99+"]]),
}


@pytest.mark.parametrize("lang", list(TEXTS))
def test_the_page_of_the_approved_mock(course, lang):
    nav, voice, talk, pair, rows = TEXTS[lang]
    it = course(lang=lang)
    page = it.page
    assert page.evaluate(NAV) == ["course", "stories", "voice", "rating", "profile"] and page.evaluate(LABELS) == nav
    it.hub()
    assert page.locator("#s-voice h1").inner_text() == nav[2]
    assert page.locator("#m-voice strong").inner_text() == voice and page.locator("#m-voice .tn-go").inner_text().strip() == talk
    assert page.locator(".tn-pair strong").all_inner_texts() == pair
    assert page.eval_on_selector_all(".tn-row", "all => all.map(r => [...r.querySelectorAll('strong,span')].map(e => e.textContent))") == rows
    assert page.locator("#s-voice .v8-home-orb").count() == 1  # the orb alone, nothing on it
    assert page.eval_on_selector("#m-voice .tn-orb", "e => e.textContent") == ""
    assert page.locator("#s-mashq").evaluate("e => e.childElementCount") == 0
    it.shot("hub")


@pytest.mark.parametrize("width", [320, 360, 430])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_six_cards_fit_one_screen(course, width, theme):
    it = course(width=width, theme=theme, lang="ru")
    page = it.page
    it.hub()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    nav_top = page.locator("#nav").bounding_box()["y"]
    last = 0
    for card in CARDS:
        box = page.locator(card).bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= width and box["height"] >= 44, card
        last = max(last, box["y"] + box["height"])
        cut = page.locator(card).evaluate("""e => [...e.querySelectorAll('strong,span:not(.tn-orb):not(.v8-home-orb)')]
            .filter(t => t.scrollWidth > t.clientWidth + 1 && getComputedStyle(t).display !== 'inline').map(t => t.textContent)""")
        assert cut == [], card
    assert last <= nav_top, "nothing is under the tab bar"
    it.shot(f"hub-{width}-{theme}")
    it.tab("stories")
    page.locator("#s-stories .tn-none").wait_for()
    it.shot(f"lenta-{width}-{theme}")


@pytest.mark.parametrize("size", [(900, 700), (1280, 720), (1440, 900)])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_a_wide_screen_gives_the_cards_the_stage_beside_the_rail(course, size, theme):
    it = course(lang="ru", theme=theme)
    page = it.page
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.wait_for_function("() => window.HskCourseLandscape && HskCourseLandscape.on()")
    it.hub()
    rail = page.locator("#nav").bounding_box()
    assert rail["x"] == 0 and rail["height"] == size[1]
    assert page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]") == list(size)
    boxes = [page.locator(card).bounding_box() for card in CARDS]
    voice = boxes[0]
    assert all(box["x"] >= rail["width"] and box["x"] + box["width"] <= size[0] and box["y"] + box["height"] <= size[1] for box in boxes)
    assert all(voice["x"] + voice["width"] < box["x"] for box in boxes[1:]) and voice["height"] > size[1] * .85
    assert page.evaluate("""() => [...document.querySelectorAll('#s-voice .tn-hub strong,#s-voice .tn-row span')]
        .filter(t => t.scrollWidth > t.clientWidth + 1 || t.getBoundingClientRect().right > t.closest('button').getBoundingClientRect().right)
        .map(t => t.textContent)""") == []
    assert page.evaluate("getComputedStyle(document.querySelector('#s-voice')).backgroundColor") != "rgb(0, 0, 0)"
    # Its own sign in the rail, in the colour of its name, and the "New" label beside the rail.
    sign, name = page.evaluate("""() => ['.fab svg', '.lbl'].map(q => { const e = document.querySelector('#nav .center ' + q);
        return [getComputedStyle(e).color, e.getBoundingClientRect().width] })""")
    assert sign[0] == name[0] and sign[1] >= 20
    assert page.evaluate("[...document.querySelectorAll('#nav .hsk-ntag')].every(e => e.getBoundingClientRect().left >= document.querySelector('#nav').getBoundingClientRect().right - 8)")
    it.shot(f"wide-{size[0]}-{theme}")
    it.tab("stories")
    box = page.locator("#s-stories .tn-none").bounding_box()
    assert [box["x"], box["x"] + box["width"], box["height"]] == [rail["width"], size[0], size[1]]
    it.shot(f"wide-lenta-{size[0]}-{theme}")
    assert it.errors == []


def test_the_numbers_follow_a_practice_without_a_new_launch(course):
    it = course()
    page = it.page
    it.hub()
    page.locator("#m-recog").focus()  # by keyboard: a tap gives a button no focus in Safari
    page.keyboard.press("Enter")
    page.wait_for_function("() => document.querySelector('#pwa-practice-layer iframe')")
    it.training = {"recognition": 2, "pronunciation": 0, "mistakes": 140}
    page.evaluate("RESOURCE.closePracticeFrame(document.querySelector('#pwa-practice-layer iframe').contentWindow)")
    page.wait_for_function("() => document.querySelector('#m-recog span').textContent === \"2 so'z\"")
    assert page.locator("#m-pron span").count() == 0
    assert page.evaluate("document.activeElement.id") == "m-recog"  # the new numbers do not take the focus away
    # The switch closed meanwhile: the tabs stay under the learner and change on the next launch.
    it.training = None
    page.evaluate("refreshCourseProgress(true)")
    page.wait_for_function("() => !PROGRESS_REFRESH")
    assert page.evaluate(NAV)[1] == "stories" and page.locator("#m-recog").is_visible()


LIMITS = {"#m-voice": "v3_voice_limit", "#m-recog": "v3_recognition_limit", "#m-pron": "v3_pronunciation_limit",
          "#m-test": "v3_test_limit", "#m-mist": "v3_mistake_review"}


def test_a_spent_limit_leads_to_pro_with_the_same_source_and_back_to_the_page(course):
    it = course()
    page = it.page
    page.evaluate("""() => { window.asked = []; window.HSKPwaInlinePro = {
        open(options) { asked.push(options.source); this.close = options.onClose; return true }, isOpen: () => false } }""")
    it.hub()
    child = "document.querySelector('#pwa-practice-layer iframe').contentWindow"
    for card, source in LIMITS.items():
        page.locator(card).click()
        page.wait_for_function("() => document.querySelector('#pwa-practice-layer iframe')")
        assert page.evaluate(f"source => RESOURCE.openPracticeLimit({child}, source)", source) is True
        assert page.evaluate("asked.pop()") == source
        # A payment outside the page comes back to the same tab.
        assert page.evaluate("courseCheckoutReturnParams().get('return_tab')") == "voice"
        page.evaluate("HSKPwaInlinePro.close({paid: false})")
        page.wait_for_function("() => !document.querySelector('#pwa-practice-layer')")
        assert it.screen() == ["voice", "s-voice", "voice"] and page.locator(card).is_visible(), card
    assert page.evaluate("asked") == []
    it.tab("stories")
    assert page.evaluate("courseCheckoutReturnParams().get('return_tab')") == "stories"


def test_a_bug_report_can_show_the_page_but_not_the_old_voice_tab(course):
    """The report takes its own picture of the course and of Practice; Trenirovka is Practice now."""
    script = (STATIC / "course_v3_data/iphone-pwa-shake-report.js").read_text(encoding="utf-8")
    start = script.index("  function safeReportCaptureSurface")
    check = "() => { const onCourse = true; " + script[start:script.index("  async function captureViewport", start)] + " return safeReportCaptureSurface(SCREEN) }"
    for training, allowed in ((NUMBERS, True), (None, False)):
        it = course(training=training)
        it.tab("voice")
        it.page.locator("#s-voice .tn-hub, #s-voice .voicebox > button").wait_for()
        assert it.page.evaluate(check) is allowed
        it.tab("profile")
        assert it.page.evaluate(check) is False


def test_every_card_opens_its_tool_once_and_says_from_where(course):
    it = course()
    page = it.page
    it.hub()
    it.tab("voice")  # the open tab again
    page.wait_for_timeout(250)
    assert it.opened_sections == [("hub", "tab")]
    page.locator("#m-dict").click()
    page.wait_for_timeout(250)
    assert it.opened_sections[1:] == [("dictionary", "hub")]
    page.evaluate("RESOURCE.close()")
    for card, section in (("#m-recog", "recognition"), ("#m-pron", "pronunciation"), ("#m-test", "tests"),
                          ("#m-mist", "mistakes"), ("#m-voice", "voice")):
        it.opened_sections.clear()
        page.locator(card).click()
        page.wait_for_function("() => document.querySelector('#pwa-practice-layer iframe')")
        page.wait_for_timeout(250)
        assert it.opened_sections == [(section, "hub")], card
        page.evaluate("RESOURCE.closePracticeFrame(document.querySelector('#pwa-practice-layer iframe').contentWindow)")
        page.wait_for_function("() => !document.querySelector('#pwa-practice-layer iframe')")
        assert it.screen() == ["voice", "s-voice", "voice"]
    assert page.locator("#s-voice .tn-hub").count() == 1


def test_nothing_waits_no_number_and_a_failed_count_keeps_the_page(course):
    for numbers in ({"recognition": 0, "pronunciation": 0, "mistakes": 0}, {}):
        it = course(training=numbers)
        it.hub()
        assert it.page.locator(".tn-row span").count() == 0
        assert it.page.locator(".tn-row strong").count() == 3


def test_old_links_and_the_first_frame_of_the_next_launch(course):
    it = course()
    page = it.page
    for link in ("tab=mashq", "tab=voice"):
        it.go(link)
        page.locator("#s-voice .tn-hub").wait_for()
        assert it.screen() == ["voice", "s-voice", "voice"]
        page.wait_for_timeout(200)
        assert it.opened_sections[-1] == ("hub", "link")
    # The map never comes: the tabs of the last answer are there, and the cards without numbers wait for it.
    it.map_fails = True
    page.add_init_script("""new MutationObserver((_, me) => { if (document.querySelector('#nav + script + script')) {
        window.first = [...document.querySelectorAll('#nav [data-i]')].map(e => e.textContent); me.disconnect() } })
        .observe(document, {childList: true, subtree: true})""")
    page.reload(wait_until="domcontentloaded")
    assert page.evaluate("window.first") == TEXTS["uz"][0]
    # Closed again: the next map brings the old tabs back.
    it.map_fails, it.training = False, None
    it.go("tab=stories")
    page.wait_for_function(f"() => {NAV}[1] === 'mashq'")
    assert it.screen() == ["course", "s-course", "course"]
    assert page.evaluate(LABELS) == ["Kurs", "Mashq", "AI Voice", "Reyting", "Profil"]
    assert page.evaluate("localStorage.getItem('hsk_v3_tabs')") is None


def test_closed_the_two_tabs_are_as_before(course):
    it = course(training=None)
    page = it.page
    assert page.evaluate(NAV) == ["course", "mashq", "voice", "rating", "profile"]
    it.tab("mashq")
    assert page.locator("#s-mashq .row-card").count() == 6
    it.tab("voice")
    assert page.locator("#s-voice .voicebox > button").count() == 1
    assert page.locator("link[href*=course-training],script[src*=course-training]").count() == 0
    assert page.locator("#nav [data-ntag]").count() == 0
    assert hints(page, "mashq") == ["hint_change_ads", "hint_section_practice"] and hints(page, "voice") == ["hint_section_voice"]


def hints(page, section):
    """News of Practice and the two introductions, as the server names their sections."""
    return page.evaluate("""section => { MAP.hints = [["hint_change_ads", "mashq"], ["hint_section_practice", "mashq"],
        ["hint_section_voice", "voice"]].map(([key, section]) => ({key, section, title: "t", body: "b"}));
        return hintsFor(section).map(h => h.key) }""", section)


def test_the_news_of_practice_moves_and_its_introduction_does_not(course):
    assert hints(course().page, "voice") == ["hint_change_ads"]


def test_a_page_that_cannot_load_gives_the_old_tabs_back(course):
    it = course(module=False)
    page = it.page
    page.evaluate("() => { window.told = []; HskDiag.report = (...said) => told.push(said) }")
    it.tab("voice")
    page.locator("#s-voice .voicebox > button").wait_for()
    assert page.evaluate(NAV)[1] == "mashq"
    assert page.evaluate("told") == [["practice", "load_failed", "practice", "recovered"]]
    it.tab("mashq")
    assert page.locator("#s-mashq #m-dict").count() == 1


def test_hsk30_without_access_closes_the_tools_and_not_the_tab(course):
    it = course(level="nhsk1")
    page = it.page
    it.hub()
    assert not page.locator("#sheet").evaluate("e => e.classList.contains('on')")
    page.locator("#m-recog").click()
    page.wait_for_function("() => document.querySelector('#sheet').classList.contains('on')")
    assert page.locator("#pwa-practice-layer iframe").count() == 0
    assert page.evaluate(NAV)[1] == "stories"  # the locked map keeps the tabs
    page.evaluate("App.closeSheet()")
    it.tab("voice")
    assert page.locator("#s-voice #m-recog").is_visible()
    # Bought elsewhere: the same tap asks again and opens the tool.
    it.access = True
    page.locator("#m-recog").click()
    page.wait_for_function("() => document.querySelector('#pwa-practice-layer iframe')")


def test_a_refused_hsk30_map_still_says_which_tabs_to_draw(course):
    it = course(level="nhsk1", refused=True)
    page = it.page
    assert page.evaluate("MAP.course_access_locked") is True
    assert page.evaluate(NAV)[1] == "stories"
    page.evaluate("App.closeSheet()")
    it.hub()
    assert page.locator(".tn-row span").count() == 0
    page.locator("#m-test").click()
    page.wait_for_function("() => document.querySelector('#sheet').classList.contains('on')")
    assert page.locator("#pwa-practice-layer iframe").count() == 0


def test_back_goes_through_the_two_tabs(course):
    it = course()
    page = it.page
    it.tab("stories")
    page.locator("#s-stories [data-tool=hub]").click()
    assert it.screen()[0] == "voice"
    page.evaluate("NavBack.goBack()")
    assert it.screen() == ["stories", "s-stories", "stories"]
    page.evaluate("NavBack.goBack()")
    assert it.screen()[0] == "course"
    assert it.opened_sections == [("stories", "tab"), ("hub", "tab")], "each tab once, and Back opens nothing"


def test_the_tour_walks_the_cards_of_the_new_page(course):
    it = course()
    page = it.page
    page.evaluate("TOURV=false;App.runTour()")
    seen = []
    for _ in range(page.evaluate("TOUR.steps.length")):
        page.wait_for_timeout(120)
        seen.append(page.evaluate("[TOUR.steps[TOUR.i].k, SCREEN, document.querySelector('#tour-coach .ct b').textContent]"))
        page.evaluate("App.tourNext()")
    assert [k for k, _, _ in seen] == ["c", "cNode", "v", "mDict", "mRecog", "mPron", "mTest", "mMist", "r", "p"]
    assert {(s, title) for k, s, title in seen if k == "v" or k[0] == "m"} == {("voice", "Trenirovka")}


def test_both_new_tabs_say_so_above_their_names(browser):  # noqa: F811
    it = Course(browser, "pwa", motion="no-preference")
    page = it.page
    for key in ("stories", "training"):
        page.wait_for_function("key => document.querySelector(`#nav [data-ntag=${key}].on`)", arg=key, timeout=20000)
        page.wait_for_timeout(500)
        word, tab = page.locator(f"#nav [data-ntag={key}] b").bounding_box(), page.locator(f"#nav button:has([data-ntag={key}])").bounding_box()
        assert word["x"] >= 0 and word["x"] + word["width"] <= 390
        assert abs(word["x"] + word["width"] / 2 - tab["x"] - tab["width"] / 2) < 3
        it.shot(f"new-{key}")
        page.wait_for_function("key => !document.querySelector(`#nav [data-ntag=${key}]`)", arg=key)
    it.close()
