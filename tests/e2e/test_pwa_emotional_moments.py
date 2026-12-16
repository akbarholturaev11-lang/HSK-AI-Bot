"""Exercise server-backed year, milestone and freeze cards in the PWA host."""
import json
import os
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from test_miniapp_smoke import (
    STATIC_ROOT, app_url, json_response, mock_course_map, mock_price_preview, mock_telegram_ready, page,
)
from tests.e2e.test_pwa_learning_parity import LearningPage

YEAR = {"year": 2026, "key": "year:2026", "days": 42, "lessons": 21, "xp": 1350, "words": 7}
MOMENTS = {
    "year": {"kind": "year", "key": YEAR["key"]},
    "goal_reached": {"kind": "goal_reached", "key": "goal-reached:2026-12-23:7", "streak": 7, "xp": 35,
                     "goal": {"current": 7, "choices": [14, 30, 50], "xp": {"14": 140, "30": 210, "50": 350}}},
    "freeze_used": {"kind": "freeze_used", "key": "freeze-used:2026-12-23", "streak": 5, "days": 1},
}
COPY = {
    "uz": ("Maqsadga yetdingiz!", "Muzlatish seriyangizni saqlab qoldi!"),
    "ru": ("Цель достигнута!", "Заморозка спасла ваш ударный режим!"),
    "tj": ("Ба мақсад расидед!", "Яхкунӣ силсилаи шуморо наҷот дод!"),
}


class EmotionalMomentPage(LearningPage):
    def __init__(self, *, lang, kind):
        super().__init__(lang=lang)
        self.reports = []
        self.year_requests = 0
        self.data["progress"].update(
            local_date="2026-12-23", week_start="2026-12-21",
            week_activity_dates=["2026-12-21", "2026-12-23"], moment=MOMENTS[kind],
        )
        if kind == "freeze_used":
            self.data["progress"]["streak_freezes"] = {"days": ["2026-12-22"]}

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if path == "/api/v3/pwa/preferences":
            assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
            self.reports.append(route.request.post_data_json)
            route.fulfill(json={"ok": True, "profile": {
                "streak_target_days": route.request.post_data_json.get("streak_target_days"),
            }})
        elif path == "/api/v3/pwa/year-review":
            self.year_requests += 1
            route.fulfill(json={"ok": True, "review": YEAR})
        else:
            super().serve(route)


def walk_moment(page, fixture, kind, lang, tmp_path):
    overlay = page.locator("#levelup")
    button = overlay.locator("#lu-cta")
    expect(overlay).to_have_class(re.compile(r"\bon\b"), timeout=7000)
    if kind == "year":
        # ALR-30: story cards changed by a vertical swipe, no Next button.
        expect(overlay.locator(".mo-st-big")).to_have_text("2026")
        page.keyboard.press("ArrowDown")
        expect(overlay.locator(".mo-st-line .mo-st-num")).to_have_text("42")
        page.screenshot(path=str(tmp_path / f"{kind}_{lang}.png"))
        overlay.locator(".mo-st-x").click()
        assert fixture.year_requests == 1
    elif kind == "goal_reached":
        expect(overlay.locator(".mo-bubble")).to_have_text(COPY[lang][0])
        expect(overlay.locator(".mo-xp")).to_have_text("+35 XP")
        page.screenshot(path=str(tmp_path / f"{kind}_{lang}.png"))
        button.click()
        expect(overlay.locator(".mo-opt[data-goal='14']")).to_be_visible()
        expect(button).to_be_disabled()
        overlay.locator(".mo-opt[data-goal='14']").click()
        expect(button).to_be_enabled()
        button.click()
    else:
        expect(overlay.locator(".mo-bubble")).to_have_text(COPY[lang][1])
        expect(overlay.locator(".mo-dot.ice")).to_have_count(1)
        page.screenshot(path=str(tmp_path / f"{kind}_{lang}.png"))
        button.click()
    expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
    page.evaluate("renderAll()")
    page.wait_for_timeout(1100)  # the actual (900 ms) home-moment scheduling interval
    expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
    expected = ["shown", "goal" if kind == "goal_reached" else "close"]
    assert [item["moment"]["action"] for item in fixture.reports] == expected
    assert all(item["moment"]["key"] == MOMENTS[kind]["key"] for item in fixture.reports)
    if kind == "goal_reached":
        assert fixture.reports[-1]["streak_target_days"] == 14


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("kind", MOMENTS)
def test_course_home_uses_server_moment_once(kind, lang, tmp_path):
    fixture = EmotionalMomentPage(lang=lang, kind=kind)
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            walk_moment(page, fixture, kind, lang, tmp_path)
        finally:
            browser.close()


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("kind", MOMENTS)
def test_telegram_course_home_uses_server_moment_once(page, kind, lang, tmp_path):
    fixture = EmotionalMomentPage(lang=lang, kind=kind)
    mock_telegram_ready(page)
    mock_price_preview(page)
    mock_course_map(page, language=lang)
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data.update(authenticated=True, level="hsk1", notify={"enabled": True},
                user={"name": "Moment", "avatar": "阿", "language": lang, "is_paid": False, "referral_code": ""})
    data["progress"] = fixture.data["progress"]

    def save_preferences(route):
        body = route.request.post_data_json
        fixture.reports.append(body)
        json_response(route, {"ok": True, "profile": {"streak_target_days": body.get("streak_target_days")}})

    def year_review(route):
        fixture.year_requests += 1
        json_response(route, {"ok": True, "review": YEAR})

    page.emulate_media(reduced_motion="reduce")
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))
    page.route("**/api/v3/preferences", save_preferences)
    page.route("**/api/v3/year-review", year_review)
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');")
    page.goto(app_url(f"/course-v3.html?lang={lang}&level=hsk1&onboarded=1"), wait_until="networkidle")
    walk_moment(page, fixture, kind, lang, tmp_path)


