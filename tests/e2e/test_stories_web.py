"""Lenta on both learner web hosts: the real page and module, a mocked server that answers in the
shapes of app/services/story_series_service.py, and a small real video.

`QUESTS_REVIEW_DIR` keeps the screenshots and a film of the feed that goes on by itself; `STORY_REVIEW_VIDEO` and `STORY_REVIEW_POSTER` show them with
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
         "window": "daily", "reset_at": "2099-12-26T19:00:00Z", "reason": "daily_limit",
         "error": "free_feature_limit_reached",
         "paywall": {"surface": "practice", "checkout_allowed": True, "plan_hint": "3_months"}}
OFFER = {"door": "story_part", "offer": "trial", "opens_at": "2099-12-26T19:00:00Z", "free_path": "wait",
         "back_to": "stories", "practice": True}


def in_pieces(gap=300_000):
    """The small video as a long one that a page can play piece by piece: empty bytes between its clusters of five seconds."""
    film, at, out = (FIXTURES / "story_part.webm").read_bytes(), 48, b""

    def number(i, whole=False):
        size = 9 - film[i].bit_length()
        value = int.from_bytes(film[i:i + size], "big")
        return (value if whole else value & ~(1 << 7 * size)), size

    out += film[:40] + b"\x01" + b"\xff" * 7  # the length of the whole is not said
    while at < len(film):
        name, first = number(at, whole=True)
        long, second = number(at + first)
        end = at + first + second + long
        if name in (0x1549A966, 0x1654AE6B, 0x1F43B675):  # what it is, its tracks, its clusters
            out += film[at:end]
        if name == 0x1F43B675:
            out += b"\xec" + (gap - 9 | 1 << 56).to_bytes(8, "big") + bytes(gap - 9)
        at = end
    return out


#: The page asks for H.264 in pieces; the small video of the tests is another kind.
SAME_KIND = """() => { const own = 'video/webm; codecs="vp8,vorbis"', of = kind => kind.includes('avc1') ? own : kind;
    const can = MediaSource.isTypeSupported.bind(MediaSource), add = MediaSource.prototype.addSourceBuffer;
    MediaSource.isTypeSupported = kind => can(of(kind)); MediaSource.prototype.addSourceBuffer = function (kind) { return add.call(this, of(kind)) };
    return can(own) }"""


def text(lang, key):
    found = json.loads((quests.STATIC.parents[1] / f"localization/ui/{lang}/course.json").read_text(encoding="utf-8"))
    return found["messages"][key]


class Lenta(Course):
    """A learner in front of two series: three parts and two parts, all made of the demo part."""

    def __init__(self, browser, host, *, left=2, parts=((FIRE, 3), (MOON, 2)), done=(), new=("担心",), due=("热",),  # noqa: F811
                 offer=None, stories=2, movie=True, module_ok=True, height=608, flow=False, **kwargs):
        self.left, self.parts, self.new, self.due = left, dict(parts), new, due
        self.offer, self.movie, self.module_ok, self.height = offer, movie, module_ok, height
        self.started, self.finished = set(done), set(done)
        self.saved, self.asked, self.lookups, self.answers = [], [], {}, []
        self.commands, self.fails, self.trials, self.sounds = [], {}, [], []
        self.ask_steps = ["processing", "done"]
        self.films, self.credit = [], "HSK AI · own drawing"  # the videos the page has asked for
        self.blobs, self.flow, self.pieces = [], in_pieces() if flow else b"", []  # what the page has asked for in pieces
        self.feedback, self.asks, self.silent, self.prices = [], False, False, []
        self.gone, self.places, self.glances = set(), {}, []  # swiped away; closed in the middle; what the page has told of them
        kwargs.setdefault("training", {"stories": stories, "recognition": 12})
        super().__init__(browser, host, **kwargs)

    # ---------- the server
    def part(self, series, n):
        zh, title = NAMES.get(series, (DEMO.zh, DEMO.title.model_dump()))
        piece = DEMO.parts[0].model_copy(update={
            "n": n, "hidden": False, "seconds": 31.0, "height": self.height, "video": f"{series}/{n}.mp4",
            "light": f"{series}/{n}-light.mp4", "poster": f"{series}/{n}.webp",
            **({"flow": f"{series}/{n}-flow.mp4", "flow_light": f"{series}/{n}-light-flow.mp4"} if self.flow else {})})
        item = DEMO.model_copy(update={"id": series, "zh": zh, "title": story_content.Text(**title), "parts": [piece]})
        return item, piece

    def next(self, series):
        return next((n for n in range(1, self.parts[series] + 1) if (series, n) not in self.finished), None)

    def away(self, series):
        """Swiped away before its end: it waits behind everything and does not come by itself."""
        return (series, self.next(series)) in self.gone

    def feed(self, body):
        order = [body["series"]] if body.get("series") else []
        order += sorted((one for one in self.parts if one not in order), key=self.away)
        layers, left, words = [], self.left, set()
        if order:
            first = body.get("part") or self.next(order[0]) or 1
            for n in range(first, min(first + 1, self.parts[order[0]]) + 1):
                known = (order[0], n) in self.started
                place = self.places.get((order[0], n))
                layers.append({**story_content.layer(
                    *self.part(order[0], n), body["language"], MEDIA, closed=not known and left == 0), **({"place": place} if place else {})})
                words |= set(layers[-1]["words"])
                if not known and left:
                    left -= 1
        return {"ok": True, "limit": self.spent() if self.left == 0 else {**LIMIT, "ok": True, "allowed": True, "remaining": self.left},
                "saved": sorted(words & set(self.saved)), "new": sorted(words & set(self.new)),
                "due": sorted(words & set(self.due)), "parts": layers, "series": [{
                    "series": one, "zh": self.part(one, 1)[0].zh, "title": getattr(self.part(one, 1)[0].title, body["language"]),
                    "next": self.next(one), "parts": list(range(1, self.parts[one] + 1)),
                    "poster": f"{MEDIA}/{one}/{self.next(one) or 1}.webp", "ratio": story_content.ratio(self.part(one, 1)[1]),
                    "credit": self.credit, "left": self.away(one),
                    "done": [n for n in range(1, self.parts[one] + 1) if (one, n) in self.finished]} for one in order]}

    def spent(self):
        return {**LIMIT, **({"offer": self.offer} if self.offer else {})}

    def start(self, body):
        at, last = (body["series"], body["part"]), {}
        if at not in self.started:
            if self.left == 0:
                return self.spent()
            self.started.add(at)
            self.left = self.left and self.left - 1
            last = {"limit": self.spent()} if self.left == 0 else {}
        _, piece = self.part(*at)
        shown = [piece.check[1], piece.check[0], piece.check[2]]
        return {"ok": True, **story_content.films(piece, MEDIA), "answered": at in self.finished, "remaining": self.left, **last,
                "check": {"word": piece.check[0], "options": [getattr(piece.words[one].g, body["language"]) for one in shown],
                          "right": 1}}

    def finish(self, body):
        self.finished.add((body["series"], body["part"]))
        self.answers.append(body.get("answer"))
        self.lookups = body.get("lookups")
        n = body["part"] + 1
        return {"ok": True, "correct": body.get("answer") == 1, "right": 1, "next": n if n <= self.parts[body["series"]] else None}

    def seen(self, body):
        for one in body["parts"]:
            at = (one["series"], one["part"])
            self.glances.append((*at, one["seconds"], one.get("place")))
            if at not in self.finished and "place" in one:
                self.places[at] = one["place"]
            elif at not in self.finished:
                self.places.pop(at, None)
                self.gone.update({at} & self.started)
        return {"ok": True}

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
            if command != "seen":  # nobody waits for it, so it comes at any moment
                self.commands.append(command)
            if self.fails.get(command):
                status = self.fails[command].pop(0)
                if status is None:
                    route.abort()
                else:
                    route.fulfill(status=status[0], json={"ok": False, "error": status[1], **(status[2] if len(status) > 2 else {})})
                return
            if self.silent:
                return
            answer = getattr(self, command)({**body, "language": self.lang})
            route.fulfill(status=200 if answer["ok"] else 403, json=answer)
        elif "/pwa/feedback/ordinary/" in url.path:
            step, body = url.path.rsplit("/", 1)[-1], json.loads(route.request.post_data)
            self.feedback.append((step, body))
            bot = {key.removeprefix("texts."): said for key, said in json.loads((quests.STATIC.parents[1] /
                   f"localization/ui/{self.lang}/bot.json").read_text(encoding="utf-8"))["messages"].items()}
            self.feedback_texts = bot

            def said(side):  # every answer of the catalog, and «Other» of the ordinary question
                own = f"feedback_{side}_stories_"
                return [{"code": key.removeprefix(own), "label": label} for key, label in bot.items() if key.startswith(own)] + [
                    {"code": "other", "label": bot[f"feedback_{side}_other"]}]
            route.fulfill(json={"ok": True, "ordinary": {
                "feedback_id": 7, "presentation": "bot", "paid": False, "topic": "stories", "prompt": bot["feedback_stories_liked_q"],
                "questions": {"liked": bot["feedback_stories_liked_q"], "disliked": bot["feedback_stories_disliked_q"]},
                "choices": {"liked": said("like"), "disliked": said("dislike"), "liked_sub": {}, "disliked_detail_required": ["other"]},
                "dismiss_label": "×"} if self.asks else None} if step == "prepare" else {"ok": True})
        elif "course-stories" in url.path and not self.module_ok:
            route.abort()
        elif url.path.startswith("/audio/words/") or url.path == "/api/v3/tts":
            self.sounds.append(url.path)
            route.fulfill(status=404, body="")
        elif url.path == "/iphone-pwa/dictionary":
            route.fulfill(path=str(quests.STATIC / "hsk-lugat.html"), content_type="text/html")
        elif url.path in ("/api/subscription-miniapp/overview", "/api/v3/pwa/subscription/overview"):
            self.prices.append(json.loads(route.request.post_data)["source"])
            if not self.silent:
                route.fulfill(json={"ok": True, "lava": {"mode": "both", "plans": [
                    {"plan_type": "1_month", "amount": "10.00", "currency": "USD"},
                    {"plan_type": "12_months", "amount": "90.00", "currency": "USD"}]}})
        elif url.path.endswith("/trial/start"):
            self.trials.append(route.request.headers.get("x-hsk-offer-door"))
            self.left = None
            route.fulfill(json={"ok": True, "ends_at": "2026-12-29T10:00:00Z"})
        else:
            super().serve(route)

    def media(self, route, path, whole=False):
        if "-flow" in path:
            start, end = (int(one) for one in route.request.headers["range"][6:].split("-"))
            self.pieces.append((path, start, end + 1 - start))
            if self.movie == "refused":
                route.abort()
            elif self.movie != "never":
                part = self.flow[start:end + 1]
                route.fulfill(status=206 if part else 416, body=part, headers={"Content-Type": "video/mp4", "Access-Control-Allow-Origin": "*"})
            return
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
        """The part goes, and the page has heard of it: on a busy machine the event comes later than the state."""
        self.page.wait_for_function("""() => { const v = document.querySelector('.le video');
            return v && !v.paused && v.readyState > 2 && !document.querySelector('.le').classList.contains('le-paused') }""")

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

    def drag(self, x0, y0, x1, y1, where=".le-pic", hold=False):
        """One finger, as touch and pointer events of the page. ``hold``: slowly, and it stays down."""
        self.page.evaluate("""async ([where, x0, y0, x1, y1, hold]) => {
            const node = document.querySelector(where), steps = 6;
            const touch = (x, y) => ({identifier: 7, target: node, clientX: x, clientY: y});
            const fire = (kind, pointer, x, y) => {
                node.dispatchEvent(new PointerEvent(pointer, {bubbles: true, cancelable: true, pointerId: 7, pointerType: 'touch', clientX: x, clientY: y}));
                // A plain event with the fields of a touch: WebKit on a computer cannot construct a real one.
                node.dispatchEvent(Object.assign(new Event(kind, {bubbles: true, cancelable: true}),
                    {touches: kind === 'touchend' ? [] : [touch(x, y)], changedTouches: [touch(x, y)]}));
            };
            fire('touchstart', 'pointerdown', x0, y0);
            for (let i = 1; i <= steps; i++) {
                fire('touchmove', 'pointermove', x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps);
                if (hold) await new Promise(done => setTimeout(done, 30));
            }
            window.lift = () => fire('touchend', 'pointerup', x1, y1);
            if (!hold) lift();
        }""", [where, x0, y0, x1, y1, hold])

    def series(self, series, part=1):
        """The page has turned and stands. The video itself may play from the device."""
        self.wait(f"document.querySelector('.le video').poster.endsWith('/{series}/{part}.webp') && document.querySelector('.le video').src"
                  " && document.querySelector('.le-come').hidden && !document.querySelector('.le-loading')")

    def page_at(self):
        return self.page.evaluate("[document.querySelector('.le-main').getBoundingClientRect().top, document.querySelector('.le-come').hidden]")

    def buttons(self):
        """The mouse over the picture, like a tap of a finger, brings Back, stop and settings."""
        self.page.mouse.move(5, 5)
        self.page.locator(".le-pic").hover(position={"x": 60, "y": 150})
        self.page.locator(".le-over.on").wait_for()

    def buttons_stay(self):
        self.page.wait_for_timeout(2600)
        assert self.page.locator(".le-back").is_visible() and self.page.locator(".le-last button").last.is_visible()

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
    assert sorted(it.commands) == ["feed", "feed", "start"], "counted, and the text of the video that a swipe brings"
    box = page.locator(".le-text").bounding_box()
    line = page.locator(".le-ln.on").bounding_box()
    assert box["y"] <= line["y"] and line["y"] + line["height"] <= box["y"] + box["height"], "the text follows the voice"
    it.shot("line")
    page.locator(".le-ln.on [data-word='担心']").click()
    page.locator(".le-word.on .le-m p").wait_for()
    it.shot("word")
    page.locator(".le-dim").click(position={"x": 20, "y": 20})
    it.to_end()
    assert sorted(it.commands) == ["feed", "feed", "start"], "the next part came with the first answer"
    options = page.locator(".le-end .le-opts button")
    assert page.locator(".le-big").inner_text() == "热" and page.locator(".le-end p").inner_text() == text(lang, "stories.which")
    assert options.count() == 3
    assert options.evaluate_all("all => all.map(one => getComputedStyle(one).textAlign)") == ["center"] * 3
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
    assert sorted(it.commands) == ["feed", "feed", "finish", "start"], "the next part was already here"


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


#: What the page asks of the Pro window, in place of the window.
PRO_SPY = "window.pro = []; window.openLimitPro = (...all) => { pro.push(all) }; 0"


def test_the_day_is_spent(lenta):
    it = lenta(left=0, done=[(FIRE, 1)])
    it.page.evaluate(PRO_SPY)
    page = it.enter()
    it.wait("window.pro.length")
    page.wait_for_timeout(NEVER)
    assert it.commands == ["feed", "start"], "the server hears of it, once"
    assert page.evaluate("pro.map(all => all[0])") == ["v3_story_limit"], "the window of every other limit, once"
    # Under the window stays the part that waits, with the way to the watched ones and no other offer.
    assert page.locator(".le-end h2").inner_text() == text("uz", "stories.limit")
    assert page.locator(".le-end p").inner_text() == text("uz", "stories.tomorrow")
    assert page.locator(".le-end button").count() == 1
    assert f"/{FIRE}/2.webp" in page.evaluate("getComputedStyle(document.querySelector('.le-pic')).backgroundImage"), "an iPhone has no other picture"
    assert not page.locator(".le-skip:visible").count(), "nothing plays here, so there is nothing to skip"
    it.shot("limit")
    # The same page does not ask again; the next part that is asked for does.
    page.evaluate("App.show('course')")
    it.tab("stories")
    page.wait_for_timeout(NEVER)
    assert page.evaluate("pro.length") == 1
    page.keyboard.press("ArrowDown")
    it.wait("window.pro.length === 2")
    page.locator(".le-again").click()
    it.playing()
    assert page.evaluate("document.querySelector('.le video').src").endswith("/1.mp4")


def test_pro_opens_the_part_it_stopped_at(lenta):
    it = lenta(left=0)
    it.page.evaluate("window.openLimitPro = (source, leave, paid) => { window.paid = paid }; 0")
    page = it.enter()
    it.wait("!!window.paid")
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
    sheet = page.locator("#hsk-pro-offer .po-sheet")
    sheet.wait_for()
    said = sheet.inner_text()
    assert text(lang, "stories.limit") in said and text(lang, "proOffer.story") in said
    assert text(lang, "proOffer.lesson") not in said and text(lang, "proOffer.title") not in said
    page.wait_for_timeout(NEVER)
    it.shot("offer")
    sheet.locator(".po-go").click()
    it.playing()
    assert it.trials == ["story_part"] and it.commands[-1] == "feed"


@pytest.mark.parametrize("offer", [None, OFFER, {**OFFER, "offer": "price"}])
def test_the_limit_window_is_ready_before_the_video_ends(lenta, offer):
    it = lenta(left=1, offer=offer)
    if it.host == "pwa":  # there the server puts it into the page
        for name in ("hsk-subscription-presentation", "iphone-pwa-inline-pro"):
            it.page.add_script_tag(path=str(quests.STATIC / f"course_v3_data/{name}.js"))
    page = it.enter()
    it.playing()
    page.evaluate("window.asked = []; const ready = storyLimitReady; window.storyLimitReady = limit => { asked.push(limit.remaining); ready(limit) }; 0")
    assert not page.evaluate("!!window.HskProOffer")
    it.to(5.2)
    it.wait("window.asked.length")
    assert not page.evaluate("document.querySelector('.le video').ended")
    if offer:
        it.wait("window.HskProOffer")
    # From here the server is silent, and the window opens all the same.
    it.to_end()
    it.answer()
    page.locator(".le-go").wait_for()
    it.wait("!document.querySelector('.le-end p')")
    it.silent = True
    window = "#hsk-pro-offer" if offer else "#hsk-inline-pro:not([hidden]) button.hip-plan"  # with its prices
    assert it.prices == ([] if (offer or {}).get("offer") == "trial" else ["v3_story_limit"])
    # In frames, not in milliseconds: it opens inside the tap itself, and how long that takes is up to the machine (a busy one: 120-150 ms).
    frames, took = page.evaluate("""async window => { const from = performance.now(); let frames = 0; document.querySelector('.le-go').click();
        while (!document.querySelector(window) && frames < 200) { await new Promise(requestAnimationFrame); frames += 1 }
        return [frames, performance.now() - from] }""", window)
    assert frames <= 2, (frames, took)
    assert page.locator(".le-end .le-spin").count() == 0
    page.wait_for_timeout(NEVER)
    it.shot(f"ready-{(offer or {}).get('offer')}")
    page.evaluate("NavBack.goBack()")
    it.wait(f"!document.querySelector('{window}')")
    assert page.locator(".le-end h2").inner_text() == text("uz", "stories.limit")


def test_pro_from_another_device_opens_the_part_under_the_window(lenta):
    it = lenta(left=1, offer=OFFER)
    page = it.enter()
    it.to_end()
    it.answer()
    page.locator(".le-go").wait_for()
    it.left = None
    page.locator(".le-go").click()
    page.locator("#hsk-pro-offer").wait_for()
    it.series(FIRE, 2)
    page.wait_for_timeout(NEVER)
    assert it.paused(), "nothing plays under the window"
    page.locator("#hsk-pro-offer .po-later").click()
    page.locator(".le-end").wait_for(state="hidden")
    page.locator(".le-pp").click()
    it.playing()


def test_access_from_another_place_of_the_app_is_noticed(lenta):
    it = lenta(left=0)
    it.page.evaluate(PRO_SPY)
    page = it.enter()
    it.wait("window.pro.length")
    page.evaluate("App.show('course')")
    it.left = None
    page.evaluate("MAP.user.state = 'PRO_ACTIVE'")
    it.tab("stories")
    it.playing()
    assert page.evaluate("pro.length") == 1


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


def test_at_the_end_the_sign_plays_the_part_once_more(lenta):
    it = lenta()
    page = it.enter()
    it.playing()

    def sign():
        return page.evaluate("[...document.querySelectorAll('.le-pp span')].filter(one => getComputedStyle(one).display !== 'none').map(one => one.className).join()")
    assert sign() == "le-b"
    it.buttons()
    page.locator(".le-pp").click()
    assert (sign(), page.locator(".le-pp").get_attribute("aria-label")) == ("le-a", text("uz", "stories.play"))
    page.locator(".le-pp").click()
    it.to_end()
    assert (sign(), page.locator(".le-pp").get_attribute("aria-label")) == ("le-c", text("uz", "repeat"))
    it.shot("again")
    page.locator(".le-pp").click()
    it.playing()
    assert page.evaluate("document.querySelector('.le video').currentTime") < 5 and page.locator(".le-end").is_hidden()
    assert (sign(), page.locator(".le-pp").get_attribute("aria-label")) == ("le-b", text("uz", "stories.play"))
    it.to_end()
    it.answer(1)
    page.locator(".le-go").click()
    it.playing()
    assert sign() == "le-b"


def test_leaving_lenta_asks_what_was_good_and_bad_in_the_existing_dialog(lenta):
    it = lenta()
    it.asks = True
    page = it.enter()
    it.playing()
    it.buttons()
    page.locator(".le-back").click()
    dialog = page.locator("#hsk-pwa-feedback-root .hsk-pwa-feedback-card")
    if it.host == "telegram":  # there the bot asks in the chat
        page.wait_for_timeout(1500)
        assert it.feedback == [] and dialog.count() == 0
        return
    dialog.wait_for()
    said, close, back = it.feedback_texts, dialog.locator(".hsk-pwa-feedback-close"), dialog.locator(".hsk-pwa-feedback-navback")
    assert it.feedback == [("prepare", {"context": {"kind": "stories", "level": it.feedback[0][1]["context"]["level"]}, "presentation": "bot", "topics": ["stories"]})]
    assert said["feedback_stories_liked_q"] in dialog.inner_text() and dialog.locator('[role="radio"]').count() == 8
    assert (close.is_visible(), back.is_visible()) == (True, False), "one way out in the header"
    it.shot("feedback-liked")
    dialog.get_by_text(said["feedback_like_stories_story"]).click()
    dialog.get_by_text(said["feedback_stories_disliked_q"]).wait_for()
    assert (close.is_visible(), back.is_visible()) == (False, True) and dialog.locator('[role="radio"]').count() == 10
    it.shot("feedback-disliked")
    page.set_viewport_size({"width": 320, "height": 568})  # on the smallest phone every answer can be reached
    own = dialog.get_by_text(said["feedback_dislike_other"])
    own.scroll_into_view_if_needed()
    it.shot("feedback-320")
    own.click()
    dialog.locator("textarea").fill("Ovozi past")
    it.shot("feedback-own-words")
    page.locator("#hsk-pwa-feedback-submit").click()
    page.locator('.hsk-pwa-feedback-card[data-stage="sent"]').wait_for()  # the thanks do not wait for the server
    page.wait_for_function("() => document.querySelector('#hsk-pwa-feedback-root').hidden")
    step, body = it.feedback[-1]
    assert step == "submit" and (body["liked_code"], body["disliked_code"], body["disliked_detail_text"]) == ("story", "other", "Ovozi past")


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
    it.series(MOON)
    it.playing()
    asked = list(it.commands)
    assert asked == ["feed", "feed"]
    it.drag(200, 120, 205, 250)
    it.series(FIRE)
    it.playing()
    assert it.commands == asked
    # A text that can still scroll this way scrolls; at its start or end it turns the page like the picture.
    it.drag(200, 700, 205, 500, ".le-text")
    page.wait_for_timeout(NEVER)
    assert src(it).endswith(f"/{FIRE}/1.mp4") and it.screen()[0] == "stories" and it.page_at() == [0, True]
    page.locator(".le-text").evaluate("one => { one.scrollTop = 0 }")
    it.drag(200, 500, 205, 700, ".le-text")
    page.wait_for_timeout(NEVER)
    assert src(it).endswith(f"/{FIRE}/1.mp4") and it.page_at() == [0, True], "nothing was there before the first one"
    page.locator(".le-text").evaluate("one => { one.scrollTop = one.scrollHeight }")
    it.drag(200, 700, 205, 500, ".le-text")
    it.series(MOON)
    page.locator(".le-text").evaluate("one => { one.scrollTop = 0 }")
    it.drag(200, 500, 205, 700, ".le-text")
    it.series(FIRE)
    it.playing()
    it.drag(150, 600, 320, 610, ".le-text")  # sideways from anywhere: back to where the learner was
    it.wait("SCREEN === 'course'")
    page.wait_for_timeout(300)
    assert it.paused() and page.evaluate("getComputedStyle(document.querySelector('#s-stories')).display") == "none"


def test_the_page_follows_the_finger(lenta):
    it = lenta(motion="no-preference")
    page = it.enter()
    it.playing()
    it.drag(200, 400, 203, 320, hold=True)
    top, hidden = it.page_at()
    assert -80 <= top <= -50 and not hidden, "under the finger"
    come = page.locator(".le-come").bounding_box()
    assert abs(come["y"] - (top + page.locator(".le-main").bounding_box()["height"])) < 1.5, "the next one right behind it"
    assert page.locator(".le-come img").get_attribute("src").endswith(f"/{MOON}/1.webp") and not it.paused()
    it.shot("turning")
    it.page.wait_for_timeout(120)
    page.evaluate("lift()")
    it.wait("document.querySelector('.le-come').hidden")
    assert src(it).endswith(f"/{FIRE}/1.mp4") and it.page_at() == [0, True], "a short pull changes nothing"
    it.drag(200, 500, 203, 300, hold=True)
    page.evaluate("lift()")
    it.series(MOON)
    it.playing()
    assert it.page_at() == [0, True]
    it.drag(200, 450, 203, 500)  # thrown
    it.series(FIRE)


def last(it):
    """The place of the video says that nothing new is left; the names of its buttons."""
    it.wait("document.querySelector('.le-none .le-last h2') && document.querySelector('.le-come').hidden")
    box, words = it.page.locator(".le-pic").bounding_box(), it.page.locator(".le-last .le-no")
    assert words.locator("h2").inner_text() == text(it.lang, "stories.nomore")
    for one in [words.locator("h2"), *words.locator("button").all()]:
        at = one.bounding_box()
        assert at["y"] >= box["y"] and at["y"] + at["height"] <= box["y"] + box["height"], "in the place of the video"
    assert it.page.evaluate("!document.querySelector('.le video').getAttribute('src')")
    assert not it.page.locator(".le-ask:visible, .le-pp:visible, .le-ln, .le-end:visible").count()
    return words.locator("button").all_inner_texts()


def up(it):
    it.drag(200, 250, 205, 120)


def down(it):
    it.drag(200, 120, 205, 250)


def test_a_swipe_brings_the_next_part_of_another_series_and_never_a_watched_one(lenta):
    it = lenta(left=None, parts=((FIRE, 3), (MOON, 2), ("easy-tea", 1)), done=[(MOON, 1), ("easy-tea", 1)])
    page = it.enter()
    it.playing()
    it.to_end()
    it.answer()
    page.locator(".le-go").wait_for()
    up(it)
    it.series(MOON, 2)  # its own next part, not the watched first one
    it.playing()
    up(it)
    it.series(FIRE, 2)  # nothing of the watched series; the first one goes on behind the part watched just now
    it.playing()
    it.to_end()
    up(it)  # the question is left without an answer, and the part is watched all the same
    it.series(FIRE, 3)
    page.wait_for_timeout(NEVER)
    assert it.answers == [1, None] and (FIRE, 2) in it.finished
    down(it)
    it.series(FIRE, 2)  # back the way the learner came
    down(it)
    it.series(MOON, 2)
    up(it)
    it.series(FIRE, 2)
    up(it)
    it.series(FIRE, 3)


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_nothing_new_is_left(lenta, lang):
    it = lenta(left=None, lang=lang, parts=((FIRE, 2), (MOON, 1)), done=[(FIRE, 1), (FIRE, 2)], motion="no-preference")
    page = it.enter()
    it.playing()
    assert src(it).endswith(f"/{MOON}/1.mp4")
    it.drag(200, 500, 203, 300, hold=True)  # under the finger the page says it already
    assert page.locator(".le-come h2").inner_text() == text(lang, "stories.nomore")
    it.shot("last-coming")
    page.evaluate("lift()")
    assert last(it) == [text(lang, "stories.next"), text(lang, "stories.again")]
    it.shot("last-with-more")
    up(it)
    page.wait_for_timeout(NEVER)
    assert it.page_at() == [0, True] and page.locator(".le-none").count() == 1, "there is nothing after it"
    down(it)
    it.series(MOON, 1)
    up(it)
    last(it)
    page.locator(".le-last .le-go").click()
    it.playing()
    assert src(it).endswith(f"/{MOON}/1.mp4")
    it.to_end()
    it.answer()
    assert last(it) == [text(lang, "stories.again")], "after the last question of the last film"
    it.shot("last")
    it.buttons_stay()
    page.locator(".le-last .le-again").click()
    it.series(FIRE, 1)  # from the beginning
    it.playing()
    it.to_end()
    it.answer()
    page.locator(".le-go").click()
    it.series(FIRE, 2)  # a watched film goes on in its order too
    up(it)
    it.series(MOON, 1)
    up(it)
    assert last(it) == [text(lang, "stories.again")]


def test_everything_was_watched_before(lenta):
    it = lenta(parts=((FIRE, 2), (MOON, 1)), done=[(FIRE, 1), (FIRE, 2), (MOON, 1)])
    it.tab("stories")
    assert last(it) == [text("uz", "stories.again")]
    assert it.commands == ["feed"] and not it.films
    it.page.locator(".le-back").click()
    it.wait("SCREEN === 'course'")
    it.parts["new-film"] = 2  # a film comes out meanwhile
    it.tab("stories")
    it.playing()
    assert src(it).endswith("/new-film/1.mp4") and it.commands == ["feed", "feed", "feed"]


def test_a_late_answer_of_the_server_does_not_bring_a_watched_part_back(lenta):
    it = lenta(left=None, parts=((FIRE, 2), (MOON, 1)))
    page = it.enter()
    it.fails["finish"] = [None] * 9
    it.to_end()
    up(it)
    it.series(MOON, 1)  # its feed still calls the first film unwatched
    it.playing()
    assert (FIRE, 1) not in it.finished
    up(it)
    it.series(FIRE, 2)
    page.locator(".le-ln").first.wait_for()


# ---------------------------------------------------------------- it goes on by itself, and nothing comes back (the owner, 2027-01-02)

#: Where the page and the one that comes stand, in every frame.
WATCH_THE_TURN = """() => { window.turns = []; (function look() {
    const top = one => document.querySelector(one).getBoundingClientRect().top;
    turns.push([top('.le-main'), document.querySelector('.le-come').hidden ? null : top('.le-come')]); requestAnimationFrame(look) })() }"""
HIDE = """() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true}); document.dispatchEvent(new Event('visibilitychange')) }"""
SHOW = "() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')) }"


@pytest.mark.parametrize("answer", ("right", "wrong"))
def test_after_the_question_of_a_last_part_the_next_video_comes_by_itself(lenta, answer):
    it = lenta(left=None, parts=((FIRE, 1), (MOON, 2)), motion="no-preference",
               film=os.getenv("QUESTS_REVIEW_DIR") if answer == "right" else None)
    page = it.enter()
    it.to_end()
    page.evaluate(WATCH_THE_TURN)
    it.answer(1 if answer == "right" else 0)
    page.wait_for_timeout(NEVER)
    assert it.page_at() == [0, True] and page.locator(".le-opts .ok").count() == 1, "first the answer can be read"
    it.series(MOON)
    it.playing()
    turns, height = page.evaluate("turns"), page.viewport_size["height"]
    way = [(top, come) for top, come in turns if come is not None and -height < top < 0]
    # WebKit reads the running clock anew for each of the two, and a pixel takes a quarter of a millisecond here.
    assert way and all(abs(come - top - height) < 24 for top, come in way), "the look of a swipe: it comes from below, right behind"
    assert [top for top, _ in way] == sorted((top for top, _ in way), reverse=True)
    assert it.answers == [1 if answer == "right" else 0] and it.page_at() == [0, True]
    it.shot(f"by-itself-{answer}")
    # A film with a next part stays and offers it, as before.
    it.to_end()
    it.answer()
    page.locator(".le-go").wait_for()
    page.wait_for_timeout(1200)
    assert page.locator(".le-go").is_visible() and it.page_at() == [0, True]


def test_it_does_not_turn_to_a_watched_one_by_itself(lenta):
    it = lenta(left=None, parts=((FIRE, 1), (MOON, 1), ("easy-tea", 1)))
    it.enter()
    it.playing()
    up(it)
    it.series(MOON)
    it.to_end()
    down(it)  # back to the first one, with the second watched behind it
    it.series(FIRE)
    it.to_end()
    it.answer()
    it.series("easy-tea")
    assert it.finished == {(FIRE, 1), (MOON, 1)}


def test_the_feed_does_not_run_into_the_limit_by_itself(lenta):
    it = lenta(left=1, parts=((FIRE, 1), (MOON, 2)))
    it.page.evaluate(PRO_SPY)
    page = it.enter()
    it.to_end()
    it.answer()
    page.locator(".le-to-other").wait_for()
    page.wait_for_timeout(1200)
    assert page.evaluate("pro.length") == 0 and src(it).endswith(f"/{FIRE}/1.mp4")
    it.shot("by-itself-not-into-the-limit")
    page.locator(".le-to-other").click()
    it.wait("window.pro.length")


def test_a_video_begun_before_takes_nothing_of_the_day(lenta):
    it = lenta(left=1, parts=((FIRE, 1), (MOON, 1)))
    it.started, it.places = {(MOON, 1)}, {(MOON, 1): 9}
    page = it.enter()
    it.to_end()
    it.answer()
    it.series(MOON)
    it.playing()
    assert it.left == 0 and 9 <= page.evaluate("document.querySelector('.le video').currentTime") < 14


def test_nothing_moves_where_nobody_looks(lenta):
    it = lenta(left=None, parts=((FIRE, 1), (MOON, 1)))
    page = it.enter()
    it.to_end()
    it.answer()
    page.evaluate(HIDE)
    page.locator(".le-to-other").wait_for()
    page.evaluate(SHOW)
    page.wait_for_timeout(1200)
    assert it.page_at() == [0, True] and it.paused() and src(it).endswith(f"/{FIRE}/1.mp4")
    page.locator(".le-to-other").click()
    it.series(MOON)
    it.playing()


def test_a_video_that_was_swiped_away_does_not_come_back(lenta):
    it = lenta(left=None, parts=((FIRE, 2), (MOON, 1)))
    it.fails["seen"] = [(503, "stories_unavailable")]
    it.spy()
    page = it.enter()
    it.playing()
    it.to(6)
    page.wait_for_function("() => document.querySelector('.le video').currentTime > 7.1")
    up(it)
    it.series(MOON)
    it.playing()
    page.wait_for_timeout(2200)
    assert (FIRE, 1) in it.started and it.glances == [], "the server was down, and nobody hears of it"
    up(it)
    assert last(it) == [text("uz", "stories.next")], "the first one does not come again by itself"
    page.wait_for_timeout(1800)
    assert [one[:2] + one[3:] for one in it.glances] == [(FIRE, 1, None), (MOON, 1, None)] and it.told() == []
    assert 2 <= it.glances[0][2] <= 4
    # And not on the next day either: another one is there first, and behind it there is nothing new.
    it.go("again=1")
    it.enter()
    it.series(MOON)
    up(it)
    last(it)
    page.locator(".le-last .le-go").click()  # «go on watching» brings what was left
    it.series(MOON)
    up(it)
    it.series(FIRE)
    it.playing()
    it.to_end()
    it.answer()
    page.locator(".le-go").click()
    it.series(FIRE, 2)


def test_lenta_closed_in_the_middle_goes_on_from_there_once(lenta):
    it = lenta(parts=((FIRE, 2), (MOON, 1)))
    page = it.enter()
    it.playing()
    it.to(12)
    page.wait_for_function("() => document.querySelector('.le video').currentTime > 13.1")
    it.buttons()
    page.locator(".le-back").click()
    page.wait_for_timeout(NEVER)
    (series, part, seconds, place), = it.glances
    assert (series, part) == (FIRE, 1) and seconds < 8 and 13 <= place < 19
    it.go("again=1")
    it.enter()
    it.series(FIRE)
    it.playing()
    assert page.evaluate("document.querySelector('.le video').currentTime") >= place - 0.5
    # Opened once more and closed at once: it is not wanted.
    page.wait_for_timeout(1500)
    page.evaluate("NavBack.goBack()")
    page.wait_for_timeout(NEVER)
    assert it.glances[-1][:2] == (FIRE, 1) and it.glances[-1][3] is None
    it.go("again=2")
    it.enter()
    it.series(MOON)


def test_a_video_without_its_last_seconds_is_watched(lenta):
    it = lenta(left=None, parts=((FIRE, 2), (MOON, 1)))
    page = it.enter()
    it.playing()
    page.evaluate("document.querySelector('.le video').playbackRate = 4")
    page.wait_for_function("() => { const v = document.querySelector('.le video'); return v.currentTime > 29 && (v.pause(), true) }")
    up(it)
    it.series(MOON)
    page.wait_for_timeout(2000)
    assert (FIRE, 1) in it.finished and it.answers == [None] and not [one for one in it.glances if one[0] == FIRE]
    up(it)
    it.series(FIRE, 2)


def test_the_settings_stay_on_the_device(lenta):
    it = lenta(done=[(FIRE, 1)])
    page = it.enter()
    it.playing()
    it.buttons()
    page.locator(".le-gear").click()
    sheet = page.locator(".le-set")
    assert sheet.locator("h2").inner_text() == DEMO.title.uz
    assert sheet.locator(".le-credit").inner_text() == text("uz", "stories.source").replace("{name}", "HSK AI · own drawing")
    # The parts wait behind their dots; another video is a swipe, not a button here.
    assert sheet.locator(".le-parts").is_hidden() and sheet.locator(".le-all").first.inner_text() == "2"
    assert text("uz", "stories.other") not in sheet.inner_text()
    it.shot("settings-parts")
    sheet.locator(".le-more").click()
    assert sheet.locator(".le-more").get_attribute("aria-expanded") == "true"
    parts = sheet.locator(".le-parts button")
    assert [parts.nth(n).is_disabled() for n in range(3)] == [False, False, True]
    assert parts.nth(1).get_attribute("aria-pressed") == "true"
    page.wait_for_timeout(300)
    it.shot("settings")
    for name in ("pinyin", "gloss", "tr"):
        sheet.locator(f"[data-look={name}]").click()
    rate = lambda: page.evaluate("document.querySelector('.le video').playbackRate")
    for slow, speed in (("1", 0.75), ("2", 0.5)):
        sheet.locator(f"[data-slow='{slow}']").click()
        assert rate() == speed
        assert sheet.locator("[data-slow][aria-pressed=true]").all_inner_texts() == [f"{speed}×"]
    assert not page.locator(".le-w small:visible, .le-w em:visible, .le-t:visible").count()
    parts.nth(0).click()
    it.playing()
    assert page.evaluate("document.querySelector('.le video').src").endswith(f"/{FIRE}/1.mp4")
    assert rate() == 0.5
    page.reload()
    page.wait_for_function("() => typeof MAP !== 'undefined' && MAP && MAP.units")
    it.enter()
    assert not page.locator(".le-w small:visible").count() and rate() == 0.5


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_the_gear_opens_three_speeds_in_one_row_on_the_smallest_phone(lenta, lang):
    """The owner, 2027-01-02: one more, slower step, and the app's settings sign in place of the three dots."""
    it = lenta(lang=lang, width=320)
    page = it.page
    page.evaluate("""localStorage.setItem('hsk_v3_lenta', '{"pinyin":1,"gloss":1,"tr":1,"slow":1}')""")  # kept before the new step
    page.reload()
    page.wait_for_function("() => typeof MAP !== 'undefined' && MAP && MAP.units")
    it.enter()
    it.playing()
    it.buttons()
    gear = page.locator(".le-gear")
    assert gear.get_attribute("aria-label") == text(lang, "voicePage.settings")
    drawn = page.evaluate("""async () => { await document.fonts.ready; const of = one => getComputedStyle(one, ':before').content;
        const own = document.querySelector('.le-gear i'), known = document.body.appendChild(document.createElement('i'));
        known.className = 'ti ti-settings'; const same = of(own) === of(known); known.remove(); return [same, own.offsetWidth >= 20] }""")
    assert drawn == [True, True]
    gear.click()
    picks = page.locator(".le-set [data-slow]")
    assert picks.all_inner_texts() == ["0.5×", "0.75×", "1×"]
    assert [one.get_attribute("aria-pressed") for one in picks.all()] == ["false", "true", "false"]
    page.wait_for_timeout(300)
    boxes = [one.bounding_box() for one in picks.all()]
    assert len({round(box["y"]) for box in boxes}) == 1 and min(box["width"] for box in boxes) >= 44
    assert boxes[-1]["x"] + boxes[-1]["width"] <= 320
    it.shot(f"speeds-{lang}")


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_ten_seconds_back_and_on(lenta, lang):
    """The owner, 2027-01-02: signs beside the stop, as on YouTube, and all the signs a little smaller."""
    it = lenta(lang=lang, width=320)
    page = it.enter()
    it.playing()
    back, on, stop = page.locator(".le-skip").first, page.locator(".le-fwd"), page.locator(".le-pp")

    def at():
        return page.evaluate("document.querySelector('.le video').currentTime")

    def follows():
        """The line that is said at this second is the lit one, and the bar stands there too."""
        second, lit, bar = page.evaluate("""() => { const v = document.querySelector('.le video');
            return [v.currentTime, Number(document.querySelector('.le-ln.on').dataset.line), parseFloat(document.querySelector('.le-bar i').style.width)] }""")
        part = it.part(FIRE, 1)[1]
        assert lit == max([n for n, line in enumerate(part.lines) if second >= line.at - 0.1], default=0)
        assert abs(bar - second / part.seconds * 100) < 1

    it.to(12)
    it.buttons()
    assert [one.get_attribute("aria-label") for one in (back, on)] == [text(lang, "stories.rewind"), text(lang, "stories.forward")]
    boxes = [page.locator(one).first.bounding_box() for one in (".le-skip", ".le-pp", ".le-fwd", ".le-back", ".le-gear")]
    assert min(min(box["width"], box["height"]) for box in boxes) >= 48, "a finger's place, also where the sign is smaller"
    assert boxes[0]["x"] >= 0 and boxes[0]["x"] + boxes[0]["width"] <= boxes[1]["x"] and boxes[1]["x"] + boxes[1]["width"] <= boxes[2]["x"]
    assert boxes[2]["x"] + boxes[2]["width"] <= 320 and boxes[3]["y"] + boxes[3]["height"] <= boxes[0]["y"]
    it.shot(f"ten-seconds-{lang}")
    on.click()
    assert 21.9 <= at() < 23 and not it.paused()
    follows()
    page.wait_for_timeout(600)
    assert page.locator(".le-over.on").count(), "the signs stay under the finger"
    it.playing()
    was = at()
    back.click()
    back.click()
    assert was - 20.1 <= at() < was - 18.5
    follows()
    for _ in range(3):
        back.click()
    assert at() < 1 and not it.paused(), "not before the beginning"
    it.playing()
    stop.click()
    assert it.paused()
    for _ in range(2):
        on.click()
    was = at()
    page.wait_for_timeout(NEVER)
    assert it.paused() and abs(at() - was) < 0.001 and 19.9 <= was < 22, "what stands stays"
    assert page.locator(".le-over.on").count()
    follows()
    for _ in range(12):
        on.click()
    page.wait_for_timeout(NEVER)
    last_second = it.part(FIRE, 1)[1].seconds
    assert it.paused() and last_second - 1 < at() < last_second and page.locator(".le-end").is_hidden(), "the end comes only when it plays"
    follows()
    stop.click()
    page.locator(".le-end .le-opts").wait_for()
    assert not page.locator(".le-skip:visible").count(), "beside «once more» and the question there is nothing to skip"
    stop.click()
    it.playing()
    it.buttons()
    assert page.locator(".le-skip:visible").count() == 2


