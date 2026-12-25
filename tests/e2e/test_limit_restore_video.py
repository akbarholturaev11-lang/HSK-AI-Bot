"""The video that gives one lesson back, in a real browser, on both web hosts.

The server names the video (`offer.video`); the page only plays it, counts the
seconds that really played and asks the server for the lesson.
"""
import base64
import os
import re

import pytest

from tests.e2e.test_pro_offer_sheet import browser, course, offered, shot, words  # noqa: F401  (fixtures)

LINK = "https://shop.example.test/p/brush"
LINK_TEXT = "Mo'yqalamni ko'rish"
FILM = base64.b64decode(  # one second, one colour, no sound
    "GkXfo59ChoEBQveBAULygQRC84EIQoKEd2VibUKHgQJChYECGFOAZwEAAAAAAAJcEU2bdLpNu4tTq4QVSalmU6yBoU27i1OrhBZU"
    "rmtTrIHYTbuMU6uEElTDZ1OsggEeTbuMU6uEHFO7a1OsggJG7AEAAAAAAABZAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAVSalmsirXsYMPQkBNgI1M"
    "YXZmNjAuMTYuMTAwV0GNTGF2ZjYwLjE2LjEwMESJiECPQAAAAAAAFlSua8GuAQAAAAAAADjXgQFzxYgI1ksxGxFKu5yBACK1nIN1"
    "bmSIgQCGhVZfVlA4g4EBI+ODhAvrwgDgibCBILqBOJqBAhJUw2f8c3OgY8CAZ8iaRaOHRU5DT0RFUkSHjUxhdmY2MC4xNi4xMDBz"
    "c9ZjwItjxYgI1ksxGxFKu2fIoUWjh0VOQ09ERVJEh5RMYXZjNjAuMzEuMTAyIGxpYnZweGfIoUWjiERVUkFUSU9ORIeTMDA6MDA6"
    "MDEuMDAwMDAwMDAwAB9DtnVAoeeBAKPAgQAAgBADAJ0BKiAAOAAARwiFhYiFhIgCAgJ1qgP4AgdQgzRxhoD+7qY//unr2nr2nr+Y"
    "P/9eZfXmX15l/11oAKOVgQDIALEBAAEQEAAYABhYL/QACJQAo5WBAZAAsQEAARAQABgAGFgv9AAIlACjlYECWACxAQABEBAAGAAY"
    "WC/0AAiUAKOVgQMgALEBAAEQEAAYABhYL/QACJQAHFO7a5G7j7OBALeK94EB8YIBn/CBAw==")


def with_video(offer="trial", seconds=2, **change):
    data = offered(offer)
    data["lesson_limit"]["offer"]["video"] = {
        "id": "laklak:brush", "media_url": "https://shop.example.test/media/qa.webm", "link_url": LINK,
        "button_text": LINK_TEXT, "duration_seconds": seconds, **change}
    return data


