"""D10 primary report: full enrollment coverage, server days and maturity."""
import json
import unittest
from datetime import timedelta

from sqlalchemy import insert, select

from app.admin_api.pwa_analytics_learning_loop import qualified_day_report
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_xp_event import CourseXpEvent as XP
from app.db.models.user import User
from app.services.course_learning_loop_service import (
    ASSIGNED_EVENT, ASSIGNMENT_KEY, EXPERIMENT_ID, Assignment, assignment_bucket,
)
from tests import test_course_learning_loop_service as fixtures
from tests import test_course_learning_loop_postgres as pg_fixtures

STAMP = fixtures.STAMP


class QualifiedDayTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.LearningLoopTests.asyncSetUp
    asyncTearDown = fixtures.LearningLoopTests.asyncTearDown

    async def enroll(self, db, uid, at=STAMP, cohort="existing", client="telegram"):
        bucket = assignment_bucket(uid)
        a = Assignment(arm="treatment" if bucket < 50 else "control", bucket=bucket,
            cohort=cohort, ab_enrolled_at=at, activated_at=at, client=client, access_state="free")
        db.add(Event(user_id=uid, source=EXPERIMENT_ID, event_name=ASSIGNED_EVENT,
            dedupe_key=ASSIGNMENT_KEY, payload_json=a.model_dump_json(), created_at=at))
        return a.arm

    async def xp(self, db, uid, when, ref, kind="lesson"):
        db.add(XP(user_id=uid, activity_ref=ref, activity_type=kind, xp=1,
            activity_date=when.date(), week_start=when.date(), created_at=when))

    async def test_elapsed_buckets_maturity_baseline_and_passive_exclusions(self):
        async with self.sessions() as db:
            arm = await self.enroll(db, 1)
            # Exact half-open day windows; multiple official outcomes in a day
            # count once. activity_date can never override server acceptance.
            for i, hours in enumerate((-672, -1, 0, 23, 24, 25, 167, 168, 191, 192, 336, 359, 360)):
                await self.xp(db, 1, STAMP + timedelta(hours=hours), str(i))
            for i, kind in enumerate(("reward_chest", "challenge_win", "challenge_tie", "learning_loop_receipt_answered")):
                await self.xp(db, 1, STAMP + timedelta(hours=48), 'bonus-' + str(i), kind)
            db.add(Event(user_id=1, source=EXPERIMENT_ID, event_name="learning_loop_receipt_answered",
                dedupe_key="probe", payload_json='{"correct":true}', created_at=STAMP + timedelta(hours=72)))
            await db.commit()
            report = await qualified_day_report(db, since=None, now=STAMP + timedelta(hours=360))
            group = report["groups"][arm]["existing"]
            self.assertEqual(group["primary"], dict(accounts=1, days=3, days_squared=9,
                baseline_days=2, baseline_days_squared=4, days_baseline_product=6))
            self.assertEqual(group["week_2"]["days"], 2)
            for name in ("d1", "d7", "d14"):
                self.assertEqual(group[name], {"matured": 1, "returned": 1})
            self.assertEqual(report["purchase_conversion"]["window_hours"], [0, 168])
            self.assertEqual(group["business"]["eligibility"]["unknown"], 1)
            self.assertIsNone(report["analysis"])

    async def test_mature_zero_study_and_immature_are_separate_and_reads_do_not_write(self):
        async with self.sessions() as db:
            arm1 = await self.enroll(db, 1)
            arm2 = await self.enroll(db, 2, STAMP + timedelta(days=7), client="android")
            await db.commit()
            report = await qualified_day_report(db, since=None, now=STAMP + timedelta(days=8))
            self.assertEqual(report["groups"][arm1]["existing"]["primary"]["accounts"], 1)
            self.assertEqual(sum(r["primary"]["accounts"] for a in report["groups"].values() for r in a.values()), 1)
            self.assertEqual(sum(r["assigned"] for a in report["groups"].values() for r in a.values()), 2)
            self.assertEqual(sum(r["primary"]["days"] for a in report["groups"].values() for r in a.values()), 0)
            self.assertFalse(db.new or db.dirty or db.deleted)

    async def test_invalid_assignment_fails_closed_and_no_identity_or_payload_is_exported(self):
        async with self.sessions() as db:
            await self.enroll(db, 1)
            await self.enroll(db, 2)
            await db.commit()
            row = await db.scalar(select(Event).where(Event.user_id == 2))
            row.payload_json = '{"arm":"treatment","private":"secret-sentinel"}'
            user = await db.get(User, 1)
            user.status = "pro"  # Current status cannot reconstruct frozen purchase eligibility.
            await db.commit()
            report = await qualified_day_report(db, since=None, now=STAMP + timedelta(days=16))
            self.assertEqual(report["invalid_assignments"], 1)
            self.assertEqual(report["assignment_rows"], 2)
            self.assertEqual(sum(g["business"]["history_unknown"] for arm in report["groups"].values() for g in arm.values()), 1)
            for private in ("secret-sentinel", '"user_id"', '"telegram_id"', "Synthetic learner", '"payload_json"'):
                self.assertNotIn(private, json.dumps(report))

    async def test_full_all_time_report_exceeds_5000_rows_and_30_days(self):
        total = 5104
        start = STAMP - timedelta(days=60)
        async with self.sessions() as db:
            await db.execute(insert(User), [dict(id=uid, telegram_id=None, full_name="Synthetic learner",
                level="hsk1", status="free", created_at=start, last_active_at=start) for uid in range(5, total + 1)])
            events = []
            for uid in range(1, total + 1):
                bucket = assignment_bucket(uid)
                a = Assignment(arm="treatment" if bucket < 50 else "control", bucket=bucket,
                    cohort="new", ab_enrolled_at=start, activated_at=start, client="iphone_pwa", access_state="free")
                events.append(dict(user_id=uid, source=EXPERIMENT_ID, event_name=ASSIGNED_EVENT,
                    dedupe_key=ASSIGNMENT_KEY, payload_json=a.model_dump_json(), created_at=start))
            await db.execute(insert(Event), events)
            # More than 5,000 XP rows on just one day must still count one day.
            when = start + timedelta(days=1)
            await db.execute(insert(XP), [dict(user_id=1, activity_ref=f"lesson-{i}", activity_type="lesson",
                xp=1, activity_date=when.date(), week_start=when.date(), created_at=when) for i in range(5101)])
            await db.commit()
            report = await qualified_day_report(db, since=None, now=STAMP)
            self.assertEqual(report["assignment_rows"], total)
            groups = [g for arm in report["groups"].values() for g in arm.values()]
            self.assertEqual(sum(g["primary"]["accounts"] for g in groups), total)
            self.assertEqual(sum(g["primary"]["days"] for g in groups), 1)
            weekly = await qualified_day_report(db, since=STAMP - timedelta(days=7), now=STAMP)
            self.assertEqual(weekly["assignment_rows"], 0)


