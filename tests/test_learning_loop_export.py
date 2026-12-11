"""The section file is a strict projection, never a generic snapshot dump."""
import copy
import csv
import io
import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.admin_api.pwa_analytics_learning_loop import qualified_day_report
from app.admin_api.pwa_learning_loop_export import learning_loop_export, render_learning_loop_export
from app.db.models.user import User
from app.services.course_learning_loop_service import CourseLearningLoopService, EXPERIMENT_ID
from tests import test_course_learning_loop_service as fixtures
from tests import test_admin_pwa_payment_review as auth_fixtures
from tests import test_course_learning_loop_outcomes as outcome_fixtures
from unittest.mock import patch


class LearningLoopExportTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.LearningLoopTests.asyncSetUp
    asyncTearDown = fixtures.LearningLoopTests.asyncTearDown
    xp = outcome_fixtures.QualifiedDayTests.xp

    async def fixed_snapshot(self):
        from app.admin_api.pwa_analytics_experiments import learning_loop_outcomes
        now = datetime.now(timezone.utc)
        with patch.object(outcome_fixtures, 'STAMP', now-timedelta(days=46)):
            await outcome_fixtures.FixedWindowOutcomesTests.prepare(self)
        async with self.sessions() as db:
            report = await learning_loop_outcomes(db, since=now-timedelta(days=7), now=now)
        return {'platform':'overall','period':'weekly','since':(now-timedelta(days=7)).isoformat(),
            'available':True,'generated_at':now.isoformat(),
            'snapshot':{'expires_at':(now+timedelta(days=1)).isoformat(),'refresh_interval_seconds':86400},
            'metrics':{'learning_loop':{'outcomes':report}}}

    async def test_fixed_window_exports_all_assigned_beyond_the_ui_period_without_private_fields(self):
        data = await self.fixed_snapshot()
        source = data['metrics']['learning_loop']['outcomes']
        self.assertEqual(sum(g['assigned'] for a in source['groups'].values() for g in a.values()),0)
        source['analysis']['private'] = '=IMPORTDATA("secret-sentinel")'
        source['analysis']['primary']['cohorts']['existing']['user_id'] = 'secret-sentinel'
        query = self.query();query.period='weekly'
        exported = learning_loop_export(data, query)
        self.assertEqual(exported['analysis']['primary']['overall']['effect'],3)
        self.assertEqual(exported['analysis']['primary']['cohort_weights'],{'new':.5,'existing':.5})
        self.assertEqual(exported['evaluation_window']['phase'],'ready')
        self.assertIsNone(exported['analysis']['shipping_decision'])
        for fmt in ('json','csv'):
            query.format=fmt
            response=render_learning_loop_export(data,query)
            self.assertLess(len(response.body),128*1024)
            self.assertNotIn(b'secret-sentinel',response.body)
            self.assertNotIn(b'user_id',response.body)

    async def test_fixed_window_export_rejects_early_peeking_bad_bounds_and_certification(self):
        original=await self.fixed_snapshot()
        query=self.query();query.period='weekly'
        for target,key,value in (
            ('window','phase','running'),('window','report_at',original['generated_at']),
            ('analysis','source_cutoff',original['generated_at']),('analysis','shipping_decision','ship'),
            ('analysis','cuped_theta',{'new':0,'existing':.5}),
            ('unavailable','complete_source_and_retention_coverage',False),
            ('overall','effect',float('nan')),('overall','lower',8),
            ('weights','new',.9),('cohort','control_unknown',5),('cohort','alpha',.05)):
            bad=copy.deepcopy(original);report=bad['metrics']['learning_loop']['outcomes'];a=report['analysis']
            destinations={'window':report['evaluation_window'],'analysis':a,'unavailable':a['unavailable'],
                'overall':a['primary']['overall'],'weights':a['primary']['cohort_weights'],
                'cohort':a['primary']['cohorts']['new']}
            destinations[target][key]=value
            with self.subTest(target=target,key=key),self.assertRaises(ValueError):
                learning_loop_export(bad,query)

    async def snapshot(self):
        now = datetime.now(timezone.utc)
        enrolled = now-timedelta(days=8)
        async with self.sessions() as db:
            user = await db.get(User,1)
            user.created_at = enrolled-timedelta(days=1)
            await db.flush()
            service = CourseLearningLoopService(db)
            await service.save_settings(mode="ab",veto=False,now=enrolled)
            await service.resolve_map(user,client="android",capability=EXPERIMENT_ID,now=enrolled)
            await db.commit()
            report = await qualified_day_report(db,since=None,now=now)
        return {"platform":"overall","period":"all_time","since":None,"available":True,
            "generated_at":now.isoformat(),"snapshot":{"expires_at":(now+timedelta(days=1)).isoformat(),
                "refresh_interval_seconds":86400},"metrics":{"learning_loop":{"outcomes":report}}}

    def query(self,format="json",**extra):
        return SimpleNamespace(platform="overall",period="all_time",section="experiments",format=format,**extra)

    async def test_real_sql_json_csv_are_bounded_numeric_allowlists_and_keep_unknowns(self):
        data = await self.snapshot()
        report = data["metrics"]["learning_loop"]["outcomes"]
        for target in (data,data["metrics"],report,report["groups"]["control"]["new"],
                       report["groups"]["treatment"]["existing"]["business"]):
            target["user_id"] = "private-sentinel"
            target["answer"] = "=private-formula"
            target["url"] = "https://private.invalid"
        result = learning_loop_export(data,self.query())
        self.assertIsNone(result["analysis"])
        self.assertEqual(result["status"],"descriptive_uncalibrated")
        for format in ("json","csv"):
            response = render_learning_loop_export(data,self.query(format))
            self.assertLess(len(response.body),128*1024)
            self.assertIn(f"hskai-learning-loop-all_time-",response.headers["content-disposition"])
            self.assertEqual(response.headers["cache-control"],"no-store")
            for private in ("private-sentinel","private-formula","private.invalid","user_id"):
                self.assertNotIn(private,response.body.decode())
            if format=='json':
                def keys(value):
                    return {key for key,child in value.items()} | set().union(*(keys(child) for child in value.values() if isinstance(child,dict)))
                names=keys(json.loads(response.body))
            else:
                names={part for row in csv.DictReader(io.StringIO(response.body.decode())) for part in row['metric'].split('.')}
            self.assertTrue(names.isdisjoint({'answer','url','user_id','telegram_id','payment_id','payload_json'}))
        groups = [g for arm in result["groups"].values() for g in arm.values()]
        self.assertEqual(sum(g["business"]["purchase"]["matured"] for g in groups),1)
        self.assertEqual(sum(g["business"]["purchase"]["verified_first_paid"] for g in groups),0)
        self.assertIsNone(result["groups"]["treatment"]["new"]["business"]["purchase"]["conversion_rate"])

    async def test_foreign_stale_or_malformed_snapshot_fails_closed(self):
        original = await self.snapshot()
        for changes in ({"platform":"android"},{"period":"weekly"},{"since":"private"},{"available":False}):
            with self.assertRaises((ValueError,KeyError)):
                learning_loop_export({**original,**changes},self.query())
        for value in ("not-a-date","2020-01-01T00:00:00+00:00"):
            bad = copy.deepcopy(original)
            bad["snapshot"]["expires_at"] = value
            with self.assertRaises(ValueError):
                learning_loop_export(bad,self.query())
        future = datetime.now(timezone.utc)+timedelta(days=2)
        bad = copy.deepcopy(original)
        bad["generated_at"],bad["snapshot"]["expires_at"] = future.isoformat(),(future+timedelta(days=1)).isoformat()
        with self.assertRaises(ValueError):
            learning_loop_export(bad,self.query())
        bad = copy.deepcopy(original)
        bad["metrics"]["learning_loop"]["outcomes"]["analysis"] = {"unreviewed":1}
        with self.assertRaises(ValueError):
            learning_loop_export(bad,self.query())

    async def test_invalid_nonfinite_and_noncount_values_are_never_exported(self):
        original = await self.snapshot()
        for value in (-1,True,1.5,float("nan"),float("inf"),"1",None):
            bad = copy.deepcopy(original)
            bad["metrics"]["learning_loop"]["outcomes"]["groups"]["control"]["new"]["assigned"] = value
            with self.assertRaises(ValueError):
                learning_loop_export(bad,self.query())
        for value in (-.1,1.1,float("nan"),"private",True):
            bad = copy.deepcopy(original)
            bad["metrics"]["learning_loop"]["outcomes"]["groups"]["control"]["new"]["business"]["purchase"]["conversion_rate"] = value
            with self.assertRaises(ValueError):
                learning_loop_export(bad,self.query())

    async def test_snapshot_is_not_mutated_and_format_is_closed(self):
        data = await self.snapshot()
        before = json.dumps(data,sort_keys=True)
        render_learning_loop_export(data,self.query("csv"))
        self.assertEqual(json.dumps(data,sort_keys=True),before)
        with self.assertRaises(ValueError):
            render_learning_loop_export(data,self.query("html"))

    async def test_integrity_has_no_shipping_claim_and_rejects_inconsistent_counts(self):
        original=await self.snapshot()
        self.assertIsNone(learning_loop_export(original,self.query())['allocation_integrity']['shipping_decision'])
        for field,value in (('shipping_decision','ship'),('investigate',True)):
            bad=copy.deepcopy(original)
            bad['metrics']['learning_loop']['outcomes']['allocation_integrity'][field]=value
            with self.assertRaises(ValueError):
                learning_loop_export(bad,self.query())
        bad=copy.deepcopy(original)
        bad['metrics']['learning_loop']['outcomes']['allocation_integrity']['overall']['assigned']+=1
        with self.assertRaises(ValueError):
            learning_loop_export(bad,self.query())


