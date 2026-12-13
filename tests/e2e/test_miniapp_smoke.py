import json
import os
import re
import base64
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
expect = playwright_api.expect
sync_playwright = playwright_api.sync_playwright


APP_ROOT = Path(__file__).resolve().parents[2]
STATIC_ROOT = APP_ROOT / "app/static"
STATIC_BASE_URL = "http://hsk-ai.local"
TELEGRAM_SDK_ROUTE = re.compile(r".*/(?:js|assets)/telegram-web-app\.js(?:\?.*)?$")
BASE_URL = os.getenv("MINIAPP_E2E_BASE_URL", STATIC_BASE_URL).rstrip("/")


def app_url(path):
    return f"{BASE_URL}/{path.lstrip('/')}"


def json_response(route, payload, *, status=200, headers=None):
    route.fulfill(
        status=status,
        content_type="application/json",
        body=json.dumps(payload),
        headers=headers,
    )


def route_static_files(page):
    static_root = STATIC_ROOT.resolve()

    def handle_static(route):
        path = urlparse(route.request.url).path.lstrip("/") or "course-v3.html"
        aliases = {"audio/words/index.js": "audio/words-index.js", "audio/words/client.js": "audio/words-client.js"}
        file_path = (STATIC_ROOT / aliases.get(path, path)).resolve()
        if not str(file_path).startswith(str(static_root)) or not file_path.exists():
            route.fulfill(status=404, content_type="text/plain", body="not found")
            return
        content_types = {
            ".css": "text/css",
            ".js": "application/javascript",
            ".json": "application/json",
            ".html": "text/html",
            ".webp": "image/webp",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".svg": "image/svg+xml",
        }
        is_text = file_path.suffix in {".css", ".js", ".json", ".html"}
        route.fulfill(
            status=200,
            content_type=content_types.get(file_path.suffix, "application/octet-stream"),
            body=(
                file_path.read_text(encoding="utf-8")
                if is_text
                else file_path.read_bytes()
            ),
        )

    page.route(re.compile(r"^http://hsk-ai\.local/(?!api/).*"), handle_static)
    page.route(
        TELEGRAM_SDK_ROUTE,
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body=(
                "window.Telegram=window.Telegram||{WebApp:{initData:'',"
                "ready(){},expand(){},close(){},setHeaderColor(){},setBackgroundColor(){},"
                "BackButton:{show(){},hide(){},onClick(){}}}};"
            ),
        ),
    )
    page.route(
        re.compile(r"^https://cdnjs\.cloudflare\.com/.*"),
        lambda route: route.fulfill(status=200, content_type="text/css", body=""),
    )
    page.route(
        "**/api/v3/desktop-download/status*",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "enabled": False,
                "platforms": {"macos": False, "windows": False},
                "versions": {"macos": None, "windows": None},
                "promo": {"eligible": False, "placements": {}},
            },
        ),
    )
    # Startup checks course-track promotion in the background even while a
    # lesson is open. Keep that request local; DNS timing differs by platform.
    # Dedicated track/promotion tests register their own response afterwards.
    page.route(
        "**/api/v3/course-tracks",
        lambda route: json_response(route, {
            "ok": True,
            "active_track": "hsk20",
            "active_level": "hsk1",
            "tracks": {
                "hsk20": {"track": "hsk20", "level": "hsk1", "completed_lessons_count": 0},
            },
            "hsk30_promo": {"eligible": False},
        }),
    )
    page.route(
        "**/api/v3/trial/status",
        lambda route: json_response(
            route, {"ok": True, "trial": {"eligible": False, "active": False}}
        ),
    )
    page.route(
        "**/api/v3/ad?*",
        lambda route: json_response(route, {"ok": True, "ad": None}),
    )
    mock_private_lesson_routes(page)
    page.route(
        "**/api/admin-miniapp/desktop-stats",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "period": "all_time",
                "desktop": {
                    "funnel": {},
                    "active": {"dau": 0, "wau": 0, "mau": 0},
                    "platforms": {"active_users_30d": {}},
                    "ai_pack": {},
                    "sync": {},
                    "versions": {},
                    "notes": {},
                },
            },
        ),
    )


@pytest.fixture()
def page():
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except playwright_api.Error as exc:
            if "Executable doesn't exist at" in str(exc):
                pytest.skip(f"Playwright Chromium is not installed: {exc}")
            raise
        context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
        page = context.new_page()
        if BASE_URL == STATIC_BASE_URL:
            route_static_files(page)
        yield page
        context.close()
        browser.close()


def mock_price_preview(page):
    page.route(
        "**/api/subscription-miniapp/overview",
        lambda route: json_response(route, {"ok": False, "error": "preview_unavailable"}),
    )


def mock_telegram_ready(page, init_data="query_id=smoke", user_id=None):
    """Telegram WebApp stub'ni bo'sh bo'lmagan initData bilan qaytaradi, shunda
    Mini App auth-gate ko'rsatmasdan map'ni yuklaydi (static rejim)."""
    page.route(
        TELEGRAM_SDK_ROUTE,
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body=(
                "window.Telegram={WebApp:{initData:'" + init_data + "',initDataUnsafe:"
                + json.dumps({"user": {"id": user_id}} if user_id is not None else {}) + ","
                "ready(){},expand(){},close(){},setHeaderColor(){},setBackgroundColor(){},"
                "HapticFeedback:{impactOccurred(){},notificationOccurred(){},selectionChanged(){}},"
                "openTelegramLink(){},openLink(){},showConfirm(){},"
                "BackButton:{show(){},hide(){},onClick(){}}}};"
            ),
        ),
    )


def mock_telegram_desktop_download(
    page,
    *,
    platform="tdesktop",
    native_download=True,
    native_accept=True,
    confirm=True,
):
    download_method = (
        "downloadFile(params,cb){window.__downloadFileParams=params;cb("
        + ("true" if native_accept else "false")
        + ");},"
        if native_download
        else ""
    )
    confirm_value = "true" if confirm else "false"
    page.route(
        TELEGRAM_SDK_ROUTE,
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body=(
                "window.Telegram={WebApp:{initData:'query_id=desktop-smoke',"
                "initDataUnsafe:{user:{id:42}},platform:'"
                + platform
                + "',ready(){},expand(){},close(){window.__closed=true;},"
                "setHeaderColor(){},setBackgroundColor(){},"
                "HapticFeedback:{impactOccurred(){},notificationOccurred(){},selectionChanged(){}},"
                + download_method
                + "openLink(url){window.__openedLink=url;},"
                "showConfirm(message,cb){window.__confirmMessage=message;cb("
                + confirm_value
                + ");},BackButton:{show(){},hide(){},onClick(){}}}};"
            ),
        ),
    )


def mock_desktop_release_status(page, payload=None):
    if payload is None:
        payload = {
            "ok": True,
            "enabled": True,
            "platforms": {"macos": True, "windows": True},
            "versions": {"macos": "1.0.0", "windows": "1.0.0"},
            "downloads": {
                "macos": "https://downloads.example/downloads/macos",
                "windows": "https://downloads.example/downloads/windows",
            },
            "promo": {
                "eligible": True,
                "cooldown_days": 14,
                "placements": {
                    "profile": True,
                    "home_prompt": True,
                    "lesson_end_promo": True,
                    "ad_promo": True,
                },
            },
        }
    page.route(
        "**/api/v3/desktop-download/status*",
        lambda route: json_response(route, payload),
    )


def mock_course_map(page, *, level="hsk1", language="uz", sales_offer=None):
    """Static rejimda ``/api/v3/map`` ni haqiqiy statik map fayli asosida
    (auth qilingan, bepul user) mock qiladi — real backend'siz sahifa render'i
    uchun."""
    data = json.loads((STATIC_ROOT / f"course_v3_data/{level}.json").read_text(encoding="utf-8"))
    data["authenticated"] = True
    data["level"] = level
    progress = data.setdefault("progress", {})
    progress.setdefault("xp", 0)
    progress.setdefault("streak", 0)
    progress["completed"] = 0
    data["user"] = {
        "name": "Smoke Test",
        "avatar": "阿",
        "language": language,
        "is_paid": False,
        "referral_code": "",
    }
    data["notify"] = {"enabled": True}
    if sales_offer is not None:
        data["sales_offer"] = sales_offer
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))
    mock_private_lesson_routes(page, level=level)


def mock_private_lesson_routes(page, *, level="hsk1"):
    """Private transport fixtures shared by ordinary and custom-map flows.

    These mock only browser transport; API auth/access is tested with ASGI.
    Register again after a test catch-all so specific lesson routes take priority.
    """
    page.route(
        "**/api/v3/lesson/start",
        lambda route: json_response(route, {"ok": True, "allowed": True}),
    )

    def lesson_file(level, order):
        return json.loads(
            (STATIC_ROOT / f"course_v3_data/{level}/lesson_{order:02d}.json")
            .read_text(encoding="utf-8")
        )

    def private_headers(route):
        if not route.request.headers.get("x-telegram-init-data"):
            json_response(route, {"ok": False, "error": "invalid_telegram_init_data"},
                          status=401, headers={"Cache-Control": "no-store"})
            return False
        return True

    def lesson_content(route):
        if not private_headers(route):
            return
        parts = urlparse(route.request.url).path.rstrip("/").split("/")
        if len(parts) < 2:
            json_response(route, {"ok": False}, status=404)
            return
        try:
            payload = lesson_file(parts[-2], int(parts[-1]))
        except (OSError, ValueError, json.JSONDecodeError):
            json_response(route, {"ok": False}, status=404)
            return
        json_response(route, payload, headers={"Cache-Control": "no-store"})

    page.route(re.compile(r".*/api/v3/lesson/content/[^/]+/\d+(?:\?.*)?$"), lesson_content)

    def foundation_content(route):
        if not private_headers(route):
            return
        foundation = lesson_file("hsk1", 1).get("foundation")
        json_response(route, {"ok": True, "foundation": foundation},
                      headers={"Cache-Control": "no-store"})

    page.route("**/api/v3/lesson/foundation", foundation_content)

    def sales_preview(route):
        lesson = lesson_file("hsk1", 3)
        json_response(route, {
            "ok": True,
            "outcome": lesson["outcome"],
            "next_outcome_preview": lesson["next_outcome_preview"],
        })

    page.route("**/api/v3/lesson/sales-preview", sales_preview)

    def skip_test(route):
        if not private_headers(route):
            return
        payload = route.request.post_data_json or {}
        requested_level = str(payload.get("level") or level)
        lesson_order = int(payload.get("lesson_id") or 0)
        lesson = lesson_file(requested_level, lesson_order)
        cards = [card for section in lesson.get("sections", [])
                 for card in section.get("cards", [])
                 if card.get("type") in {
                     "meaning_guess", "pinyin_choice", "translation_choice",
                     "hanzi_choice", "gap_fill", "listening_choice", "quick_quiz",
                     "sentence_builder", "match_pairs",
                 }][:6]
        json_response(route, {
            "ok": bool(cards), "level": requested_level,
            "lesson_order": lesson_order, "questions": cards,
        }, status=200 if cards else 409,
            headers={"Cache-Control": "no-store"})

    page.route("**/api/v3/lesson/skip-test", skip_test)


def mock_learning_audio(page):
    sample_audio = (STATIC_ROOT / "audio/tour/uz/f01.wav").read_bytes()
    page.route(
        re.compile(r".*/api/v3/tts(\?.*)?$"),
        lambda route: route.fulfill(status=200, content_type="audio/wav", body=sample_audio),
    )
    page.route(
        re.compile(r".*/api/v3/clientlog$"),
        lambda route: route.fulfill(status=204, body=""),
    )
    page.route(
        re.compile(r".*/audio/tour/.*"),
        lambda route: route.fulfill(status=200, content_type="audio/wav", body=sample_audio),
    )
    page.route(
        re.compile(r".*/audio/words/[^/?]+\.mp3(?:\?.*)?$"),
        lambda route: route.fulfill(status=200, content_type="audio/wav", body=sample_audio),
    )
    # CSS @font-face declarations can still resolve CDN asset URLs even when
    # the stylesheet itself is mocked. Keep offline browser smoke deterministic.
    page.route(
        re.compile(r"^https://cdnjs\.cloudflare\.com/.*"),
        lambda route: route.fulfill(status=200, content_type="text/css", body=""),
    )


def test_course_v3_opens_static_map_and_query_lesson_sheet(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)
    page.add_init_script(
        """
        localStorage.setItem("hsk_v3_onb", "1");
        localStorage.setItem("hsk_v3_level", "hsk1");
        """
    )

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&lesson=1&onboarded=1"), wait_until="networkidle")

    splash = page.locator("#hsk-launch-splash")
    expect(splash).to_be_visible()
    expect(page.locator("#sheet")).to_have_class(re.compile(r"\bon\b"))
    assert page.evaluate(
        """() => document.elementFromPoint(innerWidth / 2, innerHeight / 2)
            ?.closest("#hsk-launch-splash") !== null"""
    )
    expect(page.locator("#s-course")).to_contain_text("HSK 1")
    expect(page.locator("#s-course")).to_contain_text("你好")
    expect(page.locator("#sheet")).to_contain_text("你好")
    expect(page.locator("#sheet")).to_contain_text("Yangi so'zlar")


def test_hsk30_release_reminder_is_centered_and_precedes_app_open_ad(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)
    page.add_init_script("localStorage.setItem('hsk_v3_onb', '1');")

    status = {
        "ok": True,
        "active_track": "hsk20",
        "active_level": "hsk1",
        "tracks": {
            "hsk20": {"track": "hsk20", "level": "hsk1", "completed_lessons_count": 0},
            "hsk30": {
                "track": "hsk30",
                "level": "nhsk1",
                "completed_lessons_count": 0,
                "access": {
                    "feature_enabled": True,
                    "paid_access": False,
                    "permanently_unlocked": False,
                    "allowed": False,
                    "reason": "hsk30_unlock_required",
                },
                "live_levels": ["nhsk1"],
            },
        },
        "hsk30_unlock": {"payment_enabled": False, "price_tjs": 0},
        "hsk30_promo": {"eligible": True, "recommended_level": "nhsk1"},
    }
    page.route("**/api/v3/course-tracks", lambda route: json_response(route, status))
    page.route(
        "**/api/v3/course-tracks/promo-shown",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "hsk30_promo": {
                    "recorded": True,
                    "recommended_level": "nhsk1",
                },
            },
        ),
    )

    app_open_ad_requests = []
    page.on(
        "request",
        lambda request: app_open_ad_requests.append(request.url)
        if "/api/v3/ad" in request.url
        else None,
    )
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")

    dialog = page.get_by_role("dialog", name="HSK 3.0 ni oching")
    expect(dialog).to_be_visible(timeout=6_000)
    expect(dialog).to_contain_text("Yangi darsliklar asosidagi kursni boshlang.")
    centered = page.locator("#sheet .si").evaluate(
        "node => Math.abs((node.getBoundingClientRect().top + node.getBoundingClientRect().bottom) / 2 - innerHeight / 2)"
    )
    assert centered < 8
    assert app_open_ad_requests == []

    dialog.get_by_role("button", name="HSK 2.0 da qolish").click()
    expect(page.locator("#sheet")).not_to_have_class(re.compile(r"\bon\b"))


def test_course_v3_onboarding_asks_level_then_goal_and_sends_both(page):
    """Onboarding ikkita savol so'raydi: daraja va MAQSAD.

    Maqsad ilgari `hsk_exam` konstantasi edi (localStorage kalitini hech kim
    yozmasdi), ya'ni o'quvchi tanlovi umuman yo'q edi. Endi u kunlik rejaning
    vaznini o'zgartiradi, shuning uchun serverga haqiqatan yetib borishi
    testda qotiriladi.
    """
    mock_telegram_ready(page)
    page.route("**/api/v3/course-tracks", lambda route: json_response(route, {
        "ok": True, "active_track": "hsk20",
        "tracks": {"hsk30": {"access": {"feature_enabled": False}}},
    }))
    sent = []
    page.route(
        "**/api/miniapp/event",
        lambda route: json_response(route, {"ok": True}),
    )

    def capture_onboarding(route):
        sent.append(json.loads(route.request.post_data))
        json_response(
            route,
            {"ok": True, "level": "hsk2", "lesson": 1, "tab": "course"},
        )

    page.route("**/api/miniapp/onboarding", capture_onboarding)

    page.goto(app_url("/course_v3_onboarding.html?lang=uz"), wait_until="networkidle")

    # 1-ekran: xush kelibsiz
    page.get_by_role("button", name="Boshlash").click()
    # The existing course-version step precedes level selection.
    page.get_by_role("button", name="Davom etish").click()

    # 2-ekran: daraja
    expect(page.locator("#stage")).to_contain_text("Xitoy tilini qanchalik bilasiz")
    page.locator(".lv", has_text="HSK 2").click()
    page.get_by_role("button", name="Davom etish").click()

    # 3-ekran: maqsad. Tanlangan daraja bosiladigan variant EMAS, ingichka
    # xulosa satri bo'lib ko'rinadi — aks holda o'quvchi uni ham variant deb
    # o'ylardi.
    expect(page.locator("#stage")).to_contain_text("Xitoy tili sizga nima uchun kerak")
    expect(page.locator(".chosen")).to_contain_text("HSK 2")
    assert page.locator("#stage .lv").count() == 5

    page.locator(".lv", has_text="Sayohat").click()
    page.get_by_role("button", name="Birinchi darsni boshlash").click()

    page.wait_for_url(re.compile(r"course-v3\.html"))
    assert sent, "onboarding payload serverga yuborilmadi"
    assert sent[0]["level"] == "hsk2"
    assert sent[0]["goal"] == "travel"


def test_course_v3_onboarding_save_locks_choices_and_retries_server_error(page):
    mock_telegram_ready(page)
    page.route("**/api/miniapp/onboarding/status?*", lambda route: json_response(route, {"ok": True, "saved": False}))
    page.route("**/api/v3/course-tracks", lambda route: json_response(route, {
        "ok": True, "active_track": "hsk20",
        "tracks": {"hsk30": {"access": {"feature_enabled": False}}},
    }))
    page.route("**/api/miniapp/event", lambda route: json_response(route, {"ok": True}))
    page.route(
        "**/course-v3.html?*",
        lambda route: route.fulfill(status=200, content_type="text/html", body="<p>Course</p>"),
    )
    pending = []
    sent = []

    def capture_onboarding(route):
        sent.append(json.loads(route.request.post_data))
        pending.append(route)

    page.route("**/api/miniapp/onboarding", capture_onboarding)
    page.add_init_script("localStorage.setItem('hsk_v3_start_mode', 'placement')")
    page.goto(
        app_url("/course_v3_onboarding.html?lang=uz&source=onboarding_smoke&challenge_id=7&foundation=1"),
        wait_until="networkidle",
    )
    page.get_by_role("button", name="Boshlash").click()
    # The existing course-version step precedes level selection.
    page.get_by_role("button", name="Davom etish").click()
    page.locator(".lv", has_text="HSK 2").click()
    page.get_by_role("button", name="Davom etish").click()
    travel = page.locator(".lv", has_text="Sayohat")
    travel.click()
    with page.expect_request("**/api/miniapp/onboarding"):
        page.get_by_role("button", name="Birinchi darsni boshlash").click()

    expect(page.locator("#cta")).to_be_disabled()
    expect(page.locator("#back")).to_be_disabled()
    expect(page.locator("#stage")).to_have_attribute("aria-busy", "true")
    for option in page.locator(".lv").all():
        expect(option).to_be_disabled()
    # Queued clicks must not change the selection or create a second save.
    page.locator("#cta").dispatch_event("click")
    page.locator("#back").dispatch_event("click")
    page.locator(".lv", has_text="Kundalik muloqot").dispatch_event("click")
    expect(travel).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".chosen")).to_contain_text("HSK 2")
    assert len(sent) == 1
    assert page.evaluate("localStorage.getItem('hsk_v3_start_mode')") is None

    json_response(pending.pop(0), {"ok": False, "error": "course_level_change_requires_placement"}, status=409)
    expect(page.locator("#error")).to_be_visible()
    expect(page.locator("#cta")).to_be_enabled()
    expect(page.locator("#back")).to_be_enabled()
    expect(page.locator("#stage")).to_have_attribute("aria-busy", "false")
    for option in page.locator(".lv").all():
        expect(option).to_be_enabled()
    assert page.evaluate("localStorage.getItem('hsk_v3_onb')") is None

    with page.expect_request("**/api/miniapp/onboarding"):
        page.get_by_role("button", name="Qayta urinib ko'rish").click()
    expect(page.locator("#error")).to_be_hidden()
    expect(page.locator("#cta")).to_be_disabled()
    assert len(sent) == 2
    assert sent[1] == sent[0]
    assert {key: sent[0][key] for key in (
        "level", "goal", "daily_minutes", "daily_time", "start_mode", "start_point", "activation_variant", "language"
    )} == {
        "level": "hsk2", "goal": "travel", "daily_minutes": 10, "daily_time": 10,
        "start_mode": "lesson_1", "start_point": "lesson_1", "activation_variant": "direct_start_v1", "language": "uz",
    }
    json_response(pending.pop(0), {"ok": True, "level": "hsk2", "lesson": 4, "tab": "course"})
    page.wait_for_url(re.compile(r"course-v3\.html"))
    assert parse_qs(urlparse(page.url).query) == {
        "lang": ["uz"], "source": ["onboarding_smoke"], "challenge_id": ["7"],
        "level": ["hsk2"], "tab": ["course"], "onboarded": ["1"], "lesson": ["4"], "autostart": ["1"],
    }
    assert page.evaluate("localStorage.getItem('hsk_v3_learner_level')") == "hsk2"


def test_course_v3_onboarding_timeout_restores_controls_and_ignores_late_success(page):
    mock_telegram_ready(page)
    page.route("**/api/v3/course-tracks", lambda route: json_response(route, {
        "ok": True, "active_track": "hsk20",
        "tracks": {"hsk30": {"access": {"feature_enabled": False}}},
    }))
    page.route("**/api/miniapp/event", lambda route: json_response(route, {"ok": True}))
    pending = []
    page.route("**/api/miniapp/onboarding", lambda route: pending.append(route))
    page.route("**/api/miniapp/onboarding/status?*", lambda route: json_response(route, {"ok": True, "saved": False}))
    # Older WebViews cannot abort fetch; a late success must still be ignored.
    page.add_init_script("window.AbortController = undefined")
    page.clock.install()
    page.goto(app_url("/course_v3_onboarding.html?lang=uz"), wait_until="networkidle")
    page.get_by_role("button", name="Boshlash").click()
    # The existing course-version step precedes level selection.
    page.get_by_role("button", name="Davom etish").click()
    page.get_by_role("button", name="Davom etish").click()
    with page.expect_request("**/api/miniapp/onboarding"):
        page.get_by_role("button", name="Birinchi darsni boshlash").click()
    expect(page.locator("#cta")).to_be_disabled()
    page.clock.fast_forward(12001)
    page.clock.run_for(350)  # Read-only save reconciliation runs after the timeout.

    expect(page.locator("#error")).to_be_visible()
    expect(page.locator("#cta")).to_be_enabled()
    expect(page.locator("#back")).to_be_enabled()
    expect(page.locator("#stage")).to_have_attribute("aria-busy", "false")
    for option in page.locator(".lv").all():
        expect(option).to_be_enabled()

    with page.expect_response("**/api/miniapp/onboarding") as response:
        json_response(pending.pop(0), {
            "ok": True, "level": "hsk1", "lesson": 1, "tab": "course", "foundation_required": True,
        })
    response.value.finished()
    page.clock.run_for(1)
    expect(page).to_have_url(app_url("/course_v3_onboarding.html?lang=uz"))
    expect(page.locator("#error")).to_be_visible()
    assert page.evaluate("localStorage.getItem('hsk_v3_onb')") is None
    assert page.evaluate("localStorage.getItem('hsk_v3_learner_level')") is None


def _map_with_today(tasks, *, language="uz", foundation=None):
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data["authenticated"] = True
    data["level"] = "hsk1"
    data.setdefault("progress", {}).update({"xp": 340, "streak": 4, "completed": 12})
    data["user"] = {
        "name": "Smoke",
        "avatar": "阿",
        "language": language,
        "is_paid": True,
        "referral_code": "",
        "onboarding_completed": True,
    }
    if foundation is not None:
        data["user"]["foundation"] = foundation
    data["notify"] = {"enabled": True}
    data["today"] = {
        "goal_xp": 40,
        "done_xp": 25,
        "streak": 4,
        "total": len(tasks),
        "done": sum(1 for task in tasks if task["done"]),
        "complete": all(task["done"] for task in tasks),
        "tasks": tasks,
        "level": "hsk1",
        "local_day": "2026-09-05",
    }
    return data


def test_course_v3_today_plan_path_shows_the_plan_and_opens_each_task(page):
    """«Bugungi reja» — kurs progressi o'rnidagi YOTIQ so'qmoq.

    Har tugun MAVJUD bo'limga olib boradi: ochib bo'lmaydigan vazifa
    serverda ham berilmaydi, shuning uchun so'qmoq "o'lik" tugma
    ko'rsatmaydi. Pastdagi chaqiriq tugmasi keyingi qadamni ochadi.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)
    tasks = [
        {"type": "continue_lesson", "ref": "hsk1:13", "done": True, "access": "open", "available": True},
        {"type": "mistake_review", "done": False, "access": "open", "available": True},
        {"type": "skill_drill", "skill": "characters", "done": False, "access": "ad", "available": True},
    ]
    page.route(
        re.compile(r".*/api/v3/map(\?.*)?$"),
        lambda route: json_response(route, _map_with_today(tasks)),
    )

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")

    plan = page.locator(".tplan")
    expect(plan).to_be_visible()
    expect(plan).to_contain_text("Bugun")
    expect(plan).to_contain_text("25")
    expect(page.locator(".tplan .tnode")).to_have_count(3)
    # Bajarilgan vazifa bosilmaydi (takroriy ish taklif qilinmaydi).
    expect(page.locator(".tplan .tnode").first).to_have_class(re.compile(r"\bdone\b"))
    # Keyingi qadam — birinchi bajarilmagan va ochiq vazifa.
    expect(page.locator(".tplan .tnode").nth(1)).to_have_class(re.compile(r"\bnow\b"))
    # Kurs progressi ("11 / 72 dars") ataylab olib tashlandi.
    expect(page.locator("#s-course .pwrap")).to_have_count(0)
    # So'qmoq EGRI va bog'lovchi chiziq SVG bilan chiziladi (CSS bilan emas):
    # 3 tugun -> 2 bo'g'in, va tugunlar bir xil balandlikda turmaydi.
    expect(page.locator(".tplan .tpath svg.ttrail path")).to_have_count(2)
    tops = page.evaluate(
        "() => [...document.querySelectorAll('.tplan .tnode')]"
        ".map(n => Math.round(n.getBoundingClientRect().top))"
    )
    assert len(set(tops)) > 1, "tugunlar tepa-past siljishi kerak, so'qmoq tekis emas"

    # So'qmoq YOPISHQOQ: pastga surilganda yo'lakcha ostida yo'qolib ketmaydi.
    before = page.evaluate(
        "() => Math.round(document.querySelector('#s-course .tplan').getBoundingClientRect().top)"
    )
    page.mouse.wheel(0, 1400)
    page.wait_for_timeout(300)
    after = page.evaluate(
        """() => {
            const r = document.querySelector('#s-course .tplan').getBoundingClientRect();
            return {top: Math.round(r.top), visible: r.top >= 0 && r.bottom <= innerHeight};
        }"""
    )
    assert after["visible"], "surilgandan keyin so'qmoq ko'rinib turishi kerak"
    assert abs(after["top"] - before) <= 2, "so'qmoq tepada qotib turishi kerak"

    # Chaqiriq tugmasi ham aynan o'sha keyingi qadamni ochadi.
    go = page.locator(".tplan .tgo")
    expect(go).to_contain_text("Reja bo'yicha davom etish")
    go.click()
    expect(page.locator("#secov")).to_have_class(re.compile(r"\bon\b"))
    page.evaluate('closeSection(); App.show("course")')
    expect(page.locator("#secov")).not_to_have_class(re.compile(r"\bon\b"))

    page.locator(".tplan .tstep", has_text="Xatolar").locator(".tnode").click()
    expect(page.locator("#secov")).to_have_class(re.compile(r"\bon\b"))


@pytest.mark.parametrize('width', [390, 1280])
def test_daily_plan_updates_after_inline_exam_without_reload(page, width):
    page.set_viewport_size({'width': width, 'height': 844})
    mock_price_preview(page)
    mock_telegram_ready(page)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    saved = []
    reads = []
    task = {'type': 'mock_exam', 'done': False, 'access': 'open', 'available': True}

    def map_reply(route):
        reads.append(route.request.url)
        data = _map_with_today([{**task, 'done': bool(saved)}])
        data['today']['done_xp'] = 45 if saved else 25
        data['progress']['daily_xp'] = data['today']['done_xp']
        json_response(route, data)

    page.route(re.compile(r'.*/api/v3/map(\?.*)?$'), map_reply)
    page.route('**/api/v3/exams/start', lambda route: json_response(route, {
        'ok': True, 'session': {
            'id': 'daily-plan-exam', 'level': 'hsk1', 'duration_min': 5, 'pass_score': 60,
            'questions': [{'id': 'q1', 'format': 'text_choice', 'section': 'reading',
                           'prompt': 'Tarjimani tanlang', 'sentence': '你好', 'options': ['Salom', 'Xayr']}],
        },
    }))
    pending = []
    page.route('**/api/v3/exams/complete', lambda route: pending.append(route))
    page.goto(app_url('/course-v3.html?lang=uz&level=hsk1&onboarded=1'), wait_until='networkidle')
    page.evaluate('window.__sameDocument = true')
    task_ui = (
        page.locator('.tplan .tstep', has_text='Test').locator('.tnode')
        if width == 390
        else page.locator('.crail .rl-task', has_text='Test')
    )
    task_ui.click()
    page.locator('#tc-exlist .ex').first.click()
    with page.expect_request('**/api/v3/exams/complete'):
        page.locator('#tc-exam .opt').first.click()
    assert len(reads) == 1
    expect(task_ui).not_to_have_class(re.compile(r'\bdone\b'))
    saved.append(True)
    json_response(pending.pop(), {
        'ok': True, 'score': 1, 'total': 1, 'percent': 100, 'passed': True,
        'pass_score': 60, 'section_scores': {}, 'wrong_items': [], 'reward': {'awarded_xp': 20},
    })
    expect(page.locator('#tc-exam')).to_contain_text('100%')
    # The course behind the result overlay refreshes immediately, before closing it.
    expect(task_ui).to_have_class(re.compile(r'\bdone\b'))
    expect(task_ui.locator('i')).to_have_class(re.compile(r'\bti-check\b'))
    assert page.evaluate('MAP.today.done_xp') == 45
    assert page.evaluate('window.__sameDocument') is True
    expect(page.locator('#secov')).to_have_class(re.compile(r'\bon\b'))
    assert len(reads) >= 2
    assert errors == []


def test_daily_plan_refresh_keeps_last_state_on_error_and_retries_on_return(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    task = {'type': 'mock_exam', 'done': False, 'access': 'open', 'available': True}
    reads = []

    def map_reply(route):
        reads.append(route.request.url)
        if len(reads) == 2:
            json_response(route, {'error': 'temporary_failure'}, status=503)
        else:
            json_response(route, _map_with_today([{**task, 'done': len(reads) >= 3}]))

    page.route(re.compile(r'.*/api/v3/map(\?.*)?$'), map_reply)
    page.goto(app_url('/course-v3.html?lang=uz&level=hsk1&onboarded=1'), wait_until='networkidle')
    expect(page.locator('.tplan .tnode')).to_be_visible()
    assert page.evaluate('refreshCourseProgress(true)') is False
    expect(page.locator('.tplan .tnode')).not_to_have_class(re.compile(r'\bdone\b'))
    page.locator('#nav button[data-s="mashq"]').click()
    page.locator('#nav button[data-s="course"]').click()
    expect(page.locator('.tplan .tnode')).to_have_class(re.compile(r'\bdone\b'))
    assert len(reads) == 3


def test_daily_plan_refresh_queues_a_new_read_after_save_and_ignores_old_level(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    task = {'type': 'mock_exam', 'done': False, 'access': 'open', 'available': True}
    reads = []
    pending = []

    def map_reply(route):
        reads.append(route.request.url)
        if len(reads) == 1:
            json_response(route, _map_with_today([task]))
        else:
            pending.append(route)

    page.route(re.compile(r'.*/api/v3/map(\?.*)?$'), map_reply)
    page.goto(app_url('/course-v3.html?lang=uz&level=hsk1&onboarded=1'), wait_until='networkidle')
    expect(page.locator('.tplan .tnode')).to_be_visible()
    with page.expect_request(re.compile(r'.*/api/v3/map\?.*')):
        page.evaluate('void refreshCourseProgress()')
    page.evaluate('void refreshCourseProgress(true)')
    page.wait_for_timeout(50)
    assert len(reads) == 2
    with page.expect_request(re.compile(r'.*/api/v3/map\?.*')):
        page.wait_for_timeout(50)
        json_response(pending.pop(0), _map_with_today([task]))
    page.wait_for_timeout(50)
    json_response(pending.pop(0), _map_with_today([{**task, 'done': True}]))
    expect(page.locator('.tplan .tnode')).to_have_class(re.compile(r'\bdone\b'))
    with page.expect_request(re.compile(r'.*/api/v3/map\?.*')):
        page.evaluate('void refreshCourseProgress()')
    page.evaluate('MAP = {...MAP, level:"hsk2", today:{...MAP.today, level:"hsk2"}}')
    page.wait_for_timeout(50)
    json_response(pending.pop(0), _map_with_today([task]))
    page.wait_for_function('PROGRESS_REFRESH === null')
    assert page.evaluate('MAP.level') == 'hsk2'
    assert page.evaluate('MAP.today.level') == 'hsk2'
    assert page.evaluate('MAP.today.tasks[0].done') is True


def test_daily_plan_lesson_completion_refreshes_server_plan(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    completed = []
    task = {'type': 'continue_lesson', 'ref': 'hsk1:1', 'done': False, 'access': 'open', 'available': True}

    def map_reply(route):
        json_response(route, _map_with_today([{**task, 'done': bool(completed)}]))

    def complete_reply(route):
        completed.append(json.loads(route.request.post_data))
        json_response(route, {'ok': True, 'completed_lessons_count': 1})

    page.route(re.compile(r'.*/api/v3/map(\?.*)?$'), map_reply)
    page.route('**/api/v3/lesson/complete', complete_reply)
    page.goto(app_url('/course-v3.html?lang=uz&level=hsk1&onboarded=1'), wait_until='networkidle')
    expect(page.locator('.tplan .tnode')).to_be_visible()
    # Enter the real final submit path without replaying unrelated lesson cards.
    page.evaluate('Flow.lessonIdx=0; Flow.exitRequired=[]; flowDone()')
    expect(page.locator('.tplan .tnode')).to_have_class(re.compile(r'\bdone\b'))
    assert completed[0]['lesson_id'] == 1


def test_telegram_course_uses_the_shared_liquid_glass_navigation(page):
    """NXT-019: the Telegram host paints the same glass bottom bar as the PWA."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")

    nav = page.evaluate(
        """() => {
            const root = document.documentElement.classList;
            const style = getComputedStyle(document.querySelector('.nav'));
            return {
                web: root.contains('hsk-web'),
                pwa: root.contains('hsk-pwa-browser'),
                background: style.backgroundColor,
                filter: style.backdropFilter || style.webkitBackdropFilter || '',
            };
        }"""
    )
    assert nav["web"] and not nav["pwa"], "Telegram stays its own host"
    assert nav["background"] == "rgba(253, 249, 240, 0.87)"
    assert "blur(26px)" in nav["filter"]


