"""ALR-31: the study time asked for in the app, over the three real transports."""
import hashlib
import hmac
import json
import os
import time as walltime
import unittest
from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.android_course import AndroidStudyPreferencesRequest, create_android_course_router
from app.api.miniapp_preferences import CoursePreferencesUpdate, create_miniapp_preferences_router
from app.api.pwa_auth import create_pwa_auth_router
from app.config import settings as app_settings
from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.desktop import DesktopDevice, DesktopSession
from app.db.models.smart_reminder import (
    SmartReminderAttempt, SmartReminderConsent, SmartReminderJob, SmartReminderPreference,
)
from app.db.models.user import User
from app.services import study_time
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.desktop_auth_service import DesktopAuthService
from app.services.pwa_auth_service import PWA_SESSION_COOKIE, PwaAuthService
from app.services.smart_reminder_policy_context import SmartReminderPolicyContextService
from app.services.smart_reminder_policy import APPROVED_HABIT_CALIBRATION, evaluate
from app.services.smart_reminder_preferences import SmartReminderActor
from app.services.study_time import StudyTimeChange, offered_clock
from tests.test_android_course_api import _isolate_analytics_sessions
from tests.test_pwa_browser_auth import settings, user

ORIGIN = "https://api.example.test"
ZONE = "Asia/Tashkent"  # UTC+5, no daylight saving
PG_URL = os.environ.get("SMART_REMINDER_TEST_DATABASE_URL", "")
COOKIE = "study-time-browser-cookie-" + "c" * 24
KEEP = {"mode": "keep", "time": "19:40", "timezone": ZONE, "place": "streak"}


class RuleTests(unittest.TestCase):
    def test_the_offer_is_the_lessons_time_rounded_down_and_silent_at_night(self):
        def at(hour, minute):
            return offered_clock(datetime(2026, 12, 22, hour, minute))

        self.assertEqual((at(19, 43), at(19, 40), at(4, 0), at(23, 59)), ("19:40", "19:40", "04:00", "23:50"))
        self.assertEqual((at(0, 0), at(3, 59)), (None, None))

    def test_a_time_needs_its_zone_and_the_other_modes_take_none(self):
        for body in ({"mode": "fixed", "time": "08:00"}, {"mode": "keep", "timezone": ZONE},
                     {"mode": "auto", "time": "08:00", "timezone": ZONE}, {"mode": "show", "timezone": ZONE},
                     {"mode": "fixed", "time": "24:00", "timezone": ZONE},
                     {"mode": "fixed", "time": "8:00", "timezone": ZONE},
                     {"mode": "fixed", "time": "08:00", "timezone": "Mars/Base"},
                     {"mode": "fixed", "time": "08:00", "timezone": "../../etc/passwd"},
                     {"mode": "lock", "time": "08:00", "timezone": ZONE},
                     {"mode": "auto", "user_id": 2}):
            for model in (CoursePreferencesUpdate, AndroidStudyPreferencesRequest):
                with self.subTest(body=body, model=model.__name__), self.assertRaises(ValidationError):
                    model.model_validate({"study_time": body})

    def test_a_study_time_alone_is_a_complete_request(self):
        for model in (CoursePreferencesUpdate, AndroidStudyPreferencesRequest):
            self.assertEqual(model.model_validate({"study_time": KEEP}).study_time.time, "19:40")


