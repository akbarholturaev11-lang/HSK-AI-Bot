"""The Pro offer centre: which door, whom, what — and nothing while it is closed."""
import hashlib
import hmac
import json
import re
import time as walltime
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api import lava_checkout
from app.api.android_course import create_android_course_router
from app.api.miniapp_entitlements import create_miniapp_entitlements_router
from app.api.miniapp_preferences import create_miniapp_preferences_router
from app.api.pwa_auth import create_pwa_auth_router
from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.desktop import DesktopDevice, DesktopSession
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services import pro_offer
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.desktop_auth_service import DesktopAuthService
from app.services.entitlements import actions
from app.services.entitlements.decision import LEGACY_LIMIT_ERROR
from app.services.entitlements.limits_config import ENTITLEMENT_LIMITS_KEY
from app.services.entitlements.state import EntitlementState
from app.services.pwa_auth_service import PWA_SESSION_COOKIE, PwaAuthService
from tests.test_android_course_api import _isolate_analytics_sessions
from tests.test_pwa_browser_auth import settings, user

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://api.example.test"
COOKIE = "pro-offer-browser-cookie-" + "c" * 24
RESET = "2026-12-24T00:00:00+05:00"

# Places that still open the Pro window by themselves. They move to the centre
# one by one (stage 4), so both lists may only get shorter.
WAITING_ACTIONS = {
    "ai.text", "ai.photo", "ai.voice", "speaking.session", "practice.recognition", "practice.memorize",
    "practice.pronunciation", "practice.placement", "practice.training_test", "practice.mistake_review",
    "study.quiz", "study.audio", "study.flashcard_translate",
}
WAITING_SOURCES = {
    "v3_pronunciation_limit", "v3_recognition_limit", "v3_memorize_limit", "v3_test_limit",
    "v3_mistake_review", "v3_voice_limit", "voice_limit", "practice_limit", "practice_placement",
    "practice_mock", "practice_mistakes", "recognition_limit", "pronunciation_limit",
    "v3_qa_limit",  # ai.text, asked about a line of Lenta
}
# Changing the moment of a door is the owner's decision.
MOMENTS = {"lesson_limit": "limit_reached", "lesson_icon": "locked_tap", "story_part": "limit_reached"}


def opened(**values):
    return SimpleNamespace(PRO_OFFER_DOORS="lesson_limit", PRO_OFFER_ALLOWLIST="", **values)


