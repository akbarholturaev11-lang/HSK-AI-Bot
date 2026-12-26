"""Lenta on both learner web hosts: the real page and module, a mocked server that answers in the
shapes of app/services/story_series_service.py, and a small real video.

`QUESTS_REVIEW_DIR` keeps the screenshots; `STORY_REVIEW_VIDEO` and `STORY_REVIEW_POSTER` show them with
a real part. No account data, no production request."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from app.services import story_content
from tests.e2e import test_course_quests_web as quests
from tests.e2e.test_course_quests_web import browser  # noqa: F401
from tests.e2e.test_training_hub_web import Course

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
MEDIA = "https://media.example.test"
FIRE, MOON = "fire-mountain", "moon-tea"
DEMO = story_content.load(story_content.ROOT / f"{FIRE}.json")
NAMES = {MOON: ("月亮茶", {"uz": "Oy choyi", "ru": "Лунный чай", "tj": "Чойи моҳ"})}
LIMIT = {"ok": False, "allowed": False, "action": "story.part", "state": "FREE", "limit": 3, "used": 3, "remaining": 0,
         "window": "daily", "reset_at": "2026-12-26T19:00:00Z", "reason": "daily_limit",
         "error": "free_feature_limit_reached",
         "paywall": {"surface": "practice", "checkout_allowed": True, "plan_hint": "3_months"}}
OFFER = {"door": "story_part", "offer": "trial", "opens_at": "2099-12-26T19:00:00Z", "free_path": "wait",
         "back_to": "stories", "practice": True}


def text(lang, key):
    found = json.loads((quests.STATIC.parents[1] / f"localization/ui/{lang}/course.json").read_text(encoding="utf-8"))
    return found["messages"][key]


class Lenta(Course):
    """A learner in front of two series: three parts and two parts, all made of the demo part."""

    def __init__(self, browser, host, *, left=2, parts=((FIRE, 3), (MOON, 2)), done=(), new=("担心",), due=("热",),  # noqa: F811
                 offer=None, stories=2, movie=True, module_ok=True, height=608, **kwargs):
        self.left, self.parts, self.new, self.due = left, dict(parts), new, due
        self.offer, self.movie, self.module_ok, self.height = offer, movie, module_ok, height
        self.started, self.finished = set(done), set(done)
        self.saved, self.asked, self.lookups, self.answers = [], [], {}, []
        self.commands, self.fails, self.trials, self.sounds = [], {}, [], []
        self.ask_steps = ["processing", "done"]
        self.films, self.credit = [], "HSK AI · own drawing"  # the videos the page has asked for
        self.blobs = []
        kwargs.setdefault("training", {"stories": stories, "recognition": 12})
        super().__init__(browser, host, **kwargs)

    # ---------- the server
    def part(self, series, n):
        zh, title = NAMES.get(series, (DEMO.zh, DEMO.title.model_dump()))
        piece = DEMO.parts[0].model_copy(update={
            "n": n, "hidden": False, "seconds": 31.0, "height": self.height, "video": f"{series}/{n}.mp4",
            "light": f"{series}/{n}-light.mp4", "poster": f"{series}/{n}.webp"})
        item = DEMO.model_copy(update={"id": series, "zh": zh, "title": story_content.Text(**title), "parts": [piece]})
        return item, piece

    def next(self, series):
        return next((n for n in range(1, self.parts[series] + 1) if (series, n) not in self.finished), None)

    def feed(self, body):
        order = [body["series"]] if body.get("series") else []
        order += [one for one in self.parts if one not in order]
        layers, left, words = [], self.left, set()
        if order:
            first = body.get("part") or self.next(order[0]) or 1
            for n in range(first, min(first + 1, self.parts[order[0]]) + 1):
                known = (order[0], n) in self.started
                layers.append(story_content.layer(
                    *self.part(order[0], n), body["language"], MEDIA, closed=not known and left == 0))
                words |= set(layers[-1]["words"])
                if not known and left:
                    left -= 1
        return {"ok": True, "limit": {**LIMIT, "ok": self.left != 0, "allowed": self.left != 0, "remaining": self.left},
                "saved": sorted(words & set(self.saved)), "new": sorted(words & set(self.new)),
                "due": sorted(words & set(self.due)), "parts": layers, "series": [{
                    "series": one, "zh": self.part(one, 1)[0].zh, "title": getattr(self.part(one, 1)[0].title, body["language"]),
                    "next": self.next(one), "parts": list(range(1, self.parts[one] + 1)),
                    "poster": f"{MEDIA}/{one}/{self.next(one) or 1}.webp", "ratio": story_content.ratio(self.part(one, 1)[1]),
                    "credit": self.credit,
                    "done": [n for n in range(1, self.parts[one] + 1) if (one, n) in self.finished]} for one in order]}

    def start(self, body):
        at = (body["series"], body["part"])
        if at not in self.started:
            if self.left == 0:
                return {**LIMIT, **({"offer": self.offer} if self.offer else {})}
            self.started.add(at)
            self.left = self.left and self.left - 1
        _, piece = self.part(*at)
        shown = [piece.check[1], piece.check[0], piece.check[2]]
        return {"ok": True, **story_content.films(piece, MEDIA), "answered": at in self.finished, "remaining": self.left,
                "check": {"word": piece.check[0], "options": [getattr(piece.words[one].g, body["language"]) for one in shown]}}

    def finish(self, body):
        self.finished.add((body["series"], body["part"]))
        self.answers.append(body.get("answer"))
        self.lookups = body.get("lookups")
        n = body["part"] + 1
        return {"ok": True, "correct": body.get("answer") == 1, "right": 1, "next": n if n <= self.parts[body["series"]] else None}

    #: A word of a video that the dictionary does not have.
    MONSTER = {"p": "yāoguài", "m": {"uz": "yovuz ruh", "ru": "чудище", "tj": "аҷина"}}

    def words(self, body):
        if body.get("word"):
            if body.get("saved", True):
                self.saved.insert(0, body["word"])
            else:
                self.saved.remove(body["word"])
        return {"ok": True, "saved": self.saved, "described": {"妖怪": self.MONSTER} if "妖怪" in self.saved else {}}

    def ask(self, body):
        self.asked.append(body)
        step = self.ask_steps.pop(0)
        return {"ok": True, "status": step, "error": None, "text": "热 — **issiq**. <b>Masalan</b>: 今天很热。" if step == "done" else None}

    def serve(self, route):
        url = urlsplit(route.request.url)
        if url.scheme == "blob":  # WebKit asks the test even for what is on the device
            self.blobs.append(route.request.headers.get("range"))
            route.continue_()
        elif url.netloc == "media.example.test":
            self.media(route, url.path, route.request.resource_type == "fetch")
        elif "/stories/" in url.path and url.path.startswith("/api/v3/"):
            assert ("/pwa/" in url.path) == (self.host == "pwa")
            command, body = url.path.rsplit("/", 1)[-1], json.loads(route.request.post_data)
            assert "initData" not in body and body.pop("language", self.lang) == self.lang
            self.commands.append(command)
            if self.fails.get(command):
                status = self.fails[command].pop(0)
                if status is None:
                    route.abort()
                else:
                    route.fulfill(status=status[0], json={"ok": False, "error": status[1], **(status[2] if len(status) > 2 else {})})
                return
            answer = getattr(self, command)({**body, "language": self.lang})
            route.fulfill(status=200 if answer["ok"] else 403, json=answer)
        elif "course-stories" in url.path and not self.module_ok:
            route.abort()
        elif url.path.startswith("/audio/words/") or url.path == "/api/v3/tts":
            self.sounds.append(url.path)
            route.fulfill(status=404, body="")
        elif url.path == "/iphone-pwa/dictionary":
            route.fulfill(path=str(quests.STATIC / "hsk-lugat.html"), content_type="text/html")
        elif url.path.endswith("/trial/start"):
            self.trials.append(route.request.headers.get("x-hsk-offer-door"))
            self.left = None
            route.fulfill(json={"ok": True, "ends_at": "2026-12-29T10:00:00Z"})
        else:
            super().serve(route)

    def media(self, route, path, whole=False):
        name = path + (" whole" if whole else "")
        if not path.endswith(".webp") and name not in self.films:
            self.films.append(name)
        if path.endswith(".webp"):
            route.fulfill(content_type="image/webp", body=Path(
                os.getenv("STORY_REVIEW_POSTER") or FIXTURES / "story_part.webp").read_bytes())
        elif self.movie == "never" or self.movie == "thin" and "-light" not in path:
            return  # the host takes the request and stays silent
        elif self.movie:
            real = os.getenv("STORY_REVIEW_VIDEO")
            body, asked = Path(real or FIXTURES / "story_part.webm").read_bytes(), route.request.headers.get("range")
            start, _, end = (asked or "bytes=0-")[6:].partition("-")
            start, end = int(start), min(int(end or len(body)), len(body) - 1)
            route.fulfill(status=206 if asked else 200, body=body[start:end + 1], headers={
                "Content-Type": "video/mp4" if real else "video/webm", "Accept-Ranges": "bytes",
                "Access-Control-Allow-Origin": "*",
                **({"Content-Range": f"bytes {start}-{end}/{len(body)}"} if asked else {})})
        else:
            route.fulfill(status=404, body="")

    # ---------- the learner
    def enter(self):
        self.tab("stories")
        self.page.locator(".le-ln").first.wait_for()
        return self.page

    def playing(self):
        self.page.wait_for_function("() => { const v = document.querySelector('.le video'); return v && !v.paused && v.readyState > 2 }")

    def paused(self):
        return self.page.evaluate("document.querySelector('.le video').paused")

    def to(self, second):
        self.page.evaluate("at => { document.querySelector('.le video').currentTime = at }", second)

    def to_end(self):
        self.playing()
        self.to(5.2)
        self.page.wait_for_timeout(250)
        self.page.evaluate("() => { const v = document.querySelector('.le video'); v.currentTime = v.duration - .2 }")
        self.page.locator(".le-end:not([hidden])").wait_for()

    def answer(self, n=1):
        self.page.locator(".le-end .le-opts button").nth(n).click()

    def drag(self, x0, y0, x1, y1, where=".le-pic"):
        """One finger, as touch and pointer events of the page."""
        self.page.evaluate("""([where, x0, y0, x1, y1]) => {
            const node = document.querySelector(where), steps = 6;
            const touch = (x, y) => ({identifier: 7, target: node, clientX: x, clientY: y});
            const fire = (kind, pointer, x, y) => {
                node.dispatchEvent(new PointerEvent(pointer, {bubbles: true, cancelable: true, pointerId: 7, pointerType: 'touch', clientX: x, clientY: y}));
                // A plain event with the fields of a touch: WebKit on a computer cannot construct a real one.
                node.dispatchEvent(Object.assign(new Event(kind, {bubbles: true, cancelable: true}),
                    {touches: kind === 'touchend' ? [] : [touch(x, y)], changedTouches: [touch(x, y)]}));
            };
            fire('touchstart', 'pointerdown', x0, y0);
            for (let i = 1; i <= steps; i++) fire('touchmove', 'pointermove', x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps);
            fire('touchend', 'pointerup', x1, y1);
        }""", [where, x0, y0, x1, y1])

    def buttons(self):
        """The mouse over the picture, like a tap of a finger, brings Back, stop and settings."""
        self.page.mouse.move(5, 5)
        self.page.locator(".le-pic").hover(position={"x": 60, "y": 150})
        self.page.locator(".le-over.on").wait_for()

    def spy(self):
        self.page.evaluate("""() => { window.told = []; const report = HskDiag.report;
            HskDiag.report = (...all) => { told.push(all.map(one => one instanceof Error ? 'error' : one)); return report(...all) } }""")

    def told(self):
        return self.page.evaluate("told")

    def wait(self, check):
        self.page.wait_for_function(check)


@pytest.fixture(params=list(quests.PATHS))
def lenta(request, browser):  # noqa: F811
    made = []

    def make(**kwargs):
        made.append(Lenta(browser, request.param, **kwargs))
        return made[-1]

    yield make
    for item in made:
        item.close()


NEVER = 400  # ms in which nothing may happen


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_a_part_from_the_tab_to_the_next_one(lenta, lang):
    it = lenta(lang=lang)
    assert not [path for path in it.commands] and it.page.locator("script[src*='course-stories']").count() == 0
    page = it.enter()
    it.playing()
    assert it.opened_sections == [("stories", "tab")] and it.commands == ["feed"], "passing by costs nothing"
    assert page.locator(".le-ln").count() == 7 and page.locator(".le-ln.on .le-t").inner_text() == getattr(DEMO.parts[0].lines[0].tr, lang)
    assert page.locator(".le-w .le-new b").all_inner_texts() == ["担心"] and page.locator(".le-w .le-due b").first.inner_text() == "热"
    it.shot("playing")
    it.to(12)
    it.wait("document.querySelector('.le-ln.on').dataset.line === '3'")
    page.wait_for_timeout(300)
    assert it.commands == ["feed", "start"]
    box = page.locator(".le-text").bounding_box()
    line = page.locator(".le-ln.on").bounding_box()
    assert box["y"] <= line["y"] and line["y"] + line["height"] <= box["y"] + box["height"], "the text follows the voice"
    it.shot("line")
    page.locator(".le-ln.on [data-word='担心']").click()
    page.locator(".le-word.on .le-m p").wait_for()
    it.shot("word")
    page.locator(".le-dim").click(position={"x": 20, "y": 20})
    it.to_end()
    assert it.commands == ["feed", "start"], "the next part came with the first answer"
    options = page.locator(".le-end .le-opts button")
    assert page.locator(".le-big").inner_text() == "热" and page.locator(".le-end p").inner_text() == text(lang, "stories.which")
    assert options.count() == 3
    it.shot("check")
    it.answer(0)
    page.locator(".le-opts .no").wait_for()
    assert options.nth(1).get_attribute("class") == "ok"
    it.shot("wrong")
    page.locator(".le-go").wait_for()
    assert (it.answers, it.lookups) == ([0], {"担心": 1})
    assert page.locator(".le-end h2").inner_text() == getattr(DEMO.parts[0].end, lang)
    assert page.locator(".le-end p").inner_text() == text(lang, "stories.left").replace("{n}", "1")
    it.shot("end")
    page.locator(".le-go").click()
    it.playing()
    assert page.locator(".le video").get_attribute("aria-label").endswith(" · 2") and src(it).startswith("blob:")
    assert it.commands == ["feed", "start", "finish"], "the next part was already here"


def test_a_word_stops_the_part_and_explains_itself(lenta):
    it = lenta()
    page = it.enter()
    it.to(12)
    it.wait("document.querySelector('.le-ln.on').dataset.line === '3'")
    page.locator(".le-ln.on [data-word='担心']").click()
    sheet = page.locator(".le-word")
    sheet.locator(".le-m p").wait_for()
    at = page.evaluate("document.querySelector('.le video').currentTime")
    assert it.paused() and page.evaluate("document.activeElement.classList.contains('le-word')")
    assert [sheet.locator(one).inner_text() for one in (".le-zh", ".le-py", ".le-st", ".le-m p")] == [
        "担心", "dān xīn", text("uz", "stories.new"), DEMO.parts[0].words["担心"].m.uz]
    it.wait("true")
    assert any("25285" in path or "tts" in path for path in it.sounds), "the word says itself"
    # Ready answers are data: no request, and the sheet rises but leaves the picture's strip.
    before = list(it.commands)
    for name in ("remember", "explain"):
        sheet.locator(".le-chips button", has_text=text("uz", "stories." + name)).click()
    page.wait_for_timeout(450)
    assert sheet.locator(".le-chips button").count() == 0 and it.commands == before
    assert sheet.locator(".le-ch").count() == 2 and "扌" in sheet.locator(".le-ch").first.inner_text()
    assert 56 <= sheet.bounding_box()["y"] <= 120
    it.shot("explained")
    sheet.locator(".le-log .le-opts button").first.click()
    assert sheet.locator(".le-log .le-opts :is(.ok,.no)").count() == 1 and it.commands == before
    star = sheet.locator(".le-keep")
    star.click()
    it.wait("document.querySelector('.toast.on, #toast.on')")
    assert star.get_attribute("aria-pressed") == "true" and it.saved == ["担心"]
    it.fails["words"] = [(503, "stories_unavailable"), (409, "saved_words_full")]
    star.click()
    it.wait("document.querySelector('.le-keep').getAttribute('aria-pressed') === 'true'")
    page.evaluate("NavBack.goBack()")
    it.wait("!document.querySelector('.le-word.on')")
    it.playing()
    assert abs(page.evaluate("document.querySelector('.le video').currentTime") - at) < 1.5, "on from the same moment"
    assert it.screen()[0] == "stories", "Back closed the word, not the screen"
    # A word of another line: the part goes on from that line.
    page.locator(".le-ln[data-line='4'] [data-word]").first.click()
    assert page.locator(".le-ln.on").get_attribute("data-line") == "4" and it.paused()
    page.evaluate("NavBack.goBack()")
    it.playing()
    assert 0 <= page.evaluate("document.querySelector('.le video').currentTime") - DEMO.parts[0].lines[4].at < 1.5


def test_a_word_closed_at_once_does_not_leave_the_part_standing(lenta):
    it = lenta()
    page = it.enter()
    it.playing()
    # The browser reports the pause later than the part goes on.
    page.evaluate("() => { document.querySelector('.le-ln.on [data-word]').click(); NavBack.goBack() }")
    page.wait_for_timeout(NEVER)
    assert not it.paused() and not page.locator(".le-paused").count()


def test_a_question_about_the_line(lenta):
    it = lenta()
    page = it.enter()
    it.playing()
    page.locator(".le-ask button").click()
    sheet = page.locator(".le-ai")
    ready = DEMO.parts[0].lines[0].ask
    assert sheet.locator(".le-chips button").all_inner_texts() == [one.q.uz for one in ready]
    sheet.locator(".le-chips button").first.click()
    assert sheet.locator(".le-log .it").inner_text() == ready[0].a.uz and it.commands == ["feed"]
    sheet.locator("input").fill("Nega 热?")
    page.keyboard.press("Enter")
    it.wait("document.querySelectorAll('.le-ai .le-log .it').length === 2 && !document.querySelector('.le-dots3')")
    answer = sheet.locator(".le-log .it").nth(1)
    assert answer.inner_text() == "热 — issiq. <b>Masalan</b>: 今天很热。" and answer.locator("b").inner_text() == "issiq"
    # The part is started before a question about it, and both requests are one question.
    assert it.commands == ["feed", "start", "ask", "ask"] and it.asked[0] == it.asked[1]
    assert {key: it.asked[0][key] for key in ("series", "part", "line", "text")} == {
        "series": FIRE, "part": 1, "line": 0, "text": "Nega 热?"}
    it.shot("asked")
    # The question before this one is still being answered: this one waits for it.
    it.ask_steps, it.fails["ask"] = ["done"], [(409, "assistant_busy")]
    sheet.locator("input").fill("Va 冷?")
    page.keyboard.press("Enter")
    it.wait("document.querySelectorAll('.le-ai .le-log .it').length === 3 && !document.querySelector('.le-dots3')")
    assert "issiq" in sheet.locator(".le-log .it").nth(2).inner_text() and it.commands[-2:] == ["ask", "ask"]
    it.fails["ask"] = [(503, "stories_unavailable"), (403, "free_feature_limit_reached", {"limit": 10})]
    for expected, kept in (("stories.aiFailed", "Yana?"), ("stories.aiLimit", "")):
        sheet.locator("input").fill("Yana?")
        page.keyboard.press("Enter")
        page.locator(".le-ai .le-log .it", has_text=text("uz", expected)).wait_for()
        assert sheet.locator("input").input_value() == kept
    page.evaluate("window.sources = []; window.openLimitPro = source => { sources.push(source) }; 0")
    sheet.locator(".le-log .le-act").click()
    assert page.evaluate("sources") == ["v3_qa_limit"]
    sheet.locator(".le-x").click()
    it.playing()


def test_the_day_is_spent(lenta):
    it = lenta(left=0, done=[(FIRE, 1)])
    page = it.enter()
    page.locator(".le-pro").wait_for()
    assert it.commands == ["feed", "start"], "the server says it, once"
    assert page.locator(".le-end h2").inner_text() == text("uz", "stories.limit")
    assert page.locator(".le-end p").inner_text() == text("uz", "stories.tomorrow")
    it.shot("limit")
    page.evaluate("window.pro = []; window.openLimitPro = (...all) => { pro.push(all) }; 0")
    page.locator(".le-pro").click()
    assert page.evaluate("pro.map(all => all[0])") == ["v3_story_limit"]
    page.locator(".le-again").click()
    it.playing()
    assert page.evaluate("document.querySelector('.le video').src").endswith(f"/{FIRE}/1.mp4")


def test_pro_opens_the_part_it_stopped_at(lenta):
    it = lenta(left=0)
    page = it.enter()
    page.locator(".le-pro").wait_for()
    page.evaluate("window.openLimitPro = (source, leave, paid) => { window.paid = paid }; 0")
    page.locator(".le-pro").click()
    it.left = None
    page.evaluate("paid()")
    it.playing()
    assert page.evaluate("document.querySelector('.le video').src").endswith(f"/{FIRE}/1.mp4")
    it.to_end()
    it.answer()
    page.locator(".le-go").wait_for()
    assert page.locator(".le-end p").count() == 0, "nothing to count without a limit"


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_the_offer_at_the_limit_speaks_of_parts(lenta, lang):
    it = lenta(left=0, offer=OFFER, lang=lang)
    page = it.enter()
    page.locator(".le-pro").click()
    sheet = page.locator("#hsk-pro-offer .po-sheet")
    sheet.wait_for()
    said = sheet.inner_text()
    assert text(lang, "stories.limit") in said and text(lang, "proOffer.story") in said
    assert text(lang, "proOffer.lesson") not in said and text(lang, "proOffer.title") not in said
    it.shot("offer")
    sheet.locator(".po-go").click()
    it.playing()
    assert it.trials == ["story_part"] and it.commands[-1] == "feed"


def test_leaving_and_coming_back(lenta):
    it = lenta()
    page = it.page
    colour = page.evaluate("document.querySelector('meta[name=theme-color]').content")
    it.enter()
    it.to(12)
    it.wait("document.querySelector('.le-ln.on').dataset.line === '3'")
    assert page.evaluate("document.querySelector('meta[name=theme-color]').content") == "#101a24"
    assert page.locator("#nav").evaluate("nav => nav.inert")
    it.buttons()
    page.locator(".le-back").click()
    assert it.screen() == ["course", "s-course", "course"] and it.paused()
    assert page.evaluate("document.querySelector('meta[name=theme-color]').content") == colour
    assert not page.evaluate("document.querySelector('#nav').inert || document.documentElement.classList.contains('le-open')")
    page.wait_for_timeout(NEVER)
    asked = list(it.commands)
    it.tab("stories")
    it.playing()
    assert page.evaluate("document.querySelector('.le video').currentTime") >= 11.9 and it.commands == asked
    assert it.opened_sections == [("stories", "tab")] * 2
    # To the background: it stops and waits for the learner.
    page.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
        document.dispatchEvent(new Event('visibilitychange')) }""")
    assert it.paused()
    page.evaluate("() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')) }")
    page.wait_for_timeout(NEVER)
    assert it.paused() and page.locator(".le-over.on .le-pp").is_visible()
    page.locator(".le-pp").click()
    it.playing()
    page.evaluate("renderAll()")  # a fresh map leaves the part alone
    page.wait_for_timeout(NEVER)
    assert not it.paused() and page.locator(".le-ln").count() == 7
    it.buttons()
    page.locator(".le-pp").click()
    page.evaluate("renderAll()")
    page.wait_for_timeout(NEVER)
    assert it.paused(), "and does not start what the learner has stopped"