class Restore:
    def __init__(self, host, *, answers=None, film=None):
        self.host, self.calls, self.answers = host, [], list(answers or [])
        host.page.route(re.compile(r".*/api/v3/(pwa/)?limits/restore$"), self.serve)
        path = os.getenv("HSK_QA_VIDEO")
        body = film if film is not None else open(path, "rb").read() if path else FILM
        host.page.route("**/qa.webm", lambda route: route.fulfill(
            status=200 if body else 404, content_type="video/webm", body=body))

    def serve(self, route):
        assert ("/pwa/" in route.request.url) == (self.host.name == "pwa")
        body = route.request.post_data_json
        self.calls.append(next(iter(body)))
        status, answer = self.answers.pop(0) if self.answers else (200, {"ok": True})
        if status is None:
            return route.abort()
        route.fulfill(status=status, json={**answer, **({"view_id": 31} if status == 200 and "video" in body else {})})


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("width", [390, 320])
def test_a_watched_video_leads_back_to_the_lesson(course, lang, width):  # noqa: F811
    host, text = course(with_video(), lang, width), words(lang)
    server, sheet = Restore(host), host.tap()
    button = sheet.locator(".po-watch")
    assert button.inner_text() == text["proOffer.watch"]
    order = sheet.locator("button:not(.po-card)").evaluate_all("list => list.map(node => node.className)")
    assert order == ["po-go", "po-watch", "po-later"]
    assert button.evaluate("node => node.scrollWidth <= node.clientWidth")
    assert sheet.locator(".po-sheet").evaluate("node => node.scrollHeight <= node.clientHeight + 1")
    shot(host, f"watch-{lang}-{width}")
    button.click()
    sheet.locator("video").wait_for()
    # Nothing on the picture but the ring, the sound and the way to the product.
    assert sheet.locator("button:visible").evaluate_all("list => list.map(node => node.classList[0])") == [
        "po-ring", "po-sound", "po-link"]
    assert sheet.locator(".po-video").inner_text().strip() == LINK_TEXT
    ring = sheet.locator(".po-ring")
    assert ring.is_disabled() and ring.get_attribute("aria-label") == text["proOffer.watchLeft"].replace("{n}", "2")
    left, right = ring.bounding_box(), sheet.locator(".po-sound").bounding_box()
    assert left["x"] < 40 and right["x"] + right["width"] > width - 40 and left["width"] >= 44 and right["width"] >= 44
    host.page.wait_for_function("+getComputedStyle(document.querySelector('.po-ring')).getPropertyValue('--po-part')>.4")
    shot(host, f"player-{lang}-{width}")
    assert server.calls == ["video"]  # nothing is asked before the time has passed
    host.page.wait_for_function("!document.querySelector('.po-ring').disabled")
    assert ring.get_attribute("aria-label") == text["proOffer.watchClose"]
    assert server.calls == ["video", "view_id"]
    host.page.wait_for_timeout(300)
    shot(host, f"watched-{lang}-{width}")
    ring.click()
    assert host.page.locator("#hsk-pro-opened").inner_text() == text["proOffer.watchDone"]
    host.page.wait_for_function("document.querySelector('#flow.on,#sheet.on')")
    shot(host, f"back-{lang}-{width}")
    assert sheet.count() == 0 and len(host.starts) <= 1
    assert host.reports == [("trial", "shown")] and host.discounts == [] and host.trials == []
    assert host.errors == []


def test_every_request_that_may_name_a_video_says_where_the_phone_is(course):  # noqa: F811
    host = course(with_video())
    server, zones = Restore(host), {}
    page_zone = host.page.evaluate("Intl.DateTimeFormat().resolvedOptions().timeZone")

    def note(request):
        found = re.search(r"/api/v3/(?:pwa/)?(?:course/)?(map|limits/restore|lesson/start)(?:\?|$)", request.url)
        if found:
            zones.setdefault(found[1], set()).add(request.headers.get("x-hsk-time-zone"))

    host.page.on("request", note)
    host.page.reload()
    sheet = host.tap()
    sheet.locator(".po-watch").click()
    host.page.wait_for_function("document.querySelector('.po-ring')&&!document.querySelector('.po-ring').disabled")
    assert server.calls == ["video", "view_id"]
    sheet.locator(".po-ring").click()
    host.page.wait_for_function("document.querySelector('#flow.on,#sheet.on')")
    assert page_zone and {"map", "limits/restore"} <= set(zones) and set.union(*zones.values()) == {page_zone}, zones


def test_a_break_after_the_end_does_not_take_the_lesson(course):  # noqa: F811
    """The file is shorter than its stated time; Safari may lose it when it goes round again."""
    host = course(with_video(seconds=4))
    server, sheet = Restore(host), host.tap()
    sheet.locator(".po-watch").click()
    host.page.evaluate("document.querySelector('#hsk-pro-offer video').addEventListener('ended', () => { window.whole = true; })")
    host.page.wait_for_function("window.whole")
    sheet.locator("video").evaluate("video => { video.src = '/missing.webm'; }")
    host.page.wait_for_function("!document.querySelector('.po-ring').disabled")
    assert server.calls == ["video", "view_id"]
    sheet.locator(".po-ring").click()
    host.page.wait_for_function("document.querySelector('#flow.on,#sheet.on')")
    assert host.errors == []


@pytest.mark.parametrize("way", ["back", "escape"])
def test_leaving_the_video_gives_nothing_and_returns_to_the_offer(course, way):  # noqa: F811
    host = course(with_video("price", 60), discount=True)
    server, sheet = Restore(host), host.tap()
    sheet.locator(".po-watch").click()
    sheet.locator("video").wait_for()
    assert sheet.locator(".po-ring").is_disabled()
    if way == "back":
        host.page.evaluate("NavBack.pop?NavBack.pop():history.back()")
    else:
        host.page.keyboard.press("Escape")
    sheet.locator(".po-sheet").wait_for()
    assert sheet.locator("video").count() == 0 and server.calls == ["video"]
    assert host.starts == [] and host.discounts == []
    sheet.locator(".po-watch").click()  # it can be watched again
    sheet.locator("video").wait_for()
    assert host.errors == []