def test_course_v3_wide_screen_uses_a_side_rail_instead_of_stretching(page):
    """Telegram Desktop: bo'sh joy yon ustunga ketadi, kartalar cho'zilmaydi.

    Yo'lakcha va butun o'qish oqimi o'z kengligida qoladi — matn ustuni
    kengayib ketmasligi kerak.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)
    tasks = [
        {"type": "continue_lesson", "ref": "hsk1:13", "done": False, "access": "open", "available": True},
        {"type": "mistake_review", "done": False, "access": "open", "available": True},
    ]
    page.route(
        re.compile(r".*/api/v3/map(\?.*)?$"),
        lambda route: json_response(route, _map_with_today(tasks)),
    )

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")

    # Telefon: yon ustun yo'q, so'qmoq bor.
    expect(page.locator("#s-course .crail")).to_be_hidden()
    expect(page.locator("#s-course .tplan")).to_be_visible()

    page.set_viewport_size({"width": 1280, "height": 900})
    page.wait_for_timeout(200)

    # Keng ekran: yon ustun ochiladi, so'qmoq takrorlanmaydi.
    expect(page.locator("#s-course .crail")).to_be_visible()
    expect(page.locator("#s-course .tplan")).to_be_hidden()
    expect(page.locator(".crail .rl-task")).to_have_count(2)
    # Chaqiriq tugmasi keng ekranda ham bor — yon ustun ichida.
    expect(page.locator(".crail .tgo")).to_be_visible()

    widths = page.evaluate(
        """() => ({
            path: document.querySelector('#s-course .cmain').getBoundingClientRect().width,
            flow: parseInt(getComputedStyle(document.querySelector('#flow')).maxWidth, 10),
            shell: document.querySelector('.wrap').getBoundingClientRect().width,
        })"""
    )
    assert widths["shell"] > 480, "keng ekranda qobiq kengayishi kerak"
    assert widths["path"] <= 480, "yo'lakcha cho'zilmasligi kerak"
    assert widths["flow"] == 480, "dars oqimi hech qachon kengaymaydi"


def test_course_v3_today_plan_marks_a_locked_task_instead_of_hiding_it(page):
    """Kun ichida qulflangan vazifa ro'yxatda QOLADI va almashtirilmaydi."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    tasks = [
        {"type": "continue_lesson", "ref": "hsk1:13", "done": False, "access": "open", "available": True},
        {"type": "voice_dialog", "role": "friend", "done": False, "access": "locked", "available": False},
    ]
    page.route(
        re.compile(r".*/api/v3/map(\?.*)?$"),
        lambda route: json_response(route, _map_with_today(tasks)),
    )

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")

    nodes = page.locator(".tplan .tnode")
    expect(nodes).to_have_count(2)
    expect(nodes.nth(1)).to_have_class(re.compile(r"\block\b"))
    # Ochiq vazifa qolmagani uchun emas — birinchisi ochiq, tugma turadi.
    expect(page.locator(".tplan .tgo")).to_be_visible()


def test_course_v3_without_a_server_plan_the_screen_is_unchanged(page):
    """Server `today` yubormasa so'qmoq UMUMAN chizilmaydi."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")

    expect(page.locator("#s-course .tplan")).to_have_count(0)


def test_course_v3_starter_still_blocks_the_plan_for_a_true_beginner(page):
    """Starter 0 majburiy bo'lsa ikkita raqobatchi chaqiriq bo'lmaydi."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    tasks = [
        {"type": "continue_lesson", "ref": "hsk1:1", "done": False, "access": "open", "available": True},
    ]
    page.route(
        re.compile(r".*/api/v3/map(\?.*)?$"),
        lambda route: json_response(
            route,
            _map_with_today(
                tasks,
                foundation={
                    "id": "starter0_hsk1",
                    "version": 1,
                    "required": True,
                    "completed": False,
                    "status": "required",
                },
            ),
        ),
    )

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")

    expect(page.locator("#s-course .foundation-entry")).to_be_visible()
    expect(page.locator("#s-course .tplan")).to_have_count(0)


def test_course_v3_asks_daily_time_and_focus_after_the_first_lesson(page):
    """Kunlik vaqt va fokus onboardingda EMAS, birinchi darsdan keyin so'raladi.

    Sabab: hali bir dars ham ko'rmagan o'quvchi bu savollarga ma'noli javob
    bera olmaydi. Ikkala javob ham serverga yetib borishi va bir vaqtda
    bitta savol turishi shu yerda qotiriladi.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)

    saved = []
    page.route(
        "**/api/v3/preferences",
        lambda route: (
            saved.append(json.loads(route.request.post_data)),
            json_response(
                route,
                {
                    "ok": True,
                    "profile": {
                        "goal": "hsk_exam",
                        "goal_chosen": True,
                        "daily_minutes": 20,
                        "preferred_focus": saved[-1].get("preferred_focus"),
                        "daily_goal_xp": 40,
                        "daily_goal_is_custom": False,
                        "plan_size": 3,
                    },
                },
            ),
        )[-1],
    )

    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data["authenticated"] = True
    data["level"] = "hsk1"
    data.setdefault("progress", {}).update({"xp": 120, "streak": 2, "completed": 3})
    data["user"] = {
        "name": "Smoke",
        "avatar": "阿",
        "language": "uz",
        "is_paid": True,
        "referral_code": "",
        "onboarding_completed": True,
    }
    data["notify"] = {"enabled": True}
    # This scenario starts after an actual goal choice; the server now
    # distinguishes an explicit choice from its default HSK-exam prior.
    data["study_setup"] = {
        "goal": "hsk_exam",
        "goal_chosen": True,
        "daily_minutes": 10,
        "preferred_focus": None,
        "daily_goal_xp": 30,
        "daily_goal_is_custom": False,
        "plan_size": 2,
        "pending": True,
    }
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")

    # 1-savol: kunlik vaqt
    expect(page.locator("#sheet")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#sheet-body")).to_contain_text("Kuniga necha daqiqa")
    page.locator("#sheet-body .opt-row", has_text="20 daq").click()

    # 2-savol: fokus. Birinchi javob saqlangach ochiladi, ya'ni ekranda
    # bir vaqtda bitta savol turadi.
    expect(page.locator("#sheet-body")).to_contain_text("Nimaga ko'proq urg'u")
    page.locator("#sheet-body .opt-row", has_text="Tinglash").click()
    expect(page.locator("#sheet")).not_to_have_class(re.compile(r"\bon\b"))

    assert [item.get("daily_minutes") for item in saved if "daily_minutes" in item] == [20]
    assert [item.get("preferred_focus") for item in saved if "preferred_focus" in item] == [
        "listening"
    ]


def test_course_v3_daily_goal_choice_is_saved_on_the_server(page):
    """Profildagi kunlik XP maqsadi ilgari faqat sessiyada yashardi."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)

    saved = []
    page.route(
        "**/api/v3/preferences",
        lambda route: (
            saved.append(json.loads(route.request.post_data)),
            json_response(
                route,
                {
                    "ok": True,
                    "profile": {
                        "goal": "hsk_exam",
                        "daily_minutes": 10,
                        "preferred_focus": "none",
                        "daily_goal_xp": 40,
                        "daily_goal_is_custom": True,
                        "plan_size": 2,
                    },
                },
            ),
        )[-1],
    )

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&tab=profile&onboarded=1"), wait_until="networkidle")
    page.evaluate("App.show('profile');renderProfile()")
    page.evaluate("App.goalPicker()")
    page.locator("#sheet-body .opt-row", has_text="40 XP").click()

    assert saved == [{"daily_goal_xp": 40}]


def test_course_v3_onboarding_autostart_opens_first_lesson_flow(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    page.add_init_script(
        """
        localStorage.setItem("hsk_v3_onb", "1");
        localStorage.setItem("hsk_v3_level", "hsk1");
        """
    )

    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&lesson=1&autostart=1&onboarded=1"),
        wait_until="networkidle",
    )

    expect(page.locator("#flow")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#flow")).to_contain_text("Yangi so'z")
    expect(page.locator("#flow")).to_contain_text("你")


def test_course_v3_starter_repair_mic_denied_and_completion(page):
    runtime_errors = []
    events = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_learning_audio(page)

    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data["authenticated"] = True
    data["level"] = "hsk1"
    data.setdefault("progress", {}).update({"xp": 0, "streak": 0, "completed": 0})
    data["user"] = {
        "name": "Starter Smoke",
        "avatar": "零",
        "language": "uz",
        "is_paid": False,
        "learner_level": "beginner",
        "onboarding_completed": True,
        "foundation": {
            "id": "starter0_hsk1",
            "version": 1,
            "required": True,
            "completed": False,
            "status": "required",
        },
    }
    data["notify"] = {"enabled": True}
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))

    def capture_event(route):
        events.append(route.request.post_data_json)
        json_response(route, {"ok": True})

    def capture_completion(route):
        payload = route.request.post_data_json
        events.append({**payload, "event": "foundation_completed"})
        completions = [item for item in events if item.get("event") == "foundation_completed"]
        if len(completions) == 1:
            json_response(route, {"ok": False, "error": "foundation_save_failed"})
        else:
            assert completions[0]["event_id"] == payload["event_id"]
            json_response(route, {"ok": True, "duplicate": True, "foundation": {
                "id": "starter0_hsk1", "version": 1, "required": True,
                "completed": True, "status": "completed",
            }})

    page.route("**/api/miniapp/event", capture_event)
    page.route("**/api/v3/lesson/foundation/complete", capture_completion)
    page.add_init_script(
        """
        localStorage.clear();
        Object.defineProperty(navigator, "mediaDevices", {
          configurable: true,
          value: {getUserMedia: () => Promise.reject(new DOMException("denied", "NotAllowedError"))}
        });
        """
    )
    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1&foundation=1"),
        wait_until="networkidle",
    )

    expect(page.locator("#flow")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#f-body")).to_contain_text("3 daqiqada")
    page.locator("#f-cta").click()
    expect(page.locator("#f-body")).to_contain_text("你好 nimani")
    assert "Salom" not in page.locator("#f-body .qcard").inner_text()

    # First wrong schedules correction and retry; answer is not marked mastered.
    page.locator("#f-body .opt").nth(1).click()
    page.locator("#f-barbtn").click()
    assert page.evaluate("Foundation.mastery.meaning === true") is False
    assert page.evaluate("Foundation.queue.length > Foundation.data.cards.length") is True

    # Complete every remaining graded card; the scheduled repair is answered right.
    for _ in range(40):
        card_type = page.evaluate("Foundation.active && Foundation.queue[Foundation.i] && Foundation.queue[Foundation.i].type")
        if not card_type:
            break
        if card_type in {"choice", "listen_choice"}:
            correct = page.evaluate("Foundation.queue[Foundation.i].correct_index")
            page.locator("#f-body .opt").nth(correct).click()
            page.locator("#f-barbtn").click()
        elif card_type == "builder":
            tokens = page.evaluate("Foundation.queue[Foundation.i].tokens")
            answers = page.evaluate("Foundation.queue[Foundation.i].answer_tokens")
            for answer in answers:
                page.locator("#foundation-bank .tok", has_text=answer).click()
            page.locator("#f-barbtn").click()
        elif card_type == "speak":
            page.locator("#foundation-mic").click()
            expect(page.locator("#foundation-mic-hint")).to_contain_text("Mikrofonga")
            page.locator("#f-body .pron-skip").click()
        elif card_type == "result":
            page.locator("#f-cta").click()
            expect(page.locator("#f-cta")).to_be_enabled()
            expect(page.locator("#f-cta")).to_contain_text("Qayta saqlash")
            assert page.evaluate("Foundation.active === true && Foundation.completed === false")
            page.locator("#f-cta").click()
            break
        else:
            page.locator("#f-cta").click()

    expect(page.locator("#flow")).not_to_have_class(re.compile(r"\bon\b"))
    assert sum(item.get("event") == "foundation_completed" for item in events) == 2
    assert page.evaluate("foundationMapState().completed") is True
    assert runtime_errors == []


def test_course_v3_starter_mic_skip_stops_recording_and_late_upload(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)
    voice_requests = []
    page.route(
        "**/api/voice-practice/pronounce",
        lambda route: voice_requests.append(route.request.url)
        or json_response(route, {"ok": True, "score": 90}),
    )
    page.route("**/api/miniapp/event", lambda route: json_response(route, {"ok": True}))
    page.add_init_script(
        """
        localStorage.clear(); localStorage.setItem('hsk_v3_onb', '1');
        window.__foundationTrackStops = 0;
        window.__foundationRecorderState = 'idle';
        class FakeMediaRecorder {
          constructor(stream, options) {
            this.stream = stream; this.state = 'inactive';
            this.mimeType = (options && options.mimeType) || 'audio/webm';
          }
          static isTypeSupported() { return true; }
          start() { this.state = 'recording'; window.__foundationRecorderState = 'recording'; }
          stop() {
            if (this.state === 'inactive') return;
            this.state = 'inactive'; window.__foundationRecorderState = 'stopped';
            if (this.onstop) setTimeout(() => this.onstop(), 0);
          }
        }
        window.MediaRecorder = FakeMediaRecorder;
        Object.defineProperty(navigator, 'mediaDevices', {
          configurable: true,
          value: {getUserMedia: () => Promise.resolve({
            getTracks: () => [{stop: () => { window.__foundationTrackStops += 1; }}]
          })}
        });
        """
    )
    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1&foundation=1"),
        wait_until="networkidle",
    )
    page.wait_for_function("Foundation.active && Foundation.queue.length > 0")
    page.evaluate(
        """() => {
          Foundation.i = Foundation.queue.findIndex(card => card.type === 'speak');
          if (Foundation.i < 0) throw new Error('foundation_speak_card_missing');
          Foundation.render();
        }"""
    )
    expect(page.locator("#foundation-mic")).to_be_visible()
    page.locator("#foundation-mic").click()
    page.wait_for_function("window.__foundationRecorderState === 'recording'")
    page.locator("#f-body .pron-skip").click()

    assert page.evaluate("window.__foundationTrackStops") == 1
    assert page.evaluate("window.__foundationRecorderState") == "stopped"
    assert page.evaluate("Foundation.queue[Foundation.i].type") == "result"
    page.wait_for_timeout(2_800)
    assert voice_requests == []



def test_course_v3_starter_mic_success_advances_to_result(page):
    """A 100% spoken score must show a real next CTA, not trap the learner."""
    runtime_errors = []
    voice_requests = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)
    page.route(
        "**/api/voice-practice/pronounce",
        lambda route: voice_requests.append(route.request.url)
        or json_response(route, {"ok": True, "score": 100}),
    )
    page.route("**/api/miniapp/event", lambda route: json_response(route, {"ok": True}))
    page.add_init_script(
        """
        localStorage.clear();localStorage.setItem('hsk_v3_onb','1');
        class FakeRecorder {
          constructor(stream, options) {
            this.state='inactive';this.mimeType='audio/webm';window.__starterRecorder=this;
          }
          static isTypeSupported(){return true}
          start(){this.state='recording'}
          stop(){
            if(this.state==='inactive')return;
            this.state='inactive';
            if(this.ondataavailable)this.ondataavailable({
              data:new Blob([new Uint8Array(800)],{type:'audio/webm'})
            });
            if(this.onstop)setTimeout(()=>this.onstop(),0);
          }
        }
        window.MediaRecorder=FakeRecorder;
        Object.defineProperty(navigator,'mediaDevices',{
          configurable:true,
          value:{getUserMedia:()=>Promise.resolve({
            getTracks:()=>[{stop:()=>{}}]
          })}
        });
        """
    )
    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1&foundation=1"),
        wait_until="networkidle",
    )
    page.wait_for_function("Foundation.active && Foundation.queue.length > 0")
    # One badge only, at the top next to the step count, never twice.
    expect(page.locator("#f-stage .foundation-step")).to_have_text(re.compile("0 dan asoslar"))
    expect(page.locator("#f-body .foundation-step")).to_have_count(0)
    page.evaluate(
        """() => {
          Foundation.i=Foundation.queue.findIndex(card=>card.type==='speak');
          if(Foundation.i<0)throw new Error('starter_speak_missing');
          Foundation.render();
        }"""
    )
    expect(page.locator("#foundation-mic")).to_be_visible()
    expect(page.locator("#f-cta")).to_be_hidden()
    page.locator("#foundation-mic").click()
    page.wait_for_function("window.__starterRecorder && window.__starterRecorder.state==='recording'")
    page.evaluate("window.__starterRecorder.stop()")
    expect(page.locator("#foundation-mic-hint")).to_contain_text("100%")
    expect(page.locator("#f-cta")).to_be_visible()
    expect(page.locator("#f-cta")).to_contain_text("Davom etish")
    assert page.evaluate("Foundation.answered && Foundation.speakingBonus") is True
    assert page.locator("#foundation-mic").is_disabled()
    expect(page.locator("#f-body .pron-skip")).to_be_hidden()
    assert len(voice_requests) == 1
    page.locator("#f-cta").click()
    assert page.evaluate("Foundation.queue[Foundation.i].type") == "result"
    assert len(voice_requests) == 1
    assert runtime_errors == []


def test_course_v3_checkpoint_exit_ticket_mastery_and_paywall_boundary(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_learning_audio(page)
    mock_course_map(page)
    page.route("**/api/miniapp/event", lambda route: json_response(route, {"ok": True}))
    page.route(
        "**/api/v3/lesson/complete",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "completed_lessons_count": 3,
                "gamification": {
                    "awarded_xp": 0,
                    "streak": 1,
                    "previous_streak": 1,
                    "streak_updated": False,
                },
            },
        ),
    )
    page.add_init_script("localStorage.clear(); localStorage.setItem('hsk_v3_onb', '1');")
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")

    lesson = page.evaluate(
        """async () => {
          const d = await loadLessonData('hsk1', 3);
          Flow.queue = buildQueue(d);
          Flow.exitRequired = d.exit_ticket.required_objectives.slice();
          Flow.objectiveMastery = {};
          Flow.objectiveAttempts = {};
          Flow.pendingRepairs = [];
          Flow.test = null; Flow.challenge = null; Flow.lessonIdx = 2;
          Flow.i = Flow.queue.findIndex(c => c.card_id === 'hsk1_l1_exit_meaning');
          setLessonFlowControls();
          document.querySelector('#flow').classList.add('on');
          renderFlowCard();
          return {index: Flow.i, total: Flow.queue.length};
        }"""
    )
    assert lesson["index"] >= 0
    expect(page.locator("#f-body")).to_contain_text("你好 nimani")

    # One wrong answer must reappear before completion; second wrong becomes guided.
    page.locator("#f-body .opt").nth(1).click()
    page.locator("#f-barbtn").click()
    expect(page.locator("#f-body .cheer")).to_be_visible()
    page.locator("#f-cta").click()
    for _ in range(8):
        card = page.evaluate("Flow.queue[Flow.i]")
        if card.get("card_id") == "hsk1_l1_exit_meaning" and card.get("_repair"):
            break
        if card.get("_repairSpacer"):
            page.locator("#f-cta").click()
        elif card.get("type") in {"choice", "listen_choice"}:
            page.locator("#f-body .opt").nth(card["correct_index"]).click()
            page.locator("#f-barbtn").click()
        elif card.get("type") == "builder":
            for answer in card["answer_tokens"]:
                page.locator("#bld-bank .tok", has_text=answer).click()
            page.locator("#f-barbtn").click()
        else:
            page.locator("#f-cta").click()
    assert page.evaluate("Flow.queue[Flow.i]._repair === true") is True
    page.locator("#f-body .opt").nth(1).click()
    page.locator("#f-barbtn").click()
    for _ in range(8):
        if page.evaluate("Flow.queue[Flow.i]._guided === true"):
            break
        page.locator("#f-cta").click()
    expect(page.locator("#f-body")).to_contain_text("Birga to'g'rilaymiz")

    # Guided confirmation is a real mastery action. Only after all three exit
    # objectives are mastered may the checkpoint result be shown.
    page.locator("#f-body .guided-card button").click()
    page.locator("#f-barbtn").click()
    expect(page.locator("#levelup")).to_have_class(re.compile(r"\bon\b"), timeout=6_000)
    expect(page.locator("#levelup")).to_contain_text("Natija: 你好 ni tushunasiz")
    expect(page.locator("#lu-cta")).to_contain_text("Keyingi darsni ochish")
    assert page.evaluate("exitTicketMastered()") is True

    # The result stays first. The existing map marks part 4 as protected, so
    # the explicit CTA routes through the shared course limit-promo surface.
    page.evaluate("window._pendingLessonEndAd = 0")
    page.locator("#lu-cta").click()
    limit_promo = page.locator(".caa-ov.limit")
    expect(limit_promo).to_have_class(re.compile(r"\bon\b"))
    expect(limit_promo).to_contain_text("Bugungi bepul darslaring tugadi")
    page.locator(".caa-ls-close").click()

    # The client sequence map advances part 4 as current; the separate signed
    # start decision can mark it protected when the free allowance is denied.
    assert page.evaluate("allLessons()[2].status") == "done"
    assert page.evaluate("allLessons()[3].status") == "current"
    page.evaluate(
        """() => {
          App.closeSheet();
          document.querySelector('#flow').classList.remove('on');
          const next = allLessons()[3];
          next.status = 'locked'; next.locked_premium = true;
          openLessonSheet(3);
        }"""
    )
    expect(page.locator(".caa-ov.limit")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator(".caa-ov.limit")).to_contain_text("Bugungi bepul darslaring tugadi")
    expect(page.locator(".caa-ls-pay")).to_contain_text("HSK AI Pro")


def test_course_v3_sales_bridge_preserves_server_denied_next_lesson(page):
    events = []
    lesson_starts = []
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_learning_audio(page)
    mock_course_map(
        page,
        sales_offer={
            "experiment_id": "sales_value_v1",
            "arm": "treatment",
            "trigger": "hsk1_first_checkpoint",
        },
    )

    def capture_start(route):
        lesson_starts.append(route.request.post_data_json)
        json_response(route, {"ok": True, "allowed": True})

    page.route("**/api/v3/lesson/start", capture_start)

    def capture_event(route):
        events.append(route.request.post_data_json)
        json_response(route, {"ok": True})

    page.route("**/api/miniapp/event", capture_event)
    page.route(
        "**/api/v3/lesson/complete",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "completed_lessons_count": 3,
                "gamification": {
                    "awarded_xp": 0,
                    "streak": 1,
                    "previous_streak": 1,
                    "streak_updated": False,
                },
            },
        ),
    )
    page.add_init_script("localStorage.clear(); localStorage.setItem('hsk_v3_onb', '1');")
    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&lesson=3&onboarded=1"),
        wait_until="networkidle",
    )

    page.evaluate(
        """async () => {
          const d = await loadLessonData('hsk1', 3);
          Flow.lessonIdx = 2;
          Flow.salesOutcome = d.outcome;
          Flow.salesNextOutcome = d.next_outcome_preview;
          applyLessonDone(allLessons()[2], {
            completed_lessons_count: 3,
            gamification: {
              awarded_xp: 0,
              streak: 1,
              previous_streak: 1,
              streak_updated: false
            }
          });
        }"""
    )
    expect(page.locator("#lu-cta")).to_contain_text("Keyingi darsni ochish", timeout=6_000)
    page.locator("#lu-cta").click()

    bridge = page.locator("#levelup.sales-bridge")
    expect(bridge).to_be_visible()
    expect(bridge).to_contain_text("Birinchi xitoycha dialogingiz tayyor.")
    expect(bridge).to_contain_text("你好")
    expect(bridge).to_contain_text("nǐ hǎo")
    expect(bridge).to_contain_text("Salom")
    expect(bridge).to_contain_text("谢谢你！")
    expect(bridge).to_contain_text("Xièxie nǐ!")
    expect(bridge).to_contain_text("Senga rahmat!")
    expect(bridge.locator(".sales-outcome-row")).to_have_count(3)
    expect(bridge.locator(".sales-secondary")).to_contain_text(
        "Keyingi darsdan bepul namuna"
    )
    assert page.evaluate("window._pendingLessonEndAd") == 0
    assert page.evaluate("window._pendingDesktopLessonPromo") == 0

    # The existing backend strips preview_half and denies the next part
    # after the free allowance. A marketing bridge must not grant access.
    bridge.locator(".sales-secondary").click()
    paywall = page.locator(".caa-ov.limit")
    expect(paywall).to_have_class(re.compile(r"\bon\b"))
    expect(paywall).to_contain_text("Bugungi bepul darslaring tugadi")
    expect(paywall.locator(".caa-ls-pay")).to_contain_text("HSK AI Pro")
    expect(page.locator("#flow")).not_to_have_class(re.compile(r"\bon\b"))
    assert not any(entry.get("lesson_id") == 4 for entry in lesson_starts)
    page.locator(".caa-ls-close").click()
    page.wait_for_timeout(100)

    sales_events = [event for event in events if event["event"].startswith("sales_")]
    assert {event["event"] for event in sales_events} >= {
        "sales_bridge_seen",
        "sales_bridge_cta",
    }
    assert any(event.get("event") == "paywall_seen" and event.get("source") == "v3_locked_lesson"
               for event in events)
    cta = next(event for event in sales_events if event["event"] == "sales_bridge_cta")
    assert cta["action"] == "free_preview"
    assert all("arm" not in event for event in sales_events)


def test_course_v3_sales_treatment_primary_opens_outcome_checkout(page):
    events = []
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_learning_audio(page)
    mock_course_map(
        page,
        sales_offer={
            "experiment_id": "sales_value_v1",
            "arm": "treatment",
            "trigger": "hsk1_first_checkpoint",
        },
    )
    def capture_event(route):
        events.append(route.request.post_data_json)
        json_response(route, {"ok": True})

    page.route("**/api/miniapp/event", capture_event)
    page.add_init_script("localStorage.clear(); localStorage.setItem('hsk_v3_onb', '1');")
    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&lesson=3&onboarded=1"),
        wait_until="networkidle",
    )

    shown = page.evaluate(
        """async () => {
          const d = await loadLessonData('hsk1', 3);
          Flow.salesOutcome = d.outcome;
          Flow.salesNextOutcome = d.next_outcome_preview;
          const next = allLessons()[3];
          next.status = 'current';
          next.locked_premium = false;
          next.preview_half = true;
          window._pendingCheckpointNextIdx = 3;
          window._pendingLessonEndAd = 3;
          return App.showSalesBridge();
        }"""
    )
    assert shown is True
    expect(page.locator("#sheet")).to_have_class(re.compile(r"\bon\b"))
    page.locator("#lu-cta").click()

    paywall = page.locator("#paywall")
    expect(paywall).to_have_class(re.compile(r"\bon\b"))
    expect(paywall).to_contain_text("HSK maqsadingizgacha aniq yo'l")
    expect(paywall).to_contain_text("Birinchi natijani oldingiz")
    expect(paywall.locator(".spromo")).to_have_count(0)
    expect(page.locator("#sheet")).not_to_have_class(re.compile(r"\bon\b"))
    assert page.evaluate("document.getElementById('paywall').inert") is False
    page.locator("#paywall .sales-offer .scta").click()
    expect(page).to_have_url(
        re.compile(r"/subscription\.html\?.*source=v3_hsk1_checkpoint_outcome")
    )

    cta = next(event for event in events if event.get("event") == "sales_bridge_cta")
    assert cta["action"] == "unlock_path"
    assert "arm" not in cta