def test_a_late_event_does_not_hide_the_buttons_of_a_stopped_part(lenta):
    it = lenta()
    page = it.enter()
    it.playing()
    it.buttons()
    page.locator(".le-pp").click()
    page.mouse.move(5, 5)
    page.evaluate("document.querySelector('.le video').dispatchEvent(new Event('playing'))")  # told after the stop
    page.wait_for_timeout(NEVER)
    assert it.paused() and page.locator(".le-paused .le-over.on .le-pp").is_visible()


def test_swipes(lenta):
    it = lenta()
    page = it.enter()
    it.playing()
    it.drag(200, 250, 205, 120)  # up on the picture: the next video, its picture at once
    page.locator(".le-ln").first.wait_for()
    it.playing()
    assert page.evaluate("document.querySelector('.le video').src").endswith(f"/{MOON}/1.mp4")
    asked = list(it.commands)
    assert asked == ["feed", "feed"]
    it.drag(200, 120, 205, 250)
    it.playing()
    assert page.evaluate("document.querySelector('.le video').src").endswith(f"/{FIRE}/1.mp4") and it.commands == asked
    it.drag(200, 700, 205, 500, ".le-text")
    page.wait_for_timeout(NEVER)
    assert page.evaluate("document.querySelector('.le video').src").endswith(f"/{FIRE}/1.mp4") and it.screen()[0] == "stories"
    it.drag(150, 600, 320, 610, ".le-text")  # sideways from anywhere: back to where the learner was
    it.wait("SCREEN === 'course'")
    page.wait_for_timeout(300)
    assert it.paused() and page.evaluate("getComputedStyle(document.querySelector('#s-stories')).display") == "none"