class StudyTimeChecks:
    postgres = False

    async def asyncSetUp(self):
        self.admin = None
        if self.postgres:
            url = make_url(PG_URL)
            if (url.drivername != "postgresql+asyncpg" or url.host not in {"127.0.0.1", "localhost", "::1"}
                    or not (url.database or "").startswith("smart_reminder_qa") or url.query):
                raise RuntimeError("Use a loopback disposable smart_reminder_qa database")
            self.schema = "study_time_" + uuid4().hex
            self.admin = create_async_engine(url)
            async with self.admin.begin() as connection:
                await connection.execute(text(f'CREATE SCHEMA "{self.schema}"'))
            self.engine = create_async_engine(url, connect_args={"server_settings": {"search_path": self.schema}})
        else:
            self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        _isolate_analytics_sessions(self, self.sessions)
        self.settings = settings()
        flag = patch.object(app_settings, "SMART_REMINDER_ENABLED", True)
        flag.start()
        self.addCleanup(flag.stop)
        now = datetime.now(timezone.utc)
        async with self.sessions() as session:
            session.add_all([user(1, 1001), user(2, 1002)])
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
            await session.commit()
        app = FastAPI()
        app.include_router(create_miniapp_preferences_router(session_factory=self.sessions, settings_obj=self.settings))
        app.include_router(create_pwa_auth_router(session_factory=self.sessions, settings_obj=self.settings,
                                                  bot=SimpleNamespace()))
        app.include_router(create_android_course_router(session_factory=self.sessions, settings_obj=self.settings))
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN)

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.engine.dispose()
        if self.admin is not None:
            async with self.admin.begin() as connection:
                await connection.execute(text(f'DROP SCHEMA "{self.schema}" CASCADE'))
            await self.admin.dispose()

    def telegram(self, *, uid=1001, age=0):
        params = {"auth_date": str(int(walltime.time()) - age), "user": json.dumps({"id": uid})}
        check = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
        key = hmac.new(b"WebAppData", self.settings.BOT_TOKEN.encode(), hashlib.sha256).digest()
        params["hash"] = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
        return {"X-Telegram-Init-Data": urlencode(params)}

    async def send(self, host, body, *, status=200, **kwargs):
        if host == "telegram":
            path, headers = "/api/v3/preferences", self.telegram(**kwargs)
        elif host == "pwa":
            path = "/api/v3/pwa/preferences"
            headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": self.csrf, "Cookie": f"{PWA_SESSION_COOKIE}={COOKIE}"}
        else:
            async with self.sessions() as session:
                token, _ = DesktopAuthService(session, self.settings)._access_token(
                    desktop_session=await session.get(DesktopSession, "android-session"),
                    device=await session.get(DesktopDevice, "android-1"))
            path, headers = "/api/v3/android/preferences/study", {"Authorization": "Bearer " + token}
        response = await self.client.post(path, headers=headers, json=body)
        self.assertEqual(response.status_code, status, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    async def choose(self, host, change, **kwargs):
        return (await self.send(host, {"study_time": change}, **kwargs)).get("study_time")

    async def preference(self, uid=1):
        async with self.sessions() as session:
            return await session.get(SmartReminderPreference, uid)

    async def award(self, day, ref, *, clock="19:43", uid=1):
        """One lesson completed at a local clock, with the offer the screen gets."""
        async with self.sessions() as session:
            person = await session.get(User, uid)
            local = datetime.combine(day, time.fromisoformat(clock))
            with patch.object(CourseGamificationService, "_local_day", return_value=day), \
                    patch.object(study_time, "local_now", return_value=local):
                snapshot = await CourseGamificationService(session).award(
                    person, activity_type="lesson", activity_ref=ref, base_xp=20)
            await session.commit()
            return snapshot["moment"]

    async def moment(self, day):
        async with self.sessions() as session:
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                return (await CourseGamificationService(session).snapshot(await session.get(User, 1)))["moment"]

    async def studied(self, *moments):
        """Corroborated lesson completions at the given instants."""
        async with self.sessions() as session:
            session.add(CourseProgress(user_id=1, level="hsk1", completed_lessons_count=len(moments),
                                       current_step="intro", waiting_for="none"))
            for order, at in enumerate(moments, 1):
                session.add(CourseXpEvent(
                    user_id=1, activity_type="lesson", activity_ref=f"v3-part:hsk1:{order}:complete", xp=25,
                    activity_date=at.date(), week_start=at.date() - timedelta(days=at.weekday()), created_at=at))
                session.add(CourseMiniAppEvent(
                    user_id=1, event_name="lesson_completed", source="course_v3", level="hsk1",
                    lesson_order=order, payload_json=json.dumps({"lesson_order": order}), created_at=at))
            await session.commit()

    async def policy_time(self):
        """The time the Smart policy itself would use, through its own loader."""
        now = datetime.now(timezone.utc)
        async with self.sessions() as session:
            context = await SmartReminderPolicyContextService(session).load(
                SmartReminderActor(1, "telegram", telegram_id=1001), observed_at=now,
                history_since=now - timedelta(days=7), expected_level="hsk1", personal_time=True)
        decision = evaluate(context, calibration=APPROVED_HABIT_CALIBRATION)
        return decision.time_source, decision.time_local

    DAY = date(2026, 12, 22)

    async def test_the_first_lesson_offers_its_own_time_until_a_time_is_known(self):
        moment = await self.award(self.DAY, "lesson:1")
        self.assertEqual((moment["trigger"], moment["study_time"]), ("first", {"time": "19:40"}))
        # The course map, later the same day and on another device, offers the same time.
        self.assertEqual((await self.moment(self.DAY))["study_time"], {"time": "19:40"})
        self.assertEqual(await self.choose("telegram", KEEP), {"mode": "auto", "source": "saved", "time": "19:40"})
        self.assertNotIn("study_time", await self.moment(self.DAY))

    async def test_a_lesson_after_midnight_offers_only_the_choice(self):
        self.assertEqual((await self.award(self.DAY, "lesson:1", clock="00:35"))["study_time"], {"time": None})

    async def test_no_offer_when_reminders_are_off_or_the_runtime_is_dormant(self):
        async with self.sessions() as session:
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            profile.notifications_enabled = False
            await session.commit()
        self.assertNotIn("study_time", await self.award(self.DAY, "lesson:1"))
        async with self.sessions() as session:
            (await session.get(CourseMiniAppProfile, (await session.scalar(select(CourseMiniAppProfile.id))))
             ).notifications_enabled = True
            session.add(SmartReminderPreference(user_id=1, master_enabled=False))
            await session.commit()
        self.assertNotIn("study_time", await self.moment(self.DAY))
        async with self.sessions() as session:
            await session.execute(update(SmartReminderPreference).values(master_enabled=None))
            await session.commit()
        self.assertIn("study_time", await self.moment(self.DAY))
        with patch.object(app_settings, "SMART_REMINDER_ENABLED", False):
            self.assertNotIn("study_time", await self.moment(self.DAY))

    async def test_the_bots_reminder_time_is_already_an_answer(self):
        async with self.sessions() as session:
            session.add(CourseProgress(user_id=1, level="hsk1", completed_lessons_count=0, current_step="intro",
                                       waiting_for="none", reminder_enabled=True, reminder_time=time(8, 0)))
            await session.commit()
        self.assertNotIn("study_time", await self.award(self.DAY, "lesson:1"))
        self.assertEqual(await self.choose("pwa", {"mode": "show"}), {"mode": "auto", "source": "saved", "time": "08:00"})
        self.assertIsNone(await self.preference())
        # A late press of the offered button does not replace it either.
        self.assertEqual((await self.choose("pwa", KEEP))["time"], "08:00")
        self.assertIsNone(await self.preference())

    async def test_every_client_saves_and_reads_the_same_account(self):
        self.assertEqual(await self.choose("telegram", {"mode": "show"}),
                         {"mode": "auto", "source": "default", "time": None})
        self.assertIsNone(await self.preference())
        for revision, (host, clock) in enumerate((("telegram", "08:00"), ("pwa", "13:00"), ("android", "22:00")), 2):
            fixed = {"mode": "fixed", "source": "fixed", "time": clock}
            self.assertEqual(await self.choose(host, {"mode": "fixed", "time": clock, "timezone": ZONE}), fixed)
            for reader in ("telegram", "pwa", "android"):
                self.assertEqual(await self.choose(reader, {"mode": "show"}), fixed)
            row = await self.preference()
            self.assertEqual((row.time_mode, row.manual_time_local, row.timezone_name, row.action_source),
                             ("manual_locked", time.fromisoformat(clock), ZONE, host))
            # The import and the choice are one revision; each later choice is one more.
            self.assertEqual(row.revision, revision - 1)
            # The same choice again changes nothing.
            await self.choose(host, {"mode": "fixed", "time": clock, "timezone": ZONE})
            self.assertEqual((await self.preference()).revision, revision - 1)
        self.assertIsNone(await self.preference(2))

    async def test_the_offered_time_never_replaces_a_fixed_one(self):
        await self.choose("android", {"mode": "fixed", "time": "08:00", "timezone": ZONE})
        self.assertEqual((await self.choose("telegram", KEEP))["time"], "08:00")
        row = await self.preference()
        self.assertEqual((row.legacy_time_local, row.revision), (None, 1))

    async def test_auto_returns_to_what_panda_knows(self):
        await self.choose("pwa", KEEP)
        await self.choose("pwa", {"mode": "fixed", "time": "08:00", "timezone": ZONE})
        self.assertEqual(await self.choose("pwa", {"mode": "auto"}),
                         {"mode": "auto", "source": "saved", "time": "19:40"})
        row = await self.preference()
        self.assertEqual((row.time_mode, row.manual_time_local, row.timezone_name), ("auto", None, ZONE))
        revision = row.revision
        await self.choose("pwa", {"mode": "auto"})
        self.assertEqual((await self.preference()).revision, revision)

    async def test_the_habit_replaces_the_kept_time_but_not_a_fixed_one(self):
        await self.choose("telegram", KEEP)
        self.assertEqual(await self.policy_time(), ("saved", time(19, 40)))
        # Two mornings around 07:30 in Tashkent.
        morning = datetime.now(timezone.utc).replace(hour=2, minute=30, second=0, microsecond=0)
        await self.studied(morning - timedelta(days=2), morning - timedelta(days=1))
        shown = await self.choose("telegram", {"mode": "show"})
        self.assertEqual(shown, {"mode": "auto", "source": "habit", "time": "07:30"})
        self.assertEqual(await self.policy_time(), ("habit", time(7, 30)))
        self.assertNotIn("study_time", await self.award(self.DAY, "lesson:9"))
        await self.choose("telegram", {"mode": "fixed", "time": "22:00", "timezone": ZONE})
        self.assertEqual(await self.policy_time(), ("manual", time(22, 0)))

    async def test_a_sparse_month_still_finds_an_older_habit(self):
        await self.choose("telegram", {"mode": "fixed", "time": "22:00", "timezone": ZONE})
        await self.choose("telegram", {"mode": "auto"})
        morning = datetime.now(timezone.utc).replace(hour=2, minute=30, second=0, microsecond=0)
        await self.studied(morning - timedelta(days=61), morning - timedelta(days=60))
        self.assertEqual((await self.choose("android", {"mode": "show"}))["source"], "habit")
        self.assertEqual((await self.policy_time())[0], "habit")

    async def test_a_choice_changes_no_consent_and_plans_no_send(self):
        for host, change in (("telegram", KEEP), ("pwa", {"mode": "fixed", "time": "08:00", "timezone": ZONE}),
                             ("android", {"mode": "auto"})):
            await self.choose(host, change)
        row = await self.preference()
        self.assertEqual((row.master_enabled, row.grant_epoch, row.channel_mode, row.quiet_start, row.pause_until),
                         (None, 0, "auto", None, None))
        async with self.sessions() as session:
            self.assertEqual((await session.scalars(select(SmartReminderConsent.id).where(
                SmartReminderConsent.source == "user_intent"))).all(), [])
            for model in (SmartReminderJob, SmartReminderAttempt):
                self.assertEqual((await session.scalars(select(model.id))).all(), [])

    async def test_a_stale_or_foreign_proof_changes_nothing(self):
        fixed = {"study_time": {"mode": "fixed", "time": "08:00", "timezone": ZONE}}
        await self.send("telegram", fixed, status=401, age=90000)
        self.assertIsNone(await self.preference())
        # Reading and the other settings keep today's rule.
        await self.send("telegram", {"study_time": {"mode": "show"}}, age=90000)
        await self.send("telegram", {"streak_target_days": 7}, age=90000)
        async with self.sessions() as session:
            await session.execute(update(DesktopSession).values(revoked_at=datetime.now(timezone.utc)))
            await session.commit()
        for host in ("pwa", "android"):
            await self.send(host, fixed, status=401)
        self.assertIsNone(await self.preference())

    async def test_a_refused_time_rolls_back_the_whole_request(self):
        await self.award(self.DAY, "lesson:1")
        async with self.sessions() as session:
            (await session.get(User, 1)).status = "paused_unknown"
            await session.commit()
        body = {"streak_target_days": 14, "study_time": KEEP}
        self.assertEqual((await self.send("telegram", body, status=403))["error"], "smart_account_state_unknown")
        async with self.sessions() as session:
            self.assertIsNone(await session.scalar(select(CourseMiniAppProfile.streak_target_days)))
        self.assertIsNone(await self.preference())

    async def test_what_is_measured(self):
        moment = await self.award(self.DAY, "lesson:1")
        with patch.object(CourseGamificationService, "_local_day", return_value=self.DAY):
            await self.send("pwa", {"moment": {"key": moment["key"], "action": "shown"}})
            await self.send("pwa", {"moment": {"key": moment["key"], "action": "close"}, "study_time": KEEP})
        await self.choose("pwa", KEEP)
        await self.choose("android", {"mode": "fixed", "time": "08:00", "timezone": ZONE})
        async with self.sessions() as session:
            rows = (await session.execute(select(CourseMiniAppEvent).where(CourseMiniAppEvent.event_name.in_(
                ("moment_shown", "moment_completed", "study_time_saved"))).order_by(CourseMiniAppEvent.id))).scalars()
            facts = [(row.user_id, row.event_name, json.loads(row.payload_json)) for row in rows]
        self.assertEqual(facts, [
            (1, "moment_shown", {"kind": "ignite", "trigger": "first", "ask_goal": True, "time_offer": True}),
            (1, "moment_completed", {"kind": "ignite", "action": "close", "goal": None}),
            (1, "study_time_saved", {"mode": "keep", "place": "streak", "time": "19:40"}),
            (1, "study_time_saved", {"mode": "fixed", "place": "settings", "time": "08:00"}),
        ])


class SQLiteStudyTimeTests(StudyTimeChecks, unittest.IsolatedAsyncioTestCase):
    pass


@unittest.skipUnless(PG_URL, "Set disposable loopback SMART_REMINDER_TEST_DATABASE_URL")
class PostgreSQLStudyTimeTests(StudyTimeChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
