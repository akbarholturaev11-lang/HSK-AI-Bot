"""Regression coverage for the Android Course v3 adapter.

The point of these tests is that Android reuses the desktop course rules
exactly, with one deliberate difference: its own analytics and dedupe
namespace. So they check both that Android behaves like desktop where it must,
and that the two namespaces cannot contaminate each other.
"""

import json
import tempfile
import time as time_module
import unittest
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api import android_course
from app.api.android_course import create_android_course_router
from app.db.base import Base
from app.db.models.conversion_funnel_event import ConversionFunnelEvent
from app.services.course_v3_dictionary import (
    dictionary_for_language,
    dictionary_version,
)
from app.db.models.course_lessons import CourseLesson
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_mistake import CourseMistake
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.smart_reminder import SmartReminderPreference
from app.db.models.user import User
from app.repositories.course_progress_repo import CourseProgressRepository
from app.services.android_course_service import AndroidCourseService, with_android_card_count
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.course_access_policy_service import (
    COURSE_ACCESS_MODE_ADS,
    COURSE_ACCESS_POLICY_KEY,
    CourseAccessPolicyService,
)
from app.services.course_miniapp_access_service import (
    COURSE_DAILY_EVENT_NAME,
    FREE_COURSE_LESSONS_PER_LEVEL,
    CourseMiniAppAccessService,
    free_course_parts_for_level,
)
from app.repositories.user_repo import UserRepository
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_gamification_service import CourseGamificationService
from app.services.learning_signals import LearningSignalsService
from app.services.desktop_auth_service import DesktopAuthService
from app.services.entitlements import actions as A
from app.services.entitlements.limits_config import LimitConfigService
from app.services.hsk30_feature_service import Hsk30FeatureService
from app.services.desktop_course_service import (
    DesktopCourseError,
    DesktopCourseService,
)


def _settings():
    return SimpleNamespace(
        DESKTOP_AUTH_SIGNING_SECRET="android-course-test-secret-" + "x" * 40,
        DESKTOP_AUTH_LINK_TTL_SECONDS=600,
        DESKTOP_AUTH_ACCESS_TTL_SECONDS=900,
        DESKTOP_AUTH_REFRESH_TTL_DAYS=30,
        BOT_USERNAME="pomp_test_bot",
    )


def _user(user_id: int, telegram_id: int, name: str, *, level: str = "hsk1") -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=user_id,
        telegram_id=telegram_id,
        full_name=name,
        language="uz",
        level=level,
        learning_mode="course",
        voice_mode="none",
        status="free",
        payment_status="none",
        question_limit=5,
        questions_used=0,
        bonus_questions=0,
        bonus_questions_used=0,
        discount_referral_count=0,
        discount_eligible=False,
        discount_used=False,
        daily_practice_streak=0,
        created_at=now,
        last_active_at=now,
    )


def _isolate_analytics_sessions(test_case, sessions):
    # These writers open their own sessions outside the injected request session.
    for target in (
        "app.services.conversion_funnel_service.async_session_maker",
        "app.services.entitlements.shadow.async_session_maker",
    ):
        analytics_sessions = patch(target, sessions)
        analytics_sessions.start()
        test_case.addCleanup(analytics_sessions.stop)


class AndroidCourseNamespaceTests(unittest.TestCase):
    def test_android_reuses_the_desktop_rules_with_its_own_namespace(self):
        # Subclassing, not copying: every course rule stays in one place.
        self.assertTrue(issubclass(AndroidCourseService, DesktopCourseService))
        self.assertEqual("android", AndroidCourseService.CLIENT_NAMESPACE)
        self.assertEqual("desktop", DesktopCourseService.CLIENT_NAMESPACE)


    def test_onboarding_result_autostarts_the_server_selected_lesson(self):
        main = Path(
            "android/app/src/main/java/com/pomp/hskai/MainActivity.kt"
        ).read_text(encoding="utf-8")
        foundation = Path(
            "android/app/src/main/java/com/pomp/hskai/feature/foundation/FoundationActivity.kt"
        ).read_text(encoding="utf-8")
        self.assertIn("onboardingAutoStartHandled", main)
        self.assertIn("onboardingLaunch.lesson?.takeIf", main)
        self.assertIn("launchLesson(candidate)", main)
        self.assertIn("widgetOfferHandled", main)
        self.assertIn("widgetPlacedNotice", main)
        self.assertIn("FoundationActivity.intent(context, map.cardShell)", main)
        self.assertIn("Intent(context, FoundationActivity::class.java)", foundation)
        self.assertIn(
            "DeepLinkRouter.uriFor(AppDestination.CurrentLesson)",
            foundation,
        )


class AndroidCourseServiceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            poolclass=StaticPool,
        )
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        _isolate_analytics_sessions(self, self.sessions)
        async with self.sessions() as session:
            session.add(_user(1, 1001, "Account A"))
            await session.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _token(self, session, *, platform="android", installation="i" * 48):
        auth = DesktopAuthService(session, _settings())
        started = await auth.start_link(
            platform=platform,
            app_version="1.0.0",
            installation_key=installation,
        )
        await auth.approve_link(
            display_code=started["display_code"],
            telegram_id=1001,
        )
        linked = await auth.poll_link(
            link_request_id=started["link_request_id"],
            polling_secret=started["polling_secret"],
        )
        return linked["access_token"]

    async def _completed_count(self, session):
        progress = await CourseProgressRepository(session).get_by_user_id(1)
        return int(progress.completed_lessons_count or 0)

    async def test_study_preferences_save_the_streak_goal_and_moment_report(self):
        """ALR-16/17 Android parity: the same goal and once-only report as the Mini App."""
        from app.db.models.course_miniapp_profile import CourseMiniAppProfile
        from app.services import course_moments

        async with self.sessions() as session:
            token = await self._token(session)
            service = CourseMiniAppProfileService(session)
            profile = await service.get_or_create(1)
            before = (profile.goal, profile.daily_minutes, profile.preferred_focus)
            course_moments._store(profile, {"pending": {
                "key": "ignite:2026-12-15", "trigger": "comeback", "previous_streak": 9, "ask_goal": True}})
            await session.commit()
            android = AndroidCourseService(session, _settings())
            shown = await android.set_study_preferences(
                token, moment=SimpleNamespace(key="ignite:2026-12-15", action="shown"))
            chosen = await android.set_study_preferences(
                token, streak_target_days=30,
                moment=SimpleNamespace(key="ignite:2026-12-15", action="goal"))
            # A repeated report is recorded once.
            await android.set_study_preferences(
                token, moment=SimpleNamespace(key="ignite:2026-12-15", action="goal"))
            # A stale or foreign key changes nothing and is not an error.
            await android.set_study_preferences(
                token, moment=SimpleNamespace(key="ignite:2026-12-01", action="shown"))
            saved = (await session.execute(select(CourseMiniAppProfile))).scalar_one()
            events = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name.in_(("moment_shown", "moment_completed")))
                .order_by(CourseMiniAppEvent.id))).scalars().all()

        self.assertIsNone(shown["streak_target_days"])
        self.assertEqual(30, chosen["streak_target_days"])
        self.assertEqual(30, saved.streak_target_days)
        # Only the streak goal and the report: the study answers are untouched.
        self.assertEqual(before, (saved.goal, saved.daily_minutes, saved.preferred_focus))
        self.assertEqual(
            [("moment_shown", {"kind": "ignite", "trigger": "comeback", "ask_goal": True}),
             ("moment_completed", {"kind": "ignite", "action": "goal", "goal": 30})],
            [(e.event_name, json.loads(e.payload_json)) for e in events])
        self.assertTrue(all(e.user_id == 1 for e in events))
        self.assertIsNone(course_moments.pending_moment(saved, datetime(2026, 12, 15).date()))

    async def test_map_carries_the_pending_moment_like_the_mini_app(self):
        """T2: the Android course home reads the same pending moment as the Mini App map."""
        from app.services import course_moments

        async with self.sessions() as session:
            token = await self._token(session)
            android = AndroidCourseService(session, _settings())
            before = await android.course_map(token)
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            today = before["progress"]["local_date"]
            course_moments._store(profile, {"pending": {
                "key": "ignite:" + today, "trigger": "first", "previous_streak": 0, "ask_goal": True}})
            await session.commit()
            after = await android.course_map(token)

        self.assertIsNone(before["progress"]["moment"])
        moment = after["progress"]["moment"]
        self.assertEqual(("ignite", "ignite:" + today, "first"), (moment["kind"], moment["key"], moment["trigger"]))
        self.assertEqual({"7": 35, "14": 140, "30": 210, "50": 350}, moment["goal"]["xp"])
        self.assertTrue(after["bot_username"])

    async def test_map_says_friends_only_when_they_are_open_for_the_learner(self):
        async with self.sessions() as session:
            token = await self._token(session)
            closed = await AndroidCourseService(session, _settings()).course_map(token)
            settings = _settings()
            settings.COURSE_FRIENDS_ALLOWLIST = "1"
            tester = await AndroidCourseService(session, settings).course_map(token)
        self.assertNotIn("friends", closed)
        self.assertIs(tester["friends"], True)

    async def test_study_preferences_refuse_an_unknown_streak_goal(self):
        async with self.sessions() as session:
            token = await self._token(session)
            with self.assertRaises(DesktopCourseError) as raised:
                await AndroidCourseService(session, _settings()).set_study_preferences(
                    token, streak_target_days=21)
        self.assertEqual(422, raised.exception.status_code)

    async def test_track_switch_records_analytics_for_the_authenticated_user(self):
        async with self.sessions() as session:
            token = await self._token(session)
            await AndroidCourseService(session, _settings()).switch_course_track(
                token, target_track="hsk20", level="hsk2",
            )
            event = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "course_track_switched",
            ))).scalar_one()
            self.assertEqual((1, 1001), (event.user_id, event.telegram_id))
            self.assertEqual("android_course_track", event.source)
            self.assertEqual("hsk2", event.level)

    async def test_promo_shown_records_analytics_for_the_authenticated_user(self):
        async with self.sessions() as session:
            token = await self._token(session)
            with patch(
                "app.services.android_course_service.Hsk30PromoService.mark_shown",
                new=AsyncMock(return_value={"recorded": True, "shown_count": 1}),
            ):
                await AndroidCourseService(session, _settings()).mark_hsk30_promo_shown(token)
            event = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "hsk30_promo_shown",
            ))).scalar_one()
            self.assertEqual((1, 1001), (event.user_id, event.telegram_id))
            self.assertEqual({"shown_count": 1}, json.loads(event.payload_json))

    @staticmethod
    def _flatten(data):
        return [lesson for unit in data["units"] for lesson in unit["lessons"]]

    async def _lesson_limit(self, session, limit, window="daily"):
        """Bepul dars chegarasi — admin panelidagi sozlama.

        Xarita endi "shu daraja uchun N ta bepul qism" degan qattiq qoidaga
        emas, aynan shu sozlamaga tayanadi.
        """
        config = LimitConfigService(session)
        payload = (await config.get_config()).public_payload()
        payload["plans"]["FREE"][A.LESSON_START] = {"limit": limit, "window": window}
        await config.save_config(payload)
        await session.commit()

    async def test_map_carries_the_widget_looks_and_the_unlock_report(self):
        """ALR-22: the widget's unlocked looks reach the Android map, and the
        unlock screen reports through the study preferences call once."""
        from app.services import course_moments
        from app.services.course_gamification_service import CourseGamificationService

        async with self.sessions() as session:
            token = await self._token(session)
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            course_moments._store(profile, {"widget": {"n": 3, "new": 6, "got": {"6": "2026-12-16"}}})
            await session.commit()
            android = AndroidCourseService(session, _settings())
            day = datetime(2026, 12, 16).date()
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                before = await android.course_map(token)
                await android.set_study_preferences(
                    token, moment=SimpleNamespace(key="widget-look:2026-12-16:6", action="shown"))
                after = await android.course_map(token)

        self.assertEqual({"unlocked": 3, "total": 20, "open": {"4": None, "5": None, "6": "2026-12-16"},
                          "newest": 6, "newest_day": "2026-12-16", "moment_key": "widget-look:2026-12-16:6"},
                         before["progress"]["widget_looks"])
        self.assertIsNone(before["progress"]["widget_special"])
        self.assertIsNone(after["progress"]["widget_looks"]["moment_key"])

    async def test_map_carries_the_card_look_only_while_its_switch_is_on(self):
        async with self.sessions() as session:
            token = await self._token(session)
            settings = _settings()
            settings.COURSE_CARD_SHELL_ENABLED = True
            on = await AndroidCourseService(session, settings).course_map(token)
            settings.COURSE_CARD_SHELL_ROLLOUT_PERCENT = 0
            off = await AndroidCourseService(session, settings).course_map(token)
        self.assertEqual(2, on["card_shell"])
        self.assertEqual({"n": 0, "best": 0}, on["run"])
        self.assertNotIn("card_shell", off)
        # Without it an app reports no run, so an older server never sees one.
        self.assertNotIn("run", off)

    async def test_map_carries_the_home_presence_switch_and_calendar(self):
        """Home presence: the dynamic icon stays off unless this learner is allowlisted."""
        async with self.sessions() as session:
            token = await self._token(session)
            off = await AndroidCourseService(session, _settings()).course_map(token)
            listed = SimpleNamespace(**vars(_settings()), ANDROID_DYNAMIC_APP_ICON_ENABLED=True,
                                     ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS="7, 1")
            on = await AndroidCourseService(session, listed).course_map(token)
            other = SimpleNamespace(**vars(listed) | {"ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS": "7"})
            not_listed = await AndroidCourseService(session, other).course_map(token)
            flag_off = SimpleNamespace(**vars(listed) | {"ANDROID_DYNAMIC_APP_ICON_ENABLED": False,
                                                         "ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS": "*"})
            switched_off = await AndroidCourseService(session, flag_off).course_map(token)

        # The server's own time, so that a phone with a wrong clock still knows the hour.
        self.assertAlmostEqual(time_module.time() * 1000, off["home_presence"].pop("server_time_ms"), delta=60_000)
        on["home_presence"].pop("server_time_ms")
        self.assertEqual({"version": 1, "dynamic_icon": False, "countdown": False, "rest": None}, off["home_presence"])
        self.assertEqual({"version": 1, "dynamic_icon": True, "countdown": False, "rest": None}, on["home_presence"])
        self.assertFalse(not_listed["home_presence"]["dynamic_icon"])
        self.assertFalse(switched_off["home_presence"]["dynamic_icon"])
        self.assertEqual(5, len(off["progress"]["recent_days"]))
        self.assertEqual(off["progress"]["local_date"], off["progress"]["recent_days"][-1]["date"])

    async def test_map_opens_the_streak_countdown_only_for_a_listed_learner(self):
        """Streak countdown: flag and allowlist first, then the learner's own rest and quiet time."""
        listed = SimpleNamespace(**vars(_settings()), ANDROID_STREAK_COUNTDOWN_ENABLED=True,
                                 ANDROID_STREAK_COUNTDOWN_ALLOWED_USERS="7, 1")
        other = SimpleNamespace(**vars(listed) | {"ANDROID_STREAK_COUNTDOWN_ALLOWED_USERS": "7"})
        async with self.sessions() as session:
            token = await self._token(session)

            async def countdown(settings):
                return (await AndroidCourseService(session, settings).course_map(token))["home_presence"]["countdown"]

            self.assertFalse(await countdown(other))
            self.assertTrue(await countdown(listed))
            await session.merge(SmartReminderPreference(user_id=1, quiet_start=time(22), quiet_end=time(7)))
            await session.commit()
            self.assertFalse(await countdown(listed))
            # The phone keeps the same quiet time for the whole day.
            told = (await AndroidCourseService(session, listed).course_map(token))["home_presence"]["rest"]
            self.assertEqual({"pause_until_ms": None, "quiet_start": "22:00", "quiet_end": "07:00"}, told)

    async def test_map_returns_canonical_progress_and_server_access_state(self):
        async with self.sessions() as session:
            token = await self._token(session)
            await self._lesson_limit(session, 2)
            data = await AndroidCourseService(session, _settings()).course_map(token)

        self.assertTrue(data["ok"])
        self.assertNotIn("card_shell", data)
        self.assertEqual("hsk1", data["level"])
        self.assertEqual(0, data["progress"]["completed"])
        self.assertFalse(data["user"]["is_paid"])

        lessons = self._flatten(data)
        # Course v3 is split into mini-parts; the client must never hardcode
        # this count, so the map is the only source of truth.
        self.assertEqual(63, len(lessons))

        # Lesson 1 is the current one and the daily allowance is untouched.
        self.assertEqual("current", lessons[0]["status"])
        self.assertTrue(lessons[0]["completion_allowed"])
        self.assertTrue(data["lesson_limit"]["allowed"])
        self.assertEqual(2, data["lesson_limit"]["limit"])

        # Everything ahead of the learner is locked by progress, not payment.
        for index in (1, 2, 3):
            self.assertEqual("locked", lessons[index]["status"])
            self.assertFalse(lessons[index]["completion_allowed"])
            self.assertEqual(
                "course_lesson_not_unlocked",
                lessons[index]["completion_error"],
            )
            self.assertNotIn("locked_premium", lessons[index])
            self.assertNotIn("preview_half", lessons[index])

    async def test_hsk30_new_badge_reaches_map_and_onboarding(self):
        async with self.sessions() as session:
            token = await self._token(session)
            feature = Hsk30FeatureService(session)
            await feature.set_enabled(True)
            await session.commit()

            service = AndroidCourseService(session, _settings())
            course_map = await service.course_map(token)
            onboarding = await service.onboarding_status(token)

        self.assertTrue(course_map["hsk30"]["new_badge"]["is_new"])
        self.assertTrue(onboarding["hsk30"]["new_badge"]["is_new"])
        self.assertIsNotNone(course_map["hsk30"]["new_badge"]["new_until"])

    async def test_free_user_can_select_hsk30_n3_but_content_stays_locked(self):
        async with self.sessions() as session:
            token = await self._token(session)
            feature = Hsk30FeatureService(session)
            await feature.set_enabled(True)
            await feature.set_live_levels(["nhsk1", "nhsk2", "nhsk3"])
            await session.commit()

            service = AndroidCourseService(session, _settings())
            switched = await service.switch_course_track(
                token,
                target_track="hsk30",
                level="nhsk3",
            )
            course_map = await service.course_map(token)

            self.assertEqual("hsk30", switched["active_track"])
            self.assertEqual("nhsk3", switched["active_level"])
            self.assertFalse(switched["tracks"]["hsk30"]["access"]["allowed"])
            self.assertEqual("nhsk3", course_map["level"])
            self.assertEqual("hsk30", course_map["hsk30"]["active_track"])
            self.assertFalse(course_map["hsk30"]["access"]["allowed"])
            self.assertFalse(course_map["lesson_limit"]["allowed"])
            self.assertEqual(
                "hsk30_unlock_required",
                course_map["lesson_limit"]["error"],
            )

            with self.assertRaises(DesktopCourseError) as ctx:
                await service.lesson(token, lesson_order=1)
            self.assertEqual("hsk30_unlock_required", ctx.exception.code)
            with self.assertRaises(DesktopCourseError) as quiz:
                await service.skip_test_questions(token, lesson_order=4)
            self.assertEqual("hsk30_unlock_required", quiz.exception.code)
            with self.assertRaises(DesktopCourseError) as unlock:
                await service.unlock_lesson(token, lesson_order=4, score=100)
            self.assertEqual("hsk30_unlock_required", unlock.exception.code)

    async def test_a_spent_allowance_blocks_access_but_keeps_the_current_marker(self):
        """Qulf endi darajaga emas, adminning chegarasiga bog'liq.

        Ilgari bu yerda "bepul qismlar tugadi" degan qattiq chegara bor edi va
        undan keyingi dars YARIM ko'rinardi. Endi bitta qoida: kunlik chegara
        tugasa kirish yopiladi; joriy dars belgisi saqlanadi.
        """
        async with self.sessions() as session:
            token = await self._token(session)
            await self._lesson_limit(session, 2)
            service = AndroidCourseService(session, _settings())
            for order in (1, 2):
                await service.complete(
                    token,
                    lesson_order=order,
                    event_id=f"android:reach{order:031d}",
                )
            lessons = self._flatten(await service.course_map(token))

        for index in (0, 1):
            self.assertEqual("done", lessons[index]["status"])
            self.assertTrue(lessons[index]["completion_allowed"])

        current = lessons[2]
        self.assertEqual("current", current["status"])
        self.assertTrue(current["locked_premium"])
        self.assertFalse(current["completion_allowed"])
        self.assertEqual("free_feature_limit_reached", current["completion_error"])
        self.assertNotIn("preview_half", current)

    async def test_raising_the_admin_limit_opens_the_lesson_again(self):
        async with self.sessions() as session:
            token = await self._token(session)
            await self._lesson_limit(session, 1)
            service = AndroidCourseService(session, _settings())
            await service.complete(
                token, lesson_order=1, event_id="android:" + "a" * 31
            )

            blocked = self._flatten(await service.course_map(token))[1]
            self.assertFalse(blocked["completion_allowed"])

            await self._lesson_limit(session, 5)
            opened = self._flatten(await service.course_map(token))[1]

        self.assertEqual("current", opened["status"])
        self.assertTrue(opened["completion_allowed"])
        self.assertNotIn("locked_premium", opened)

    async def test_a_checkpoints_closing_questions_are_in_the_card_total(self):
        """HSK 1 part 3 is the only lesson with an exit ticket. The app counts its
        three questions too and refused the whole lesson on any other total."""
        async with self.sessions() as session:
            token = await self._token(session)
            await self._lesson_limit(session, 9)
            service = AndroidCourseService(session, _settings())
            for order in (1, 2):
                await service.complete(token, lesson_order=order, event_id=f"android:ticket{order:030d}")
            result = await service.lesson(token, lesson_order=3)

        sections = sum(len(section["cards"]) for section in result["lesson"]["sections"])
        self.assertEqual((11, 3), (sections, len(result["lesson"]["exit_ticket"]["cards"])))
        self.assertEqual((14, 14), (result["total_cards"], result["preview_card_limit"]))
        self.assertTrue(result["completion_allowed"])

    def test_every_lesson_tells_android_the_cards_it_parses(self):
        """The same sum as `CourseContentContractTest` checks against the app's parser."""
        files = sorted(Path("app/static/course_v3_data").glob("*hsk*/lesson_*.json"))
        self.assertGreater(len(files), 700)
        for path in files:
            lesson = json.loads(path.read_text(encoding="utf-8"))
            expected = sum(len(section["cards"]) for section in lesson["sections"])
            expected += len((lesson.get("exit_ticket") or {}).get("cards", []))
            answer = with_android_card_count({"lesson": lesson, "total_cards": 0})
            self.assertEqual((expected, expected), (answer["total_cards"], answer["preview_card_limit"]), path)

    async def test_utc_plus_zero_timezone_is_stored_not_swallowed(self):
        async with self.sessions() as session:
            token = await self._token(session)
            await AndroidCourseService(session, _settings()).course_map(
                token,
                timezone_offset_minutes=0,
            )
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            self.assertEqual(0, int(profile.timezone_offset_minutes or 0))

    async def test_completion_is_idempotent_and_awards_progress_once(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())
            event_id = "android:0d1f2e3a4b5c6d7e8f90a1b2c3d4e5f6"

            first = await service.complete(token, lesson_order=1, event_id=event_id)
            self.assertTrue(first["ok"])
            self.assertEqual(1, first["completed_lesson"])
            self.assertNotIn("duplicate", first)
            self.assertEqual(1, await self._completed_count(session))

            # A retried request (flaky network, process death) must return the
            # stored result rather than advancing progress a second time.
            retry = await service.complete(token, lesson_order=1, event_id=event_id)
            self.assertTrue(retry["duplicate"])
            self.assertEqual(
                first["completed_lessons_count"],
                retry["completed_lessons_count"],
            )
            self.assertEqual(1, await self._completed_count(session))

    async def test_completion_uses_an_android_dedupe_namespace(self):
        async with self.sessions() as session:
            token = await self._token(session)
            event_id = "android:0d1f2e3a4b5c6d7e8f90a1b2c3d4e5f6"
            await AndroidCourseService(session, _settings()).complete(
                token,
                lesson_order=1,
                event_id=event_id,
            )
            recorded = (
                await session.execute(
                    select(CourseMiniAppEvent).where(
                        CourseMiniAppEvent.event_name == "lesson_completed",
                    )
                )
            ).scalars().all()

        self.assertEqual(1, len(recorded))
        event = recorded[0]
        self.assertEqual(f"android-course-complete:{event_id}", event.dedupe_key)
        self.assertEqual("android_course", event.source)
        # Never counted as a desktop completion.
        self.assertNotIn("desktop", str(event.dedupe_key))
        self.assertNotIn("desktop", str(event.source))

    async def test_android_and_desktop_completions_do_not_collide(self):
        """The same event id from two clients must stay two separate records."""

        async with self.sessions() as session:
            android_token = await self._token(session, platform="android")
            desktop_token = await self._token(
                session,
                platform="macos",
                installation="d" * 48,
            )
            shared_event_id = "shared:0d1f2e3a4b5c6d7e8f90a1b2c3d4e5f6"

            await AndroidCourseService(session, _settings()).complete(
                android_token,
                lesson_order=1,
                event_id=shared_event_id,
            )
            # Desktop reuses the same id; it must not be treated as a duplicate
            # of the Android one, and it must not be rejected as a conflict.
            desktop_result = await DesktopCourseService(session, _settings()).complete(
                desktop_token,
                lesson_order=2,
                event_id=shared_event_id,
            )
            self.assertTrue(desktop_result["ok"])
            self.assertNotIn("duplicate", desktop_result)

            keys = sorted(
                (
                    await session.execute(
                        select(CourseMiniAppEvent.dedupe_key).where(
                            CourseMiniAppEvent.event_name == "lesson_completed",
                        )
                    )
                ).scalars().all()
            )

        self.assertEqual(
            [
                f"android-course-complete:{shared_event_id}",
                f"desktop-course-complete:{shared_event_id}",
            ],
            keys,
        )

    async def test_a_spent_allowance_cannot_complete_the_next_lesson(self):
        async with self.sessions() as session:
            token = await self._token(session)
            await self._lesson_limit(session, 2)
            service = AndroidCourseService(session, _settings())
            for order in (1, 2):
                await service.complete(
                    token,
                    lesson_order=order,
                    event_id=f"android:free{order:032d}",
                )

            with self.assertRaises(DesktopCourseError) as blocked:
                await service.complete(
                    token,
                    lesson_order=3,
                    event_id="android:spent" + "0" * 27,
                )
            self.assertEqual(403, blocked.exception.status_code)
            self.assertEqual("free_feature_limit_reached", blocked.exception.code)
            # Rad etilgan urinish progressni SURMAYDI.
            self.assertEqual(2, await self._completed_count(session))

        async with self.sessions() as session:
            events = (await session.execute(
                select(ConversionFunnelEvent).where(
                    ConversionFunnelEvent.event_name == "limit_hit"
                )
            )).scalars().all()
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].user_id, 1)
        self.assertEqual(events[0].telegram_id, 1001)
        self.assertEqual(json.loads(events[0].payload_json)["action"], A.LESSON_START)

    async def test_skip_questions_are_read_only_and_keep_the_actual_lesson_locked(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())

            quiz = await service.skip_test_questions(token, lesson_order=4)

            self.assertEqual({"ok", "level", "lesson_order", "questions"}, set(quiz))
            self.assertEqual("hsk1", quiz["level"])
            self.assertEqual(4, quiz["lesson_order"])
            self.assertTrue(quiz["questions"])
            self.assertIsNone(await CourseProgressRepository(session).get_by_user_id(1))
            events = (await session.execute(select(CourseMiniAppEvent))).scalars().all()
            self.assertFalse(any(event.event_name in {
                COURSE_DAILY_EVENT_NAME, "lesson_completed", "test_completed",
            } for event in events))
            source = json.loads(Path("app/static/course_v3_data/hsk1/lesson_04.json").read_text())
            for question in quiz["questions"]:
                ref = question["material_ref"].split(":")
                self.assertEqual(["lesson", "hsk1", "4", "section"], ref[:4])
                section_no, card_no = int(ref[4]), int(ref[6])
                if section_no == 99:
                    card = source["exit_ticket"]["cards"][card_no - 1]
                else:
                    section = next(
                        section for index, section in enumerate(source["sections"], start=1)
                        if int(section.get("section_no") or index) == section_no
                    )
                    card = section["cards"][card_no - 1]
                self.assertEqual(card, question["card"])
            with self.assertRaises(DesktopCourseError) as locked:
                await service.lesson(token, lesson_order=4)
            self.assertEqual("course_lesson_not_unlocked", locked.exception.code)
            with self.assertRaises(DesktopCourseError) as completion:
                await service.complete(token, lesson_order=4, event_id="android:" + "q" * 32)
            self.assertEqual("course_lesson_not_unlocked", completion.exception.code)
            self.assertEqual(0, await self._completed_count(session))

    async def test_skip_test_refuses_later_parts_without_progress_or_events(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())
            for order in (2, 3, 5, 7, 9):
                with self.subTest(order=order):
                    with self.assertRaises(DesktopCourseError) as quiz:
                        await service.skip_test_questions(token, lesson_order=order)
                    self.assertEqual("course_lesson_not_unlocked", quiz.exception.code)
                    with self.assertRaises(DesktopCourseError) as unlock:
                        await service.unlock_lesson(token, lesson_order=order, score=100)
                    self.assertEqual("course_lesson_not_unlocked", unlock.exception.code)
            self.assertIsNone(await CourseProgressRepository(session).get_by_user_id(1))
            events = (await session.execute(select(CourseMiniAppEvent))).scalars().all()
            self.assertFalse(any(event.event_name in {
                COURSE_DAILY_EVENT_NAME, "lesson_completed", "test_completed",
            } for event in events))

    async def test_skip_questions_do_not_spend_a_lesson_start(self):
        async with self.sessions() as session:
            token = await self._token(session)
            await self._lesson_limit(session, 1)
            service = AndroidCourseService(session, _settings())
            await service.skip_test_questions(token, lesson_order=4)
            await service.skip_test_questions(token, lesson_order=4)
            course_map = await service.course_map(token)
            self.assertEqual(1, course_map["lesson_limit"]["remaining"])
            await service.lesson(token, lesson_order=1)
            with self.assertRaises(DesktopCourseError) as spent:
                await service.skip_test_questions(token, lesson_order=4)
            self.assertEqual("free_feature_limit_reached", spent.exception.code)

    async def test_corrupt_lesson_cannot_become_an_empty_skip_test(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())
            for source in (
                {"level": "hsk1", "lesson_id": 4, "sections": []},
                {"lesson_id": 4, "sections": [{"cards": [{"type": "pronunciation"}]}]},
                {"level": "hsk1", "lesson_id": 5, "sections": [{"cards": [{"type": "pronunciation"}]}]},
            ):
                with self.subTest(source=source), patch.object(service, "_read_json", return_value=source):
                    with self.assertRaises(DesktopCourseError) as invalid:
                        await service.skip_test_questions(token, lesson_order=4)
                    self.assertEqual("course_lesson_load_failed", invalid.exception.code)
                    self.assertEqual(500, invalid.exception.status_code)
            self.assertIsNone(await CourseProgressRepository(session).get_by_user_id(1))

    async def test_old_quiz_cannot_unlock_the_new_band_after_a_track_change(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())
            quiz = await service.skip_test_questions(token, lesson_order=4)
            await service.switch_course_track(token, target_track="hsk20", level="hsk2")
            with self.assertRaises(DesktopCourseError) as stale:
                await service.unlock_lesson(token, lesson_order=4, score=100, expected_level=quiz["level"])
            self.assertEqual("course_context_changed", stale.exception.code)
            self.assertEqual(409, stale.exception.status_code)
            progress = await CourseProgressRepository(session).get_by_user_id(1)
            self.assertEqual("hsk2", progress.level)
            self.assertEqual(0, progress.completed_lessons_count)
            tests = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "test_completed",
            ))).scalars().all()
            self.assertFalse(tests)

    async def test_locked_user_read_refreshes_cached_level_before_quiz_precondition(self):
        async with self.sessions() as old_session, self.sessions() as switch_session:
            token = await self._token(old_session)
            old_service = AndroidCourseService(old_session, _settings())
            await old_service.skip_test_questions(token, lesson_order=4)
            await old_session.commit()
            # Keep the authenticated old User in SQLAlchemy's identity map.
            old_context = await old_service._context(token)
            self.assertEqual("hsk1", old_context.user.level)
            await AndroidCourseService(switch_session, _settings()).switch_course_track(
                token, target_track="hsk20", level="hsk2",
            )
            self.assertEqual("hsk1", old_context.user.level)
            with self.assertRaises(DesktopCourseError) as stale:
                await old_service.unlock_lesson(token, lesson_order=4, score=100, expected_level="hsk1")
            self.assertEqual("course_context_changed", stale.exception.code)
            self.assertEqual("hsk2", old_context.user.level)
            progress = await CourseProgressRepository(old_session).get_by_user_id(1)
            self.assertEqual("hsk2", progress.level)
            self.assertEqual(0, progress.completed_lessons_count)

    async def test_the_skip_test_opens_a_locked_lesson(self):
        """The Mini App's skip-ahead test, reachable from the native client.

        A locked lesson was simply dead on Android: the map offered no way in
        and the service had no route to open one. The rule that matters is what
        it does to progress — everything before the unlocked lesson counts as
        behind the learner, which is what puts the lesson itself in reach.
        """
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())

            result = await service.unlock_lesson(token, lesson_order=4, score=80)

            self.assertTrue(result["ok"])
            self.assertEqual(4, result["lesson_order"])
            self.assertEqual(3, result["completed_lessons_count"])
            self.assertEqual(3, await self._completed_count(session))

    async def test_a_weak_skip_test_still_opens_the_lesson(self):
        """A low score is recorded, not judged.

        The Mini App asks the learner to confirm and then opens the lesson
        anyway. Refusing on the server would only teach people to retake the
        test until it passed, and the client already owns that conversation.
        """
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())

            result = await service.unlock_lesson(token, lesson_order=4, score=20)

            self.assertTrue(result["ok"])
            self.assertEqual(3, await self._completed_count(session))

    async def test_the_skip_test_never_walks_progress_backwards(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())
            await service.unlock_lesson(token, lesson_order=6, score=90)

            await service.unlock_lesson(token, lesson_order=4, score=90)

            self.assertEqual(5, await self._completed_count(session))

    async def test_a_spent_allowance_closes_the_skip_test(self):
        """The one way this could have become a paywall bypass.

        The next lesson is already refused when the daily allowance is spent.
        If the skip test stayed open it would hand the learner the lesson after
        that one instead, which is the same door with a longer walk.
        """
        async with self.sessions() as session:
            token = await self._token(session)
            await self._lesson_limit(session, 2)
            service = AndroidCourseService(session, _settings())
            for order in (1, 2):
                await service.complete(
                    token,
                    lesson_order=order,
                    event_id=f"android:skip{order:032d}",
                )

            with self.assertRaises(DesktopCourseError) as blocked:
                await service.unlock_lesson(token, lesson_order=6, score=100)

            self.assertEqual(403, blocked.exception.status_code)
            self.assertEqual("free_feature_limit_reached", blocked.exception.code)
            self.assertEqual(2, await self._completed_count(session))
            with self.assertRaises(DesktopCourseError) as preview:
                await service.skip_test_questions(token, lesson_order=6)
            self.assertEqual("free_feature_limit_reached", preview.exception.code)

    async def test_the_skip_test_refuses_a_lesson_outside_the_band(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())

            with self.assertRaises(DesktopCourseError) as missing:
                await service.unlock_lesson(token, lesson_order=499, score=100)

            self.assertEqual(404, missing.exception.status_code)
            # The refusal lands before any progress row is written, so there is
            # nothing to count — that absence is the assertion.
            self.assertIsNone(
                await CourseProgressRepository(session).get_by_user_id(1)
            )
            with self.assertRaises(DesktopCourseError) as questions:
                await service.skip_test_questions(token, lesson_order=499)
            self.assertEqual(404, questions.exception.status_code)

    async def _starts(self, session, name="android_lesson_started"):
        return (await session.execute(select(CourseMiniAppEvent).where(
            CourseMiniAppEvent.event_name == name))).scalars().all()

    async def test_an_opened_lesson_records_one_tagged_server_start_per_day(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())
            for _ in range(2):
                self.assertTrue((await service.lesson(token, lesson_order=1))["ok"])
            starts = await self._starts(session)
            reminder_starts = await self._starts(session, "lesson_started")

        self.assertEqual(1, len(starts))
        start = starts[0]
        self.assertEqual((1, 1001, "android_course", "hsk1", 1),
                         (start.user_id, start.telegram_id, start.source, start.level, start.lesson_order))
        self.assertEqual({"client": "android"}, json.loads(start.payload_json))
        day = datetime.now(timezone.utc).date().isoformat()
        self.assertEqual(f"android-lesson-start:hsk1:1:{day}", start.dedupe_key)
        # The D1 recovery and unfinished-lesson reminders read lesson_started.
        self.assertEqual([], reminder_starts)

    async def test_a_refused_lesson_records_no_start(self):
        async with self.sessions() as session:
            token = await self._token(session)
            with self.assertRaises(DesktopCourseError):
                await AndroidCourseService(session, _settings()).lesson(token, lesson_order=2)
            self.assertEqual([], await self._starts(session))

    async def test_a_failed_start_write_still_returns_the_lesson(self):
        async with self.sessions() as session:
            token = await self._token(session)
            with patch("app.services.android_course_service.CourseMiniAppAnalyticsService") as analytics, \
                    self.assertLogs("app.services.android_course_service", level="ERROR"):
                analytics.return_value.record_server_event = AsyncMock(side_effect=RuntimeError("down"))
                lesson = await AndroidCourseService(session, _settings()).lesson(token, lesson_order=1)
            self.assertTrue(lesson["ok"])
            self.assertTrue(lesson["lesson"]["sections"])
            self.assertEqual([], await self._starts(session))

    async def test_desktop_lessons_record_no_start(self):
        async with self.sessions() as session:
            token = await self._token(session, platform="macos", installation="m" * 48)
            await DesktopCourseService(session, _settings()).lesson(token, lesson_order=1)
            self.assertEqual([], await self._starts(session))

    async def test_lesson_payload_matches_the_checked_in_material(self):
        async with self.sessions() as session:
            token = await self._token(session)
            lesson = await AndroidCourseService(session, _settings()).lesson(
                token,
                lesson_order=1,
            )

        self.assertTrue(lesson["ok"])
        sections = lesson["lesson"]["sections"]
        self.assertTrue(sections)
        # Section metadata has no `type`; the renderer keys off section_purpose.
        for section in sections:
            self.assertIn("section_no", section)
            self.assertIn("section_purpose", section)
            self.assertNotIn("type", section)


    async def test_lesson_plan_is_absent_while_the_flag_is_off(self):
        async with self.sessions() as session:
            token = await self._token(session)
            lesson = await AndroidCourseService(session, _settings()).lesson(token, lesson_order=1)
        self.assertNotIn("lesson_plan", lesson["lesson"])

    async def test_lesson_plan_follows_the_onboarding_length(self):
        from app.db.models.course_miniapp_profile import CourseMiniAppProfile

        settings = _settings()
        settings.COURSE_LESSON_PLAN_ENABLED = True
        settings.COURSE_LESSON_PLAN_ROLLOUT_PERCENT = 100
        settings.COURSE_LESSON_PLAN_ALLOWLIST = ""
        async with self.sessions() as session:
            session.add(CourseMiniAppProfile(user_id=1, goal="travel", daily_minutes=5))
            await session.commit()
            token = await self._token(session)
            lesson = await AndroidCourseService(session, settings).lesson(token, lesson_order=1)
        plan = lesson["lesson"]["lesson_plan"]
        self.assertEqual(plan["version"], 1)
        self.assertEqual(plan["daily_minutes"], 5)
        self.assertTrue(plan["omit"])
        # 1-qismda hali o'rganilgan so'z yo'q — rasmli deck ham yo'q.
        self.assertNotIn("picture_review", plan)


    async def test_learning_loop_admission_runs_only_for_a_declared_capability(self):
        # 3.4: the Android lesson read hands the same read-only admission to
        # the planner as Telegram/PWA; an undeclared client never asks for it.
        settings = _settings()
        settings.COURSE_LESSON_PLAN_ENABLED = True
        settings.COURSE_LESSON_PLAN_ROLLOUT_PERCENT = 100
        settings.COURSE_LESSON_PLAN_ALLOWLIST = ""
        marker = object()
        seen = []

        async def admission(session, user, **values):
            seen.append((user.id, values))
            return marker

        async def plan(session, settings_obj, **values):
            seen.append(("plan", values["learning_loop"]))
            return {"version": 1, "omit": []}

        with patch("app.services.course_exercise_receipt_service.learning_loop_lesson_context", admission), \
                patch("app.services.android_course_service.lesson_plan_for", plan):
            async with self.sessions() as session:
                token = await self._token(session)
                service = AndroidCourseService(session, settings)
                await service.lesson(token, lesson_order=1)
                self.assertEqual([("plan", None)], seen)
                seen.clear()
                result = await service.lesson(token, lesson_order=1, learning_loop_capability="learning_loop_v1")
        self.assertEqual((1, {"level": "hsk1", "lesson_order": 1, "capability": "learning_loop_v1"}), seen[0])
        self.assertEqual(("plan", marker), seen[1])
        self.assertEqual({"version": 1, "omit": []}, result["lesson"]["lesson_plan"])


