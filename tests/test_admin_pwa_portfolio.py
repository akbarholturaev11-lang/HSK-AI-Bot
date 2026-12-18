"""Manual financial facts are exact, atomic and independent of entitlements."""
import asyncio
import hashlib
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import event, func, select
from sqlalchemy.exc import DBAPIError

from app.admin_api import pwa_portfolio as api
from app.admin_api.pwa_analytics_finance import money_metrics
from app.admin_api.pwa_step_up import operation_digest
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.payment import Payment
from app.db.models.portfolio import PortfolioTransaction
from app.db.models.user import User
from app.services import portfolio_service
from tests import test_admin_pwa_payment_review as fixtures
from tests import test_admin_pwa_settings as proof_fixtures
from tests import test_admin_pwa_settings_postgres as pg


class PortfolioTests(fixtures.PaymentFixtures,unittest.IsolatedAsyncioTestCase):
    asyncSetUp=fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown=fixtures.AdminPwaPaymentReviewTests.asyncTearDown
    proof=proof_fixtures.AdminPwaSettingsTests.proof

    async def prepare(self,**overrides):
        values={'transaction_type':'expense','amount_minor':1299,'currency':'TJS','note':'PRIVATE invoice note'}|overrides
        async with self.sessions() as db:
            result=await api.prepare_portfolio(db,session_cookie=fixtures.COOKIE,
                request=api.PreparePortfolio(**values),settings_obj=self.settings)
        return api.PortfolioCommand.model_validate(result['operation']['payload'])

    async def execute(self,command,proof):
        async with self.sessions() as db:
            return await api.execute_portfolio(db,session_cookie=fixtures.COOKIE,
                request=api.ExecutePortfolio(**command.model_dump(),step_up_id=proof),settings_obj=self.settings)

    async def seed_adjustment(self, *, stored_at=None):
        effective = stored_at or (datetime.now(timezone.utc) - timedelta(days=32))
        async with self.sessions() as db:
            db.add_all([
                PortfolioTransaction(id=500,transaction_type='expense',source='manual_expense',
                    amount_usd=20,original_amount=20,original_currency='USD',created_at=effective,
                    note='PRIVATE marketing ads invoice'),
                PortfolioTransaction(id=501,transaction_type='profit',source='manual_profit',
                    amount_usd=100,original_amount=100,original_currency='USD',created_at=effective,
                    note='synthetic manual income'),
                Payment(id=700,user_id=2,amount=30,plan_type='1_month',payment_status='approved',
                    payment_method='visa',currency='USD',reviewed_at=effective,submitted_at=effective-timedelta(minutes=2)),
                PortfolioTransaction(id=502,transaction_type='profit',source='subscription_profit',
                    amount_usd=30,original_amount=30,original_currency='USD',payment_id=700,
                    created_at=effective,note='synthetic subscription truth'),
            ])
            await db.commit()
        return effective

    async def prepare_adjustment(self,target=500,kind='correct',**fields):
        proposed=({'transaction_type':'expense','amount_minor':1200,'currency':'USD',
                   'note':'PRIVATE corrected marketing ads invoice'}|fields) if kind=='correct' else None
        async with self.sessions() as db:
            result=await api.prepare_portfolio(db,session_cookie=fixtures.COOKIE,
                request=api.PreparePortfolioCorrection(kind=kind,transaction_id=target,replacement=proposed),
                settings_obj=self.settings)
        command=api.PortfolioCorrectionCommand.model_validate(result['operation']['payload'])
        self.assertEqual(result['operation'],command.operation())
        return command

    async def execute_adjustment(self,command,proof,*,cookie=fixtures.COOKIE):
        async with self.sessions() as db:
            return await api.execute_portfolio(db,session_cookie=cookie,
                request=api.ExecutePortfolioCorrection(**command.model_dump(),step_up_id=proof),
                settings_obj=self.settings)

    async def history(self, **shape):
        async with self.sessions() as db:
            return await api.read_portfolio(db,session_cookie=fixtures.COOKIE,
                                           request=api.PortfolioRead(**shape),settings_obj=self.settings)

    async def test_signed_correction_retains_original_date_category_gross_net_and_marketing_cac(self):
        effective=await self.seed_adjustment()
        period={'since':effective-timedelta(days=1),'now':effective+timedelta(days=1)}
        async with self.sessions() as db:
            before=await money_metrics(db,**period)
        self.assertEqual((before['manual_profit_usd'],before['expense_usd'],before['net_usd'],
                          before['tagged_marketing_usd'],before['tagged_cac_usd']),(100,20,110,20,20))
        command=await self.prepare_adjustment()
        self.assertEqual(command.operation()['target'],'manual-correction-500')
        proof=await self.proof(command,signed=True)
        saved=await self.execute_adjustment(command,proof)
        result=saved['correction']
        self.assertEqual(result['original_id'],500)
        self.assertNotEqual(result['reversal_id'],result['replacement_id'])
        self.assertEqual(datetime.fromisoformat(result['effective_at']),effective)
        with self.assertRaisesRegex(api.CommandError,'step_up_denied'):
            await self.execute_adjustment(command,proof)
        async with self.sessions() as db:
            original=await db.get(PortfolioTransaction,500)
            reversal=await db.get(PortfolioTransaction,result['reversal_id'])
            replacement=await db.get(PortfolioTransaction,result['replacement_id'])
            self.assertEqual((original.amount_usd,original.note),(20,'PRIVATE marketing ads invoice'))
            self.assertEqual((reversal.amount_usd,reversal.source,reversal.transaction_type,reversal.note),
                             (-20,'manual_expense','expense',original.note))
            self.assertEqual((replacement.amount_usd,replacement.source),(12,'manual_expense'))
            self.assertEqual(reversal.created_at,original.created_at)
            self.assertEqual(replacement.created_at,original.created_at)
            audit=await db.get(AdminPwaCommandAudit,saved['command_id'])
            self.assertGreater(api._utc(audit.created_at),effective)
            self.assertEqual(json.loads(audit.result_json)['replacement_id'],replacement.id)
            self.assertNotIn('PRIVATE',audit.result_json)
            provider=await db.get(PortfolioTransaction,502)
            self.assertEqual((provider.amount_usd,provider.source,provider.payment_id),(30,'subscription_profit',700))
            self.assertEqual((await db.get(Payment,700)).payment_status,'approved')
            historical=await money_metrics(db,**period)
            later=await money_metrics(db,since=effective+timedelta(days=1),now=datetime.now(timezone.utc))
            self.assertEqual((historical['manual_profit_usd'],historical['expense_usd'],historical['net_usd'],
                              historical['tagged_marketing_usd'],historical['tagged_cac_usd']),(100,12,118,12,12))
            self.assertEqual((later['expense_usd'],later['tagged_marketing_usd']),(0,0))
            self.assertIsNone(await portfolio_service.PortfolioService(db).get_manual_transaction(500))
            self.assertIsNone(await portfolio_service.PortfolioService(db).get_manual_transaction(reversal.id))
        original=(await self.history(transaction_id=500))['transaction']
        self.assertTrue(original['corrected'])
        self.assertFalse(original['can_correct'])
        records={row['id']:row for row in (await self.history(include_read_only=True))['items']}
        self.assertTrue(records[result['reversal_id']]['reversal'])
        self.assertFalse(records[502]['can_correct'])
        self.assertTrue(records[result['replacement_id']]['can_correct'])
        self.assertNotIn(502,{row['id'] for row in (await self.history())['items']})

    async def test_manual_remove_is_reversal_only_and_provider_stays_read_only(self):
        effective=await self.seed_adjustment()
        for target in (502,):
            for kind in ('correct','reverse'):
                with self.subTest(kind=kind),self.assertRaises(api.CommandError) as denied:
                    await self.prepare_adjustment(target,kind)
                self.assertEqual((denied.exception.status,str(denied.exception)),(409,'admin_pwa_portfolio_read_only'))
        command=await self.prepare_adjustment(kind='reverse')
        self.assertIsNone(command.expected_usd)
        saved=await self.execute_adjustment(command,await self.proof(command))
        self.assertIsNone(saved['correction']['replacement_id'])
        with self.assertRaisesRegex(api.CommandError,'portfolio_read_only'):
            await self.prepare_adjustment(kind='reverse')
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PortfolioTransaction)),4)
            self.assertEqual((await db.get(PortfolioTransaction,500)).amount_usd,20)
            self.assertEqual((await db.get(PortfolioTransaction,saved['correction']['reversal_id'])).amount_usd,-20)
            report=await money_metrics(db,since=effective-timedelta(days=1),now=effective+timedelta(days=1))
            self.assertEqual((report['expense_usd'],report['tagged_marketing_usd'],report['net_usd']),(0,0,130))

    async def test_prepared_correction_stales_after_legacy_edit_and_audit_failure_is_atomic(self):
        await self.seed_adjustment()
        first=await self.prepare_adjustment()
        first_proof=await self.proof(first)
        async with self.sessions() as db:
            legacy=portfolio_service.PortfolioService(db)
            await legacy.update_manual_transaction(transaction_id=500,transaction_type='expense',
                                                  amount=19,currency='USD',note='LEGACY changed')
            await db.commit()
        with self.assertRaisesRegex(api.CommandError,'confirmation_changed'):
            await self.execute_adjustment(first,first_proof)
        candidate=await self.prepare_adjustment()
        proof=await self.proof(candidate)
        with patch.object(api,'AdminPwaCommandAudit',side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaisesRegex(RuntimeError,'synthetic audit failure'):
                await self.execute_adjustment(candidate,proof)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PortfolioTransaction)),3)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)),0)
            self.assertEqual((await db.get(PortfolioTransaction,500)).amount_usd,19)
            self.assertEqual((await db.get(AdminPwaStepUp,proof)).status,'verified')
            self.assertEqual((await db.get(AdminPwaStepUp,first_proof)).status,'verified')

    async def test_correction_http_validation_never_accepts_providers_and_keeps_notes_private(self):
        await self.seed_adjustment()
        app=FastAPI()
        app.include_router(api.create_admin_pwa_portfolio_router(
            settings_obj=self.settings,session_factory=self.sessions))
        async with AsyncClient(transport=ASGITransport(app=app),base_url='https://hskai.app',
                headers={'origin':'https://hskai.app'},cookies={ADMIN_PWA_COOKIE_NAME:fixtures.COOKIE}) as client:
            path='/api/admin/v1/portfolio/'
            request={'kind':'reverse','transaction_id':500}
            for wrong in (request | {'replacement':{'transaction_type':'expense','amount_minor':1,'currency':'USD','note':'QA'}},
                          request | {'transaction_id':True},request | {'effective_at':'2026-01-01'},request | {'kind':'delete'}):
                self.assertEqual((await client.post(path+'prepare',json=wrong)).status_code,400)
            refused=await client.post(path+'prepare',json=request | {'transaction_id':502})
            self.assertEqual((refused.status_code,refused.json()['error']),(409,'admin_pwa_portfolio_read_only'))
            provided=await client.post(path+'prepare',json=request)
            self.assertEqual(provided.status_code,200,provided.text)
            self.assertNotIn('PRIVATE',str(provided.json()['operation']))
            self.assertIn('no-store',provided.headers['cache-control'])
            self.assertNotIn('payment_id',str((await client.post(path+'read',json={'transaction_id':502})).json()))

    async def test_real_signed_entry_reuses_conversion_without_payment_access_or_duplicate(self):
        command=await self.prepare();proof=await self.proof(command,signed=True)
        result=await self.execute(command,proof)
        self.assertEqual(result['transaction']['amount_minor'],1299)
        with self.assertRaises(api.CommandError):
            await self.execute(command,proof)
        async with self.sessions() as db:
            row=await db.get(PortfolioTransaction,result['transaction']['id'])
            self.assertEqual(row.original_amount,12.99);self.assertEqual(row.original_currency,'TJS')
            self.assertEqual(format(row.amount_usd,'.17g'),command.expected_usd)
            self.assertEqual(row.source,'manual_expense');self.assertIsNone(row.payment_id)
            self.assertEqual((await db.get(Payment,self.payment_id)).payment_status,'pending')
            self.assertEqual((await db.get(User,1)).status,'free')
            audit=await db.get(AdminPwaCommandAudit,result['command_id'])
            self.assertNotIn('PRIVATE',audit.result_json);self.assertEqual(audit.action,'portfolio.add')
            self.assertEqual(await db.scalar(select(func.count()).select_from(PortfolioTransaction)),1)

    async def test_conversion_change_and_payload_tamper_reject_without_consuming_proof(self):
        command=await self.prepare();proof=await self.proof(command)
        changed=command.model_copy(update={'amount_minor':1300})
        with self.assertRaises(api.CommandError) as tampered:
            await self.execute(changed,proof)
        self.assertEqual(tampered.exception.status,403)
        with patch.object(portfolio_service,'USD_TO_SOMONI',portfolio_service.USD_TO_SOMONI+1):
            with self.assertRaises(api.CommandError) as stale:
                await self.execute(command,proof)
        self.assertEqual(stale.exception.status,409)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PortfolioTransaction)),0)
            self.assertEqual((await db.get(AdminPwaStepUp,proof)).status,'verified')

    async def test_audit_failure_rolls_back_entry_and_proof(self):
        command=await self.prepare(currency='USD');proof=await self.proof(command)
        with patch.object(api,'AdminPwaCommandAudit',side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaises(RuntimeError):
                await self.execute(command,proof)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PortfolioTransaction)),0)
            self.assertEqual((await db.get(AdminPwaStepUp,proof)).status,'verified')

    async def test_manual_keysets_never_sync_or_query_payments_and_do_not_return_admin_identifiers(self):
        async with self.sessions() as db:
            db.add_all([PortfolioTransaction(transaction_type='profit',source='manual_profit',amount_usd=1,
                original_amount=1,original_currency='USD',note='QA') for _ in range(35)])
            await db.commit()
        statements=[]
        def record(conn,cursor,statement,parameters,context,many):statements.append(statement.lower())
        event.listen(self.engine.sync_engine,'before_cursor_execute',record)
        try:
            async with self.sessions() as db:
                first=await api.read_portfolio(db,session_cookie=fixtures.COOKIE,
                    request=api.PortfolioRead(),settings_obj=self.settings)
            async with self.sessions() as db:
                second=await api.read_portfolio(db,session_cookie=fixtures.COOKIE,
                    request=api.PortfolioRead(before_id=first['next_before_id']),settings_obj=self.settings)
        finally:event.remove(self.engine.sync_engine,'before_cursor_execute',record)
        self.assertEqual((len(first['items']),len(second['items'])),(30,5))
        self.assertFalse(any('from payments' in q or q.lstrip().startswith(('update ','insert ','delete ')) for q in statements))
        self.assertNotIn('admin_telegram_id',str(first));self.assertNotIn('user_telegram_id',str(first))
        self.assertFalse({r['id'] for r in first['items']} & {r['id'] for r in second['items']})

    async def test_strict_money_auth_and_origin(self):
        base={'transaction_type':'profit','amount_minor':100,'currency':'USD','note':'QA'}
        for changed in ({'amount_minor':True},{'amount_minor':1.5},{'amount_minor':'100'},
                        {'amount_minor':0},{'amount_minor':100_000_001},{'currency':'BTC'},
                        {'note':'x'},{'note':'\ud800'},{'target_user_id':1}):
            with self.assertRaises(ValidationError):api.PreparePortfolio.model_validate(base|changed)
        app=FastAPI();app.include_router(api.create_admin_pwa_portfolio_router(
            settings_obj=self.settings,session_factory=self.sessions))
        async with AsyncClient(transport=ASGITransport(app=app),base_url='https://hskai.app',
                headers={'origin':'https://hskai.app'},cookies={ADMIN_PWA_COOKIE_NAME:fixtures.COOKIE}) as client:
            self.assertEqual((await client.post('/api/admin/v1/portfolio/read',json={'all':True})).status_code,400)
            self.assertEqual((await client.post('/api/admin/v1/portfolio/prepare',json=base,
                headers={'origin':'https://evil.invalid'})).status_code,403)
            self.settings.admin_id_list=[]
            self.assertEqual((await client.post('/api/admin/v1/portfolio/read',json={})).status_code,401)
            self.settings.ADMIN_PWA_ENABLED=False
            self.assertEqual((await client.post('/api/admin/v1/portfolio/read',json={})).status_code,404)

    async def test_legacy_editor_protects_signed_rows_and_keeps_plain_entries_editable(self):
        async with self.sessions() as db:
            db.add_all([
                PortfolioTransaction(id=ident, transaction_type="expense", source="manual_expense",
                                     amount_usd=amount, original_amount=amount, original_currency="USD",
                                     note="synthetic expense", payment_id=payment_id)
                for ident, amount, payment_id in [(501, 20, None), (502, -20, None), (503, 12, None),
                                                   (5030, 5, None), (505, 10, self.payment_id),
                                                   (506, 11, None), (507, 11, None)]
            ])
            db.add(AdminPwaCommandAudit(
                id=str(uuid4()), step_up_id=str(uuid4()), actor_user_id=1, action="portfolio.add",
                target="manual-correction-501", payload_hash="a" * 64,
                result_json=json.dumps({"kind": "correct", "original_id": 501, "reversal_id": 502,
                    "replacement_id": 503, "effective_at": "2026-11-28T15:30:00+00:00",
                    "before_hash": "b" * 64, "reversal_hash": "c" * 64, "replacement_hash": "d" * 64},
                    sort_keys=True),
            ))
            # Protect even a reversal whose sign an unguarded writer previously changed.
            db.add(AdminPwaCommandAudit(
                id=str(uuid4()), step_up_id=str(uuid4()), actor_user_id=1, action="portfolio.add",
                target="manual-correction-506", payload_hash="f" * 64,
                result_json=json.dumps({"kind": "reverse", "original_id": 506, "reversal_id": 507,
                    "replacement_id": None, "effective_at": "2026-11-28T15:30:00+00:00",
                    "before_hash": "b" * 64, "reversal_hash": "c" * 64, "replacement_hash": None},
                    sort_keys=True),
            ))
            # Unrelated audit text is not a correction record and must not be parsed.
            db.add(AdminPwaCommandAudit(
                id=str(uuid4()), step_up_id=str(uuid4()), actor_user_id=1, action="portfolio.add",
                target="manual", payload_hash="e" * 64, result_json="not JSON",
            ))
            await db.commit()

        amount = dict(transaction_type="expense", amount=9, currency="USD", note="legacy edit")
        async with self.sessions() as db:
            ledger = portfolio_service.PortfolioService(db)
            for ident in (501, 502, 503, 505, 506, 507):
                with self.subTest(ident=ident):
                    self.assertIsNone(await ledger.get_legacy_editable_transaction(ident))
                    self.assertIsNone(await ledger.update_manual_transaction(transaction_id=ident, **amount))
            self.assertIsNotNone(await ledger.get_manual_transaction(503))
            self.assertEqual((await ledger.update_manual_transaction(transaction_id=5030, **amount)).amount_usd, 9)
            await db.commit()
        async with self.sessions() as db:
            for ident, expected in [(501, 20), (502, -20), (503, 12), (5030, 9), (505, 10), (506, 11), (507, 11)]:
                self.assertEqual((await db.get(PortfolioTransaction, ident)).amount_usd, expected)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 3)

    async def test_denied_telegram_edit_ends_transaction_before_reply(self):
        from app.bot.handlers import admin

        async with self.sessions() as db:
            db.add(PortfolioTransaction(id=501, transaction_type="expense", source="manual_expense",
                                         amount_usd=-20, original_amount=-20, original_currency="USD"))
            await db.commit()

        state = AsyncMock()
        state.get_data.return_value = {
            "portfolio_edit_transaction_id": 501, "portfolio_transaction_type": "expense",
            "portfolio_amount": 9, "portfolio_currency": "USD",
        }
        message = SimpleNamespace(from_user=SimpleNamespace(id=9001), text="synthetic edit note")
        async with self.sessions() as db:
            async def reply(**kwargs):
                self.assertFalse(db.in_transaction())

            with patch.object(admin, "_is_admin", return_value=True), \
                 patch.object(admin, "delete_message_safely", new_callable=AsyncMock), \
                 patch.object(admin, "_send_or_edit_portfolio_prompt", side_effect=reply) as prompt:
                await admin.admin_portfolio_reason_handler(message, state, db)
            prompt.assert_awaited_once()
            state.clear.assert_awaited_once()
            self.assertEqual((await db.get(PortfolioTransaction, 501)).amount_usd, -20)

    async def test_invalid_correction_audit_never_allows_legacy_update(self):
        async with self.sessions() as db:
            db.add(PortfolioTransaction(id=501, transaction_type="expense", source="manual_expense",
                                         amount_usd=12, original_amount=12, original_currency="USD", note="before"))
            db.add(AdminPwaCommandAudit(
                id=str(uuid4()), step_up_id=str(uuid4()), actor_user_id=1, action="portfolio.add",
                target="manual-correction-500", payload_hash="a" * 64, result_json="not JSON",
            ))
            await db.commit()
        async with self.sessions() as db:
            with self.assertRaises(DBAPIError):
                await portfolio_service.PortfolioService(db).update_manual_transaction(
                    transaction_id=501, transaction_type="expense", amount=9, currency="USD", note="legacy edit")
            await db.rollback()
            self.assertEqual((await db.get(PortfolioTransaction, 501)).amount_usd, 12)

    async def test_legacy_subcent_values_are_not_displayed_as_zero(self):
        async with self.sessions() as db:
            db.add(PortfolioTransaction(transaction_type='expense',source='manual_expense',amount_usd=0.000000001,
                original_amount=0.001,original_currency='USD',note='Legacy precision'))
            await db.commit()
        async with self.sessions() as db:
            result=await api.read_portfolio(db,session_cookie=fixtures.COOKIE,
                request=api.PortfolioRead(),settings_obj=self.settings)
        self.assertEqual(result['items'][0]['amount'],'0.001')
        self.assertGreater(float(result['items'][0]['amount_usd']),0)