@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
def test_paywall_replaces_the_lesson_sheet_and_checkout_remains_clickable(page, language):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/api/**", lambda route: json_response(route, {"ok": True}))
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_learning_audio(page)
    mock_course_map(page, language=language)
    page.goto(app_url(f"/course-v3.html?lang={language}&level=hsk1&lesson=1&onboarded=1"), wait_until="networkidle")
    sheet = page.locator("#sheet")
    paywall = page.locator(".caa-ov")
    expect(sheet).to_have_class(re.compile(r"\bon\b"))
    page.evaluate("App.openPaywall({lessonIdx:0,lesson:allLessons()[0]})")
    expect(paywall).to_have_class(re.compile(r"\bon\b"))
    expect(sheet).not_to_have_class(re.compile(r"\bon\b"))
    expect(paywall).to_have_attribute("aria-modal", "true")
    expect(paywall.locator(".caa-ls-pay")).to_be_focused()
    paywall.locator(".caa-ls-close").click()
    expect(paywall).not_to_have_class(re.compile(r"\bon\b"))
    assert page.evaluate("document.getElementById('s-course').inert") is False
    page.locator('#s-course .node[data-lesson-order="1"]').click()
    expect(sheet).to_have_class(re.compile(r"\bon\b"))
    page.evaluate("App.openPaywall({lessonIdx:0,lesson:allLessons()[0]})")
    # NXT-019: v3_locked_lesson opens the shared inline Pro sheet on Telegram
    # (covered below). If that sheet cannot load, checkout stays reachable
    # through the subscription page, which is what this test checks.
    page.route("**/course_v3_data/iphone-pwa-inline-pro.js*", lambda route: route.abort())
    paywall.locator(".caa-ls-pay").click()
    expect(page).to_have_url(re.compile(r"/subscription\.html\?.*source=v3_locked_lesson"))
    assert parse_qs(urlparse(page.url).query)["lang"] == [language]
    assert not errors


@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
def test_telegram_locked_lesson_checkout_opens_the_shared_inline_pro_sheet(page, language):
    errors = []
    opened = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on(
        "request",
        lambda request: opened.append(request)
        if request.url.endswith("/api/subscription-miniapp/inline-opened")
        else None,
    )
    page.route("**/api/**", lambda route: json_response(route, {"ok": True}))
    mock_price_preview(page)
    mock_telegram_ready(page, user_id=4242)
    mock_learning_audio(page)
    mock_course_map(page, language=language)
    page.goto(app_url(f"/course-v3.html?lang={language}&level=hsk1&lesson=1&onboarded=1"), wait_until="networkidle")
    paywall = page.locator(".caa-ov")
    page.evaluate("App.openPaywall({lessonIdx:0,lesson:allLessons()[0]})")
    expect(paywall).to_have_class(re.compile(r"\bon\b"))
    paywall.locator(".caa-ls-pay").click()

    sheet = page.locator("#hsk-inline-pro")
    expect(sheet).to_be_visible()
    expect(paywall).not_to_have_class(re.compile(r"\bon\b"))
    assert re.search(r"/course-v3\.html\?", page.url)
    for _ in range(50):
        if opened:
            break
        page.wait_for_timeout(100)
    assert len(opened) == 1
    request = opened[0]
    assert request.headers["x-telegram-init-data"] == "query_id=smoke"
    payload = request.post_data_json
    assert payload["source"] == "v3_locked_lesson"
    assert payload["attempt_id"].startswith("inline-")
    assert not errors


def test_course_v3_checkpoint_repair_resume_restores_exact_semantic_card(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_learning_audio(page)
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data["authenticated"] = True
    data["level"] = "hsk1"
    data.setdefault("progress", {}).update({"xp": 0, "streak": 0, "completed": 2})
    lessons = [lesson for unit in data["units"] for lesson in unit["lessons"]]
    lessons[0]["status"] = "done"
    lessons[1]["status"] = "done"
    lessons[2]["status"] = "current"
    lessons[2]["locked_premium"] = False
    data["user"] = {
        "name": "Resume Smoke",
        "avatar": "复",
        "language": "uz",
        "is_paid": False,
        "onboarding_completed": True,
        "foundation": {"id": "starter0_hsk1", "version": 1, "completed": True},
    }
    data["notify"] = {"enabled": True}
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))
    page.route("**/api/miniapp/event", lambda route: json_response(route, {"ok": True}))
    page.add_init_script(
        """
        if (!sessionStorage.getItem('checkpoint-resume-smoke')) {
          localStorage.clear();
          localStorage.setItem('hsk_v3_onb', '1');
          sessionStorage.setItem('checkpoint-resume-smoke', '1');
        }
        """
    )
    url = app_url("/course-v3.html?lang=uz&level=hsk1&lesson=3&autostart=1&onboarded=1")
    page.goto(url, wait_until="networkidle")
    expect(page.locator("#flow")).to_have_class(re.compile(r"\bon\b"))

    before = page.evaluate(
        """() => {
          Flow.i = Flow.queue.findIndex(c => c.card_id === 'hsk1_l1_exit_build_dialog');
          Flow._cheered = true;
          renderFlowCard();
          const card = Flow.queue[Flow.i];
          Flow.answered = true;
          recordObjectiveResult(card, false);
          Flow.next(); // first corrective spacer
          Flow.next(); // second corrective spacer
          const now = Flow.queue[Flow.i];
          return {card_id: now._sourceCard.card_id, step: now._repairStep, index: Flow.i};
        }"""
    )
    assert before["card_id"] == "hsk1_l1_exit_build_dialog"
    assert before["step"] == 2

    # A full navigation rebuilds the base lesson queue. The versioned mastery
    # state must restore the exact dynamic spacer/cursor, not a numeric index.
    page.goto(url, wait_until="networkidle")
    expect(page.locator("#flow")).to_have_class(re.compile(r"\bon\b"))
    after = page.evaluate(
        """() => ({
          card_id: Flow.queue[Flow.i]._sourceCard && Flow.queue[Flow.i]._sourceCard.card_id,
          step: Flow.queue[Flow.i]._repairStep,
          spacer: Flow.queue[Flow.i]._repairSpacer === true
        })"""
    )
    assert after == {"card_id": before["card_id"], "step": 2, "spacer": True}
    expect(page.locator("#f-body")).to_contain_text("Ishorani eslab qoling")


def test_course_v3_required_foundation_defers_challenge_deep_link(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_learning_audio(page)
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data["authenticated"] = True
    data["level"] = "hsk1"
    data.setdefault("progress", {}).update({"xp": 0, "streak": 0, "completed": 0})
    data["user"] = {
        "name": "Starter Deep Link",
        "avatar": "零",
        "language": "uz",
        "is_paid": False,
        "learner_level": "beginner",
        "onboarding_completed": True,
        "foundation": {
            "id": "starter0_hsk1",
            "version": 1,
            "required": True,
            "completed": False,
            "status": "required",
        },
    }
    data["notify"] = {"enabled": True}
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))
    challenge_requests = []
    page.on(
        "request",
        lambda request: challenge_requests.append(request.url)
        if "/api/v3/challenge/" in request.url
        else None,
    )
    page.add_init_script("localStorage.clear();")
    page.goto(
        app_url(
            "/course-v3.html?lang=uz&level=hsk1&foundation=1&challenge_id=7&onboarded=1"
        ),
        wait_until="networkidle",
    )
    page.wait_for_timeout(750)

    expect(page.locator("#flow")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#f-body")).to_contain_text("3 daqiqada")
    assert page.evaluate("Foundation.active === true && Flow.challenge === null") is True
    assert challenge_requests == []


def test_course_v3_required_foundation_load_error_blocks_and_retries(page):
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_learning_audio(page)
    data = json.loads((STATIC_ROOT / "course_v3_data/hsk1.json").read_text(encoding="utf-8"))
    data["authenticated"] = True
    data["level"] = "hsk1"
    data.setdefault("progress", {}).update({"xp": 0, "streak": 0, "completed": 0})
    data["user"] = {
        "name": "Starter Retry",
        "avatar": "零",
        "language": "uz",
        "is_paid": False,
        "learner_level": "beginner",
        "onboarding_completed": True,
        "foundation": {
            "id": "starter0_hsk1",
            "version": 1,
            "required": True,
            "completed": False,
            "status": "required",
        },
    }
    data["notify"] = {"enabled": True}
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(route, data))
    allow_lesson = {"value": False}

    def foundation_file(route):
        if allow_lesson["value"]:
            foundation = json.loads(
                (STATIC_ROOT / "course_v3_data/hsk1/lesson_01.json")
                .read_text(encoding="utf-8")
            )["foundation"]
            json_response(route, {"ok": True, "foundation": foundation},
                          headers={"Cache-Control": "no-store"})
        else:
            route.fulfill(status=503, content_type="application/json", body="{}")

    page.route("**/api/v3/lesson/foundation", foundation_file)
    challenge_requests = []
    page.on(
        "request",
        lambda request: challenge_requests.append(request.url)
        if "/api/miniapp/challenges" in request.url
        else None,
    )
    page.add_init_script("localStorage.clear();")
    page.goto(
        app_url(
            "/course-v3.html?lang=uz&level=hsk1&foundation=1&challenge_id=7&onboarded=1"
        ),
        wait_until="networkidle",
    )

    expect(page.locator("#flow")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#f-body")).to_contain_text("Asoslar hozircha ochilmadi")
    expect(page.locator("#f-cta")).to_contain_text("Qayta urinish")
    assert page.evaluate("getComputedStyle(document.querySelector('#flow .fx')).visibility") == "hidden"
    assert challenge_requests == []

    allow_lesson["value"] = True
    page.locator("#f-cta").click()
    expect(page.locator("#f-body")).to_contain_text("3 daqiqada")
    assert page.evaluate("Foundation.active === true && Foundation.required === true") is True
    assert challenge_requests == []


def test_course_v3_d1_recovery_resumes_saved_lesson_card_once(page):
    runtime_errors = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    page.on(
        "console",
        lambda message: runtime_errors.append(message.text) if message.type == "error" else None,
    )
    page.on("requestfailed", lambda request: runtime_errors.append(f"{request.url}: {request.failure}"))
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)
    page.route(
        "**/api/miniapp/gamification*",
        lambda route: json_response(route, {"ok": True, "week_activity_dates": []}),
    )
    page.route(
        "**/api/miniapp/event",
        lambda route: json_response(route, {"ok": True}),
    )
    # UIUX-007: an ordinary lesson asks for its personal review plan; with the
    # server flag off the answer is `enabled: false` and the resume is unchanged.
    page.route(
        "**/api/v3/adaptive/plan",
        lambda route: json_response(route, {"ok": True, "enabled": False, "plan": None}),
    )
    page.add_init_script(
        """
        localStorage.setItem("hsk_v3_onb", "1");
        localStorage.setItem("hsk_v3_level", "hsk1");
        localStorage.setItem(
          "hsk_v3_lesson_resume:v2:hsk1:1",
          JSON.stringify({i: 3, at: Date.now()})
        );
        """
    )

    page.goto(
        app_url(
            "/course-v3.html?lang=uz&level=hsk1&lesson=1&autostart=1&source=d1_recovery_v1&onboarded=1"
        ),
        wait_until="networkidle",
    )

    expect(page.locator("#flow")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#f-count")).to_contain_text("4 /")
    assert page.evaluate("Flow.i") == 3
    assert "autostart" not in page.url
    assert runtime_errors == []


def _mock_drill_environment(page, *, plan=None, plan_status=200, level="hsk1", completed=40):
    """Mashq sahifasi uchun umumiy stublar: daraja, gate, TTS va reja."""
    posted = {"words": [], "report": []}

    # initData bo'sh bo'lsa sahifa serverdan so'z SO'RAMAYDI (Telegram'dan
    # tashqarida ochilish yo'li), shuning uchun stub majburiy.
    mock_telegram_ready(page)
    page.route(
        re.compile(r".*/api/voice-practice/me.*"),
        lambda route: json_response(route, {"level": level, "completed_lessons": completed}),
    )
    page.route(
        re.compile(r".*/api/v3/practice/(daily|ad)-gate$"),
        lambda route: json_response(route, {"ok": True, "allowed": True}),
    )
    page.route(
        re.compile(r".*/api/v3/tts.*"),
        lambda route: route.fulfill(status=204, body=""),
    )

    def words(route):
        posted["words"].append(json.loads(route.request.post_data))
        if plan_status != 200:
            route.fulfill(status=plan_status, content_type="application/json", body="{}")
            return
        json_response(
            route,
            {"ok": True, "skill": "recognition", "day": "2026-09-05", "words": plan or []},
        )

    def report(route):
        posted["report"].append(json.loads(route.request.post_data))
        json_response(route, {"ok": True, "recorded": 0, "scheduled": 0})

    page.route(re.compile(r".*/api/v3/practice/words$"), words)
    page.route(re.compile(r".*/api/v3/practice/report$"), report)
    return posted


def test_recognition_drill_uses_the_words_the_server_selected(page):
    """Mashq endi tasodifiy emas: server takrorga tayyor so'zlarni beradi.

    Ilgari `pool[Math.floor(Math.random()*pool.length)]` edi, ya'ni o'quvchi
    bir ieroglifni o'nlab marta xato qilsa ham u qaytmasdi.
    """
    plan = [
        {"zh": "你", "kind": "review", "box": 0},
        {"zh": "好", "kind": "new", "box": 0},
        {"zh": "我", "kind": "review", "box": 1},
    ]
    posted = _mock_drill_environment(page, plan=plan)

    page.goto(
        app_url("/course_v3_recognition.html?lang=uz&level=hsk1"), wait_until="networkidle"
    )
    page.wait_for_timeout(400)

    assert posted["words"], "reja so'ralmadi"
    assert posted["words"][0]["feature"] == "recognition"

    state = page.evaluate(
        "() => ({order: quiz.slice(0,3).map(q => q.zh), reviews: quiz.filter(q => q.review).length})"
    )
    assert state["order"] == ["你", "好", "我"], state
    assert state["reviews"] == 2

    # Takror so'zda belgi ko'rinadi — o'quvchi moslashuvni KO'RADI.
    expect(page.locator(".pcoach-bubble")).to_contain_text("takror")


def test_recognition_drill_falls_back_when_the_server_cannot_choose(page):
    """Server yiqilsa mashq baribir to'liq ishlaydi."""
    _mock_drill_environment(page, plan_status=500)

    page.goto(
        app_url("/course_v3_recognition.html?lang=uz&level=hsk1"), wait_until="networkidle"
    )
    page.wait_for_timeout(400)

    assert page.evaluate("() => quiz.length") == 10
    expect(page.locator(".tile")).to_have_count(4)
    expect(page.locator(".lead .pill")).to_have_count(0)


def test_recognition_drill_reports_every_answer_not_only_mistakes(page):
    """Interval takrori TO'G'RI javoblarni ham biladi — ular so'zni
    siyraklashtiradi. Ilgari faqat xatolar yuborilardi."""
    plan = [{"zh": "你", "kind": "new", "box": 0}, {"zh": "好", "kind": "new", "box": 0}]
    posted = _mock_drill_environment(page, plan=plan)

    page.goto(
        app_url("/course_v3_recognition.html?lang=uz&level=hsk1"), wait_until="networkidle"
    )
    page.wait_for_timeout(400)

    # Har savolda to'g'ri variantni bosamiz.
    for _ in range(10):
        page.evaluate(
            """() => {
                const q = quiz[qi];
                if (!q) return;
                pick(q.opts.findIndex(o => o.ok));
            }"""
        )
        page.wait_for_timeout(1100)

    page.wait_for_timeout(300)
    assert posted["report"], "natija yuborilmadi"
    body = posted["report"][-1]
    assert body["feature"] == "recognition"
    assert len(body["results"]) == 10
    assert all(item["correct"] for item in body["results"])
    assert "mistakes" not in body


def _mock_pronounce(page, score):
    """Talaffuz baholashini stub qiladi (mikrofon e2e da yo'q)."""
    page.route(
        re.compile(r".*/api/voice-practice/pronounce$"),
        lambda route: json_response(
            route,
            {"ok": True, "score": score, "passed": score >= 60, "heard": "谢谢", "target": "谢谢"},
        ),
    )


def test_pronunciation_drill_uses_the_words_the_server_selected(page):
    plan = [
        {"zh": "谢谢", "kind": "review", "box": 0},
        {"zh": "再见", "kind": "new", "box": 0},
    ]
    posted = _mock_drill_environment(page, plan=plan)
    _mock_pronounce(page, 90)

    page.goto(
        app_url("/course_v3_pronunciation.html?lang=uz&level=hsk1"), wait_until="networkidle"
    )
    page.wait_for_timeout(400)

    assert posted["words"][0]["feature"] == "pronunciation"
    state = page.evaluate(
        "() => ({first: list.slice(0,2).map(w => w.h), review: !!list[0].review, n: list.length})"
    )
    assert state["first"] == ["谢谢", "再见"], state
    assert state["review"] is True
    assert state["n"] == 10
    expect(page.locator("#cnt .pill")).to_contain_text("takror")


def test_pronunciation_moves_on_after_three_failed_attempts(page):
    """Ilgari xato bo'lsa kursor SILJIMASDI — o'quvchi so'zda tiqilib qolardi.

    Uch urinishdan keyin to'g'ri talaffuz eshittirilib, keyingisiga o'tiladi
    va so'z zaif deb belgilanadi (ertaga qaytadi).
    """
    posted = _mock_drill_environment(page, plan=[{"zh": "谢谢", "kind": "new", "box": 0}])
    _mock_pronounce(page, 10)

    page.goto(
        app_url("/course_v3_pronunciation.html?lang=uz&level=hsk1"), wait_until="networkidle"
    )
    page.wait_for_timeout(400)
    expect(page.locator("#cnt")).to_contain_text("1 / 10")

    for _ in range(3):
        page.evaluate("() => applyScore(10, '')")
        page.wait_for_timeout(120)

    # Uchinchi urinishdan keyin to'g'ri javob ko'rsatiladi va siljish boshlanadi.
    expect(page.locator("#fb")).to_contain_text("谢谢")
    page.wait_for_timeout(2000)
    expect(page.locator("#cnt")).to_contain_text("2 / 10")

    # Muvaffaqiyat hisoblagichi tegilmaydi — bu so'z o'tmagan.
    assert page.evaluate("() => okCount") == 0

    page.evaluate("() => reportResults()")
    page.wait_for_timeout(200)
    assert posted["report"], "natija yuborilmadi"
    body = posted["report"][-1]
    assert body["feature"] == "pronunciation"
    assert body["results"] == [{"hanzi": "谢谢", "correct": False}]
    assert "mistakes" not in body


def test_pronunciation_skip_during_the_success_animation_advances_once(page):
    """Mavjud nuqson: muvaffaqiyat animatsiyasi paytida "o'tkazib yuborish"
    bosilsa `i` IKKI marta oshib ketardi — reklama oralig'i indeksi
    o'tkazib yuborilar va oxirgi savol chizilmasdi."""
    _mock_drill_environment(page, plan=[])
    _mock_pronounce(page, 95)

    page.goto(
        app_url("/course_v3_pronunciation.html?lang=uz&level=hsk1"), wait_until="networkidle"
    )
    page.wait_for_timeout(400)

    page.evaluate("() => applyScore(95, '')")
    page.evaluate("() => skipWord()")
    page.wait_for_timeout(1600)

    expect(page.locator("#cnt")).to_contain_text("2 / 10")
    assert page.evaluate("() => i") == 1


def test_course_v3_support_pages_render_real_static_data(page):
    # Yodlash bo'limi usul tanlanmagan bo'lsa avval "Qaysi usul?" so'raydi va
    # o'sha qadamda belgi ko'rinmaydi. Tanlov saqlangan (qaytgan) user'ni taqlid
    # qilib, deck to'g'ridan belgini o'rgatishdan boshlaydi.
    page.add_init_script("localStorage.setItem('hsk_memo_pref', 'radical');")
    pages = [
        (
            "/hsk-lugat.html?lang=uz&char=%E4%BD%A0&theme=light&level=hsk1",
            # Ba'zi sarlavhalar (masalan "Tarkibi") CSS text-transform:uppercase
            # bilan KO'RINISHDA katta harfda, lekin DOM matni asl registrda —
            # shuning uchun harf registriga bog'liq bo'lmagan moslik ishlatamiz.
            ["Tarkibi", "Tez eslab qolish", "你好"],
        ),
        (
            # "1/8" — deck 8 kartadan qurilgani (statik belgi ma'lumoti yuklangani)
            # deterministik isbot. Belgining o'zi (你) birinchi qadamda ko'rinishi
            # buildSteps() tasodifiy tartibiga bog'liq (ba'zan HanziWriter SVG yoki
            # pinyin qadami) — shuning uchun unga tayanmaymiz (flaky bo'lardi).
            "/course_v3_memorize.html?lang=uz&char=%E4%BD%A0&from=lugat&theme=light&level=hsk1",
            ["1/8"],
        ),
        (
            "/course_v3_test.html?lang=uz&level=hsk1&theme=light",
            ["Test markazi", "HSK testlari", "14 savol"],
        ),
    ]

    for path, expected_texts in pages:
        page.goto(app_url(path), wait_until="networkidle")
        for text in expected_texts:
            expect(page.locator("body")).to_contain_text(
                re.compile(re.escape(text), re.IGNORECASE)
            )


def test_hsk_exam_uses_public_questions_and_server_result(page):
    runtime_errors = []
    requests = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    page.on(
        "console",
        lambda message: runtime_errors.append(message.text) if message.type == "error" else None,
    )
    page.on("request", lambda request: requests.append(request.url))
    mock_telegram_ready(page)
    page.route(
        "**/api/voice-practice/me*",
        lambda route: json_response(route, {"ok": True, "level": "hsk1"}),
    )
    page.route(
        "**/api/v3/practice/daily-gate",
        lambda route: json_response(route, {"ok": True, "allowed": True}),
    )
    page.route(
        "**/api/v3/exams/start",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "session": {
                    "id": "hsk-exam:1:hsk1:v2:smoke",
                    "level": "hsk1",
                    "duration_min": 25,
                    "pass_score": 60,
                    "questions": [
                        {
                            "id": "hsk1:q1",
                            "material_version": 2,
                            "format": "text_choice",
                            "section": "reading",
                            "prompt": "To'g'ri tarjimani tanlang",
                            "sentence": "你好",
                            "options": ["Salom", "Xayr"],
                        },
                        {
                            "id": "hsk1:q2",
                            "material_version": 2,
                            "format": "text_choice",
                            "section": "reading",
                            "prompt": "To'g'ri javobni tanlang",
                            "sentence": "谢谢",
                            "options": ["Rahmat", "Kechirasiz"],
                        },
                    ],
                },
            },
        ),
    )
    page.route(
        "**/api/v3/exams/complete",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "score": 1,
                "total": 2,
                "percent": 50,
                "passed": False,
                "pass_score": 60,
                "section_scores": {"reading": {"score": 1, "total": 2, "percent": 50}},
                "wrong_items": [{"question": "谢谢", "correct_answer": "Rahmat"}],
                "reward": {"awarded_xp": 10},
            },
        ),
    )

    page.goto(app_url("/course_v3_test.html?lang=uz&level=hsk1"), wait_until="networkidle")
    page.get_by_text("HSK 1", exact=True).click()
    expect(page.locator("#exam .opt")).to_have_count(2)
    page.locator("#exam .opt").nth(0).click()
    expect(page.locator("#exam")).to_contain_text("谢谢")
    expect(page.locator("#exam .opt")).to_have_count(2)
    page.locator("#exam .opt").nth(1).click()

    expect(page.locator("#exam")).to_contain_text("50%")
    expect(page.locator("#exam")).to_contain_text("Rahmat")
    assert not any("/course_v3_data/exams/" in url for url in requests)
    assert runtime_errors == []


def test_mistake_filters_show_real_category_material(page):
    runtime_errors = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    page.on(
        "console",
        lambda message: runtime_errors.append(message.text) if message.type == "error" else None,
    )
    mock_telegram_ready(page)
    targets = [
        {
            "id": 1, "category": "word", "kind": "question", "sources": ["test"],
            "zh": "你好", "question": "你好 nimani anglatadi?", "wrong": "Xayr",
            "answer": "Salom", "count": 2, "passed": 0, "required": 3,
        },
        {
            "id": 2, "category": "word", "kind": "question", "sources": ["challenge"],
            "zh": "谢谢", "question": "谢谢 nimani anglatadi?", "wrong": "Salom",
            "answer": "Rahmat", "count": 1, "passed": 0, "required": 3,
        },
        {
            "id": 3, "category": "grammar", "kind": "question", "sources": ["lesson"],
            "zh": "我去昨天", "question": "Gapni to'g'ri tartiblang", "wrong": "我去昨天",
            "answer": "我昨天去", "count": 1, "passed": 0, "required": 3,
        },
    ]

    def send_mistakes(route):
        category = parse_qs(urlparse(route.request.url).query).get("category", [None])[0]
        filtered = [item for item in targets if not category or item["category"] == category]
        json_response(
            route,
            {
                "ok": True,
                "summary": {"total": 3, "categories": {"word": 2, "grammar": 1}, "unit": "targets"},
                "pagination": {"offset": 0, "limit": 30, "returned": len(filtered), "has_more": False},
                "targets": filtered,
                "items": [],
            },
        )

    page.route("**/api/miniapp/mistakes*", send_mistakes)

    page.goto(app_url("/course_v3_mistakes.html?lang=uz&level=hsk1"), wait_until="networkidle")
    expect(page.locator("#content")).to_contain_text("HSK test")
    page.get_by_role("button", name="Grammatika · 1").click()
    expect(page.locator("#content")).to_contain_text("Gapni to'g'ri tartiblang")
    expect(page.locator("#content")).not_to_contain_text("你好 nimani anglatadi?")
    assert runtime_errors == []


def test_practice_icon_accessibility_names_follow_selected_locale(page):
    locales = {
        "uz": {"back": "Orqaga", "say": "Talaffuz qiling", "close": "yopish", "sheet_close": "Yopish",
               "settings": "sozlamalar", "keyboard": "klaviatura", "mic": "gapirish",
               "send": "yuborish", "listen": "Tinglash"},
        "ru": {"back": "Назад", "say": "Произнесите", "close": "закрыть", "sheet_close": "Закрыть",
               "settings": "настройки", "keyboard": "клавиатура", "mic": "говорить",
               "send": "отправить", "listen": "Послушать"},
        "tj": {"back": "Бозгашт", "say": "Талаффуз кунед", "close": "пӯшидан", "sheet_close": "Пӯшидан",
               "settings": "танзимот", "keyboard": "клавиатура", "mic": "гап задан",
               "send": "фиристодан", "listen": "Гӯш кардан"},
    }
    pages = (
        ("course_v3_memorize.html", ".top .ix", "back"),
        ("course_v3_test.html", ".top .ix", "back"),
        ("course_v3_mistakes.html", ".top .ix", "back"),
        ("course_v3_recognition.html", ".top .ix", "back"),
        ("course_v3_pronunciation.html", ".top .ix", "back"),
        ("course_v3_pronunciation.html", ".mic", "say"),
        ("course_v3_voice.html", ".top .ic:first-child", "close"),
        ("course_v3_voice.html", ".top .ic:last-child", "settings"),
        ("course_v3_voice.html", "#ctrlRow button.sq", "keyboard"),
        ("course_v3_voice.html", "#mic", "mic"),
        ("course_v3_voice.html", ".kb .kbclose", "close"),
        ("course_v3_voice.html", "#kbSend", "send"),
    )
    for locale, labels in locales.items():
        for path, selector, key in pages:
            page.goto(app_url(f"/{path}?lang={locale}"), wait_until="domcontentloaded")
            expect(page.locator(selector)).to_have_attribute("aria-label", labels[key])
        page.goto(app_url(f"/course_v3_mistakes.html?lang={locale}"), wait_until="domcontentloaded")
        expect(page.locator(".rv-top .ix")).to_have_attribute("aria-label", labels["sheet_close"])
        assert page.evaluate("window.MISTAKES_A11Y.listen") == labels["listen"]


def test_course_language_switch_uses_local_catalogs_and_saves_selected_code(page):
    errors, saved, translation_requests = [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    page.route("**/api/**", lambda route: json_response(route, {"ok": True}))
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)

    def save_language(route):
        assert route.request.headers.get("x-telegram-init-data") == "query_id=smoke"
        saved.append(route.request.post_data_json)
        json_response(route, {"ok": True, **saved[-1]})

    page.route("**/api/v3/language", save_language)
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');localStorage.setItem('hsk_v3_level','hsk1');")
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.locator("#hsk-launch-splash").wait_for(state="hidden")
    page.on("request", lambda request: translation_requests.append(request.url)
            if "-i18n.js" in request.url else None)
    for index, (language, label) in enumerate((("ru", "Русский"), ("tj", "Тоҷикӣ"), ("uz", "O'zbekcha")), 1):
        page.evaluate("App.langPicker()")
        page.locator("#sheet-body").get_by_role("button", name=label, exact=True).click()
        page.wait_for_function("(code) => LANG === code", arg=language)
        page.wait_for_function("document.querySelector('#sheet').classList.contains('on') === false")
        expect(page.locator("html")).to_have_attribute("lang", "tg" if language == "tj" else language)
        messages = json.loads((APP_ROOT / f"localization/ui/{language}/course.json").read_text())["messages"]
        expect(page.locator('#nav [data-i="course"]')).to_have_text(messages["nav.course"])
        expect(page.locator('#nav [data-i="profile"]')).to_have_text(messages["nav.profile"])
        expect(page.locator("#sheet")).not_to_have_class(re.compile(r"\bon\b"))
        # Wait for the signed preference POST to finish before the next choice.
        page.wait_for_load_state("networkidle")
        assert saved == [{"language": code} for code in ("ru", "tj", "uz")[:index]]
    assert translation_requests == []
    assert errors == []


def test_course_language_failed_save_reverts_ui_with_existing_local_error(page):
    errors, attempted = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # The intentional HTTP 503 may be logged as a browser resource error;
    # only uncaught JavaScript exceptions are regressions in this test.
    page.route("**/api/**", lambda route: json_response(route, {"ok": True}))
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)

    def reject_language(route):
        attempted.append(route.request.post_data_json)
        if len(attempted) == 1:
            json_response(route, {"ok": False, "language": "ru"})
        else:
            route.fulfill(status=503, content_type="application/json",
                          body='{"ok":false,"error":"unavailable"}')

    page.route("**/api/v3/language", reject_language)
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');localStorage.setItem('hsk_v3_level','hsk1');")
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.locator("#hsk-launch-splash").wait_for(state="hidden")
    error_copy = json.loads((APP_ROOT / "localization/ui/uz/course.json").read_text())["messages"]["onboarding.saveError"]

    for language, label in (("ru", "Русский"), ("tj", "Тоҷикӣ")):
        page.evaluate("App.langPicker()")
        page.locator("#sheet-body").get_by_role("button", name=label, exact=True).click()
        page.wait_for_function("() => App._languagePendingCount === 0")
        assert page.evaluate("LANG") == "uz"
        expect(page.locator("html")).to_have_attribute("lang", "uz")
        expect(page.locator("#toast")).to_contain_text(error_copy)
    assert attempted == [{"language": "ru"}, {"language": "tj"}]
    assert errors == []


