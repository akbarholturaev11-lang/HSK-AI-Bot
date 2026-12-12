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
    ASSIGNED_EVENT, ASSIGNMENT_KEY, EXPERIMENT_ID, RUN_SOURCE, Assignment, assignment_bucket,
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
        db.add(Event(user_id=uid, source=RUN_SOURCE, event_name=ASSIGNED_EVENT,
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
            db.add(Event(user_id=1, source=RUN_SOURCE, event_name="learning_loop_receipt_answered",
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
                events.append(dict(user_id=uid, source=RUN_SOURCE, event_name=ASSIGNED_EVENT,
                    dedupe_key=ASSIGNMENT_KEY, payload_json=a.model_dump_json(), created_at=start))
            await db.execute(insert(Event), events)
            # More than 5,000 XP rows on just one day must still count one day.
            when = start + timedelta(days=1)
            await db.execute(insert(XP), [dict(user_id=1, activity_ref=f"lesson-{i}", activity_type="lesson",
                xp=1, activity_date=when.date(), week_start=when.date(), created_at=when) for i in range(5101)])
            await db.commit()
            report = await qualified_day_report(db, since=None, now=STAMP, formal_t0=start)
            self.assertEqual(report['formal_invalid_window'],0)
            self.assertEqual(report["assignment_rows"], total)
            groups = [g for arm in report["groups"].values() for g in arm.values()]
            self.assertEqual(sum(g["primary"]["accounts"] for g in groups), total)
            self.assertEqual(sum(g["primary"]["days"] for g in groups), 1)
            weekly = await qualified_day_report(db, since=STAMP - timedelta(days=7), now=STAMP)
            self.assertEqual(weekly["assignment_rows"], 0)


class FixedWindowOutcomesTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = QualifiedDayTests.asyncSetUp
    asyncTearDown = QualifiedDayTests.asyncTearDown
    xp = QualifiedDayTests.xp

    async def prepare(self):
        from app.services.course_learning_loop_service import CourseLearningLoopService, EXPERIMENT_ID
        self.members = []
        used = set()
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode="ab", veto=False, now=STAMP)
            for cohort in ("new", "existing"):
                for arm in ("control", "treatment"):
                    uid = next(i for i in range(1, 100) if i not in used
                               and (assignment_bucket(i) < 50) == (arm == "treatment"))
                    used.add(uid)
                    user = await db.get(User, uid)
                    if user is None:
                        user = User(id=uid, full_name="Synthetic learner", level="hsk1", status="free")
                        db.add(user)
                    user.created_at = STAMP+timedelta(hours=1) if cohort == "new" else STAMP-timedelta(days=1)
                    self.members.append((uid, arm, cohort))
            await db.commit()
        for uid, arm, _cohort in self.members:
            async with self.sessions() as db:
                value = await CourseLearningLoopService(db).resolve_map(await db.get(User, uid),
                    client="android", capability=EXPERIMENT_ID, now=STAMP+timedelta(hours=2))
                self.assertEqual(value["arm"], arm)
                for day in range(1, 6 if arm == "treatment" else 3):
                    await self.xp(db, uid, STAMP+timedelta(hours=2, days=day), f"fixed-{uid}-{day}")
                await db.commit()

    async def test_no_early_look_then_full_fixed_window_is_independent_of_ui_period(self):
        from app.admin_api.pwa_analytics_experiments import learning_loop_outcomes
        await self.prepare()
        async with self.sessions() as db:
            before = STAMP+timedelta(days=45, microseconds=-1)
            report = await learning_loop_outcomes(db, since=before-timedelta(days=7), now=before)
            self.assertIsNone(report["analysis"])
            self.assertEqual(report["evaluation_window"]["phase"], "follow_up")
            lock = STAMP+timedelta(days=45)
            report = await learning_loop_outcomes(db, since=lock-timedelta(days=7), now=lock)
            self.assertEqual(sum(g["assigned"] for a in report["groups"].values() for g in a.values()),0)
            a = report["analysis"]
            self.assertIsNotNone(a)
            self.assertEqual(a["source_cutoff"], lock.isoformat())
            self.assertEqual(a["cuped_theta"], {"new":0,"existing":0})
            self.assertEqual(a["primary"]["overall"]["effect"], 3)
            self.assertEqual(a["primary"]["cohort_weights"], {"new":.5,"existing":.5})
            self.assertGreater(a["purchase"]["overall"]["upper"],0)
            self.assertLess(a["purchase"]["overall"]["lower"],0)
            self.assertIsNone(a["efficacy"])
            self.assertIsNone(a["commercial_uplift"])
            self.assertIsNone(a["shipping_decision"])
            self.assertNotIn("formal_probe_accounts", report)
            self.assertNotIn("Synthetic learner", json.dumps(report))

    async def test_formal_probe_selects_first_eligible_unit_before_any_response(self):
        from tests.test_course_learning_loop_probe_report import ProbeReportTests
        from app.admin_api.pwa_analytics_experiments import learning_loop_outcomes
        await self.prepare()
        factory = ProbeReportTests()
        async with self.sessions() as db:
            for uid, arm, _ in self.members:
                for offset, result in ((0, False), (1000, arm == "treatment")):
                    unit = f"{uid+offset:064x}"
                    for stage in ("plan_observed", "receipt_issued", "receipt_answered"):
                        extra = {"correct":result,"unaided":True,"verified":result} if stage == "receipt_answered" else {}
                        row = factory.fact(unit, stage, uid=uid, hours=3+(2 if offset else 0),
                            probe_anchor_us=int((STAMP+timedelta(hours=2)).timestamp()*1000000), **extra)
                        db.add(Event(**row))
            await db.commit()
            raw = await qualified_day_report(db, since=None, now=STAMP+timedelta(days=45), formal_t0=STAMP)
            for uid, arm, cohort in self.members:
                first = raw["formal_probe_accounts"][arm][cohort]["immediate"]["recognition_choice"]
                self.assertEqual(first, {"scored":1,"correct":0})
                descriptive = raw["groups"][arm][cohort]["probes"]["immediate"]["recognition_choice"]
                self.assertEqual(descriptive["scored"],2)
                self.assertEqual(descriptive["correct"],int(arm=="treatment"))
            report = await learning_loop_outcomes(db, since=None, now=STAMP+timedelta(days=45))
            self.assertEqual(report["analysis"]["probes"]["immediate"]["recognition_choice"]["overall"]["effect"],0)

    async def test_unanswered_or_unplaced_first_probe_never_selects_later_correct_response(self):
        from tests.test_course_learning_loop_probe_report import ProbeReportTests
        await self.prepare()
        factory=ProbeReportTests()
        async with self.sessions() as db:
            for uid, _arm, cohort in self.members:
                # The first eligible unit is fixed by offer/issue time, including
                # an unplaced offer; response availability cannot select a unit.
                first=factory.fact(f'{uid:064x}','plan_observed',uid=uid,hours=3,
                    probe='not_placed' if cohort=='new' else 'placed',
                    probe_anchor_us=int((STAMP+timedelta(hours=2)).timestamp()*1000000))
                db.add(Event(**first))
                for stage in ('receipt_issued','receipt_answered'):
                    db.add(Event(**factory.fact(f'{uid+1000:064x}',stage,uid=uid,hours=5,
                        probe_anchor_us=int((STAMP+timedelta(hours=2)).timestamp()*1000000),
                        **({'correct':True,'unaided':True,'verified':True} if stage=='receipt_answered' else {}))))
            await db.commit()
            report=await qualified_day_report(db,since=None,now=STAMP+timedelta(days=45),formal_t0=STAMP)
            for _uid,arm,cohort in self.members:
                self.assertEqual(report['formal_probe_accounts'][arm][cohort]['immediate']['recognition_choice'],
                                 {'scored':0,'correct':0})

    async def test_ready_all_time_reads_the_full_sql_population_once_at_the_named_cutoff(self):
        from unittest.mock import patch
        from app.admin_api import pwa_analytics_experiments as reader
        await self.prepare()
        lock=STAMP+timedelta(days=45)
        async with self.sessions() as db:
            with patch.object(reader,'qualified_day_report',wraps=qualified_day_report) as read:
                result=await reader.learning_loop_outcomes(db,since=None,now=lock+timedelta(days=3))
            self.assertEqual(read.await_count,1)
            self.assertEqual(read.call_args.kwargs['now'],lock)
            self.assertEqual(result['evaluation_window']['diagnostics_at'],lock.isoformat())
            self.assertEqual(result['analysis']['primary']['overall']['effect'],3)
            self.assertNotIn('formal_probe_accounts',result)
            self.assertNotIn('formal_invalid_window',result)

    async def test_foreign_start_or_post_stop_enrollment_withholds_formal_analysis(self):
        from app.admin_api.pwa_analytics_experiments import learning_loop_outcomes
        await self.prepare()
        async with self.sessions() as db:
            row=await db.scalar(select(Event).where(Event.event_name==ASSIGNED_EVENT).order_by(Event.id))
            original=json.loads(row.payload_json)
            for changes in ({'activated_at':(STAMP-timedelta(days=1)).isoformat()},
                            {'ab_enrolled_at':(STAMP+timedelta(days=28)).isoformat()}):
                row.payload_json=json.dumps({**original,**changes})
                await db.commit()
                report=await learning_loop_outcomes(db,since=None,now=STAMP+timedelta(days=45))
                self.assertIsNone(report['analysis'])
                self.assertEqual(report['evaluation_window']['reason'],'allocation_integrity')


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


@unittest.skipUnless(pg_fixtures.URL, "requires isolated local LEARNING_LOOP_TEST_DATABASE_URL")
class FixedWindowOutcomesPostgresTests(FixedWindowOutcomesTests):
    asyncSetUp = QualifiedDayPostgresTests.asyncSetUp
    asyncTearDown = QualifiedDayPostgresTests.asyncTearDown

    async def test_formal_probe_anchor_uses_exact_enrollment_and_global_stop_microseconds(self):
        from tests.test_course_learning_loop_probe_report import ProbeReportTests
        await self.prepare()
        factory=ProbeReportTests()
        anchors=(STAMP+timedelta(hours=2,microseconds=-1),STAMP+timedelta(hours=2),
                 STAMP+timedelta(days=28,microseconds=-1),STAMP+timedelta(days=28))
        async with self.sessions() as db:
            for index,((uid,_arm,_cohort),anchor) in enumerate(zip(self.members,anchors)):
                for stage in ('receipt_issued','receipt_answered'):
                    row=factory.fact(f'{uid:064x}',stage,uid=uid,
                        probe_anchor_us=int(anchor.timestamp()*1000000),
                        **({'correct':True,'unaided':True,'verified':True} if stage=='receipt_answered' else {}))
                    row['created_at']=max(anchor,STAMP+timedelta(hours=2))+(
                        timedelta(microseconds=0) if stage=='receipt_issued' else timedelta(seconds=1))
                    db.add(Event(**row))
            await db.commit()
            report=await qualified_day_report(db,since=None,now=STAMP+timedelta(days=45),formal_t0=STAMP)
            for index,(_uid,arm,cohort) in enumerate(self.members):
                self.assertEqual(report['formal_probe_accounts'][arm][cohort]['immediate']['recognition_choice'],
                    {'scored':int(index in (1,2)),'correct':int(index in (1,2))})