def test_a_single_clip_and_a_wide_one(lenta):
    it = lenta(parts=[(MOON, 1)], stories=1, height=404)
    page = it.enter()
    box = page.locator(".le-pic").bounding_box()
    assert abs(box["width"] / box["height"] - 720 / 404) < 0.03, "the whole picture, and the rest is text"
    it.shot("wide-clip")
    down(it)
    it.to_end()
    it.answer()
    assert last(it) == [text("uz", "stories.again")], "nothing more to promise"
    it.shot("wide-last")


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
    page.locator(".le-gear").click()
    page.locator(".le-more").click()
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


def pieces(lenta, **kwargs):
    it = lenta(flow=True, **kwargs)
    it.spy()
    it.can = it.page.evaluate(SAME_KIND)
    return it


def test_what_can_come_next_starts_from_the_device(lenta):
    it = pieces(lenta)
    page = it.enter()
    it.playing()
    if not it.can:  # this browser takes no pieces: a file, as before
        assert src(it) == f"{MEDIA}/{FIRE}/1.mp4" and it.pieces == []
        return
    page.wait_for_function("() => document.querySelector('.le video').buffered.length && document.querySelector('.le video').buffered.end(0) > 30")
    page.wait_for_timeout(NEVER)
    first, swiped, same = f"/{FIRE}/1-flow.mp4", f"/{MOON}/1-flow.mp4", f"/{FIRE}/2-flow.mp4"
    assert src(it).startswith("blob:") and it.films == [] and it.commands == ["feed", "feed"], "passing by costs no part of a day"
    # The first seconds of this one, then the beginnings of the two that can come next, then the rest.
    assert it.pieces[:3] == [(first, 0, 500000), (swiped, 0, 480000), (same, 0, 480000)]
    assert [one for one in it.pieces if one[0] == swiped] == [(swiped, 0, 480000)], "a swipe is not certain: only its beginning"
    got = 0
    for path, start, count in [one for one in it.pieces if one[0] == first]:
        assert start == got
        got += count
    assert len(it.flow) <= got < len(it.flow) + 500000
    asked = list(it.pieces)
    it.movie = "never"  # the internet is gone
    it.drag(200, 250, 205, 120)
    it.series(MOON)
    it.playing()
    page.wait_for_function("() => document.querySelector('.le video').currentTime > .3")
    it.drag(200, 120, 205, 250)
    it.series(FIRE)
    it.playing()
    assert it.films == [] and not {first, swiped} & {one[0] for one in it.pieces[len(asked):]}, "the first one is still here as well"
    # What the phone has thrown away after it was watched is given to it again.
    page.evaluate("document.querySelector('.le video').currentTime = 29")
    page.locator(".le-ln").first.locator(".le-t").click()
    it.playing()
    assert page.evaluate("document.querySelector('.le video').currentTime") < 5 and it.films == [] and it.told() == []


