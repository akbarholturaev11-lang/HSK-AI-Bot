"""Mature original progress and observed diagnostics; missing safety stays unknown."""
import json
import unittest
from datetime import datetime, timedelta, timezone

from sqlalchemy import insert

from app.services.course_learning_loop_service import RUN_SOURCE
from app.admin_api.pwa_analytics_learning_loop import qualified_day_report
from app.db.models.ai_usage import AIUsageEvent as Usage
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.message import Message
from app.db.models.user import User
from tests import test_course_learning_loop_outcomes as outcomes
from tests import test_course_learning_loop_service as fixtures
from tests import test_course_learning_loop_postgres as pg

STAMP = fixtures.STAMP


class SafetyTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.LearningLoopTests.asyncSetUp
    asyncTearDown = fixtures.LearningLoopTests.asyncTearDown
    enroll = outcomes.QualifiedDayTests.enroll
    xp = outcomes.QualifiedDayTests.xp

    async def report(self,db,at=STAMP+timedelta(hours=192)):
        value = await qualified_day_report(db,since=None,now=at)
        self.assertFalse(db.new or db.dirty or db.deleted)
        self.assertIsNone(value['safety_coverage']['latency'])
        self.assertIsNone(value['safety_coverage']['total_cost'])
        return value

    async def test_maturity_initial_session_half_open_boundaries_and_original_kinds(self):
        async with self.sessions() as db:
            arm = await self.enroll(db,1)
            for i,(hours,kind) in enumerate(((0,'lesson'),(24,'section'),(48,'chapter'),(191,'book_lesson'),
                                          (192,'lesson'),(-1,'lesson'),(36,'training'),(36,'reward_chest'))):
                await self.xp(db,1,STAMP+timedelta(hours=hours),str(i),kind)
            await db.commit()
            before = await self.report(db,STAMP+timedelta(hours=192,microseconds=-1))
            s = before['groups'][arm]['existing']['safety']
            self.assertEqual((s['matured'],s['immature'],s['progressed_accounts']),(0,1,0))
            value = await self.report(db)
            s = value['groups'][arm]['existing']['safety']
            self.assertEqual((s['matured'],s['immature'],s['progressed_accounts']),(1,0,1))
            self.assertEqual(s['progression_events'],dict(lesson=1,section=1,chapter=1,book_lesson=1))
            self.assertIsNone(s['recorded_usage_estimate_usd'])
            # The initial lesson is in safety, not in primary learning days.
            self.assertEqual(value['groups'][arm]['existing']['primary']['days'],3)

    async def test_only_owned_closed_fallbacks_and_retained_assistant_errors_are_counted(self):
        async with self.sessions() as db:
            arm = await self.enroll(db,1)
            for role,kind in (('assistant','app_error_context'),('user','app_error_context'),('assistant','text')):
                db.add(Message(user_id=1,role=role,content_type=kind,content='private-sentinel',created_at=STAMP))
            db.add(Message(user_id=2,role='assistant',content_type='app_error_context',content='private-sentinel',created_at=STAMP))
            for i,(name,source,reason) in enumerate((('learning_loop_fallback',RUN_SOURCE,'capability_missing'),
                ('learning_loop_receipt_fallback',RUN_SOURCE,'render_failed'),
                ('learning_loop_receipt_fallback',RUN_SOURCE,'private-sentinel'),
                ('learning_loop_receipt_fallback','foreign','render_failed'))):
                db.add(Event(user_id=1,event_name=name,source=source,dedupe_key=str(i),
                    payload_json=json.dumps({'reason':reason},separators=(',',':')),created_at=STAMP))
            await db.commit()
            report = await self.report(db)
            s = report['groups'][arm]['existing']['safety']
            self.assertEqual((s['observed_error_facts'],s['observed_error_accounts'],s['observed_fallback_accounts']),(1,1,1))
            self.assertEqual((s['fallback_facts']['capability_missing'],s['fallback_facts']['render_failed'],s['unknown_fallback_facts']),(1,1,1))
            self.assertNotIn('private-sentinel',json.dumps(report))

    async def test_usage_estimates_respect_canonical_ownership_pricing_and_missingness(self):
        async with self.sessions() as db:
            arm = await self.enroll(db,1)
            for uid,tid,cost,tier in ((1,None,.25,'paid_estimate'),(None,7001,.5,'legacy_estimate'),
                                     (2,7001,200,'paid_estimate'),(None,None,100,'paid_estimate')):
                db.add(Usage(user_id=uid,user_telegram_id=tid,source='qa',model='private-sentinel',
                    cost_usd=cost,billing_tier=tier,created_at=STAMP))
            await db.commit()
            s = (await self.report(db))['groups'][arm]['existing']['safety']
            self.assertEqual((s['recorded_usage_rows'],s['recorded_usage_accounts']),(2,1))
            self.assertEqual(s['recorded_usage_estimate_usd'],.75)
            db.add(Usage(user_id=1,source='qa',model='private-sentinel',cost_usd=0,billing_tier='unpriced',created_at=STAMP))
            await db.commit()
            report = await self.report(db)
            s = report['groups'][arm]['existing']['safety']
            self.assertEqual(s['unpriced_or_invalid_usage_rows'],1)
            self.assertIsNone(s['recorded_usage_estimate_usd'])
            self.assertNotIn('private-sentinel',json.dumps(report,allow_nan=False))

    async def test_invalid_nonfinite_usage_never_escapes_as_a_cost_or_zero_total(self):
        async with self.sessions() as db:
            arm = await self.enroll(db,1)
            for cost in (-1,float('inf')):
                db.add(Usage(user_id=1,source='qa',model='fixture',cost_usd=cost,billing_tier='paid_estimate',created_at=STAMP))
            await db.commit()
            report = await self.report(db)
            s = report['groups'][arm]['existing']['safety']
            self.assertEqual(s['unpriced_or_invalid_usage_rows'],2)
            self.assertIsNone(s['recorded_usage_estimate_usd'])
            json.dumps(report,allow_nan=False)

    async def test_real_miniapp_error_writer_reaches_aggregate_without_private_content(self):
        from app.services.app_error_context_service import AppErrorContextService
        enrolled = datetime.now(timezone.utc)-timedelta(hours=1)
        async with self.sessions() as db:
            arm = await self.enroll(db,1,at=enrolled)
            await db.commit()
            self.assertEqual(await AppErrorContextService(db).record_miniapp_error_owner(7001,
                {'error_message':'private-sentinel','url':'https://private.invalid','created_at':'1900-01-01'}),1)
            report = await self.report(db,enrolled+timedelta(days=8))
            self.assertEqual(report['groups'][arm]['existing']['safety']['observed_error_facts'],1)
            self.assertNotIn('private-sentinel',json.dumps(report))
            self.assertNotIn('private.invalid',json.dumps(report))

    async def test_complete_retained_diagnostics_beyond_5000_rows_and_30_days(self):
        async with self.sessions() as db:
            arm = await self.enroll(db,1)
            await db.execute(insert(Message),[dict(user_id=1,role='assistant',content_type='app_error_context',
                content='private-sentinel',created_at=STAMP) for _ in range(5101)])
            await db.execute(insert(Event),[dict(user_id=1,source=RUN_SOURCE,event_name='learning_loop_receipt_fallback',
                dedupe_key=f'safety-{i}',payload_json='{"reason":"render_failed"}',created_at=STAMP) for i in range(5102)])
            await db.commit()
            s = (await self.report(db,STAMP+timedelta(days=60)))['groups'][arm]['existing']['safety']
            self.assertEqual((s['observed_error_facts'],s['observed_error_accounts']),(5101,1))
            self.assertEqual((s['fallback_facts']['render_failed'],s['observed_fallback_accounts']),(5102,1))


@unittest.skipUnless(pg.URL,'requires isolated local learning loop PostgreSQL')
class SafetyPostgresTests(SafetyTests):
    async def asyncSetUp(self):
        await pg.LearningLoopPostgresTests.asyncSetUp(self)
        async with self.sessions() as db:
            (await db.get(User,1)).telegram_id = 7001
            await db.commit()

    asyncTearDown = pg.LearningLoopPostgresTests.asyncTearDown
