"""ALR-31: tomorrow's study time on the first-day streak screen and in Settings.

The same page on both hosts: the iPhone PWA (cookie + CSRF transport) and the
Telegram Mini App (signed ``initData`` transport).
"""
import json
import os
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.e2e.sounds import heard, listen, wait_heard
from tests.e2e.test_pwa_learning_parity import LearningPage
from tests.test_hsk_cues_contract import ROOT

KEY = "ignite:2026-12-22"
COPY = {
    "uz": {"cta": "Ertaga {} da!", "plain": "Ertagacha!", "other": "Boshqa vaqt", "title": "Qachon o'qigan qulay?",
           "auto": "Panda o'zi topsin", "error": "Saqlanmadi, qayta bosing", "panda": "Panda topadi"},
    "ru": {"cta": "Завтра в {}!", "plain": "До завтра!", "other": "Другое время", "title": "Когда удобнее учиться?",
           "auto": "Пусть Панда подберёт", "error": "Не сохранилось, нажмите ещё раз", "panda": "Подберёт Панда"},
    "tj": {"cta": "Фардо соати {}!", "plain": "То фардо!", "other": "Вақти дигар", "title": "Кай хондан қулай?",
           "auto": "Панда худаш ёбад", "error": "Захира нашуд, боз пахш кунед", "panda": "Панда меёбад"},
}
SIZES = [("uz", 320, 568), ("ru", 390, 640), ("tj", 430, 732), ("tj", 320, 568), ("ru", 320, 568)]


class StudyTimePage(LearningPage):
    """The PWA home with a pending first-day streak and a server that keeps the time."""

    def __init__(self, *, offer="19:40", ask_goal=False, state=None, **kwargs):
        super().__init__(**kwargs)
        self.sent, self.fail = [], False
        self.state = state or {"mode": "auto", "source": "default", "time": None}
        moment = {"kind": "ignite", "key": KEY, "trigger": "first", "previous_streak": 0, "ask_goal": ask_goal,
                  "goal": {"current": None, "choices": [7, 14, 30, 50], "xp": {"7": 35}}}
        if offer != "known":
            moment["study_time"] = {"time": offer}
        self.data["progress"].update({
            "streak": 1, "local_date": "2026-12-22", "week_start": "2026-12-21",
            "week_activity_dates": ["2026-12-22"], "moment": moment})

    def answer(self, body):
        self.sent.append(body)
        change = body.get("study_time")
        if change and self.fail:
            return 503, {"ok": False, "error": "unavailable"}
        reply = {"ok": True, "profile": {"goal": "hsk_exam", "goal_chosen": True, "daily_minutes": 10,
                                         "preferred_focus": "vocabulary",
                                         "streak_target_days": body.get("streak_target_days")}}
        if change:
            if change["mode"] == "fixed":
                self.state = {"mode": "fixed", "source": "fixed", "time": change["time"]}
            elif change["mode"] == "keep":
                self.state = {"mode": "auto", "source": "saved", "time": change["time"]}
            elif change["mode"] == "auto":
                self.state = {"mode": "auto", "source": "default", "time": None}
            reply["study_time"] = self.state
        return 200, reply

    def serve(self, route):
        if urlsplit(route.request.url).path == "/api/v3/pwa/preferences":
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            status, reply = self.answer(route.request.post_data_json)
            return route.fulfill(status=status, json=reply)
        return super().serve(route)

    def times(self):
        return [body["study_time"] for body in self.sent if "study_time" in body]


@pytest.fixture
def browser():
    with sync_playwright() as pw:
        engine = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            yield engine
        finally:
            engine.close()


def light(page):
    """Light the flame; reduced motion shows the whole screen at once."""
    expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"), timeout=7000)
    page.locator(".mo-hero").click()
    expect(page.locator("#lu-cta")).to_be_visible()