class AndroidLessonAdGateTests(unittest.IsolatedAsyncioTestCase):
    """A watched ad opens a premium lesson — but only a real, recorded one.

    The Mini App has offered this since the admin gained an "ads" mode; the
    native clients only ever saw a flat lock, because the map never said an ad
    could open the lesson and the service had no way to accept the proof.

    What is worth pinning is the shape of the proof: the server's own record of
    a completed view, bound to this user, this lesson and the last hour. A
    reference the client invents opens nothing.
    """

    async def asyncSetUp(self):
        self.engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            poolclass=StaticPool,
        )
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        _isolate_analytics_sessions(self, self.sessions)
        async with self.sessions() as session:
            session.add(_user(1, 1001, "Ads mode"))
            await session.commit()
            # `ads` qiymati TO'G'RIDAN-TO'G'RI yoziladi, `save_policy` orqali
            # emas: reklama rejimini tanlash olib tashlangan va saqlash uni
            # endi rad etadi. Tekshirilayotgan narsa esa aynan ESKI
            # o'rnatishda qolib ketgan qator — u dars ocholmasligi kerak.
            await BotSettingRepository(session).set(
                COURSE_ACCESS_POLICY_KEY,
                json.dumps({"mode": COURSE_ACCESS_MODE_ADS}, ensure_ascii=False),
            )
            await session.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _token(self, session):
        auth = DesktopAuthService(session, _settings())
        started = await auth.start_link(
            platform="android",
            app_version="1.0.0",
            installation_key="i" * 48,
        )
        await auth.approve_link(
            display_code=started["display_code"],
            telegram_id=1001,
        )
        linked = await auth.poll_link(
            link_request_id=started["link_request_id"],
            polling_secret=started["polling_secret"],
        )
        return linked["access_token"]

    LESSON_LIMIT = 2

    async def _spend_the_allowance(self, session, service, token):
        """Kunlik bepul chegarani oxirigacha ishlatadi."""
        config = LimitConfigService(session)
        payload = (await config.get_config()).public_payload()
        payload["plans"]["FREE"][A.LESSON_START] = {
            "limit": self.LESSON_LIMIT, "window": "daily"
        }
        await config.save_config(payload)
        await session.commit()
        for order in range(1, self.LESSON_LIMIT + 1):
            await service.complete(
                token,
                lesson_order=order,
                event_id=f"android:ads{order:032d}",
            )

    async def test_a_stored_ads_policy_no_longer_opens_a_lesson(self):
        """Reklama ko'rib darsni ochish OLIB TASHLANDI.

        Ilgari admin `ads` rejimini yoqsa, bepul o'quvchi reklama ko'rib
        darsni ochardi. Endi limit tugasa paywall chiqadi, va bazada qolgan
        eski `ads` qatori ham buni o'zgartirmaydi.
        """
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())
            await self._spend_the_allowance(session, service, token)
            data = await service.course_map(token)

        lessons = [lesson for unit in data["units"] for lesson in unit["lessons"]]
        current = lessons[self.LESSON_LIMIT]
        self.assertTrue(current["locked_premium"], "chegara tugagach joriy dars qulflanadi")
        self.assertFalse(current["completion_allowed"])
        # Xarita endi "reklama ochadi" demaydi.
        self.assertFalse(any(lesson.get("ad_unlockable") for lesson in lessons))
        self.assertFalse(any(lesson.get("ad_required") for lesson in lessons))

    async def test_an_invented_access_ref_opens_nothing(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())
            await self._spend_the_allowance(session, service, token)
            order = self.LESSON_LIMIT + 1

            with self.assertRaises(DesktopCourseError) as blocked:
                await service.lesson(token, lesson_order=order)
            self.assertEqual(403, blocked.exception.status_code)

            # Klient o'ylab topgan ma'lumotnoma hech narsa ochmaydi.
            with self.assertRaises(DesktopCourseError) as forged:
                await service.lesson(token, lesson_order=order, access_ref="ad-ref-1")

        self.assertEqual(403, forged.exception.status_code)
        self.assertEqual("free_feature_limit_reached", forged.exception.code)

    async def test_an_invented_reference_cannot_complete_a_lesson(self):
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, _settings())
            await self._spend_the_allowance(session, service, token)
            order = self.LESSON_LIMIT + 1

            with self.assertRaises(DesktopCourseError) as blocked:
                await service.complete(
                    token,
                    lesson_order=order,
                    event_id="android:forged" + "0" * 26,
                    access_ref="not-a-real-ref",
                )
            self.assertEqual(403, blocked.exception.status_code)