def test_course_language_rapid_changes_are_serial_and_failed_last_save_rolls_back(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/api/**", lambda route: json_response(route, {"ok": True}))
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1');localStorage.setItem('hsk_v3_level','hsk1');")
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.locator("#hsk-launch-splash").wait_for(state="hidden")
    page.evaluate("""() => {
      window.languageDeferred = [];
      const oldFetch = window.fetch.bind(window);
      window.fetch = function(url, init) {
        if (url === "/api/v3/language") {
          return new Promise(function(resolve) {
            languageDeferred.push({body: JSON.parse(init.body), resolve: resolve});
          });
        }
        return oldFetch(url, init);
      };
    }""")
    page.evaluate("() => { App.pickLang('ru'); App.pickLang('tj'); }")
    page.wait_for_function("() => languageDeferred.length === 1")
    assert page.evaluate("languageDeferred[0].body.language") == "ru"
    assert page.evaluate("LANG") == "tj"
    page.evaluate("""() => languageDeferred[0].resolve(new Response(
      JSON.stringify({ok:true,language:"ru"}),{status:200,headers:{"Content-Type":"application/json"}}
    ))""")
    page.wait_for_function("() => languageDeferred.length === 2")
    assert page.evaluate("languageDeferred[1].body.language") == "tj"
    page.evaluate("""() => languageDeferred[1].resolve(new Response(
      JSON.stringify({ok:false}),{status:200,headers:{"Content-Type":"application/json"}}
    ))""")
    page.wait_for_function("() => App._languagePendingCount === 0 && LANG === 'ru'")
    expect(page.locator("html")).to_have_attribute("lang", "ru")
    assert errors == []


def test_course_resource_and_writer_labels_follow_selected_locale(page):
    expected = {
        "uz": {"dict": "Ieroglif lug'ati", "phrases": "Tayyor gaplar", "write": "书写 Yozish", "settings": "Dars sozlamalari", "new": "YANGI"},
        "ru": {"dict": "Словарь иероглифов", "phrases": "Готовые фразы", "write": "书写 Письмо", "settings": "Настройки урока", "new": "НОВОЕ"},
        "tj": {"dict": "Луғати иероглиф", "phrases": "Ибораҳои омода", "write": "书写 Навиштан", "settings": "Танзимоти дарс", "new": "НАВ"},
    }
    runtime_errors = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    page.on(
        "console",
        lambda message: runtime_errors.append(message.text + " @ " + message.location.get("url", "")) if message.type == "error" else None,
    )
    page.route("**/api/**", lambda route: json_response(route, {"ok": True}))

    for locale, labels in expected.items():
        mock_price_preview(page)
        mock_telegram_ready(page)
        mock_course_map(page, language=locale)
        page.add_init_script(
            "localStorage.setItem('hsk_v3_onb','1');localStorage.setItem('hsk_v3_level','hsk1');"
        )
        page.goto(
            app_url(f"/course-v3.html?lang={locale}&level=hsk1&onboarded=1"),
            wait_until="networkidle",
        )
        page.locator('nav button[data-s="mashq"]').click()
        page.evaluate("NEW_SECTION_RELEASES['ready-phrases']=Date.now();renderMashq()")
        expect(page.locator("#m-ready-phrases .new-section-badge")).to_have_text(labels["new"])
        page.evaluate("setLessonFlowControls()")
        expect(page.locator("#flow .fgear")).to_have_attribute("aria-label", labels["settings"])

        page.locator("#m-dict").click()
        expect(page.locator("#resource-dict")).to_have_attribute("aria-label", labels["dict"])
        expect(page.locator("#resource-dict iframe")).to_have_attribute("title", labels["dict"])
        page.evaluate("RESOURCE.close();RESOURCE.open('phrases')")
        expect(page.locator("#resource-phrases")).to_have_attribute("aria-label", labels["phrases"])
        expect(page.locator("#resource-phrases iframe")).to_have_attribute("title", labels["phrases"])

        page.evaluate("setWriteBtn('字');App.openWriter('字')")
        expect(page.locator("#writebtn")).to_have_attribute("aria-label", labels["write"])
        expect(page.locator("#writeframe")).to_have_attribute("title", labels["write"])

    assert runtime_errors == []


def test_challenge_question_is_blind_until_server_submit(page):
    runtime_errors = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    page.on(
        "console",
        lambda message: runtime_errors.append(message.text) if message.type == "error" else None,
    )
    page.route("**/api/miniapp/event", lambda route: json_response(route, {"ok": True}))
    mock_learning_audio(page)
    page.on("requestfailed", lambda request: runtime_errors.append(f"{request.url}: {request.failure}"))
    page.route(
        "**/api/miniapp/gamification*",
        lambda route: json_response(route, {"ok": True, "week_activity_dates": []}),
    )
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    challenge = {
        "id": 7,
        "status": "accepted",
        "viewer_role": "challenger",
        "challenger": {"id": 1, "name": "Smoke Test"},
        "opponent": {"id": 2, "name": "Raqib"},
        "other_user": {"id": 2, "name": "Raqib"},
        "viewer_level": "hsk1",
        "other_level": "hsk2",
        "viewer_done": False,
        "opponent_done": False,
        "challenger_score": None,
        "challenger_total": None,
        "opponent_score": None,
        "opponent_total": None,
        "winner_user_id": None,
    }
    page.route(
        "**/api/miniapp/challenges",
        lambda route: json_response(route, {"ok": True, "items": [challenge]}),
    )
    page.route(
        "**/api/miniapp/challenges/7/start",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "session": {
                    "id": "challenge:7:1",
                    "questions": [
                        {
                            "id": "challenge:q1",
                            "type": "meaning_to_hanzi",
                            "prompt": "Salom so'zini tanlang",
                            "options": ["你好", "谢谢"],
                        }
                    ],
                },
            },
        ),
    )
    submitted = []

    def submit_round(route):
        submitted.append(route.request.post_data_json)
        json_response(route, {
            "ok": True, "challenge": {**challenge, "viewer_done": True},
            "score": 0, "total": 1,
            "wrong_items": [{"question": "Salom so'zini tanlang", "correct_answer": "你好", "pinyin": "nǐ hǎo"}],
        })

    page.route("**/api/miniapp/challenges/7/submit", submit_round)
    page.add_init_script(
        "localStorage.setItem('hsk_v3_onb','1'); localStorage.setItem('hsk_v3_level','hsk1');"
    )

    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&challenge_id=7&onboarded=1"),
        wait_until="networkidle",
    )
    page.get_by_role("button", name="Raundni boshlash").click()
    expect(page.locator("#flow")).to_have_class(re.compile(r"\bon\b"))
    assert page.evaluate("Flow.queue[0].correct_index") is None
    page.locator("#f-body .opt").nth(1).click()

    expect(page.locator("#f-msg")).to_contain_text("Javob qabul qilindi")
    assert page.locator("#f-hp").inner_text() == "5"
    assert page.evaluate("Flow.challenge.answers") == [
        {"question_id": "challenge:q1", "selected_index": 1}
    ]
    assert submitted == []
    page.locator("#f-barbtn").click()
    expect(page.locator("#sheet-body")).to_contain_text("0 / 1")
    expect(page.locator("#sheet-body .ch-review")).to_contain_text("你好")
    expect(page.locator("#sheet-body .ch-review")).to_contain_text("nǐ hǎo")
    assert submitted == [{"answers": [{"question_id": "challenge:q1", "selected_index": 1}]}]
    assert page.evaluate("Flow.challenge") is None
    assert runtime_errors == []


def test_rating_profile_opens_exact_user_chat_and_shows_challenge_cooldown(page):
    runtime_errors = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    page.on(
        "console",
        lambda message: runtime_errors.append(message.text) if message.type == "error" else None,
    )
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    page.route(
        "**/api/miniapp/challenges",
        lambda route: json_response(
            route,
            {
                "ok": False,
                "error": "challenge_cooldown",
                "retry_after_seconds": 421,
            },
        ),
    )
    page.route(
        "**/api/v3/avatar/22",
        lambda route: route.fulfill(
            status=200,
            content_type="image/webp",
            body=(STATIC_ROOT / "assets/hsk-ai-avatar.webp").read_bytes(),
        ),
    )
    page.add_init_script(
        "localStorage.setItem('hsk_v3_onb','1'); localStorage.setItem('hsk_v3_level','hsk1');"
    )

    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"),
        wait_until="networkidle",
    )
    page.evaluate(
        """() => {
          window.__openedTelegramUrl = '';
          window.__externalUrl = '';
          tg.openTelegramLink = url => { window.__openedTelegramUrl = url; };
          window.open = url => { window.__externalUrl = url; };
          ratingUsers = [{
            rank: 2, me: false, a: 'A', n: 'Abush', xp: 100,
            totalXp: 100, weeklyXp: 100, p: 0, username: 'abush',
            tgId: 22, level: 'hsk1', completedLessons: 1, refStatus: 'active'
          }];
          openRatingUser(0, 'rating');
        }"""
    )

    chat_button = page.locator("#upov .upacts .b-tg")
    expect(chat_button).to_have_attribute("aria-label", "Yozish")
    chat_button.click()
    assert page.evaluate("window.__openedTelegramUrl") == "https://t.me/abush"
    assert page.evaluate("window.__externalUrl") == ""

    page.locator("#upov .upacts .b-ch").click()
    expect(page.locator("#toast")).to_contain_text("15 daqiqada bir marta")
    expect(page.locator("#toast")).to_contain_text("8 daqiqadan keyin")
    assert runtime_errors == []


def admin_payload():
    advanced = {
        "explain": "Product health metrikalari tanlangan davr bo'yicha.",
        "cards": [
            {"label": "D1 retention", "value": "50%", "note": "5/10 user", "tone": "good"},
            {"label": "D7 retention", "value": "30%", "note": "3/10 user", "tone": "good"},
            {"label": "Avg session", "value": "12 min", "note": "8 Mini App session", "tone": "info"},
            {
                "label": "Platforma belgilari",
                "value": "iOS · iPhone · N1 · P1 · HSK3.0 · SHA256",
                "note": "Rasmiy belgilar: iOS · iPhone · N1 · P1 · HSK3.0 · SHA256",
                "tone": "info",
            },
        ],
        "payment": {
            "funnel": {
                "steps": [
                    {"key": "paywall_seen", "label": "To'lov oynasi", "users": 10},
                    {"key": "checkout_opened", "label": "Checkout ochdi", "users": 6},
                    {"key": "payment_screenshot_submitted", "label": "Skrinshot yubordi", "users": 3},
                    {"key": "payment_approved", "label": "Tasdiqlandi", "users": 2},
                ],
                "abandon_step": "To'lov oynasi → Checkout ochdi",
                "abandon_count": 4,
                "abandon_rate": 40.0,
                "explain": "Payment abandon step izohi.",
            }
        },
        "feature_adoption": {
            "paid_denominator": 3,
            "free_denominator": 9,
            "rows": [
                {"label": "Darslar", "paid": 2, "free": 5, "paid_rate": 66.7, "free_rate": 55.6},
                {"label": "AI savol-javob", "paid": 1, "free": 4, "paid_rate": 33.3, "free_rate": 44.4},
            ],
            "explain": "Feature adoption izohi.",
        },
    }
    return {
        "ok": True,
        "generated_at": "28.06.2026 11:30",
        "data_quality": {
            "rows": [
                {"key": "course", "label": "Course event", "last_at": "28.06.2026 11:29", "status": "ok"}
            ]
        },
        "report_text": "Real hisobot: 12 foydalanuvchi, 3 aktiv obuna.",
        "statistics_reports": [
            {"key": "weekly", "title": "Haftalik", "note": "Oxirgi 7 kun", "cards": [], "course": {}, "metrics": {}, "text": "Weekly hisobot", "advanced": advanced},
            {"key": "monthly", "title": "Oylik", "note": "Oxirgi 30 kun", "cards": [], "course": {}, "metrics": {}, "text": "Monthly hisobot", "advanced": advanced},
            {"key": "all_time", "title": "To'liq", "note": "Butun davr", "cards": [], "course": {}, "metrics": {}, "text": "Real hisobot: 12 foydalanuvchi, 3 aktiv obuna.", "advanced": advanced},
        ],
        "summary": [
            {"label": "Фойдаланувчилар", "value": 12, "note": "5 бугун фаол", "tone": "info"},
            {"label": "Фаол обуна", "value": 3, "note": "ҳозир тўловли", "tone": "good"},
            {"label": "Тўлов текширувда", "value": 2, "note": "админ кўриши керак", "tone": "warn"},
            {"label": "Иссиқ мижозлар", "value": 4, "note": "обунага яқин", "tone": "danger"},
        ],
        "counts": {
            "paid_users": 3,
            "pending_payments": 2,
            "active_week": 9,
            "active_24h": 5,
        },
        "segments": {
            "all": 12,
            "active_today": 5,
            "paid": 3,
            "pending": 2,
            "wants_pay": 4,
            "trial": 5,
            "expired": 1,
            "blocked": 0,
        },
        "payments": {
            "latest": [
                {
                    "id": 1,
                    "telegram_id": 111,
                    "name": "Ali",
                    "username": "ali",
                    "status": "pending",
                    "status_label": "Tekshiruvda",
                    "plan": "1 oy",
                    "method": "Alipay",
                    "amount": "99 TJS",
                    "submitted_at": "28.06.2026 11:00",
                    "reviewed_at": None,
                    "has_screenshot": True,
                    "comment": None,
                }
            ]
        },
        "course": {
            "opened_users": 10,
            "lesson_users": 7,
            "completed_users": 4,
            "completed_sections": 18,
            "completed_book_lessons": 3,
            "avg_sections": 4.5,
        },
        "channels": {"enabled": True, "active_count": 1, "items": []},
        "ads": {"total": 2, "active": 1, "delivered": 20, "failed": 1, "latest": []},
        "feedback": {"pending": 1, "completed": 6, "values": {}},
        "subscription_sources": [],
        "prices": [{"method": "Alipay", "plan": "1 oy", "amount": "99 TJS"}],
        "users": [
            {
                "id": 111,
                "name": "Ali",
                "username": "ali",
                "language": "O'zbekcha",
                "level": "HSK1",
                "mode": "Kurs",
                "status": "active",
                "status_label": "Faol",
                "payment_status": "approved",
                "payment_label": "Tasdiqlangan",
                "plan": "1 oy",
                "method": "Alipay",
                "end_date": "01.07.2026 12:00",
                "last_active": "hozir",
                "active_today": True,
                "hot_lead": False,
                "questions": "2/5",
                "bonus_left": 0,
                "streak": 4,
            },
            {
                "id": 222, "name": "Madina", "username": "madina",
                "language": "Русский", "level": "HSK2", "mode": "Kurs",
                "status": "active", "status_label": "Faol",
                "payment_status": "pending", "payment_label": "Tekshiruvda",
                "plan": "3 oy", "method": "WeChat Pay", "end_date": None,
                "last_active": "bugun", "active_today": True, "hot_lead": True,
                "questions": "1/5", "bonus_left": 0, "streak": 2,
            },
            {
                "id": 333, "name": "Rustam", "username": "rustam",
                "language": "Тоҷикӣ", "level": "HSK3", "mode": "Kurs",
                "status": "expired", "status_label": "Muddati tugagan",
                "payment_status": "approved", "payment_label": "Tasdiqlangan",
                "plan": "3_months", "method": "Visa", "end_date": "20.06.2026 12:00",
                "last_active": "kecha", "active_today": False, "hot_lead": False,
                "questions": "0/5", "bonus_left": 0, "streak": 0,
            },
        ],
        "queue": [
            {"title": "To'lov tekshiruvi", "note": "2 ta to'lov admin tasdig'ini kutyapti", "priority": "hozir", "section": "payments"}
        ],
        "modules": [
            {"key": "stats", "icon": "📊", "title": "Statistika", "note": "Umumiy hisobot", "section": "statistics", "callback": "adm:stats"},
            {"key": "give_access", "icon": "✅", "title": "Obuna berish", "note": "Istalgan muddatga paid active", "section": "settings", "callback": "adm:giveaccess_info"},
            {"key": "course_access", "icon": "📚", "title": "Kurs access", "note": "Paywall yoki vaqtinchalik free rejimi", "section": "settings", "callback": "adm:course_access"},
            {"key": "ads_hub", "icon": "📣", "title": "Reklama", "note": "Mini App reklama va ilova promosi", "section": "settings", "callback": "adm:ad_placements"},
            {"key": "prices", "icon": "💳", "title": "Narxlar", "note": "Obuna narxlari", "section": "settings", "callback": "adm:prices"},
            {"key": "help", "icon": "🆘", "title": "Yordam", "note": "Aloqa", "section": "settings", "callback": "adm:help"},
            {"key": "hsk30", "icon": "📚", "title": "HSK 3.0", "note": "Kurs sozlamalari", "section": "settings", "callback": "adm:hsk30"},
            {"key": "audio", "icon": "🎵", "title": "Аудио бошқаруви", "note": "Эски курс аудиоси", "section": "settings", "callback": "adm:audio_panel"},
            {"key": "course_sales_experiment", "icon": "🧭", "title": "HSK сотув тажрибаси", "note": "Сотув экрани вариантлари", "section": "settings", "callback": "adm:course_sales_experiment"},
            {"key": "limits", "icon": "⚙️", "title": "Limitlar", "note": "Kunlik limitlar", "section": "settings", "callback": "adm:limits"},
            {"key": "discount", "icon": "🎁", "title": "Chegirma", "note": "Shaxsiy yoki segment", "section": "settings", "callback": "adm:discount"},
        ],
        "monitor": {
            "ticker": [{"label": "24 soat aktiv", "value": 5, "tone": "up"}],
            "heat": [{"label": "dars tugadi", "value": 4, "tone": "hot"}],
            "bars": [
                {"label": "24 soat aktiv", "value": 5, "tone": "hot"},
                {"label": "Tekshiruvdagi to'lov", "value": 2, "tone": "warn"},
            ],
        },
    }


def admin_management_payload():
    return {
        "ok": True,
        "course_access": {
            "mode": "subscription", "effective_mode": "subscription",
            "free_active": False, "free_until": None,
            "saved_at": None, "updated_by_telegram_id": None,
        },
        "prices": [
            {
                "method": method, "method_label": label, "plan": "1_month",
                "plan_label": "1 oy", "amount": amount, "currency": currency,
                "text": f"{amount} {currency}", "qr_method": qr_method, "qr_set": False,
            }
            for method, label, amount, currency, qr_method in [
                ("visa", "Visa", 99, "TJS", False),
                ("alipay", "Alipay", 79, "¥", True),
                ("wechat", "WeChat Pay", 89, "¥", True),
            ]
        ],
        "payment_details": "TEST DC instructions",
        "payment_details_alif": "TEST Alif instructions",
        "help": {
            "admin_contact": "@test_support",
            "links": [{"key": "course", "lang": "uz", "icon": "📚", "label": "Kurs", "value": "https://example.test/help/course"}],
        },
        "hsk30": {
            "enabled": True, "unlock_payment_enabled": True,
            "unlock_price_tjs": 10, "live_levels": ["nhsk1", "nhsk2"],
            "qr": {"alipay": False, "wechat": False}, "stats": {},
        },
    }


def expect_admin_inline_module(page, key):
    expect(page.locator(f'#modulePanel #drawer.inline[data-inline-module="{key}"]')).to_be_visible()
    expect(page.locator("#drawer")).to_have_css("position", "static")
    expect(page.locator("#scrim")).not_to_have_class(re.compile(r"\bopen\b"))
    expect(page.locator("#scrim")).to_have_css("pointer-events", "none")
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


def capture_admin_evidence(page, view, viewport_width):
    if os.getenv("ADMIN_E2E_SCREENSHOTS") != "1":
        return
    screenshot_dir = Path(os.getenv("ADMIN_E2E_SCREENSHOT_DIR", str(APP_ROOT / "output/playwright")))
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    expect(page.locator("#toast")).not_to_be_visible()
    page.screenshot(path=str(screenshot_dir / f"admin-{view}-{viewport_width}.png"), full_page=True)


def admin_finance_payload():
    def period(key, title, note):
        return {
            "key": key, "title": title, "note": note, "range_label": "01.01.2026 — 28.06.2026",
            "finance": {
                "revenue_text": "$120.00", "ai_cost_text": "$10.00", "manual_profit_text": "$0.00", "expense_text": "$5.00",
                "net_text": "$105.00", "net_positive": True, "ai_share_pct": 8.3, "margin_pct": 87.5,
                "ai_usage": [
                    {"model": "gemini-2.5-flash", "billing_tier": "free", "label": "Bepul", "requests": 12, "tokens": 24000, "cost_text": "$0.000000"},
                    {"model": "o4-mini", "billing_tier": "paid_estimate", "label": "Pullik taxmin", "requests": 3, "tokens": 6000, "cost_text": "$0.016500"},
                ],
                "explain": "Kuzatilgan net = tushum + manual profit - AI estimate - rasxod.",
            },
            "unit": {
                "arpu_text": "$1.00", "arppu_text": "$12.00", "avg_check_text": "$12.00",
                "paying_users": 10, "total_users": 12, "arpu_users": 12, "approved_count": 10,
                "explain": "ARPU va ARPPU izohi.",
            },
            "retention": {
                "new_paying": 8, "renewals": 2, "renewal_share_pct": 20.0,
                "ever_renewed_share_pct": (20.0 if key == "all_time" else None),
                "inactive_paid_share_pct": (15.0 if key == "all_time" else None),
                "churn_rate_pct": None,
                "active_paid_now": 9, "paid_ever": 12, "renewed_ever": 2,
                "explain": "Yangilash va current paid snapshot izohi.",
            },
            "sources_paid": [
                {"source": "v3_paywall", "label": "Course v3 - Paywall", "paying_users": 6, "payments": 7, "revenue_text": "$80.00"}
            ],
            "client_business": {
                "cards": [
                    {"label": "Umumiy tushum", "value": "$120.00", "note": "10 ta approved payment", "tone": "info"},
                    {"label": "Faol obuna", "value": 9, "note": "User access bitta schema", "tone": "good"},
                    {"label": "Client kesimi", "value": "Mini App · Android · Desktop", "note": "alohida payment bazasi yo'q", "tone": "info"},
                ],
                "rows": [
                    {"key": "miniapp", "label": "Mini App / bot", "note": "Telegram Mini App va bot ichidagi canonical checkout", "entries": 14, "entry_users": 9, "paying_users": 6, "payments": 7, "revenue_text": "$80.00"},
                    {"key": "android", "label": "Android", "note": "Native Android -> Telegram subscription handoff", "entries": 3, "entry_users": 2, "paying_users": 1, "payments": 1, "revenue_text": "$10.00"},
                    {"key": "desktop", "label": "Desktop", "note": "Native desktop -> canonical checkout adapter", "entries": 4, "entry_users": 3, "paying_users": 2, "payments": 2, "revenue_text": "$30.00"},
                ],
                "explain": "Mini App, Android va Desktop alohida biznes bazaga yozmaydi.",
            },
            "source_attribution_explain": "Paymentdan oldingi eng yaqin source.",
            "cards": [
                {"label": "Daromad", "value": "$120.00", "note": "10 ta to'lov", "tone": "info"},
                {"label": "AI xarajat", "value": "$10.00", "note": "daromadning 8.3%", "tone": "warn"},
                {"label": "Portfel rasxod", "value": "$5.00", "note": "qo'lda", "tone": "warn"},
                {"label": "Sof foyda", "value": "$105.00", "note": "marja 87.5%", "tone": "good"},
                {"label": "ARPU", "value": "$1.00", "note": "har foydalanuvchi", "tone": "info"},
                {"label": "ARPPU", "value": "$12.00", "note": "har pullik", "tone": "good"},
                {"label": "Pullik foydalanuvchi", "value": 10, "note": "yangi 8 · yangilash 2", "tone": "good"},
                {"label": "Yangilash", "value": "20.0%", "note": "qayta to'lov ulushi", "tone": "good"},
            ],
        }
    return {
        "ok": True, "generated_at": "28.06.2026 11:30", "tz": "Asia/Shanghai",
        "periods": [
            period("weekly", "Haftalik", "Oxirgi 7 kun"),
            period("monthly", "Oylik", "Oxirgi 30 kun"),
            period("all_time", "To'liq", "Butun davr"),
        ],
    }


def open_admin_route(page, route):
    route_titles = {
        "dashboard": "Бош саҳифа",
        "statistics": "Таҳлиллар",
        "users": "Фойдаланувчилар",
        "finance": "Молия",
        "product": "Курс",
        "marketing": "Тарғибот",
        "system": "Тизим",
    }
    sidebar_button = page.locator(f'#sidebarNav [data-admin-route="{route}"]')
    mobile_button = page.locator(f'#tabs [data-admin-route="{route}"]')
    if sidebar_button.is_visible():
        sidebar_button.click()
    elif mobile_button.count():
        mobile_button.click()
    else:
        page.locator('#tabs [data-admin-route="menu"]').click()
        expect(page.locator("#adminNavigator")).to_be_visible()
        page.locator(
            f'#adminNavResults [data-admin-route="{route}"]:not([data-admin-target-sub])'
        ).click()
    expect(page.locator("#adminNavigator")).not_to_be_visible()
    route_title = route_titles[route]
    expect(page.locator("#pageTitle")).to_have_text(route_title)
    main = page.locator("#adminMain")
    expect(main.get_by_role("heading", name=route_title, exact=True)).to_have_count(1)
    expect(main.get_by_text(route_title, exact=True).and_(page.locator(":visible"))).to_have_count(1)
    expect(page.locator(".admin-breadcrumb, .admin-eyebrow")).to_have_count(0)
    if route == "dashboard":
        expect(page.locator("#generatedAt")).to_be_visible()
        expect(page.locator("#generatedAt")).to_have_text("Янгиланди: 28.06.2026 11:30")
    else:
        expect(page.locator("#generatedAt")).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


