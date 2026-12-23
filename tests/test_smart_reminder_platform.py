"""D43: the app in use gets the day's reminder, Telegram is the reserve. Real SQL, no provider."""
import asyncio
from datetime import datetime, time, timedelta, timezone
from functools import partial
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sqlalchemy import delete, select, text, update

from app.config import settings as app_settings
from app.db.models.android_push import AndroidPushToken
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.desktop import DesktopDevice, DesktopSession
from app.db.models.learner_pwa_push import LearnerPwaPushSubscription
from app.db.models.smart_reminder import (
    SmartReminderCapability, SmartReminderPreference, SmartReminderRouting,
)
from app.db.models.user import User
from app.services import smart_reminder_platform as platform
from app.services.smart_reminder_android import (
    GRANT, AndroidStudyClaim, AndroidStudyReceipt, read_android_admission,
)
from app.services.smart_reminder_cadence import OBSERVED_RULES
from app.services.smart_reminder_capabilities import SmartCapabilityPatch, SmartReminderCapabilityService
from app.services.smart_reminder_destination import SmartReminderDestinationService
from app.services.smart_reminder_open import SmartOpenReport, SmartReminderOpenService
from app.services.smart_reminder_policy_context import read_observed_learning
from app.services.smart_reminder_preferences import SmartReminderActor, SmartReminderError
from app.services.smart_reminder_rollout import SmartReminderAdmissionService
from app.services.smart_reminder_reserve import SILENT, SmartReminderReserveService
from app.services.smart_reminder_runtime import SmartReminderRuntime
from app.services.smart_reminder_shadow_queue import ATTEMPT, JOB
from tests import test_smart_reminder_rollout as rollout
from tests import test_smart_reminder_telegram as telegram
from tests.test_smart_reminder_legacy_backfill import PG_URL
from tests.test_smart_reminder_runtime import open_rollout


ROUTING = SmartReminderRouting.__table__
ROOT = Path(__file__).resolve().parents[1]
WINDOW = timedelta(days=30)
UTC = timezone.utc


def opened_to(users="", percent=0, first="1.7.38"):
    return patch.multiple(app_settings, SMART_REMINDER_PLATFORM_CHOICE_USER_IDS=users,
        SMART_REMINDER_PLATFORM_CHOICE_PERCENT=percent, SMART_REMINDER_PLATFORM_MIN_ANDROID=first)


class SwitchTests(unittest.TestCase):
    def test_the_switch_is_closed_by_default(self):
        from app.config import Settings
        fields = Settings.model_fields
        self.assertEqual(fields["SMART_REMINDER_PLATFORM_CHOICE_USER_IDS"].default, "")
        self.assertEqual(fields["SMART_REMINDER_PLATFORM_CHOICE_PERCENT"].default, 0)
        with opened_to():
            self.assertFalse(any(platform.platform_choice_open(u) for u in range(1, 2000)))

    def test_listed_accounts_come_first_then_a_growing_share(self):
        with opened_to(" 7, x, -4, 0, 12 ,"):
            self.assertEqual([u for u in range(1, 2000) if platform.platform_choice_open(u)], [7, 12])
        def share(percent):
            with opened_to(percent=percent):
                return {u for u in range(1, 4001) if platform.platform_choice_open(u)}
        tenth, half = share(10), share(50)
        self.assertTrue(320 < len(tenth) < 480, len(tenth))
        self.assertTrue(tenth < half)  # A later stage never takes an earlier account back.
        self.assertEqual(len(share(100)), 4000)
        with opened_to(percent=100):
            self.assertFalse(any(platform.platform_choice_open(u) for u in (0, -1, None, True, "1")))

    def test_only_a_build_with_the_clock_fix_counts(self):
        with opened_to(first="1.7.38"):
            self.assertEqual([platform.trusts_server_time(v) for v in
                ("1.7.37", "1.7.38", "1.8.0", "1.7.38-qa", "", None, "synthetic")],
                [False, True, True, True, False, False, False])
        for unnamed in ("", "soon"):
            with opened_to(first=unnamed):
                self.assertFalse(platform.trusts_server_time("9.9.9"))

    def test_the_phone_gets_fifteen_minutes_and_five_just_before_midnight(self):
        end = datetime(2026, 12, 25, tzinfo=UTC)
        for clock, waits in ((time(20), 15), (time(23, 30), 15), (time(23, 31), 5), (time(23, 40), 5)):
            at = datetime.combine(datetime(2026, 12, 24), clock, UTC)
            self.assertEqual(platform.silence_ends(at, end) - at, timedelta(minutes=waits), clock)

    def test_seven_whole_days_count_and_the_eighth_never(self):
        now = datetime(2026, 12, 24, 23, 59, tzinfo=UTC)
        self.assertEqual(platform.opened_since(now), datetime(2026, 12, 17, tzinfo=UTC))
        self.assertGreater(platform.opened_since(now), now - timedelta(days=8))