class AndroidCourseApiTests(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            poolclass=StaticPool,
        )
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        _isolate_analytics_sessions(self, self.sessions)
        async with self.sessions() as session:
            session.add(_user(1, 1001, "Account A"))
            await session.commit()

        self.settings = _settings()
        app = FastAPI()
        app.include_router(
            create_android_course_router(
                session_factory=self.sessions,
                settings_obj=self.settings,
            )
        )
        self.client = AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://android.test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.engine.dispose()

    async def _bearer(self):
        async with self.sessions() as session:
            auth = DesktopAuthService(session, _settings())
            started = await auth.start_link(
                platform="android",
                app_version="1.0.0",
                installation_key="i" * 48,
            )
            await auth.approve_link(
                display_code=started["display_code"],
                telegram_id=1001,
            )
            linked = await auth.poll_link(
                link_request_id=started["link_request_id"],
                polling_secret=started["polling_secret"],
            )
        return {"Authorization": f"Bearer {linked['access_token']}"}

    async def test_every_route_requires_a_bearer_token(self):
        cases = [
            ("get", "/api/v3/android/course/map", None),
            ("get", "/api/v3/android/course/lesson/1", None),
            ("get", "/api/v3/android/course/skip-test/4", None),
            ("get", "/api/v3/android/tts?text=你好", None),
            ("get", "/api/v3/android/stroke?char=你", None),
            (
                "post",
                "/api/v3/android/course/complete",
                {"lesson_order": 1, "event_id": "android:" + "a" * 32},
            ),
            ("post", "/api/v3/android/preferences/language", {"language": "uz"}),
            ("post", "/api/v3/android/lesson/unlock", {"lesson_order": 2}),
            ("get", "/api/v3/android/course/year-review", None),
            ("get", "/api/v3/android/course/streak-month", None),
        ]
        for method, path, body in cases:
            with self.subTest(path=path):
                response = await getattr(self.client, method)(
                    path,
                    **({"json": body} if body is not None else {}),
                )
                self.assertEqual(401, response.status_code)
                self.assertEqual("no-store", response.headers.get("Cache-Control"))

    async def test_the_lesson_route_forwards_only_a_declared_learning_loop_capability(self):
        seen = []
        original = AndroidCourseService.lesson

        async def lesson(service, token, **values):
            seen.append(values.get("learning_loop_capability"))
            return await original(service, token, **values)

        headers = await self._bearer()
        with patch.object(AndroidCourseService, "lesson", lesson):
            plain = await self.client.get("/api/v3/android/course/lesson/1", headers=headers)
            capable = await self.client.get("/api/v3/android/course/lesson/1",
                headers={**headers, "X-HSK-Course-Capabilities": "learning_loop_v1"})
        self.assertEqual((200, 200), (plain.status_code, capable.status_code))
        self.assertEqual([None, "learning_loop_v1"], seen)

    async def test_the_skip_test_route_opens_a_locked_lesson(self):
        """The route the Android skip test posts to, end to end.

        The body is deliberately small: the lesson and the score. The band is
        not in it, because the server reads the learner's own band — a client
        that sent one could otherwise unlock a lesson in a level it has never
        reached.
        """
        headers = await self._bearer()

        questions = await self.client.get(
            "/api/v3/android/course/skip-test/4", headers=headers,
        )
        self.assertEqual(200, questions.status_code)
        self.assertEqual("no-store", questions.headers.get("Cache-Control"))
        self.assertTrue(questions.json()["questions"])
        self.assertNotIn("lesson", questions.json())
        locked = await self.client.get("/api/v3/android/course/lesson/4", headers=headers)
        self.assertEqual(403, locked.status_code)
        self.assertEqual("course_lesson_not_unlocked", locked.json()["error"])

        response = await self.client.post(
            "/api/v3/android/lesson/unlock",
            json={"lesson_order": 4, "score": 75},
            headers=headers,
        )

        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertTrue(body["ok"])
        self.assertEqual(4, body["lesson_order"])
        self.assertEqual(3, body["completed_lessons_count"])
        self.assertEqual("no-store", response.headers.get("Cache-Control"))
        opened = await self.client.get("/api/v3/android/course/lesson/4", headers=headers)
        self.assertEqual(200, opened.status_code)
        self.assertTrue(opened.json()["completion_allowed"])

    async def test_skip_questions_reject_client_level_and_bound_order(self):
        headers = await self._bearer()
        for path, status in (
            ("/api/v3/android/course/skip-test/4?level=hsk4", 422),
            ("/api/v3/android/course/skip-test/0", 422),
            ("/api/v3/android/course/skip-test/501", 422),
            ("/api/v3/android/course/skip-test/499", 404),
        ):
            with self.subTest(path=path):
                response = await self.client.get(path, headers=headers)
                self.assertEqual(status, response.status_code)
                self.assertEqual("no-store", response.headers.get("Cache-Control"))

    async def test_skip_unlock_expected_level_is_a_precondition_not_a_course_override(self):
        headers = await self._bearer()
        preview = await self.client.get("/api/v3/android/course/skip-test/4", headers=headers)
        switched = await self.client.post(
            "/api/v3/android/course/tracks/switch", headers=headers,
            json={"target_track": "hsk20", "level": "hsk2"},
        )
        self.assertEqual(200, switched.status_code)
        rejected = await self.client.post(
            "/api/v3/android/lesson/unlock", headers=headers,
            json={"lesson_order": 4, "score": 100, "expected_level": preview.json()["level"]},
        )
        self.assertEqual(409, rejected.status_code)
        self.assertEqual("course_context_changed", rejected.json()["error"])
        self.assertEqual("no-store", rejected.headers.get("Cache-Control"))
        current_map = await self.client.get("/api/v3/android/course/map", headers=headers)
        self.assertEqual("hsk2", current_map.json()["level"])
        self.assertEqual(0, current_map.json()["progress"]["completed"])
        # A fresh quiz in that band still obeys the existing weak-score rule.
        allowed = await self.client.post(
            "/api/v3/android/lesson/unlock", headers=headers,
            json={"lesson_order": 6, "score": 0, "expected_level": "hsk2"},
        )
        self.assertEqual(200, allowed.status_code)
        self.assertEqual(5, allowed.json()["completed_lessons_count"])

    async def test_the_skip_test_route_rejects_a_level_the_client_invents(self):
        headers = await self._bearer()

        response = await self.client.post(
            "/api/v3/android/lesson/unlock",
            json={"lesson_order": 4, "score": 75, "level": "hsk4"},
            headers=headers,
        )

        self.assertEqual(422, response.status_code)

    async def test_onboarding_saves_the_choices_the_screen_collects(self):
        """The onboarding screen's only server call, end to end.

        The body is the one the native client sends verbatim, `activation_variant`
        included: the request model forbids unknown fields, so a field the client
        adds and the server has not heard of would fail the whole save and strand
        the learner on the last step with a retry button.
        """

        headers = await self._bearer()
        # The onboarding save starts the learner on the first lesson of the
        # selected level, which lives in the database rather than in the JSON
        # course data, so the row has to exist for the flow to run at all.
        async with self.sessions() as session:
            session.add(
                CourseLesson(
                    level="hsk1",
                    lesson_order=1,
                    lesson_code="hsk1-01",
                    title="First lesson",
                )
            )
            await session.commit()

        saved = await self.client.post(
            "/api/v3/android/course/onboarding",
            json={
                "level": "beginner",
                "goal": "daily_communication",
                "daily_minutes": 10,
                "start_mode": "lesson_1",
                "language": "tj",
                "timezone_offset_minutes": 300,
                "activation_variant": "direct_start_v1",
            },
            headers=headers,
        )

        self.assertEqual(200, saved.status_code)
        body = saved.json()
        self.assertTrue(body["ok"])
        self.assertEqual("course", body["tab"])

        status = await self.client.get(
            "/api/v3/android/course/onboarding",
            headers=headers,
        )

        self.assertEqual(200, status.status_code)
        state = status.json()
        self.assertTrue(state["ok"])
        self.assertTrue(state["completed"])
        self.assertEqual("daily_communication", state["profile"]["goal"])
        # R2: the Android route, not the caller, tags the onboarding rows.
        async with self.sessions() as session:
            payloads = (await session.execute(select(CourseMiniAppEvent.payload_json).where(
                CourseMiniAppEvent.event_name == "onboarding_completed"))).scalars().all()
        self.assertEqual(len(payloads), 1)
        self.assertTrue(payloads[0].endswith('"client":"android"}'), payloads[0])

    async def test_native_li_rollout_is_independent_of_live_pwa_entry(self):
        self.settings.PWA_LI_ONBOARDING_ENTRY_ENABLED = True
        headers = await self._bearer()
        status = await self.client.get("/api/v3/android/course/onboarding", headers=headers)
        self.assertFalse(status.json()["li_enabled"])
        saved = await self.client.post("/api/v3/android/course/onboarding", headers=headers,
            json={"level":"beginner", "goal":"hsk_exam", "goals":["hsk_exam"], "streak_target_days":7})
        self.assertEqual(422, saved.status_code)
        self.assertEqual("android_li_onboarding_disabled", saved.json()["error"])

    async def test_guest_preview_is_public_metadata_only_and_default_off(self):
        path = "/api/v3/android/course/onboarding/preview"
        self.settings.PWA_LI_ONBOARDING_ENTRY_ENABLED = True
        disabled = await self.client.get(path)
        self.assertEqual({"ok": True, "li_enabled": False}, disabled.json())
        self.settings.ANDROID_LI_ONBOARDING_ENABLED = True
        with patch("app.api.android_course.Hsk30FeatureService.is_enabled", new=AsyncMock(return_value=True)), \
             patch("app.api.android_course.Hsk30FeatureService.live_levels", new=AsyncMock(return_value=("nhsk1",))):
            preview = await self.client.get(path)
            self.settings.COURSE_REMINDER_OPTIN_ENABLED = True
            asking = await self.client.get(path)
            self.settings.COURSE_REMINDER_OPTIN_ENABLED = False
        self.assertEqual({**preview.json(), "optin": True}, asking.json())
        self.assertEqual("no-store", preview.headers["cache-control"])
        self.assertEqual({
            "ok": True, "li_enabled": True,
            "hsk30": {"enabled": True, "allowed": False, "live_levels": ["nhsk1"]},
        }, preview.json())
        self.assertEqual(422, (await self.client.get(path, params={"user_id": 1})).status_code)
        async with self.sessions() as db:
            self.assertIsNone(await CourseProgressRepository(db).get_by_user_id(1))

    async def test_guest_resume_saves_once_and_cannot_replace_saved_choices(self):
        self.settings.ANDROID_LI_ONBOARDING_ENABLED = True
        path = "/api/v3/android/course/onboarding"
        payload = {"activation_variant": "native_li_guest_v1", "level": "beginner",
                   "goal": "travel", "goals": ["travel"], "daily_minutes": 20}
        self.assertEqual(401, (await self.client.post(path, json=payload)).status_code)
        headers = await self._bearer()
        async with self.sessions() as db:
            db.add(CourseLesson(level="hsk1", lesson_order=1, lesson_code="hsk1-01", title="First lesson"))
            await db.commit()
        saved = await self.client.post(path, headers=headers, json=payload)
        self.assertTrue(saved.json()["ok"], saved.text)
        replay = await self.client.post(path, headers=headers, json={**payload, "daily_minutes": 5})
        self.assertEqual(409, replay.status_code, replay.text)
        self.assertEqual("android_li_guest_not_fresh", replay.json()["error"])
        status = (await self.client.get(path, headers=headers)).json()
        self.assertEqual(20, status["profile"]["daily_minutes"])
        async with self.sessions() as db:
            events = (await db.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "onboarding_completed"))).scalars().all()
            self.assertEqual(1, len(events))

    async def test_guest_resume_rechecks_private_track_access_at_write(self):
        self.settings.ANDROID_LI_ONBOARDING_ENABLED = True
        headers = await self._bearer()
        with patch("app.services.android_course_service.CourseTrackService.status", new=AsyncMock(return_value={
            "tracks": {"hsk30": {"access": {"allowed": False}, "live_levels": ["nhsk1"]}},
        })):
            saved = await self.client.post("/api/v3/android/course/onboarding", headers=headers, json={
                "activation_variant": "native_li_guest_v1", "level": "nhsk1", "goal": "hsk_exam",
            })
        self.assertEqual(403, saved.status_code, saved.text)
        self.assertEqual("android_li_guest_track_locked", saved.json()["error"])
        async with self.sessions() as db:
            self.assertIsNone(await CourseProgressRepository(db).get_by_user_id(1))

    async def test_native_li_choices_persist_in_canonical_profile_and_legacy_goal(self):
        self.settings.ANDROID_LI_ONBOARDING_ENABLED = True
        headers = await self._bearer()
        async with self.sessions() as db:
            db.add(CourseLesson(level="hsk1", lesson_order=1, lesson_code="hsk1-01", title="First lesson"))
            await db.commit()
        payload = {"level":"beginner", "goal":"travel", "goals":["travel", "study_china"],
                   "daily_minutes":20, "preferred_focus":"listening", "streak_target_days":30,
                   "language":"tj", "timezone_offset_minutes":480}
        saved = await self.client.post("/api/v3/android/course/onboarding", headers=headers, json=payload)
        self.assertEqual(200, saved.status_code, saved.text)
        self.assertTrue(saved.json()["ok"])
        status = (await self.client.get("/api/v3/android/course/onboarding", headers=headers)).json()
        self.assertTrue(status["li_enabled"])
        self.assertTrue(status["completed"])
        self.assertEqual(["travel", "study_china"], status["profile"]["goals"])
        self.assertEqual("travel", status["profile"]["goal"])
        self.assertEqual(30, status["profile"]["streak_target_days"])
        self.assertEqual("listening", status["profile"]["preferred_focus"])
        async with self.sessions() as db:
            events = (await db.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "onboarding_completed"))).scalars().all()
            self.assertEqual(1, len(events))
            self.assertEqual(1, events[0].user_id)

    async def test_native_li_invalid_goals_are_422_before_progress_mutation(self):
        self.settings.ANDROID_LI_ONBOARDING_ENABLED = True
        headers = await self._bearer()
        for extra in ({"goals":["hsk_exam", "hsk_exam"]}, {"goals":["travel"]},
                      {"goals":["invented"]}, {"goals":[]}, {"streak_target_days":8},
                      {"preferred_focus":"payment_bypass"}):
            with self.subTest(extra=extra):
                reply = await self.client.post("/api/v3/android/course/onboarding", headers=headers,
                    json={"level":"beginner", "goal":"hsk_exam", **extra})
                self.assertEqual(422, reply.status_code, reply.text)
        async with self.sessions() as db:
            self.assertIsNone(await CourseProgressRepository(db).get_by_user_id(1))

    async def test_onboarding_routes_require_a_bearer_token(self):
        status = await self.client.get("/api/v3/android/course/onboarding")
        self.assertEqual(401, status.status_code)

        saved = await self.client.post(
            "/api/v3/android/course/onboarding",
            json={"level": "beginner", "goal": "travel", "language": "uz"},
        )
        self.assertEqual(401, saved.status_code)

    async def test_public_strokes_use_bundled_data_without_auth_or_network(self):
        with patch.object(android_course, "_android_stroke_file", new=AsyncMock()) as upstream:
            for char in ("谢", "你", "好"):
                response = await self.client.get("/api/v3/stroke", params={"char": char})
                self.assertEqual(200, response.status_code)
                data = response.json()
                self.assertEqual(len(data["strokes"]), len(data["medians"]))
                self.assertGreater(len(data["strokes"]), 0)
                self.assertIn("public", response.headers["cache-control"])
            upstream.assert_not_awaited()

    async def test_public_strokes_reject_invalid_and_unknown_characters_without_fetch(self):
        with patch.object(android_course, "_android_stroke_file", new=AsyncMock()) as upstream:
            for char in ("", "../你", "你好", "a"):
                response = await self.client.get("/api/v3/stroke", params={"char": char})
                self.assertEqual(422, response.status_code)
            with patch.object(android_course, "ANDROID_STROKE_BUNDLED_DIR", Path("/nonexistent-stroke-data")):
                response = await self.client.get("/api/v3/stroke", params={"char": "你"})
                self.assertEqual(404, response.status_code)
            upstream.assert_not_awaited()

    async def test_stroke_requires_bearer_before_touching_the_network(self):
        response = await self.client.get("/api/v3/android/stroke?char=你")

        self.assertEqual(401, response.status_code)
        self.assertEqual("no-store", response.headers.get("Cache-Control"))

    async def test_stroke_accepts_exactly_one_chinese_character(self):
        headers = await self._bearer()
        for value in ("", "hello", "你好", "1"):
            with self.subTest(char=value):
                response = await self.client.get(
                    "/api/v3/android/stroke",
                    params={"char": value},
                    headers=headers,
                )
                self.assertEqual(422, response.status_code)

    async def test_stroke_is_served_from_the_cache_without_a_second_fetch(self):
        headers = await self._bearer()
        payload = {"strokes": ["M 0 0"], "medians": [[[0, 0]]]}
        cached = android_course.ANDROID_STROKE_CACHE_DIR
        cached.mkdir(parents=True, exist_ok=True)
        (cached / f"{ord('你')}.json").write_text(
            json.dumps(payload), encoding="utf-8"
        )
        self.addCleanup(lambda: (cached / f"{ord('你')}.json").unlink(missing_ok=True))

        response = await self.client.get(
            "/api/v3/android/stroke",
            params={"char": "你"},
            headers=headers,
        )

        self.assertEqual(200, response.status_code)
        self.assertEqual(payload, response.json())
        self.assertIn("private", response.headers.get("Cache-Control", ""))

    async def test_tts_requires_bearer_before_validating_text(self):
        response = await self.client.get("/api/v3/android/tts")

        self.assertEqual(401, response.status_code)
        self.assertEqual("no-store", response.headers.get("Cache-Control"))

    async def test_tts_rejects_non_chinese_or_oversized_text(self):
        headers = await self._bearer()
        for text in ("hello", "你" * 241):
            with self.subTest(length=len(text)):
                response = await self.client.get(
                    "/api/v3/android/tts",
                    params={"text": text},
                    headers=headers,
                )
                self.assertEqual(400, response.status_code)
                self.assertEqual("android_tts_bad_text", response.json()["error"])
                self.assertEqual("no-store", response.headers.get("Cache-Control"))

    async def test_tts_serves_a_private_bearer_authenticated_audio_file(self):
        headers = await self._bearer()
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory) / "lesson.mp3"
            audio.write_bytes(b"ID3-test-audio")
            with patch(
                "app.api.android_course._android_tts_file",
                new=AsyncMock(return_value=audio),
            ) as generator:
                response = await self.client.get(
                    "/api/v3/android/tts",
                    params={"text": "你好"},
                    headers=headers,
                )

        self.assertEqual(200, response.status_code)
        self.assertEqual("audio/mpeg", response.headers["content-type"])
        self.assertEqual(
            "private, max-age=31536000, immutable",
            response.headers["cache-control"],
        )
        self.assertEqual(b"ID3-test-audio", response.content)
        generator.assert_awaited_once_with("你好")

    async def test_tts_serves_gemini_wav_with_correct_mime_and_private_cache(self):
        headers = await self._bearer()
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory) / "lesson.wav"
            wav_bytes = b"RIFF" + bytes(4) + b"WAVE" + bytes(256)
            audio.write_bytes(wav_bytes)
            with patch(
                "app.api.android_course._android_tts_file",
                new=AsyncMock(return_value=audio),
            ) as generator:
                response = await self.client.get(
                    "/api/v3/android/tts",
                    params={"text": "再见"},
                    headers=headers,
                )

        self.assertEqual(200, response.status_code)
        self.assertEqual("audio/wav", response.headers["content-type"])
        self.assertEqual("private, max-age=31536000, immutable",
                         response.headers["cache-control"])
        self.assertEqual(wav_bytes, response.content)
        generator.assert_awaited_once_with("再见")

    async def test_map_is_served_with_no_store(self):
        response = await self.client.get(
            "/api/v3/android/course/map",
            headers=await self._bearer(),
        )
        self.assertEqual(200, response.status_code)
        self.assertEqual("no-store", response.headers.get("Cache-Control"))
        self.assertEqual("hsk1", response.json()["level"])

    async def test_lesson_order_is_bounded(self):
        headers = await self._bearer()
        for order in (0, 501, 9999):
            with self.subTest(order=order):
                response = await self.client.get(
                    f"/api/v3/android/course/lesson/{order}",
                    headers=headers,
                )
                self.assertEqual(422, response.status_code)
                self.assertEqual(
                    "invalid_lesson_order",
                    response.json()["error"],
                )

    async def test_timezone_query_is_validated_and_accepts_utc(self):
        headers = await self._bearer()
        ok = await self.client.get(
            "/api/v3/android/course/map?tz=0",
            headers=headers,
        )
        self.assertEqual(200, ok.status_code)

        for value in ("-721", "841", "abc"):
            with self.subTest(tz=value):
                bad = await self.client.get(
                    f"/api/v3/android/course/map?tz={value}",
                    headers=headers,
                )
                self.assertEqual(422, bad.status_code)

    async def test_a_foreign_zone_under_a_hand_set_clock_gets_the_learners_day(self):
        """OpenSpec `learner-zone`: Moscow is chosen in the phone, its screen shows Tashkent."""
        headers = await self._bearer()

        async def visit(tz, hours):
            clock = str(int(time_module.time() * 1000) + hours * 3_600_000)
            response = await self.client.get(f"/api/v3/android/course/map?tz={tz}",
                                             headers=headers | {"X-Phone-Clock": clock})
            self.assertEqual(200, response.status_code)
            async with self.sessions() as session:
                profile = await CourseMiniAppProfileService(session).get_or_create(1)
                return response.json().get("learner_zone"), profile.timezone_offset_minutes

        self.assertEqual((None, 180), await visit(180, 2))
        self.settings.LEARNER_ZONE_FIX_ENABLED = True
        self.assertEqual(("Etc/GMT-5", 300), await visit(180, 2))
        # The learner has set the phone right: its own zone counts again, and the clients are told so.
        self.assertEqual((None, 300), await visit(300, 0))

    async def test_completion_rejects_a_client_supplied_user(self):
        headers = await self._bearer()
        response = await self.client.post(
            "/api/v3/android/course/complete",
            headers=headers,
            json={
                "lesson_order": 1,
                "event_id": "android:" + "a" * 32,
                "telegram_id": 1002,
            },
        )
        # extra="forbid": identity comes from the bearer token, never the body.
        self.assertEqual(422, response.status_code)

    async def test_language_preference_round_trips(self):
        headers = await self._bearer()
        response = await self.client.post(
            "/api/v3/android/preferences/language",
            headers=headers,
            json={"language": "tj"},
        )
        self.assertEqual(200, response.status_code)

        async with self.sessions() as session:
            user = (
                await session.execute(select(User).where(User.id == 1))
            ).scalar_one()
            self.assertEqual("tj", user.language)

        bad = await self.client.post(
            "/api/v3/android/preferences/language",
            headers=headers,
            # "tg" is the Android resource qualifier, never a backend value.
            json={"language": "tg"},
        )
        self.assertEqual(422, bad.status_code)

    async def test_first_part_result_has_no_review_for_forged_evidence(self):
        headers = await self._bearer()
        path = "/api/v3/android/course/complete"
        body = {
            "lesson_order": 1,
            "event_id": "android:verified-first-part",
            "mistakes": [
                {"material_ref": "lesson:hsk1:2:section:1:card:3", "selected_index": 0},
                {"material_ref": "lesson:hsk1:1:section:1:card:3", "selected_index": 2},
            ],
        }
        first = await self.client.post(path, headers=headers, json=body)
        self.assertEqual(200, first.status_code, first.text)
        self.assertEqual({"review": None}, first.json()["learning_result"])
        async with self.sessions() as session:
            self.assertIsNone(await session.scalar(select(CourseMistake)))

    async def test_duplicate_completion_over_http_returns_the_stored_result(self):
        headers = await self._bearer()
        body = {
            "lesson_order": 1,
            "event_id": "android:" + "b" * 32,
            "mistakes": [{"material_ref": "lesson:hsk1:1:section:1:card:3", "selected_index": 0}],
        }
        first = await self.client.post(
            "/api/v3/android/course/complete",
            headers=headers,
            json=body,
        )
        self.assertEqual(200, first.status_code, first.text)
        self.assertEqual(first.json()["learning_result"], {
            "review": {"prompt": "你 so'zining ma'nosini tanlang:", "correction": "sen (birlik)"},
        })
        retry = await self.client.post(
            "/api/v3/android/course/complete",
            headers=headers,
            json=body,
        )
        self.assertEqual(200, retry.status_code)
        self.assertTrue(retry.json()["duplicate"])
        self.assertNotIn("learning_result", retry.json())
        async with self.sessions() as session:
            event = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "lesson_completed",
            ))).scalar_one()
            replay = json.loads(event.payload_json)["result"]
            self.assertNotIn("learning_result", replay)
            self.assertNotIn("sen (birlik)", event.payload_json)
            mistake = (await session.execute(select(CourseMistake))).scalar_one()
            self.assertEqual(1, mistake.wrong_count)
        self.assertEqual(
            first.json()["completed_lessons_count"],
            retry.json()["completed_lessons_count"],
        )

    async def test_next_day_completion_replay_is_not_new_learning(self):
        headers = await self._bearer()
        body = {"lesson_order": 1, "event_id": "android:p0-prior-day-result", "expected_level": "hsk1"}
        day = datetime(2026, 10, 25, tzinfo=timezone.utc).date()
        with patch.object(CourseGamificationService, "_local_day", return_value=day):
            first = await self.client.post(
                "/api/v3/android/course/complete", headers=headers, json=body,
            )
        self.assertEqual(first.status_code, 200, first.text)
        next_day = day + timedelta(days=1)
        with patch.object(CourseGamificationService, "_local_day", return_value=next_day):
            replay = await self.client.post(
                "/api/v3/android/course/complete", headers=headers, json=body,
            )
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertTrue(replay.json()["duplicate"])
        async with self.sessions() as session:
            xp = list((await session.scalars(select(CourseXpEvent))).all())
            self.assertEqual(len(xp), 1)
            self.assertEqual((xp[0].user_id, xp[0].activity_date), (1, day))
            completion = list((await session.scalars(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "lesson_completed",
            ))).all())
            self.assertEqual(len(completion), 1)
            self.assertEqual(completion[0].source, "android_course")
            self.assertEqual(completion[0].session_id, body["event_id"])
            progress = await CourseProgressRepository(session).get_by_user_id(1)
            self.assertEqual(progress.completed_lessons_count, 1)
            signals = LearningSignalsService(session)
            self.assertEqual(await signals._today(1, next_day), (0, set(), set()))
            self.assertEqual(await signals._evidence_and_pace(1, next_day), (1, 1))

    async def test_year_review_is_the_learners_own_and_read_only(self):
        """ALR-19: the Android course reads the same review as the Mini App."""
        from datetime import date

        from app.db.models.course_miniapp_profile import CourseMiniAppProfile
        from app.services.course_gamification_service import CourseGamificationService

        headers = await self._bearer()
        async with self.sessions() as session:
            for index, day in enumerate((date(2026, 3, 1), date(2026, 3, 2), date(2026, 3, 4))):
                session.add(CourseXpEvent(user_id=1, activity_type="lesson", activity_ref=f"year:{index}", xp=20,
                                          activity_date=day, week_start=day))
            await session.commit()
        path = "/api/v3/android/course/year-review"
        self.assertEqual(422, (await self.client.get(path + "?user_id=2", headers=headers)).status_code)
        with patch.object(CourseGamificationService, "_local_day", return_value=date(2026, 7, 1)):
            outside = await self.client.get(path, headers=headers)
        with patch.object(CourseGamificationService, "_local_day", return_value=date(2026, 12, 21)):
            inside = await self.client.get(path, headers=headers)
        self.assertEqual((200, {"ok": True, "review": None}), (outside.status_code, outside.json()))
        review = inside.json()["review"]
        self.assertEqual((review["key"], review["days"], review["lessons"], review["xp"], review["longest_streak"]),
                         ("year:2026", 3, 3, 60, 2))
        self.assertEqual("no-store", inside.headers.get("Cache-Control"))
        async with self.sessions() as session:
            self.assertIsNone(await session.scalar(select(CourseMiniAppProfile.moment_state)))

    async def test_the_streak_month_is_the_learners_own_and_closed_by_default(self):
        from datetime import date

        from app.config import settings as switches
        from app.services.course_gamification_service import CourseGamificationService

        headers = await self._bearer()
        async with self.sessions() as session:
            for user, day in ((1, date(2026, 12, 2)), (2, date(2026, 12, 3))):
                session.add(CourseXpEvent(user_id=user, activity_type="lesson", activity_ref="month", xp=20,
                                          activity_date=day, week_start=day))
            await session.commit()
        path = "/api/v3/android/course/streak-month"
        self.assertEqual(404, (await self.client.get(path, headers=headers)).status_code)
        opened = patch.object(self.settings, "COURSE_STREAK_JOURNEY_ENABLED", True, create=True)
        with opened, patch.object(switches, "COURSE_STREAK_JOURNEY_ENABLED", True), \
                patch.object(CourseGamificationService, "_local_day", return_value=date(2026, 12, 21)):
            for wrong in ("?month=2027-01", "?month=x", "?user_id=2"):
                self.assertEqual(422, (await self.client.get(path + wrong, headers=headers)).status_code, wrong)
            response = await self.client.get(path + "?month=2026-12", headers=headers)
            self.assertEqual((200, ["2026-12-02"]), (response.status_code, response.json()["month"]["studied"]))
            self.assertEqual("no-store", response.headers.get("Cache-Control"))
            course = (await self.client.get("/api/v3/android/course/map", headers=headers)).json()
            self.assertEqual(1, course["progress"]["streak_journey"]["version"])
            goal = await self.client.post("/api/v3/android/preferences/study", headers=headers, json={"streak_target_days": 75})
            self.assertEqual((200, 75), (goal.status_code, goal.json().get("streak_target_days")), goal.text)
        self.assertIsNone((await self.client.get("/api/v3/android/course/map", headers=headers)).json()["progress"]["streak_journey"])
        self.assertEqual(422, (await self.client.post("/api/v3/android/preferences/study", headers=headers,
                                                      json={"streak_target_days": 100})).status_code)

    async def _completion_mutation_state(self, headers):
        response = await self.client.get("/api/v3/android/course/map", headers=headers)
        self.assertEqual(200, response.status_code)
        body = response.json()
        async with self.sessions() as session:
            event_ids = {}
            for model in (CourseMiniAppEvent, CourseXpEvent, CourseMistake):
                event_ids[model.__name__] = list(
                    (await session.execute(select(model.id).order_by(model.id))).scalars()
                )
        return {
            "level": body["level"],
            "completed": body["progress"]["completed"],
            "xp": body["progress"]["xp"],
            "daily_xp": body["progress"]["daily_xp"],
            "allowance": {
                key: body["lesson_limit"].get(key)
                for key in ("allowed", "used", "remaining")
            },
            "events": event_ids,
        }

    async def test_late_old_course_completion_cannot_advance_the_new_course(self):
        headers = await self._bearer()
        lesson = await self.client.get("/api/v3/android/course/lesson/1", headers=headers)
        self.assertEqual(200, lesson.status_code)
        self.assertTrue(lesson.json()["completion_allowed"])
        old_level = lesson.json()["level"]
        switched = await self.client.post(
            "/api/v3/android/course/tracks/switch", headers=headers,
            json={"target_track": "hsk20", "level": "hsk2"},
        )
        self.assertEqual(200, switched.status_code)
        before = await self._completion_mutation_state(headers)
        self.assertEqual("hsk2", before["level"])
        self.assertEqual(0, before["completed"])

        rejected = await self.client.post(
            "/api/v3/android/course/complete", headers=headers,
            json={
                "lesson_order": 1, "event_id": "android:" + "c" * 32,
                "expected_level": old_level, "mistakes": [],
            },
        )
        self.assertEqual(409, rejected.status_code)
        self.assertEqual("course_context_changed", rejected.json()["error"])
        self.assertEqual("no-store", rejected.headers.get("Cache-Control"))
        self.assertEqual(before, await self._completion_mutation_state(headers))

    async def test_same_course_completion_with_expected_level_remains_idempotent(self):
        headers = await self._bearer()
        body = {
            "lesson_order": 1, "event_id": "android:" + "d" * 32,
            "expected_level": "hsk1",
        }
        completed = await self.client.post(
            "/api/v3/android/course/complete", headers=headers, json=body,
        )
        self.assertEqual(200, completed.status_code)
        self.assertEqual(1, completed.json()["completed_lessons_count"])
        before = await self._completion_mutation_state(headers)
        self.assertGreater(before["xp"], 0)
        retried = await self.client.post(
            "/api/v3/android/course/complete", headers=headers, json=body,
        )
        self.assertEqual(200, retried.status_code)
        self.assertTrue(retried.json()["duplicate"])
        self.assertEqual(before, await self._completion_mutation_state(headers))

        # Even a retry of a stored result belongs to the lesson's original band.
        switched = await self.client.post(
            "/api/v3/android/course/tracks/switch", headers=headers,
            json={"target_track": "hsk20", "level": "hsk2"},
        )
        self.assertEqual(200, switched.status_code)
        before = await self._completion_mutation_state(headers)
        late_retry = await self.client.post(
            "/api/v3/android/course/complete", headers=headers, json=body,
        )
        self.assertEqual(409, late_retry.status_code)
        self.assertEqual("course_context_changed", late_retry.json()["error"])
        self.assertEqual(before, await self._completion_mutation_state(headers))

    async def test_notifications_toggle_persists_and_shows_in_the_map(self):
        headers = await self._bearer()
        # The course map is the single source of truth the clients read back.
        before = await self.client.get("/api/v3/android/course/map", headers=headers)
        self.assertTrue(before.json()["notify"]["enabled"])

        off = await self.client.post(
            "/api/v3/android/preferences/notifications",
            headers=headers,
            json={"enabled": False},
        )
        self.assertEqual(200, off.status_code)
        self.assertTrue(off.json()["ok"])

        after = await self.client.get("/api/v3/android/course/map", headers=headers)
        self.assertFalse(after.json()["notify"]["enabled"])

        on = await self.client.post(
            "/api/v3/android/preferences/notifications",
            headers=headers,
            json={"enabled": True},
        )
        self.assertEqual(200, on.status_code)
        again = await self.client.get("/api/v3/android/course/map", headers=headers)
        self.assertTrue(again.json()["notify"]["enabled"])

    async def test_notifications_toggle_requires_a_bearer_token(self):
        anonymous = await self.client.post(
            "/api/v3/android/preferences/notifications",
            json={"enabled": False},
        )
        self.assertEqual(401, anonymous.status_code)
        self.assertFalse(anonymous.json()["ok"])

    async def test_notifications_toggle_rejects_a_value_that_is_not_a_flag(self):
        headers = await self._bearer()
        for value in ("maybe", 7, [], None):
            with self.subTest(enabled=value):
                bad = await self.client.post(
                    "/api/v3/android/preferences/notifications",
                    headers=headers,
                    json={"enabled": value},
                )
                self.assertEqual(422, bad.status_code)

    async def test_notifications_toggle_shares_the_desktop_request_model(self):
        # The model is reused from desktop, so boolean-like strings coerce the
        # same way on both clients. Pinned here so a future strictness change
        # is a deliberate, cross-client decision rather than a surprise.
        headers = await self._bearer()
        coerced = await self.client.post(
            "/api/v3/android/preferences/notifications",
            headers=headers,
            json={"enabled": "false"},
        )
        self.assertEqual(200, coerced.status_code)
        after = await self.client.get("/api/v3/android/course/map", headers=headers)
        self.assertFalse(after.json()["notify"]["enabled"])

    async def test_dictionary_is_served_in_the_learner_language(self):
        headers = await self._bearer()
        response = await self.client.get("/api/v3/android/dictionary", headers=headers)

        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertTrue(body["ok"])
        # The seeded account is Uzbek, and the language is taken from the
        # account rather than from anything the client sends.
        self.assertEqual("uz", body["language"])
        self.assertTrue(body["words"])

        first = body["words"][0]
        self.assertEqual({"h", "p", "m", "lv"}, set(first))
        # One language per response: a nested per-language object would triple
        # the payload for no reader.
        self.assertIsInstance(first["m"], str)
        self.assertTrue(first["m"])

    async def test_dictionary_repeats_are_answered_from_the_client_cache(self):
        headers = await self._bearer()
        first = await self.client.get("/api/v3/android/dictionary", headers=headers)
        etag = first.headers["ETag"]
        self.assertTrue(etag)

        again = await self.client.get(
            "/api/v3/android/dictionary",
            headers={**headers, "If-None-Match": etag},
        )
        self.assertEqual(304, again.status_code)
        self.assertEqual(etag, again.headers["ETag"])
        self.assertEqual(b"", again.content)

    async def test_dictionary_requires_a_bearer_token(self):
        anonymous = await self.client.get("/api/v3/android/dictionary")
        self.assertEqual(401, anonymous.status_code)
        self.assertFalse(anonymous.json()["ok"])

    async def test_dictionary_identity_is_never_taken_from_the_query(self):
        headers = await self._bearer()
        response = await self.client.get(
            "/api/v3/android/dictionary?language=ru",
            headers=headers,
        )
        self.assertEqual(422, response.status_code)


