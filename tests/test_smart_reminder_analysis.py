"""Real native source facts, migration, retry/races and analysis-only expiry."""
import asyncio
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import delete, func, insert, select, update

from app.db.base import Base
from app.db.models.user import User
from app.repositories.user_repo import UserRepository
from app.services.smart_reminder_analysis import (
    EVENT, MONTHLY, RESERVATION, RAW_RETENTION, UNAVAILABLE_OUTCOMES, SmartReminderAnalysisService, oldest_month,
)
from tests import test_smart_reminder_android as android

ATTEMPT, GRANT, JOB, PG_URL = android.ATTEMPT, android.GRANT, android.JOB, android.PG_URL

spec = importlib.util.spec_from_file_location("analysis_0137", Path(__file__).resolve().parents[1] /
    "alembic/versions/0137_smart_analysis.py")
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)
spec_shadow = importlib.util.spec_from_file_location("analysis_0138", Path(__file__).resolve().parents[1] /
    "alembic/versions/0138_smart_shadow_analysis.py")
shadow_migration = importlib.util.module_from_spec(spec_shadow)
spec_shadow.loader.exec_module(shadow_migration)
spec_reservation = importlib.util.spec_from_file_location("analysis_0139", Path(__file__).resolve().parents[1] /
    "alembic/versions/0139_smart_reservation_analysis.py")
reservation_migration = importlib.util.module_from_spec(spec_reservation)
spec_reservation.loader.exec_module(reservation_migration)

spec_open = importlib.util.spec_from_file_location("analysis_0140", Path(__file__).resolve().parents[1] /
    "alembic/versions/0140_smart_open_analysis.py")
open_migration = importlib.util.module_from_spec(spec_open)
spec_open.loader.exec_module(open_migration)

spec_study = importlib.util.spec_from_file_location("analysis_0141", Path(__file__).resolve().parents[1] /
    "alembic/versions/0141_smart_study_analysis.py")
study_migration = importlib.util.module_from_spec(spec_study)
spec_study.loader.exec_module(study_migration)


spec_activity = importlib.util.spec_from_file_location("analysis_0142", Path(__file__).resolve().parents[1] /
    "alembic/versions/0142_smart_activity_analysis.py")
activity_migration = importlib.util.module_from_spec(spec_activity)
spec_activity.loader.exec_module(activity_migration)


spec_return = importlib.util.spec_from_file_location("analysis_0143", Path(__file__).resolve().parents[1] /
    "alembic/versions/0143_smart_return_analysis.py")
return_migration = importlib.util.module_from_spec(spec_return)
spec_return.loader.exec_module(return_migration)


spec_baseline = importlib.util.spec_from_file_location("analysis_0144", Path(__file__).resolve().parents[1] /
    "alembic/versions/0144_smart_baseline.py")
baseline_migration = importlib.util.module_from_spec(spec_baseline)
spec_baseline.loader.exec_module(baseline_migration)
spec_baseline_outcomes = importlib.util.spec_from_file_location("analysis_0145", Path(__file__).resolve().parents[1] /
    "alembic/versions/0145_smart_baseline_outcomes.py")
baseline_outcomes_migration = importlib.util.module_from_spec(spec_baseline_outcomes)
spec_baseline_outcomes.loader.exec_module(baseline_outcomes_migration)
spec_pwa_analysis = importlib.util.spec_from_file_location("analysis_0149", Path(__file__).resolve().parents[1] /
    "alembic/versions/0149_smart_pwa_analysis_channel.py")
pwa_analysis_migration = importlib.util.module_from_spec(spec_pwa_analysis)
spec_pwa_analysis.loader.exec_module(pwa_analysis_migration)
spec_checkpoint = importlib.util.spec_from_file_location("analysis_0162", Path(__file__).resolve().parents[1] /
    "alembic/versions/0162_smart_analysis_checkpoints.py")
checkpoint_migration = importlib.util.module_from_spec(spec_checkpoint)
spec_checkpoint.loader.exec_module(checkpoint_migration)
spec_baseline_recheck = importlib.util.spec_from_file_location("analysis_0163", Path(__file__).resolve().parents[1] /
    "alembic/versions/0163_smart_baseline_recheck.py")