def test_every_piece_is_given_once(lenta):
    """The player says that it has taken a piece a little later than it is ready for the next one."""
    it = pieces(lenta)
    if not it.can:
        return
    it.page.evaluate("""() => { window.given = []; const all = SourceBuffer.prototype, give = all.appendBuffer, on = all.addEventListener;
        all.appendBuffer = function (piece) { given.push(piece.byteLength); return give.call(this, piece) };
        all.addEventListener = function (name, heard) { on.call(this, name, name === 'updateend' ? () => setTimeout(heard, 40) : heard) } }""")
    page = it.enter()
    page.wait_for_function("all => given.reduce((sum, one) => sum + one, 0) >= all", arg=len(it.flow))
    page.wait_for_timeout(NEVER)
    assert page.evaluate("given.reduce((sum, one) => sum + one, 0)") == len(it.flow) and it.told() == []


def test_what_is_asked_for_ahead_does_not_change_the_count(lenta):
    it = lenta()
    feed = it.feed

    def late(body):  # it was answered before the start of this part had been counted
        answer = feed(body)
        return {**answer, "limit": {**answer["limit"], "remaining": 9}} if len(it.commands) > 1 else answer
    it.feed = late
    page = it.enter()
    it.to_end()
    it.answer()
    page.locator(".le-go").wait_for()
    assert it.commands.count("feed") == 2 and page.locator(".le-end p").inner_text() == text("uz", "stories.left").replace("{n}", "1")


