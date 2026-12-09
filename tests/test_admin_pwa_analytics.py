"""Real bounded analytics fixtures; no dashboard demo values or private rows."""
from datetime import datetime, timedelta, timezone
import json
import unittest

from sqlalchemy import event, select

from app.admin_api import pwa_analytics as api
from app.admin_api.pwa_read import read_transaction
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.payment import Payment
from app.db.models.user import User
from tests import test_admin_pwa_payment_review as fixtures

NOW=datetime(2026,10,26,12,tzinfo=timezone.utc)


class AnalyticsProjectionTests(fixtures.PaymentFixtures,unittest.IsolatedAsyncioTestCase):
    asyncSetUp=fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown=fixtures.AdminPwaPaymentReviewTests.asyncTearDown

    async def seed_analytics(self):
        async with self.sessions() as db:
            admin=await db.get(User,101);admin.created_at=NOW-timedelta(days=100);admin.language='uz';admin.level='hsk1';admin.last_active_at=NOW-timedelta(days=100)
            first=await db.get(User,1);first.created_at=NOW-timedelta(days=1);first.status='active'
            first.payment_status='approved';first.end_date=NOW+timedelta(days=2);first.language='ru';first.level='nhsk2'
            first.last_active_at=NOW-timedelta(hours=1)
            second=await db.get(User,2);second.created_at=NOW-timedelta(days=10);second.status='free'
            second.language='tj';second.level='hsk1';second.last_active_at=NOW-timedelta(hours=2)
            second.bot_blocked_at=NOW-timedelta(hours=3)
            db.add(User(id=3,telegram_id=3003,status='free',created_at=NOW+timedelta(days=1),
                        language='PRIVATE',level='PRIVATE name'))
            pending=await db.scalar(select(Payment));pending.submitted_at=NOW-timedelta(hours=1)
            for user_id,tid,delta in ((1,2002,-1),(None,2002,-2),(None,999999,-3),(1,None,1)):
                db.add(Payment(user_id=user_id,user_telegram_id=tid,amount=100,currency='TJS',
                    plan_type='1_month',payment_method='visa',payment_status='approved',
                    submitted_at=NOW+timedelta(hours=delta),reviewed_at=NOW+timedelta(hours=delta)))
            for user_id,tid,name,when in (
                (1,None,'lesson_started',NOW-timedelta(minutes=3)),
                (1,2002,'android_lesson_completed',NOW-timedelta(minutes=2)),
                (None,2002,'training_started',NOW-timedelta(minutes=1)),
                (1,None,'lesson_started',NOW-timedelta(days=1)),
                (None,999999,'lesson_started',NOW-timedelta(minutes=1)),
                (1,None,'lesson_completed',NOW+timedelta(hours=1)),
            ):
                db.add(Event(user_id=user_id,telegram_id=tid,event_name=name,created_at=when,
                             source='course_miniapp',payload_json='{"PRIVATE":"must not escape"}'))
            await db.commit()

    async def projection(self, *, period='weekly', overview=False):
        async with self.sessions() as db:
            async with read_transaction(db):
                return await api.home_overview_metrics(db,period=period,now=NOW,overview=overview)

    async def test_home_counts_are_actual_canonical_snapshot_without_mixed_time_or_private_rows(self):
        await self.seed_analytics();result=await self.projection();m=result['metrics']
        self.assertEqual((m['users_total'],m['new_accounts'],m['active_accounts'],m['active_today']),(3,1,2,2))
        self.assertEqual((m['active_pro'],m['expiring_pro'],m['bot_blocked']),(1,1,1))
        self.assertEqual(m['pending_current'],1)
        self.assertEqual(m['payments_by_status'],{'pending':1,'approved':3,'rejected':0})
        self.assertEqual(m['paying_accounts'],2)
        self.assertEqual(result['generated_at'],NOW.isoformat())
        self.assertEqual(result['timezone'],'Asia/Shanghai')
        encoded=json.dumps(result)
        self.assertNotIn('PRIVATE',encoded)
        self.assertNotIn('telegram_id',encoded)
        self.assertNotIn('user_id',encoded)

    async def test_calendar_series_is_real_zero_filled_and_canonical_deduplicated(self):
        await self.seed_analytics();result=await self.projection();series=result['metrics']['activity']
        self.assertEqual(len(series['points']),7)
        self.assertEqual(series['points'][-1],{'date':'2026-10-26','accounts':2})
        self.assertEqual(series['points'][-2],{'date':'2026-10-25','accounts':1})
        self.assertEqual(series['points'][0]['accounts'],0)
        self.assertEqual(series['scope'],'calendar_7_days')
        self.assertEqual(series['since'],'2026-10-19T16:00:00+00:00')
        for period in ('monthly','all_time'):
            r=await self.projection(period=period)
            self.assertEqual(len(r['metrics']['activity']['points']),30)
            self.assertEqual(r['metrics']['activity']['scope'],'calendar_30_days')

    async def test_overview_engagement_and_distributions_keep_actual_grains(self):
        await self.seed_analytics();result=await self.projection(overview=True);m=result['metrics']
        self.assertEqual(m['course_engagement'],{'engaged_accounts':2,'started_accounts':1,'completed_accounts':1})
        self.assertEqual(m['levels'],[{'key':'hsk1','accounts':2},{'key':'nhsk2','accounts':1}])
        self.assertEqual(m['languages'],[{'key':'uz','accounts':1},{'key':'ru','accounts':1},{'key':'tj','accounts':1}])
        async with self.sessions() as db:
            u=await db.get(User,2);u.level='PRIVATE custom';u.language='PRIVATE';await db.commit()
        result=await self.projection(overview=True)
        self.assertIn({'key':'unknown','accounts':1},result['metrics']['levels'])
        self.assertNotIn('PRIVATE',json.dumps(result))

    async def test_projection_performs_only_bounded_aggregate_selects(self):
        await self.seed_analytics();statements=[]
        def record(conn,cursor,sql,*args):statements.append(sql.lower())
        event.listen(self.engine.sync_engine,'before_cursor_execute',record)
        try:
            await self.projection(overview=True)
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',record)
        self.assertEqual(len(statements),8)
        self.assertTrue(all(sql.lstrip().startswith('select ') for sql in statements))
        self.assertTrue(all('count(' in sql for sql in statements))
        self.assertFalse(any('payload_json' in sql or 'full_name' in sql for sql in statements))


class AnalyticsCacheTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import asyncio
        from tests import test_admin_pwa_statistics_cache as cache_fixtures
        from app.admin_api.pwa_analytics_cache import AdminPwaAnalyticsReader
        self.fixture=cache_fixtures.StatisticsCacheFixtures()
        self.fixture.setUp()
        self.calls={'home':0,'overview':0}
        self.active=0;self.max_active=0
        def projection(section):
            async def load(db,query):
                self.calls[section]+=1;self.active+=1;self.max_active=max(self.active,self.max_active)
                try:await asyncio.sleep(.01)
                finally:self.active-=1
                return {'platform':query.platform,'period':query.period,'available':True,
                    'generated_at':datetime.fromtimestamp(self.fixture.clock,timezone.utc).isoformat(),
                    'scope':{'section':section},'metrics':{'accounts':self.calls[section]}}
            return load
        self.reader=AdminPwaAnalyticsReader(settings_obj=self.fixture.settings,session_factory=self.fixture.sessions,
            projections={key:projection(key) for key in self.calls},
            reader_options={'clock':lambda:self.fixture.clock})

    async def asyncTearDown(self):
        await self.reader.aclose();await self.fixture.reader.aclose()

    async def test_unopened_sections_do_no_work_and_concurrent_sections_serialize(self):
        import asyncio
        from app.admin_api.pwa_analytics_cache import AnalyticsRequest
        await asyncio.gather(*(self.reader(AnalyticsRequest(section='home')) for _ in range(12)))
        self.assertEqual(self.calls,{'home':1,'overview':0})
        await self.reader(AnalyticsRequest(section='overview'))
        self.assertEqual(self.calls,{'home':1,'overview':1})
        self.fixture.clock+=86401
        await asyncio.gather(self.reader(AnalyticsRequest(section='home')),self.reader(AnalyticsRequest(section='overview')))
        self.assertEqual(self.calls,{'home':2,'overview':2})
        self.assertEqual(self.max_active,1)
        home,overview=(self.reader._readers[key] for key in ('home','overview'))
        self.assertNotEqual(home.prefix,overview.prefix)
        self.assertNotEqual(home._r2_namespace,overview._r2_namespace)
        self.assertEqual(home._lease_key,overview._lease_key)
        self.assertNotEqual(home._r2_namespace,self.fixture.reader._r2_namespace)

    async def test_original_generation_time_is_reused_then_refreshes_after_one_day(self):
        from app.admin_api.pwa_analytics_cache import AnalyticsRequest
        q=AnalyticsRequest(section='home');first=await self.reader(q)
        self.fixture.clock+=86399
        self.assertEqual((await self.reader(q))['generated_at'],first['generated_at'])
        self.fixture.clock+=2
        self.assertNotEqual((await self.reader(q))['generated_at'],first['generated_at'])
        self.assertEqual(self.calls,{'home':2,'overview':0})

    async def test_strict_scope_and_disabled_boundary_do_not_load_data(self):
        from app.admin_api.pwa_analytics_cache import AnalyticsRequest
        from app.admin_api.pwa_statistics_cache import StatisticsUnavailable
        from pydantic import ValidationError
        for values in ({'section':'private_users'},{'section':'home','user_id':1},{'platform':'arbitrary'}):
            with self.assertRaises(ValidationError):AnalyticsRequest(**values)
        self.fixture.settings.ADMIN_PWA_ENABLED=False
        with self.assertRaises(StatisticsUnavailable):await self.reader(AnalyticsRequest())
        self.assertEqual(sum(self.calls.values()),0)