class RegistryTests(unittest.TestCase):
    def test_every_limited_action_has_a_door_or_waits_for_one(self):
        taken = {door.action for door in pro_offer.DOORS.values() if door.action}
        self.assertEqual(taken | WAITING_ACTIONS, set(actions.ACTIONS))
        self.assertFalse(taken & WAITING_ACTIONS, "a door took this action: shorten the waiting list")

    def test_every_place_that_opens_the_pro_window_has_a_door_or_waits_for_one(self):
        found = set()
        for page in [*ROOT.glob("app/static/*.html"), *ROOT.glob("app/static/course_v3_data/*.js")]:
            text = page.read_text(encoding="utf-8")
            found |= set(re.findall(r'openLimitPro\(\s*"([a-z0-9_]+)"', text))
            found |= set(re.findall(r"[?&]source=(v3_[a-z_]+)&", text))
        for screen in ROOT.glob("android/app/src/main/java/**/*.kt"):
            text = screen.read_text(encoding="utf-8")
            if "SectionLimitOverlay(" in text:
                found |= set(re.findall(r'"([a-z]+_limit|course_lesson_limit|practice_[a-z]+)"', text))
        doors = set().union(*(door.sources for door in pro_offer.DOORS.values()))
        self.assertGreater(len(found), 8)
        self.assertEqual(found - doors - WAITING_SOURCES - {"v3_voice", "v3_locked_lesson"}, set())
        self.assertFalse(doors & WAITING_SOURCES)
        self.assertLessEqual(WAITING_SOURCES, pro_offer.LIMIT_SOURCES)
        for key, door in pro_offer.DOORS.items():
            # The 20% offer belongs to a reached limit; every name is known to the Pro windows.
            at_limit = door.moment == pro_offer.LIMIT_REACHED
            self.assertEqual(door.sources & pro_offer.LIMIT_SOURCES, door.sources if at_limit else set(), key)
            self.assertLessEqual(door.sources, lava_checkout._PWA_INLINE_SOURCES | lava_checkout._ANDROID_INLINE_SOURCES)

    def test_every_door_is_complete_and_its_moment_is_the_approved_one(self):
        self.assertEqual({key: door.moment for key, door in pro_offer.DOORS.items()}, MOMENTS)
        for key, door in pro_offer.DOORS.items():
            self.assertLessEqual(len(key), 32)
            self.assertIn(door.free_path, {"wait", "practice"})
            self.assertTrue(door.back_to and door.clients and door.sources)
            self.assertNotIn(pro_offer.ANDROID_PLAY, door.clients)
            for language in ("uz", "ru", "tj"):
                messages = json.loads((ROOT / f"localization/ui/{language}/course.json").read_text())
                self.assertTrue(messages["messages"][door.benefit].strip(), (key, language))

    def test_no_text_promises_a_number_of_free_days(self):
        days = re.compile(r"(?<!\d)7[  ‑-]?(?:kun|дн|рӯз|бесплатн)", re.I)
        texts = [ROOT / f"localization/ui/{language}/{name}.json" for language in ("uz", "ru", "tj")
                 for name in ("bot", "course", "miniapp", "li_onboarding")]
        texts += [*ROOT.glob("localization/android/**/*.xml"), ROOT / "app/static/course-v3.html",
                  ROOT / "app/static/course_v3_data/ads.js"]
        found = [f"{path.relative_to(ROOT)}: {line.strip()[:80]}" for path in texts
                 for line in re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S).splitlines()
                 if days.search(line) and re.search(r"trial|bepul|бесплат|ройгон", line, re.I)]
        self.assertEqual(found, [], "the owner sets the length of the free Pro in the admin")


class RuleTests(unittest.IsolatedAsyncioTestCase):
    def test_who_gets_what(self):
        def answer(state, unused):
            return pro_offer.decide(state=state, trial_unused=unused)

        for state in (EntitlementState.PRO_ACTIVE, EntitlementState.TEMP_ACCESS, EntitlementState.BLOCKED):
            self.assertEqual((answer(state, True), answer(state, False)), ("none", "none"))
        self.assertEqual(answer(EntitlementState.FREE, True), "trial")
        self.assertEqual(answer(EntitlementState.FREE, False), "price")
        self.assertEqual(answer(EntitlementState.TRIAL_ACTIVE, False), "price")

    def test_the_switch_and_the_test_list(self):
        closed = SimpleNamespace(PRO_OFFER_DOORS="", PRO_OFFER_ALLOWLIST=" 7, 8")
        self.assertEqual([pro_offer.is_open(closed, uid) for uid in (7, 8, 9)], [True, True, False])
        self.assertTrue(pro_offer.is_open(opened(), 9))
        self.assertFalse(pro_offer.is_open(opened(), 9, "no_such_door"))
        self.assertFalse(pro_offer.is_open(SimpleNamespace(), 7))

    def test_play_offers_pro_only_in_the_four_countries(self):
        free = User(id=5, telegram_id=1, status="free", payment_status="none")
        paid = User(id=6, telegram_id=2, status="active", payment_status="approved",
                    end_date=datetime.now(timezone.utc) + timedelta(days=9))

        def button(zone, learner=free, client=pro_offer.ANDROID_PLAY,
                   flags=SimpleNamespace(PRO_OFFER_DOORS="play_button")):
            return pro_offer.play_opens_browser(flags, learner, client, zone)

        for zone in ("Asia/Dushanbe", "Asia/Tashkent", "Asia/Samarkand", "Europe/Moscow", "Asia/Vladivostok",
                     "Asia/Shanghai", "Asia/Urumqi"):
            self.assertTrue(button(zone), zone)
        for zone in ("Asia/Almaty", "Europe/Kiev", "Europe/Istanbul", "America/New_York", "Asia/Hong_Kong", "UTC", ""):
            self.assertFalse(button(zone), zone)
        self.assertFalse(button("Asia/Tashkent", learner=paid))
        self.assertFalse(button("Asia/Tashkent", client=pro_offer.ANDROID_DIRECT))
        self.assertFalse(button("Asia/Tashkent", flags=opened()), "the limit window alone does not open it")

    async def test_an_unknown_reason_or_a_failed_decision_leaves_the_refusal_alone(self):
        learner = User(id=5, telegram_id=1)
        for status in ({"allowed": True, "error": None}, {"allowed": False, "error": "hsk30_unlock_required"}):
            before = dict(status)
            await pro_offer.attach(None, opened(), learner, status, "lesson_limit", client=pro_offer.PWA)
            self.assertEqual(status, before)
        refusal = {"allowed": False, "error": LEGACY_LIMIT_ERROR, "state": "FREE", "reset_at": RESET}
        with patch.object(pro_offer, "trial_unused", side_effect=RuntimeError("db")), \
                patch("app.services.monitoring.backend.report_server_failure") as report, \
                self.assertLogs("app.services.pro_offer", "ERROR"):
            await pro_offer.attach(None, opened(), learner, refusal, "lesson_limit", client=pro_offer.PWA)
        self.assertNotIn("offer", refusal)
        report.assert_called_once_with("lessons", "server_exception", "pro_offer")


