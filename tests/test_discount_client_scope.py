"""§6.3 discount client scopes: the price is shown and accepted only on its clients."""
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from sqlalchemy import select

from app.db.models.payment import Payment
from app.db.models.user import User
from app.repositories.discount_campaign_repo import DiscountCampaignRepository
from app.services.discount_service import (DiscountService, checkout_client_for_source, client_scope,
                                           client_scope_text)
from app.services.payment_service import PaymentService
from app.services.subscription_miniapp_service import SubscriptionMiniAppService
from tests import test_subscription_miniapp_admin_discount as base


class DiscountClientScopeTests(base._CheckoutCase):
    async def overview(self, client):
        async with self.sessions() as session:
            return await SubscriptionMiniAppService(session, client=client).overview(5001, mode='subscription')

    async def applied(self, client):
        return (await self.overview(client))['prices']['visa']['1_month']['discount_applied']

    async def test_scoped_price_is_only_on_selected_clients_and_never_on_unknown_callers(self):
        await self._campaign(checkout_clients='pwa')
        self.assertEqual([await self.applied(client) for client in ('telegram', 'pwa', 'android', None)],
                         [False, True, False, False])

    async def test_null_scope_keeps_every_client_including_legacy_callers(self):
        await self._campaign()
        self.assertEqual([await self.applied(client) for client in ('telegram', 'pwa', 'android', None)],
                         [True, True, True, True])

    async def test_quote_and_submit_agree_per_client(self):
        campaign_id = await self._campaign(checkout_clients='telegram,android')
        for client, discounted in (('android', True), ('pwa', False)):
            async with self.sessions() as session:
                quote = await SubscriptionMiniAppService(session, client=client).quote(
                    telegram_id=5001, plan_type='1_month', payment_method='visa', card_country='tj',
                    card_bank='dc_city', mode='subscription')
            self.assertEqual(quote['quote']['discount_source'] == 'admin_campaign', discounted, client)
        # The admin discount link opened in an excluded client never falls back to a full price.
        with patch.object(DiscountCampaignRepository, 'get_by_id', base._get_by_id_utc), self.subTest('link'):
          async with self.sessions() as session:
            refused = await SubscriptionMiniAppService(session, client='pwa').quote(
                telegram_id=5001, plan_type='1_month', payment_method='visa', card_country='tj',
                card_bank='dc_city', mode='admin_discount', campaign_id=campaign_id)
          self.assertEqual(refused, {'ok': False, 'error': 'payment_invalid_plan'})
        async with self.sessions() as session:
            result = await SubscriptionMiniAppService(session, client='android').submit(
                telegram_id=5001, plan_type='1_month', payment_method='visa', card_country='tj',
                card_bank='dc_city', screenshot_data_url=base.PNG_1X1_DATA_URL, bot=self.bot,
                mode='subscription')
        self.assertTrue(result['ok'], result)
        async with self.sessions() as session:
            payment = (await session.execute(select(Payment))).scalar_one()
        self.assertEqual((payment.discount_source, payment.discount_campaign_id), ('admin_campaign', campaign_id))
        self.assertLess(payment.amount, payment.base_amount)

    async def test_bot_discount_button_is_the_telegram_client(self):
        # Ordinary Bot checkout never applies admin campaigns; only the offer
        # button (forced admin discount) does, and it is the Telegram client.
        pwa_only = await self._campaign(checkout_clients='pwa')
        telegram = await self._campaign(checkout_clients='telegram')
        with patch.object(DiscountCampaignRepository, 'get_by_id', base._get_by_id_utc):
            for campaign_id, expected in ((pwa_only, None), (telegram, 'admin_campaign')):
                async with self.sessions() as session:
                    user = await session.get(User, 1)
                    user.payment_method = 'visa'
                    info = await PaymentService(session).get_checkout_info(
                        user, '1_month', force_admin_discount=True, admin_discount_campaign_id=campaign_id)
                self.assertEqual(info and info['discount_source'], expected)

    async def test_service_choice_and_vocabulary(self):
        await self._campaign(checkout_clients='telegram,pwa,android')
        async with self.sessions() as session:
            user = await session.get(User, 1)
            service = DiscountService(session)
            for client, percent in (('telegram', 30), ('android', 30), (None, 0), ('desktop', 0)):
                choice = await service.get_best_admin_discount(user=user, plan_type='1_month',
                                                               payment_method='visa', client=client)
                self.assertEqual(choice.percent, percent, client)
        self.assertIsNone(client_scope(None))
        self.assertEqual(client_scope('pwa,desktop,android'), frozenset({'pwa', 'android'}))
        self.assertEqual(client_scope_text(['android', 'telegram']), 'telegram,android')
        self.assertEqual([checkout_client_for_source(s) for s in ('miniapp', 'pwa', 'android', 'desktop', None)],
                         ['telegram', 'pwa', 'android', None, None])

    async def test_display_scope_hides_only_the_promotion_not_the_redeemable_price(self):
        await self._campaign(display_clients='pwa', checkout_clients='pwa,android')
        android = await self.overview('android')
        self.assertTrue(android['prices']['visa']['1_month']['discount_applied'])
        self.assertIsNone(android['offer'])
        pwa = await self.overview('pwa')
        self.assertEqual(pwa['offer']['type'], 'admin_discount')

    def test_editor_rejects_promotion_or_notice_where_the_price_is_not_accepted(self):
        from pydantic import ValidationError
        from app.admin_api.pwa_campaigns import DiscountCreate
        copies = {lang: {'title': 'Taklif', 'reason': 'Sabab'} for lang in ('uz', 'ru', 'tj')}
        ok = DiscountCreate.model_validate({'kind': 'discount_create', 'copies': copies, 'percent': 10,
            'display_clients': ['pwa'], 'notify_destinations': ['pwa'], 'checkout_clients': ['android', 'pwa']})
        self.assertEqual(ok.checkout_clients, ['pwa', 'android'])
        for field in ('display_clients', 'notify_destinations'):
            with self.assertRaises(ValidationError):
                DiscountCreate.model_validate({'kind': 'discount_create', 'copies': copies, 'percent': 10,
                    field: ['telegram'], 'checkout_clients': ['pwa']})
        with self.assertRaises(ValidationError):
            DiscountCreate.model_validate({'kind': 'discount_create', 'copies': copies, 'percent': 10,
                'checkout_clients': ['pwa', 'pwa']})


class ScopedDiscountNoticeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from types import SimpleNamespace
        from uuid import uuid4
        from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
        from sqlalchemy.pool import StaticPool
        from app.db.base import Base
        from app.db.models.desktop import DesktopDevice, DesktopSession
        from app.db.models.discount_campaign import DiscountCampaign
        from app.db.models.learner_pwa_push import LearnerPwaPushSubscription
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:', poolclass=StaticPool)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.settings = SimpleNamespace(PWA_AUTH_ENABLED=True, PWA_PUSH_ENABLED=True, PWA_PUSH_SEND_ENABLED=True,
                                        admin_id_list=[9001])
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add_all([User(id=1, telegram_id=None, status='free', language='tj'),
                        User(id=2, telegram_id=2002, status='free', language='ru')])
            await db.flush()
            device = 'pwa-' + str(uuid4())
            db.add(DesktopDevice(id=device, user_id=1, platform='pwa', installation_key_hash=device,
                                 app_version='synthetic', last_seen_at=now))
            await db.flush()
            db.add(DesktopSession(id=str(uuid4()), device_id=device, refresh_token_hash='r' * 64,
                                  expires_at=now + timedelta(days=1)))
            db.add(LearnerPwaPushSubscription(id=str(uuid4()), device_id=device, endpoint_hash='e' * 64,
                                              encrypted_payload='synthetic-only', created_at=now, updated_at=now))
            campaign = DiscountCampaign(title='Taklif', percent=20, is_active=True, starts_at=now - timedelta(hours=1),
                                        ends_at=now + timedelta(days=1), notify_destinations='pwa',
                                        checkout_clients='pwa')
            db.add(campaign)
            await db.commit()
            self.campaign_id = campaign.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_notice_audience_and_delivery_use_only_the_selected_destination(self):
        from app.admin_api.pwa_discount_notices import emit_discount_notice, notice_users
        from app.admin_api.pwa_outbound import OutboundMessage
        from app.db.models.account_notice_delivery import AccountNoticeDelivery
        from app.db.models.discount_campaign import DiscountCampaign
        async with self.sessions() as db:
            row = await db.get(DiscountCampaign, self.campaign_id)
            # The Telegram-only learner is not reachable through the PWA scope.
            self.assertEqual([user.id for user in await notice_users(db, row, self.settings)], [1])
        message = OutboundMessage(1, None, 'tj', '<b>Taklif</b>', None,
                                  {'inline_keyboard': []}, None, 'discount_offer', 'Taklif 20%', self.campaign_id, ('pwa',))
        self.assertIsNone(await emit_discount_notice(message, session_factory=self.sessions,
                                                     settings_obj=self.settings, bot=None))
        async with self.sessions() as db:
            notice = await db.scalar(select(AccountNoticeDelivery))
        self.assertEqual((notice.key, notice.status, notice.action, notice.telegram_payload),
                         ('discount_offer', 'pwa_only', 'subscription', None))


if __name__ == '__main__':
    unittest.main()