baseline_recheck_migration = importlib.util.module_from_spec(spec_baseline_recheck)
spec_baseline_recheck.loader.exec_module(baseline_recheck_migration)
spec_situation = importlib.util.spec_from_file_location("analysis_0168", Path(__file__).resolve().parents[1] /
    "alembic/versions/0168_smart_analysis_situation.py")
situation_migration = importlib.util.module_from_spec(spec_situation)
spec_situation.loader.exec_module(situation_migration)
spec_followup = importlib.util.spec_from_file_location("analysis_0169", Path(__file__).resolve().parents[1] /
    "alembic/versions/0169_smart_followup_shadow.py")
followup_migration = importlib.util.module_from_spec(spec_followup)
spec_followup.loader.exec_module(followup_migration)
from app.db.models.smart_reminder_analysis import SmartReminderAnalysisSituationMonthly
SITUATION = SmartReminderAnalysisSituationMonthly.__table__
from app.db.models.smart_reminder_analysis import SmartReminderBaselineMember, SmartReminderBaselineTotal
BASELINE_MEMBER, BASELINE_TOTAL = SmartReminderBaselineMember.__table__, SmartReminderBaselineTotal.__table__
from app.db.models.smart_reminder_analysis import SmartReminderAnalysisCheckpoint
CHECKPOINT = SmartReminderAnalysisCheckpoint.__table__