class OfferTransportTests(unittest.IsolatedAsyncioTestCase):
    """The three real transports over one database."""

    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        _isolate_analytics_sessions(self, self.sessions)
        self.settings = settings()
        self.settings.PRO_OFFER_DOORS, self.settings.PRO_OFFER_ALLOWLIST = "lesson_limit", ""
        now = datetime.now(timezone.utc)
        async with self.sessions() as session:
            session.add(user(1, 1001))
            await session.flush()
            for kind in ("android", "pwa"):
                session.add(DesktopDevice(id=f"{kind}-1", user_id=1, telegram_id=1001 if kind == "android" else None,
                                          installation_key_hash=f"synthetic-{kind}", platform=kind, app_version="qa"))
            await session.flush()
            auth = PwaAuthService(session, self.settings)
            session.add_all([
                DesktopSession(id="android-session", device_id="android-1", refresh_token_hash="synthetic-android",
                               expires_at=now + timedelta(days=1)),
                DesktopSession(id="pwa-session", device_id="pwa-1",
                               refresh_token_hash=auth.desktop._hash("pwa-cookie", COOKIE),
                               expires_at=now + timedelta(days=1))])
            self.csrf = auth.csrf(COOKIE)
            self.bearer, _ = DesktopAuthService(session, self.settings)._access_token(
                desktop_session=await session.get(DesktopSession, "android-session"),
                device=await session.get(DesktopDevice, "android-1"))
            await session.commit()
        app = FastAPI()
        for create in (create_miniapp_preferences_router, create_miniapp_entitlements_router,
                       create_android_course_router):
            app.include_router(create(session_factory=self.sessions, settings_obj=self.settings))
        app.include_router(create_pwa_auth_router(session_factory=self.sessions, settings_obj=self.settings,
                                                  bot=SimpleNamespace()))
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN)

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.engine.dispose()

    def headers(self, host):
        if host == "telegram":
            params = {"auth_date": str(int(walltime.time())), "user": json.dumps({"id": 1001})}
            check = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
            key = hmac.new(b"WebAppData", self.settings.BOT_TOKEN.encode(), hashlib.sha256).digest()
            params["hash"] = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
            return {"X-Telegram-Init-Data": urlencode(params)}
        if host == "pwa":
            return {"Origin": ORIGIN, "X-HSK-PWA-CSRF": self.csrf, "Cookie": f"{PWA_SESSION_COOKIE}={COOKIE}"}
        return {"Authorization": "Bearer " + self.bearer, "X-HSK-Android-Channel": host,
                "X-HSK-Time-Zone": "Asia/Tashkent"}

    async def events(self):
        async with self.sessions() as session:
            return (await session.scalars(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name.like("pro_offer%")).order_by(CourseMiniAppEvent.id))).all()

    async def report(self, host, **change):
        path = {"telegram": "/api/v3/preferences", "pwa": "/api/v3/pwa/preferences"}.get(
            host, "/api/v3/android/preferences/study")
        body = {"door": "lesson_limit", "offer": "trial", "action": "shown", **change}
        return await self.client.post(path, headers=self.headers(host), json={"pro_offer": body})

    async def test_each_client_is_counted_once_a_day_for_each_answer(self):
        for host in ("telegram", "pwa", "direct"):
            for action in ("shown", "shown", "later"):
                response = await self.report(host, action=action)
                self.assertEqual(response.status_code, 200, response.text)
        rows = [(row.event_name, json.loads(row.payload_json) if isinstance(getattr(row, "payload_json", None), str)
                 else row.payload_json) for row in await self.events()]
        self.assertEqual(len(rows), 6)
        self.assertEqual([payload["client"] for _, payload in rows],
                         ["telegram", "telegram", "pwa", "pwa", "android_direct", "android_direct"])
        self.assertEqual({name for name, _ in rows}, {"pro_offer_shown", "pro_offer_answered"})
        self.assertEqual(rows[1][1]["action"], "later")
        self.assertEqual({payload["moment"] for _, payload in rows}, {"limit_reached"})

    async def test_a_closed_unknown_or_broken_report_writes_nothing(self):
        self.assertEqual((await self.report("pwa", door="made_up")).status_code, 200)
        self.assertEqual((await self.report("pwa", offer="gift")).status_code, 422)
        self.assertEqual((await self.report("pwa", user_id=2)).status_code, 422)
        self.settings.PRO_OFFER_DOORS = ""
        self.assertEqual((await self.report("pwa")).status_code, 200)
        self.assertEqual(await self.events(), [])

    async def test_the_crown_counts_lessons_and_offers_only_when_tapped(self):
        async def lessons(client=pro_offer.PWA, **change):
            status = {"allowed": True, "error": None, "state": "FREE", "limit": 2, "remaining": 1, "reset_at": None, **change}
            async with self.sessions() as session:
                await pro_offer.attach_lessons(session, self.settings, await session.get(User, 1), status,
                                               client=client, practice_open=True)
            return status.get("icon"), status.get("offer")

        spent = {"allowed": False, "error": LEGACY_LIMIT_ERROR, "remaining": 0, "reset_at": RESET}
        self.assertEqual(await lessons(), (None, None))  # its own switch is closed
        self.settings.PRO_OFFER_DOORS = "lesson_limit,lesson_icon"
        self.assertEqual(await lessons(), (True, {
            "door": "lesson_icon", "offer": "trial", "opens_at": None, "free_path": "wait", "back_to": "course",
            "practice": True, "left": 1}))
        icon, offer = await lessons(**spent)
        self.assertEqual((icon, offer["door"], "left" in offer), (True, "lesson_limit", False))
        self.assertEqual(await lessons(remaining=None, limit=None, state="PRO_ACTIVE"), (None, None))
        self.assertEqual(await lessons(allowed=False, error="hsk30_unlock_required"), (None, None))
        self.assertEqual(await lessons(pro_offer.ANDROID_PLAY), (True, None))  # Play sees how many are left
        async with self.sessions() as session:
            self.assertFalse(await pro_offer.discount_allowed(session, self.settings, await session.get(User, 1),
                                                             "v3_lesson_icon"))

    async def attach(self, status=None):
        status = status or {"allowed": False, "error": LEGACY_LIMIT_ERROR, "state": "FREE", "reset_at": RESET}
        statements = []

        def count(_conn, _cursor, statement, *_):
            statements.append(statement)

        async with self.sessions() as session:
            learner = await session.get(User, 1)
            event.listen(self.engine.sync_engine, "before_cursor_execute", count)
            try:
                await pro_offer.attach(session, self.settings, learner, status, "lesson_limit",
                                       client=pro_offer.PWA, practice_open=True)
            finally:
                event.remove(self.engine.sync_engine, "before_cursor_execute", count)
        return status.get("offer"), len(statements)

    async def test_the_offer_and_what_it_costs(self):
        offer, reads = await self.attach()
        self.assertEqual(offer, {"door": "lesson_limit", "offer": "trial", "opens_at": RESET, "free_path": "wait",
                                 "back_to": "lesson", "practice": True})
        self.assertLessEqual(reads, 3)
        async with self.sessions() as session:
            (await session.get(User, 1)).trial_used = True
            await session.commit()
        offer, _ = await self.attach()
        self.assertEqual(offer["offer"], "price")
        self.settings.PRO_OFFER_DOORS = ""
        self.assertEqual(await self.attach(), (None, 0))

    async def test_the_discount_belongs_to_a_limit_and_waits_for_the_free_pro(self):
        async def allowed(source):
            async with self.sessions() as session:
                return await pro_offer.discount_allowed(session, self.settings, await session.get(User, 1), source)

        self.assertFalse(await allowed("v3_locked_lesson"))  # the free Pro is still unused
        async with self.sessions() as session:
            (await session.get(User, 1)).trial_used = True
            await session.commit()
        self.assertEqual([await allowed(source) for source in
                          ("v3_locked_lesson", "course_limit", "profile_subscription", None)],
                         [True, True, False, False])
        self.settings.PRO_OFFER_DOORS = ""
        self.assertTrue(await allowed("profile_subscription"))

    async def test_the_free_pro_remembers_its_door_only_while_it_is_open(self):
        response = await self.client.post("/api/v3/trial/start", json={},
                                          headers={**self.headers("telegram"), "X-HSK-Offer-Door": "lesson_limit"})
        self.assertEqual(response.status_code, 200, response.text)
        async with self.sessions() as session:
            self.assertEqual((await session.get(User, 1)).pro_trial_source, "lesson_limit")
        self.assertEqual(pro_offer.trial_source(self.settings, 1, "x' OR 1", "miniapp_trial"), "miniapp_trial")
        self.settings.PRO_OFFER_DOORS = ""
        self.assertEqual(pro_offer.trial_source(self.settings, 1, "lesson_limit", "miniapp_trial"), "miniapp_trial")

    async def test_the_android_map_gives_direct_an_offer_and_play_a_button(self):
        async with self.sessions() as session:
            await CourseMiniAppProfileService(session).get_or_create(1)
            await session.commit()

        async def course(host, **change):
            headers = {**self.headers(host), **change}
            response = await self.client.get("/api/v3/android/course/map?tz=300",
                                             headers={k: v for k, v in headers.items() if v is not None})
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()

        self.assertNotIn("pro_in_browser", await course("play"))  # the limit window alone does not open it
        self.settings.PRO_OFFER_DOORS = "lesson_limit,play_button"
        self.assertIs((await course("play")).get("pro_in_browser"), True)
        for data in (await course("direct"), await course("play", **{"X-HSK-Time-Zone": "Asia/Almaty"}),
                     await course("play", **{"X-HSK-Time-Zone": None}),
                     await course("direct", **{"X-HSK-Android-Channel": None})):
            self.assertNotIn("pro_in_browser", data)
            self.assertNotIn("offer", data["lesson_limit"])
        async with self.sessions() as session:
            await BotSettingRepository(session).set(ENTITLEMENT_LIMITS_KEY, json.dumps({
                "version": 1, "plans": {"FREE": {"lesson.start": {"limit": 0, "window": "daily"}}}}))
            await session.commit()
        spent = (await course("direct"))["lesson_limit"]
        self.assertEqual((spent["allowed"], spent["offer"]["offer"]), (False, "trial"))
        self.assertIn("practice", spent["offer"])
        self.assertNotIn("offer", (await course("play"))["lesson_limit"])
        for host, path in (("telegram", "/api/v3/lesson/start"), ("pwa", "/api/v3/pwa/lesson/start")):
            refused = await self.client.post(path, headers=self.headers(host), json={"level": "hsk1", "lesson_id": 1})
            self.assertEqual(refused.json()["offer"]["offer"], "trial", (host, refused.text))
        self.settings.PRO_OFFER_DOORS = ""
        self.assertNotIn("pro_in_browser", await course("play"))
        self.assertNotIn("offer", (await course("direct"))["lesson_limit"])


if __name__ == "__main__":
    unittest.main()