@pytest.mark.parametrize("viewport_width", [390, 1440])
def test_admin_control_renders_real_api_payload_without_demo_data(page, viewport_width):
    page.set_viewport_size({"width": viewport_width, "height": 844})
    page.add_init_script("""
        window.__adminCopiedReport = null;
        Object.defineProperty(navigator, "clipboard", {
            configurable: true,
            value: {writeText: async (text) => {window.__adminCopiedReport = text;}}
        });
        const originalExecCommand = document.execCommand.bind(document);
        document.execCommand = (command, ...args) => {
            if (command === "copy") {
                window.__adminCopiedReport = document.activeElement.value;
            }
            return originalExecCommand(command, ...args);
        };
    """)
    grant_requests = []
    course_access_requests = []
    app_promo_requests = []
    payment_requests = []
    price_requests = []
    payment_details_requests = []
    qr_requests = []
    help_requests = []
    campaign_requests = []
    search_requests = []
    detail_requests = []
    search_user = {
        **admin_payload()["users"][0],
        "id": 444, "name": "Ali Search", "username": "ali_search",
        "language": "uz", "plan": "1 oy", "method": "Visa/karta",
    }
    management = admin_management_payload()
    runtime_errors = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    page.on(
        "console",
        lambda message: runtime_errors.append(message.text)
        if message.type == "error"
        else None,
    )
    # Admin JS must remain safe in a normal browser where Telegram.WebApp is
    # absent; API routes below are mocked independently of Telegram auth.
    page.unroute(TELEGRAM_SDK_ROUTE)
    page.route(
        TELEGRAM_SDK_ROUTE,
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body="",
        ),
    )

    def grant_access(route):
        grant_requests.append(json.loads(route.request.post_data or "{}"))
        json_response(
            route,
            {
                "ok": True,
                "duration_days": 45,
                "extended": False,
                "status": "active",
                "payment_status": "approved",
                "start_date": "11.07.2026 12:00",
                "end_date": "25.08.2026 12:00",
            },
        )

    def save_course_access(route):
        course_access_requests.append(json.loads(route.request.post_data or "{}"))
        management["course_access"].update({
            "mode": "free_until", "effective_mode": "free_until", "free_active": True,
            "free_until": "2026-07-05T11:35:00+00:00",
        })
        json_response(
            route,
            {
                "ok": True,
                "course_access": {
                    "mode": "free_until",
                    "effective_mode": "free_until",
                    "free_active": True,
                    "free_until": "2026-07-05T11:35:00+00:00",
                    "saved_at": "2026-06-28T11:35:00+00:00",
                    "updated_by_telegram_id": 111,
                },
            },
        )

    def save_app_promo(route):
        app_promo_requests.append(json.loads(route.request.post_data or "{}"))
        json_response(
            route,
            {
                "ok": True,
                "desktop_app_promo": {
                    "enabled": True,
                    "placements": {
                        "home_prompt": True,
                        "lesson_end_promo": True,
                        "ad_promo": True,
                    },
                    "platforms": {
                        "macos": True,
                        "windows": True,
                        "android": True,
                        "ios": False,
                    },
                    "media_type": None,
                    "media_url": None,
                    "media_available": False,
                    "require_learning_progress": False,
                },
            },
        )

    def review_payment(route):
        payment_requests.append(json.loads(route.request.post_data or "{}"))
        assert route.request.headers.get("x-telegram-init-data") == ""
        json_response(route, {"ok": True})

    def save_price(route):
        payload = json.loads(route.request.post_data or "{}")
        price_requests.append(payload)
        price = next(item for item in management["prices"] if item["method"] == payload["method"] and item["plan"] == payload["plan"])
        price["amount"] = payload["amount"]
        price["text"] = f'{price["amount"]} {price["currency"]}'
        json_response(route, {"ok": True, "price": price})

    def save_payment_details(route):
        payload = json.loads(route.request.post_data or "{}")
        payment_details_requests.append(payload)
        key = "payment_details_alif" if payload["bank"] == "alif" else "payment_details"
        management[key] = payload["payment_details"]
        json_response(route, {"ok": True})

    def upload_qr(route):
        assert route.request.headers["content-type"].startswith("multipart/form-data; boundary=")
        body = route.request.post_data_buffer or b""
        for key, value in [("method", "alipay"), ("plan", "1_month"), ("scope", "main")]:
            assert f'name="{key}"\r\n\r\n{value}\r\n'.encode() in body
        assert b'filename="test-qr.png"' in body
        qr_requests.append({"method": "alipay", "plan": "1_month", "scope": "main"})
        management["prices"][1]["qr_set"] = True
        json_response(route, {"ok": True})

    def save_help(route):
        payload = json.loads(route.request.post_data or "{}")
        help_requests.append(payload)
        management["help"]["admin_contact"] = payload["value"]
        json_response(route, {"ok": True})

    def create_campaign(route):
        campaign_requests.append(json.loads(route.request.post_data or "{}"))
        json_response(route, {"ok": True})

    def search_users(route):
        search_requests.append(json.loads(route.request.post_data or "{}"))
        json_response(route, {"ok": True, "users": [search_user]})

    def user_detail(route):
        payload = json.loads(route.request.post_data or "{}")
        detail_requests.append(payload)
        user = (
            {**search_user, "plan": None, "selected_plan_type": "1_month"}
            if payload["telegram_id"] == 444 else admin_payload()["users"][0]
        )
        json_response(route, {"ok": True, "user": user, "payments": []})

    page.route("**/api/admin-miniapp/overview", lambda route: json_response(route, admin_payload()))
    page.route("**/api/admin-miniapp/finance-stats", lambda route: json_response(route, admin_finance_payload()))
    page.route("**/api/admin-miniapp/sub-entry-stats", lambda route: json_response(route, {"ok": True, "rows": []}))
    page.route("**/api/admin-miniapp/public-site-traffic", lambda route: json_response(route, {"ok": True, "rows": []}))
    page.route(
        "**/api/admin-miniapp/management",
        lambda route: json_response(route, management),
    )
    page.route(
        "**/api/admin-miniapp/notifications",
        lambda route: json_response(route, {"ok": True, "items": []}),
    )
    page.route("**/api/admin-miniapp/course-ads", lambda route: json_response(route, {"ok": True, "items": []}))
    page.route("**/api/admin-miniapp/users/give-access", grant_access)
    page.route("**/api/admin-miniapp/course-access/save", save_course_access)
    page.route("**/api/admin-miniapp/desktop-promo/save", save_app_promo)
    page.route("**/api/admin-miniapp/payments/review", review_payment)
    page.route("**/api/admin-miniapp/prices/save", save_price)
    page.route("**/api/admin-miniapp/payment-details/save", save_payment_details)
    page.route("**/api/admin-miniapp/prices/qr-upload", upload_qr)
    page.route("**/api/admin-miniapp/help/save", save_help)
    page.route("**/api/admin-miniapp/campaigns/create", create_campaign)
    page.route("**/api/admin-miniapp/hsk30/stats", lambda route: json_response(route, {"ok": True}))
    page.route("**/api/admin-miniapp/users/search", search_users)
    page.route("**/api/admin-miniapp/users/detail", user_detail)
    page.route(
        "**/api/admin-miniapp/android-stats",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "period": "all_time",
                "android": {
                    "funnel": {
                        "apk_requested": {"users": 9, "events": 12},
                        "apk_sent": {"users": 8, "events": 10},
                        "session_linked": {"users": 5, "events": 5},
                        "first_open": {"users": 4, "events": 4},
                    },
                    "registry": {
                        "installed_devices": 5,
                        "installed_users": 4,
                        "opened_devices": 4,
                        "opened_users": 4,
                        "never_opened_devices": 1,
                        "unlinked_devices": 2,
                        "new_devices_in_period": 5,
                        "new_users_in_period": 4,
                        "period_bounded": False,
                        "online_devices_1d": 2,
                        "online_users_1d": 2,
                        "online_devices_7d": 3,
                        "online_users_7d": 3,
                        "online_devices_30d": 4,
                        "online_users_30d": 4,
                    },
                    "active": {
                        "dau": 2,
                        "dau_devices": 2,
                        "wau": 3,
                        "wau_devices": 3,
                        "mau": 4,
                        "mau_devices": 4,
                        "window_days": 30,
                    },
                    "versions": {
                        "rows": [{"version": "1.6.4", "devices": 3, "users": 3}],
                        "latest": "1.6.4",
                        "outdated_devices_30d": 1,
                        "comparable_devices_30d": 4,
                        "window_days": 30,
                    },
                    "updates": {"installed": {"users": 2, "events": 2}},
                    "rates": {"opened_per_installed": 80.0, "mau_devices_per_installed": 80.0},
                    "notes": {
                        "install_definition": "O'rnatish = akkaunt ulangan qurilma.",
                        "active_definition": "Aktiv = ilova ochilishi.",
                        "not_measured": "Akkaunt ulanmagan o'rnatishlar o'lchanmaydi.",
                    },
                },
            },
        ),
    )

    page.goto(app_url("/admin.html"), wait_until="networkidle")

    expect(page.locator("#app")).to_be_visible()
    expect(page.locator("#pageTitle")).to_contain_text("Бош саҳифа")
    expect(page.locator("body")).not_to_contain_text("UI preview")
    expect(page.locator("body")).not_to_contain_text("Administrator")
    assert page.evaluate("state.overview.modules.some(module => module.key === 'audio')")
    expect(page.locator('[data-module="audio"], [data-admin-module="audio"]')).to_have_count(0)
    page.evaluate("openModule('audio'); openAdminModule('audio')")
    assert page.evaluate("state.adminRoute") == "dashboard"
    expect(page.locator("#modulePanel")).to_be_hidden()
    expect(page.locator("#drawer")).not_to_have_class(re.compile(r"\bopen\b"))
    page.locator("[data-admin-search]").click()
    page.locator("#adminNavSearch").fill("Аудио")
    expect(page.locator("#adminNavResults")).to_contain_text("Мос бўлим топилмади")
    page.locator("[data-admin-close-nav]").click()
    expect(page.locator(".admin-side-bottom")).to_have_count(0)
    expect(page.locator('#pageActions [data-act="reload"]')).to_have_count(0)
    expect(page.locator('[data-act="reload"]')).to_have_count(1)
    expect(page.locator("#summaryGrid")).to_contain_text("Фойдаланувчилар")
    expect(page.locator("#summaryGrid")).to_contain_text("12")
    expect(page.locator("#reportText")).to_contain_text("Реал ҳисобот")
    expect(page.locator("#dataQuality")).to_contain_text("Курс ҳодисаси")
    expect(page.locator("#userList")).to_contain_text("Ali")
    expect(page.locator("#paymentBoard")).to_contain_text("99 TJS")
    expect(page.locator("#financeCards")).to_contain_text("Соф натижа")
    expect(page.locator("#aiUsageBreakdown")).to_contain_text("gemini-2.5-flash · Бепул")
    expect(page.locator("#aiUsageBreakdown")).to_contain_text("24000 Токен")
    expect(page.locator("#aiUsageBreakdown")).to_contain_text("o4-mini · Пуллик тахмин")
    expect(page.locator("#aiUsageBreakdown")).to_contain_text("$0.000000")
    expect(page.locator("#clientBusinessTable")).to_contain_text("Android")
    expect(page.locator("#androidCards")).to_contain_text("Ўрнатилган")
    expect(page.locator("#androidDevices")).to_contain_text("Ҳали очилмаган")
    expect(page.locator("#androidVersions")).to_contain_text("1.6.4")
    expect(page.locator("#clientBusinessTable")).to_contain_text("Компьютер дастури")
    expect(page.locator("#advancedCards")).to_contain_text("1-кунда қайтиш")
    expect(page.locator("#advancedCards")).to_contain_text("7-кунда қайтиш")
    expect(page.locator("#queueList")).to_contain_text("Ҳозир")
    technical_card = page.locator("#advancedCards .stat").last
    technical_value = admin_payload()["statistics_reports"][-1]["advanced"]["cards"][-1]["value"]
    expect(technical_card.locator(".val")).to_have_text(technical_value)
    expect(technical_card.locator(".sub")).to_contain_text(technical_value)
    expect(page.locator("#featureAdoption")).to_contain_text("Дарслар")

    open_admin_route(page, "statistics")
    page.locator('[data-act="copy-report"]').click()
    expect(page.locator("#toast")).to_contain_text("Ҳисобот нусхаланди")
    assert page.evaluate("window.__adminCopiedReport") == page.locator("#reportText").inner_text()
    assert page.evaluate("state.overview.report_text") == admin_payload()["report_text"]
    page.locator('#adminSubnav [data-admin-sub="platform"]').click()
    expect(page.locator("#androidCards")).to_be_visible()
    expect(page.locator("#advancedCards")).to_be_hidden()
    page.locator('#adminSubnav [data-admin-sub="funnel"]').click()
    expect(page.locator("#advancedCards")).to_be_visible()
    expect(page.locator("#androidCards")).to_be_hidden()
    page.locator('#adminSubnav [data-admin-sub="ai"]').click()
    expect(page.locator("#financeCards")).to_be_visible()
    open_admin_route(page, "users")
    expect(page.locator("#userList")).to_be_visible()
    cards = page.locator("#userList .ucard")
    expect(cards).to_have_count(3)
    expect(cards.nth(0).locator(".uname")).to_have_text("Ali")
    expect(cards.nth(0)).to_have_attribute("data-user", "111")
    expect(cards.nth(0).locator(".usub")).to_contain_text("Ўзбекча")
    expect(cards.nth(0).locator(".tags .tag").filter(has_text=re.compile(r"^1 ой$"))).to_have_count(1)
    assert page.evaluate("state.overview.users[0].language") == "O'zbekcha"
    assert page.evaluate("state.overview.users[0].plan") == "1 oy"
    expect(cards.nth(0)).to_contain_text("2/5")
    expect(cards.nth(1)).to_contain_text("Madina")
    expect(cards.nth(1)).to_contain_text("Тўлов текширувда")
    expect(cards.nth(2)).to_contain_text("Муддати тугаган")
    expect(cards.nth(2).locator(".tags .tag").filter(has_text=re.compile(r"^3 ой$"))).to_have_count(1)
    assert page.evaluate("state.overview.users[2].plan") == "3_months"
    expired_access_tag = cards.nth(2).locator(".tag").filter(has_text="20.06.2026 12:00")
    expect(expired_access_tag).to_have_text("обуна тугаган 20.06.2026 12:00")
    expect(expired_access_tag).not_to_have_class(re.compile(r"\bgreen\b"))
    assert cards.first.evaluate("el => parseFloat(getComputedStyle(el).borderRadius)") > 0
    first_box, second_box = cards.nth(0).bounding_box(), cards.nth(1).bounding_box()
    if viewport_width == 1440:
        assert abs(first_box["y"] - second_box["y"]) < 2
        assert second_box["x"] >= first_box["x"] + first_box["width"]
    else:
        assert abs(first_box["x"] - second_box["x"]) < 2
        assert second_box["y"] >= first_box["y"] + first_box["height"]
    page.locator('#userFilters [data-seg="pending"]').click()
    expect(cards).to_have_count(1)
    expect(cards.first).to_contain_text("Madina")
    page.locator('#userFilters [data-seg="all"]').click()
    expect(cards).to_have_count(3)
    capture_admin_evidence(page, "users", viewport_width)
    with page.expect_request("**/api/admin-miniapp/users/search"):
        page.locator("#search").fill("Ali Search")
    expect(cards).to_have_count(1)
    search_card = page.locator('#userList [data-user="444"]')
    expect(search_card.locator(".uname")).to_have_text("Ali Search")
    expect(search_card.locator(".usub")).to_contain_text("Ўзбекча")
    expect(search_card.locator(".tags .tag").filter(has_text=re.compile(r"^1 ой$"))).to_have_count(1)
    expect(search_card.locator(".tags .tag").filter(has_text=re.compile(r"^Visa/карта$"))).to_have_count(1)
    assert search_requests == [{"query": "Ali Search", "segment": "", "limit": 1000}]
    assert page.evaluate("state.remoteUsers[0].language") == "uz"
    assert page.evaluate("state.remoteUsers[0].plan") == "1 oy"
    assert page.evaluate("state.remoteUsers[0].method") == "Visa/karta"
    with page.expect_response("**/api/admin-miniapp/users/detail") as search_detail_response:
        search_card.click()
    expect(page.locator("#drawerTitle")).to_have_text("Ali Search")
    expect(page.locator("#drawerBody .kv b").filter(has_text=re.compile(r"^Ўзбекча$"))).to_have_count(1)
    expect(page.locator("#drawerBody .kv b").filter(has_text=re.compile(r"^1 ой$"))).to_have_count(1)
    expect(page.locator("#drawerBody .kv b").filter(has_text=re.compile(r"^Visa/карта$"))).to_have_count(1)
    raw_detail_user = search_detail_response.value.json()["user"]
    assert raw_detail_user["plan"] is None
    assert raw_detail_user["selected_plan_type"] == "1_month"
    assert detail_requests[-1] == {"telegram_id": 444}
    assert page.evaluate("state.remoteUsers[0].language") == "uz"
    assert page.evaluate("state.remoteUsers[0].method") == "Visa/karta"
    page.locator("#drawer [data-act='close-drawer']").click()
    page.locator('[data-act="clear-search"]').click()
    expect(page.locator("#search")).to_have_value("")
    expect(cards).to_have_count(3)
    cards.first.click()
    expect(page.locator("#drawer")).to_be_visible()
    expect(page.locator("#drawer")).not_to_have_class(re.compile(r"\binline\b"))
    expect(page.locator("#drawerTitle")).to_have_text("Ali")
    expect(page.locator("#scrim")).to_have_class(re.compile(r"\bopen\b"))
    expect(page.locator("#qaDays")).to_be_visible()
    expect(page.locator("#modulePanel")).to_be_hidden()
    discount_button = page.locator('#drawer [data-module="discount"][data-uback="111"]')
    page.locator("#drawer details").filter(
        has=page.locator('[data-module="discount"][data-uback="111"]')
    ).locator("summary").click()
    expect(discount_button).to_be_visible()
    discount_button.click()
    expect(page.locator("#cmTarget")).to_have_value("111")
    expect(page.locator("#drawerSub")).to_contain_text("Ali · 111")
    expect(page.locator("#drawerBack")).to_be_visible()
    expect(page.locator("#drawer")).not_to_have_class(re.compile(r"\binline\b"))
    page.evaluate("reloadAll()")
    expect(page.locator("#cmTarget")).to_have_value("111")
    expect(page.locator("#cm_status, #cm_language, #cmNotifySegment")).to_have_count(0)
    page.locator("#cmTitle").fill("TEST personal discount")
    page.locator("#cmText").fill("TEST Ali only")
    page.locator("#cmNotify").uncheck()
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator('[data-cmcreate="discount"]').click()
    expect(page.locator("#toast")).to_contain_text("Кампания яратилди")
    assert campaign_requests == [{
        "kind": "discount", "title": "TEST personal discount", "text": "TEST Ali only",
        "hours": "24", "percent": "20", "target_telegram_id": "111", "notify_enabled": False,
    }]
    expect(page.locator("#cmTarget")).to_have_value("111")
    expect(page.locator("#cm_status, #cmNotifySegment")).to_have_count(0)
    page.locator("#drawerBack").click()
    expect(page.locator("#drawerTitle")).to_have_text("Ali")
    expect(page.locator("#qaDays")).to_be_visible()
    page.locator("#drawer [data-act='close-drawer']").click()
    page.keyboard.press("/")
    expect(page.locator("#adminNavigator")).to_be_visible()
    expect(page.locator("#adminNavSearch")).to_be_focused()
    page.locator("#adminNavSearch").fill("Обунани бериш")
    page.locator('#adminNavResults [data-admin-module="give_access"]').click()
    expect(page.locator("#adminNavigator")).not_to_be_visible()
    expect(page.locator("#gaDays")).to_be_visible()
    page.locator('[data-duration-target="gaDays"][data-duration-days="90"]').click()
    expect(page.locator("#gaDays")).to_have_value("90")

    page.locator("#gaId").fill("111")
    page.locator("#gaDays").fill("0")
    page.locator("[data-gasave]").click()
    expect(page.locator("#toast")).to_contain_text("1–36500")
    assert grant_requests == []

    confirmation_messages = []

    def dismiss_grant(dialog):
        confirmation_messages.append(dialog.message)
        dialog.dismiss()

    page.once("dialog", dismiss_grant)
    page.evaluate("""async () => await grantAccess(111, 45, {
        name: "Ali", currentEnd: "01.07.2026 12:00"
    })""")
    assert len(confirmation_messages) == 1
    assert "\nҲозирги тугаш санаси: 01.07.2026 12:00\n" in confirmation_messages[0]
    assert len(confirmation_messages[0].splitlines()) == 3
    assert "\\н" not in confirmation_messages[0]
    assert grant_requests == []

    page.locator("#gaDays").fill("45")
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("[data-gasave]").click()
    expect(page.locator("#toast")).to_contain_text("25.08.2026 12:00")
    assert grant_requests == [{"telegram_id": 111, "duration_days": 45}]

    page.locator("#drawer [data-act='close-drawer']").click()
    open_admin_route(page, "product")
    expect_admin_inline_module(page, "hsk30")
    expect(page.locator("#hsk30Enabled")).to_be_checked()
    expect(page.locator("#hsk30Price")).to_have_value("10")
    capture_admin_evidence(page, "hsk30", viewport_width)
    if viewport_width == 1440 and os.getenv("ADMIN_E2E_SCREENSHOTS") == "1":
        page.locator("#hsk30Enabled").scroll_into_view_if_needed()
        capture_admin_evidence(page, "hsk30-form", viewport_width)
        page.locator("#adminSubnav").scroll_into_view_if_needed()
    expect(page.locator("#adminSubnav")).not_to_contain_text("Материаллар ва тестлар")
    page.locator('#adminSubnav [data-admin-sub="tools"]').click()
    expect_admin_inline_module(page, "course_sales_experiment")
    expect(page.locator("#drawerTitle")).to_contain_text("HSK сотув тажрибаси")
    expect(page.locator("#salesExperimentMode")).to_have_value("off")
    expect(page.locator("#auLevel, #auLesson, [data-aulist]")).to_have_count(0)
    capture_admin_evidence(page, "course-tools", viewport_width)
    page.locator('#adminSubnav [data-admin-sub="access"]').click()
    expect(page.locator("#modulePanel")).to_be_hidden()
    expect(page.locator("#hsk30Enabled:visible")).to_have_count(0)
    page.locator('[data-module="course_access"]').click()
    expect_admin_inline_module(page, "course_access")
    expect(page.locator("#courseAccessMode")).to_have_value("subscription")
    expect(page.locator('#courseAccessMode option[value="ads"]')).to_have_count(0)
    page.locator("#courseAccessMode").select_option("free_until")
    page.locator("#courseAccessDays").fill("7")
    page.locator("[data-casave]").click()
    expect(page.locator("#toast")).to_contain_text("Курс кириш ҳуқуқи сақланди")
    assert course_access_requests == [{"mode": "free_until", "duration_days": 7}]
    expect_admin_inline_module(page, "course_access")
    expect(page.locator("#courseAccessMode")).to_have_value("free_until")

    page.locator("#drawer [data-act='close-drawer']").click()
    open_admin_route(page, "marketing")
    page.locator('#adminSubnav [data-admin-sub="creatives"]').click()
    expect(page.locator("#adHub")).to_be_visible()
    page.locator('[data-adhub="ilova"]').click()
    expect(page.locator("#apDailyLimit")).to_have_count(0)
    expect(page.locator('[data-ap-platform="android"]')).to_be_visible()
    page.locator('[data-ap-placement="home_prompt"]').click()
    expect(page.locator('[data-app-promo-media-upload]')).to_be_visible()
    page.locator("[data-app-promo-save]").click()
    expect(page.locator("#toast")).to_contain_text("Илова рекламаси сақланди")
    assert "daily_limit" not in app_promo_requests[-1]
    assert app_promo_requests[-1]["placements"]["home_prompt"] is False
    assert app_promo_requests[-1]["platforms"]["macos"] is True
    assert app_promo_requests[-1]["platforms"]["windows"] is True
    assert app_promo_requests[-1]["platforms"]["android"] is True
    assert app_promo_requests[-1]["platforms"]["ios"] is False

    open_admin_route(page, "finance")
    expect(page.locator("#paymentBoard")).to_be_visible()
    page.locator('[data-pay="1"][data-pact="approve"]').click()
    expect(page.locator("#toast")).to_contain_text("Тўлов тасдиқланди")
    page.once("dialog", lambda dialog: dialog.accept("Receipt does not match"))
    page.locator('[data-pay="1"][data-pact="reject"]').click()
    expect(page.locator("#toast")).to_contain_text("Тўлов рад этилди")
    assert payment_requests == [
        {"payment_id": 1, "action": "approve", "reason": ""},
        {"payment_id": 1, "action": "reject", "reason": "Receipt does not match"},
    ]

    page.locator('#adminSubnav [data-admin-sub="prices"]').click()
    expect_admin_inline_module(page, "prices")
    price_row = page.locator('#drawer [data-prow][data-method="alipay"][data-plan="1_month"]')
    expect(price_row.locator("h3")).to_have_text("Alipay · 1 ой")
    assert page.evaluate("state.management.prices.find(p => p.method === 'alipay').plan") == "1_month"
    assert page.evaluate("state.management.prices.find(p => p.method === 'alipay').plan_label") == "1 oy"
    expect(page.locator("#drawer [data-pamount]")).to_have_count(3)
    expect(page.locator("#drawer [data-psave]")).to_have_count(3)
    expect(page.locator("#drawer #payDetails, #drawer #payDetailsAlif, #drawer [data-qrbtn], #drawer [data-qrfile]")).to_have_count(0)
    price_row.locator("[data-pamount]").fill("123")
    price_row.locator("[data-psave]").click()
    expect(page.locator("#toast")).to_contain_text("Нарх сақланди")
    expect(price_row.locator("[data-psave]")).to_be_enabled()
    assert price_requests == [{"method": "alipay", "plan": "1_month", "amount": 123}]
    expect_admin_inline_module(page, "prices")
    expect(price_row.locator("[data-pamount]")).to_have_value("123")
    capture_admin_evidence(page, "tariffs", viewport_width)

    page.locator('#adminSubnav [data-admin-sub="methods"]').click()
    expect_admin_inline_module(page, "prices")
    expect(page.locator("#drawerTitle")).to_have_text("Тўлов реквизитлари")
    expect(page.locator("#drawer [data-pamount], #drawer [data-psave]")).to_have_count(0)
    expect(page.locator("#payDetails")).to_have_value("TEST DC instructions")
    expect(page.locator("#payDetailsAlif")).to_have_value("TEST Alif instructions")
    expect(page.locator("#drawer [data-qrfile]")).to_have_count(2)
    expect(price_row.locator("h3")).to_have_text("Alipay · 1 ой")
    expect(price_row.locator("[data-qrbtn][data-scope='main']")).to_be_visible()
    expect(price_row).to_contain_text("123 ¥")
    capture_admin_evidence(page, "requisites", viewport_width)
    dc_instructions = "TEST DC\nRecipient Ali — keep exact text"
    alif_instructions = "TEST Alif\nКириллча матн + ASCII reference N1"
    page.locator("#payDetails").fill(dc_instructions)
    page.locator('#drawer [data-pdsave]:not([data-bank])').click()
    expect(page.locator("#toast")).to_contain_text("Реквизит сақланди")
    expect(page.locator('#drawer [data-pdsave]:not([data-bank])')).to_be_enabled()
    expect(page.locator("#payDetails")).to_have_value(dc_instructions)
    page.locator("#payDetailsAlif").fill(alif_instructions)
    page.locator('#drawer [data-pdsave][data-bank="alif"]').click()
    expect(page.locator('#drawer [data-pdsave][data-bank="alif"]')).to_be_enabled()
    expect(page.locator("#payDetailsAlif")).to_have_value(alif_instructions)
    assert payment_details_requests == [
        {"payment_details": dc_instructions, "bank": ""},
        {"payment_details": alif_instructions, "bank": "alif"},
    ]
    price_row.locator("[data-qrfile]").set_input_files({
        "name": "test-qr.png", "mimeType": "image/png",
        "buffer": base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/lAAAAABJRU5ErkJggg=="),
    })
    expect(page.locator("#toast")).to_contain_text("QR сақланди")
    assert qr_requests == [{"method": "alipay", "plan": "1_month", "scope": "main"}]
    expect_admin_inline_module(page, "prices")
    expect(page.locator("#drawer [data-psave]")).to_have_count(0)
    page.locator('#adminSubnav [data-admin-sub="prices"]').click()
    expect(price_row.locator("[data-pamount]")).to_have_value("123")
    expect(page.locator("#drawer [data-qrfile], #drawer #payDetails")).to_have_count(0)
    page.locator('#adminSubnav [data-admin-sub="methods"]').click()
    expect(page.locator("#payDetails")).to_have_value(dc_instructions)
    expect(page.locator("#payDetailsAlif")).to_have_value(alif_instructions)

    open_admin_route(page, "system")
    expect(page.locator("#aiModelBox")).to_be_visible()
    expect(page.locator("#adHub")).to_be_hidden()
    expect(page.locator("#modulePanel")).to_be_hidden()
    page.locator('#adminSubnav [data-admin-sub="help"]').click()
    expect_admin_inline_module(page, "help")
    expect(page.locator("#adminContact")).to_have_value("@test_support")
    expect(page.locator('#drawer [data-hrow][data-lang="uz"] h3')).to_contain_text("Ўзбекча")
    assert page.evaluate("state.management.help.links[0].lang") == "uz"
    capture_admin_evidence(page, "help", viewport_width)
    page.locator("#adminContact").fill("@new_test_support")
    page.locator("[data-hcontact]").click()
    expect(page.locator("[data-hcontact]")).to_be_enabled()
    expect(page.locator("#adminContact")).to_have_value("@new_test_support")
    assert help_requests == [{"target": "admin_contact", "value": "@new_test_support"}]
    expect_admin_inline_module(page, "help")
    page.locator('#adminSubnav [data-admin-sub="models"]').click()
    expect(page.locator("#modulePanel")).to_be_hidden()
    expect(page.locator("#adminContact:visible")).to_have_count(0)
    open_admin_route(page, "dashboard")
    expect(page.locator("#summaryGrid")).to_be_visible()
    expect(page.locator("#summaryGrid")).to_contain_text("12")
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    assert runtime_errors == []
    if os.getenv("ADMIN_E2E_SCREENSHOTS") == "1":
        expect(page.locator("#toast")).not_to_be_visible()
        screenshot_dir = APP_ROOT / "output/playwright"
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(screenshot_dir / f"admin-v2-{viewport_width}.png"), full_page=True)


@pytest.mark.parametrize(
    ("status", "error", "title", "expired_session"),
    [
        (401, "invalid_telegram_init_data", "Кириш рад этилди", False),
        (403, "admin_only", "Админ рухсати йўқ", True),
    ],
)
def test_admin_auth_failure_hides_controls_and_cached_data(
    page, status, error, title, expired_session
):
    denied = not expired_session
    requests = []
    hold_management = False
    pending_management = []
    mock_telegram_ready(page, "query_id=admin-ui-smoke")

    def admin_api(route):
        path = urlparse(route.request.url).path
        requests.append(path)
        assert route.request.headers.get("x-telegram-init-data") == "query_id=admin-ui-smoke"
        if denied:
            json_response(route, {"ok": False, "error": error}, status=status)
        elif path.endswith("/overview"):
            json_response(route, admin_payload())
        elif path.endswith("/finance-stats"):
            json_response(route, admin_finance_payload())
        elif path.endswith("/management") and hold_management:
            pending_management.append(route)
        else:
            json_response(route, {"ok": True, "items": [], "rows": []})

    page.route("**/api/admin-miniapp/**", admin_api)
    page.goto(app_url("/admin.html"), wait_until="networkidle")
    if expired_session:
        expect(page.locator("#app")).to_be_visible()
        expect(page.locator("#summaryGrid")).to_contain_text("12")
        page.keyboard.press("/")
        expect(page.locator("#adminNavigator")).to_be_visible()
        hold_management = True
        with page.expect_request("**/api/admin-miniapp/management"):
            page.evaluate("() => {state.management = null; navigateAdmin('system', 'help');}")
        expect_admin_inline_module(page, "help")
        denied = True
        requests.clear()
        page.evaluate("loadData()")

    expect(page.locator("#loading")).to_be_visible()
    expect(page.locator("#loading")).to_contain_text(title)
    expect(page.locator("#app")).to_be_hidden()
    expect(page.locator("#adminNavigator")).not_to_be_visible()
    expect(page.locator("#drawer")).not_to_be_visible()
    expect(page.locator("#adRulesModal")).not_to_be_visible()
    expect(page.locator('[data-pay="1"]:visible')).to_have_count(0)
    if expired_session:
        assert len(pending_management) == 1
        json_response(pending_management[0], admin_management_payload())
        page.wait_for_function("state.management !== null")
        expect(page.locator("#app")).to_be_hidden()
        expect(page.locator("#drawer")).not_to_be_visible()
        expect(page.locator("#modulePanel")).to_be_hidden()
        expect(page.locator("#adminContact:visible")).to_have_count(0)
    assert not any(path.endswith("/payments/review") for path in requests)
    assert not any(path.endswith("/save") for path in requests)


@pytest.mark.parametrize("viewport_width", [390, 1440])
def test_admin_navigation_ignores_delayed_module_and_user_responses(page, viewport_width):
    page.set_viewport_size({"width": viewport_width, "height": 844})
    hold_management = False
    hold_details = False
    pending_management = []
    pending_details = []
    runtime_errors = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))

    def admin_api(route):
        path = urlparse(route.request.url).path
        if path.endswith("/overview"):
            json_response(route, admin_payload())
        elif path.endswith("/finance-stats"):
            json_response(route, admin_finance_payload())
        elif path.endswith("/management"):
            if hold_management:
                pending_management.append(route)
            else:
                json_response(route, admin_management_payload())
        elif path.endswith("/users/detail") and hold_details:
            pending_details.append(route)
        else:
            json_response(route, {"ok": True, "items": [], "rows": []})

    page.route("**/api/admin-miniapp/**", admin_api)
    page.goto(app_url("/admin.html"), wait_until="networkidle")
    page.wait_for_function("state.management !== null")
    hold_management = True
    page.evaluate("state.management = null")
    open_admin_route(page, "system")
    with page.expect_request("**/api/admin-miniapp/management"):
        page.locator('#adminSubnav [data-admin-sub="help"]').click()
    expect_admin_inline_module(page, "help")
    open_admin_route(page, "users")
    assert len(pending_management) == 1
    json_response(pending_management[0], admin_management_payload())
    page.wait_for_function("state.management !== null")
    expect(page.locator("#modulePanel")).to_be_hidden()
    expect(page.locator("#drawer")).not_to_be_visible()
    expect(page.locator("#adminContact:visible")).to_have_count(0)
    expect(page.locator("#userList")).to_be_visible()

    # Prices and requisites reuse one backend module key. An old prices reply
    # must not replace the selected requisites screen when requests complete out of order.
    page.evaluate("state.management = null")
    open_admin_route(page, "finance")
    with page.expect_request("**/api/admin-miniapp/management"):
        page.locator('#adminSubnav [data-admin-sub="prices"]').click()
    expect_admin_inline_module(page, "prices")
    with page.expect_request("**/api/admin-miniapp/management"):
        page.locator('#adminSubnav [data-admin-sub="methods"]').click()
    assert len(pending_management) == 3
    json_response(pending_management[2], admin_management_payload())
    expect(page.locator("#payDetails")).to_have_value("TEST DC instructions")
    with page.expect_response("**/api/admin-miniapp/management") as stale_response:
        json_response(pending_management[1], admin_management_payload())
    stale_response.value.finished()
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    expect_admin_inline_module(page, "prices")
    expect(page.locator("#drawerTitle")).to_have_text("Тўлов реквизитлари")
    expect(page.locator("#drawer [data-pamount], #drawer [data-psave]")).to_have_count(0)
    expect(page.locator("#payDetails")).to_have_value("TEST DC instructions")
    expect(page.locator('#adminSubnav [data-admin-sub="methods"]')).to_have_attribute("aria-current", "page")

    # A user detail request uses the same drawer DOM; its late reply must not
    # overwrite a newer inline route or bring its scrim back.
    hold_management = False
    hold_details = True
    open_admin_route(page, "users")
    with page.expect_request("**/api/admin-miniapp/users/detail"):
        page.locator('#userList [data-user="111"]').click()
    expect(page.locator("#drawer")).to_be_visible()
    expect(page.locator("#drawer")).not_to_have_class(re.compile(r"\binline\b"))
    expect(page.locator("#scrim")).to_have_class(re.compile(r"\bopen\b"))
    page.locator("#drawer [data-act='close-drawer']").click()
    expect(page.locator("#drawer")).not_to_be_visible()
    open_admin_route(page, "finance")
    expect_admin_inline_module(page, "prices")
    expect(page.locator("#payDetails")).to_have_value("TEST DC instructions")
    assert len(pending_details) == 1
    with page.expect_response("**/api/admin-miniapp/users/detail") as detail_response:
        json_response(pending_details[0], {"ok": True, "user": admin_payload()["users"][0], "payments": []})
    detail_response.value.finished()
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    expect_admin_inline_module(page, "prices")
    expect(page.locator("#drawerTitle")).to_have_text("Тўлов реквизитлари")
    expect(page.locator("#drawer #qaDays, #drawer [data-uaccess]")).to_have_count(0)
    expect(page.locator("#payDetails")).to_have_value("TEST DC instructions")
    assert runtime_errors == []