def test_the_settings_stay_on_the_device(lenta):
    it = lenta(done=[(FIRE, 1)])
    page = it.enter()
    it.playing()
    it.buttons()
    page.locator(".le-dots").click()
    sheet = page.locator(".le-set")
    assert sheet.locator("h2").inner_text() == DEMO.title.uz
    assert sheet.locator(".le-credit").inner_text() == text("uz", "stories.source").replace("{name}", "HSK AI · own drawing")
    parts = sheet.locator(".le-parts button")
    assert [parts.nth(n).is_disabled() for n in range(3)] == [False, False, True]
    assert parts.nth(1).get_attribute("aria-pressed") == "true"
    page.wait_for_timeout(300)
    it.shot("settings")
    for name in ("pinyin", "gloss", "tr"):
        sheet.locator(f"[data-look={name}]").click()
    sheet.locator("[data-slow='1']").click()
    assert not page.locator(".le-w small:visible, .le-w em:visible, .le-t:visible").count()
    assert page.evaluate("document.querySelector('.le video').playbackRate") == 0.75
    parts.nth(0).click()
    it.playing()
    assert page.evaluate("document.querySelector('.le video').src").endswith(f"/{FIRE}/1.mp4")
    assert page.evaluate("document.querySelector('.le video').playbackRate") == 0.75
    page.reload()
    page.wait_for_function("() => typeof MAP !== 'undefined' && MAP && MAP.units")
    it.enter()
    assert not page.locator(".le-w small:visible").count()