@pytest.mark.parametrize("lang,width,height", SIZES)
def test_the_button_names_tomorrows_time_and_keeps_it_softly(browser, lang, width, height):
    copy, fixture = COPY[lang], StudyTimePage(lang=lang)
    page = fixture.open(browser, width)
    page.set_viewport_size({"width": width, "height": height})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    light(page)
    # One screen, one button: only its words change, and nothing needs a scroll.
    expect(page.locator("#lu-cta")).to_have_text(copy["cta"].format("19:40"))
    expect(page.locator("#mo-time")).to_have_text(copy["other"])
    for part in ("#lu-cta", "#mo-time", ".mo-week", ".mo-bubble"):
        expect(page.locator(part)).to_be_in_viewport(ratio=1)
    boxes = page.evaluate("""() => {
        const box = s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
        return {time: box('#mo-time'), cta: box('#lu-cta'), week: box('.mo-week'), hero: box('.mo-hero'), count: box('.mo-count')};
    }""")
    assert boxes["hero"][3] <= boxes["count"][1] + 12, "the flame never covers the day count"
    assert boxes["week"][3] <= boxes["time"][1] and boxes["time"][3] <= boxes["cta"][1]
    assert boxes["time"][3] - boxes["time"][1] >= 44
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    page.wait_for_function("STUDY_TIME && STUDY_TIME.time === '19:40'")
    zone = page.evaluate("deviceZone()")
    # Two requests: a refused time never costs the moment's own report.
    assert sorted(fixture.sent, key=json.dumps) == sorted([
        {"moment": {"key": KEY, "action": "shown"}},
        {"moment": {"key": KEY, "action": "close"}},
        {"study_time": {"mode": "keep", "time": "19:40", "timezone": zone, "place": "streak"}},
    ], key=json.dumps)
    assert errors == []


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_another_time_is_fixed_and_the_button_says_it(browser, lang):
    copy, fixture = COPY[lang], StudyTimePage(lang=lang)
    page = fixture.open(browser, 320)
    page.set_viewport_size({"width": 320, "height": 568})
    light(page)
    page.locator("#mo-time").click()
    sheet = page.locator("#mo-ts")
    expect(sheet.locator("h2")).to_have_text(copy["title"])
    # The ready time nearest to the lesson is marked, so one more tap is enough.
    expect(sheet.locator('[data-time="19:00"]')).to_have_attribute("aria-checked", "true")
    for part in (".st-save", ".st-auto", "h2"):
        expect(sheet.locator(part)).to_be_in_viewport(ratio=1)
    sheet.locator('[data-time="08:00"]').click()
    fixture.fail = True
    sheet.locator(".st-save").click()
    expect(sheet.locator(".st-err")).to_have_text(copy["error"])
    expect(page.locator("#lu-cta")).to_have_text(copy["cta"].format("19:40"))
    fixture.fail = False
    sheet.locator(".st-save").click()
    expect(sheet).to_have_count(0)
    expect(page.locator("#lu-cta")).to_have_text(copy["cta"].format("08:00"))
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    page.wait_for_timeout(200)
    # The picked time is fixed; the button sends no second, soft one.
    assert [(t["mode"], t.get("time")) for t in fixture.times()] == [("fixed", "08:00"), ("fixed", "08:00")]
    assert fixture.sent[-1] == {"moment": {"key": KEY, "action": "close"}}


def test_an_own_time_and_back_to_automatic(browser):
    fixture = StudyTimePage(lang="uz")
    page = fixture.open(browser, 390)
    light(page)
    page.locator("#mo-time").click()
    page.locator("#mo-ts input[type=time]").fill("06:35")
    expect(page.locator('#mo-ts [aria-checked="true"]')).to_have_count(0)
    page.locator("#mo-ts .st-save").click()
    expect(page.locator("#lu-cta")).to_have_text("Ertaga 06:35 da!")
    page.locator("#mo-time").click()
    expect(page.locator("#mo-ts input[type=time]")).to_have_value("06:35")
    page.locator("#mo-ts .st-auto").click()
    expect(page.locator("#lu-cta")).to_have_text("Ertagacha!")
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    page.wait_for_timeout(200)
    assert [t["mode"] for t in fixture.times()] == ["fixed", "auto"]


@pytest.mark.parametrize("offer,asks", [(None, True), ("known", False)])
def test_at_night_or_with_a_known_time_the_button_stays(browser, offer, asks):
    fixture = StudyTimePage(lang="uz", offer=offer)
    page = fixture.open(browser, 390)
    light(page)
    expect(page.locator("#lu-cta")).to_have_text("Ertagacha!")
    expect(page.locator("#mo-time")).to_have_count(1 if asks else 0)
    if asks:
        page.locator("#mo-time").click()
        expect(page.locator('#mo-ts [aria-checked="true"]')).to_have_count(0)
        expect(page.locator("#mo-ts .st-save")).to_be_disabled()
        # A tap beside the sheet closes it and changes nothing.
        page.mouse.click(195, 40)
        expect(page.locator("#mo-ts")).to_have_count(0)
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    assert fixture.times() == []


def test_the_goal_question_still_follows(browser):
    fixture = StudyTimePage(lang="uz", ask_goal=True)
    page = fixture.open(browser, 390)
    light(page)
    page.locator("#lu-cta").click()
    page.locator('.mo-opt[data-goal="7"]').click()
    expect(page.locator("#mo-time")).to_have_count(0)
    page.locator("#lu-cta").click()
    expect(page.locator("#levelup")).not_to_have_class(re.compile(r"\bon\b"))
    assert [(t["mode"], t["time"]) for t in fixture.times()] == [("keep", "19:40")]
    assert fixture.sent[-1] == {"moment": {"key": KEY, "action": "goal"}, "streak_target_days": 7}


def test_the_choice_ticks_and_the_kept_time_rings_once(browser):
    fixture = StudyTimePage(lang="uz")
    page = fixture.open(browser, 390)
    # The flame screen brings the sounds with it: it catches, burns and today joins the week.
    listen(page)
    light(page)
    wait_heard(page, "blaze", "today")
    page.locator("#mo-time").click()
    page.evaluate("PLAYED.length = 0")
    sheet = page.locator("#mo-ts")
    sheet.locator('[data-time="08:00"]').click()
    wait_heard(page, "tick")
    fixture.fail = True
    sheet.locator(".st-save").click()
    expect(sheet.locator(".st-err")).not_to_be_empty()
    assert heard(page) == ["tick"], "a failed save never rings"
    fixture.fail = False
    sheet.locator(".st-save").click()
    expect(page.locator("#lu-cta")).to_have_text("Ertaga 08:00 da!")
    assert heard(page) == ["tick", "set"]