@unittest.skipUnless(os.environ.get('ADMIN_PWA_TEST_DATABASE_URL'),'requires disposable PostgreSQL')
class PortfolioPostgresTests(fixtures.PaymentFixtures,unittest.IsolatedAsyncioTestCase):
    asyncSetUp=pg.AdminPwaSettingsPostgresTests.asyncSetUp
    asyncTearDown=pg.AdminPwaSettingsPostgresTests.asyncTearDown
    prepare=PortfolioTests.prepare
    proof=PortfolioTests.proof
    execute=PortfolioTests.execute

    seed_adjustment=PortfolioTests.seed_adjustment
    prepare_adjustment=PortfolioTests.prepare_adjustment
    execute_adjustment=PortfolioTests.execute_adjustment

    async def test_two_independent_verified_sessions_cannot_correct_one_row_twice(self):
        effective=datetime(2026,11,28,23,30,tzinfo=timezone(timedelta(hours=8)))
        await self.seed_adjustment(stored_at=effective)
        command=await self.prepare_adjustment()
        first=await self.proof(command)
        now=datetime.now(timezone.utc)
        second_cookie='V'*64
        sid,step_id,credential=str(uuid4()),str(uuid4()),b'synthetic-ledger-second-key'
        self.settings.admin_id_list.append(9002)
        operation=command.operation()
        async with self.sessions() as db:
            db.add(User(id=202,telegram_id=9002,status='active'))
            await db.flush()
            db.add(AdminPwaCredential(id=str(uuid4()),user_id=202,credential_id=credential,
                public_key=b'fixture-key',user_handle=b'synthetic-ledger-handle',device_type='single_device',
                sign_count=0,backed_up=False,created_at=now))
            db.add(AdminPwaSession(id=sid,user_id=202,auth_method='webauthn',
                token_hash=hashlib.sha256(second_cookie.encode()).hexdigest(),
                created_at=now,expires_at=now+timedelta(minutes=2)))
            await db.flush()
            db.add(AdminPwaStepUp(id=step_id,session_id=sid,user_id=202,action=operation['action'],
                target=operation['target'],payload_hash=operation_digest(**operation),challenge=b'F'*32,
                status='verified',credential_id=credential,created_at=now,
                verified_at=now,expires_at=now+timedelta(seconds=45)))
            await db.commit()
        holding,waiting,release=asyncio.Event(),asyncio.Event(),asyncio.Event()
        original=api._ledger_row
        async def observe(db,transaction_id,*,lock=False):
            if lock and asyncio.current_task().get_name()=='second-correction':
                waiting.set()
            snapshot=await original(db,transaction_id,lock=lock)
            if lock and asyncio.current_task().get_name()=='first-correction':
                holding.set()
                await asyncio.wait_for(release.wait(),5)
            return snapshot
        pending=[]
        try:
            with patch.object(api,'_ledger_row',observe):
                pending.append(asyncio.create_task(self.execute_adjustment(command,first),name='first-correction'))
                await asyncio.wait_for(holding.wait(),5)
                pending.append(asyncio.create_task(self.execute_adjustment(
                    command,step_id,cookie=second_cookie),name='second-correction'))
                await asyncio.wait_for(waiting.wait(),5)
                self.assertFalse(pending[1].done())
                release.set()
                first_result,second=await asyncio.wait_for(asyncio.gather(*pending,return_exceptions=True),5)
            self.assertIsInstance(first_result,dict)
            self.assertIsInstance(second,api.CommandError)
            self.assertEqual((second.status,str(second)),(409,'admin_pwa_portfolio_read_only'))
            self.assertEqual(datetime.fromisoformat(first_result['correction']['effective_at']),effective.astimezone(timezone.utc))
            async with self.sessions() as db:
                self.assertEqual(await db.scalar(select(func.count()).select_from(PortfolioTransaction)),5)
                self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)),1)
                self.assertEqual((await db.get(AdminPwaStepUp,step_id)).status,'verified')
        finally:
            release.set()
            for task in pending:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*pending,return_exceptions=True)

    test_legacy_editor_protects_signed_rows_and_keeps_plain_entries_editable = (
        PortfolioTests.test_legacy_editor_protects_signed_rows_and_keeps_plain_entries_editable
    )
    test_invalid_correction_audit_never_allows_legacy_update = (
        PortfolioTests.test_invalid_correction_audit_never_allows_legacy_update
    )

    async def test_two_workers_cannot_append_twice_with_one_proof(self):
        command=await self.prepare();proof=await self.proof(command)
        results=await asyncio.gather(self.execute(command,proof),self.execute(command,proof),return_exceptions=True)
        self.assertEqual(sum(isinstance(r,dict) for r in results),1)
        denied=next(r for r in results if isinstance(r,api.CommandError));self.assertEqual(denied.status,403)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PortfolioTransaction)),1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)),1)