def test_subscription_page_smoke(page):
    page.route("**/api/subscription-miniapp/**", lambda route: route.abort())

    page.goto(app_url("/subscription.html?lang=uz&mode=subscription"), wait_until="networkidle")

    expect(page.locator("#title")).to_have_text("HSK AI Pro")
    expect(page.locator("#kicker")).to_be_hidden()
    expect(page.locator("#langTabs")).to_have_count(0)
    expect(page.locator("#trialOffer")).to_have_count(0)
    expect(page.locator(".tv")).to_have_count(0)
    expect(page.locator("#helpBtn svg")).to_be_visible()

    # 1-qadam — karta regioni; tanlanmaguncha davom etib bo'lmaydi.
    regions = page.locator("#countries .choice")
    expect(regions).to_have_count(5)
    expect(regions.first).to_contain_text("🇹🇯")
    expect(regions.first).to_contain_text("Tojikiston kartasi")
    expect(page.locator("[data-region=uz]")).to_contain_text("🇺🇿")
    expect(page.locator("[data-region=ru]")).to_contain_text("🇷🇺")
    expect(page.locator("[data-region=cn]")).to_contain_text("🇨🇳")
    expect(page.locator("[data-region=other]")).to_contain_text("🌐")
    expect(page.locator("#nextBtn")).to_be_disabled()

    # Rossiya: tarif RUB da, to'lov turi so'ralmaydi, rekvizit — Alif.
    page.locator("[data-region=ru]").click()
    page.locator("#nextBtn").click()
    expect(page.locator("#plans .plan").first).to_contain_text("1 oy")
    expect(page.locator("#plans .plan").first).to_contain_text("RUB")
    # Tarif ostidagi umumiy ta'rif matni olib tashlangan.
    expect(page.locator("#valueText")).to_be_hidden()
    expect(page.locator("#nextBtn")).to_contain_text("To'lovga davom etish")
    page.locator("#nextBtn").click()
    expect(page.locator("#amountCurrency")).to_have_text("RUB")
    # To'lov ekranida sarlavha, umumiy matn va «Usul» qatori yo'q.
    expect(page.locator("#payTitle")).to_have_count(0)
    expect(page.locator("#payText")).to_be_hidden()
    expect(page.locator("#summaryRows")).not_to_contain_text("Rossiya kartasi")
    expect(page.locator("#summaryRows")).to_contain_text("Alif")
    expect(page.locator("#paymentBox")).to_contain_text("Alif")
    # Boshqa davlat kartasi yo'riqnomasi uzun — yig'iq turadi.
    expect(page.locator("#paymentBox .detail-hint-more")).to_be_visible()

    # Tojikiston: to'lov turi — Dushanbe City yoki Alif.
    page.locator("#backBtn").click()
    page.locator("#backBtn").click()
    page.locator("[data-region=tj]").click()
    page.locator("#nextBtn").click()
    expect(page.locator("#plans .plan").first).to_contain_text("TJS")
    page.locator("#nextBtn").click()
    expect(page.locator("[data-bank=dc_city]")).to_contain_text("Dushanbe City")
    expect(page.locator("[data-bank=alif]")).to_contain_text("Alif")
    page.locator("[data-bank=alif]").click()
    page.locator("#nextBtn").click()
    expect(page.locator("#summaryRows")).to_contain_text("Alif")
    expect(page.locator("#paymentBox")).to_contain_text("Alif")
    # DC City / Alif yo'riqnomasi qisqa — doim to'liq, «Ko'proq» siz.
    expect(page.locator("#paymentBox .detail-hint")).to_contain_text("«На карту»")
    expect(page.locator("#paymentBox .detail-hint")).to_contain_text("to'lov qiling")
    expect(page.locator("#paymentBox .detail-hint-more")).to_have_count(0)

    # Xitoy: narx ¥ da, to'lov turi — Alipay yoki WeChat Pay.
    page.locator("#backBtn").click()
    page.locator("#backBtn").click()
    page.locator("#backBtn").click()
    page.locator("[data-region=cn]").click()
    page.locator("#nextBtn").click()
    expect(page.locator("#plans .plan").first).to_contain_text("¥")
    page.locator("#nextBtn").click()
    expect(page.locator("[data-method=alipay]")).to_contain_text("Alipay")
    page.locator("[data-method=wechat]").click()
    expect(page.locator("#nextBtn")).to_contain_text("WeChat Pay bilan to'lash")


def test_hsk30_pending_payment_stays_on_admin_status_screen(page):
    mock_telegram_ready(page)
    page.route(
        "**/api/subscription-miniapp/overview",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "language": "uz",
                "mode": "hsk30_unlock",
                "pending_payment": {
                    "id": 42,
                    "plan_type": "hsk30_unlock",
                    "provisional_access": False,
                },
                "prices": {},
                "card_prices": {},
                "card_countries": ["tj", "uz", "ru", "other"],
            },
        ),
    )
    status_requests = []

    def pending_status(route):
        status_requests.append(json.loads(route.request.post_data or "{}"))
        json_response(
            route,
            {
                "ok": True,
                "payment_id": 42,
                "status": "pending",
                "plan_type": "hsk30_unlock",
            },
        )

    page.route("**/api/subscription-miniapp/payment-status", pending_status)
    page.goto(
        app_url("/subscription.html?lang=uz&mode=hsk30_unlock"),
        wait_until="domcontentloaded",
    )

    expect(page.locator("#doneTitle")).to_have_text("So'rovingiz tekshiruvda")
    expect(page.locator("#botReturnBtn")).to_have_text("To'lov holatini yangilash")
    with page.expect_response("**/api/subscription-miniapp/payment-status") as refreshed:
        page.locator("#botReturnBtn").click()
    assert refreshed.value.json()["status"] == "pending"

    pending_copy = json.loads(
        (APP_ROOT / "localization/ui/uz/course.json").read_text(encoding="utf-8")
    )["messages"]["subscriptionPage.pendingText"]
    expect(page.locator("#doneText")).to_have_text(pending_copy)
    expect(page.locator("#botReturnBtn")).to_have_text("To'lov holatini yangilash")
    assert status_requests == [{"payment_id": 42}]
    assert page.url.endswith("/subscription.html?lang=uz&mode=hsk30_unlock")


def test_subscription_remembers_the_region_until_the_user_changes_it(page):
    # A real checkout account rather than an unbound browser preview.
    mock_telegram_ready(page)
    page.route(
        TELEGRAM_SDK_ROUTE,
        lambda route: route.fulfill(
            status=200, content_type="application/javascript",
            body="window.Telegram={WebApp:{initData:'query_id=smoke',initDataUnsafe:{user:{id:42}},ready(){},expand(){}}};",
        ),
    )
    overview = {
        "ok": True, "language": "uz", "mode": "subscription",
        "pending_payment": None,
        "prices": {"visa": {"1_month": {"base_amount": 89, "final_amount": 89, "currency": "TJS"}}},
        "card_prices": {"ru": {"1_month": {"base_amount": "683.52", "final_amount": "683.52", "currency": "RUB"}}},
    }
    page.route("**/api/subscription-miniapp/overview", lambda route: json_response(route, overview))
    page.goto(app_url("/subscription.html?lang=uz&mode=subscription"), wait_until="networkidle")
    page.locator("#planRegion").select_option("ru")
    page.reload(wait_until="networkidle")
    expect(page.locator('[data-screen="plans"]')).to_be_visible()
    expect(page.locator("#planRegion")).to_have_value("ru")
    expect(page.locator("#plans .plan").first).to_contain_text("RUB")
    page.locator("#planRegion").select_option("tj")
    page.reload(wait_until="networkidle")
    expect(page.locator("#planRegion")).to_have_value("tj")
    expect(page.locator("#plans .plan").first).to_contain_text("TJS")



def test_regular_subscription_shows_the_users_admin_discount(page):
    mock_telegram_ready(page)
    discounted = {
        "base_amount": 89,
        "final_amount": 62,
        "currency": "TJS",
        "discount_applied": True,
        "discount_percent": 30,
        "discount_source": "admin_campaign",
    }
    overview = {
        "ok": True,
        "language": "uz",
        "mode": "subscription",
        "pending_payment": None,
        "discount": {
            "referral_20_available": False,
            "referral_count": 0,
            "referral_required": 3,
            "discount_used": False,
            "offer_started": False,
            "referral_link": "",
        },
        "offer": {
            "type": "admin_discount",
            "available": True,
            "percent": 30,
            "title": "Kuzgi chegirma",
            "title_uz": "",
            "reason": "Faqat 3 kun",
            "reason_uz": "",
        },
        "payment_details": "",
        "prices": {"visa": {"1_month": discounted}},
        "card_prices": {},
    }
    page.route("**/api/subscription-miniapp/overview", lambda route: json_response(route, overview))
    page.route("**/api/subscription-miniapp/event", lambda route: json_response(route, {"ok": True}))
    page.goto(app_url("/subscription.html?mode=subscription"), wait_until="networkidle")

    expect(page.locator('#planRegion')).to_be_visible()
    page.locator("#planRegion").select_option("tj")
    # Oddiy «Obuna» sahifasi: narx chegirma bilan, eski narx chizilgan.
    expect(page.locator("#plans .plan").first).to_contain_text("62")
    expect(page.locator("#plans .plan .old-price").first).to_contain_text("89")
    # Referal bloki o'rniga admin chegirmasi.
    expect(page.locator("#discountBadge")).to_have_text("30%")
    expect(page.locator("#discountTitle")).to_have_text("Kuzgi chegirma")
    expect(page.locator("#discountText")).to_have_text("Faqat 3 kun")
    expect(page.locator("#discountBtn")).to_be_hidden()


def test_expired_discount_link_opens_regular_prices(page):
    mock_telegram_ready(page)
    overview = {
        "ok": True,
        "language": "uz",
        "mode": "subscription",
        "offer_expired": True,
        "pending_payment": None,
        "offer": None,
        "discount": None,
        "payment_details": "",
        "prices": {
            "visa": {
                "1_month": {
                    "base_amount": 89,
                    "final_amount": 89,
                    "currency": "TJS",
                    "discount_applied": False,
                    "discount_percent": 0,
                }
            }
        },
        "card_prices": {},
    }
    page.route("**/api/subscription-miniapp/overview", lambda route: json_response(route, overview))
    page.route("**/api/subscription-miniapp/event", lambda route: json_response(route, {"ok": True}))
    # Chatdagi eski chegirma tugmasi — muddat tugagan.
    page.goto(app_url("/subscription.html?mode=admin_discount&campaign_id=7"), wait_until="networkidle")

    expect(page.locator("#status")).to_have_text("Bu taklif tugagan yoki sizga mos emas.")
    expect(page.locator("#title")).to_have_text("HSK AI Pro")
    page.locator("[data-region=tj]").click()
    page.locator("#nextBtn").click()
    expect(page.locator("#plans .plan").first).to_contain_text("89")


def test_subscription_checkout_tracks_one_attempt_through_real_stages(page):
    mock_telegram_ready(page)
    requests = []
    overview = {
        "ok": True,
        "language": "uz",
        "mode": "subscription",
        "pending_payment": None,
        "offer": None,
        "discount": None,
        "payment_details": "CARD: 0000 0000 0000 0000",
        "card_prices": {
            "ru": {"1_month": {"final_amount": "683.52", "base_amount": "683.52", "currency": "RUB"}},
        },
        "prices": {
            "visa": {
                "1_month": {
                    "base_amount": 89,
                    "final_amount": 89,
                    "currency": "TJS",
                    "discount_applied": False,
                    "discount_percent": 0,
                }
            }
        },
    }

    def capture_overview(route):
        requests.append(("overview", route.request.post_data_json))
        json_response(route, overview)

    def capture_quote(route):
        requests.append(("quote", route.request.post_data_json))
        json_response(
            route,
            {
                "ok": True,
                "quote": {
                    "plan_type": "1_month",
                    "payment_method": "visa",
                    "pay_amount": 89,
                    "pay_currency": "TJS",
                    "base_amount": 89,
                    "base_currency": "TJS",
                    "discount_applied": False,
                    "payment_details": overview["payment_details"],
                },
            },
        )

    def capture_event(route):
        requests.append(("event", route.request.post_data_json))
        json_response(route, {"ok": True})

    page.route("**/api/subscription-miniapp/overview", capture_overview)
    page.route("**/api/subscription-miniapp/quote", capture_quote)
    page.route("**/api/subscription-miniapp/event", capture_event)
    page.goto(
        app_url("/subscription.html?lang=ru&mode=subscription&source=v3_locked_lesson"),
        wait_until="networkidle",
    )

    expect(page.locator("html")).to_have_attribute("lang", "uz")
    expect(page.locator("#planRegion")).to_be_visible()
    page.locator("#planRegion").select_option("ru")
    expect(page.locator("#plans .plan").first).to_contain_text("RUB")
    page.locator("#planRegion").select_option("tj")
    expect(page.locator("#plans .plan").first).to_contain_text("TJS")
    # Local region changes must not generate another overview, quote or event.
    assert [kind for kind, _ in requests] == ["overview"]
    expect(page.locator("#valueText")).to_contain_text("Boshlagan darsingizni davom ettiring")
    page.locator("#nextBtn").click()
    page.locator("[data-bank=dc_city]").click()
    page.locator("#nextBtn").click()
    # Yopiq darsdan kelganlarga to'lov ekranidagi maxsus matn qoladi.
    expect(page.locator("#payText")).to_contain_text("darsingiz shu kursda darhol ochiladi")
    expect(page.locator("#paymentBox")).to_contain_text("0000 0000 0000 0000")
    page.locator("#receiptInput").set_input_files(
        {
            "name": "receipt.png",
            "mimeType": "image/png",
            "buffer": base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
            ),
        }
    )
    expect(page.locator("#uploadBox")).to_have_class(re.compile(r"\bready\b"))
    page.wait_for_timeout(100)

    attempt_ids = [body.get("attempt_id") for _, body in requests if body.get("attempt_id")]
    event_stages = [body.get("stage") for kind, body in requests if kind == "event"]
    assert attempt_ids and len(set(attempt_ids)) == 1
    assert "payment_instructions_viewed" in event_stages
    assert "payment_receipt_selected" in event_stages
    quote_bodies = [body for kind, body in requests if kind == "quote"]
    assert quote_bodies[-1]["card_country"] == "tj"
    assert quote_bodies[-1]["card_bank"] == "dc_city"


def test_subscription_foreign_region_skips_payment_type_and_pays_to_alif(page):
    mock_telegram_ready(page)
    quotes = []
    overview = {
        "ok": True,
        "language": "ru",
        "mode": "subscription",
        "pending_payment": None,
        "offer": None,
        "discount": None,
        "payment_details": "",
        "prices": {
            "visa": {
                "1_month": {
                    "base_amount": 89,
                    "final_amount": 89,
                    "currency": "TJS",
                    "discount_applied": False,
                    "discount_percent": 0,
                }
            }
        },
        "card_prices": {
            "ru": {"1_month": {"final_amount": "683.52", "base_amount": "683.52", "currency": "RUB"}},
        },
    }

    def capture_quote(route):
        quotes.append(route.request.post_data_json)
        json_response(
            route,
            {
                "ok": True,
                "quote": {
                    "plan_type": "1_month",
                    "payment_method": "visa",
                    "card_country": "ru",
                    "card_bank": "alif",
                    "pay_amount": "683.52",
                    "pay_currency": "RUB",
                    "base_amount": 89,
                    "base_currency": "TJS",
                    "exchange_rate": "1 TJS = 7.68 RUB",
                    "discount_applied": False,
                    "payment_details": "ALIF VISA 4444 5555 6666 7777",
                },
            },
        )

    page.route("**/api/subscription-miniapp/overview", lambda route: json_response(route, overview))
    page.route("**/api/subscription-miniapp/quote", capture_quote)
    page.route("**/api/subscription-miniapp/event", lambda route: json_response(route, {"ok": True}))
    page.goto(app_url("/subscription.html?mode=subscription"), wait_until="networkidle")

    # Xitoy narxi yo'q — region ro'yxatida ham chiqmaydi.
    expect(page.locator("#planRegion")).to_be_visible()
    expect(page.locator("#planRegion option[value=cn]")).to_have_count(0)
    expect(page.locator("#planRegion option[value=uz]")).to_have_count(0)
    page.locator("#planRegion").select_option("ru")
    expect(page.locator("#plans .plan").first).to_contain_text("RUB")
    page.locator("#nextBtn").click()

    expect(page.locator("#paymentBox")).to_contain_text("ALIF VISA 4444 5555 6666 7777")
    expect(page.locator("#summaryRows")).to_contain_text("Alif")
    expect(page.locator("#summaryRows")).to_contain_text("1 TJS = 7.68 RUB")
    assert quotes[-1]["card_country"] == "ru"
    assert quotes[-1]["card_bank"] == "alif"


def test_subscription_country_screen_recovers_when_overview_prices_are_empty(page):
    mock_telegram_ready(page)
    responses = [
        {
            "ok": True,
            "language": "ru",
            "mode": "subscription",
            "pending_payment": None,
            "offer": None,
            "discount": None,
            "payment_details": "",
            "prices": {},
            "card_prices": {},
        },
        {
            "ok": True,
            "language": "ru",
            "mode": "subscription",
            "pending_payment": None,
            "offer": None,
            "discount": None,
            "payment_details": "",
            "prices": {
                "visa": {
                    "1_month": {
                        "base_amount": 89,
                        "final_amount": 89,
                        "currency": "TJS",
                        "discount_applied": False,
                        "discount_percent": 0,
                    }
                }
            },
            "card_prices": {
                "ru": {
                    "1_month": {
                        "base_amount": "684",
                        "final_amount": "684",
                        "currency": "RUB",
                    }
                }
            },
        },
    ]

    def capture_overview(route):
        json_response(route, responses.pop(0))

    page.route("**/api/subscription-miniapp/overview", capture_overview)
    page.goto(app_url("/subscription.html?mode=subscription"), wait_until="networkidle")

    expect(page.locator("#countries")).to_contain_text("Цены тарифов сейчас не отображаются.")
    page.locator("[data-retry-overview]").click()
    expect(page.locator("#planRegion")).to_be_visible()
    page.locator("#planRegion").select_option("ru")
    expect(page.locator("#plans .plan").first).to_contain_text("RUB")


def _open_course_profile_with_desktop_release(
    page,
    *,
    status_payload=None,
    status_handler=None,
    language="uz",
    path="/course-v3.html?lang=uz&level=hsk1&onboarded=1",
    select_profile=True,
):
    mock_price_preview(page)
    mock_course_map(page, language=language)
    if status_handler is None:
        mock_desktop_release_status(page, status_payload)
    else:
        page.route("**/api/v3/desktop-download/status*", status_handler)
    page.route(
        "**/api/miniapp/event",
        lambda route: json_response(route, {"ok": True}),
    )
    page.add_init_script(
        """
        localStorage.setItem("hsk_v3_onb", "1");
        localStorage.setItem("hsk_v3_level", "hsk1");
        """
    )
    page.goto(app_url(path), wait_until="networkidle")
    promo_close = page.locator(".pdd-promo-close")
    if promo_close.count() and promo_close.is_visible():
        promo_close.click()
    if select_profile:
        page.locator('#nav button[data-s="profile"]').click()
    expect(page.locator("#pomp-desktop-profile-root .pdd-card")).to_be_visible()


def test_desktop_ad_block_exposes_both_os_actions_above_course_ad(page):
    page.add_init_script(
        """
        Object.defineProperty(Navigator.prototype, "platform", {
          configurable: true,
          get: function() { return "MacIntel"; }
        });
        """
    )
    mock_telegram_desktop_download(page, platform="tdesktop")
    page.route(
        "**/api/v3/desktop-download/request",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "platform": "macos",
                "download_url": "https://downloads.example/desktop-download?platform=macos&request=ad-secret",
                "download_page_url": "https://downloads.example/desktop-download?platform=macos&request=ad-secret",
                "transfer_url": "https://downloads.example/downloads/macos",
                "file_name": "HSK-AI-1.0.0.dmg",
                "duplicate": False,
            },
        ),
    )
    page.route(
        "**/api/v3/desktop-download/started",
        lambda route: json_response(
            route, {"ok": True, "recorded": True, "duplicate": False}
        ),
    )
    _open_course_profile_with_desktop_release(page)

    page.evaluate(
        """
        () => {
          const overlay = document.createElement("div");
          overlay.id = "test-course-ad-overlay";
          overlay.className = "caa-ov on";
          Object.assign(overlay.style, {
            position: "fixed", inset: "0", zIndex: "9000", display: "block",
            background: "#15120f", padding: "20px"
          });
          overlay.innerHTML = [
            '<button class="caa-cta caa-pay">Obuna</button>',
            '<button class="caa-cta caa-cont">Davom etish</button>',
            '<div class="caa-desktop" hidden></div>'
          ].join("");
          document.body.appendChild(overlay);
          window.PompDesktopDownload.mountAdPromoTrigger(
            overlay.querySelector(".caa-desktop"),
            {placement: "practice_test_end"}
          );
        }
        """
    )

    overlay = page.locator("#test-course-ad-overlay")
    host = overlay.locator(".caa-desktop")
    mac = host.locator('[data-pdd-platform="macos"]')
    windows = host.locator('[data-pdd-platform="windows"]')
    expect(host).to_be_visible()
    expect(mac).to_be_visible()
    expect(windows).to_be_visible()
    expect(mac).to_have_attribute("data-pdd-source", "ad_promo")
    expect(windows).to_have_attribute("data-pdd-source", "ad_promo")
    expect(mac).to_have_attribute("data-recommended", "true")
    expect(windows).to_have_attribute("data-recommended", "false")
    assert host.locator("button button").count() == 0
    assert page.evaluate(
        """
        () => {
          const ov = document.querySelector("#test-course-ad-overlay");
          const pay = ov.querySelector(".caa-pay");
          const cont = ov.querySelector(".caa-cont");
          const desktop = ov.querySelector(".caa-desktop");
          return Boolean(
            pay.compareDocumentPosition(cont) & Node.DOCUMENT_POSITION_FOLLOWING
          ) && Boolean(
            cont.compareDocumentPosition(desktop) & Node.DOCUMENT_POSITION_FOLLOWING
          );
        }
        """
    )

    mac.click()
    destination = page.locator("#pomp-desktop-destination-root")
    expect(destination).to_be_visible()
    assert page.evaluate(
        """
        Number(getComputedStyle(document.querySelector("#pomp-desktop-destination-root")).zIndex) >
        Number(getComputedStyle(document.querySelector("#test-course-ad-overlay")).zIndex)
        """
    )
    assert page.evaluate(
        """
        () => {
          const shell = document.querySelector(".pdd-destination-shell");
          const box = shell.getBoundingClientRect();
          return shell.contains(document.elementFromPoint(
            box.left + box.width / 2,
            box.top + Math.min(28, box.height / 2)
          ));
        }
        """
    )

    page.locator('[data-pdd-destination-action="direct"]').click()
    expect(page.locator('.pdd-promo-shell[data-mode="success"]')).to_be_visible()
    expect(host).to_be_hidden()
    assert page.evaluate(
        """
        Number(getComputedStyle(document.querySelector("#pomp-desktop-promo-root")).zIndex) >
        Number(getComputedStyle(document.querySelector("#test-course-ad-overlay")).zIndex)
        """
    )


def test_desktop_ad_block_ignores_modal_promo_cooldown(page):
    mock_telegram_desktop_download(page, platform="android")
    cooldown_payload = {
        "ok": True,
        "enabled": True,
        "platforms": {"macos": True, "windows": True},
        "versions": {"macos": "1.0.0", "windows": "1.0.0"},
        "downloads": {
            "macos": "https://downloads.example/downloads/macos",
            "windows": "https://downloads.example/downloads/windows",
        },
        "promo": {
            "eligible": False,
            "reason": "cooldown",
            "cooldown_days": 14,
            "placements": {
                "profile": True,
                "home_prompt": False,
                "lesson_end_promo": False,
                "ad_promo": True,
            },
        },
    }
    _open_course_profile_with_desktop_release(page, status_payload=cooldown_payload)

    page.evaluate(
        """
        () => {
          const overlay = document.createElement("div");
          overlay.id = "test-cooldown-ad-overlay";
          overlay.className = "caa-ov on";
          Object.assign(overlay.style, {
            position: "fixed", inset: "0", zIndex: "9000", display: "block",
            background: "#15120f", padding: "20px"
          });
          overlay.innerHTML = '<div class="caa-desktop" hidden></div>';
          document.body.appendChild(overlay);
          window.PompDesktopDownload.mountAdPromoTrigger(
            overlay.querySelector(".caa-desktop"),
            {placement: "practice_recognition_end"}
          );
        }
        """
    )

    host = page.locator("#test-cooldown-ad-overlay .caa-desktop")
    expect(host).to_be_visible()
    expect(host.locator('[data-pdd-platform="macos"]')).to_be_visible()
    expect(host.locator('[data-pdd-platform="windows"]')).to_be_visible()


def test_android_chip_sends_the_apk_to_the_chat_and_closes(page):
    """Android is the one platform the Mini App cannot deliver itself.

    Nothing of ours serves the APK: the bot holds it. So the chip asks the bot
    to send it and closes, because staying open would cover the chat the file
    just landed in.
    """

    mock_telegram_desktop_download(page, platform="android")
    requests = []
    def capture_event(route):
        try:
            requests.append(route.request.post_data_json)
        except Exception:
            requests.append(None)
        json_response(route, {"ok": True})

    _open_course_profile_with_desktop_release(page, status_payload={
        "ok": True,
        "enabled": False,
        "platforms": {"macos": False, "windows": False, "android": True},
        "versions": {"android": "1.1.1 (3)"},
        "downloads": {},
        "promo": {"eligible": False, "placements": {"profile": True}},
    })
    page.route("**/api/miniapp/event", capture_event)

    card = page.locator("#pomp-desktop-profile-root .pdd-card")
    android = card.locator('[data-pdd-platform="android"]')
    expect(android).to_be_visible()
    expect(android).to_be_enabled()
    # Every offered platform on one line.
    expect(card.locator(".pdd-actions")).to_have_attribute("data-pdd-columns", "3")

    android.click()
    page.wait_for_function("() => window.__closed === true", timeout=5000)

    asked = [
        request
        for request in requests
        if request and request.get("event") == "android_apk_to_chat"
    ]
    assert asked, requests
    assert asked[0]["source"] == "miniapp_profile"
    # The link the chip used to open is gone: nothing is opened for Android.
    assert page.evaluate("window.__openedLink") is None