@pytest.mark.parametrize("way", ("line", "signs"))
def test_a_far_line_is_reached_through_the_file(lenta, way):
    it = pieces(lenta)
    page = it.enter()
    it.playing()
    if not it.can:
        return
    it.movie = "never"  # what comes in pieces stops here
    page.wait_for_timeout(100)
    assert page.evaluate("document.querySelector('.le video').buffered.end(0)") < 25
    it.movie = True
    if way == "line":
        page.locator(".le-ln").last.locator(".le-t").click()
    else:
        it.buttons()
        for _ in range(5):
            page.locator(".le-fwd").click()
    it.playing()
    # The file, not the pieces. On a slow machine the player has waited by now, and then it goes on with the light copy.
    assert src(it) in (f"{MEDIA}/{FIRE}/1.mp4", f"{MEDIA}/{FIRE}/1-light.mp4")
    assert page.evaluate("document.querySelector('.le video').currentTime") >= DEMO.parts[0].lines[-1].at


@pytest.mark.parametrize("trouble", ("refused", "closed", "empty"))
def test_a_phone_that_plays_no_pieces_gets_the_file(lenta, trouble):
    """The request is refused, the player does not take the pieces, or it takes them and shows nothing."""
    it = pieces(lenta)
    page = it.page
    if trouble == "refused":
        it.movie = "refused"
    elif trouble == "closed":
        page.evaluate("() => { MediaSource.prototype.addSourceBuffer = () => { throw new DOMException('no', 'NotSupportedError') } }")
    else:
        it.flow = bytes(900_000)
    page = it.enter()
    if trouble == "refused":
        if it.can:
            page.wait_for_function("() => (document.querySelector('.le video').currentSrc || '').startsWith('http')")
        it.movie = True
        page.evaluate("document.querySelector('.le video').load(); document.querySelector('.le video').play()")
    it.playing()
    assert src(it) == f"{MEDIA}/{FIRE}/1.mp4"
    assert it.told() == ([["story_series", "load_failed", "stories_media", "recovered"]] if it.can and trouble != "refused" else [])
    asked = list(it.pieces)
    it.to(5.2)
    it.wait("document.querySelector('.le-bar').style.getPropertyValue('--here') === '100%'")
    page.wait_for_timeout(NEVER)
    assert it.pieces == asked and it.films[-1] == f"/{FIRE}/2.mp4 whole", "the next one is a whole file, as before"


