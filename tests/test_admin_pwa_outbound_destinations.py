"""Signed Admin message destinations: Telegram, PWA and Android (plan §5, B)."""
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sqlalchemy import func, select

from app.admin_api import pwa_outbound as api
from app.admin_api import pwa_outbound_destinations as policy
from app.db.models.account_notice_delivery import AccountNoticeDelivery
from app.db.models.admin_pwa_outbound import (AdminPwaOutboundDestinationClaim as Claim,
    AdminPwaOutboundJob as Job, AdminPwaOutboundRecipient as Recipient)
from app.db.models.android_push import AndroidPushToken
from app.db.models.desktop import DesktopDevice, DesktopSession
from app.db.models.learner_pwa_push import LearnerPwaPushOutbox, LearnerPwaPushSubscription
from app.db.models.user_client_presence import UserClientPresence
from app.services.android_push_service import AndroidPushResult, AndroidPushService
from app.services.learner_inbox_service import account_inbox
from app.services.notification_delivery_service import NotificationDeliveryService
from tests import test_admin_pwa_payment_review as fixtures
from tests import test_admin_pwa_outbound as outbound_tests

NOW = datetime.now(timezone.utc)


class DestinationTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = fixtures.AdminPwaPaymentReviewTests.asyncTearDown
    prepare = outbound_tests.OutboundTests.prepare
    proof = outbound_tests.OutboundTests.proof
    execute = outbound_tests.OutboundTests.execute
    dispatch = outbound_tests.OutboundTests.dispatch

    def enable_pwa(self):
        self.settings.PWA_AUTH_ENABLED = True
        self.settings.PWA_PUSH_ENABLED = True
        self.settings.PWA_PUSH_SEND_ENABLED = True

    def enable_android(self):
        self.settings.ANDROID_PUSH_NOTICES_ENABLED = True
        self.settings.ANDROID_FCM_PROJECT_ID = 'synthetic-project'

    async def pwa_install(self, user_id, *, seen=NOW):
        device = 'pwa-' + str(uuid4())
        async with self.sessions() as db:
            db.add(DesktopDevice(id=device, user_id=user_id, platform='pwa', installation_key_hash=device,
                                 app_version='synthetic', last_seen_at=seen))
            await db.flush()
            db.add(DesktopSession(id=str(uuid4()), device_id=device, refresh_token_hash=str(uuid4()).replace('-', '') * 2,
                                  expires_at=NOW + timedelta(days=1)))
            subscription = LearnerPwaPushSubscription(id=str(uuid4()), device_id=device, endpoint_hash=device[-32:] * 2,
                                                      encrypted_payload='synthetic-only', created_at=NOW, updated_at=NOW)
            db.add(subscription)
            await db.commit()
            return subscription.id

    async def android_install(self, user_id, *, seen=NOW, allowed=True):
        device = 'android-' + str(uuid4())
        async with self.sessions() as db:
            db.add(DesktopDevice(id=device, user_id=user_id, telegram_id=None, installation_key_hash=device,
                                 platform='android', app_version='1.0', last_seen_at=seen))
            await db.flush()
            db.add(AndroidPushToken(device_id=device, token='synthetic-' + device, notifications_allowed=allowed))
            await db.commit()
        return device

    async def saved(self, **overrides):
        command = await self.prepare(**overrides)
        return command, (await self.execute(command, await self.proof(command)))['job']

    async def claims(self, job_id):
        async with self.sessions() as db:
            return {(row.user_id, row.destination): row.status for row in
                    (await db.scalars(select(Claim).where(Claim.job_id == job_id))).all()}

    async def test_telegram_only_default_keeps_the_original_contract_without_claims(self):
        command = await self.prepare()
        self.assertEqual((command.destinations, command.delivery), (['telegram'], 'once'))
        self.assertEqual(command.operation()['payload']['destinations'], ['telegram'])
        job = (await self.execute(command, await self.proof(command)))['job']
        self.assertEqual((job['destinations'], job['destination_counts']), (['telegram'], {}))
        self.assertEqual(await self.claims(job['job_id']), {})
        emit = AsyncMock()
        await self.dispatch(job['job_id'], emit)
        emit.assert_awaited_once()

    async def test_unavailable_destination_is_refused_before_any_proof(self):
        with self.assertRaises(api.CommandError) as refused:
            await self.prepare(destinations=['pwa'])
        self.assertEqual((refused.exception.status, str(refused.exception)),
                         (409, 'admin_pwa_message_destination_unavailable'))

    async def test_pwa_only_account_gets_one_scoped_inbox_notice_and_no_bot_message(self):
        self.enable_pwa()
        await self.pwa_install(1)
        command, job = await self.saved(user_id=1, destinations=['pwa'])
        self.assertEqual(job['destination_counts'], {'pwa': {'pending': 1}})
        emit = AsyncMock()
        self.assertTrue(await self.dispatch(job['job_id'], emit))
        emit.assert_not_awaited()
        self.assertEqual(await self.claims(job['job_id']), {(1, 'pwa'): 'attempted'})
        async with self.sessions() as db:
            self.assertEqual((await db.get(Recipient, (job['job_id'], 1))).status, 'attempted')
            notice = await db.scalar(select(AccountNoticeDelivery).where(AccountNoticeDelivery.user_id == 1))
            self.assertEqual((notice.key, notice.status, notice.telegram_payload, notice.fallback_due_at),
                             ('admin_message_pwa', 'pwa_only', None, None))
            self.assertEqual(notice.body, 'PRIVATE TJ')
            self.assertEqual(await db.scalar(select(func.count()).select_from(LearnerPwaPushOutbox)), 1)
            user = await db.get(api.User, 1)
            pwa = await account_inbox(db, user, client='pwa')
            android = await account_inbox(db, user, client='android')
        self.assertEqual([row['key'] for row in pwa['notices']], ['admin_message_pwa'])
        self.assertEqual(android['notices'], [])

    async def test_once_picks_the_most_recent_destination_and_all_selected_keeps_both(self):
        self.enable_pwa()
        await self.pwa_install(2, seen=NOW - timedelta(days=2))
        async with self.sessions() as db:
            db.add(UserClientPresence(user_id=2, telegram_id=2002, surface='miniapp', platform='ios',
                                      first_seen_at=NOW, last_seen_at=NOW))
            await db.commit()
        _, once = await self.saved(user_id=2, destinations=['telegram', 'pwa'])
        self.assertEqual(await self.claims(once['job_id']), {(2, 'telegram'): 'pending'})
        _, both = await self.saved(user_id=2, destinations=['pwa', 'telegram'], delivery='all_selected')
        self.assertEqual(both['destinations'], ['telegram', 'pwa'])
        self.assertEqual(await self.claims(both['job_id']), {(2, 'telegram'): 'pending', (2, 'pwa'): 'pending'})
        emit = AsyncMock()
        await self.dispatch(both['job_id'], emit)
        emit.assert_awaited_once()
        self.assertEqual(await self.claims(both['job_id']), {(2, 'telegram'): 'attempted', (2, 'pwa'): 'attempted'})

    async def test_changed_target_is_skipped_and_never_replaced_by_another_destination(self):
        self.enable_pwa()
        subscription = await self.pwa_install(2, seen=NOW + timedelta(minutes=1))
        _, job = await self.saved(user_id=2, destinations=['telegram', 'pwa'])
        self.assertEqual(await self.claims(job['job_id']), {(2, 'pwa'): 'pending'})
        async with self.sessions() as db:
            (await db.get(LearnerPwaPushSubscription, subscription)).revoked_at = NOW
            await db.commit()
        emit = AsyncMock()
        await self.dispatch(job['job_id'], emit)
        emit.assert_not_awaited()
        self.assertEqual(await self.claims(job['job_id']), {(2, 'pwa'): 'skipped'})
        async with self.sessions() as db:
            self.assertEqual((await db.get(Recipient, (job['job_id'], 2))).status, 'skipped')
            self.assertEqual(await db.scalar(select(func.count()).select_from(AccountNoticeDelivery)), 0)

    async def test_android_notice_has_no_telegram_fallback_and_refusal_removes_it(self):
        self.enable_android()
        device = await self.android_install(1)
        _, job = await self.saved(user_id=1, destinations=['android'])
        accepted = AsyncMock(return_value=[AndroidPushResult(True)])
        with patch.object(AndroidPushService, 'send_batch', accepted):
            await self.dispatch(job['job_id'], AsyncMock())
        self.assertEqual(await self.claims(job['job_id']), {(1, 'android'): 'attempted'})
        async with self.sessions() as db:
            notice = await db.scalar(select(AccountNoticeDelivery))
            self.assertEqual((notice.key, notice.status, notice.telegram_payload, notice.fallback_due_at),
                             ('admin_message_android', 'android_pending', None, None))
            user = await db.get(api.User, 1)
            self.assertEqual([row['key'] for row in (await account_inbox(db, user, client='android'))['notices']],
                             ['admin_message_android'])
            self.assertEqual((await account_inbox(db, user, client='pwa'))['notices'], [])
            # The phone refuses to show it: no Bot copy is ever scheduled.
            self.assertTrue(await NotificationDeliveryService(db, self.settings).acknowledge(
                notice.id, telegram_id=user, device_id=device, shown=False))
            self.assertIsNone((await db.get(AccountNoticeDelivery, notice.id)).fallback_due_at)
        await self.android_install(2)
        _, refused_job = await self.saved(user_id=2, destinations=['android'])
        refused = AsyncMock(return_value=[AndroidPushResult(False)])
        with patch.object(AndroidPushService, 'send_batch', refused):
            await self.dispatch(refused_job['job_id'], AsyncMock())
        self.assertEqual(await self.claims(refused_job['job_id']), {(2, 'android'): 'skipped'})
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(AccountNoticeDelivery)
                                             .where(AccountNoticeDelivery.user_id == 2)), 0)

    async def test_provider_error_is_uncertain_and_close_settles_claims(self):
        self.enable_android()
        await self.android_install(1)
        _, job = await self.saved(user_id=1, destinations=['android'])
        broken = AsyncMock(side_effect=RuntimeError('synthetic FCM outage'))
        with patch.object(AndroidPushService, 'send_batch', broken):
            await self.dispatch(job['job_id'], AsyncMock())
            await self.dispatch(job['job_id'], AsyncMock())
        broken.assert_awaited_once()
        self.assertEqual(await self.claims(job['job_id']), {(1, 'android'): 'uncertain'})
        async with self.sessions() as db:
            self.assertEqual((await db.get(Job, job['job_id'])).status, 'complete')

    async def test_scoped_broadcast_reaches_only_accounts_with_a_selected_destination(self):
        self.enable_pwa()
        await self.pwa_install(1)
        command, job = await self.saved(kind='broadcast', user_id=None, destinations=['pwa'])
        self.assertEqual(command.audience_count, 1)
        self.assertEqual(await self.claims(job['job_id']), {(1, 'pwa'): 'pending'})
        both, _ = await self.saved(kind='broadcast', user_id=None, destinations=['telegram', 'pwa'],
                                   delivery='all_selected')
        self.assertEqual(both.audience_count, 2)
        stopped = await self.saved(kind='broadcast', user_id=None, destinations=['telegram', 'pwa'])
        async with self.sessions() as db:
            result = await api.stop_message(db, session_cookie=fixtures.COOKIE,
                                            request=api.RunMessage(job_id=stopped[1]['job_id']), settings_obj=self.settings)
        self.assertEqual(result['job']['status'], 'closed')
        self.assertEqual(set((await self.claims(stopped[1]['job_id'])).values()), {'skipped'})

    async def test_destination_policy_choice_is_stable_for_equal_or_unknown_recency(self):
        targets = {'telegram': ('t', None), 'pwa': ('p', None), 'android': ('a', None)}
        self.assertEqual(policy.choose(targets, ['telegram', 'pwa', 'android'], 'once'),
                         [{'destination': 'android', 'target_hash': 'a'}])
        self.assertEqual([d['destination'] for d in policy.choose(targets, ['pwa', 'telegram'], 'all_selected')],
                         ['telegram', 'pwa'])
        self.assertEqual(policy.choose({'pwa': ('p', NOW)}, ['telegram'], 'once'), [])


if __name__ == '__main__':
    unittest.main()
