"""Exercise the shared lesson renderer, never the real API or a learner account."""
import pytest

from test_lesson_streak_celebration import complete_lesson
from test_miniapp_smoke import (
    app_url,
    expect,
    json_response,
    mock_course_map,
    mock_learning_audio,
    mock_price_preview,
    mock_telegram_ready,
    page,
)


def open_lesson(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)
    page.route("**/api/miniapp/event", lambda r: json_response(r, {"ok": True}))
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1')")
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"),
              wait_until="networkidle")
    page.wait_for_function("() => !!(window.MAP && MAP.units)")
    expect(page.locator(".pmasc .hp-course .hp-head").first).to_be_visible()
    assert page.locator(".pmasc .hp-course").first.get_attribute("aria-hidden") == "true"
    page.evaluate("""() => {
        Flow.queue = Array.from({length: 8}, () => ({
            type:'meaning_guess', title:'Ma’nosini tanlang', prompt:'你好',
            options:['Salom','Rahmat'], correct_index:0
        }));
        HP=5; Flow.i=0; Flow.streak=0; Flow.graded=0; Flow.correct=0;
        document.getElementById('flow').classList.add('on');
        renderFlowCard();
    }""")


def test_panda_on_real_answer_buttons_and_existing_cast(page):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    open_lesson(page)
    coach = page.locator("#f-coach")
    expect(coach).to_have_attribute("data-panda-scene", "wave")
    poses = []
    for index, event in enumerate(("correct", "correct", "correct", "streak", "correct", "wrong")):
        if index:
            page.evaluate("() => { Flow.i++; renderFlowCard(); }")
        page.locator('#f-body .opt').nth(int(event == "wrong")).click()
        expect(coach).to_have_attribute("data-panda-scene", event)
        expect(page.locator("#f-barbtn")).to_be_enabled()
        poses.append(coach.locator("svg").get_attribute("class"))
        assert not page.locator("#fbar-char").evaluate(
            "el => el.getAnimations({subtree:true}).length"
        )
        if index == 4:  # the existing combo owns this beat
            assert not coach.evaluate("el => el.getAnimations({subtree:true}).length")
            page.evaluate("document.getElementById('combo').classList.remove('on')")
    assert poses[0] != poses[1] and poses[2] == poses[0]
    assert page.evaluate("[Flow.graded,Flow.correct,Flow.streak,HP]") == [6,5,0,4]
    page.evaluate("""() => {
        Flow.i++; HP=2; renderFlowCard();
        document.querySelectorAll('#f-body .opt')[1].click();
    }""")
    expect(coach).to_have_attribute("data-character","rabbit")
    expect(coach.locator(".hsk-character--rabbit")).to_have_count(1)
    assert not errors


@pytest.mark.parametrize("duplicate", [False, True])
def test_result_is_presentation_only_and_never_replays_duplicates(page, duplicate):
    completed, _preferences = complete_lesson(page, duplicate=duplicate)
    expect(page.locator("#lu-panda")).to_have_attribute(
        "data-panda-scene", "idle" if duplicate else "complete"
    )
    expect(page.locator("#lu-cta")).to_be_enabled()
    assert not page.locator("#levelup").evaluate("el=>el.classList.contains('cine')")
    assert len(completed) == 1


def test_missing_motion_and_reduced_motion_keep_visible_static_pose(page):
    page.emulate_media(reduced_motion="reduce")
    open_lesson(page)
    page.locator("#f-body .opt").first.click()
    expect(page.locator("#f-coach .hp-head")).to_be_visible()
    assert not page.locator("#f-coach").evaluate("el => el.getAnimations({subtree:true}).length")
    page.evaluate("() => { delete HSKCharacterMotion.pandaScene; Flow.i++; renderFlowCard(); }")
    expect(page.locator("#f-coach .hsk-character--panda")).to_be_visible()
    page.locator("#f-body .opt").first.click()
    assert page.evaluate("Flow.correct") == 2


def test_lab_scenes_stop_priority_and_cued_audio(page):
    page.goto(app_url("/character-lab.html"))
    target = page.locator("#panda-after")
    for button in page.locator("button[data-scene]").all():
        button.click()
        expect(target).to_have_attribute("data-panda-scene",button.get_attribute("data-scene"))
        assert target.evaluate("""el => {
            const jobs=el.getAnimations({subtree:true});
            return jobs.length>0 && jobs.every(a => a.effect.getComputedTiming().endTime < 5000);
        }""")
    assert target.evaluate("""host => {
        const {pandaScene, pandaStop}=HSKCharacterMotion;
        if(["complete","gift","trophy"].some(kind => pandaScene(host,{kind})))return false;
        const event={kind:"complete",confirmed:true,resultId:"A"};
        pandaScene(host,event);
        pandaScene(host,{kind:"idle"});
        if(host.dataset.pandaScene!=="complete")return false;
        pandaScene(host,event);
        if(host.getAnimations({subtree:true}).length)return false;
        const media=Object.assign(new EventTarget(),{paused:false,currentTime:.2});
        pandaScene(host,{kind:"talk", reset:true, media, cues:[[.1,.4]]});
        const jaw=host.querySelector(".hp-jaw");
        if(jaw.getAttribute("transform"))return false;
        media.currentTime=.6; media.dispatchEvent(new Event("timeupdate"));
        if(!jaw.getAttribute("transform"))return false;
        pandaStop(host);media.currentTime=.2;media.dispatchEvent(new Event("timeupdate"));
        return !!jaw.getAttribute("transform");
    }""")