def test_lenta_is_ready_before_it_is_opened_for_who_knows_it(lenta):
    it = lenta()
    page = it.page
    page.wait_for_timeout(NEVER)
    assert it.commands == [] and page.locator("script[src*='course-stories']").count() == 0, "nobody else loads anything of it"
    it.enter()
    it.playing()
    it.commands.clear()
    it.films.clear()
    with page.expect_request(lambda request: request.url.endswith(f"{FIRE}/1.webp")):
        it.go("again=1")
    page.wait_for_timeout(NEVER)
    assert it.commands == ["feed"] and it.films == [] and it.screen()[0] == "course", "its text and picture; no video without pieces"
    it.enter()
    it.playing()
    assert it.commands == ["feed"], "the same answer is used"


def test_the_first_video_waits_on_the_device_too(lenta):
    it = pieces(lenta)
    page = it.page
    if not it.can:
        return
    page.add_init_script(f"({SAME_KIND})()")
    page.evaluate("localStorage.setItem('hsk_v3_lenta', '{\"pinyin\":1,\"gloss\":1,\"tr\":1,\"slow\":0,\"light\":0}')")
    with page.expect_request(lambda request: "-flow" in request.url):
        it.go("again=1")
    page.wait_for_timeout(NEVER)
    assert it.pieces == [(f"/{FIRE}/1-flow.mp4", 0, 480000)] and it.commands == ["feed"]
    it.movie = "never"
    it.enter()
    it.playing()
    page.wait_for_function("() => document.querySelector('.le video').currentTime > .3")
    assert it.films == []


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
    page.locator(".le-gear").click()
    assert page.locator(".le-credit").inner_text() == ""


