"""Equal-probe outcomes are observed evidence, never study or inferred recall."""
import json
import unittest
from datetime import timedelta

from sqlalchemy import func, insert, select

from app.services.course_learning_loop_service import RUN_SOURCE
from app.admin_api.pwa_analytics_learning_loop import qualified_day_report
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_xp_event import CourseXpEvent as XP
from tests import test_course_learning_loop_outcomes as fixtures
from tests import test_course_learning_loop_postgres as pg

STAMP = fixtures.STAMP


class ProbeReportTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.QualifiedDayTests.asyncSetUp
    asyncTearDown = fixtures.QualifiedDayTests.asyncTearDown
    enroll = fixtures.QualifiedDayTests.enroll

    def fact(self, unit, stage, *, hours=1, phase="immediate", uid=1, seq=0, **extra):
        payload = dict(probe_unit=unit, probe_window=phase, probe_anchor_us=int(STAMP.timestamp()*1000000),
            response_mode="recognition_choice")
        if stage == "plan_observed":
            payload.update(probe="placed")
        else:
            payload.update(purpose="probe_immediate" if phase == "immediate" else "probe_delayed")
        payload.update(extra)
        return dict(user_id=uid, source=RUN_SOURCE, event_name="learning_loop_" + stage,
            dedupe_key=f"probe-test:{unit}:{stage}:{seq}", payload_json=json.dumps(payload,sort_keys=True,separators=(",",":")),
            created_at=STAMP+timedelta(hours=hours))

    async def report(self, db, arm, *, now=STAMP+timedelta(days=16), phase="immediate"):
        value=await qualified_day_report(db,since=None,now=now)
        return value,value["groups"][arm]["existing"]["probes"][phase]["recognition_choice"]

    async def test_complete_unit_denominators_reissues_missing_help_and_unaided_failure(self):
        async with self.sessions() as db:
            arm=await self.enroll(db,1)
            rows=[self.fact('1'*64,stage,**extra) for stage,extra in (
                ('plan_observed',{}),('receipt_issued',{}),('receipt_shown',{}),
                ('receipt_answered',dict(correct=True,unaided=True,verified=True)),
                ('receipt_issued',dict(seq=1)),('receipt_shown',dict(seq=1)))]
            rows += [self.fact('2'*64,'plan_observed',probe='not_placed')]
            rows += [self.fact('3'*64,'receipt_issued'),
                     self.fact('3'*64,'receipt_answered',correct=True,unaided=False,verified=False)]
            rows += [self.fact('4'*64,'receipt_issued'),self.fact('4'*64,'receipt_shown'),
                     self.fact('4'*64,'receipt_answered',correct=False,unaided=True,verified=False)]
            await db.execute(insert(Event),rows);await db.commit()
            report,p=await self.report(db,arm)
            self.assertEqual((p['eligible'],p['offered'],p['issued'],p['shown'],p['responded']),(4,1,3,2,3))
            self.assertEqual((p['scored'],p['correct'],p['helped'],p['unscored']),(2,1,1,2))
            self.assertEqual(p['missing_bounds'],{'worst':.25,'best':.75})
            self.assertEqual(p['responder_accuracy'],.5)
            self.assertEqual(p['demonstrated_accounts'],1)
            self.assertEqual(p['all_assigned_demonstrated_lower_bound'],1)
            # Probe facts do not create a qualified day or invoke any study writer.
            self.assertEqual(report['groups'][arm]['existing']['primary']['days'],0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(XP)),0)
            self.assertNotIn('probe-test',json.dumps(report))
            self.assertNotIn('probe_unit',json.dumps(report))

    async def test_delayed_response_outside_the_window_is_unscored_not_a_wrong_answer(self):
        async with self.sessions() as db:
            arm=await self.enroll(db,1)
            rows=[self.fact('1'*64,stage,phase='next_day',hours=hours,**extra) for stage,hours,extra in (
                ('plan_observed',25,{}),('receipt_issued',25,{}),('receipt_shown',25,{}),
                ('receipt_answered',48,dict(correct=True,unaided=True,verified=True)))]
            await db.execute(insert(Event),rows);await db.commit()
            _,p=await self.report(db,arm,phase='next_day')
            self.assertEqual((p['eligible'],p['responded'],p['scored'],p['correct'],p['out_of_window'],p['closed']),(1,1,0,0,1,1))
            self.assertEqual(p['missing_bounds'],{'worst':0,'best':1})
            self.assertIsNone(p['responder_accuracy'])

    async def test_legacy_or_corrupt_phase_is_explicitly_unknown_and_never_turned_into_zero_accuracy(self):
        async with self.sessions() as db:
            arm=await self.enroll(db,1)
            row=self.fact('1'*64,'receipt_answered',correct=True,unaided=True,verified=True)
            row['payload_json']='{"purpose":"probe_immediate","correct":true}'
            bad=self.fact('z'*64,'receipt_issued')
            await db.execute(insert(Event),[row,bad]);await db.commit()
            report,p=await self.report(db,arm)
            self.assertEqual(report['unknown_probe_facts'],2)
            self.assertEqual(p['eligible'],0)
            self.assertEqual(p['missing_bounds'],{'worst':None,'best':None})
            self.assertIsNone(p['responder_accuracy'])

    async def test_probe_aggregate_has_no_5000_row_cutoff_and_dedupes_canonical_owners(self):
        async with self.sessions() as db:
            arm=await self.enroll(db,1)
            rows=[]
            for i in range(5001):
                unit=f'{i:064x}'
                rows += [self.fact(unit,'receipt_issued'),self.fact(unit,'receipt_answered',correct=True,unaided=True,verified=True)]
            await db.execute(insert(Event),rows);await db.commit()
            _,p=await self.report(db,arm)
            self.assertEqual((p['eligible'],p['scored'],p['correct'],p['demonstrated_accounts']),(5001,5001,5001,1))
            self.assertEqual(p['missing_bounds'],{'worst':1,'best':1})
            self.assertEqual(p['shown'],0)  # An accepted answer never fabricates a shown acknowledgement.

    async def test_unrelated_owner_source_purpose_stage_and_time_never_enter_probe_coverage(self):
        async with self.sessions() as db:
            arm=await self.enroll(db,1)
            rows=[self.fact('1'*64,'receipt_issued',uid=2),
                  self.fact('2'*64,'receipt_issued',purpose='formative'),
                  self.fact('3'*64,'receipt_audio'),
                  self.fact('4'*64,'receipt_issued',hours=-1),
                  self.fact('5'*64,'receipt_issued',hours=1000)]
            foreign=self.fact('6'*64,'receipt_issued');foreign['source']='other'
            await db.execute(insert(Event),[*rows,foreign]);await db.commit()
            report,p=await self.report(db,arm)
            self.assertEqual(report['unknown_probe_facts'],0)
            self.assertEqual((p['eligible'],p['scored']),(0,0))
            self.assertIsNone(p['responder_accuracy'])