class AnalyticsTransportTests(fixtures.PaymentFixtures,unittest.IsolatedAsyncioTestCase):
    asyncSetUp=fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown=fixtures.AdminPwaPaymentReviewTests.asyncTearDown

    async def request(self, *, reader=None, cookie=fixtures.COOKIE, payload=None, origin='https://hskai.app'):
        from fastapi import FastAPI
        from httpx import ASGITransport, AsyncClient
        from app.admin_api.pwa_analytics_transport import create_admin_pwa_analytics_router
        from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
        app=FastAPI();app.include_router(create_admin_pwa_analytics_router(settings_obj=self.settings,
            session_factory=self.sessions,analytics_reader=reader))
        async with AsyncClient(transport=ASGITransport(app=app),base_url='https://hskai.app') as client:
            return await client.post('/api/admin/v1/analytics',json=payload or {'section':'home'},headers={
                'Origin':origin,'Cookie':ADMIN_PWA_COOKIE_NAME+'='+cookie})

    async def test_actual_authenticated_projection_is_private_and_body_is_strict(self):
        from unittest.mock import AsyncMock
        response=await self.request()
        self.assertEqual(response.status_code,200,response.text)
        self.assertIn('no-store',response.headers['cache-control'])
        self.assertEqual(response.json()['scope']['section'],'home')
        self.assertIn('snapshot',response.json())
        reader=AsyncMock()
        for values in ({'section':'home','user_id':1},{'section':'private_users'},{'section':'home','url':'https://evil.invalid'}):
            denied=await self.request(payload=values,reader=reader)
            self.assertEqual(denied.status_code,400)
        self.assertEqual((await self.request(reader=reader,origin='https://evil.invalid')).status_code,403)
        self.assertEqual((await self.request(reader=reader,cookie='invalid')).status_code,401)
        reader.assert_not_awaited()

    async def test_cache_boundary_releases_connection_and_late_revocation_denies_result(self):
        from app.db.models.admin_pwa import AdminPwaSession
        active=0
        def checkout(*args):
            nonlocal active
            active+=1
        def checkin(*args):
            nonlocal active
            active-=1
        async def reader(query):
            self.assertEqual(active,0)
            async with self.sessions() as db:
                (await db.get(AdminPwaSession,self.session_id)).revoked_at=datetime.now(timezone.utc)
                await db.commit()
            return {'available':True,'metrics':{'PRIVATE':10}}
        event.listen(self.engine.sync_engine,'checkout',checkout);event.listen(self.engine.sync_engine,'checkin',checkin)
        try:response=await self.request(reader=reader)
        finally:
            event.remove(self.engine.sync_engine,'checkout',checkout);event.remove(self.engine.sync_engine,'checkin',checkin)
        self.assertEqual(response.status_code,401)
        self.assertNotIn('PRIVATE',response.text)

class CompleteAnalyticsTests(AnalyticsProjectionTests):
    async def test_all_sections_execute_real_sql_and_never_export_private_records(self):
        from app.admin_api.pwa_analytics_cache import section_projection, AnalyticsRequest
        from unittest.mock import patch
        from app.admin_api.pwa_analytics_finance import Entry, Traffic, Ledger, Usage
        from app.db.models.desktop import DesktopDevice
        await self.seed_analytics()
        async with self.sessions() as db:
            db.add_all([
                Entry(user_id=1,telegram_id=2002,source='profile',created_at=NOW-timedelta(hours=3)),
                Entry(user_id=1,source='PRIVATE secret',created_at=NOW-timedelta(hours=4)),
                Traffic(visit_day=NOW.date(),source='youtube',visits=7),
                Ledger(transaction_type='profit',source='manual_profit',amount_usd=4,created_at=NOW),
                Ledger(transaction_type='expense',source='PRIVATE note',amount_usd=2,created_at=NOW),
                Usage(user_id=1,source='qa',model='gemini-2.5-flash',billing_tier='paid_estimate',cost_usd=.25,total_tokens=123,created_at=NOW),
                DesktopDevice(id='synthetic-device',user_id=1,platform='android',installation_key_hash='PRIVATE key',app_version='1.2.3',created_at=NOW),
            ])
            await db.commit()
        class FixedDatetime:
            @staticmethod
            def now(*args):return NOW
        values={}
        for section in ('home','overview','course','platform','funnel','money','sources','report','experiments'):
            async with self.sessions() as db:
                async with read_transaction(db):
                    with patch('app.admin_api.pwa_analytics_cache.datetime',FixedDatetime):
                        values[section]=await section_projection(db,AnalyticsRequest(section=section),section=section)
            self.assertEqual(values[section]['scope']['section'],section)
            self.assertNotIn('PRIVATE',json.dumps(values[section]))
            self.assertLess(len(json.dumps(values[section])),128*1024)
        m=values['money']['metrics']
        self.assertEqual(m['payments'],3)
        self.assertEqual(m['ai_requests'],1)
        self.assertAlmostEqual(m['ai_usd'],.25)
        self.assertEqual(m['currencies'],[{'currency':'TJS','amount':300,'payments':3}])
        self.assertEqual(m['renewal_payments'],0)
        self.assertEqual(values['sources']['metrics']['traffic'],[{'source':'youtube','visits':7}])
        self.assertEqual(values['sources']['metrics']['entries'][0]['histories'],1)
        self.assertEqual(values['course']['metrics']['foundation']['completion_percent'],None)
        self.assertEqual(values['course']['metrics']['retention']['d1']['returned'],0)
        self.assertEqual(values['platform']['metrics']['platforms'][0]['devices'],1)

    async def test_metric_states_separate_unavailable_not_applicable_and_real_zero(self):
        from app.admin_api.pwa_analytics_cache import AnalyticsRequest, section_projection
        from unittest.mock import patch

        async def project(section, platform="overall"):
            async with self.sessions() as db, read_transaction(db):
                with patch("app.admin_api.pwa_analytics_cache.datetime") as clock:
                    clock.now.return_value = NOW
                    return await section_projection(
                        db, AnalyticsRequest(section=section, platform=platform), section=section,
                    )

        money = await project("money", "iphone_pwa")
        # PWA payments carry a server-set source (3.2), so an empty window is a real zero.
        self.assertEqual(money["metrics"]["revenue_usd"], 0)
        self.assertEqual(money["metric_states"]["revenue_usd"], {"state": "available", "reason": None})
        self.assertNotIn("ai_usd", money["metrics"])
        self.assertEqual(money["metric_states"]["ai_usd"],
                         {"state": "unavailable", "reason": "not_instrumented"})
        self.assertEqual(money["metric_states"]["manual_profit_usd"],
                         {"state": "not_applicable", "reason": "not_applicable"})
        home = await project("home", "android")
        self.assertNotIn("payments_by_status", home["metrics"])
        self.assertEqual(home["metric_states"]["payments_by_status"],
                         {"state": "unavailable", "reason": "attribution_not_audited"})
        course = await project("course")
        self.assertEqual(course["metrics"]["voice_minutes"], 0)
        self.assertEqual(course["metric_states"]["voice_minutes"], {"state": "available", "reason": None})
        self.assertIsNone(course["metrics"]["direct_activation"])
        self.assertEqual(course["metric_states"]["direct_activation"],
                         {"state": "unavailable", "reason": "no_data"})

        await self.seed_analytics()
        with patch("app.admin_api.pwa_analytics_learning.DETAIL_LIMIT", 1):
            limited = await project("course")
        self.assertIsNone(limited["metrics"]["lesson_seconds"])
        self.assertEqual(limited["metric_states"]["lesson_seconds"],
                         {"state": "unavailable", "reason": "detail_limited"})

    async def test_detail_limit_refuses_partial_metric_and_exact_expiring_cohort(self):
        from app.admin_api.pwa_analytics_learning import bounded_rows
        from app.admin_api.pwa_read import _user_segment_clause
        from unittest.mock import patch
        await self.seed_analytics()
        async with self.sessions() as db:
            with patch('app.admin_api.pwa_analytics_learning.DETAIL_LIMIT',1):
                self.assertIsNone(await bounded_rows(db,select(User.id)))
            ids=(await db.scalars(select(User.id).where(_user_segment_clause('expiring_pro',now=NOW)))).all()
        result=await self.projection()
        self.assertEqual(ids,[1])
        self.assertEqual(len(ids),result['metrics']['expiring_pro'])