def test_a_single_clip_and_a_wide_one(lenta):
    it = lenta(parts=[(MOON, 1)], stories=1, height=404)
    page = it.enter()
    box = page.locator(".le-pic").bounding_box()
    assert abs(box["width"] / box["height"] - 720 / 404) < 0.03, "the whole picture, and the rest is text"
    it.shot("wide-clip")
    it.drag(200, 200, 205, 60)
    it.to_end()
    it.answer()
    page.locator(".le-to-hub").wait_for()
    assert page.locator(".le-end h2").inner_text() == NAMES[MOON][1]["uz"]
    assert page.locator(".le-go, .le-to-other, .le-end p").count() == 0, "nothing more to promise"
    it.shot("last")
    page.locator(".le-to-hub").click()
    page.locator("#s-voice .tn-hub").wait_for()


# ---------------------------------------------------------------- when something is missing

def test_no_series_asks_for_nothing(lenta):
    it = lenta(stories=0)
    it.tab("stories")
    it.page.locator("#s-stories .tn-none").wait_for()
    assert it.commands == [] and it.page.locator("script[src*='course-stories']").count() == 0
    assert it.page.locator("#nav").is_visible()


def test_no_series_of_the_level(lenta):
    it = lenta(parts=())
    it.tab("stories")
    it.page.locator("#s-stories .tn-none").wait_for()
    assert it.page.locator("#s-stories .tn-none p").inner_text() == text("uz", "stories.none")
    assert it.commands == ["feed"] and not it.page.evaluate("document.documentElement.classList.contains('le-open')")
    it.hub()