def test_a_start_that_did_not_arrive_is_sent_again_at_the_end(lenta):
    it = lenta()
    it.fails["start"] = [(502, "bad_gateway")]
    page = it.enter()
    it.to_end()
    page.locator(".le-big").wait_for()
    assert [one for one in it.commands if one != "feed"] == ["start", "start"] and it.started == {(FIRE, 1)}


def test_an_answer_does_not_wait_for_the_server(lenta):
    it = lenta()
    it.spy()
    page = it.enter()
    it.to_end()
    it.fails["finish"] = [None, (502, "bad_gateway")]  # no line, then a server that is down
    marks = page.evaluate("""() => { document.querySelectorAll('.le-end .le-opts button')[0].click();
        return [...document.querySelectorAll('.le-end .le-opts button')].map(one => one.className) }""")
    assert marks == ["no", "ok", ""], "judged at once"
    page.locator(".le-go").click()
    it.playing()
    assert page.locator(".le video").get_attribute("aria-label").endswith(" · 2") and it.answers == []
    page.evaluate("dispatchEvent(new Event('online'))")
    page.wait_for_timeout(200)
    page.evaluate("dispatchEvent(new Event('online'))")
    page.wait_for_timeout(200)
    assert it.answers == [0] and it.finished == {(FIRE, 1)}
    assert [one[1] for one in it.told()] == ["save_unconfirmed"], "told once"
    # The start of the next part comes after the end of this one.
    it.to_end()
    page.locator(".le-big").wait_for()
    done = [one for one in it.commands if one != "feed"]
    assert done.index("finish") < done.index("start", 1) and it.started == {(FIRE, 1), (FIRE, 2)}