class AnalysisChecks:
    postgres = False

    async def asyncSetUp(self):
        if self.postgres and not PG_URL:
            self.skipTest("Owned loopback PostgreSQL required")
        cls = android.PostgreSQLAndroidProtocolTests if self.postgres else android.SQLiteAndroidProtocolTests
        self.case = cls(methodName="test_due_is_non_persisting_and_claim_commits_once_before_response")
        if hasattr(self, "sqlite_url"):
            self.case.sqlite_url = self.sqlite_url
        await self.case.asyncSetUp()
        self.engine, self.sessions = self.case.engine, self.case.sessions
        self.moment = self.case.tick
        self.analysis = SmartReminderAnalysisService(self.sessions, clock=lambda: self.moment)
        async with self.sessions.begin() as session:
            await session.execute(update(JOB).values(created_at=self.moment, updated_at=self.moment))
        async with self.engine.begin() as c:
            await c.run_sync(SITUATION.drop)
            await c.run_sync(CHECKPOINT.drop)
            await c.run_sync(BASELINE_MEMBER.drop)
            await c.run_sync(BASELINE_TOTAL.drop)
            await c.run_sync(RESERVATION.drop)
            await c.run_sync(MONTHLY.drop)
            await c.run_sync(EVENT.drop)
            await c.run_sync(self.migrate, "upgrade")

    async def asyncTearDown(self):
        if hasattr(self, "case"):
            await self.case.asyncTearDown()

    @staticmethod
    def migrate(connection, operation):
        with Operations.context(MigrationContext.configure(connection)):
            if operation == "upgrade":
                migration.upgrade()
                shadow_migration.upgrade()
                reservation_migration.upgrade()
                open_migration.upgrade()
                study_migration.upgrade()
                activity_migration.upgrade()
                return_migration.upgrade()
                baseline_migration.upgrade()
                baseline_outcomes_migration.upgrade()
                pwa_analysis_migration.upgrade()
                checkpoint_migration.upgrade()
                baseline_recheck_migration.upgrade()
                situation_migration.upgrade()
                followup_migration.upgrade()
            else:
                followup_migration.downgrade()
                situation_migration.downgrade()
                baseline_recheck_migration.downgrade()
                checkpoint_migration.downgrade()
                pwa_analysis_migration.downgrade()
                baseline_outcomes_migration.downgrade()
                baseline_migration.downgrade()
                return_migration.downgrade()
                activity_migration.downgrade()
                study_migration.downgrade()
                open_migration.downgrade()
                reservation_migration.downgrade()
                shadow_migration.downgrade()
                migration.downgrade()

    async def rows(self, table):
        async with self.sessions() as session:
            return (await session.execute(select(table))).mappings().all()

    async def capture(self, uid=1, job=None):
        return await self.analysis.capture_job(uid, job or self.case.job_id)

    async def stages(self):
        return {r["stage"] for r in await self.rows(EVENT)}

    async def second_job(self):
        job = dict((await self.rows(JOB))[0])
        job.update(id=str(uuid4()), user_id=2)
        async with self.sessions.begin() as session:
            await session.execute(insert(JOB).values(**job))
        return job["id"]

    async def test_reserved_fact_replay_counts_once_and_source_is_unchanged(self):
        before = await self.rows(JOB)
        self.assertEqual(await self.capture(), 1)
        self.assertEqual(await self.capture(), 0)
        self.assertEqual(await self.rows(JOB), before)
        self.assertEqual(await self.stages(), {"reserved"})
        self.assertEqual((await self.rows(MONTHLY))[0]["fact_count"], 1)
        raw = (await self.rows(EVENT))[0]
        self.assertEqual(raw["expires_at"] - raw["occurred_at"], RAW_RETENTION)

    async def test_actual_native_posted_receipt_is_never_shown_or_learning(self):
        grant = await self.case.claim()
        await self.case.receipt(grant)
        self.assertEqual(await self.capture(), 3)
        self.assertEqual(await self.capture(), 0)
        self.assertEqual(await self.stages(), {"reserved", "in_flight", "client_posted_unverified"})
        self.assertTrue(set(UNAVAILABLE_OUTCOMES).isdisjoint(await self.stages()))
        self.assertEqual(len(await self.rows(GRANT)), 1)

    async def test_in_flight_without_receipt_has_no_final_outcome(self):
        await self.case.claim()
        self.assertEqual(await self.capture(), 2)
        self.assertEqual(await self.stages(), {"reserved", "in_flight"})

    async def test_unknown_receipt_stays_unknown(self):
        grant = await self.case.claim()
        await self.case.receipt(grant, "client_outcome_unknown")
        self.assertEqual(await self.capture(), 3)
        self.assertIn("outcome_unknown", await self.stages())
        self.assertNotIn("client_posted_unverified", await self.stages())

    async def test_precall_decline_preserves_original_day_and_grant(self):
        grant = await self.case.claim()
        await self.case.receipt(grant, "client_declined_before_post")
        before = await self.rows(GRANT)
        self.assertEqual(await self.capture(), 4)
        self.assertIn("confirmed_not_displayed", await self.stages())
        self.assertEqual(await self.rows(GRANT), before)
        self.assertFalse((await self.case.claim())["dispatch_allowed"])

    async def test_unpaired_post_or_shown_state_is_not_display_proof(self):
        grant = await self.case.claim()
        for state in ("client_posted_unverified", "verified_shown"):
            async with self.sessions.begin() as session:
                await session.execute(update(ATTEMPT).values(state=state, resolved_at=self.moment))
            await self.capture()
        self.assertEqual(await self.stages(), {"reserved", "in_flight"})
        self.assertIsNone((await self.rows(GRANT))[0]["receipt_id"])

    async def test_provider_acceptance_is_only_accepted(self):
        async with self.sessions.begin() as session:
            await session.execute(update(JOB).values(selected_channel="telegram", selected_device_id=None,
                policy_version="smart-telegram-v1:synthetic"))
            await session.execute(insert(ATTEMPT).values(id=str(uuid4()), job_id=self.case.job_id,
                attempt_key="t" * 64, channel="telegram", grant_epoch=1, state="provider_accepted",
                prepared_at=self.moment, started_at=self.moment, resolved_at=self.moment,
                expires_at=self.case.expiry))
        self.assertEqual(await self.capture(), 3)
        self.assertIn("provider_accepted", await self.stages())
        self.assertTrue(set(UNAVAILABLE_OUTCOMES).isdisjoint(await self.stages()))

    async def test_shadow_and_unknown_policy_are_not_delivery_metrics(self):
        for version in ("smart-queue-shadow-v1", "unreviewed-v2"):
            async with self.sessions.begin() as session:
                await session.execute(update(JOB).values(policy_version=version))
            self.assertEqual(await self.capture(), 0)
        self.assertEqual(await self.rows(MONTHLY), [])

    async def test_foreign_missing_and_deleted_sources_cannot_create_facts(self):
        self.assertEqual(await self.capture(uid=2), 0)
        self.assertEqual(await self.capture(job=str(uuid4())), 0)
        self.assertEqual(await self.capture(uid=999), 0)
        self.assertEqual(await self.rows(EVENT), [])
        self.assertEqual(await self.rows(MONTHLY), [])

    async def test_submitted_deletion_prevents_recreation(self):
        await self.case._deletion()
        self.assertEqual(await self.capture(), 0)
        self.assertEqual(await self.rows(EVENT), [])

    async def test_future_sources_refused_and_exact_current_time_is_accepted(self):
        async with self.sessions.begin() as session:
            await session.execute(update(JOB).values(created_at=self.moment + timedelta(microseconds=1)))
        self.assertEqual(await self.capture(), 0)
        async with self.sessions.begin() as session:
            await session.execute(update(JOB).values(created_at=self.moment))
        self.assertEqual(await self.capture(), 1)

    async def test_capture_batches_raw_facts_and_monthly_buckets(self):
        attempt_id = str(uuid4())
        async with self.sessions.begin() as session:
            await session.execute(update(JOB).where(JOB.c.id == self.case.job_id).values(
                state="provider_accepted", policy_version="smart-telegram-v1:synthetic",
                selected_channel="telegram", selected_device_id=None, updated_at=self.moment))
            await session.execute(insert(ATTEMPT).values(
                id=attempt_id, job_id=self.case.job_id, attempt_key="b" * 64,
                channel="telegram", device_id=None, grant_epoch=1, state="provider_accepted",
                prepared_at=self.moment-timedelta(seconds=2), started_at=self.moment-timedelta(seconds=1),
                resolved_at=self.moment, expires_at=self.moment+timedelta(minutes=5),
                reason_code="provider_accepted"))
        statements=[]
        def trace(_conn,_cursor,statement,_parameters,_context,_many): statements.append(statement.lower())
        from sqlalchemy import event
        event.listen(self.engine.sync_engine,"before_cursor_execute",trace)
        try:
            self.assertEqual(await self.capture(),3)
        finally:
            event.remove(self.engine.sync_engine,"before_cursor_execute",trace)
        raw_writes=[s for s in statements if "insert into smart_reminder_analysis_events" in s]
        monthly_writes=[s for s in statements if "insert into smart_reminder_analysis_monthly" in s]
        self.assertEqual((len(raw_writes),len(monthly_writes)),(1,1))
        self.assertEqual(len(await self.rows(EVENT)),3)
        self.assertEqual(sum(row["fact_count"] for row in await self.rows(MONTHLY)),3)

    async def test_retention_exact_boundary_and_expired_replay_preserve_source_evidence(self):
        grant = await self.case.claim()
        await self.case.receipt(grant)
        await self.capture()
        before = [await self.rows(table) for table in (JOB, ATTEMPT, GRANT)]
        self.moment += RAW_RETENTION
        dry = await self.analysis.retention()
        self.assertEqual((dry["expired_raw"], dry["removed_raw"]), (3, 0))
        result = await self.analysis.retention(execute=True)
        self.assertEqual(result["removed_raw"], 3)
        self.assertEqual(await self.capture(), 0)
        self.assertEqual(await self.rows(EVENT), [])
        self.assertEqual(sum(r["fact_count"] for r in await self.rows(MONTHLY)), 3)
        self.assertEqual([await self.rows(table) for table in (JOB, ATTEMPT, GRANT)], before)

    async def test_bounded_cleanup_keeps_anonymous_totals_and_other_rows(self):
        other = await self.second_job()
        await self.capture()
        await self.capture(uid=2, job=other)
        self.moment += RAW_RETENTION
        self.assertEqual((await self.analysis.retention(execute=True, limit=1))["removed_raw"], 1)
        self.assertEqual(len(await self.rows(EVENT)), 1)
        self.assertEqual((await self.analysis.retention(execute=True, limit=1))["removed_raw"], 1)
        self.assertEqual(sum(r["fact_count"] for r in await self.rows(MONTHLY)), 2)
        self.assertEqual(len(await self.rows(JOB)), 2)

    async def test_monthly_expiry_is_twelve_calendar_buckets(self):
        await self.capture()
        self.moment = self.moment.replace(year=self.moment.year + 1)
        result = await self.analysis.retention(execute=True)
        self.assertEqual(result["removed_monthly"], 1)
        self.assertEqual(await self.rows(MONTHLY), [])
        self.assertEqual(len(await self.rows(JOB)), 1)

    async def test_ambiguous_cleanup_flags_and_unbounded_batches_are_refused(self):
        for values in ({"execute": "false"}, {"execute": 1}, {"limit": True}, {"limit": 0}, {"limit": 129}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                await self.analysis.retention(**values)

    async def test_real_account_purge_removes_only_owned_analysis_and_retains_anonymous_totals(self):
        other = await self.second_job()
        await self.capture()
        await self.capture(uid=2, job=other)
        async with self.sessions.begin() as session:
            await UserRepository(session)._delete_account(await session.get(User, 1))
        self.assertEqual([r["user_id"] for r in await self.rows(EVENT)], [2])
        self.assertEqual(sum(r["fact_count"] for r in await self.rows(MONTHLY)), 2)
        self.assertEqual(await self.capture(), 0)

    async def test_fk_user_purge_is_additional_guard(self):
        await self.capture()
        async with self.sessions.begin() as session:
            await session.execute(delete(User).where(User.id == 1))
        self.assertEqual(await self.rows(EVENT), [])
        self.assertEqual(sum(r["fact_count"] for r in await self.rows(MONTHLY)), 1)

    async def test_analysis_failure_rolls_back_analysis_without_erasing_committed_delivery(self):
        grant = await self.case.claim()
        await self.case.receipt(grant)
        before = [await self.rows(table) for table in (JOB, ATTEMPT, GRANT)]
        original = self.analysis._insert
        def fail_monthly(session, table):
            if table is MONTHLY:
                raise RuntimeError("synthetic-analysis-failure")
            return original(session, table)
        with patch.object(self.analysis, "_insert", side_effect=fail_monthly):
            with self.assertRaisesRegex(RuntimeError, "synthetic-analysis-failure"):
                await self.capture()
        self.assertEqual(await self.rows(EVENT), [])
        self.assertEqual(await self.rows(MONTHLY), [])
        self.assertEqual(await self.rows(CHECKPOINT), [])
        self.assertEqual([await self.rows(table) for table in (JOB, ATTEMPT, GRANT)], before)

    async def test_actual_ddl_matches_models_and_populated_downgrade_refuses(self):
        async with self.engine.begin() as connection:
            self.assertEqual(await connection.run_sync(lambda c: compare_metadata(
                MigrationContext.configure(c), Base.metadata)), [])
        await self.capture()
        async with self.sessions.begin() as session:
            await session.execute(delete(CHECKPOINT))
        with self.assertRaisesRegex(RuntimeError, "Refusing populated"):
            async with self.engine.begin() as connection:
                await connection.run_sync(self.migrate, "downgrade")

    async def test_checkpoint_downgrade_refuses_populated_progress(self):
        async with self.sessions.begin() as session:
            await session.execute(insert(CHECKPOINT).values(job_id=self.case.job_id, checked_at=self.moment))
        with self.assertRaisesRegex(RuntimeError, "Refusing populated Smart analysis checkpoint downgrade"):
            async with self.engine.begin() as connection:
                await connection.run_sync(lambda c: self._run_migration(c, checkpoint_migration.downgrade))
        self.assertEqual(len(await self.rows(CHECKPOINT)), 1)

    @staticmethod
    def _run_migration(connection, action):
        with Operations.context(MigrationContext.configure(connection)):
            action()

    async def pwa_accepted(self, content_key):
        device_id, attempt_id = "pwa-situation-device", str(uuid4())
        async with self.sessions.begin() as session:
            session.add(android.DesktopDevice(id=device_id, user_id=1, platform="pwa",
                installation_key_hash="s" * 64, app_version="synthetic"))
            await session.flush()
            await session.execute(update(JOB).where(JOB.c.id == self.case.job_id).values(
                state="provider_accepted", policy_version="smart-pwa-v1", content_key=content_key,
                selected_channel="pwa", selected_device_id=device_id, updated_at=self.moment))
            await session.execute(insert(ATTEMPT).values(
                id=attempt_id, job_id=self.case.job_id, attempt_key="s" * 64,
                channel="pwa", device_id=device_id, grant_epoch=1,
                state="provider_accepted", prepared_at=self.moment-timedelta(seconds=2),
                started_at=self.moment-timedelta(seconds=1), resolved_at=self.moment,
                expires_at=self.moment+timedelta(minutes=5), reason_code="pwa_provider_accepted"))

    async def test_alr12b_delivered_attempts_are_split_by_copy_situation_only(self):
        await self.pwa_accepted("slipping.v2")
        self.assertEqual(await self.capture(), 3)
        self.assertEqual(await self.capture(), 0)  # A replay adds nothing anywhere.
        split = [(r["situation"], r["stage"], r["channel"], r["fact_count"]) for r in await self.rows(SITUATION)]
        self.assertEqual(split, [("slipping", "provider_accepted", "pwa", 1)])  # Not reserved/in_flight.
        self.assertEqual(sum(r["fact_count"] for r in await self.rows(MONTHLY)), 3)  # Totals unchanged.

    async def test_alr12b_custom_or_unknown_copy_is_counted_as_none(self):
        for key in (None, "unknown.v1", "slipping.v99"):
            with self.subTest(key=key):
                async with self.sessions.begin() as session:
                    for table in (SITUATION, MONTHLY, EVENT, CHECKPOINT, ATTEMPT):
                        await session.execute(delete(table))
                    await session.execute(delete(android.DesktopDevice.__table__).where(
                        android.DesktopDevice.id == "pwa-situation-device"))
                await self.pwa_accepted(key)
                await self.capture()
                self.assertEqual([r["situation"] for r in await self.rows(SITUATION)], ["none"])

    async def test_alr12b_backfill_rebuilds_the_writer_buckets_and_populated_downgrade_refuses(self):
        await self.pwa_accepted("habit.v3")
        await self.capture()
        written = [dict(r) for r in await self.rows(SITUATION)]
        with self.assertRaisesRegex(RuntimeError, "Refusing populated Smart situation"):
            async with self.engine.begin() as connection:
                def down(sync_connection):
                    with Operations.context(MigrationContext.configure(sync_connection)):
                        situation_migration.downgrade()
                await connection.run_sync(down)
        async with self.sessions.begin() as session:
            await session.execute(delete(SITUATION))
        def roundtrip(sync_connection):
            with Operations.context(MigrationContext.configure(sync_connection)):
                situation_migration.downgrade()
                situation_migration.upgrade()  # Backfill from the retained raw facts.
            return compare_metadata(MigrationContext.configure(sync_connection), Base.metadata)
        async with self.engine.begin() as connection:
            self.assertEqual(await connection.run_sync(roundtrip), [])
        self.assertEqual([dict(r) for r in await self.rows(SITUATION)], written)

    async def test_alr12b_situation_buckets_expire_with_the_monthly_totals(self):
        await self.pwa_accepted("daily.v1")
        await self.capture()
        self.moment = self.moment.replace(year=self.moment.year + 1)
        dry = await self.analysis.retention()
        self.assertEqual((dry["expired_situation_monthly"], dry["removed_situation_monthly"]), (1, 0))
        result = await self.analysis.retention(execute=True)
        self.assertEqual(result["removed_situation_monthly"], 1)
        self.assertEqual(await self.rows(SITUATION), [])

    async def followup_job(self, *, hours_ago, key="slipping.v1"):
        """A delivered PWA contact `hours_ago`, in a zone where it is about noon then."""
        from zoneinfo import ZoneInfo
        from app.services.smart_reminder_policy import day_window
        contact = self.moment - timedelta(hours=hours_ago)
        shift = 12 - contact.hour
        zone = "Etc/UTC" if shift == 0 else f"Etc/GMT{'-' if shift > 0 else '+'}{abs(shift)}"
        local_day = contact.astimezone(ZoneInfo(zone)).date()
        start, end = day_window(zone, local_day.isoformat())
        await self.pwa_accepted(key)
        async with self.sessions.begin() as session:
            await session.execute(update(JOB).where(JOB.c.id == self.case.job_id).values(
                timezone_name=zone, local_day=local_day, day_start_utc=start, day_end_utc=end))
            await session.execute(update(ATTEMPT).where(ATTEMPT.c.job_id == self.case.job_id).values(
                prepared_at=contact - timedelta(seconds=1), started_at=contact, resolved_at=contact))
        return contact

    def followup(self):
        from types import SimpleNamespace
        from app.services.smart_reminder_followup import SmartReminderFollowupShadow
        settings = SimpleNamespace(SMART_REMINDER_ANALYSIS_ENABLED=True, SMART_REMINDER_FOLLOWUP_SHADOW_ENABLED=True)
        return SmartReminderFollowupShadow(settings, self.sessions, clock=lambda: self.moment)

    async def test_d39_followup_shadow_records_one_decision_and_sends_nothing(self):
        contact = await self.followup_job(hours_ago=3.5)
        before = [await self.rows(t) for t in (JOB, ATTEMPT)]
        self.assertEqual(await self.followup().tick(), ("followup_shadow_candidate",))
        self.assertEqual(await self.followup().tick(), ())  # One decision per job.
        self.assertEqual([await self.rows(t) for t in (JOB, ATTEMPT)], before)  # Nothing sent.
        fact, = [r for r in await self.rows(EVENT) if r["stage"].startswith("followup_")]
        self.assertEqual((fact["reason_code"], fact["channel"]), ("followup_candidate", "pwa"))
        self.assertEqual(fact["occurred_at"].replace(tzinfo=None), (contact + timedelta(hours=3)).replace(tzinfo=None))
        self.assertIn("followup_shadow_candidate", {r["stage"] for r in await self.rows(MONTHLY)})
        with self.assertRaisesRegex(RuntimeError, "Refusing populated follow-up shadow downgrade"):
            async with self.engine.begin() as connection:
                def down(sync_connection):
                    with Operations.context(MigrationContext.configure(sync_connection)):
                        followup_migration.downgrade()
                await connection.run_sync(down)

    async def test_d39_followup_waits_three_hours_and_only_for_slipping_copy(self):
        await self.followup_job(hours_ago=2.5)
        self.assertEqual(await self.followup().tick(), ())
        async with self.sessions.begin() as session:
            await session.execute(update(JOB).values(content_key="comeback.v1"))
        self.moment += timedelta(hours=1)
        self.assertEqual(await self.followup().tick(), ())
        self.assertFalse([r for r in await self.rows(EVENT) if r["stage"].startswith("followup_")])

    async def test_d39_study_after_the_first_contact_suppresses_the_followup(self):
        from app.db.models.course_xp_event import CourseXpEvent
        contact = await self.followup_job(hours_ago=3.5)
        at = contact + timedelta(minutes=40)
        async with self.sessions.begin() as session:
            session.add(CourseXpEvent(user_id=1, activity_type="lesson", activity_ref="followup-study", xp=10,
                created_at=at, activity_date=at.date(), week_start=at.date() - timedelta(days=at.weekday())))
        self.assertEqual(await self.followup().tick(), ("followup_shadow_suppressed",))
        fact, = [r for r in await self.rows(EVENT) if r["stage"].startswith("followup_")]
        self.assertEqual(fact["reason_code"], "followup_studied_since_contact")

    async def test_pwa_provider_acceptance_is_analyzed_once_and_blocks_evidence_downgrade(self):
        device_id, attempt_id = "pwa-analysis-device", str(uuid4())
        async with self.sessions.begin() as session:
            session.add(android.DesktopDevice(id=device_id, user_id=1, platform="pwa",
                installation_key_hash="p" * 64, app_version="synthetic"))
            await session.flush()
            await session.execute(update(JOB).where(JOB.c.id == self.case.job_id).values(
                state="provider_accepted", policy_version="smart-pwa-v1",
                selected_channel="pwa", selected_device_id=device_id, updated_at=self.moment))
            await session.execute(insert(ATTEMPT).values(
                id=attempt_id, job_id=self.case.job_id, attempt_key="p" * 64,
                channel="pwa", device_id=device_id, grant_epoch=1,
                state="provider_accepted", prepared_at=self.moment-timedelta(seconds=2),
                started_at=self.moment-timedelta(seconds=1), resolved_at=self.moment,
                expires_at=self.moment+timedelta(minutes=5), reason_code="pwa_provider_accepted"))

        self.assertEqual(await self.capture(), 3)
        self.assertEqual(await self.capture(), 0)
        events = await self.rows(EVENT)
        monthly = await self.rows(MONTHLY)
        self.assertEqual({row["channel"] for row in events}, {"pwa"})
        self.assertIn("provider_accepted", {row["stage"] for row in events})
        self.assertEqual({row["channel"] for row in monthly}, {"pwa"})

        with self.assertRaisesRegex(RuntimeError, "Refusing Smart PWA analysis downgrade"):
            async with self.engine.begin() as connection:
                def downgrade_pwa_analysis(sync_connection):
                    with Operations.context(MigrationContext.configure(sync_connection)):
                        pwa_analysis_migration.downgrade()
                await connection.run_sync(downgrade_pwa_analysis)
        self.assertEqual(len(await self.rows(EVENT)), 3)

    async def test_shadow_stage_upgrade_preserves_populated_delivery_analysis(self):
        grant = await self.case.claim()
        await self.case.receipt(grant)
        await self.capture()
        before = [await self.rows(table) for table in (EVENT, MONTHLY, JOB, ATTEMPT, GRANT)]
        async with self.sessions.begin() as session:
            await session.execute(delete(CHECKPOINT))
        def roundtrip(connection):
            with Operations.context(MigrationContext.configure(connection)):
                baseline_recheck_migration.downgrade()
                checkpoint_migration.downgrade()
                pwa_analysis_migration.downgrade()
                baseline_outcomes_migration.downgrade()
                baseline_migration.downgrade()
                return_migration.downgrade()
                activity_migration.downgrade()
                study_migration.downgrade()
                open_migration.downgrade()
                reservation_migration.downgrade()
                shadow_migration.downgrade()
                shadow_migration.upgrade()
                reservation_migration.upgrade()
                open_migration.upgrade()
                study_migration.upgrade()
                activity_migration.upgrade()
                return_migration.upgrade()
                baseline_migration.upgrade()
                baseline_outcomes_migration.upgrade()
                pwa_analysis_migration.upgrade()
                checkpoint_migration.upgrade()
                baseline_recheck_migration.upgrade()
            return compare_metadata(MigrationContext.configure(connection), Base.metadata)
        async with self.engine.begin() as connection:
            self.assertEqual(await connection.run_sync(roundtrip), [])
        self.assertEqual([await self.rows(table) for table in (EVENT, MONTHLY, JOB, ATTEMPT, GRANT)], before)

    async def test_postgres_independent_capture_race_counts_once(self):
        if not self.postgres:
            self.skipTest("PostgreSQL independent transactions")
        self.assertEqual(sum(await asyncio.gather(self.capture(), self.capture())), 1)
        self.assertEqual(len(await self.rows(EVENT)), 1)
        self.assertEqual((await self.rows(MONTHLY))[0]["fact_count"], 1)


class SQLiteAnalysisTests(AnalysisChecks, unittest.IsolatedAsyncioTestCase):
    pass


class PostgreSQLAnalysisTests(AnalysisChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


class AnalysisContractTests(unittest.TestCase):
    def test_month_window_handles_leap_days_and_year_rollover(self):
        self.assertEqual(str(oldest_month(datetime(2024, 2, 29, tzinfo=timezone.utc))), "2023-03-01")
        self.assertEqual(str(oldest_month(datetime(2027, 1, 1, tzinfo=timezone.utc))), "2026-02-01")

    def test_aggregate_has_no_account_or_source_identifiers(self):
        self.assertEqual(set(MONTHLY.c.keys()), {"month", "stage", "channel", "fact_count"})
        self.assertTrue(set(EVENT.c.keys()).isdisjoint({"token", "device_id", "session_id", "body", "email", "lesson_order"}))