def test_the_module_does_not_load(lenta):
    it = lenta(module_ok=False)
    it.spy()
    it.tab("stories")
    again = it.page.locator("#s-stories .tn-none button")
    again.wait_for()
    assert it.page.locator("#s-stories .tn-none p").inner_text() == text("uz", "stories.failed")
    assert ["story_series", "load_failed", "stories"] in it.told()
    it.module_ok = True
    again.click()
    it.page.locator(".le-ln").first.wait_for()


def test_the_feed_fails_then_answers(lenta):
    it = lenta()
    it.fails["feed"] = [(500, "stories_unavailable")]
    it.spy()
    it.tab("stories")
    page = it.page
    page.locator(".le-retry").wait_for()
    assert page.locator(".le-over.on .le-back").count() == 1 and page.locator(".le-end h2").inner_text() == text("uz", "stories.failed")
    assert it.told() == [["story_series", "load_failed", "stories", 500]]
    it.shot("failed")
    page.locator(".le-retry").click()
    it.playing()


def test_without_the_internet_it_waits_and_goes_on_by_itself(lenta):
    it = lenta()
    it.fails["feed"] = [None]
    it.spy()
    page = it.page
    page.evaluate("Object.defineProperty(navigator, 'onLine', {configurable: true, get: () => false})")
    it.tab("stories")
    page.locator(".le-retry").wait_for()
    assert page.locator(".le-end p").inner_text() == text("uz", "voiceV8.statusOffline")
    page.evaluate("() => { delete navigator.onLine; window.dispatchEvent(new Event('online')) }")
    it.playing()
    assert not [one for one in it.told() if len(one) < 4 or one[3] != "error"], "a phone without internet is no failure of ours"