class AndroidDictionarySourceTests(unittest.TestCase):
    """The dictionary is read from the Mini App's own word list, not a copy."""

    def test_every_entry_has_the_four_fields_in_one_language(self):
        words = dictionary_for_language("uz")
        self.assertTrue(words)
        for word in words:
            self.assertTrue(word["h"])
            self.assertTrue(word["p"])
            self.assertTrue(word["m"])
            self.assertIsInstance(word["m"], str)

    def test_each_language_returns_the_same_entries(self):
        uz = dictionary_for_language("uz")
        ru = dictionary_for_language("ru")
        tj = dictionary_for_language("tj")
        self.assertEqual(len(uz), len(ru))
        self.assertEqual(len(uz), len(tj))
        self.assertEqual(
            [w["h"] for w in uz],
            [w["h"] for w in ru],
        )
        # Same word, different reading language.
        self.assertNotEqual(uz[0]["m"], ru[0]["m"])

    def test_an_unknown_language_falls_back_the_way_the_backend_does(self):
        self.assertEqual(
            [w["m"] for w in dictionary_for_language("ru")],
            [w["m"] for w in dictionary_for_language("de")],
        )
        self.assertEqual(
            [w["m"] for w in dictionary_for_language("ru")],
            [w["m"] for w in dictionary_for_language(None)],
        )

    def test_the_version_is_stable_between_reads(self):
        self.assertTrue(dictionary_version())
        self.assertEqual(dictionary_version(), dictionary_version())


if __name__ == "__main__":
    unittest.main()
