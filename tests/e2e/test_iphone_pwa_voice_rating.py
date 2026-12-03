"""Real course UI with isolated browser-session fixtures."""

import json
from urllib.parse import urlsplit

import pytest

from test_miniapp_smoke import STATIC_ROOT, app_url, expect, json_response, page


@pytest.fixture()
def learner_page(page):
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text())
    data.update(authenticated=True, level="hsk1", user={
        "name": "Browser Learner", "language": "uz", "onboarding_completed": True,
    })
    page.route("**/api/v3/pwa/**", lambda route: json_response(route, {"ok": True}))
    page.route("**/api/v3/pwa-auth/session", lambda route: json_response(
        route, {"ok": True, "csrf": "fixture-csrf", "user_id": 1},
    ))
    page.route("**/api/v3/pwa/map?*", lambda route: json_response(
        route, data, headers={"X-HSK-PWA-User-ID": "1"},
    ))
    # The real ad read also names its verified owner (app/api/miniapp_ads.py).
    # The course page asks for its timed screen-centre ad while a test runs;
    # an ownerless reply would look like an account switch and sign out.
    page.route("**/api/v3/pwa/ad?*", lambda route: json_response(
        route, {"ok": True, "ad": None, "placement": "screen_center"},
        headers={"X-HSK-PWA-User-ID": "1"},
    ))
    page.route("**/iphone-pwa/course?*", lambda route: route.fulfill(
        content_type="text/html", body=(STATIC_ROOT / "course-v3.html").read_text(),
    ))
    page.goto(app_url("/iphone-pwa/course?lang=uz&tab=course"))
    expect(page.locator("#s-course.on")).to_be_visible()
    return page


def swipe_back(page):
    page.evaluate("""() => {
        const target = document.elementFromPoint(105, 440);
        for (const [type, x] of [['touchstart', 105], ['touchmove', 205], ['touchend', 215]]) {
            const event = new Event(type, {bubbles: true, cancelable: true});
            Object.defineProperty(event, 'touches', {
                value: type === 'touchend' ? [] : [{clientX: x, clientY: 440}]
            });
            target.dispatchEvent(event);
        }
    }""")


def swipe_back_in(frame):
    frame.evaluate("""() => {
        const target = document.elementFromPoint(40, 300);
        for (const [type, x] of [['touchstart', 40], ['touchmove', 150], ['touchend', 160]]) {
            const event = new Event(type, {bubbles: true, cancelable: true});
            Object.defineProperty(event, 'touches', {
                value: type === 'touchend' ? [] : [{clientX: x, clientY: 300}]
            });
            // The call's own up/down mode gesture reads the lifted finger.
            Object.defineProperty(event, 'changedTouches', {value: [{clientX: x, clientY: 300}]});
            target.dispatchEvent(event);
        }
    }""")