@unittest.skipUnless(pg_fixtures.URL, "requires isolated local LEARNING_LOOP_TEST_DATABASE_URL")
class QualifiedDayPostgresTests(QualifiedDayTests):
    async def asyncSetUp(self):
        await pg_fixtures.LearningLoopPostgresTests.asyncSetUp(self)
        async with self.sessions() as db:
            db.add_all([User(id=uid, telegram_id=None, level="hsk1", status="free", created_at=STAMP)
                        for uid in (3, 4)])
            await db.commit()

    asyncTearDown = pg_fixtures.LearningLoopPostgresTests.asyncTearDown

    async def test_postgres_microsecond_window_boundaries(self):
        async with self.sessions() as db:
            arm = await self.enroll(db, 1)
            for i, delta in enumerate((timedelta(hours=24)-timedelta(microseconds=1),
                    timedelta(hours=24), timedelta(hours=192)-timedelta(microseconds=1), timedelta(hours=192))):
                await self.xp(db, 1, STAMP + delta, str(i))
            await db.commit()
            report = await qualified_day_report(db, since=None, now=STAMP + timedelta(hours=360))
            self.assertEqual(report["groups"][arm]["existing"]["primary"]["days"], 2)
            self.assertEqual(report["groups"][arm]["existing"]["week_2"]["days"], 1)