class LearningLoopExportTransportTests(auth_fixtures.PaymentFixtures,unittest.IsolatedAsyncioTestCase):
    asyncSetUp = auth_fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = auth_fixtures.AdminPwaPaymentReviewTests.asyncTearDown

    async def request(self,*,reader=None,format="json",payload=None,cookie=auth_fixtures.COOKIE,
                      origin="https://hskai.app",query_string="",raw=None):
        from fastapi import FastAPI
        from httpx import ASGITransport, AsyncClient
        from app.admin_api.pwa_analytics_transport import create_admin_pwa_analytics_router
        from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
        app = FastAPI()
        app.include_router(create_admin_pwa_analytics_router(settings_obj=self.settings,
            session_factory=self.sessions,analytics_reader=reader))
        async with AsyncClient(transport=ASGITransport(app=app),base_url="https://hskai.app") as client:
            fields = {"content":raw} if raw is not None else {"json":payload if payload is not None else {
                "format":format,"period":"all_time","section":"experiments","platform":"overall"}}
            return await client.post("/api/admin/v1/analytics/export"+query_string,headers={"Origin":origin,
                "Cookie":ADMIN_PWA_COOKIE_NAME+"="+cookie,"Content-Type":"application/json"},**fields)

    async def test_real_authenticated_files_reuse_the_same_warm_section_snapshot(self):
        from app.admin_api.pwa_analytics_cache import AdminPwaAnalyticsReader, section_projection
        await LearningLoopExportTests.snapshot(self)
        calls = 0
        async def projection(db,query):
            nonlocal calls
            calls += 1
            return await section_projection(db,query,section="experiments")
        reader = AdminPwaAnalyticsReader(settings_obj=self.settings,session_factory=self.sessions,
            projections={"experiments":projection})
        try:
            first = await self.request(reader=reader)
            self.assertEqual(first.status_code,200,first.text)
            self.assertEqual(first.json()["dataset"],"hskai_learning_loop")
            second = await self.request(reader=reader,format="csv")
            self.assertEqual(second.status_code,200,second.text)
            self.assertEqual(second.headers["content-type"].split(";")[0],"text/csv")
            self.assertEqual(calls,1)
            self.assertNotIn("user_id",second.text)
        finally:
            await reader.aclose()

    async def test_body_origin_cookie_and_selector_guards_precede_reader(self):
        reader = AsyncMock()
        for values in ({"format":"html"},{"format":"json","section":"home"},
                       {"format":"json","platform":"android"},{"format":"json","user_id":1},
                       {"format":"json","period":"forever"},{"format":"json","url":"https://private.invalid"},{}):
            self.assertEqual((await self.request(reader=reader,payload=values)).status_code,400,values)
        self.assertEqual((await self.request(reader=reader,origin="https://evil.invalid")).status_code,403)
        self.assertEqual((await self.request(reader=reader,cookie="invalid")).status_code,401)
        self.assertEqual((await self.request(reader=reader,query_string="?user_id=1")).status_code,400)
        self.assertEqual((await self.request(reader=reader,raw=b"{"+b" "*2048+b"}")).status_code,400)
        reader.assert_not_awaited()

    async def test_late_revocation_and_malformed_snapshot_never_release_file(self):
        from sqlalchemy import event, select
        from app.db.models.admin_pwa import AdminPwaSession
        data = await LearningLoopExportTests.snapshot(self)
        active = 0
        def checkout(*args):
            nonlocal active
            active += 1
        def checkin(*args):
            nonlocal active
            active -= 1
        async def revoke(query):
            self.assertEqual(active,0)
            async with self.sessions() as db:
                session = await db.scalar(select(AdminPwaSession))
                session.revoked_at = datetime.now(timezone.utc)
                await db.commit()
            return data
        event.listen(self.engine.sync_engine,'checkout',checkout)
        event.listen(self.engine.sync_engine,'checkin',checkin)
        try:
            denied = await self.request(reader=revoke)
        finally:
            event.remove(self.engine.sync_engine,'checkout',checkout)
            event.remove(self.engine.sync_engine,'checkin',checkin)
        self.assertEqual(denied.status_code,401)
        self.assertNotIn("attachment",denied.headers.get("content-disposition",""))

    async def test_unavailable_or_nonfinite_result_fails_without_private_error_details(self):
        data = await LearningLoopExportTests.snapshot(self)
        data["metrics"]["learning_loop"]["outcomes"]["groups"]["control"]["new"]["assigned"] = float("nan")
        response = await self.request(reader=AsyncMock(return_value=data))
        self.assertEqual(response.status_code,503)
        self.assertNotIn("NaN",response.text)
        self.assertNotIn("attachment",response.headers.get("content-disposition",""))