def test_voice_v8_frame_swipe_closes_layers_asks_to_end_then_leaves_and_late_reply_is_dropped(learner_page):
    page = learner_page
    pending, ends, posts, errors = [], [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: posts.append(request.post_data_buffer or b"")
            if request.method == "POST" else None)
    page.route("**/iphone-pwa/practice/voice?*", lambda route: route.fulfill(
        content_type="text/html", body=(STATIC_ROOT / "iphone-pwa-voice.html").read_text(),
    ))
    # The real Voice status read names its verified owner; PR #284 rejects a
    # response that cannot prove it belongs to the course map's account.
    page.route("**/api/v3/pwa/voice/me", lambda route: json_response(
        route, {"ok": True, "remaining_voice_limit": 2, "language": "uz"},
        headers={"X-HSK-PWA-User-ID": "1"},
    ))
    page.route("**/api/v3/pwa/voice/session/start", lambda route: json_response(route, {
        "ok": True, "session_id": "voice-test", "live_available": False,
        "opening_message": {"chinese_reply": "你好！", "pinyin": "nǐ hǎo", "translation": "Salom"},
    }))
    page.route("**/api/v3/pwa/voice/session/end", lambda route: (
        ends.append(json.loads(route.request.post_data)), json_response(route, {"ok": True}),
    ))
    page.route("**/api/v3/pwa/voice/message", lambda route: pending.append(route))
    page.locator('.nav [data-s="voice"]').click()
    expect(page.locator("#voice-quota")).to_contain_text("2")
    page.locator("#s-voice .voicebox button").click()
    layer = page.locator("#pwa-practice-layer")
    frame_element = layer.locator("iframe")
    expect(frame_element).to_be_visible()
    expect(layer).to_have_class("pwa-practice-dark")
    # Full screen: no course padding or cream colour around the black call.
    assert layer.evaluate("el => getComputedStyle(el).padding") == "0px"
    assert page.evaluate("""() => document.documentElement.classList.contains('pwa-practice-voice')
        && document.querySelector('meta[name=theme-color]').content === '#000000'
        && getComputedStyle(document.body).backgroundColor === 'rgb(0, 0, 0)'""")
    assert frame_element.get_attribute("allow") == "microphone 'self'"
    assert "embedded=1" in frame_element.get_attribute("src")
    voice = page.frame_locator("#pwa-practice-layer iframe")
    frame = page.frame(url=lambda url: "/iphone-pwa/practice/voice" in url)
    # «Начать разговор» starts the call at once; this browser has no
    # microphone, so the call says so and typing stays available.
    expect(voice.locator("#orbStatus")).to_have_text("Mikrofonga ruxsat yo'q")

    voice.locator("#settings").click()
    expect(voice.locator("#settingsLayer.open")).to_be_visible()
    swipe_back_in(frame)
    expect(voice.locator("#settingsLayer.open")).to_have_count(0)
    expect(layer).to_be_visible()

    voice.locator("#prompt").fill("我很好")
    voice.locator("#prompt").press("Enter")
    expect(voice.locator("#dialogue .msg.ai").first).to_contain_text("你好")
    expect(voice.locator("#dialogue .msg.user")).to_have_text("我很好")
    for _ in range(50):
        if pending:
            break
        page.wait_for_timeout(100)
    assert len(pending) == 1
    assert pending[0].request.headers["x-hsk-pwa-csrf"] == "fixture-csrf"
    assert b"voice-test" in pending[0].request.post_data_buffer
    assert b"initData" not in pending[0].request.post_data_buffer

    # A live conversation asks first, as its close button does (owner, 2026-11-30):
    # a swipe opens the end question, a second swipe closes it and the call goes on.
    swipe_back_in(frame)
    expect(voice.locator("#endModal.show")).to_be_visible()
    expect(layer).to_be_visible()
    swipe_back_in(frame)
    expect(voice.locator("#endModal.show")).to_have_count(0)
    expect(voice.locator("#app.ended")).to_have_count(0)
    assert ends == []
    swipe_back_in(frame)
    voice.locator("#confirmEnd").click()
    expect(voice.locator("#app.ended")).to_have_count(1)
    expect(layer).to_be_visible()
    # The ended call has nothing to lose: the next swipe leaves.
    swipe_back_in(frame)
    expect(page.locator("#pwa-practice-layer")).to_have_count(0)
    expect(page.locator("#s-voice.on")).to_be_visible()
    assert page.evaluate("""() => !document.documentElement.classList.contains('pwa-practice-voice')
        && document.querySelector('meta[name=theme-color]').content === '#FDF9F0'""")
    for _ in range(50):
        if ends:
            break
        page.wait_for_timeout(100)
    assert ends == [{"session_id": "voice-test"}]
    json_response(pending[0], {"ok": True, "chinese_reply": "你好吗？"})
    page.wait_for_timeout(200)
    assert not any(b"practice_entry" in body for body in posts)
    assert not errors


def test_browser_rating_shows_user_profile_without_telegram_controls(learner_page):
    page = learner_page
    requests = []
    page.on("request", lambda request: requests.append(urlsplit(request.url).path))
    page.route("**/api/v3/pwa/gamification", lambda route: json_response(route, {
        "ok": True, "league": "Gold", "league_size": 1,
        "leaderboard": [{
            "name": "League Learner", "rank": 1, "xp": 35, "league": "Gold",
            "telegram_id": 42, "username": "legacy-link",
        }],
    }))
    page.locator('.nav [data-s="rating"]').click()
    # Layout-matched skeleton rows reuse the decorative `.lr` geometry but are
    # aria-hidden <div>s; only verified leaderboard rows are buttons.
    page.locator("#s-rating button.lr").click()
    expect(page.locator("#upov.on .nm")).to_have_text("League Learner")
    expect(page.locator("#upov .bg-lg")).to_have_text("青龙")
    expect(page.locator("#upov .upacts")).to_have_count(0)
    assert not any(path.startswith("/api/v3/avatar/") for path in requests)
    swipe_back(page)
    expect(page.locator("#upov.on")).to_have_count(0)
    expect(page.locator("#s-rating.on")).to_be_visible()