class PlatformChecks:
    """One learner with Telegram and an Android app; the day's reminder is at 14:00."""
    postgres = False
    sealed_subscription = rollout.AdmissionChecks.sealed_subscription

    async def asyncSetUp(self):
        cls = telegram.PostgreSQLTelegramTests if self.postgres else telegram.SQLiteTelegramTests
        self.q = cls(methodName="test_admin_pause_after_prepare_stops_provider")
        await self.q.asyncSetUp()
        self.addAsyncCleanup(self.q.asyncTearDown)
        self.sent, self.woken, self.epoch = [], [], str(uuid4())
        self.q.settings.SMART_REMINDER_ANDROID_WAKE_ENABLED = True
        self.switch = opened_to("1")
        self.switch.start()
        self.addCleanup(self.stop_switch)
        await self.phone("phone")
        await self.opened("phone", days_ago=1)
        await open_rollout(self.q.sessions, self.q.tick)

    def stop_switch(self):
        if self.switch is not None:
            self.switch.stop()
            self.switch = None

    def reopen(self, *args, **kwargs):
        self.stop_switch()
        self.switch = opened_to(*args, **kwargs)
        self.switch.start()

    # The learner's devices ------------------------------------------------------------------------

    async def phone(self, device, *, version="1.7.38", zone="Etc/UTC", reported=timedelta(seconds=1)):
        async with self.q.sessions.begin() as s:
            # The hourly background request keeps last_seen_at fresh in a closed app.
            s.add(DesktopDevice(id=device, user_id=1, platform="android", app_version=version,
                installation_key_hash=device + "-key", last_seen_at=self.q.tick))
            await s.flush()
            s.add(DesktopSession(id=device + "-session", device_id=device, refresh_token_hash=device + "-refresh",
                expires_at=self.q.now + timedelta(days=60)))
            s.add(AndroidPushToken(device_id=device, token="synthetic-" + device, timezone_name=zone,
                notifications_allowed=True, study_reminders_enabled=False))
            s.add(SmartReminderCapability(user_id=1, device_id=device, generation=1, protocol_version=1,
                autonomous_study_disabled=True, study_notifications_allowed=True,
                observed_at=self.observed(reported), expires_at=self.q.tick - reported + timedelta(hours=36)))

    def observed(self, ago=timedelta(seconds=1)):
        # The preference reader looks at the real clock; the fixture's day has its own.
        return min(self.q.tick, self.q.now) - ago

    async def report(self, device="phone"):
        """The phone's routine report on a later day."""
        async with self.q.sessions.begin() as s:
            await s.execute(update(SmartReminderCapability).where(SmartReminderCapability.device_id == device).values(
                observed_at=self.observed(), expires_at=self.q.tick + timedelta(hours=36)))

    async def opened(self, device, *, days_ago):
        async with self.q.sessions.begin() as s:
            s.add(CourseMiniAppEvent(user_id=1, event_name="android_app_opened", source="android_app",
                dedupe_key=f"android-open:{device}:{days_ago}", created_at=self.q.tick - timedelta(days=days_ago),
                payload_json=json.dumps({"platform": "android", "device_id": device})))

    async def forget_opens(self):
        async with self.q.sessions.begin() as s:
            await s.execute(delete(CourseMiniAppEvent).where(CourseMiniAppEvent.event_name == "android_app_opened"))

    async def iphone(self, *, opened_days_ago):
        async with self.q.sessions.begin() as s:
            s.add(DesktopDevice(id="iphone", user_id=1, platform="pwa", app_version="pwa",
                installation_key_hash="iphone-key"))
            await s.flush()
            s.add(DesktopSession(id="iphone-session", device_id="iphone", refresh_token_hash="iphone-refresh",
                expires_at=self.q.now + timedelta(days=60)))
            sealed, endpoint = self.sealed_subscription()
            s.add(LearnerPwaPushSubscription(id=str(uuid4()), device_id="iphone", endpoint_hash=endpoint,
                encrypted_payload=sealed, created_at=self.q.tick, updated_at=self.q.tick))
            s.add(CourseMiniAppEvent(user_id=1, event_name="miniapp_opened", source="pwa_course_v3",
                dedupe_key="pwa-course-v3:miniapp-opened:hsk1:fixture",
                created_at=self.q.tick - timedelta(days=opened_days_ago)))
        config = ("private-key-test", "mailto:test@example.com", self.fernet)
        self.pushes = AsyncMock(return_value=201)
        for target, value in (("app.services.learner_pwa_push.sender_config", {"return_value": config}),
                ("app.services.smart_reminder_pwa.sender_config", {"return_value": config}),
                ("app.services.smart_reminder_pwa.send_webpush", {"new": self.pushes})):
            patcher = patch(target, **value)
            patcher.start()
            self.addCleanup(patcher.stop)

    async def no_telegram(self):
        async with self.q.sessions.begin() as s:
            await s.execute(update(User).where(User.id == 1).values(telegram_id=None))

    # The server -----------------------------------------------------------------------------------

    def runtime(self):
        async def send(envelope):
            self.sent.append((envelope.job_id, self.q.tick))
            return SimpleNamespace(message_id=77)
        async def wake(targets, *, ttl_seconds):
            self.woken.extend(t.device_id for t in targets)
            return [True] * len(targets)
        # The rules and readers of `build_rules_runtime`; only the bot and FCM are ours.
        return SmartReminderRuntime(self.q.settings, self.q.sessions, enabled=True, calibration=OBSERVED_RULES,
            history_window=WINDOW, coverage_reader=read_observed_learning,
            android_admission_reader=partial(read_android_admission, history_window=WINDOW),
            telegram_send=send, clock=lambda: self.q.tick, admission=True, android_wake=wake)

    async def tick(self, *clock, times=1):
        if clock:
            hour, minute = clock
            self.q.tick = self.q.tick.replace(hour=hour, minute=minute)
        for _ in range(times):
            self.results = await self.runtime().tick()

    async def planned(self):
        """Hold, review and plan: the day's job is ready before 14:00."""
        await self.tick(times=3)
        return await self.job()

    async def job(self):
        jobs = sorted(await self.q.rows(JOB), key=lambda j: j["local_day"])
        return dict(jobs[-1]) if jobs else None

    async def owner(self):
        row, = await self.q.rows(ROUTING)
        return row["state"], row["generation"]

    async def attempts(self):
        rows = sorted(await self.q.rows(ATTEMPT), key=lambda a: a["channel"])
        return [(a["channel"], a["state"], a["reason_code"]) for a in rows]

    # The phone ------------------------------------------------------------------------------------

    def actor(self, device="phone"):
        return SmartReminderActor(1, "android", device_id=device, session_id=device + "-session",
            access_expires_at=self.q.tick + timedelta(minutes=15))

    async def ask(self, device="phone", *, job_id=None):
        """What the app does when it wakes: is something due, then claim it."""
        async with self.q.sessions.begin() as s:
            service = self.runtime().android(s)
            due = await service.due(self.actor(device))
            if job_id is None and "job_id" not in due:
                return due
            body = AndroidStudyClaim(version=1, request_id=str(uuid4()), local_epoch=self.epoch,
                capability_generation=due.get("capability_generation", 1),
                preference_revision=due.get("preference_revision", 2), grant_epoch=due.get("grant_epoch", 1))
            return await service.claim(self.actor(device), job_id or due["job_id"], body)

    async def answer(self, grant, outcome, *, body=None, device="phone"):
        body = body or AndroidStudyReceipt(version=1, grant_id=grant["grant_id"], receipt_id=str(uuid4()),
            local_epoch=self.epoch, outcome=outcome)
        async with self.q.sessions.begin() as s:
            return await self.runtime().android(s).receipt(self.actor(device), grant["job_id"], body), body

    # The owner's ten cases ------------------------------------------------------------------------

    async def test_01_an_app_in_use_is_the_only_place(self):
        job = await self.planned()
        self.assertEqual((job["selected_channel"], job["selected_device_id"]), ("android", "phone"))
        self.assertEqual(await self.owner(), ("telegram", 1))  # Only the day's job goes to the phone.
        await self.tick(14, 0)
        self.assertEqual(self.woken, ["phone"])
        grant = await self.ask()
        self.assertTrue(grant["dispatch_allowed"], grant)
        await self.answer(grant, "client_posted_unverified")
        for clock in ((14, 15), (14, 16), (18, 0), (23, 58)):
            await self.tick(*clock)
        self.assertEqual(self.sent, [])
        self.assertEqual(await self.attempts(),
                         [("android", "client_posted_unverified", "client_posted_unverified")])

    async def test_02_a_silent_phone_loses_the_day_after_fifteen_minutes_and_wakes_to_nothing(self):
        job = await self.planned()
        await self.tick(14, 0)
        await self.tick(14, 14)
        self.assertEqual(self.sent, [])
        await self.tick(14, 15)
        self.assertEqual([j for j, _ in self.sent], [job["id"]])
        self.assertEqual((await self.job())["state"], "provider_accepted")
        self.assertEqual(await self.attempts(), [("android", "cancelled", SILENT),
                                                 ("telegram", "provider_accepted", "telegram_provider_accepted")])
        await self.tick(14, 20)
        self.assertEqual((await self.ask())["reason"], "android_no_due_job")  # The phone is on again.
        with self.assertRaisesRegex(SmartReminderError, "android_study_job_not_found"):
            await self.ask(job_id=job["id"])  # It still held an earlier answer about this job.
        await self.tick(20, 0, times=2)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(await self.q.rows(GRANT), [])
        self.assertEqual(await self.owner(), ("telegram", 1))
        # One silent day moves nothing: tomorrow the phone is first again.
        self.q.tick = (self.q.tick + timedelta(days=1)).replace(hour=0, minute=5)
        await self.report()
        self.assertEqual((await self.planned())["selected_channel"], "android")
        self.assertEqual(await self.owner(), ("telegram", 1))

    async def test_02b_opening_the_reserve_message_is_counted_for_telegram(self):
        job = await self.planned()
        await self.tick(14, 0)
        await self.tick(14, 15)
        accepted, = [a for a in await self.q.rows(ATTEMPT) if a["channel"] == "telegram"]
        self.q.tick += timedelta(minutes=5)
        with (patch.object(self.q.settings, "SMART_REMINDER_ANALYSIS_ENABLED", True, create=True),
                patch.object(self.q.settings, "BOT_TOKEN", "synthetic-bot-token", create=True)):
            opens = SmartReminderOpenService(self.q.settings, clock=lambda: self.q.tick)
            actor = SmartReminderActor(1, "telegram", telegram_id=3001)
            body = SmartOpenReport(version=1, proof=opens.proof(actor, job["id"], accepted["id"]))
            async with self.q.sessions.begin() as s:
                answer = await opens.record(s, actor, job["id"], body)
        self.assertEqual((answer["observed"], answer["reason"]), (True, "open_observed"))

    async def test_03_a_phone_that_could_not_show_it_passes_the_day_to_telegram(self):
        job = await self.planned()
        await self.tick(14, 0)
        grant = await self.ask()
        first, body = await self.answer(grant, "client_declined_before_post")
        await self.tick(14, 1)
        self.assertEqual([j for j, _ in self.sent], [job["id"]])
        self.assertEqual(await self.attempts(),
                         [("android", "confirmed_not_displayed", "client_declined_before_post"),
                          ("telegram", "provider_accepted", "telegram_provider_accepted")])
        # The phone never got our reply and reports again: the same answer, no second message.
        again, _ = await self.answer(grant, None, body=body)
        self.assertEqual(again, first)
        await self.tick(14, 30, times=2)
        self.assertEqual(len(self.sent), 1)

    async def test_04_a_grant_without_an_answer_is_never_sent_elsewhere(self):
        await self.planned()
        await self.tick(14, 0)
        self.assertTrue((await self.ask())["dispatch_allowed"])
        for clock in ((14, 15), (14, 40), (23, 58)):
            await self.tick(*clock)
        self.assertEqual(self.sent, [])
        self.assertEqual([a[:2] for a in await self.attempts()], [("android", "in_flight")])

    async def test_04b_an_unknown_answer_is_never_sent_elsewhere_either(self):
        await self.planned()
        await self.tick(14, 0)
        await self.answer(await self.ask(), "client_outcome_unknown")
        await self.tick(14, 30, times=2)
        self.assertEqual(self.sent, [])

    async def test_05_an_app_unopened_for_eight_days_leaves_the_day_to_telegram(self):
        await self.forget_opens()
        await self.opened("phone", days_ago=8)
        job = await self.planned()  # last_seen_at and the report are from this minute.
        self.assertEqual(job["selected_channel"], "telegram")
        await self.tick(14, 0)
        self.assertEqual([j for j, _ in self.sent], [job["id"]])
        self.assertEqual(self.woken, [])

    async def test_05b_a_lesson_in_the_app_counts_as_opening_it(self):
        await self.forget_opens()
        async with self.q.sessions.begin() as s:
            event = (await s.scalars(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "lesson_completed").order_by(
                CourseMiniAppEvent.created_at.desc()).limit(1))).one()
            event.source, event.payload_json = "android_course", json.dumps({"device_id": "phone"})
        self.assertEqual((await self.planned())["selected_channel"], "android")

    async def test_06_notifications_switched_off_moves_the_reminder_from_the_next_day(self):
        self.assertEqual((await self.planned())["selected_channel"], "android")
        async with self.q.sessions.begin() as s:  # The phone reports the refusal itself.
            actor = SmartReminderActor(1, "android", device_id="phone", session_id="phone-session",
                access_expires_at=datetime.now(UTC) + timedelta(minutes=15))
            await SmartReminderCapabilityService(s).patch(actor, SmartCapabilityPatch(expected_generation=1,
                protocol_version=1, autonomous_study_disabled=True, study_notifications_allowed=False))
        self.assertEqual((await self.job())["reason_code"], "android_study_capability_lost")
        await self.tick(14, 20, times=2)
        self.assertEqual(self.sent, [])
        self.q.tick = (self.q.tick + timedelta(days=1)).replace(hour=0, minute=5)
        job = await self.planned()
        self.assertEqual(job["selected_channel"], "telegram")
        await self.tick(14, 0)
        self.assertEqual([j for j, _ in self.sent], [job["id"]])
        self.assertEqual(await self.owner(), ("telegram", 1))  # The owner row never moved.

    async def test_07_a_lesson_before_the_reserve_sends_nothing(self):
        await self.planned()
        await self.tick(14, 0)
        self.q.moment = self.q.tick
        await self.q.study(order=5, days_ago=0, hour=14)
        await self.tick(14, 15, times=2)
        self.assertEqual(self.sent, [])
        job = await self.job()
        self.assertEqual(job["state"], "cancelled")
        self.assertEqual(await self.attempts(), [])
        await self.tick(14, 30)
        self.assertEqual(self.sent, [])

    async def test_07b_a_lesson_after_the_phone_refused_sends_nothing_either(self):
        await self.planned()
        await self.tick(14, 0)
        await self.answer(await self.ask(), "client_declined_before_post")
        self.q.moment = self.q.tick
        await self.q.study(order=5, days_ago=0, hour=14)
        await self.tick(14, 1, times=2)
        self.assertEqual(self.sent, [])

    async def test_08_at_23_40_the_reserve_comes_after_five_minutes(self):
        async with self.q.sessions.begin() as s:
            await s.execute(update(SmartReminderPreference).values(time_mode="manual_locked",
                manual_time_local=time(23, 40)))
        job = await self.planned()
        self.assertEqual(job["selected_channel"], "android")
        await self.tick(23, 40)
        await self.tick(23, 44)
        self.assertEqual(self.sent, [])
        await self.tick(23, 45)
        self.assertEqual([j for j, _ in self.sent], [job["id"]])

    async def test_08b_a_day_is_never_given_to_an_app_after_its_time(self):
        """So a phone always has the whole wait, counted from the reminder's own time."""
        with patch.object(SmartReminderDestinationService, "select", AsyncMock(side_effect=RuntimeError)):
            self.assertIsNone((await self.planned())["selected_channel"])  # Reserved, no app yet.
        await self.tick(14, 1)
        await self.tick(14, 30)
        self.assertIsNone((await self.job())["selected_channel"])
        self.assertEqual((self.sent, self.woken), ([], []))

    async def lock(self, channel):
        async with self.q.sessions.begin() as s:
            await s.execute(update(SmartReminderPreference).values(channel_mode="manual_locked",
                preferred_channel=channel))

    async def test_09_a_learner_who_chose_telegram_gets_it_there(self):
        await self.lock("telegram")
        job = await self.planned()
        self.assertEqual(job["selected_channel"], "telegram")
        await self.tick(14, 0)
        self.assertEqual([j for j, _ in self.sent], [job["id"]])
        self.assertEqual(self.woken, [])

    async def test_09b_a_learner_who_chose_android_gets_it_only_there(self):
        await self.lock("android")
        job = await self.planned()
        self.assertEqual(job["selected_channel"], "android")
        self.assertEqual((await self.owner())[0], "held")  # The native owner has no reserve.
        for clock in ((14, 0), (14, 16), (15, 0)):
            await self.tick(*clock)
        self.assertEqual(self.sent, [])
        self.assertTrue((await self.ask())["dispatch_allowed"])  # The phone may still come late.

    async def test_10_two_server_processes_send_one_message(self):
        if not self.postgres:
            self.skipTest("Independent PostgreSQL transactions required")
        await self.planned()
        await self.tick(14, 0)
        self.q.tick = self.q.tick.replace(minute=15)
        await asyncio.gather(*(self.runtime().tick() for _ in range(3)))
        await self.tick(14, 16)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual([a[:2] for a in await self.attempts()],
                         [("android", "cancelled"), ("telegram", "provider_accepted")])

    async def test_10b_a_phone_asking_at_the_same_moment_never_shows_it_twice(self):
        if not self.postgres:
            self.skipTest("Independent PostgreSQL transactions required")
        job = await self.planned()
        await self.tick(14, 0)
        self.q.tick = self.q.tick.replace(minute=15)
        async def late():
            try:
                return (await self.ask(job_id=job["id"])).get("dispatch_allowed") is True
            except SmartReminderError:
                return False
        shown, _ = await asyncio.gather(late(), self.runtime().tick())
        await self.tick(14, 16)
        self.assertEqual(len(self.sent) + shown, 1)

    # A wrong clock on the phone -------------------------------------------------------------------

    async def test_11_a_phone_with_a_wrong_clock(self):
        """The server never reads a phone's clock; only the build decides whether it can cope.

        A build before X8 refuses every grant when its clock is off, so it stays on Telegram.
        A build with X8 shows the reminder on time, whatever its clock says."""
        async with self.q.sessions.begin() as s:
            await s.execute(update(DesktopDevice).where(DesktopDevice.id == "phone").values(app_version="1.7.37"))
        self.assertEqual((await self.planned())["selected_channel"], "telegram")
        await self.tick(14, 0)
        self.assertEqual(len(self.sent), 1)
        self.q.tick = (self.q.tick + timedelta(days=1)).replace(hour=0, minute=5)
        async with self.q.sessions.begin() as s:
            await s.execute(update(DesktopDevice).where(DesktopDevice.id == "phone").values(app_version="1.7.38"))
        await self.report()
        self.assertEqual((await self.planned())["selected_channel"], "android")
        await self.tick(14, 0)
        grant = await self.ask()
        # Everything the phone needs is in the reply: server instants, no phone time went up.
        self.assertTrue(grant["dispatch_allowed"])
        self.assertEqual(datetime.fromisoformat(grant["issued_at"].replace("Z", "+00:00")), self.q.tick)
        self.assertFalse([name for name in AndroidStudyClaim.model_fields if "time" in name or name.endswith("_at")])
        await self.answer(grant, "client_posted_unverified")
        await self.tick(14, 30)
        self.assertEqual(len(self.sent), 1)

    async def test_11b_a_wrong_clock_that_still_refuses_the_grant_is_covered_by_the_reserve(self):
        await self.planned()
        await self.tick(14, 0)
        await self.answer(await self.ask(), "client_declined_before_post")
        await self.tick(14, 1)
        self.assertEqual(len(self.sent), 1)

    # The switch and the other devices -------------------------------------------------------------

    async def test_the_weekly_report_counts_shown_studied_and_the_reserve(self):
        if not self.postgres:
            self.skipTest("The report runs on PostgreSQL")
        async def report(percent):
            query = text((ROOT / "scripts/smart_platform_choice_report.sql").read_text())
            day = self.q.tick.date()
            async with self.q.sessions() as s:
                return [dict(row) for row in (await s.execute(query, {
                    "percent": percent, "first_day": day, "last_day": day})).mappings()]
        self.assertEqual(await report(100), [])
        await self.planned()
        await self.tick(14, 0)
        await self.tick(14, 15)
        self.q.moment = self.q.tick
        await self.q.study(order=5, days_ago=0, hour=16)
        row, = await report(100)
        self.assertEqual({k: int(v) for k, v in row.items()}, dict(opened=1, accounts=1, due_days=1, shown=1,
            shown_pct=100, studied_after=1, studied_pct=100, silent_reserve=1, refused_reserve=0, phone_no_answer=0))
        # The report splits accounts exactly as the switch does.
        place = platform.choice_bucket(1)
        self.assertEqual([(await report(p))[0]["opened"] for p in (place, place + 1)], [False, True])

    async def test_a_closed_switch_keeps_todays_order(self):
        self.reopen()
        job = await self.planned()
        self.assertEqual(job["selected_channel"], "telegram")
        await self.tick(14, 0)
        self.assertEqual(len(self.sent), 1)

    async def test_closing_the_switch_in_the_middle_of_a_day_loses_nothing(self):
        job = await self.planned()
        self.assertEqual(job["selected_channel"], "android")
        self.reopen()
        await self.tick(14, 0)
        self.assertEqual((await self.ask())["reason"], "android_admission_unavailable")
        await self.tick(14, 15)
        self.assertEqual([j for j, _ in self.sent], [job["id"]])

    async def test_an_old_phone_in_a_drawer_does_not_silence_the_one_in_use(self):
        await self.phone("drawer", version="1.7.30", reported=timedelta(days=3))
        job = await self.planned()
        self.assertEqual((job["selected_channel"], job["selected_device_id"]), ("android", "phone"))
        await self.tick(14, 0)
        self.assertTrue((await self.ask())["dispatch_allowed"])

    async def test_an_old_build_that_can_post_by_itself_keeps_the_account_out(self):
        await self.phone("ancient", version="1.7.20")
        async with self.q.sessions.begin() as s:
            await s.execute(delete(SmartReminderCapability).where(SmartReminderCapability.device_id == "ancient"))
        self.assertIsNone(await self.planned())
        self.assertEqual(await self.q.rows(ROUTING), [])

    async def test_of_two_phones_the_one_with_more_lessons_is_chosen(self):
        await self.phone("a-tablet")
        await self.opened("a-tablet", days_ago=0)
        async with self.q.sessions.begin() as s:
            rows = (await s.scalars(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "lesson_completed"))).all()
            for row in rows:
                row.source = "android_course"
                row.payload_json = json.dumps({"device_id": "phone", "result": {"ok": True, "duplicate": False,
                    "completed_lesson": row.lesson_order, "gamification": {"duplicate": False, "awarded_xp": 1}}})
        job = await self.planned()
        self.assertEqual((job["selected_channel"], job["selected_device_id"]), ("android", "phone"))

    async def test_a_phone_silent_for_a_day_and_a_half_leaves_the_day_to_telegram_on_time(self):
        async with self.q.sessions.begin() as s:
            await s.execute(update(SmartReminderCapability).values(observed_at=self.q.tick - timedelta(hours=37),
                expires_at=self.q.tick - timedelta(hours=1)))
        job = await self.planned()
        self.assertEqual(job["selected_channel"], "telegram")
        await self.tick(14, 0)
        self.assertEqual([at for _, at in self.sent], [self.q.tick])

    async def test_an_iphone_opened_this_week_comes_before_telegram_and_after_android(self):
        await self.iphone(opened_days_ago=2)
        self.assertEqual((await self.planned())["selected_channel"], "android")
        self.q.tick = (self.q.tick + timedelta(days=1)).replace(hour=0, minute=5)
        await self.forget_opens()
        job = await self.planned()
        self.assertEqual((job["selected_channel"], job["selected_device_id"]), ("pwa", "iphone"))
        await self.tick(14, 0)
        self.pushes.assert_awaited_once()
        self.assertEqual(self.sent, [])

    async def test_an_iphone_unopened_for_eight_days_comes_after_telegram(self):
        await self.iphone(opened_days_ago=8)
        await self.forget_opens()
        self.assertEqual((await self.planned())["selected_channel"], "telegram")

    async def test_without_telegram_the_app_in_use_wins_and_an_unused_one_is_better_than_none(self):
        await self.no_telegram()
        await self.iphone(opened_days_ago=2)
        self.assertEqual((await self.planned())["selected_channel"], "android")
        self.assertEqual((await self.owner())[0], "pwa")
        await self.tick(14, 0)
        grant = await self.ask()
        self.assertTrue(grant["dispatch_allowed"], grant)
        await self.answer(grant, "client_posted_unverified")
        self.q.tick = (self.q.tick + timedelta(days=1)).replace(hour=0, minute=5)
        await self.report()
        await self.forget_opens()
        self.assertEqual((await self.planned())["selected_channel"], "pwa")
        async with self.q.sessions.begin() as s:
            await s.execute(delete(CourseMiniAppEvent).where(CourseMiniAppEvent.event_name == "miniapp_opened"))
        self.q.tick += timedelta(days=1)
        await self.report()
        self.assertIn((await self.planned())["selected_channel"], {"android", "pwa"})

    async def test_android_alone_has_no_reserve_and_keeps_its_turn(self):
        await self.no_telegram()
        await self.forget_opens()  # Nothing else is left, so an unopened app will do.
        job = await self.planned()
        self.assertEqual((job["selected_channel"], (await self.owner())[0]), ("android", "held"))
        await self.tick(14, 0)
        await self.tick(14, 30)
        self.assertEqual((await self.job())["state"], "pending")
        self.assertTrue((await self.ask())["dispatch_allowed"])

    async def test_an_account_with_a_guessed_zone_takes_the_phones_own_zone(self):
        """A phone shows a reminder only in its own zone; `Etc/GMT-5` is the server's guess."""
        async def zones(phone, saved="Etc/GMT-5"):
            async with self.q.sessions.begin() as s:
                await s.execute(update(AndroidPushToken).values(timezone_name=phone))
                await s.execute(update(SmartReminderPreference).values(timezone_name=saved))
        async def saved():
            row, = await self.q.rows(SmartReminderPreference.__table__)
            return row["timezone_name"]
        await zones("Asia/Seoul")  # Another clock: the learner's saved one stays.
        await self.tick(times=2)
        self.assertEqual(await saved(), "Etc/GMT-5")
        async with self.q.sessions.begin() as s:
            await s.execute(delete(JOB))
        await zones("Asia/Tashkent")
        self.reopen()
        await self.tick(times=2)
        self.assertEqual(await saved(), "Etc/GMT-5")  # A closed switch changes nothing.
        async with self.q.sessions.begin() as s:
            await s.execute(delete(JOB))
        self.reopen("1")
        job = await self.planned()
        self.assertEqual(await saved(), "Asia/Tashkent")
        self.assertEqual((job["selected_channel"], job["timezone_name"]), ("android", "Asia/Tashkent"))

    async def test_a_ready_job_keeps_the_guessed_zone_until_the_day_is_over(self):
        self.reopen()
        async with self.q.sessions.begin() as s:
            await s.execute(update(SmartReminderPreference).values(timezone_name="Etc/GMT-5"))
        before = await self.planned()
        async with self.q.sessions.begin() as s:
            await s.execute(update(AndroidPushToken).values(timezone_name="Asia/Tashkent"))
        self.reopen("1")
        await self.tick(times=2)
        self.assertEqual(await self.job(), before)

    async def updated(self):
        async with self.q.sessions.begin() as s:
            await s.execute(update(DesktopDevice).where(DesktopDevice.id == "phone").values(app_version="1.7.39"))

    async def test_an_app_updated_since_the_review_still_gets_the_day(self):
        """The review names the installed build, so an update makes it stale until the
        rotation reaches the account again, hours later. Due work re-attests it first."""
        await self.planned()
        await self.updated()
        with patch.object(SmartReminderAdmissionService, "step", AsyncMock(return_value=())):  # Elsewhere.
            await self.tick(14, 0)
            self.assertTrue((await self.ask())["dispatch_allowed"])

    async def test_an_app_updated_while_the_phone_was_silent_does_not_stop_the_reserve(self):
        job = await self.planned()
        with patch.object(SmartReminderAdmissionService, "step", AsyncMock(return_value=())):
            await self.tick(14, 0)
            await self.updated()
            await self.tick(14, 15)
        self.assertEqual([j for j, _ in self.sent], [job["id"]])

    async def test_a_job_telegram_cannot_take_now_does_not_hold_back_the_others(self):
        job = await self.planned()
        await self.tick(14, 0)
        self.q.tick = self.q.tick.replace(minute=15)
        runtime = self.runtime()
        with patch.object(SmartReminderReserveService, "hand_over",
                          AsyncMock(side_effect=SmartReminderError("telegram_cohort_unavailable", 409))) as moved:
            await runtime.tick()
            await runtime.tick()
        self.assertEqual(moved.await_count, 1)
        self.assertEqual((await self.job())["selected_channel"], "android")
        self.q.tick = self.q.tick.replace(minute=21)
        await runtime.tick()
        self.assertEqual([j for j, _ in self.sent], [job["id"]])


class SQLitePlatformTests(PlatformChecks, unittest.IsolatedAsyncioTestCase):
    pass


@unittest.skipUnless(PG_URL, "Disposable loopback PostgreSQL required")
class PostgreSQLPlatformTests(PlatformChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