def test_profile_settings_icon_and_paid_renewal_are_available_from_profile(page):
    mock_telegram_desktop_download(page, platform="android")
    mock_price_preview(page)
    mock_course_map(page)
    page.route("**/api/miniapp/event", lambda route: json_response(route, {"ok": True}))
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.locator('#nav button[data-s="profile"]').click()

    expect(page.locator("#s-profile .profile-title")).to_have_text("Profil")
    settings = page.locator("#s-profile .profile-settings")
    expect(settings).to_have_attribute("aria-label", "Sozlamalar")
    expect(page.locator('#s-profile .row-card').filter(has_text="Sozlamalar")).to_have_count(0)

    settings.click()
    expect(page.locator("#sheet")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#sheet-body")).to_contain_text("Sozlamalar")

    page.evaluate(
        """() => {
          App.closeSheet();
          MAP.user.plan = "pro";
          MAP.user.is_paid = true;
          MAP.user.access_ends_at = "2030-01-01T00:00:00Z";
          App.goPay = source => { window.__profileCheckoutSource = source; };
          renderProfile();
        }"""
    )
    page.locator('#hsk-profile-promo-root [data-promo-dot="2"]').click()
    renewal = page.locator('#hsk-profile-promo-root article[data-promo-kind="pro"] .hp-promo-action')
    expect(renewal).to_be_visible()
    expect(renewal).to_contain_text("Obunani uzaytirish")
    renewal.click()
    assert page.evaluate("window.__profileCheckoutSource") == "profile_renewal"


def test_desktop_profile_card_is_discoverable_and_reaches_every_client(page):
    mock_telegram_desktop_download(page, platform="android")
    _open_course_profile_with_desktop_release(page)

    card = page.locator("#pomp-desktop-profile-root .pdd-card")
    goal = page.locator("#s-profile .pgoal")
    calendar = page.locator("#pomp-desktop-profile-root + .sech")
    nav = page.locator("#nav")
    mac = card.locator('[data-pdd-platform="macos"]')
    windows = card.locator('[data-pdd-platform="windows"]')

    expect(card).to_be_visible()
    expect(mac).to_be_visible()
    expect(windows).to_be_visible()
    expect(mac).to_have_attribute("data-recommended", "false")
    expect(windows).to_have_attribute("data-recommended", "false")
    expect(card.locator("h3")).to_have_count(1)
    expect(card.locator("h3")).to_have_text("HSK AI ilovalari")
    expect(card.locator(".pdd-eyebrow, p, .pdd-benefit")).to_have_count(0)
    expect(card.locator(".pdd-seal")).to_have_attribute(
        "src", "/assets/hsk-ai-logo-256.png"
    )
    image = card.locator(".pdd-profile-device-image")
    expect(image).to_be_visible()
    page.wait_for_function(
        "() => { const img = document.querySelector('#pomp-desktop-profile-root .pdd-profile-device-image'); return img && img.complete && img.naturalWidth > 0; }"
    )
    assert image.evaluate("img => img.naturalWidth / img.naturalHeight") == 1.5
    # The way out to every client, including the one this phone can install.
    apps = card.locator(".pdd-apps-button")
    expect(apps).to_be_visible()
    expect(apps).to_contain_text("Ilovalarni yuklab olish")

    goal_box = goal.bounding_box()
    card_box = card.bounding_box()
    calendar_box = calendar.bounding_box()
    nav_box = nav.bounding_box()
    mac_box = mac.bounding_box()
    windows_box = windows.bounding_box()

    assert all(
        box is not None
        for box in (goal_box, card_box, calendar_box, nav_box, mac_box, windows_box)
    )
    assert goal_box["y"] + goal_box["height"] <= card_box["y"] + 1
    assert card_box["y"] + card_box["height"] <= calendar_box["y"] + 1
    assert card_box["y"] < 844 * 0.5
    assert mac_box["y"] + mac_box["height"] <= nav_box["y"] + 1
    assert windows_box["y"] + windows_box["height"] <= nav_box["y"] + 1


def test_desktop_profile_unavailable_state_is_honest_and_sends_no_request(page):
    mock_telegram_desktop_download(page, platform="android")
    requests = []
    page.route(
        "**/api/v3/desktop-download/request",
        lambda route: (
            requests.append(route.request.post_data_json),
            json_response(route, {"ok": False}, status=500),
        )[-1],
    )
    unavailable = {
        "ok": True,
        "enabled": False,
        "platforms": {"macos": False, "windows": False},
        "versions": {"macos": None, "windows": None},
        "promo": {"eligible": False, "placements": {}},
    }
    _open_course_profile_with_desktop_release(page, status_payload=unavailable)

    card = page.locator("#pomp-desktop-profile-root .pdd-card")
    mac = card.locator('[data-pdd-platform="macos"]')
    windows = card.locator('[data-pdd-platform="windows"]')
    expect(card).to_be_visible()
    expect(mac).to_be_disabled()
    expect(windows).to_be_disabled()
    expect(mac).to_contain_text("MacBook — tez orada")
    expect(windows).to_contain_text("Windows — tez orada")
    expect(card.locator(".pdd-availability-note")).to_contain_text(
        "Yuklash fayllari tayyorlanmoqda"
    )

    page.evaluate(
        """
        document.querySelector('[data-pdd-platform="macos"][data-pdd-source="profile"]').click();
        document.querySelector('[data-pdd-platform="windows"][data-pdd-source="profile"]').click();
        """
    )
    page.wait_for_timeout(100)
    assert requests == []
    assert page.locator("#pomp-desktop-destination-root").is_hidden()


def test_desktop_profile_status_error_can_be_retried(page):
    mock_telegram_desktop_download(page, platform="android")
    attempts = []

    def status_handler(route):
        attempts.append(route.request.url)
        if len(attempts) == 1:
            json_response(route, {"ok": False, "error": "temporary"}, status=503)
            return
        json_response(
            route,
            {
                "ok": True,
                "enabled": True,
                "platforms": {"macos": True, "windows": True},
                "versions": {"macos": "1.1.0", "windows": "1.1.0"},
                "downloads": {
                    "macos": "https://downloads.example/downloads/macos",
                    "windows": "https://downloads.example/downloads/windows",
                },
                "promo": {"eligible": False, "placements": {}},
            },
        )

    _open_course_profile_with_desktop_release(
        page,
        status_handler=status_handler,
    )

    card = page.locator("#pomp-desktop-profile-root .pdd-card")
    note = card.locator(".pdd-availability-note")
    retry = card.locator(".pdd-availability-retry")
    mac = card.locator('[data-pdd-platform="macos"]')
    windows = card.locator('[data-pdd-platform="windows"]')

    expect(note).to_have_class(re.compile(r"\bis-error\b"))
    expect(note).to_contain_text("Yuklash holatini tekshirib bo‘lmadi")
    expect(note).not_to_contain_text("Yuklash fayllari tayyorlanmoqda")
    expect(retry).to_have_text("Qayta tekshirish")
    expect(mac).to_be_disabled()
    expect(windows).to_be_disabled()

    retry.click()
    expect(mac).to_be_enabled()
    expect(windows).to_be_enabled()
    expect(card.locator(".pdd-availability-note")).to_have_count(0)
    assert len(attempts) == 2


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("ru", "xuéxí · учиться"),
        ("tj", "xuéxí · омӯхтан"),
    ],
)
def test_desktop_profile_preview_is_localized_and_fits(page, lang, expected):
    mock_telegram_desktop_download(page, platform="android")
    _open_course_profile_with_desktop_release(
        page,
        language=lang,
        path=f"/course-v3.html?lang={lang}&level=hsk1&onboarded=1",
    )

    card = page.locator("#pomp-desktop-profile-root .pdd-card")
    expect(card.locator(".pdd-product-preview")).to_contain_text(expected)
    expect(card.locator(".pdd-apps-button")).to_be_visible()
    assert card.evaluate("node => node.scrollWidth <= node.clientWidth + 1")


def test_desktop_download_deep_link_opens_profile_and_focuses_card(page):
    mock_telegram_desktop_download(page, platform="android")
    page.add_init_script(
        """
        (() => {
          const original = Element.prototype.scrollIntoView;
          Element.prototype.scrollIntoView = function(options) {
            if (this.matches && this.matches('.pdd-card')) {
              window.__pddFocusScroll = options || true;
            }
            return original.apply(this, arguments);
          };
        })();
        """
    )
    _open_course_profile_with_desktop_release(
        page,
        path=(
            "/course-v3.html?lang=uz&level=hsk1&onboarded=1"
            "&tab=profile&desktop_download=1"
        ),
        select_profile=False,
    )

    expect(page.locator("#s-profile")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator('#nav button[data-s="profile"]')).to_have_class(
        re.compile(r"\bon\b")
    )
    page.wait_for_function("Boolean(window.__pddFocusScroll)")
    assert page.evaluate("window.__pddFocusScroll.block") == "center"
    card = page.locator("#pomp-desktop-profile-root .pdd-card")
    expect(card).to_be_visible()
    expect(card).to_be_focused()


def test_desktop_download_opens_branded_site_without_closing_miniapp(page):
    mock_telegram_desktop_download(page, platform="tdesktop", native_download=True)
    requested = []
    started = []

    def request_download(route):
        requested.append(route.request.post_data_json)
        json_response(
            route,
            {
                "ok": True,
                "platform": "macos",
                "download_url": "https://downloads.example/desktop-download?platform=macos&request=abc123",
                "download_page_url": "https://downloads.example/desktop-download?platform=macos&request=abc123",
                "transfer_url": "https://downloads.example/downloads/macos",
                "file_name": "Pomp-HSK-AI-1.0.0.dmg",
                "duplicate": False,
            },
        )

    page.route("**/api/v3/desktop-download/request", request_download)
    page.route(
        "**/api/v3/desktop-download/started",
        lambda route: (
            started.append(route.request.post_data_json),
            json_response(route, {"ok": True, "recorded": True, "duplicate": False}),
        )[-1],
    )
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="macos"][data-pdd-source="profile"]').click()
    expect(page.locator("#pomp-desktop-destination-root")).to_be_visible()
    page.locator('[data-pdd-destination-action="direct"]').click()
    page.wait_for_function("Boolean(window.__openedLink)")
    page.wait_for_function("document.querySelector('.pdd-promo-shell[data-mode=\"success\"]')")
    page.wait_for_timeout(100)

    assert page.evaluate("window.__downloadFileParams") is None
    assert (
        page.evaluate("window.__openedLink")
        == "https://downloads.example/desktop-download?platform=macos&request=abc123"
    )
    assert requested and started
    assert started[0]["event_id"] == requested[0]["event_id"]
    assert started[0]["transport"] == "open_link"
    assert not page.evaluate("Boolean(window.__closed)")
    expect(page.locator(".pdd-promo-shell")).to_contain_text("Yuklash sayti ochildi")


def test_desktop_download_refreshes_expired_pending_event_once(page):
    mock_telegram_desktop_download(page, platform="tdesktop")
    requests = []
    started = []
    stale_event_id = "pdd.download-request.stale-event-0001"
    page.add_init_script(
        """
        sessionStorage.setItem(
          "hsk_pdd_pending_v1:macos:profile",
          "pdd.download-request.stale-event-0001"
        );
        """
    )

    def request_download(route):
        requests.append(route.request.post_data_json)
        if len(requests) == 1:
            json_response(
                route,
                {"ok": False, "error": "desktop_download_link_expired"},
                status=410,
            )
            return
        json_response(
            route,
            {
                "ok": True,
                "platform": "macos",
                "download_url": "https://downloads.example/desktop-download?platform=macos&request=fresh123",
                "download_page_url": "https://downloads.example/desktop-download?platform=macos&request=fresh123",
                "transfer_url": "https://downloads.example/downloads/macos",
                "file_name": "Pomp-HSK-AI-1.3.0.dmg",
                "duplicate": False,
            },
        )

    page.route("**/api/v3/desktop-download/request", request_download)
    page.route(
        "**/api/v3/desktop-download/started",
        lambda route: (
            started.append(route.request.post_data_json),
            json_response(route, {"ok": True, "recorded": True, "duplicate": False}),
        )[-1],
    )
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="macos"][data-pdd-source="profile"]').click()
    page.locator('[data-pdd-destination-action="direct"]').click()
    page.wait_for_function("Boolean(window.__openedLink)")
    expect(page.locator(".pdd-promo-shell[data-mode='success']")).to_be_visible()

    assert len(requests) == 2
    assert requests[0]["event_id"] == stale_event_id
    assert requests[1]["event_id"] != stale_event_id
    assert started and started[0]["event_id"] == requests[1]["event_id"]
    assert page.evaluate(
        'sessionStorage.getItem("hsk_pdd_pending_v1:macos:profile")'
    ) is None


def test_desktop_download_expired_retry_does_not_loop(page):
    mock_telegram_desktop_download(page, platform="tdesktop")
    requests = []

    def reject_expired(route):
        requests.append(route.request.post_data_json)
        json_response(
            route,
            {"ok": False, "error": "desktop_download_link_expired"},
            status=410,
        )

    page.route("**/api/v3/desktop-download/request", reject_expired)
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="macos"][data-pdd-source="profile"]').click()
    page.locator('[data-pdd-destination-action="direct"]').click()
    status = page.locator("[data-pdd-destination-status]")
    expect(status).to_have_attribute("data-visible", "true")
    expect(status).to_have_attribute("data-kind", "error")

    assert len(requests) == 2
    assert requests[0]["event_id"] != requests[1]["event_id"]
    assert page.evaluate(
        'sessionStorage.getItem("hsk_pdd_pending_v1:macos:profile")'
    ) is None


def test_desktop_download_falls_back_to_open_link(page):
    mock_telegram_desktop_download(page, platform="tdesktop", native_download=False)
    started = []
    page.route(
        "**/api/v3/desktop-download/request",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "platform": "windows",
                "download_url": "https://downloads.example/desktop-download?platform=windows&request=def456",
                "download_page_url": "https://downloads.example/desktop-download?platform=windows&request=def456",
                "transfer_url": "https://downloads.example/downloads/windows",
                "file_name": "Pomp-HSK-AI-1.0.0-setup.exe",
                "duplicate": False,
            },
        ),
    )
    page.route(
        "**/api/v3/desktop-download/started",
        lambda route: (
            started.append(route.request.post_data_json),
            json_response(route, {"ok": True, "recorded": True, "duplicate": False}),
        )[-1],
    )
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="windows"][data-pdd-source="profile"]').click()
    page.locator('[data-pdd-destination-action="direct"]').click()
    page.wait_for_function("Boolean(window.__openedLink)")
    page.wait_for_timeout(100)

    assert (
        page.evaluate("window.__openedLink")
        == "https://downloads.example/desktop-download?platform=windows&request=def456"
    )
    assert started and started[0]["transport"] == "open_link"
    assert not page.evaluate("Boolean(window.__closed)")


def test_download_site_does_not_use_native_download_dialog(page):
    mock_telegram_desktop_download(
        page,
        platform="tdesktop",
        native_download=True,
        native_accept=False,
    )
    started = []
    page.route(
        "**/api/v3/desktop-download/request",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "platform": "macos",
                "download_url": "https://downloads.example/desktop-download?platform=macos&request=cancel123",
                "download_page_url": "https://downloads.example/desktop-download?platform=macos&request=cancel123",
                "transfer_url": "https://downloads.example/downloads/macos",
                "file_name": "Pomp-HSK-AI-1.0.0.dmg",
                "duplicate": False,
            },
        ),
    )
    page.route(
        "**/api/v3/desktop-download/started",
        lambda route: (
            started.append(route.request.post_data_json),
            json_response(route, {"ok": True, "recorded": True, "duplicate": False}),
        )[-1],
    )
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="macos"][data-pdd-source="profile"]').click()
    page.locator('[data-pdd-destination-action="direct"]').click()
    page.wait_for_function("Boolean(window.__openedLink)")
    page.wait_for_timeout(200)

    assert page.evaluate("window.__downloadFileParams") is None
    assert started and started[0]["transport"] == "open_link"
    assert page.locator(".pdd-promo-shell[data-mode='success']").count() == 1
    assert not page.evaluate("Boolean(window.__closed)")


def test_branded_download_page_exposes_direct_tracked_installers(page):
    request_token = "a" * 32
    page.set_viewport_size({"width": 1280, "height": 900})
    page.route(
        "**/api/v3/desktop-download/public-status",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "enabled": True,
                "platforms": {"macos": True, "windows": True},
                "versions": {"macos": "1.0.0", "windows": "1.0.0"},
                "downloads": {
                    "macos": "/downloads/macos",
                    "windows": "/downloads/windows",
                },
                "files": {
                    "macos": "Pomp-HSK-AI_1.0.0_universal.dmg",
                    "windows": "Pomp-HSK-AI_1.0.0_x64-setup.exe",
                },
            },
        ),
    )

    page.goto(
        app_url(
            f"/desktop-download.html?platform=macos&lang=uz&request={request_token}"
        ),
        wait_until="networkidle",
    )

    expect(page.locator("#page-title")).to_contain_text(
        "Xitoy tilini katta ekranda"
    )
    expect(page.locator(".brand-seal")).to_have_attribute(
        "src",
        "/assets/hsk-ai-logo-256.png",
    )
    expect(page.locator(".mini-seal")).to_have_attribute(
        "src",
        "/assets/hsk-ai-avatar.webp",
    )
    expect(page.locator("[data-download-button]")).to_have_attribute(
        "href",
        f"http://hsk-ai.local/downloads/macos?request={request_token}",
    )
    expect(page.locator("[data-transfer-link]")).to_have_value(
        "http://hsk-ai.local/downloads/macos"
    )
    expect(page.locator("[data-version]")).to_have_text("Versiya 1.0.0")
    expect(page.locator("[data-installer-stage]")).to_have_attribute(
        "data-installer-stage",
        "macos",
    )

    page.locator('[data-platform="windows"]').click()
    expect(page.locator("[data-download-button]")).to_have_attribute(
        "href",
        f"http://hsk-ai.local/downloads/windows?request={request_token}",
    )
    expect(page.locator("[data-transfer-link]")).to_have_value(
        "http://hsk-ai.local/downloads/windows"
    )
    expect(page.locator("[data-installer-stage]")).to_have_attribute(
        "data-installer-stage",
        "windows",
    )
    expect(page.locator("[data-security-copy]")).to_contain_text("SmartScreen")

    page.locator('[data-language="ru"]').click()
    expect(page.locator("#page-title")).to_contain_text(
        "Продолжайте китайский"
    )


def test_branded_download_page_opens_platform_guide_on_download_click(page):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.route(
        "**/api/v3/desktop-download/public-status",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "enabled": True,
                "platforms": {"macos": True, "windows": True},
                "versions": {"macos": "1.0.0", "windows": "1.0.0"},
                "downloads": {
                    "macos": "/downloads/macos",
                    "windows": "/downloads/windows",
                },
            },
        ),
    )
    page.goto(
        app_url("/desktop-download.html?platform=macos&lang=uz"),
        wait_until="networkidle",
    )
    page.evaluate(
        """
        document.addEventListener("click", function (event) {
          if (event.target.closest("[data-download-button]")) event.preventDefault();
        }, true);
        """
    )

    page.locator("[data-download-button]").click()
    guide = page.locator("[data-quick-guide]")
    expect(guide).to_be_visible()
    expect(guide).to_have_attribute("data-platform", "macos")
    expect(guide).to_contain_text("Yuklash boshlandi")
    expect(guide).to_contain_text("Все равно открыть")
    expect(guide.locator(".quick-platform-macos .quick-step-shot").first).to_be_visible()
    expect(guide.locator(".quick-platform-macos")).to_be_visible()
    expect(guide.locator(".quick-smartscreen-visual")).to_be_hidden()

    page.locator("[data-quick-guide-close]").last.click()
    expect(guide).to_be_hidden()

    page.locator('[data-platform="windows"]').click()
    page.locator('[data-language="ru"]').click()
    page.locator("[data-download-button]").click()
    expect(guide).to_be_visible()
    expect(guide).to_have_attribute("data-platform", "windows")
    expect(guide).to_contain_text("Загрузка началась")
    expect(guide).to_contain_text("Выполнить в любом случае")
    expect(guide.locator(".quick-smartscreen-visual")).to_be_visible()
    expect(guide.locator(".quick-windows-install-visual")).to_be_visible()
    expect(guide.locator(".quick-platform-macos")).to_be_hidden()


def test_branded_download_page_manual_copy_fallback_keeps_url_token_free(page):
    request_token = "b" * 32
    page.add_init_script(
        """
        Object.defineProperty(Navigator.prototype, "userAgent", {
          configurable: true,
          get: function() { return "Mozilla/5.0 Android"; }
        });
        Object.defineProperty(Navigator.prototype, "clipboard", {
          configurable: true,
          get: function() { return undefined; }
        });
        Document.prototype.execCommand = function() { return false; };
        """
    )
    page.route(
        "**/api/v3/desktop-download/public-status",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "enabled": True,
                "platforms": {"macos": True, "windows": True},
                "versions": {"macos": "1.0.0", "windows": "1.0.0"},
                "downloads": {
                    "macos": "/downloads/macos",
                    "windows": "/downloads/windows",
                },
                "files": {
                    "macos": "Pomp-HSK-AI_1.0.0_universal.dmg",
                    "windows": "Pomp-HSK-AI_1.0.0_x64-setup.exe",
                },
            },
        ),
    )
    page.goto(
        app_url(
            f"/desktop-download.html?platform=macos&lang=uz&request={request_token}"
        ),
        wait_until="networkidle",
    )

    expect(page.locator("[data-mobile-transfer]")).to_be_visible()
    page.locator("[data-copy-link]").click()
    expect(page.locator("[data-transfer-manual]")).to_be_visible()
    expect(page.locator("[data-transfer-link]")).to_have_value(
        "http://hsk-ai.local/downloads/macos"
    )
    expect(page.locator("[data-transfer-status]")).to_contain_text(
        "Avtomatik nusxalanmadi"
    )
    assert request_token not in page.locator("[data-transfer-link]").input_value()


def test_branded_download_page_unknown_mobile_requires_platform_choice(page):
    page.add_init_script(
        """
        Object.defineProperty(Navigator.prototype, "userAgent", {
          configurable: true,
          get: function() { return "Mozilla/5.0 Android"; }
        });
        """
    )
    page.route(
        "**/api/v3/desktop-download/public-status",
        lambda route: json_response(
            route,
            {
                "ok": True,
                "enabled": True,
                "platforms": {"macos": True, "windows": True},
                "versions": {"macos": "1.0.0", "windows": "1.0.0"},
                "downloads": {
                    "macos": "/downloads/macos",
                    "windows": "/downloads/windows",
                },
            },
        ),
    )
    page.goto(
        app_url("/desktop-download.html?lang=uz"),
        wait_until="networkidle",
    )

    expect(page.locator('[data-platform="macos"]')).to_have_attribute(
        "aria-pressed", "false"
    )
    expect(page.locator('[data-platform="windows"]')).to_have_attribute(
        "aria-pressed", "false"
    )
    expect(page.locator("[data-platform-prompt]")).to_be_visible()
    expect(page.locator("[data-download-title]")).to_have_text(
        "Mac yoki Windowsni tanlang"
    )
    expect(page.locator("[data-download-button]")).to_have_attribute(
        "aria-disabled", "true"
    )
    expect(page.locator("[data-mobile-transfer]")).to_contain_text(
        "Downloads yoki Fayllarga tushadi"
    )

    page.locator('[data-platform="windows"]').click()
    expect(page.locator("[data-platform-prompt]")).to_be_hidden()
    expect(page.locator("[data-download-button]")).to_have_attribute(
        "href", "http://hsk-ai.local/downloads/windows"
    )
    expect(page.locator("[data-platform-guide]")).to_be_visible()


def test_desktop_download_destination_can_cancel_before_request(page):
    mock_telegram_desktop_download(
        page,
        platform="android",
        native_download=True,
        confirm=False,
    )
    request_count = []
    page.route(
        "**/api/v3/desktop-download/request",
        lambda route: (
            request_count.append(1),
            json_response(route, {"ok": False}, status=500),
        )[-1],
    )
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="macos"][data-pdd-source="profile"]').click()
    expect(page.locator("#pomp-desktop-destination-root")).to_be_visible()
    page.locator(".pdd-destination-cancel").click()
    page.wait_for_timeout(100)

    assert request_count == []
    assert page.locator("#pomp-desktop-destination-root").is_hidden()
    assert page.evaluate("window.__downloadFileParams") is None
    assert page.evaluate("window.__openedLink") is None


def test_desktop_download_share_uses_clean_public_url_and_tracks_transport(page):
    page.add_init_script(
        """
        Object.defineProperty(Navigator.prototype, "share", {
          configurable: true,
          value: async function(payload) { window.__sharedTransfer = payload; }
        });
        Object.defineProperty(Navigator.prototype, "canShare", {
          configurable: true,
          value: function() { return true; }
        });
        """
    )
    mock_telegram_desktop_download(page, platform="android")
    requested = []
    started = []

    def request_download(route):
        requested.append(route.request.post_data_json)
        json_response(
            route,
            {
                "ok": True,
                "platform": "macos",
                "download_url": "https://downloads.example/desktop-download?platform=macos&request=tracked-secret",
                "download_page_url": "https://downloads.example/desktop-download?platform=macos&request=tracked-secret",
                "transfer_url": "https://downloads.example/downloads/macos",
                "file_name": "Pomp-HSK-AI-1.0.0.dmg",
                "duplicate": False,
            },
        )

    page.route("**/api/v3/desktop-download/request", request_download)
    page.route(
        "**/api/v3/desktop-download/started",
        lambda route: (
            started.append(route.request.post_data_json),
            json_response(route, {"ok": True, "recorded": True, "duplicate": False}),
        )[-1],
    )
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="macos"][data-pdd-source="profile"]').click()
    page.locator('[data-pdd-destination-action="share"]').click()
    page.wait_for_function("Boolean(window.__sharedTransfer)")
    page.wait_for_function("document.querySelector('.pdd-promo-shell[data-mode=\"success\"]')")
    page.wait_for_timeout(100)

    shared_url = page.evaluate("window.__sharedTransfer.url")
    assert shared_url == "https://downloads.example/downloads/macos"
    assert "request=" not in shared_url
    assert requested and started
    assert started[0]["event_id"] == requested[0]["event_id"]
    assert started[0]["transport"] == "web_share"
    assert page.evaluate("window.__openedLink") is None


def test_desktop_download_does_not_share_before_request_is_accepted(page):
    page.add_init_script(
        """
        Object.defineProperty(Navigator.prototype, "share", {
          configurable: true,
          value: async function(payload) {
            window.__sharedBeforeRequest = payload;
          }
        });
        Object.defineProperty(Navigator.prototype, "canShare", {
          configurable: true,
          value: function() { return true; }
        });
        """
    )
    mock_telegram_desktop_download(page, platform="android")
    requests = []
    page.route(
        "**/api/v3/desktop-download/request",
        lambda route: (
            requests.append(route.request.post_data_json),
            json_response(route, {"ok": False, "error": "network_error"}, status=500),
        )[-1],
    )
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="macos"][data-pdd-source="profile"]').click()
    page.locator('[data-pdd-destination-action="share"]').click()
    page.wait_for_function(
        "document.querySelector('[data-pdd-destination-status]').dataset.visible === 'true'"
    )

    assert requests
    assert page.evaluate("window.__sharedBeforeRequest") is None
    expect(page.locator("#pomp-desktop-destination-root")).to_be_visible()


def test_desktop_download_copy_uses_clean_public_url_and_tracks_transport(page):
    page.add_init_script(
        """
        Object.defineProperty(Navigator.prototype, "clipboard", {
          configurable: true,
          get: function() {
            return {writeText: async function(value) { window.__copiedTransfer = value; }};
          }
        });
        """
    )
    mock_telegram_desktop_download(page, platform="android")
    requested = []
    started = []

    def request_download(route):
        requested.append(route.request.post_data_json)
        json_response(
            route,
            {
                "ok": True,
                "platform": "windows",
                "download_url": "https://downloads.example/desktop-download?platform=windows&request=tracked-secret",
                "download_page_url": "https://downloads.example/desktop-download?platform=windows&request=tracked-secret",
                "transfer_url": "https://downloads.example/downloads/windows",
                "file_name": "Pomp-HSK-AI-1.0.0-setup.exe",
                "duplicate": False,
            },
        )

    page.route("**/api/v3/desktop-download/request", request_download)
    page.route(
        "**/api/v3/desktop-download/started",
        lambda route: (
            started.append(route.request.post_data_json),
            json_response(route, {"ok": True, "recorded": True, "duplicate": False}),
        )[-1],
    )
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="windows"][data-pdd-source="profile"]').click()
    page.locator('[data-pdd-destination-action="copy"]').click()
    page.wait_for_function("Boolean(window.__copiedTransfer)")
    page.wait_for_function("document.querySelector('.pdd-promo-shell[data-mode=\"success\"]')")
    page.wait_for_timeout(100)

    copied_url = page.evaluate("window.__copiedTransfer")
    assert copied_url == "https://downloads.example/downloads/windows"
    assert "request=" not in copied_url
    assert requested and started
    assert started[0]["event_id"] == requested[0]["event_id"]
    assert started[0]["transport"] == "copy_link"
    assert page.evaluate("window.__openedLink") is None


def test_desktop_download_destination_fits_short_safe_area_viewport(page):
    page.set_viewport_size({"width": 360, "height": 640})
    mock_telegram_desktop_download(page, platform="android")
    _open_course_profile_with_desktop_release(page)

    page.locator('[data-pdd-platform="macos"][data-pdd-source="profile"]').click()
    dialog = page.locator(".pdd-destination-shell")
    expect(dialog).to_be_visible()
    expect(dialog).to_have_attribute("role", "dialog")
    page.wait_for_timeout(220)
    box = dialog.bounding_box()

    assert box is not None
    assert box["x"] >= 0 and box["y"] >= 0
    assert box["x"] + box["width"] <= 360.5
    assert box["y"] + box["height"] <= 640.5
    for destination in ("direct", "share", "copy"):
        expect(
            page.locator(f'[data-pdd-destination-action="{destination}"]')
        ).to_be_visible()


def test_desktop_promo_fits_short_360x640_viewport(page):
    page.set_viewport_size({"width": 360, "height": 640})
    mock_telegram_desktop_download(page, platform="tdesktop", native_download=True)
    _open_course_profile_with_desktop_release(
        page,
        status_payload={
            "ok": True,
            "enabled": True,
            "platforms": {"macos": True, "windows": True},
            "versions": {"macos": "1.0.0", "windows": "1.0.0"},
            "downloads": {
                "macos": "https://downloads.example/downloads/macos",
                "windows": "https://downloads.example/downloads/windows",
            },
            "promo": {
                "eligible": True,
                "cooldown_days": 14,
                "placements": {
                    "profile": True,
                    "home_prompt": False,
                    "lesson_end_promo": True,
                    "ad_promo": True,
                },
            },
        },
    )
    page.locator('#nav button[data-s="course"]').click()

    assert page.evaluate(
        "PompDesktopDownload.queuePromo('lesson_end_promo',{lesson_id:1})"
    )
    expect(page.locator(".pdd-promo-shell")).to_be_visible()
    page.wait_for_timeout(300)  # wait for the 220 ms entrance transform
    box = page.locator(".pdd-promo-shell").bounding_box()
    assert box is not None
    assert box["x"] >= 0 and box["y"] >= 0
    assert box["x"] + box["width"] <= 360.5
    assert box["y"] + box["height"] <= 640.5
    expect(page.locator('.pdd-promo-shell [data-pdd-platform="macos"]')).to_be_visible()
    expect(page.locator('.pdd-promo-shell [data-pdd-platform="windows"]')).to_be_visible()


def test_lesson_end_promo_still_gets_its_turn_after_the_home_prompt(page):
    """Sessiyada bitta promo — lekin dars yakuni ustun.

    `promoSeenInSession` bitta umumiy bayroq edi: "Mini App ochilganda"
    promosi har ochilishda birinchi bo'lib chiqib uni yoqardi va dars
    yakunidagi promo o'sha sessiyada hech qachon chiqmasdi. Bu yerda
    aynan o'sha ketma-ketlik tekshiriladi, chunki foydalanuvchi uni
    shunday ko'rgan edi.
    """
    mock_telegram_desktop_download(page, platform="tdesktop", native_download=True)
    # Sozlamada uchala joy ham yoqilgan (mock'ning default javobi).
    _open_course_profile_with_desktop_release(page)
    page.locator('#nav button[data-s="course"]').click()

    def dismiss_open_promo():
        close = page.locator(".pdd-promo-shell .pdd-promo-close")
        if close.count() and close.is_visible():
            close.click()
        expect(page.locator(".pdd-promo-shell")).to_have_count(0)

    # 1. Ochilgandagi promo o'rinni egallaydi. U boot paytida o'zi chiqib
    #    ulgurgan bo'lishi ham mumkin, shuning uchun natija emas, HOLAT
    #    tekshiriladi: ikkinchi urinish rad etilishi kerak.
    page.evaluate("PompDesktopDownload.queuePromo('home_prompt',{})")
    dismiss_open_promo()
    assert not page.evaluate("PompDesktopDownload.queuePromo('home_prompt',{})")

    # 2. Dars yakunidagi promo SHU sessiyada baribir chiqadi — regressiya
    #    aynan shu qadamda edi.
    assert page.evaluate(
        "PompDesktopDownload.queuePromo('lesson_end_promo',{lesson_id:1})"
    )
    expect(
        page.locator(
            '#pomp-desktop-promo-root[data-source="lesson_end_promo"] .pdd-promo-shell'
        )
    ).to_be_visible()
    dismiss_open_promo()

    # 3. Undan keyin sessiya yopiq: na dars yakuni, na ochilgandagi promo.
    assert not page.evaluate(
        "PompDesktopDownload.queuePromo('lesson_end_promo',{lesson_id:2})"
    )
    assert not page.evaluate("PompDesktopDownload.queuePromo('home_prompt',{})")
    expect(page.locator(".pdd-promo-shell")).to_have_count(0)