def test_the_video_does_not_open(lenta):
    it = lenta(movie=False)
    it.spy()
    it.tab("stories")
    page = it.page
    page.locator(".le-retry").wait_for()
    assert page.locator(".le-end h2").inner_text() == text("uz", "stories.videoFailed")
    assert ["story_series", "load_failed", "stories_media", "failed"] in it.told()
    assert page.locator(".le-to-other").is_visible()
    it.movie = True
    page.locator(".le-retry").click()
    it.playing()


def test_a_silent_media_host(lenta):
    it = lenta(movie="never")
    it.spy()
    it.enter()
    it.page.wait_for_timeout(2000)
    assert it.page.locator(".le-slow").count() == 1 and it.told() == []
    it.page.locator(".le-retry").wait_for(timeout=12000)
    assert it.told() == [["story_series", "load_failed", "stories_media", "failed"]]


def test_a_slow_line_is_not_a_failure(lenta):
    it = lenta(movie="never")
    it.spy()
    it.enter()
    it.page.evaluate("setInterval(() => document.querySelector('.le video').dispatchEvent(new Event('progress')), 900)")
    it.page.wait_for_timeout(13500)
    assert it.told() == [] and it.page.locator(".le-retry").count() == 0 and it.page.locator(".le-slow").count() == 1


def src(it):
    return it.page.evaluate("document.querySelector('.le video').currentSrc")


def test_the_next_part_is_whole_on_the_device_before_it_is_opened(lenta):
    it = lenta()
    page = it.enter()
    it.playing()
    page.wait_for_timeout(NEVER)
    assert it.films == [f"/{FIRE}/1.mp4"], "passing by costs only the part on the screen"
    with page.expect_request(lambda request: request.url.endswith(f"{MOON}/1.webp")):  # and what a swipe brings
        it.to(5.2)
    it.wait("document.querySelector('.le-bar').style.getPropertyValue('--here') === '100%'")
    page.wait_for_timeout(NEVER)
    assert it.films == [f"/{FIRE}/1.mp4", f"/{FIRE}/2.mp4 whole"]
    it.to_end()
    it.answer()
    it.movie = "never"  # the internet is gone
    page.evaluate("""() => { window.broke = []; document.querySelector('.le video').addEventListener('error',
        event => broke.push([event.target.error?.code, event.target.error?.message, event.target.currentSrc.slice(0, 5)])) }""")
    page.locator(".le-go").click()
    page.wait_for_timeout(1500)
    assert src(it).startswith("blob:") and it.films[2:] == [], (page.evaluate("broke"), it.blobs)
    it.playing()
    it.movie = True
    # Its copy goes away with it: back in the first part the host is asked, and nothing is kept twice.
    it.buttons()
    page.locator(".le-dots").click()
    page.locator(".le-parts [data-part='1']").click()
    it.playing()
    assert src(it) == f"{MEDIA}/{FIRE}/1.mp4"


def test_a_part_that_stands_still_goes_on_with_its_light_copy(lenta):
    it = lenta(movie="thin", left=5)
    it.spy()
    page = it.enter()
    it.playing()
    assert it.films == [f"/{FIRE}/1.mp4", f"/{FIRE}/1-light.mp4"] and it.told() == []
    it.to(5.2)
    page.wait_for_function("() => JSON.parse(localStorage.hsk_v3_lenta).light === 0")  # that one came quickly
    assert it.films[2:] == [f"/{FIRE}/2-light.mp4 whole"]
    it.movie = True
    it.to_end()
    it.answer()
    page.locator(".le-go").click()
    it.playing()
    it.to(5.2)
    page.wait_for_timeout(NEVER)
    assert it.films[3:] == [f"/{FIRE}/3.mp4 whole"], "the full copy again"