def test_pwa_authenticated_document_lesson_on_configured_mobile_engine():
    import json
    import os
    from urllib.parse import urlsplit

    from playwright.sync_api import sync_playwright
    from test_pwa_progressive_sections import ORIGIN, STATIC, pwa_document

    payload = json.loads((STATIC / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    payload.update(authenticated=True, level="hsk1")
    payload["user"] = {
        "name": "Panda fixture", "avatar": "阿", "language": "uz",
        "is_paid": False, "state": "FREE", "onboarding_completed": True,
    }
    payload.setdefault("progress", {}).update(xp=0, streak=0, completed=0)
    document = pwa_document()
    errors = []

    def serve(route):
        path = urlsplit(route.request.url).path
        if path == "/iphone-pwa/course":
            route.fulfill(status=200, content_type="text/html", body=document)
        elif path == "/api/v3/pwa-auth/session":
            route.fulfill(status=200, json={"ok": True, "user_id": 31, "csrf": "fixture"})
        elif path == "/api/v3/pwa/map":
            route.fulfill(status=200, json=payload, headers={"X-HSK-PWA-User-ID": "31"})
        elif path.startswith("/api/"):
            route.fulfill(status=404, json={"ok": False})
        else:
            file = (STATIC / path.lstrip("/")).resolve()
            if file.is_file() and file.is_relative_to(STATIC.resolve()):
                route.fulfill(path=file)
            else:
                route.fulfill(status=404, body="")

    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            mobile = browser.new_page(viewport={"width": 320, "height": 568}, is_mobile=True)
            mobile.set_default_timeout(10000)
            mobile.on("pageerror", lambda error: errors.append(str(error)))
            mobile.route("**/*", serve)
            mobile.goto(ORIGIN + "/iphone-pwa/course?lang=uz", wait_until="domcontentloaded")
            mobile.wait_for_function("() => !!(window.MAP && MAP.units && window.HSKCharacterMotion)")
            expect(mobile.locator(".pmasc .hp-course .hp-head").first).to_be_visible()
            mobile.evaluate("""() => {
                Flow.queue=[{type:"meaning_guess",prompt:"我",options:["Men","U"],correct_index:0}];
                Flow.i=0;Flow.streak=0;
                document.getElementById('flow').classList.add('on');renderFlowCard();
            }""")
            mobile.locator("#f-body .opt").first.click()
            expect(mobile.locator("#f-coach")).to_have_attribute("data-panda-scene","correct")
            expect(mobile.locator("#f-coach .hp-head")).to_be_visible()
            expect(mobile.locator("#f-barbtn")).to_be_visible()
            assert not errors
        finally:
            browser.close()


def test_gift_only_after_positive_reward_receipt(page):
    open_lesson(page)
    requests = []

    def reply(route):
        requests.append(route.request.method)
        json_response(route, {
            "ok": True, "reward_type": "xp", "reward_value": 10, "awarded_xp": 10,
            "xp": 110, "reward_chest": {"ready": False},
        })

    page.route("**/api/miniapp/reward-chest/open", reply)
    page.evaluate("""() => {
        MAP.progress.reward_chest={ready:true}; App.openChest();
    }""")
    expect(page.locator("#lu-panda")).to_have_attribute("data-panda-scene", "gift")
    expect(page.locator("#lu-panda .hp-prize")).to_be_visible()
    assert requests == ["POST"]
    page.evaluate("""() => {
        App.closeChest(); App.renderChestOverlay(10,{ok:true,duplicate:true,reward_type:"xp",awarded_xp:0});
    }""")
    expect(page.locator("#lu-panda .hp-prize")).to_have_count(0)
    assert requests == ["POST"]


def test_correct_winds_up_and_result_kicks_out_before_settling(page):
    page.goto(app_url("/character-lab.html"))
    target = page.locator("#panda-after")

    def frame(ms):
        return target.evaluate("""(host, ms) => {
            host.getAnimations({subtree:true}).forEach(a => {a.pause(); a.currentTime=ms;});
            const box = host.getBoundingClientRect();
            const bounds = selector => host.querySelector(selector).getBoundingClientRect();
            const y = selector => (bounds(selector).top - box.top) / box.height;
            return {
                paw:y('.hp-right'), head:y('.hp-head'),
                spread:bounds('.hp-feet').width / box.width,
                shadow:bounds('.hc-shadow').width / box.width
            };
        }""", ms)

    page.locator('button[data-scene="correct"]').click()
    assert frame(130)["paw"] - frame(270)["paw"] > .17
    page.locator('button[data-scene="complete"]').click()
    gather, jump, settle = frame(143), frame(427), frame(1250)
    assert gather["head"] - jump["head"] > .2
    assert jump["spread"] > settle["spread"] + .1
    assert jump["shadow"] < settle["shadow"] * .55
    assert jump["head"] < settle["head"] < gather["head"]