def test_an_answer_refused_for_good_is_not_sent_again(lenta):
    it = lenta()
    it.spy()
    page = it.enter()
    it.to_end()
    it.fails["finish"] = [(409, "story_not_started")]
    it.answer()
    page.locator(".le-go").wait_for()
    page.evaluate("dispatchEvent(new Event('online'))")
    page.wait_for_timeout(NEVER)
    assert it.commands.count("finish") == 1 and it.told() == [["story_series", "save_unconfirmed", "stories", 409]]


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
    page.locator(".le-gear").click()
    page.wait_for_timeout(300)
    fits(it, width)
    it.shot(f"size-{width}-{theme}-settings")
    page.locator(".le-set .le-x").click()
    it.to_end()
    fits(it, width)
    assert page.locator(".le-end").evaluate("end => end.scrollHeight <= end.clientHeight + 1"), "the check needs no scrolling"
    it.answer()
    page.locator(".le-go").click()
    page.locator(".le-end:not([hidden]) :is(.le-again, .le-opts)").first.wait_for() if it.left == 0 and (FIRE, 2) not in it.started else None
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
                     ["messages"]["action.back"], text("uz", "voicePage.settings"), text("uz", "stories.rewind"), text("uz", "stories.play"),
                     text("uz", "stories.forward")]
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


