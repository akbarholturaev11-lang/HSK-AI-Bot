"""Partner state decisions preserve shared credit and account invariants."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import os
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import event, func, select

from app.admin_api import pwa_partners as api
from app.admin_api.pwa_outbound import dispatch_message_batch
from app.admin_api.pwa_outbound import dispatch_message_batch
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_outbound import AdminPwaOutboundJob, AdminPwaOutboundRecipient
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.partner import Partner, PartnerCredit, PartnerPayout
from app.db.models.bot_setting import BotSetting
from app.db.models.payment import Payment
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.bot.utils.i18n import t
from app.services.partner_service import PARTNER_SIGNUP_BONUS_USD_KEY, PARTNER_USD_CNY_RATE_KEY, PartnerService
from tests import test_admin_pwa_payment_review as fixtures
from tests import test_admin_pwa_settings as proofs
from tests import test_admin_pwa_settings_postgres as pg


_SETTING_DEFAULTS = {
    'commission_mode': 'percent', 'commission_percent': '20.00', 'commission_fixed_usd': '1.00',
    'signup_bonus_usd': '1.00', 'min_payout_usd': '5.00', 'usd_tjs_rate': '10.9000', 'usd_cny_rate': '6.8000',
}


class PartnerTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = fixtures.AdminPwaPaymentReviewTests.asyncTearDown

    async def seed_partner(self, **overrides):
        values = dict(user_telegram_id=7001, status='pending', promotion_channel='PRIVATE promotion',
                      audience_size='1000', contact_username='PRIVATE contact') | overrides
        async with self.sessions() as db:
            row = Partner(**values); db.add(row); await db.flush(); result = row.id; await db.commit()
        return result

    async def prepare(self, partner_id, operation='approve'):
        async with self.sessions() as db:
            result = await api.prepare_partner(db, session_cookie=fixtures.COOKIE,
                request=api.PreparePartner(partner_id=partner_id, operation=operation), settings_obj=self.settings)
        return api.PartnerCommand.model_validate(result['operation']['payload'])

    async def proof(self, command, *, signed=False):
        return await proofs.AdminPwaSettingsTests.proof(self,
            SimpleNamespace(operation=command.operation_payload), signed=signed)

    async def execute(self, command, proof):
        async with self.sessions() as db:
            return await api.execute_partner(db, session_cookie=fixtures.COOKIE,
                request=api.ExecutePartner(**command.model_dump(), step_up_id=proof), settings_obj=self.settings)

    @staticmethod
    def settings_body(**values):
        return {'kind': 'settings', 'settings': _SETTING_DEFAULTS | values}

    async def prepare_settings(self, **values):
        async with self.sessions() as db:
            result = await api.prepare_partner(db, session_cookie=fixtures.COOKIE,
                request=api.PreparePartnerSettings.model_validate(self.settings_body(**values)), settings_obj=self.settings)
        return api.PartnerSettingsCommand.model_validate(result['operation']['payload'])

    async def execute_settings(self, command, proof):
        async with self.sessions() as db:
            return await api.execute_partner(db, session_cookie=fixtures.COOKIE,
                request=api.ExecutePartnerSettings(**command.model_dump(), step_up_id=proof), settings_obj=self.settings)

    async def post_settings(self, endpoint, body, *, cookie=fixtures.COOKIE):
        app = FastAPI()
        app.include_router(api.create_admin_pwa_partners_router(settings_obj=self.settings, session_factory=self.sessions))
        async with AsyncClient(transport=ASGITransport(app=app), base_url='https://hskai.app',
                headers={'origin':'https://hskai.app'},
                cookies={ADMIN_PWA_COOKIE_NAME: cookie} if cookie else {}) as client:
            return await client.post('/api/admin/v1/partners/'+endpoint, json=body)

    async def test_partner_settings_seven_values_with_real_signature_preserve_existing_credits_and_payout(self):
        partner = await self.seed_partner(status='active')
        async with self.sessions() as db:
            db.add_all([PartnerCredit(id=101, partner_id=partner, credit_type='signup_bonus',
                                      amount_usd=Decimal('1.25'), is_locked=True),
                        PartnerCredit(id=102, partner_id=partner, credit_type='paid_referral_commission',
                                      amount_usd=Decimal('4.00'), is_locked=False)])
            db.add(PartnerPayout(id=111, partner_id=partner, amount_usd=Decimal('5.00'),
                exchange_rate=Decimal('10.90'), local_amount=Decimal('54.50'), local_currency='TJS',
                status='pending', payment_method='bank', account_details='synthetic existing payout'))
            await db.commit()
        self.assertEqual((await self.post_settings('read', {'kind':'settings'}, cookie=None)).status_code, 401)
        ordinary = await self.post_settings('read', {})
        self.assertNotIn('settings', ordinary.json())
        original = await self.post_settings('read', {'kind':'settings'})
        self.assertEqual(original.status_code, 200, original.text)
        self.assertIn('no-store', original.headers['cache-control'])
        current = original.json()
        self.assertEqual(current['settings'], _SETTING_DEFAULTS)
        values = {'commission_mode':'fixed','commission_percent':'0','commission_fixed_usd':'1.35',
                  'signup_bonus_usd':'0','min_payout_usd':'5.01','usd_tjs_rate':'10.9012','usd_cny_rate':'7.0125'}
        after = await self.post_settings('prepare', self.settings_body(**values))
        self.assertEqual(after.status_code, 200, after.text)
        prepared = after.json()
        self.assertEqual(prepared['current'], _SETTING_DEFAULTS | {'revision_hash':current['revision_hash']})
        candidate = api.PartnerSettingsCommand.model_validate(prepared['operation']['payload'])
        self.assertEqual(prepared['operation'], candidate.operation_payload())
        self.assertEqual(prepared['operation']['target'], 'settings')
        self.assertEqual(prepared['proposed'], values | {'commission_percent':'0.00','signup_bonus_usd':'0.00'})
        proof = await self.proof(candidate, signed=True)
        tampered = candidate.model_dump()
        tampered['settings']['commission_fixed_usd'] = '19.00'
        self.assertEqual((await self.post_settings('save', tampered | {'step_up_id':proof})).status_code, 403)
        saved = await self.post_settings('save', candidate.model_dump() | {'step_up_id':proof})
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()['settings'], prepared['proposed'])
        self.assertNotEqual(saved.json()['revision_hash'], current['revision_hash'])
        self.assertEqual((await self.post_settings('read', {'kind':'settings'})).json(),
                         {'ok':True,'settings':saved.json()['settings'],'revision_hash':saved.json()['revision_hash']})
        self.assertEqual((await self.post_settings('save', candidate.model_dump() | {'step_up_id':proof})).status_code, 403)
        async with self.sessions() as db:
            self.assertEqual((await db.get(Partner, partner)).status, 'active')
            for credit_id, amount, locked in ((101, '1.25', True), (102, '4.00', False)):
                credit = await db.get(PartnerCredit, credit_id)
                self.assertEqual((credit.amount_usd, credit.is_locked), (Decimal(amount), locked))
            payout=await db.get(PartnerPayout,111)
            self.assertEqual((payout.amount_usd,payout.exchange_rate,payout.local_amount,payout.status),
                             (Decimal('5.00'),Decimal('10.9000'),Decimal('54.50'),'pending'))
            audit = (await db.scalars(select(AdminPwaCommandAudit))).one()
            self.assertEqual(audit.target, 'settings')
            self.assertEqual(json.loads(audit.result_json)['changed_fields'], list(values))
            self.assertNotIn('19.00', audit.result_json)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaOutboundJob)), 0)

    async def test_partner_settings_legacy_setter_invalidates_all_seven_field_snapshot(self):
        pending=await self.prepare_settings(commission_fixed_usd='2.01')
        proof=await self.proof(pending)
        async with self.sessions() as legacy:
            await PartnerService(legacy).set_usd_cny_rate(Decimal('6.9999'))
            await legacy.commit()
        response=await self.post_settings('save', pending.model_dump() | {'step_up_id':proof})
        self.assertEqual(response.status_code,409,response.text)
        self.assertEqual(response.json()['error'],'confirmation_changed')
        async with self.sessions() as db:
            rows=(await db.scalars(select(BotSetting).where(BotSetting.key.in_(api._SETTING_KEYS)))).all()
            self.assertEqual([(r.key,r.value) for r in rows], [(PARTNER_USD_CNY_RATE_KEY,'6.9999')])
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)),0)
            self.assertEqual((await db.get(AdminPwaStepUp,proof)).status,'verified')
        retry=await self.prepare_settings(commission_fixed_usd='2.01',usd_cny_rate='6.9999')
        saved=await self.execute_settings(retry,await self.proof(retry))
        self.assertEqual(saved['settings']['usd_cny_rate'],'6.9999')
        async with self.sessions() as db:
            rows=(await db.scalars(select(BotSetting).where(BotSetting.key.in_(api._SETTING_KEYS)))).all()
            self.assertEqual(len(rows),2)  # Unchanged missing settings stay missing, not rewritten.

    async def test_partner_settings_invalid_precision_positive_minimum_and_money_bound(self):
        invalid=(
            {'commission_mode':'earn-all'}, {'commission_percent':'100.01'}, {'commission_percent':'0.001'},
            {'commission_percent':'-1'}, {'commission_fixed_usd':'100000.01'}, {'commission_fixed_usd':2},
            {'signup_bonus_usd':'NaN'}, {'signup_bonus_usd':False}, {'min_payout_usd':'0.00'},
            {'usd_tjs_rate':'0.0000'}, {'usd_cny_rate':'1.23456'}, {'usd_cny_rate':'1e-3'}, {'usd_cny_rate':'100000.0001'},
        )
        for change in invalid:
            with self.subTest(change=change):
                response=await self.post_settings('prepare', self.settings_body(**change))
                self.assertEqual(response.status_code,400,response.text)
        for body in ({'kind':'settings','status':'pending'}, {'kind':'settings','partner_id':1},
                     {'kind':'settings','before_id':2}):
            self.assertEqual((await self.post_settings('read', body)).status_code,400)
        for body in (self.settings_body(commission_percent='100')|{'partner_id':1},
                     self.settings_body()|{'operation':'approve'}):
            self.assertEqual((await self.post_settings('prepare',body)).status_code,400)
        self.assertEqual((await self.post_settings('prepare',self.settings_body())).status_code,409)
        upper=await self.post_settings('prepare',self.settings_body(commission_percent='100',
            commission_fixed_usd='0.00',signup_bonus_usd='100000.00',min_payout_usd='0.01',
            usd_tjs_rate='0.0001',usd_cny_rate='100000.0000'))
        self.assertEqual(upper.status_code,200,upper.text)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(BotSetting).where(
                BotSetting.key.in_(api._SETTING_KEYS))),0)

    async def test_partner_settings_audit_failure_rolls_back_both_writes_and_proof(self):
        command=await self.prepare_settings(commission_fixed_usd='2.01',signup_bonus_usd='3.03')
        proof=await self.proof(command)
        with patch.object(api,'AdminPwaCommandAudit',side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaises(RuntimeError):
                await self.execute_settings(command,proof)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(BotSetting).where(
                BotSetting.key.in_(api._SETTING_KEYS))),0)
            self.assertEqual((await db.get(AdminPwaStepUp,proof)).status,'verified')

    async def test_approve_real_signature_bonus_once_block_unblock_and_no_account_payment_change(self):
        partner = await self.seed_partner()
        async with self.sessions() as db:
            await BotSettingRepository(db).set(PARTNER_SIGNUP_BONUS_USD_KEY, '2.50'); await db.commit()
        command = await self.prepare(partner); proof = await self.proof(command, signed=True)
        result = await self.execute(command, proof)
        with self.assertRaises(api.CommandError): await self.execute(command, proof)
        self.assertEqual(result['partner']['status'], 'active')
        for operation in ('block', 'unblock'):
            command = await self.prepare(partner, operation)
            await self.execute(command, await self.proof(command))
        with self.assertRaises(api.CommandError): await self.prepare(partner, 'approve')
        async with self.sessions() as db:
            credits = (await db.scalars(select(PartnerCredit))).all()
            self.assertEqual(len(credits), 1); self.assertEqual(credits[0].amount_usd, Decimal('2.50'))
            self.assertTrue(credits[0].is_locked)
            self.assertEqual((await db.get(User, 1)).status, 'free')
            self.assertEqual((await db.get(Payment, self.payment_id)).payment_status, 'pending')
            audits = (await db.scalars(select(AdminPwaCommandAudit))).all()
            self.assertEqual(len(audits), 3)
            self.assertNotIn('PRIVATE', str([r.result_json for r in audits]))

    async def test_bonus_change_or_decision_tamper_cannot_execute_old_confirmation(self):
        partner = await self.seed_partner(); command = await self.prepare(partner); proof = await self.proof(command)
        with self.assertRaises(api.CommandError) as denied:
            await self.execute(command.model_copy(update={'operation': 'reject'}), proof)
        self.assertEqual(denied.exception.status, 403)
        async with self.sessions() as db:
            await BotSettingRepository(db).set(PARTNER_SIGNUP_BONUS_USD_KEY, '3.00'); await db.commit()
        with self.assertRaises(api.CommandError) as stale: await self.execute(command, proof)
        self.assertEqual(stale.exception.status, 409)
        async with self.sessions() as db:
            self.assertEqual((await db.get(Partner, partner)).status, 'pending')
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, 'verified')

    async def test_reject_and_atomic_audit_failure(self):
        partner = await self.seed_partner(); command = await self.prepare(partner, 'reject'); proof = await self.proof(command)
        with patch.object(api, 'AdminPwaCommandAudit', side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaises(RuntimeError): await self.execute(command, proof)
        async with self.sessions() as db:
            self.assertEqual((await db.get(Partner, partner)).status, 'pending')
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, 'verified')
        self.assertEqual((await self.execute(command, proof))['partner']['status'], 'rejected')
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PartnerCredit)), 0)

    async def test_approval_and_rejection_commit_exact_localized_notice_jobs(self):
        approved = await self.seed_partner(user_telegram_id=7001)
        rejected = await self.seed_partner(user_telegram_id=7002)
        async with self.sessions() as db:
            db.add_all([User(id=3, telegram_id=7001, status='free', language='uz'),
                        User(id=4, telegram_id=7002, status='free', language='ru')])
            await db.commit()

        for partner_id, operation, target_user_id, key, language in (
                (approved, 'approve', 3, 'partner_approved_notification', 'uz'),
                (rejected, 'reject', 4, 'partner_rejected_notification', 'ru')):
            command = await self.prepare(partner_id, operation)
            self.assertEqual(command.notice_user_id, target_user_id)
            self.assertEqual(len(command.notice_hash), 64)
            proof = await self.proof(command, signed=operation == 'approve')
            saved = await self.execute(command, proof)
            self.assertEqual(saved['job_id'], saved['command_id'])
            self.assertTrue(saved['notice_queued'])
            async with self.sessions() as db:
                job = await db.get(AdminPwaOutboundJob, saved['job_id'])
                recipient = await db.get(AdminPwaOutboundRecipient, (saved['job_id'], target_user_id))
                audit = await db.get(AdminPwaCommandAudit, saved['command_id'])
                body = json.loads(job.body_json)
                self.assertEqual((job.kind, job.status, job.target_user_id), ('direct', 'ready', target_user_id))
                self.assertEqual((recipient.language, recipient.status), (language, 'pending'))
                self.assertEqual(body['texts'][language], t(key, language))
                self.assertEqual(json.loads(audit.result_json)['notice_queued'], True)
                self.assertNotIn('PRIVATE', audit.result_json)
                self.assertNotIn('PRIVATE', job.body_json)
            attempts = []
            async def emit(message):
                attempts.append(message)
            self.assertTrue(await dispatch_message_batch(job_id=saved['job_id'], session_factory=self.sessions,
                settings_obj=self.settings, emit=emit))
            self.assertEqual(len(attempts), 1)
            self.assertEqual((attempts[0].user_id, attempts[0].text), (target_user_id, t(key, language)))

    async def test_notice_revision_change_cannot_decide_application_or_create_job(self):
        partner = await self.seed_partner(user_telegram_id=7001)
        async with self.sessions() as db:
            db.add(User(id=3, telegram_id=7001, status='free', language='uz')); await db.commit()
        command = await self.prepare(partner, 'approve'); proof = await self.proof(command)
        async with self.sessions() as db:
            (await db.get(User, 3)).language = 'ru'; await db.commit()
        with self.assertRaises(api.CommandError) as stale:
            await self.execute(command, proof)
        self.assertEqual(stale.exception.status, 409)
        async with self.sessions() as db:
            self.assertEqual((await db.get(Partner, partner)).status, 'pending')
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, 'verified')
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaOutboundJob)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 0)

    async def test_notice_queue_failure_rolls_back_decision_proof_and_audit(self):
        partner = await self.seed_partner(user_telegram_id=7001)
        async with self.sessions() as db:
            db.add(User(id=3, telegram_id=7001, status='free', language='tj')); await db.commit()
        command = await self.prepare(partner, 'approve'); proof = await self.proof(command)
        with patch('app.admin_api.pwa_outbound.enqueue_reviewed_message', side_effect=RuntimeError('synthetic queue failure')):
            with self.assertRaisesRegex(RuntimeError, 'synthetic queue failure'):
                await self.execute(command, proof)
        async with self.sessions() as db:
            self.assertEqual((await db.get(Partner, partner)).status, 'pending')
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, 'verified')
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaOutboundJob)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 0)

    async def test_missing_canonical_recipient_does_not_invent_a_delivery(self):
        partner = await self.seed_partner(user_telegram_id=7001)
        command = await self.prepare(partner, 'reject')
        self.assertIsNone(command.notice_user_id)
        saved = await self.execute(command, await self.proof(command))
        self.assertFalse(saved['notice_queued'])
        self.assertIsNone(saved['job_id'])
        async with self.sessions() as db:
            self.assertEqual((await db.get(Partner, partner)).status, 'rejected')
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaOutboundJob)), 0)

    async def test_router_schedules_notice_drainer_only_after_job_commit(self):
        partner = await self.seed_partner(user_telegram_id=7001)
        async with self.sessions() as db:
            db.add(User(id=3, telegram_id=7001, status='free', language='tj')); await db.commit()
        command = await self.prepare(partner, 'approve'); proof = await self.proof(command)
        async def observe_committed(job_id):
            async with self.sessions() as db:
                self.assertIsNotNone(await db.get(AdminPwaOutboundJob, job_id))
        drainer = AsyncMock(side_effect=observe_committed)
        app = FastAPI(); app.include_router(api.create_admin_pwa_partners_router(
            settings_obj=self.settings, session_factory=self.sessions, drainer=drainer))
        async with AsyncClient(transport=ASGITransport(app=app), base_url='https://hskai.app',
                headers={'origin':'https://hskai.app'}, cookies={ADMIN_PWA_COOKIE_NAME:fixtures.COOKIE}) as client:
            response = await client.post('/api/admin/v1/partners/save', json={
                **command.model_dump(), 'step_up_id': proof})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertTrue(result['notice_queued'])
        drainer.assert_awaited_once_with(result['job_id'])

    async def test_page_and_detail_reads_are_bounded_read_only_and_omit_transport_ids(self):
        for i in range(35): await self.seed_partner(user_telegram_id=7100+i)
        statements = []
        def collect(conn, cursor, statement, params, context, many): statements.append(statement.lower())
        event.listen(self.engine.sync_engine, 'before_cursor_execute', collect)
        try:
            async with self.sessions() as db:
                first = await api.read_partners(db, session_cookie=fixtures.COOKIE,
                    request=api.PartnerRead(), settings_obj=self.settings)
            async with self.sessions() as db:
                second = await api.read_partners(db, session_cookie=fixtures.COOKIE,
                    request=api.PartnerRead(before_id=first['next_before_id']), settings_obj=self.settings)
        finally: event.remove(self.engine.sync_engine, 'before_cursor_execute', collect)
        self.assertEqual((len(first['items']), len(second['items'])), (30, 5))
        self.assertNotIn('user_telegram_id', str(first))
        self.assertFalse(any(q.lstrip().startswith(('update ', 'insert ', 'delete ')) for q in statements))
        self.assertFalse(any('promotion_channel' in q or 'partner_credits' in q for q in statements))

    async def test_transport_strict_schema_origin_authority_and_flags(self):
        for request in ({'partner_id':True,'operation':'approve'}, {'partner_id':1,'operation':'pay'},
                        {'partner_id':1,'operation':'approve','bonus':100}):
            with self.assertRaises(ValidationError): api.PreparePartner(**request)
        app = FastAPI(); app.include_router(api.create_admin_pwa_partners_router(
            settings_obj=self.settings, session_factory=self.sessions))
        async with AsyncClient(transport=ASGITransport(app=app), base_url='https://hskai.app',
                headers={'origin':'https://hskai.app'}, cookies={ADMIN_PWA_COOKIE_NAME:fixtures.COOKIE}) as client:
            self.assertEqual((await client.post('/api/admin/v1/partners/read', json={'all':True})).status_code, 400)
            self.assertEqual((await client.post('/api/admin/v1/partners/read', json={},
                headers={'origin':'https://evil.invalid'})).status_code, 403)
            self.settings.admin_id_list=[]
            self.assertEqual((await client.post('/api/admin/v1/partners/read', json={})).status_code, 401)
            self.settings.ADMIN_PWA_ENABLED=False
            self.assertEqual((await client.post('/api/admin/v1/partners/read', json={})).status_code, 404)


@unittest.skipUnless(os.environ.get('ADMIN_PWA_TEST_DATABASE_URL'), 'requires disposable PostgreSQL')
class PartnerPostgresTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = pg.AdminPwaSettingsPostgresTests.asyncSetUp
    asyncTearDown = pg.AdminPwaSettingsPostgresTests.asyncTearDown
    seed_partner = PartnerTests.seed_partner
    prepare = PartnerTests.prepare
    proof = PartnerTests.proof
    execute = PartnerTests.execute
    settings_body = staticmethod(PartnerTests.settings_body)
    prepare_settings = PartnerTests.prepare_settings
    execute_settings = PartnerTests.execute_settings

    async def test_settings_locks_every_key_in_order_including_an_absent_legacy_rate(self):
        command=await self.prepare_settings(commission_fixed_usd='4.25')
        proof=await self.proof(command)
        waiting,keys,task=asyncio.Event(),[],None
        original=BotSettingRepository.lock_key

        async def observe(repo,key,**options):
            if asyncio.current_task().get_name()=='partner-settings-command':
                keys.append(key)
                if key==PARTNER_USD_CNY_RATE_KEY:
                    waiting.set()
            return await original(repo,key,**options)

        try:
            with patch.object(BotSettingRepository,'lock_key',observe):
                async with self.sessions() as legacy:
                    async with legacy.begin():
                        await PartnerService(legacy).set_usd_cny_rate(Decimal('7.0001'))
                        task=asyncio.create_task(self.execute_settings(command,proof),name='partner-settings-command')
                        await asyncio.wait_for(waiting.wait(),5)
                        self.assertFalse(task.done())
                with self.assertRaises(api.CommandError) as stale:
                    await asyncio.wait_for(task,5)
            self.assertEqual((stale.exception.status,str(stale.exception)),(409,'confirmation_changed'))
            self.assertEqual(keys,list(sorted(api._SETTING_KEYS)))
            self.assertEqual(len(keys),7)
            async with self.sessions() as db:
                self.assertEqual(await PartnerService(db).get_commission_usd(),Decimal('1.00'))
                self.assertEqual(await PartnerService(db).get_usd_cny_rate(),Decimal('7.0001'))
                self.assertEqual((await db.get(AdminPwaStepUp,proof)).status,'verified')
                self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)),0)
        finally:
            if task and not task.done():
                task.cancel()
                await asyncio.gather(task,return_exceptions=True)

    async def test_proof_expiring_while_partner_is_locked_cannot_approve(self):
        partner = await self.seed_partner(); command = await self.prepare(partner); proof = await self.proof(command)
        async with self.sessions() as db:
            (await db.get(AdminPwaStepUp, proof)).expires_at = datetime.now(timezone.utc) + timedelta(seconds=.5)
            await db.commit()
        original = api._state; waiting = asyncio.Event(); task = None
        async def observe(db, partner_id, *, lock=False):
            if lock: waiting.set()
            return await original(db, partner_id, lock=lock)
        try:
            async with self.sessions() as legacy:
                async with legacy.begin():
                    await legacy.scalar(select(Partner).where(Partner.id == partner).with_for_update())
                    with patch.object(api, '_state', observe):
                        task = asyncio.create_task(self.execute(command, proof))
                        await asyncio.wait_for(waiting.wait(), 5)
                        self.assertFalse(task.done())
                        await asyncio.sleep(.55)
            with self.assertRaises(api.CommandError) as denied: await asyncio.wait_for(task, 5)
            self.assertEqual(denied.exception.status, 403)
            async with self.sessions() as db:
                self.assertEqual((await db.get(Partner, partner)).status, 'pending')
                self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, 'verified')
                self.assertEqual(await db.scalar(select(func.count()).select_from(PartnerCredit)), 0)
        finally:
            if task and not task.done(): task.cancel(); await asyncio.gather(task, return_exceptions=True)

    async def test_proof_expiring_while_notice_recipient_is_locked_cannot_approve(self):
        partner = await self.seed_partner(user_telegram_id=7001)
        async with self.sessions() as db:
            db.add(User(id=3, telegram_id=7001, status='free', language='uz')); await db.commit()
        command = await self.prepare(partner); proof = await self.proof(command)
        async with self.sessions() as db:
            (await db.get(AdminPwaStepUp, proof)).expires_at = datetime.now(timezone.utc) + timedelta(seconds=.5)
            await db.commit()
        original = api._application_notice; waiting = asyncio.Event(); task = None
        async def observe(db, row, operation, *, lock=False):
            if lock: waiting.set()
            return await original(db, row, operation, lock=lock)
        try:
            async with self.sessions() as locked:
                async with locked.begin():
                    await locked.scalar(select(User).where(User.id == 3).with_for_update())
                    with patch.object(api, '_application_notice', observe):
                        task = asyncio.create_task(self.execute(command, proof))
                        await asyncio.wait_for(waiting.wait(), 5)
                        self.assertFalse(task.done())
                        await asyncio.sleep(.55)
            with self.assertRaises(api.CommandError) as denied:
                await asyncio.wait_for(task, 5)
            self.assertEqual(denied.exception.status, 403)
            async with self.sessions() as db:
                self.assertEqual((await db.get(Partner, partner)).status, 'pending')
                self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, 'verified')
                self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaOutboundJob)), 0)
        finally:
            if task and not task.done(): task.cancel(); await asyncio.gather(task, return_exceptions=True)

    async def test_legacy_status_write_invalidates_waiting_confirmation(self):
        partner = await self.seed_partner(); command = await self.prepare(partner); proof = await self.proof(command)
        original = api._state; waiting = asyncio.Event(); task = None
        async def observe(db, partner_id, *, lock=False):
            if lock: waiting.set()
            return await original(db, partner_id, lock=lock)
        try:
            async with self.sessions() as legacy:
                async with legacy.begin():
                    row = await legacy.scalar(select(Partner).where(Partner.id == partner).with_for_update())
                    row.status='rejected'; await legacy.flush()
                    with patch.object(api, '_state', observe):
                        task=asyncio.create_task(self.execute(command, proof))
                        await asyncio.wait_for(waiting.wait(), 5)
                        self.assertFalse(task.done())
            with self.assertRaises(api.CommandError) as stale: await asyncio.wait_for(task, 5)
            self.assertEqual(stale.exception.status, 409)
            async with self.sessions() as db:
                self.assertEqual((await db.get(Partner, partner)).status, 'rejected')
                self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, 'verified')
                self.assertEqual(await db.scalar(select(func.count()).select_from(PartnerCredit)), 0)
        finally:
            if task and not task.done(): task.cancel(); await asyncio.gather(task, return_exceptions=True)