def test_the_flame_catches_before_it_burns(browser):
    page = StudyTimePage(lang="uz").open(browser, 390)
    page.emulate_media(reduced_motion="no-preference")
    expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"), timeout=7000)
    listen(page)
    page.locator(".mo-hero").click()
    wait_heard(page, "kindle", "blaze")
    expect(page.locator("#lu-cta")).to_be_visible(timeout=9000)
    assert heard(page) == ["kindle", "blaze", "today"]


def test_the_page_makes_the_sounds_of_the_android_app(browser):
    kotlin = (ROOT / "android/app/src/test/java/com/pomp/hskai/core/design/components/HskCuesTest.kt").read_text()
    rows = re.findall(r"Golden\(HskMoment\.(\w+), (\d+), listOf\(([^)]*)\)\)", kotlin)
    page = StudyTimePage(lang="uz").open(browser, 390)
    page.add_script_tag(url="/course_v3_data/hsk-cues.js")
    made = page.evaluate("""() => Object.entries(HSKCues.score).map(([name, cue]) => {
        const pcm = HSKCues.render(cue), sums = [0, 0, 0, 0];
        pcm.forEach((v, i) => { sums[Math.min(3, Math.floor(i * 4 / pcm.length))] += Math.abs(v) * 32767; });
        return [name.toUpperCase(), pcm.length, sums.map(sum => sum / (pcm.length / 4))];
    })""")
    assert [(name, int(size)) for name, size, _ in rows] == [(name, size) for name, size, _ in made]
    for (name, _, quarters), (_, _, sizes) in zip(rows, made):
        assert sizes == pytest.approx([float(v) for v in quarters.split(",")], abs=0.06), name


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_settings_show_and_change_the_time(browser, lang):
    copy = COPY[lang]
    fixture = StudyTimePage(lang=lang, state={"mode": "auto", "source": "habit", "time": "07:30"})
    fixture.data["progress"].pop("moment")
    page = fixture.open(browser, 390)
    page.wait_for_function("window.MAP?.authenticated && window.PWA_COURSE_USER_ID === 31")
    page.evaluate("App.openSettings();App.pwaStudySheet()")
    row = page.locator('#sheet [onclick="App.pwaStudyTimeSheet()"]')
    expect(row.locator(".sv")).to_contain_text("07:30")
    row.click()
    expect(page.locator("#sheet .st-sheet")).to_be_visible()
    # A learned time is not the learner's own choice, so nothing is marked.
    expect(page.locator('#sheet [aria-checked="true"]')).to_have_count(0)
    page.locator('#sheet [data-time="22:00"]').click()
    page.locator("#sheet .st-save").click()
    expect(row.locator(".sv")).to_contain_text("22:00")
    row.click()
    expect(page.locator('#sheet [data-time="22:00"]')).to_have_attribute("aria-checked", "true")
    expect(page.locator("#sheet .st-auto")).to_have_text(copy["auto"])
    page.locator("#sheet .st-auto").click()
    expect(row.locator(".sv")).to_contain_text(copy["panda"])
    assert {t.get("place") for t in fixture.times() if t["mode"] != "show"} == {"settings"}


def test_the_telegram_host_offers_and_changes_the_same_time():
    from tests.e2e import test_course_moments_ignition as ignition

    with sync_playwright() as pw:
        engine = pw.chromium.launch()
        try:
            page = engine.new_page(viewport={"width": 320, "height": 568}, is_mobile=True, reduced_motion="reduce")
            ignition.route_static_files(page)
            server, proofs = StudyTimePage(lang="uz"), []

            def reply(route):
                proofs.append(route.request.headers.get("x-telegram-init-data"))
                status, body = server.answer(json.loads(route.request.post_data))
                ignition.json_response(route, body, status=status)

            page.route("**/api/v3/preferences", reply)
            ignition.finish_lesson(page, {**ignition.moment(ask_goal=False), "study_time": {"time": "19:40"}})
            light(page)
            expect(page.locator("#lu-cta")).to_have_text("Ertaga 19:40 da!")
            for part in ("#lu-cta", "#mo-time"):
                expect(page.locator(part)).to_be_in_viewport(ratio=1)
            page.locator("#mo-time").click()
            page.locator('#mo-ts [data-time="13:00"]').click()
            page.locator("#mo-ts .st-save").click()
            expect(page.locator("#lu-cta")).to_have_text("Ertaga 13:00 da!")
            assert server.times()[-1]["mode"] == "fixed" and server.times()[-1]["time"] == "13:00"
            assert proofs and set(proofs) == {"query_id=smoke"}
        finally:
            engine.close()