def test_a_stopped_video_does_not_count(course):  # noqa: F811
    host = course(with_video(seconds=3))
    server, sheet = Restore(host), host.tap()
    sheet.locator(".po-watch").click()
    host.page.wait_for_function("document.querySelector('#hsk-pro-offer video').readyState>2")
    sheet.locator("video").click()
    sheet.locator(".po-play").wait_for()
    part = "getComputedStyle(document.querySelector('.po-ring')).getPropertyValue('--po-part')"
    host.page.wait_for_timeout(250)
    seen = host.page.evaluate(part)
    host.page.wait_for_timeout(3300)
    assert host.page.evaluate(part) == seen and server.calls == ["video"]
    # A video that stands still never holds the learner: the cross comes, but it gives no lesson.
    host.page.wait_for_function("!document.querySelector('.po-ring').disabled")
    sheet.locator(".po-play").click()
    host.page.wait_for_function("document.querySelector('.po-ring').disabled")
    sheet.locator("video").click()
    host.page.wait_for_function("!document.querySelector('.po-ring').disabled")
    sheet.locator(".po-ring").click()
    sheet.locator(".po-sheet").wait_for()
    assert server.calls == ["video"] and host.starts == []
    assert host.errors == []


def test_the_sound_has_its_own_button(course):  # noqa: F811
    host, text = course(with_video(seconds=30)), words("uz")
    Restore(host)
    sheet = host.tap()
    sheet.locator(".po-watch").click()
    sound = sheet.locator(".po-sound")
    states = []
    for _ in range(3):
        states.append((sheet.locator("video").evaluate("video => video.muted"), sound.get_attribute("aria-label")))
        sound.click()
    on, off = text["beginnerIntro.voiceOn"], text["beginnerIntro.voiceOff"]
    assert states == [(False, on), (True, off), (False, on)]
    assert host.errors == []


def test_the_product_opens_from_the_video(course):  # noqa: F811
    host = course(with_video(seconds=30, button_text=None))
    Restore(host)
    sheet = host.tap()
    host.page.evaluate("""() => { window.visited = []; window.open = url => { visited.push(url); };
        const app = window.Telegram && Telegram.WebApp; if (app) app.openLink = url => { visited.push(url); }; }""")
    sheet.locator(".po-watch").click()
    assert sheet.locator(".po-link").inner_text() == words("uz")["proOffer.watchLink"]  # the ad brought no words
    sheet.locator(".po-link").click()
    assert host.page.evaluate("visited") == [LINK]
    assert sheet.locator("video").evaluate("video => video.paused")
    assert host.errors == []


@pytest.mark.parametrize("trouble", ["refused", "no_file"])
def test_a_video_that_cannot_be_given_leaves_the_other_ways(course, trouble):  # noqa: F811
    host, text = course(with_video(seconds=30)), words("uz")
    Restore(host, answers=[(409, {"ok": False, "error": "restore_not_available"})] if trouble == "refused" else None,
            film=b"" if trouble == "no_file" else None)
    sheet = host.tap()
    sheet.locator(".po-watch").click()
    sheet.get_by_role("alert").wait_for()
    assert sheet.get_by_role("alert").inner_text() == text["proOffer.watchFail"]
    assert sheet.locator(".po-watch").count() == 0 and sheet.locator(".po-go").is_enabled()
    assert host.starts == [] and host.errors == []


def test_a_lost_answer_is_asked_again(course):  # noqa: F811
    host = course(with_video(seconds=1))
    server = Restore(host, answers=[(200, {"ok": True}), (None, None), (409, {"ok": False, "error": "restore_too_early"})])
    sheet = host.tap()
    sheet.locator(".po-watch").click()
    for _ in range(60):
        if len(server.calls) == 4:
            break
        host.page.wait_for_timeout(200)
    assert server.calls == ["video", "view_id", "view_id", "view_id"]
    host.page.wait_for_timeout(200)
    host.page.keyboard.press("Escape")  # the lesson is already back, so Back leads to it as the cross does
    host.page.wait_for_function("document.querySelector('#flow.on,#sheet.on')")
    assert host.page.locator("#hsk-pro-offer").count() == 0 and host.errors == []


def test_without_a_video_there_is_no_button(course):  # noqa: F811
    host = course(offered("trial"))
    assert host.tap().locator(".po-watch").count() == 0
    assert host.errors == []