@unittest.skipUnless(pg.URL,'requires isolated local LEARNING_LOOP_TEST_DATABASE_URL')
class ProbeReportPostgresTests(ProbeReportTests):
    asyncSetUp=fixtures.QualifiedDayPostgresTests.asyncSetUp
    asyncTearDown=fixtures.QualifiedDayPostgresTests.asyncTearDown

    async def test_postgres_recall_has_exact_half_open_microsecond_boundaries(self):
        async with self.sessions() as db:
            arm=await self.enroll(db,1)
            rows=[]
            for i,phase,end in ((1,'next_day',48),(2,'next_week',192)):
                for late in (False,True):
                    unit=f'{i*10+int(late):064x}'
                    rows.append(self.fact(unit,'receipt_issued',phase=phase,hours=end-1))
                    answer=self.fact(unit,'receipt_answered',phase=phase,hours=end,
                        correct=True,unaided=True,verified=True)
                    if not late:answer['created_at']-=timedelta(microseconds=1)
                    rows.append(answer)
            await db.execute(insert(Event),rows);await db.commit()
            for phase in ('next_day','next_week'):
                _,p=await self.report(db,arm,phase=phase)
                self.assertEqual((p['eligible'],p['scored'],p['correct'],p['out_of_window']),(2,1,1,1))