class AnalyticsDefinitionTests(AnalyticsProjectionTests):
    async def test_retention_maturity_and_exact_window_boundaries(self):
        from app.admin_api.pwa_analytics_learning import retention
        async with self.sessions() as db:
            first=await db.get(User,1);first.created_at=NOW-timedelta(days=2)
            second=await db.get(User,2);second.created_at=NOW-timedelta(days=1)
            admin=await db.get(User,101);admin.created_at=NOW-timedelta(days=100)
            db.add_all([Event(user_id=1,event_name='miniapp_opened',created_at=NOW-timedelta(days=1)),
                Event(user_id=2,event_name='miniapp_opened',created_at=NOW)])
            await db.commit()
            result=await retention(db,since=NOW-timedelta(days=7),now=NOW)
        self.assertEqual(result['d1']['eligible'],1)
        self.assertEqual(result['d1']['returned'],1)
        self.assertEqual(result['d1']['percent'],100)
        self.assertEqual(result['d7']['percent'],None)

    async def test_return_retention_counts_verified_returns_once_and_excludes_passive_rows(self):
        # Task 5.1 (design D5): beside the unchanged `course_open` series.
        from app.admin_api.pwa_analytics_learning import retention, return_retention
        from app.db.models.voice_practice_session import VoicePracticeSession as Voice
        def voice(user_id,turns):
            return Voice(id=f'voice-{user_id}',user_id=user_id,role='friend',level='hsk1',language='uz',voice='female',status='completed',
                turn_count=turns,started_at=day1+timedelta(hours=2),ended_at=day1+timedelta(hours=3))
        registered=NOW-timedelta(days=2);day1=registered+timedelta(days=1)
        async with self.sessions() as db:
            for user_id in (1,2,101):(await db.get(User,user_id)).created_at=registered
            db.add(User(id=3,telegram_id=3003,status='free',created_at=registered))
            await db.flush()
            db.add_all([
                # One account returning in two apps counts once; the Mini App row
                # is owned by Telegram ID only.
                Event(user_id=None,telegram_id=2002,event_name='miniapp_opened',created_at=day1+timedelta(hours=1)),
                Event(user_id=2,event_name='android_app_opened',created_at=day1+timedelta(hours=5)),
                # Passive or client-writable rows, a feedback reservation and bare
                # Voice telemetry are not return evidence; nor is a day-0 open.
                *[Event(user_id=1,event_name=name,created_at=day1+timedelta(hours=1)) for name in
                  ('card_seen','lesson_started','paywall_seen','app_telegram_feedback_reserved','voice_started','voice_completed')],
                Event(user_id=1,event_name='miniapp_opened',created_at=registered+timedelta(hours=1)),
                voice(1,0),
                # A confirmed Voice turn and a server-written learning outcome are.
                voice(101,2),
                Event(user_id=3,event_name='mistake_review_completed',created_at=day1+timedelta(hours=1)),
            ])
            await db.commit()
            since=NOW-timedelta(days=7)
            legacy=await retention(db,since=since,now=NOW)
            returned=await return_retention(db,since=since,now=NOW)
        self.assertEqual((returned['d1']['eligible'],returned['d1']['returned'],returned['d1']['percent']),(4,3,75))
        self.assertEqual((returned['d7']['eligible'],returned['d7']['percent']),(0,None))
        # The legacy series still reads course-map opens only.
        self.assertEqual((legacy['d1']['eligible'],legacy['d1']['returned']),(4,1))
        self.assertEqual({k:v for k,v in returned['d1'].items() if k.startswith('cohort')},
                         {k:v for k,v in legacy['d1'].items() if k.startswith('cohort')})

    async def test_return_retention_dates_a_voice_return_by_its_turn(self):
        # Audit #31: a session started before day 1 with a spoken turn on day 1
        # is a day-1 return; one that only spans into day 1 without a turn is not.
        from app.admin_api.pwa_analytics_learning import return_retention
        from app.db.models.ai_usage import AIUsageEvent
        from app.db.models.voice_practice_session import VoicePracticeSession as Voice
        registered=NOW-timedelta(days=2);day1=registered+timedelta(days=1)
        def spanning(user_id):
            return Voice(id=f'voice-span-{user_id}',user_id=user_id,role='friend',level='hsk1',language='uz',voice='female',
                status='completed',turn_count=3,started_at=day1-timedelta(minutes=30),ended_at=day1+timedelta(minutes=30))
        def turn(source,at,**account):
            return AIUsageEvent(source=source,model='fixture',created_at=at,**account)
        async with self.sessions() as db:
            for user_id in (1,2,101):(await db.get(User,user_id)).created_at=registered
            db.add(User(id=3,telegram_id=3003,status='free',created_at=registered))
            await db.flush()
            db.add_all([spanning(1),spanning(2),
                turn('voice_practice_reply',day1+timedelta(minutes=10),user_id=1),
                # Legacy usage owned by Telegram ID only.
                turn('voice_live_audio',day1+timedelta(hours=2),user_telegram_id=9001),
                # Text chat usage and a day-0 turn are not Voice returns.
                turn('chat',day1+timedelta(hours=2),user_id=3),
                turn('voice_practice_reply',day1-timedelta(minutes=20),user_id=2)])
            await db.commit()
            returned=await return_retention(db,since=NOW-timedelta(days=7),now=NOW)
        self.assertEqual((returned['d1']['eligible'],returned['d1']['returned']),(4,2))

    def test_return_evidence_is_server_written_only(self):
        from app.admin_api.pwa_analytics_learning import RETURN_LEARNING_EVENTS, RETURN_OPEN_EVENTS
        from app.db.models.course_miniapp_event import CLIENT_COURSE_MINIAPP_EVENT_NAMES
        from app.services.activity_feedback_service import APP_TELEGRAM_FEEDBACK_RESERVATION
        allow=set(RETURN_OPEN_EVENTS+RETURN_LEARNING_EVENTS)
        self.assertFalse(allow&set(CLIENT_COURSE_MINIAPP_EVENT_NAMES))
        self.assertFalse(allow&{APP_TELEGRAM_FEEDBACK_RESERVATION,'voice_started','voice_completed','card_seen'})

    async def test_declared_signup_cohort_maturity_ownership_and_first_pro(self):
        from unittest.mock import patch
        from app.admin_api.pwa_analytics_finance import declared_signup_cohort, sources_metrics
        from app.services.hsk30_unlock_service import HSK30_UNLOCK_PLAN_TYPE

        async with self.sessions() as db:
            # Mature weekly registrations are in (NOW-14d, NOW-7d].
            first = await db.get(User, 1)
            first.created_at = NOW - timedelta(days=10)
            first.signup_declared_source = "google"
            second = await db.get(User, 2)
            second.created_at = NOW - timedelta(days=8)
            second.signup_declared_source = "google"
            admin = await db.get(User, 101)
            admin.signup_declared_source = "PRIVATE arbitrary text"
            for uid, label, age in ((3, "chatgpt", 7), (4, "chatgpt", 6),
                                    (5, "google", 14), (6, None, 9),
                                    (7, "instagram", 9)):
                db.add(User(id=uid, signup_declared_source=label,
                            created_at=NOW-timedelta(days=age)))
            await db.flush()
            for uid, tid, name, age in (
                (1, 2002, "lesson_completed", 9),  # canonical owner wins
                (1, None, "book_lesson_completed", 8),  # duplicate account
                (2, None, "lesson_started", 7),  # not completion
                (2, None, "lesson_completed", 9),  # before signup
                (2, None, "lesson_completed", 1),  # exactly at 7d: excluded
                (3, None, "lesson_completed", 6),
                (4, None, "lesson_completed", 5),  # immature
                (6, None, "lesson_completed", 8),  # unknown source
            ):
                db.add(Event(user_id=uid, telegram_id=tid, event_name=name,
                             created_at=NOW-timedelta(days=age), source="course_miniapp"))
            for uid, tid, plan, status, age in (
                (1, 2002, "1_month", "approved", 9),
                (1, None, "1_month", "approved", 8),  # renewal not new payer
                (2, None, "1_month", "pending", 7),
                (2, None, HSK30_UNLOCK_PLAN_TYPE, "approved", 7),
                (2, None, "1_month", "approved", 1),  # outside first week
                (3, None, "1_month", "approved", 0),  # exact deadline
                (7, None, "1_month", "approved", 10),  # prior history
                (7, None, "1_month", "approved", 8),
            ):
                at = NOW-timedelta(days=age)
                db.add(Payment(user_id=uid, user_telegram_id=tid, plan_type=plan,
                               payment_status=status, amount=10, currency="USD",
                               submitted_at=at, reviewed_at=at))
            await db.commit()
            cohort = await declared_signup_cohort(db, since=NOW-timedelta(days=7), now=NOW)
            empty = await declared_signup_cohort(db, since=NOW-timedelta(days=7),
                                                now=NOW-timedelta(days=100))
            # The durable report must not run or expose this internal projection.
            with patch("app.admin_api.pwa_analytics_finance.declared_signup_cohort",
                       side_effect=AssertionError("cohort query before privacy acceptance")):
                result = await sources_metrics(db, since=NOW-timedelta(days=7), now=NOW)
        coverage = result["website_acquisition_coverage"]
        self.assertEqual(coverage["declared_signup_cohort"],
                         {"state": "unavailable", "reason": "privacy_acceptance_pending", "rows": []})
        self.assertEqual(cohort["state"], "available")
        self.assertEqual(cohort["observation_days"], 7)
        self.assertEqual(cohort["cohort_since_exclusive"], (NOW-timedelta(days=14)).isoformat())
        rows = {row["source"]: row for row in cohort["rows"]}
        self.assertEqual(set(rows), {"google", "chatgpt", "instagram"})
        self.assertEqual(rows["google"], {"source": "google", "registered_accounts": 2,
            "lesson_completed_accounts": 1, "first_approved_pro_accounts": 1,
            "lesson_completion_percent": 50.0, "first_approved_pro_percent": 50.0})
        self.assertEqual(rows["chatgpt"]["registered_accounts"], 1)
        self.assertEqual(rows["chatgpt"]["lesson_completed_accounts"], 1)
        self.assertEqual(rows["chatgpt"]["first_approved_pro_accounts"], 0)
        self.assertEqual(rows["instagram"]["first_approved_pro_accounts"], 0)
        self.assertEqual(coverage["visitor_to_paid_conversion"],
                         {"state": "unavailable", "reason": "no_joined_cohort"})
        self.assertNotIn("PRIVATE", json.dumps(cohort))
        self.assertNotIn("user_id", json.dumps(cohort))
        self.assertEqual(empty["state"], "unavailable")
        self.assertEqual(empty["rows"], [])

    async def test_sources_r2_privacy_gate_does_not_restore_v3_counts(self):
        from unittest.mock import patch
        from app.admin_api.pwa_analytics_cache import (
            AdminPwaAnalyticsReader, AnalyticsRequest, section_projection,
        )
        from app.admin_api.pwa_statistics_cache import AdminPwaStatisticsReader
        from tests.test_admin_pwa_daily_r2_cache import DailyAggregateFixtures

        fixture = DailyAggregateFixtures()
        fixture.setUp()
        fixture.clock = NOW.timestamp()
        await self.seed_analytics()
        async with self.sessions() as db:
            user = await db.get(User, 2)
            user.signup_declared_source = "chatgpt"
            await db.commit()

        class FixedDatetime:
            @staticmethod
            def now(*args):
                return NOW

        args = dict(settings_obj=fixture.settings, session_factory=self.sessions,
                    clock=lambda: fixture.clock, r2_store=fixture.r2)
        async def old_projection(db, query):
            data = await section_projection(db, query, section="sources")
            data["metrics"]["website_acquisition_coverage"]["declared_signup_cohort"] = {
                "state": "available", "reason": None,
                "rows": [{"source": "chatgpt", "registered_accounts": 1}],
            }
            return data

        legacy = AdminPwaStatisticsReader(**args, loader=old_projection,
                                         cache_scope="analytics_sources_v3")
        reader_args = dict(settings_obj=fixture.settings, session_factory=self.sessions,
                           reader_options={"clock": lambda: fixture.clock, "r2_store": fixture.r2})
        current = AdminPwaAnalyticsReader(**reader_args)
        restarted = AdminPwaAnalyticsReader(**reader_args)
        query = AnalyticsRequest(section="sources", period="all_time", platform="overall")
        expected = {"state": "unavailable", "reason": "privacy_acceptance_pending", "rows": []}
        def cohort(data):
            return data["metrics"]["website_acquisition_coverage"]["declared_signup_cohort"]
        try:
            from app.admin_api.pwa_read import StatisticsRequest
            with patch("app.admin_api.pwa_analytics_cache.datetime", FixedDatetime):
                old = await legacy(StatisticsRequest(period="all_time", platform="overall"))
                self.assertEqual(cohort(old)["rows"][0]["registered_accounts"], 1)
                with patch("app.admin_api.pwa_analytics_finance.declared_signup_cohort",
                           side_effect=AssertionError("private query must not run")):
                    fresh = await current(query)
                    self.assertEqual(cohort(fresh), expected)
                    self.assertEqual(cohort(await restarted(query)), expected)
            new_reader = current._readers["sources"]
            self.assertTrue(new_reader.prefix.endswith(":analytics_sources_v4"))
            self.assertNotEqual(new_reader._r2_namespace, legacy._r2_namespace)
            old_key = ("statistics", legacy._r2_namespace, "overall_all_time")
            new_key = ("statistics", new_reader._r2_namespace, "overall_all_time")
            self.assertEqual(cohort(json.loads(fixture.r2.items[new_key])["data"]), expected)
            self.assertEqual(cohort(json.loads(fixture.r2.items[old_key])["data"])["state"], "available")
            self.assertEqual(fixture.r2.puts, 2)
        finally:
            await legacy.aclose()
            await current.aclose()
            await restarted.aclose()

    async def test_finance_uses_full_prior_canonical_history_and_unknown_currency_is_not_priced(self):
        from app.admin_api.pwa_analytics_finance import money_metrics, sources_metrics, Entry
        await self.seed_analytics()
        async with self.sessions() as db:
            db.add_all([Payment(user_id=1,user_telegram_id=2002,amount=10,currency='USD',plan_type='1_month',
                payment_method='visa',payment_status='approved',submitted_at=NOW-timedelta(days=40),reviewed_at=NOW-timedelta(days=40)),
                Payment(user_id=2,amount=999,currency='PRIVATE',plan_type='1_month',payment_method='visa',payment_status='approved',
                submitted_at=NOW-timedelta(minutes=5),reviewed_at=NOW-timedelta(minutes=4)),
                Entry(user_id=1,telegram_id=2002,source='profile',created_at=NOW-timedelta(hours=2)),
                Entry(user_id=1,source='broadcast',created_at=NOW-timedelta(minutes=2))])
            await db.commit()
            m=await money_metrics(db,since=NOW-timedelta(days=7),now=NOW)
            sources=await sources_metrics(db,since=NOW-timedelta(days=7),now=NOW)
        self.assertEqual(m['payments'],4)
        self.assertEqual(m['renewal_payments'],2)
        self.assertEqual(m['unpriced_payments'],1)
        self.assertEqual(m['unknown_currency_payments'],1)
        self.assertNotIn('PRIVATE',json.dumps(m))
        self.assertEqual(next(row['payments'] for row in sources['attribution'] if row['source']=='profile'),1)
        self.assertFalse(any(row['source']=='broadcast' for row in sources['attribution']))

    async def test_finance_averages_exclude_unpriced_payments_and_payers(self):
        # Audit #34: an unpriced payment is reported apart, never as a $0 sale.
        from app.admin_api.pwa_analytics_finance import money_metrics
        def approved(user_id,amount,currency,minutes):
            return Payment(user_id=user_id,amount=amount,currency=currency,plan_type='1_month',payment_method='visa',
                payment_status='approved',submitted_at=NOW-timedelta(minutes=minutes),reviewed_at=NOW-timedelta(minutes=minutes))
        async with self.sessions() as db:
            db.add_all([approved(1,10,'USD',60),approved(1,20,'USD',30),approved(2,999,'PRIVATE',20)])
            await db.commit()
            m=await money_metrics(db,since=NOW-timedelta(days=7),now=NOW)
        self.assertEqual((m['payments'],m['unpriced_payments'],m['paying_histories'],m['revenue_usd']),(3,1,2,30))
        # $30 over two priced payments and one payer with a priced payment
        # (was $30/3 and $30/2).
        self.assertEqual((m['average_payment_usd'],m['arppu_usd']),(15,30))

    async def test_finance_splits_manual_and_lava_channels_and_counts_lava_lifecycle(self):
        from app.admin_api.pwa_analytics_finance import money_metrics
        from app.db.models.lava import LavaInvoice
        await self.seed_analytics()
        at=NOW-timedelta(days=1)
        async with self.sessions() as db:
            db.add_all([
                Payment(user_id=1,amount=10,currency='USD',plan_type='1_month',payment_method='lava',
                    payment_status='approved',submitted_at=at,reviewed_at=at),
                Payment(user_id=2,amount=27,currency='USD',plan_type='3_months',payment_method='lava',
                    payment_status='refunded',submitted_at=at,reviewed_at=at),
                LavaInvoice(contract_id='a'*36,kind='first',user_id=1,plan_type='1_month',currency='USD',source='miniapp',
                    status='paid',subscription_status='active',paid_at=at,created_at=at,updated_at=at),
                LavaInvoice(contract_id='b'*36,kind='renewal',user_id=1,plan_type='1_month',currency='USD',source='miniapp',
                    status='paid',paid_at=at,created_at=at,updated_at=at),
                LavaInvoice(contract_id='c'*36,kind='first',user_id=2,plan_type='3_months',currency='USD',source='pwa',
                    status='refunded',revoked_at=at,created_at=at,updated_at=at),
            ])
            await db.commit()
            m=await money_metrics(db,since=NOW-timedelta(days=7),now=NOW)
        lava_row=next(row for row in m['channels'] if row['channel']=='lava')
        # A refunded lava payment is not approved revenue.
        self.assertEqual((lava_row['payments'],lava_row['usd']),(1,10.0))
        self.assertTrue(any(row['channel']=='manual' for row in m['channels']))
        self.assertEqual(m['lava'],{'active_subscriptions':1,'renewals':1,'cancelled':0,'refunded':1,'chargebacks':0})

    async def test_lazy_experiments_empty_and_mature_recovery_have_no_private_payload(self):
        from app.admin_api.pwa_analytics_experiments import experiment_metrics
        async with self.sessions() as db:
            initial=await experiment_metrics(db,since=NOW-timedelta(days=7),now=NOW)
            self.assertTrue(initial['recovery']['collecting'])
            self.assertIsNone(initial['sales']['ci_95_pp']['low_pp'])
            for uid,arm in ((1,'treatment'),(2,'control')):
                db.add(Event(user_id=uid,event_name='d1_recovery_assigned',source='d1_recovery_v1',
                    level='hsk1',lesson_order=1,created_at=NOW-timedelta(days=3),
                    payload_json=json.dumps({'arm':arm,'PRIVATE':'secret'})))
            db.add(Event(user_id=1,event_name='lesson_completed',level='hsk1',lesson_order=1,created_at=NOW-timedelta(days=2)))
            await db.commit()
            result=await experiment_metrics(db,since=NOW-timedelta(days=7),now=NOW)
        self.assertEqual(result['recovery']['matured'],2)
        self.assertEqual(result['recovery']['arms']['treatment']['lesson_completed_48h'],1)
        self.assertNotIn('PRIVATE',json.dumps(result))