def _mock_voice_environment(page, *, start=None, message=None, end=None, remaining=1, live=False):
    """AI Voice uchun server javoblari. Mikrofon KERAK EMAS — klaviatura yo'li."""
    start_bodies = []
    page.route(
        re.compile(r".*/api/v3/tts.*"),
        lambda route: route.fulfill(status=200, content_type="audio/mpeg", body=b""),
    )
    page.route(
        re.compile(r".*/api/v3/clientlog$"),
        lambda route: json_response(route, {"ok": True}),
    )

    def handle_start(route):
        start_bodies.append(json.loads(route.request.post_data or "{}"))
        json_response(route, start or {
            "live_available": live,
            "session_id": "sess-smoke",
            "user_status": {"is_paid": False, "plan": "free"},
            "remaining_limit": remaining,
            "character": "friend",
            "scenario": {"id": "cafe_order", "title": "Kafeda buyurtma", "goal": "Ichimlik buyurtma qilish"},
            "course_context": {"lesson_id": 5, "words": [{"zh": "医院", "pinyin": "yīyuàn", "meaning": "shifoxona"}], "review_words": []},
            "opening_message": {"chinese_reply": "你好！", "pinyin": "nǐ hǎo", "translation": "Salom!", "correction": None,
                                "suggestions": [{"zh": "你好，很高兴认识你", "pinyin": "nǐ hǎo", "translation": "Tanishganimdan xursandman"}]},
            "max_dialogs": 0,
        })

    page.route(re.compile(r".*/api/voice-practice/session/start$"), handle_start)
    page.route(
        re.compile(r".*/api/voice-practice/message$"),
        lambda route: json_response(route, message or {
            "transcription": "我去医院",
            "chinese_reply": "很好！",
            "pinyin": "hěn hǎo",
            "translation": "Juda yaxshi!",
            "correction": "我去了医院",
            "error_type": "grammar",
            "suggestions": [
                {"zh": "我很好", "pinyin": "wǒ hěn hǎo", "translation": "Men yaxshiman"},
                {"zh": "不太好", "pinyin": "bú tài hǎo", "translation": "Unchalik emas"},
            ],
            "remaining_limit": remaining,
            "turn_count": 2,
            "max_dialogs": 0,
            "session_should_end": False,
        }),
    )
    page.route(
        re.compile(r".*/api/voice-practice/session/end$"),
        lambda route: json_response(route, end or {
            "ok": True,
            "message_count": 2,
            "good_count": 1,
            "mistake_count": 1,
            "errors_by_type": {"grammar": 1, "pronunciation": 0, "word": 0},
            "target_used": {"used": 1, "total": 4, "words": ["医院"]},
            "avg_chars": 4.0,
            "turns": 2,
            "completed": False,
            "remaining_limit": 0,
            "scenario": {"id": "cafe_order", "title": "Kafeda buyurtma", "goal": "Ichimlik buyurtma qilish"},
            "transcript": [
                {"user": "我去医院", "assistant": "很好！", "pinyin": "hěn hǎo", "translation": "Juda yaxshi!",
                 "correction": "我去了医院", "error_type": "grammar", "good": False},
            ],
            "reward": {"xp_awarded": 10},
        }),
    )
    return start_bodies


def test_ai_voice_speaks_the_learners_language_and_shows_real_results(page):
    """AI Voice: til, limit ko'rsatkichi va yakundagi HAQIQIY o'lchovlar.

    Ilgari hisoblagich xitoycha (`对话 1 / 7`) chiqardi, "bugun necha marta
    qoldi" hech qayerda ko'rsatilmasdi va yakunda faqat "yaxshi/xato" soni
    bor edi.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    _mock_voice_environment(page)

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.locator('.nav [data-s="voice"]').click()
    page.locator("#s-voice .voicebox button").click()

    expect(page.locator("#vc-root")).to_be_visible()
    # Klaviatura yo'li: mikrofon ruxsati kerak emas.
    page.locator("#vc-root .row .sq").first.click()
    page.locator("#vc-kbText").fill("我去医院")
    page.locator("#vc-kbSend").click()

    counter = page.locator("#vc-cnt")
    expect(counter).to_contain_text("javob")
    expect(counter).not_to_contain_text("对话")
    # Tuzatish xato TURI bilan ko'rsatiladi.
    expect(page.locator("#vc-chat .fx")).to_contain_text("我去了医院")
    # REGRESSIYA: global `.fx` (30x30 dumaloq tugma uslubi) suhbatdagi tuzatish
    # blokini siqib qo'yardi va matn bubble'dan chiqib ketardi.
    fx_box = page.evaluate(
        """() => {
            const fx = document.querySelector('#vc-chat .msg.me .bub .fx');
            const bub = document.querySelector('#vc-chat .msg.me .bub');
            return {fx: fx.getBoundingClientRect().width, bub: bub.getBoundingClientRect().width,
                    bottom: fx.getBoundingClientRect().bottom, bubBottom: bub.getBoundingClientRect().bottom};
        }"""
    )
    assert fx_box["fx"] > 60, "tuzatish bloki 30px qutiga siqilmasligi kerak"
    assert fx_box["bottom"] <= fx_box["bubBottom"] + 1, "tuzatish matni bubble ichida qolishi kerak"

    # Sozlamalar oynasida "bugun qoldi" qatori.
    page.locator('#vc-root .top .ic:last-child').click()
    expect(page.locator("#vc-setLeftRow")).to_be_visible()
    expect(page.locator("#vc-setLeftV")).to_have_text("1")
    page.locator("#vc-setSheet .ov").click()

    page.locator('#vc-root .top .ic:first-child').click()
    expect(page.locator("#vc-done")).to_have_class(re.compile(r"\bon\b"))
    # Uchinchi plitka: dars so'zlaridan nechtasi ishlatilgan.
    expect(page.locator("#vc-dstats .stat")).to_have_count(3)
    expect(page.locator("#vc-dstats")).to_contain_text("1/4")
    # Xatolar turi bo'yicha ajratilgan.
    expect(page.locator("#vc-dsaved")).to_contain_text("grammatika")
    expect(page.locator("#vc-dbadge")).to_be_visible()
    expect(page.locator("#vc-dp")).to_contain_text("Mashq: Kafeda buyurtma")


def test_ai_voice_hides_the_badge_when_nothing_was_said(page):
    """Gapirilmagan sessiyada "men xitoycha gapiryapman!" nishoni chiqmaydi."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    _mock_voice_environment(page, end={"ok": True, "message_count": 0, "good_count": 0, "mistake_count": 0, "transcript": []})

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("App.openVoiceCall()")
    page.locator('#vc-root .top .ic:first-child').click()

    expect(page.locator("#vc-done")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#vc-dbadge")).to_be_hidden()


def test_ai_voice_continues_after_dialog_eight_without_a_maximum_counter(page):
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    _mock_voice_environment(page, message={
        "transcription": "你好", "chinese_reply": "你好吗？", "pinyin": "nǐ hǎo ma",
        "translation": "Yaxshimisiz?", "turn_count": 8, "max_dialogs": 0,
        "session_should_end": False, "remaining_limit": 1,
    })
    end_requests = []
    page.on("request", lambda request: end_requests.append(request.url)
            if request.url.endswith("/api/voice-practice/session/end") else None)
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("App.openVoiceCall()")
    page.locator("#vc-root .row .sq").first.click()
    page.locator("#vc-kbText").fill("你好")
    page.locator("#vc-kbSend").click()
    expect(page.locator("#vc-cnt")).to_have_text("9-javob")
    page.wait_for_timeout(1500)
    expect(page.locator("#vc-done")).to_be_hidden()
    assert not end_requests
    expect(page.locator("#vc-chat")).to_contain_text("你好吗？")
    page.locator("#vc-root .top .ic:first-child").click()
    expect(page.locator("#vc-done")).to_have_class(re.compile(r"\bon\b"))
    assert len(end_requests) == 1
    assert not page_errors


def test_ai_voice_opens_with_the_role_the_daily_plan_chose(page):
    """Kunlik reja HSK imtihoni uchun 李老师 ni tanlaydi — klient uni tashlamasin.

    `DailyPlanService` vazifaga `role` qo'shadi, lekin klient uni e'tiborsiz
    qoldirar va suhbat doim 阿宝 bilan boshlanardi.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)
    start_bodies = _mock_voice_environment(page)
    tasks = [
        {"type": "voice_dialog", "role": "teacher_li", "done": False, "access": "open", "available": True},
    ]
    page.route(
        re.compile(r".*/api/v3/map(\?.*)?$"),
        lambda route: json_response(route, _map_with_today(tasks)),
    )

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.locator(".tplan .tnode").first.click()

    expect(page.locator("#vc-nm")).to_contain_text("李老师")
    page.locator("#vc-root .row .sq").first.click()
    page.locator("#vc-kbText").fill("你好")
    page.locator("#vc-kbSend").click()
    page.wait_for_timeout(400)
    assert start_bodies and start_bodies[0]["role"] == "teacher_li"


def test_ai_voice_hints_follow_the_conversation_instead_of_a_fixed_list(page):
    """«Nima deyish?» varag'i endi hozirgi savolga mos javoblarni ko'rsatadi.

    Ilgari u yerda 4 ta QOTIB QOLGAN HSK1 iborasi turardi — har bir darajada,
    har bir javobda bir xil. Endi takliflar AI javobi bilan bir chaqiruvda
    keladi; AI bermasa doimiy xavfsiz iboralar zaxira bo'lib qoladi.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    _mock_voice_environment(page)

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("App.openVoiceCall()")

    # Panda kirgan zahoti salomlashadi, ya'ni varaqda darhol o'sha
    # salomlashuvga mos javob boshlagichlari turadi (doimiy ro'yxat EMAS).
    page.locator("#vc-tip").click()
    expect(page.locator("#vc-hintBody")).to_contain_text("很高兴认识你")
    expect(page.locator("#vc-hintBody")).not_to_contain_text("请再说一遍")
    page.evaluate("VOICE.closeHints()")

    # Javobdan keyin takliflar YANGILANADI.
    page.locator("#vc-root .row .sq").first.click()
    page.locator("#vc-kbText").fill("你好")
    page.locator("#vc-kbSend").click()
    page.wait_for_timeout(500)

    page.locator("#vc-tip").click()
    body = page.locator("#vc-hintBody")
    # AI bergan takliflar chiqadi, doimiy ro'yxat EMAS.
    expect(body).to_contain_text("我很好")
    expect(body).to_contain_text("不太好")
    expect(body).not_to_contain_text("请再说一遍")
    # Dars so'zlari bloki joyida qoladi (layout o'zgarmadi).
    expect(body).to_contain_text("医院")

    # Taklif bosilishi bilan GAPGA aylanadi — klaviaturaga ko'chirilmaydi.
    page.locator('#vc-hintBody .hitem[data-zh="我很好"]').click()
    expect(page.locator("#vc-chat .msg.me").last).to_contain_text("我很好")


def test_ai_voice_hints_fall_back_when_the_model_sends_nothing(page):
    """AI taklif bermasa varaq bo'sh qolmaydi."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    _mock_voice_environment(page, start={
        "session_id": "sess-smoke",
        "remaining_limit": 1,
        "course_context": {"words": [], "review_words": []},
        "opening_message": {"chinese_reply": "你好！", "pinyin": "nǐ hǎo", "translation": "Salom!", "correction": None},
        "max_dialogs": 0,
    })

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("App.openVoiceCall()")
    page.locator("#vc-root .row .sq").first.click()
    page.locator("#vc-kbText").fill("你好")
    page.locator("#vc-kbSend").click()
    page.wait_for_timeout(500)
    page.locator("#vc-tip").click()
    expect(page.locator("#vc-hintBody .hitem")).not_to_have_count(0)


def test_ai_voice_greets_on_open_without_waiting_for_the_microphone(page):
    """Panda kirgan zahoti gapiradi.

    Ilgari sessiya faqat mikrofon bosilganda boshlanardi — o'quvchi ekranga
    kirib jim turgan pandani ko'rardi. Sabab: sessiya ochilishi bepul kunlik
    limitni yoqib yuborardi. Endi limit faqat gapirilganda yonadi.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    start_bodies = _mock_voice_environment(page)

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("App.openVoiceCall()")

    # Mikrofonga TEGILMAGAN holda salomlashuv chiqadi.
    expect(page.locator("#vc-chat .msg.ai")).to_contain_text("你好！")
    assert len(start_bodies) == 1, "ekran ochilishi bitta sessiya boshlashi kerak"


def test_ai_voice_fits_above_the_ios_keyboard(page):
    """Klaviatura ochilganda kiritish maydoni ko'rinib turishi kerak.

    iOS Telegram WebView'da klaviatura ochilganda `100dvh` KICHRAYMAYDI, ya'ni
    dock (klaviatura tugmasi + kiritish maydoni) klaviatura ostida qolib
    ketardi va chat kesilardi. `#secov` flex konteyner bo'lgani uchun faqat
    `height` berish ham yetmasdi — flex uni qayta cho'zib yuborardi.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    _mock_voice_environment(page)

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("App.openVoiceCall()")
    page.wait_for_timeout(300)

    def box():
        return page.evaluate(
            """() => ({
                root: Math.round(document.getElementById('vc-root').getBoundingClientRect().height),
                dock: Math.round(document.querySelector('#vc-root .dock').getBoundingClientRect().bottom),
            })"""
        )

    full = box()
    assert full["dock"] <= full["root"] + 1

    # Klaviatura ochilishini taqlid qilamiz: visualViewport pasayadi.
    page.evaluate(
        """() => {
            Object.defineProperty(window.visualViewport, 'height', {value: 420, configurable: true});
            window.visualViewport.dispatchEvent(new Event('resize'));
        }"""
    )
    page.wait_for_timeout(200)
    small = box()
    assert small["root"] == 420, small
    assert small["dock"] <= 421, f"kiritish maydoni klaviatura ostida qoldi: {small}"

    # Klaviatura yopilgach CSS'dagi to'liq balandlik qaytadi.
    page.evaluate(
        """() => {
            delete window.visualViewport.height;
            window.visualViewport.dispatchEvent(new Event('resize'));
        }"""
    )
    page.wait_for_timeout(200)
    assert box()["root"] == full["root"]


def test_ai_voice_a_hint_is_sent_at_once_without_opening_the_keyboard(page):
    """«Nima deyish?» dan tanlangan variant to'g'ridan-to'g'ri yuboriladi.

    Ilgari u klaviatura panelini ochib, matnni maydonga ko'chirardi va yana
    «yuborish» bosish kerak edi. Varaqning ma'nosi «nima deyishni bilmayapman»
    ekan, tanlash o'zi gap bo'lishi kerak.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    _mock_voice_environment(page)

    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("App.openVoiceCall()")
    page.wait_for_timeout(400)

    sent = []
    page.on("request", lambda r: sent.append(r.url) if "voice-practice/message" in r.url else None)

    # Klaviatura hech qachon ochilmagan holatda dars so'zini tanlaymiz.
    page.locator("#vc-tip").click()
    page.locator('#vc-hintBody .hitem[data-zh="医院"]').click()

    # Varaq yopiladi, gap chatga tushadi, klaviatura paneli YOPIQ qoladi.
    expect(page.locator("#vc-hintSheet")).not_to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#vc-chat .msg.me").last).to_contain_text("医院")
    expect(page.locator("#vc-kbPanel")).not_to_have_class(re.compile(r"\bon\b"))
    page.wait_for_timeout(500)
    assert sent, "tanlangan variant serverga yuborilishi kerak"


@pytest.mark.parametrize("grant", ["free", "subscription", "permanent"])
def test_hsk30_onboarding_requires_access_before_course_entry(page, grant):
    mock_telegram_ready(page)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    allowed = grant != "free"
    access = {"feature_enabled": True, "allowed": allowed,
              "paid_access": grant == "subscription", "permanently_unlocked": grant == "permanent"}
    tracks = {"ok": True, "active_track": "hsk30", "active_level": "nhsk1",
              "tracks": {"hsk30": {"level": "nhsk1", "live_levels": ["nhsk1"], "access": access}},
              "hsk30_unlock": {"payment_enabled": True, "price_tjs": 10, "price_display": "$1.08"},
              "hsk30_promo": {"eligible": False}}
    data = json.loads((STATIC_ROOT / "course_v3_data/nhsk1.json").read_text())
    data.update({"authenticated": True, "level": "nhsk1",
                 "user": {"name": "Learner", "language": "uz", "is_paid": grant == "subscription",
                          "onboarding_completed": True},
                 "lesson_limit": {"allowed": allowed, "hsk30_access": access},
                 "notify": {"enabled": True}})
    for unit in data["units"]:
        for lesson in unit["lessons"]:
            lesson["locked_premium"] = not allowed and lesson["n"] == 1
            lesson["status"] = "current" if allowed and lesson["n"] == 1 else "locked"
    sent = []
    page.route("**/api/**", lambda route: json_response(route, {"ok": True}))
    page.route("**/api/v3/course-tracks", lambda route: json_response(route, tracks))
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda route: json_response(
        route, data if allowed else {"ok": False, "error": "hsk30_unlock_required", "hsk30_access": access},
        status=200 if allowed else 403,
    ))

    def complete(route):
        sent.append(json.loads(route.request.post_data))
        json_response(route, {"ok": True, "level": "nhsk1", "lesson": 1, "tab": "course"})

    page.route("**/api/miniapp/onboarding", complete)
    page.goto(app_url("/course_v3_onboarding.html?lang=uz"), wait_until="networkidle")
    page.locator("#cta").click()
    expect(page.locator('.track-switch [data-track="hsk30"]')).to_have_attribute("aria-pressed", "true")
    page.locator("#cta").click()
    expect(page.locator('.lv[data-key="nhsk1"]')).to_contain_text("HSK 1")
    # NEW is reserved for rating; onboarding still verifies the HSK 3.0 band.
    expect(page.locator('.lv[data-key="nhsk1"]')).not_to_contain_text("NEW")
    page.locator("#cta").click()
    page.locator("#cta").click()
    page.wait_for_url(re.compile(r"course-v3\.html"), wait_until="networkidle")
    assert sent[0]["level"] == "nhsk1"
    query = parse_qs(urlparse(page.url).query)
    assert query["tab"] == ["course"] and "autostart" not in query and "lesson" not in query
    expect(page.locator("#s-course")).not_to_contain_text("Kursni bot ichidan oching")
    expect(page.locator("#paywall")).not_to_have_class(re.compile(r"\bon\b"))
    if allowed:
        expect(page.locator('#s-course .node[data-lesson-order="1"]')).to_be_visible()
        expect(page.locator("#sheet")).not_to_have_class(re.compile(r"\bon\b"))
        page.locator('#s-course .node[data-lesson-order="1"]').click()
        expect(page.locator("#sheet")).to_have_class(re.compile(r"\bon\b"))
        expect(page.locator("#sheet-body")).not_to_contain_text("$1.08")
    else:
        expect(page.locator('#s-course .node')).to_have_count(0)
        expect(page.locator("#sheet")).to_have_class(re.compile(r"\bon\b"))
        expect(page.locator("#sheet-body")).to_contain_text("$1.08")
        expect(page.locator("#sheet-body")).not_to_contain_text("Pro")
    assert errors == []


@pytest.mark.parametrize("status,error,auth_gate", [
    (403, "hsk30_disabled", False), (503, "map_load_failed", False), (401, "auth_required", True),
])
def test_course_map_startup_reports_correct_failure(page, status, error, auth_gate):
    mock_telegram_ready(page)
    page.route("**/api/v3/course-tracks", lambda route: json_response(route, {
        "ok": True, "tracks": {"hsk30": {"access": {"feature_enabled": False, "allowed": False}}},
    }))
    page.route(re.compile(r".*/api/v3/map(\?.*)?$"),
               lambda route: json_response(route, {"ok": False, "error": error}, status=status))
    page.goto(app_url("/course-v3.html?lang=uz&level=nhsk1&onboarded=1"), wait_until="networkidle")
    if auth_gate:
        expect(page.locator("#s-course")).to_contain_text("Kursni bot ichidan oching")
    elif status == 503:
        expect(page.locator("#s-course")).to_contain_text("Kurs yuklanmadi", timeout=7000)
        expect(page.get_by_role("button", name="Qayta urinish", exact=True)).to_be_visible()
    else:
        expect(page.locator("#sheet")).to_have_class(re.compile(r"\bon\b"))
    if not auth_gate:
        expect(page.locator("#s-course")).not_to_contain_text("Kursni bot ichidan oching")


@pytest.mark.parametrize("status", [200, 503])
def test_onboarding_hides_disabled_hsk30_even_with_saved_draft(page, status):
    mock_telegram_ready(page)
    page.add_init_script("""
        localStorage.setItem('hsk_v3_onb_track', 'hsk30');
        localStorage.setItem('hsk_v3_onb_level', 'nhsk2');
    """)
    page.route("**/api/v3/course-tracks", lambda route: json_response(route, {
        "ok": True,
        "tracks": {"hsk30": {"access": {"feature_enabled": False, "allowed": False}}},
        "hsk30_unlock": {"payment_enabled": True, "price_tjs": 10, "price_display": "$1.08"},
    }, status=status))
    page.goto(app_url("/course_v3_onboarding.html?lang=uz"), wait_until="networkidle")
    page.locator("#cta").click()
    expect(page.locator('.track-switch [data-track="hsk30"]')).not_to_be_visible()
    expect(page.locator('.track-switch [data-track="hsk20"]')).to_have_attribute("aria-pressed", "true")
    expect(page.locator('.book-preview img')).to_have_attribute("src", re.compile("hsk20-course-books"))
    expect(page.locator("#stage")).not_to_contain_text("$1.08")
    page.locator("#cta").click()
    expect(page.locator('.lv[data-key="beginner"]')).to_be_visible()
    expect(page.locator('.lv[data-key^="nhsk"]')).to_have_count(0)
    expect(page.locator(".new-tag")).to_have_count(0)


def test_onboarding_restores_enabled_hsk30_saved_draft(page):
    mock_telegram_ready(page)
    page.add_init_script("""
        localStorage.setItem('hsk_v3_onb_track', 'hsk30');
        localStorage.setItem('hsk_v3_onb_level', 'nhsk2');
    """)
    page.route("**/api/v3/course-tracks", lambda route: json_response(route, {
        "ok": True,
        "tracks": {"hsk30": {"live_levels": ["nhsk1", "nhsk2"],
                             "access": {"feature_enabled": True, "allowed": False}}},
    }))
    page.goto(app_url("/course_v3_onboarding.html?lang=uz"), wait_until="networkidle")
    page.locator("#cta").click()
    expect(page.locator('.track-switch [data-track="hsk30"]')).to_be_visible()
    expect(page.locator('.track-switch [data-track="hsk30"]')).to_have_attribute("aria-pressed", "true")
    page.locator("#cta").click()
    expect(page.locator('.lv[data-key="nhsk2"]')).to_have_attribute("aria-pressed", "true")

def test_liquid_glass_bottom_nav_renders_without_extra_stylesheet_request(page):
    """Mobile glass nav is visible, safe-area aware and retains tab navigation."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    extra_css_requests = []
    page.on(
        "request",
        lambda request: extra_css_requests.append(request.url)
        if "/liquid-glass-nav.css" in request.url else None,
    )
    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"),
        wait_until="networkidle",
    )
    nav = page.locator("#nav")
    expect(nav).to_be_visible()
    assert nav.locator("button").count() == 5
    assert extra_css_requests == []
    skin = nav.evaluate("""element => {
        const style = getComputedStyle(element);
        return {
            radius: style.borderTopLeftRadius,
            filter: style.backdropFilter || style.webkitBackdropFilter,
            bottom: style.bottom,
            lightBorder: style.borderTopColor,
        };
    }""")
    assert skin["radius"] == "28px"
    assert "blur(26px)" in skin["filter"]
    assert skin["bottom"] == "10px"
    box = nav.bounding_box()
    assert box is not None
    assert box["x"] >= 8
    assert box["x"] + box["width"] <= 382

    page.locator('#nav button[data-s="profile"]').click()
    expect(page.locator('#nav button[data-s="profile"]')).to_have_class(re.compile(r"\bon\b"))
    page.evaluate("document.documentElement.setAttribute('data-hsk-theme', 'dark')")
    dark_border = nav.evaluate("element => getComputedStyle(element).borderTopColor")
    assert dark_border != skin["lightBorder"]
    for width in (900, 916, 940, 1280):
        page.set_viewport_size({"width": width, "height": 900})
        desktop_box = nav.bounding_box()
        assert desktop_box is not None
        assert desktop_box["x"] >= 12, (width, desktop_box)
        assert desktop_box["x"] + desktop_box["width"] <= width - 12

def test_practice_tab_is_usable_during_unfinished_background_load(page):
    """A slow script or embedded resource may preload, but cannot gate Mashq."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    pending = []
    def hold_resource(route):
        pending.append(route)
    page.route(
        re.compile(r".*/(?:hsk-words\.js|lesson_gate\.js|hsk-lugat\.html|hsk-gaplar\.html)(?:\?.*)?$"),
        hold_resource,
    )
    page.goto(
        app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"),
        wait_until="networkidle",
    )
    page.locator('#nav button[data-s="mashq"]').click()
    expect(page.locator("#s-mashq")).to_be_visible()
    expect(page.locator("#m-dict")).to_be_visible()
    expect(page.locator("#m-ready-phrases")).to_be_visible()
    expect(page.locator("#m-pron")).to_be_visible()
    page.wait_for_timeout(3600)
    assert pending, "Preload requests should still be initiated in the background"
    expect(page.locator("#s-mashq")).to_be_visible()
    page.locator('#nav button[data-s="course"]').click()
    expect(page.locator("#s-course")).to_be_visible()
    for route in pending:
        try:
            route.abort()
        except Exception:
            pass


def test_desktop_course_modal_covers_full_viewport_and_mobile_keeps_bottom_sheet(page):
    """Desktop modal scrim covers both course columns, without changing mobile."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    mock_learning_audio(page)
    page.add_init_script("localStorage.setItem('hsk_v3_onb', '1');")
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    expect(page.locator("#s-course")).to_be_visible()

    # Desktop course grid must stop rendering when another tab is selected.
    page.set_viewport_size({"width": 1280, "height": 900})
    page.evaluate("App.show('mashq')")
    expect(page.locator("#s-mashq")).to_be_visible()
    expect(page.locator("#s-course")).to_be_hidden()
    page.evaluate("App.show('course')")
    expect(page.locator("#s-course")).to_be_visible()

    # A real lesson modal must cover both the 480px learning lane and side rail.
    page.evaluate("openLessonSheet(0)")
    sheet = page.locator("#sheet")
    expect(sheet).to_have_class(re.compile(r"\bon\b"))
    geometry = page.evaluate("""() => {
      const backdrop = document.querySelector('#sheet');
      const panel = backdrop.querySelector('.si');
      const shade = backdrop.getBoundingClientRect();
      const card = panel.getBoundingClientRect();
      return {viewportWidth:innerWidth,viewportHeight:innerHeight,
        shadeX:shade.x,shadeY:shade.y,shadeWidth:shade.width,shadeHeight:shade.height,
        cardWidth:card.width,cardCenterX:(card.left+card.right)/2,
        cardCenterY:(card.top+card.bottom)/2,cardBottom:card.bottom,
        align:getComputedStyle(backdrop).alignItems};
    }""")
    assert abs(geometry["shadeX"]) <= 1
    assert abs(geometry["shadeY"]) <= 1
    assert abs(geometry["shadeWidth"] - geometry["viewportWidth"]) <= 1
    assert abs(geometry["shadeHeight"] - geometry["viewportHeight"]) <= 1
    assert geometry["cardWidth"] <= 480
    assert abs(geometry["cardCenterX"] - 640) <= 2
    assert abs(geometry["cardCenterY"] - 450) <= 4
    assert geometry["cardBottom"] <= 900
    assert geometry["align"] == "center"

    # On mobile the established bottom sheet remains anchored to the bottom.
    page.set_viewport_size({"width": 390, "height": 844})
    mobile = page.evaluate("""() => {
      const b=document.querySelector('#sheet').getBoundingClientRect();
      const c=document.querySelector('#sheet .si').getBoundingClientRect();
      return {width:b.width,height:b.height,cardBottom:c.bottom,align:getComputedStyle(document.querySelector('#sheet')).alignItems};
    }""")
    assert abs(mobile["width"] - 390) <= 1
    # The CSS says `flex-end`; Chromium from Playwright 1.65 reports the
    # computed value as `flow-end`. Same layout: the card bottom check below
    # is what proves the sheet stays anchored.
    assert mobile["align"] in ("flex-end", "flow-end")
    assert abs(mobile["cardBottom"] - 844) <= 2
    page.evaluate("App.closeSheet()")
    expect(sheet).not_to_have_class(re.compile(r"\bon\b"))


def test_rating_pending_request_survives_render_all_without_duplicate_or_empty_rank(page):
    """A language re-render during a slow leaderboard cannot show an empty rank.

    The first request remains pending; another render must neither issue a
    second read nor replace the loading boundary with fake empty results.
    """
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    pending = []

    def hold_rating(route):
        pending.append(route)

    page.route("**/api/miniapp/gamification?*", hold_rating)
    page.add_init_script(
        "localStorage.setItem('hsk_v3_onb','1'); localStorage.setItem('hsk_v3_level','hsk1');"
    )
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.locator('#nav button[data-s="rating"]').click()
    expect(page.locator("#s-rating")).to_contain_text("…")
    page.wait_for_function("() => typeof ratingMeta !== 'undefined' && ratingMeta.loading === true")
    assert len(pending) == 1

    page.evaluate("App.setLang('ru')")
    expect(page.locator("#s-rating")).to_contain_text("…")
    assert len(pending) == 1, "re-render must deduplicate a pending rating API call"

    json_response(pending.pop(), {
        "ok": True, "league": "Bronze", "league_size": 1,
        "weekly_reset_seconds": 3600, "weekly_xp": 35,
        "xp": 60, "streak": 1,
        "leaderboard": [{"rank": 1, "name": "Pending learner",
                         "weekly_xp": 35, "xp": 60, "level": "hsk1", "me": True}],
    })
    expect(page.locator("#s-rating")).to_contain_text("Pending learner")
    assert page.evaluate("ratingMeta.loading") is None or page.evaluate("ratingMeta.loading") is False


def test_friends_pending_request_keeps_its_own_loading_boundary(page):
    """A slow referrals API cannot hide its own skeleton on a second render."""
    mock_price_preview(page)
    mock_telegram_ready(page)
    mock_course_map(page)
    pending = []
    page.route("**/api/v3/invite?*", lambda route: pending.append(route))
    page.add_init_script("localStorage.setItem('hsk_v3_onb','1')")
    page.goto(app_url("/course-v3.html?lang=uz&level=hsk1&onboarded=1"), wait_until="networkidle")
    page.evaluate("App.show('rating','friends')")
    page.wait_for_function("() => typeof referralMeta !== 'undefined' && referralMeta.loading === true")
    expect(page.locator("#s-rating")).to_contain_text("…")
    assert len(pending) == 1
    page.evaluate("App.setLang('ru')")
    expect(page.locator("#s-rating")).to_contain_text("…")
    assert len(pending) == 1
    json_response(pending.pop(), {"ok": True, "joined_count": 0, "active_count": 0,
                                   "required": 2, "referrals": []})
    page.wait_for_function("() => typeof referralMeta !== 'undefined' && !referralMeta.loading")
    expect(page.locator("#s-rating")).not_to_contain_text("…")