SEEN = """([top, height]) => {  // what an iPhone tells the page while its keyboard is open
    Object.defineProperty(visualViewport, 'offsetTop', {configurable: true, get: () => top});
    Object.defineProperty(visualViewport, 'height', {configurable: true, get: () => height});
    visualViewport.dispatchEvent(new Event('resize')) }"""


def over_the_keys(it, sheet, top, bottom):
    """All of the sheet is seen: its head, its field, and its own colour behind them."""
    box = it.page.locator(sheet).bounding_box()
    assert top <= box["y"] <= top + 40 and abs(box["y"] + box["height"] - bottom) < 1.5, (box, top, bottom)
    for part in (".le-h", ".le-chips", "form"):
        one = it.page.locator(f"{sheet} {part}").bounding_box()
        assert one["y"] >= box["y"] and one["y"] + one["height"] <= bottom + 0.5, (part, one)


def test_a_keyboard_of_a_phone_covers_nothing(lenta):
    it = lenta(lang="ru", width=390)
    page = it.enter()
    it.playing()
    height = page.viewport_size["height"]
    page.locator(".le-ask button").click()
    page.locator(".le-ai input").focus()
    page.wait_for_timeout(100)
    page.evaluate(SEEN, [height - 400, 400])  # the whole page has moved up behind the keyboard
    over_the_keys(it, ".le-ai", height - 400, height)
    it.shot("keys-moved")
    page.evaluate(SEEN, [0, 400])  # nothing has moved: the keyboard lies over the page
    over_the_keys(it, ".le-ai", 0, 400)
    page.evaluate(SEEN, [0, height])
    page.wait_for_timeout(60)
    assert not page.evaluate("document.documentElement.classList.contains('le-kb')")
    page.locator(".le-ai .le-x").click()
    # Telegram makes the page itself lower.
    page.locator(".le-ln.on [data-word]").first.click()
    page.locator(".le-word input").focus()
    page.set_viewport_size({"width": 390, "height": 392})
    page.evaluate(SEEN, [0, 392])
    page.wait_for_timeout(120)
    over_the_keys(it, ".le-word", 0, 392)
    it.shot("keys-lower")


def test_what_needs_no_loading_is_there_at_once(lenta):
    it = lenta(movie="never")
    held = []
    it.page.route("**/stories/feed", lambda route: held.append(route))
    it.tab("stories")
    page = it.page
    page.locator(".le-bone").first.wait_for()
    assert page.locator(".le-text .le-bone").count() == 3 and page.locator(".le-pic > .le-spin").is_hidden()
    for one in (".le-back", ".le-gear", ".le-ask button"):
        assert page.locator(one).is_visible(), one
    ask, whole = page.locator(".le-ask").bounding_box(), page.locator(".le").bounding_box()
    assert abs(ask["y"] + ask["height"] - whole["height"]) < 1, "nothing of another colour below"
    page.locator(".le-ask button").click()
    page.locator(".le-gear").click()
    assert page.locator(".le-sheet.on").count() == 0
    it.shot("bones")


def test_movement_only_for_those_who_want_it(lenta):
    it = lenta()  # reduced motion
    page = it.enter()
    it.playing()
    page.locator(".le-ln.on [data-word]").first.click()
    assert page.locator(".le-word").evaluate("one => getComputedStyle(one).transitionDuration") == "0s"
    page.evaluate("NavBack.goBack()")
    it.drag(200, 250, 205, 120)
    it.series(MOON)
    it.drag(200, 250, 205, 120, hold=True)
    assert it.page_at() == [0, True]


# ---------------------------------------------------------------- the dictionary

def dictionary(it):
    it.hub()
    it.page.locator("#m-dict").click()
    page = it.page.frame_locator("#resource-dict iframe")
    page.locator("#list .row").first.wait_for()
    return page


def shows(page, *words):
    """The list holds these words and nothing else. WebKit can answer a click before the page has handled it."""
    rows = page.locator("#list .row .h")
    rows.nth(len(words)).wait_for(state="detached")
    rows.first.filter(has_text=words[0]).wait_for()
    assert rows.all_inner_texts() == list(words)


def test_saved_words_in_the_dictionary(lenta):
    it = lenta(lang="ru")
    it.saved = ["妖怪", "热"]
    page = dictionary(it)
    star = page.locator("#saved-only")
    star.wait_for()
    assert star.get_attribute("aria-label") == text("ru", "dictionaryPage.saved") and page.locator("#hero-title").inner_text() == text("ru", "dictionaryPage.title")
    star.click()
    shows(page, "妖怪", "热")
    assert page.locator("#count").inner_text() == "2"
    assert page.locator("#hero-title").inner_text() == text("ru", "dictionaryPage.saved")
    it.shot("dictionary-saved")
    page.locator("#list .row").first.click()
    page.locator("#detail-pinyin").wait_for()
    assert page.locator("#detail-level").is_hidden() and page.locator("#detail-pinyin").inner_text() == "yāoguài" and page.locator("#detail-meaning").inner_text() == "чудище"
    keep = page.locator("#keep-word")
    assert keep.get_attribute("aria-pressed") == "true"
    it.shot("dictionary-word")
    keep.click()
    it.wait("document.querySelector('.toast.on, #toast.on')")
    assert it.saved == ["热"] and keep.get_attribute("aria-pressed") == "false"
    # Back to the list, then to all the words: a new word is saved from its card.
    it.page.evaluate("RESOURCE.back()")
    shows(page, "热")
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
    page.locator("#list .row .h").first.filter(has_text="你").wait_for()


def test_nothing_saved_yet_and_another_account(lenta):
    it = lenta()
    page = dictionary(it)
    page.locator("#saved-only").click()
    page.locator("#list .empty", has_text=text("uz", "dictionaryPage.savedEmptySub")).wait_for()
    it.saved = ["热"]
    it.page.evaluate("RESOURCE.close(); window.localUserScope = () => 'another'")
    # A page that is still loading asks again at its load: this account is refused every time.
    it.fails["words"] = [(401, "story_auth_required")] * 3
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