import os
@unittest.skipUnless(os.environ.get('ADMIN_PWA_TEST_DATABASE_URL'),'requires isolated test PostgreSQL')
class AnalyticsPostgresTests(fixtures.PaymentFixtures,unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from tests.test_admin_pwa_postgres import AdminPwaPostgresConcurrencyTests
        await AdminPwaPostgresConcurrencyTests.asyncSetUp(self)
        await self.seed_payment()
    async def asyncTearDown(self):
        from tests.test_admin_pwa_postgres import AdminPwaPostgresConcurrencyTests
        await AdminPwaPostgresConcurrencyTests.asyncTearDown(self)
    seed_analytics=AnalyticsProjectionTests.seed_analytics
    test_all_sections_execute_real_sql_and_never_export_private_records=CompleteAnalyticsTests.test_all_sections_execute_real_sql_and_never_export_private_records
    test_retention_maturity_and_exact_window_boundaries=AnalyticsDefinitionTests.test_retention_maturity_and_exact_window_boundaries
    test_return_retention_counts_verified_returns_once_and_excludes_passive_rows=AnalyticsDefinitionTests.test_return_retention_counts_verified_returns_once_and_excludes_passive_rows
    test_return_retention_dates_a_voice_return_by_its_turn=AnalyticsDefinitionTests.test_return_retention_dates_a_voice_return_by_its_turn
    test_declared_signup_cohort_maturity_ownership_and_first_pro=AnalyticsDefinitionTests.test_declared_signup_cohort_maturity_ownership_and_first_pro
    test_finance_uses_full_prior_canonical_history_and_unknown_currency_is_not_priced=AnalyticsDefinitionTests.test_finance_uses_full_prior_canonical_history_and_unknown_currency_is_not_priced
    test_finance_averages_exclude_unpriced_payments_and_payers=AnalyticsDefinitionTests.test_finance_averages_exclude_unpriced_payments_and_payers
    test_lazy_experiments_empty_and_mature_recovery_have_no_private_payload=AnalyticsDefinitionTests.test_lazy_experiments_empty_and_mature_recovery_have_no_private_payload

class AnalyticsR2Tests(unittest.IsolatedAsyncioTestCase):
    async def test_private_r2_restores_each_section_without_recompute_and_never_crosses_basic_cache(self):
        from tests.test_admin_pwa_daily_r2_cache import DailyAggregateFixtures
        from app.admin_api.pwa_analytics_cache import AdminPwaAnalyticsReader,AnalyticsRequest
        fixture=DailyAggregateFixtures();fixture.setUp();calls={'home':0,'overview':0}
        def projection(section):
            async def load(db,query):
                calls[section]+=1
                return {'platform':query.platform,'period':query.period,'generated_at':datetime.fromtimestamp(fixture.clock,timezone.utc).isoformat(),
                    'available':True,'scope':{'section':section},'metrics':{'accounts':calls[section]},
                    'metric_states': {'accounts': {'state': 'available', 'reason': None}}}
            return load
        args=dict(settings_obj=fixture.settings,session_factory=fixture.sessions,
            projections={s:projection(s) for s in calls},reader_options={'r2_store':fixture.r2,'clock':lambda:fixture.clock})
        first=AdminPwaAnalyticsReader(**args);second=AdminPwaAnalyticsReader(**args)
        try:
            original=await first(AnalyticsRequest(section='home'))
            await first(AnalyticsRequest(section='overview'))
            restored=await second(AnalyticsRequest(section='home'))
            self.assertEqual(calls,{'home':1,'overview':1})
            self.assertEqual(restored['generated_at'],original['generated_at'])
            self.assertEqual(restored['metric_states'], original['metric_states'])
            self.assertTrue(first._readers['home'].prefix.endswith(':analytics_home_v2'))
            self.assertEqual(len(fixture.r2.items),2)
            fixture.clock+=86401
            await second(AnalyticsRequest(section='home'))
            self.assertEqual(calls['home'],2)
        finally:await first.aclose();await second.aclose()

class AnalyticsTrafficCalendarTests(AnalyticsProjectionTests):
    async def test_traffic_respects_existing_seven_utc_calendar_days_not_eight_partial_days(self):
        from app.admin_api.pwa_analytics_finance import sources_metrics,Traffic
        async with self.sessions() as db:
            for days,visits in ((7,100),(6,5),(0,2),(-1,999)):
                db.add(Traffic(visit_day=NOW.date()-timedelta(days=days),source='youtube',visits=visits))
            await db.commit()
            result=await sources_metrics(db,since=NOW-timedelta(days=7),now=NOW)
        self.assertEqual(result['traffic'],[{'source':'youtube','visits':7}])
        self.assertEqual(result['traffic_since'],'2026-10-20')
        self.assertEqual(result['traffic_timezone'],'UTC')
        coverage = result['website_acquisition_coverage']
        self.assertEqual(coverage['tagged_entry_visits']['state'], 'available')
        self.assertEqual(coverage['tagged_entry_visits']['unit'], 'visits')
        for metric in ('organic_search_visits', 'ai_referral_visits', 'unique_visitors',
                       'all_cta_clicks', 'attributed_registrations',
                       'attributed_first_lesson_completions', 'attributed_first_paid_accounts'):
            self.assertEqual(coverage[metric], {'state': 'unavailable', 'reason': 'not_instrumented'})
        self.assertEqual(coverage['visitor_to_paid_conversion'],
                         {'state': 'unavailable', 'reason': 'no_joined_cohort'})
        self.assertFalse(any('value' in row for row in coverage.values()))