def test_a_stop_in_the_middle_goes_on_from_the_same_second(lenta):
    it = lenta()
    page = it.enter()
    it.playing()
    it.to(12)
    page.wait_for_timeout(NEVER)  # the jump itself is over
    page.evaluate("document.querySelector('.le video').dispatchEvent(new Event('waiting'))")
    page.wait_for_function("() => document.querySelector('.le video').currentSrc.includes('-light')")
    it.playing()
    assert 11.9 <= page.evaluate("document.querySelector('.le video').currentTime") < 17
    assert page.evaluate("JSON.parse(localStorage.hsk_v3_lenta).light") == 1


def test_the_second_wait_is_enough(lenta):
    it = lenta()
    page = it.enter()
    it.playing()
    for light in (False, True):
        assert ("-light" in src(it)) is False
        page.evaluate("document.querySelector('.le video').dispatchEvent(new Event('waiting'))")
        page.wait_for_timeout(700)
        assert ("-light" in src(it)) is light
        if not light:
            page.evaluate("document.querySelector('.le video').dispatchEvent(new Event('playing'))")
    it.playing()


@pytest.mark.parametrize("link", ({"saveData": True}, {"effectiveType": "3g"}))
def test_the_phone_says_that_the_line_is_thin(lenta, link):
    it = lenta()
    it.page.evaluate("link => Object.defineProperty(navigator, 'connection', {configurable: true, value: link})", link)
    it.enter()
    it.playing()
    it.to(5.2)
    it.page.wait_for_timeout(NEVER)
    # With data saver no video is loaded ahead.
    assert it.films == [f"/{FIRE}/1-light.mp4"] + ([] if "saveData" in link else [f"/{FIRE}/2-light.mp4 whole"])


def test_the_owners_own_film_names_nobody(lenta):
    it = lenta()
    it.credit = ""
    page = it.enter()
    it.playing()
    it.buttons()
    page.locator(".le-dots").click()
    assert page.locator(".le-credit").inner_text() == ""


def test_a_start_that_did_not_arrive_is_sent_again_at_the_end(lenta):
    it = lenta()
    it.fails["start"] = [(502, "bad_gateway")]
    page = it.enter()
    it.to_end()
    page.locator(".le-big").wait_for()
    assert it.commands == ["feed", "start", "start"] and it.started == {(FIRE, 1)}


def test_an_answer_that_did_not_arrive_can_be_sent_again(lenta):
    it = lenta()
    it.spy()
    page = it.enter()
    it.fails["finish"] = [(502, "bad_gateway")]
    it.to_end()
    it.answer()
    it.wait("told.length")
    assert it.told() == [["story_series", "save_unconfirmed", "stories", 502]]
    assert page.locator(".le-opts.busy").count() == 0 and page.locator(".le-go").count() == 0
    it.answer()
    page.locator(".le-go").wait_for()
    assert it.answers == [1]


# ---------------------------------------------------------------- look and access

BOXES = """() => [...document.querySelectorAll('.le button, .le input')].filter(one => {
    const box = one.getBoundingClientRect(); return box.width && getComputedStyle(one).visibility === 'visible' && !one.closest('[inert]')
}).map(one => { const box = one.getBoundingClientRect();
    return [one.className || one.textContent.slice(0, 12), box.left, box.right, box.width, box.height, one.closest('.le-text') ? 1 : 0,
        (one.getAttribute('aria-label') || one.textContent || '').trim()] })"""


def fits(it, width):
    assert it.page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for name, left, right, wide, high, in_text, label in it.page.evaluate(BOXES):
        assert left >= -0.5 and right <= width + 0.5, (name, left, right)
        assert label, name
        assert wide >= (30 if in_text else 44) - 0.5 and high >= (30 if in_text else 44) - 0.5, (name, wide, high)


@pytest.mark.parametrize("width", [320, 360, 430])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_every_size_of_a_phone(lenta, width, theme):
    it = lenta(width=width, theme=theme, lang="ru", left=1)
    page = it.enter()
    it.playing()
    fits(it, width)
    it.shot(f"size-{width}-{theme}")
    page.locator(".le-ln.on [data-word]").first.click()
    page.wait_for_timeout(300)
    fits(it, width)
    it.shot(f"size-{width}-{theme}-word")
    for chip in range(page.locator(".le-word .le-chips button").count()):
        page.locator(".le-word .le-chips button").first.click()
    page.wait_for_timeout(300)
    assert page.locator(".le-word").bounding_box()["y"] >= 50
    fits(it, width)
    page.evaluate("NavBack.goBack()")
    it.buttons()
    page.locator(".le-dots").click()
    page.wait_for_timeout(300)
    fits(it, width)
    it.shot(f"size-{width}-{theme}-settings")
    page.locator(".le-set .le-x").click()
    it.to_end()
    fits(it, width)
    assert page.locator(".le-end").evaluate("end => end.scrollHeight <= end.clientHeight + 1"), "the check needs no scrolling"
    it.answer()
    page.locator(".le-go").click()
    page.locator(".le-end:not([hidden]) :is(.le-pro, .le-opts)").first.wait_for() if it.left == 0 and (FIRE, 2) not in it.started else None
    fits(it, width)
    it.shot(f"size-{width}-{theme}-after")


@pytest.mark.parametrize("size", [(667, 375), (844, 390), (1024, 768), (1440, 900)])
def test_a_wide_screen_puts_the_text_beside_the_picture(lenta, size):
    it = lenta(lang="ru")
    page = it.page
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.evaluate("App.show('stories')")
    page.locator(".le-ln").first.wait_for()
    it.playing()
    picture, words = page.locator(".le-pic").bounding_box(), page.locator(".le-text").bounding_box()
    assert picture["x"] + picture["width"] <= words["x"] + 1 and words["width"] >= 270
    assert picture["height"] <= size[1] + 1 and abs(picture["width"] / picture["height"] - 720 / 608) < 0.03
    fits(it, size[0])
    page.locator(".le-ln.on [data-word]").first.click()
    page.wait_for_timeout(300)
    sheet = page.locator(".le-word").bounding_box()
    assert sheet["x"] >= picture["x"] + picture["width"] - 1 and sheet["y"] >= 0
    fits(it, size[0])
    it.shot(f"wide-{size[0]}")