class RewardChestPage(LearningPage):
    def __init__(self, *, lang):
        super().__init__(lang=lang)
        self.chest_requests = 0
        self.data["progress"]["reward_chest"] = {"ready": True, "progress": 85, "next_xp": 0}

    def serve(self, route):
        if urlsplit(route.request.url).path != "/api/v3/pwa/reward-chest/open":
            return super().serve(route)
        assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
        self.chest_requests += 1
        self.data["progress"]["reward_chest"] = {"ready": False, "progress": 85, "next_xp": 95}
        route.fulfill(json={
            "ok": True, "reward_type": "freeze", "reward_value": 1,
            "reward_chest": self.data["progress"]["reward_chest"],
            "streak_freezes": {"count": 1, "max": 2, "days": []},
        })


@pytest.mark.parametrize("lang,expected", [
    ("uz", "+1 muzlatish"), ("ru", "+1 заморозка"), ("tj", "+1 яхкунӣ"),
])
def test_pwa_chest_shows_freeze_not_xp_even_without_moments_script(lang, expected, tmp_path):
    fixture = RewardChestPage(lang=lang)
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            page.evaluate("delete window.HSKMoments; App.openChest()")
            expect(page.locator("#chestxp.in")).to_have_text(expected, timeout=10000)
            page.screenshot(path=str(tmp_path / f"chest_freeze_{lang}.png"))
            page.locator("#lu-cta").click()
            page.evaluate("App.openChest()")
            expect(page.locator("#sheet")).to_be_visible()
            assert fixture.chest_requests == 1
        finally:
            browser.close()


class RepairPage(LearningPage):
    def __init__(self, *, lang, pro):
        super().__init__(lang=lang)
        self.data["user"]["is_paid"] = pro
        self.data["progress"].update(
            local_date="2026-12-23", week_start="2026-12-21", moment=None,
            streak_repair={"streak": 9, "until": "2026-12-24"} if pro else None,
        )
        self.repairs = []

    def serve(self, route):
        if urlsplit(route.request.url).path != "/api/v3/pwa/preferences":
            return super().serve(route)
        assert route.request.headers.get("x-hsk-pwa-csrf") == "test-csrf"
        body = route.request.post_data_json
        assert body == {"streak_repair": True}
        self.repairs.append(body)
        if len(self.repairs) == 1:
            route.fulfill(status=409, json={"ok": False, "error": "streak_repair_unavailable"})
        else:
            self.data["progress"]["streak_repair"] = None
            route.fulfill(json={"ok": True, "profile": {}})


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("pro", [False, True])
def test_pwa_repair_respects_server_eligibility_and_does_not_claim_failed_save(lang, pro, tmp_path):
    fixture = RepairPage(lang=lang, pro=pro)
    with sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser)
            overlay = page.locator("#levelup")
            repair = page.locator(".mo-repair")
            button = overlay.locator("#lu-cta")
            if not pro:
                page.wait_for_timeout(1100)
                expect(repair).to_have_count(0)
                assert not fixture.repairs
                return
            expect(repair).to_be_visible(timeout=7000)
            button.click()
            expect(repair.locator(".mo-err")).not_to_be_empty()
            expect(repair).not_to_have_class(re.compile(r"\blit\b"))
            expect(repair.locator(".mo-later")).to_be_enabled()
            button.click()
            expect(repair).to_have_class(re.compile(r"\blit\b"))
            expect(repair.locator(".mo-later")).to_have_count(0)
            page.screenshot(path=str(tmp_path / f"streak_repaired_{lang}.png"))
            button.click()
            expect(overlay).not_to_have_class(re.compile(r"\bon\b"))
            assert len(fixture.repairs) == 2
        finally:
            browser.close()