def test_a_keyboard_and_a_screen_reader(lenta):
    it = lenta()
    page = it.enter()
    it.playing()
    assert page.locator("#s-stories h1").inner_text() == text("uz", "nav.stories")
    names = page.locator(".le-over button").evaluate_all("all => all.map(one => one.getAttribute('aria-label'))")
    assert names == [json.loads((quests.STATIC.parents[1] / "localization/ui/uz/common.json").read_text(encoding="utf-8"))
                     ["messages"]["action.back"], text("uz", "voicePage.settings"), text("uz", "stories.play")]
    assert page.locator(".le-ln[aria-current=true]").count() == 1
    word = page.locator(".le-ln.on [data-word]").first
    word.focus()
    page.keyboard.press("Enter")
    sheet = page.locator(".le-word")
    assert (sheet.get_attribute("role"), sheet.get_attribute("aria-modal")) == ("dialog", "true")
    assert page.locator(".le-main").evaluate("main => main.inert")
    page.keyboard.press("Escape")
    it.playing()
    assert word.evaluate("one => document.activeElement === one") and not page.locator(".le-main").evaluate("main => main.inert")
    it.to_end()
    assert page.evaluate("[document.activeElement.className, document.activeElement.getAttribute('aria-label')]") == ["le-end", "热"]
    page.keyboard.press("Escape")
    it.wait("SCREEN === 'course'")


def test_movement_only_for_those_who_want_it(lenta):
    it = lenta()  # reduced motion
    page = it.enter()
    it.playing()
    page.locator(".le-ln.on [data-word]").first.click()
    assert page.locator(".le-word").evaluate("one => getComputedStyle(one).transitionDuration") == "0s"
    page.evaluate("NavBack.goBack()")
    it.drag(200, 250, 205, 120)
    assert page.locator(".le-next").is_hidden()


# ---------------------------------------------------------------- the dictionary

def dictionary(it):
    it.hub()
    it.page.locator("#m-dict").click()
    page = it.page.frame_locator("#resource-dict iframe")
    page.locator("#list .row").first.wait_for()
    return page


def test_saved_words_in_the_dictionary(lenta):
    it = lenta(lang="ru")
    it.saved = ["妖怪", "热"]
    page = dictionary(it)
    star = page.locator("#saved-only")
    star.wait_for()
    assert star.get_attribute("aria-label") == text("ru", "dictionaryPage.saved") and page.locator("#hero-title").inner_text() == text("ru", "dictionaryPage.title")
    star.click()
    assert page.locator("#list .row .h").all_inner_texts() == ["妖怪", "热"] and page.locator("#count").inner_text() == "2"
    assert page.locator("#hero-title").inner_text() == text("ru", "dictionaryPage.saved")
    it.shot("dictionary-saved")
    page.locator("#list .row").first.click()
    assert page.locator("#detail-level").is_hidden() and page.locator("#detail-pinyin").inner_text() == "yāoguài" and page.locator("#detail-meaning").inner_text() == "чудище"
    keep = page.locator("#keep-word")
    assert keep.get_attribute("aria-pressed") == "true"
    it.shot("dictionary-word")
    keep.click()
    it.wait("document.querySelector('.toast.on, #toast.on')")
    assert it.saved == ["热"] and keep.get_attribute("aria-pressed") == "false"
    # Back to the list, then to all the words: a new word is saved from its card.
    it.page.evaluate("RESOURCE.back()")
    assert page.locator("#list .row .h").all_inner_texts() == ["热"]
    star.click()
    page.locator("#search").fill("学校")
    page.locator("#list .row").first.click()
    it.fails["words"] = [(409, "saved_words_full")]
    keep.click()
    it.page.locator(".toast", has_text=text("ru", "stories.full")).wait_for()
    assert keep.get_attribute("aria-pressed") == "false" and it.saved == ["热"]
    keep.click()
    it.wait("true")
    page.locator("#keep-word[aria-pressed=true]").wait_for()
    # A word saved elsewhere is there when the dictionary opens again.
    it.page.evaluate("RESOURCE.close()")
    it.saved.insert(0, "你")
    it.page.locator("#m-dict").click()
    it.page.wait_for_timeout(NEVER)
    it.page.evaluate("RESOURCE.back()")
    page.locator("#search").fill("")
    star.click()
    assert page.locator("#list .row .h").all_inner_texts()[0] == "你"


def test_nothing_saved_yet_and_another_account(lenta):
    it = lenta()
    page = dictionary(it)
    page.locator("#saved-only").click()
    assert text("uz", "dictionaryPage.savedEmptySub") in page.locator("#list .empty").inner_text()
    it.saved = ["热"]
    it.page.evaluate("RESOURCE.close(); window.localUserScope = () => 'another'")
    it.fails["words"] = [(401, "story_auth_required")]
    it.page.locator("#m-dict").click()
    page.locator("#saved-only").wait_for(state="hidden")
    assert page.locator("#list .row").count() > 3, "the first account's list is gone"


def test_without_lenta_the_dictionary_is_as_before(lenta):
    it = lenta(training=None)
    it.page.evaluate("App.openDict()")
    page = it.page.frame_locator("#resource-dict iframe")
    page.locator("#list .row").first.wait_for()
    page.locator("#list .row").first.click()
    it.page.wait_for_timeout(NEVER)
    assert page.locator("#keep-word").is_hidden() and page.locator("#saved-only").is_hidden() and it.commands == []
