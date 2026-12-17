"""Signed subscription QR replacement keeps billing values and SQL rows small."""
import base64
import hashlib
import json
import unittest
from datetime import datetime, timedelta, timezone
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from sqlalchemy import func, select

from app.admin_api import pwa_payment_qr as qr_api
from app.admin_api.pwa_step_up import begin_step_up, verify_step_up
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.db.models.payment import Payment
from app.db.models.payment_qr_code import PaymentQrCode
from app.db.models.discount_campaign import DiscountCampaign
from app.db.models.subscription_price import SubscriptionPrice
from app.db.models.user import User
from app.services.subscription_price_service import SubscriptionPriceService
from app.services.subscription_miniapp_service import SubscriptionMiniAppService
from tests import test_admin_pwa_payment_review as fixtures
from tests.test_admin_pwa_webauthn_crypto_vectors import make_assertion


class FakeBot:
    def __init__(self, *, fail=False):
        self.fail = fail
        self.sent = []
        self.deleted = []

    async def send_photo(self, *, chat_id, photo):
        if self.fail:
            raise RuntimeError("synthetic provider failure")
        self.sent.append((chat_id, photo))
        return SimpleNamespace(
            message_id=700 + len(self.sent),
            photo=[SimpleNamespace(file_id=f"synthetic-qr-{len(self.sent)}")],
        )

    async def delete_message(self, *, chat_id, message_id):
        self.deleted.append((chat_id, message_id))


class AdminPwaPaymentQrTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = fixtures.AdminPwaPaymentReviewTests.asyncTearDown

    @staticmethod
    def image_bytes():
        output = BytesIO()
        Image.new("RGB", (320, 180), (12, 98, 120)).save(output, format="PNG")
        return output.getvalue()

    async def prepare(self, *, method="alipay", plan="1_month", image=None,
                      scope="subscription", campaign_id=None, amount=None):
        data = image or self.image_bytes()
        async with self.sessions() as db:
            result = await qr_api.prepare_payment_qr(
                db, session_cookie=fixtures.COOKIE,
                request=qr_api.PreparePaymentQr(
                    method=method, plan=plan, scope=scope, campaign_id=campaign_id, amount=amount,
                    media_sha256=hashlib.sha256(data).hexdigest(), media_size=len(data),
                ), settings_obj=self.settings,
            )
        return qr_api.PaymentQrCommand.model_validate(result["operation"]["payload"]), data

    async def proof(self, command):
        async with self.sessions() as db:
            started = await begin_step_up(
                db, session_cookie=fixtures.COOKIE, settings_obj=self.settings,
                **command.operation(),
            )
        self.assertIsNotNone(started)
        encoded = started.options["challenge"]
        challenge = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        self.qr_sign_count = getattr(self, 'qr_sign_count', 0) + 1
        async with self.sessions() as db:
            self.assertTrue(await verify_step_up(
                db, session_cookie=fixtures.COOKIE, step_up_id=started.step_up_id,
                credential=make_assertion(self.key, challenge=challenge, sign_count=self.qr_sign_count),
                settings_obj=self.settings,
            ))
        return started.step_up_id

    async def execute(self, command, proof, image, bot):
        return await qr_api.execute_payment_qr(
            session_factory=self.sessions, bot_client=bot,
            session_cookie=fixtures.COOKIE,
            request=qr_api.ExecutePaymentQr(**command.model_dump(), step_up_id=proof),
            settings_obj=self.settings, media_bytes=image, media_content_type="image/png",
        )

    async def test_signed_qr_replacement_preserves_price_payment_and_stores_only_file_id(self):
        command, image = await self.prepare()
        proof = await self.proof(command)
        bot = FakeBot()
        result = await self.execute(command, proof, image, bot)

        self.assertEqual(result["qr"]["method"], "alipay")
        self.assertEqual(result["qr"]["plan"], "1_month")
        self.assertEqual((result["qr"]["amount"], result["qr"]["currency"]), (66, "¥"))
        self.assertTrue(result["qr"]["qr_set"])
        self.assertEqual(len(bot.sent), 1)
        async with self.sessions() as db:
            stored = await db.scalar(select(PaymentQrCode))
            self.assertEqual(stored.file_id, "synthetic-qr-1")
            self.assertEqual(stored.created_by_telegram_id, 9001)
            self.assertEqual(await db.scalar(select(func.count()).select_from(SubscriptionPrice)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(PaymentQrCode)), 1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 1)
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "consumed")
            self.assertEqual((await db.get(Payment, self.payment_id)).payment_status, "pending")
            self.assertIsNone((await db.get(User, 1)).end_date)
            audit = await db.scalar(select(AdminPwaCommandAudit))
            self.assertEqual((audit.action, audit.target), ("subscription.qr_media", "alipay-1_month"))
            self.assertNotIn("synthetic-qr-1", audit.result_json)

        with self.assertRaisesRegex(qr_api.CommandError, "step_up_denied"):
            await self.execute(command, proof, image, bot)
        self.assertEqual(len(bot.sent), 1)

    async def enable_canonical_fixture(self):
        self.settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = True
        self.settings.ADMIN_PWA_LEGACY_OWNER_FALLBACK_ENABLED = False
        async with self.sessions.begin() as db:
            db.add(AdminPwaAuthority(user_id=101, role="owner", granted_by_user_id=101,
                                     granted_at=datetime.now(timezone.utc)))

    async def test_canonical_owner_with_real_telegram_can_save_the_exact_signed_qr(self):
        await self.enable_canonical_fixture()
        # Durable authority, not membership in the old env allowlist, is
        # the write gate. The provider still needs the real linked chat ID.
        self.settings.admin_id_list = []
        command, image = await self.prepare()
        proof = await self.proof(command)
        bot = FakeBot()
        result = await self.execute(command, proof, image, bot)
        self.assertTrue(result["qr"]["qr_set"])
        self.assertEqual([chat for chat, _ in bot.sent], [9001])
        async with self.sessions() as db:
            self.assertEqual((await db.scalar(select(PaymentQrCode))).created_by_telegram_id, 9001)
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "consumed")

    async def test_revoked_passkey_denies_canonical_preflight_before_provider_contact(self):
        await self.enable_canonical_fixture()
        command, image = await self.prepare()
        proof = await self.proof(command)
        async with self.sessions.begin() as db:
            credential = await db.scalar(select(AdminPwaCredential).where(AdminPwaCredential.user_id == 101))
            credential.revoked_at = datetime.now(timezone.utc)
        bot = FakeBot()
        with self.assertRaisesRegex(qr_api.CommandError, "step_up_denied"):
            await self.execute(command, proof, image, bot)
        self.assertEqual((bot.sent, bot.deleted), ([], []))
        async with self.sessions() as db:
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "verified")
            self.assertIsNone(await db.scalar(select(PaymentQrCode.id)))
            self.assertIsNone(await db.scalar(select(AdminPwaCommandAudit.id)))

    async def test_owner_revoked_during_qr_upload_compensates_only_uncommitted_fixture_media(self):
        await self.enable_canonical_fixture()
        command, image = await self.prepare()
        proof = await self.proof(command)
        bot = FakeBot()
        send = bot.send_photo

        async def send_then_revoke(**kwargs):
            result = await send(**kwargs)
            async with self.sessions.begin() as db:
                (await db.get(AdminPwaAuthority, 101)).revoked_at = datetime.now(timezone.utc)
            return result

        with patch.object(bot, "send_photo", send_then_revoke):
            with self.assertRaisesRegex(qr_api.CommandError, "step_up_denied"):
                await self.execute(command, proof, image, bot)
        self.assertEqual([chat for chat, _ in bot.sent], [9001])
        self.assertEqual(bot.deleted, [(9001, 701)])
        async with self.sessions() as db:
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "verified")
            self.assertIsNone(await db.scalar(select(PaymentQrCode.id)))
            self.assertIsNone(await db.scalar(select(AdminPwaCommandAudit.id)))

    async def test_telegram_provenance_required_before_qr_provider_upload(self):
        command,image=await self.prepare()
        proof=await self.proof(command)
        self.settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = True
        async with self.sessions() as db:
            owner=await db.get(User,101)
            owner.telegram_id=None
            db.add(AdminPwaAuthority(user_id=101,role="owner",granted_by_user_id=101,
                                     granted_at=datetime.now(timezone.utc)))
            await db.commit()
        bot=FakeBot()
        with self.assertRaisesRegex(qr_api.CommandError,"step_up_denied"):
            await self.execute(command,proof,image,bot)
        self.assertEqual(bot.sent,[])
        self.assertEqual(bot.deleted,[])
        async with self.sessions() as db:
            self.assertEqual((await db.get(AdminPwaStepUp,proof)).status,"verified")
            self.assertEqual(await db.scalar(select(func.count()).select_from(PaymentQrCode)),0)

    async def test_20_percent_and_future_prices_have_separate_signed_qr_scopes(self):
        bot = FakeBot()
        discount, img = await self.prepare(scope="subscription_20")
        self.assertEqual(discount.scope, "subscription_20")
        result = await self.execute(discount, await self.proof(discount), img, bot)
        self.assertEqual((result["qr"]["amount"], result["qr"]["discount_percent"]), (53, 20))
        staged, img = await self.prepare(method="wechat", amount=85)
        result = await self.execute(staged, await self.proof(staged), img, bot)
        self.assertEqual((result["qr"]["amount"], result["qr"]["scope"]), (85, "subscription"))
        staged_discount, img = await self.prepare(method="wechat", scope="subscription_20", amount=85)
        result = await self.execute(staged_discount, await self.proof(staged_discount), img, bot)
        self.assertEqual((result["qr"]["amount"], result["qr"]["scope"]), (68, "subscription_20"))
        async with self.sessions() as db:
            rows = (await db.scalars(select(PaymentQrCode).order_by(PaymentQrCode.id))).all()
            self.assertEqual([(x.scope,x.payment_method,x.amount) for x in rows],
                [("subscription_20","alipay",53),("subscription","wechat",85),("subscription_20","wechat",68)])
            self.assertEqual(await db.scalar(select(func.count()).select_from(SubscriptionPrice)), 0)

    async def test_campaign_qr_is_bound_to_existing_campaign_and_exact_discount_amount(self):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            campaign = DiscountCampaign(title="QR campaign", percent=20, is_active=False,
                starts_at=now,ends_at=now+timedelta(days=1),
                payment_method="alipay",plan_type="1_month")
            db.add(campaign)
            await db.commit()
            campaign_id = campaign.id
        command, img = await self.prepare(scope="admin_campaign", campaign_id=campaign_id)
        bot = FakeBot()
        result = await self.execute(command, await self.proof(command), img, bot)
        self.assertEqual((result["qr"]["amount"],result["qr"]["campaign_id"]),(53,campaign_id))
        async with self.sessions() as db:
            row = await db.scalar(select(PaymentQrCode))
            self.assertEqual((row.scope,row.amount),(f"admin_campaign:{campaign_id}",53))
        async with self.sessions() as db:
            with self.assertRaisesRegex(qr_api.CommandError,"invalid_payment_qr_target"):
                await qr_api.read_payment_qr(db,session_cookie=fixtures.COOKIE,
                    request=qr_api.ReadPaymentQr(method="wechat",plan="1_month",
                        scope="admin_campaign",campaign_id=campaign_id),
                    settings_obj=self.settings)

    async def test_uploaded_discount_qr_overrides_static_and_broken_upload_fails_closed(self):
        import base64
        bot = FakeBot()
        async def get_file(file_id):
            return SimpleNamespace(file_path="synthetic-qr-image")
        async def download_file(path):
            return BytesIO(self.image_bytes())
        bot.get_file = get_file
        bot.download_file = download_file
        async with self.sessions() as db:
            db.add(PaymentQrCode(scope="subscription_20", payment_method="alipay",
                plan_type="1_month",amount=53,currency="¥",file_id="uploaded-20-qr"))
            await db.commit()
        quote = {"discount_source":"referral","discount_percent":20,"discount_campaign_id":None,
            "final_amount":53,"currency":"¥","discount_applied":True}
        async with self.sessions() as db:
            service = SubscriptionMiniAppService(db)
            image = await service._qr_payload(bot=bot,user=None,payment_method="alipay",
                plan_type="1_month",checkout_info=quote)
            self.assertTrue(image["available"])
            self.assertEqual(base64.b64decode(image["image_data_url"].split(",",1)[1]),
                             self.image_bytes())
            async def broken_file(file_id):
                raise RuntimeError("synthetic inaccessible uploaded QR")
            bot.get_file = broken_file
            missing = await service._qr_payload(bot=bot,user=None,payment_method="alipay",
                plan_type="1_month",checkout_info=quote)
            self.assertFalse(missing["available"])
            campaign = quote | {"discount_source":"admin_campaign","discount_campaign_id":1}
            self.assertIsNone(service._static_qr_bytes("alipay","1_month",campaign))

    async def test_invalid_target_and_oversized_media_are_rejected(self):
        with self.assertRaises(ValueError):
            qr_api.ReadPaymentQr(method="visa", plan="1_month")
        command, image = await self.prepare()
        proof = await self.proof(command)
        bot = FakeBot()
        with self.assertRaisesRegex(qr_api.CommandError, "invalid_media"):
            await qr_api.execute_payment_qr(
                session_factory=self.sessions, bot_client=bot,
                session_cookie=fixtures.COOKIE,
                request=qr_api.ExecutePaymentQr(**command.model_dump(), step_up_id=proof),
                settings_obj=self.settings, media_bytes=image + b"x",
                media_content_type="image/png",
            )
        self.assertEqual(bot.sent, [])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(PaymentQrCode)), 0)
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "verified")

    async def test_read_hides_telegram_file_ids_and_rejects_legacy_currency_mismatch(self):
        async with self.sessions() as db:
            db.add(PaymentQrCode(
                scope="subscription", payment_method="alipay", plan_type="1_month",
                amount=66, currency="¥", file_id="private-telegram-file-id",
            ))
            await db.commit()
        async with self.sessions() as db:
            current = await qr_api.read_payment_qr(
                db, session_cookie=fixtures.COOKIE,
                request=qr_api.ReadPaymentQr(method="alipay", plan="1_month"),
                settings_obj=self.settings,
            )
        self.assertTrue(current["qr"]["qr_set"])
        self.assertNotIn("private-telegram-file-id", json.dumps(current))
        self.assertNotIn("file_id", current["qr"])

        async with self.sessions() as db:
            db.add(SubscriptionPrice(
                payment_method="wechat", plan_type="1_month", amount=66,
                currency="USD", updated_at=datetime.now(timezone.utc),
            ))
            await db.commit()
        async with self.sessions() as db:
            with self.assertRaisesRegex(qr_api.CommandError, "invalid_payment_qr_target"):
                await qr_api.read_payment_qr(
                    db, session_cookie=fixtures.COOKIE,
                    request=qr_api.ReadPaymentQr(method="wechat", plan="1_month"),
                    settings_obj=self.settings,
                )

    async def test_stale_price_is_rejected_before_provider_upload(self):
        command, image = await self.prepare()
        proof = await self.proof(command)
        async with self.sessions() as db:
            await SubscriptionPriceService(db).set_price(
                payment_method="alipay", plan_type="1_month", amount=67,
            )
            await db.commit()
        bot = FakeBot()
        with self.assertRaisesRegex(qr_api.CommandError, "confirmation_changed"):
            await self.execute(command, proof, image, bot)
        self.assertEqual(bot.sent, [])
        async with self.sessions() as db:
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "verified")
            self.assertEqual(await db.scalar(select(func.count()).select_from(PaymentQrCode)), 0)

    async def test_provider_failure_does_not_write_or_consume_proof(self):
        command, image = await self.prepare()
        proof = await self.proof(command)
        with self.assertRaisesRegex(qr_api.CommandError, "qr_upload_failed"):
            await self.execute(command, proof, image, FakeBot(fail=True))
        async with self.sessions() as db:
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "verified")
            self.assertEqual(await db.scalar(select(func.count()).select_from(PaymentQrCode)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 0)

    async def test_post_upload_cas_failure_compensates_private_bot_message(self):
        command, image = await self.prepare()
        proof = await self.proof(command)
        bot = FakeBot()
        consume = qr_api.consume_step_up_in_mutation

        async def change_target_after_upload(db, **kwargs):
            allowed = await consume(db, **kwargs)
            if allowed:
                row = await db.scalar(select(SubscriptionPrice).where(
                    SubscriptionPrice.payment_method == "alipay",
                    SubscriptionPrice.plan_type == "1_month",
                ))
                self.assertIsNone(row)
                db.add(SubscriptionPrice(
                    payment_method="alipay", plan_type="1_month", amount=67,
                    currency="¥", updated_at=datetime.now(timezone.utc),
                ))
                await db.flush()
            return allowed

        with patch.object(qr_api, "consume_step_up_in_mutation", change_target_after_upload):
            with self.assertRaisesRegex(qr_api.CommandError, "confirmation_changed"):
                await self.execute(command, proof, image, bot)
        self.assertEqual(len(bot.sent), 1)
        self.assertEqual(bot.deleted, [(9001, 701)])
        async with self.sessions() as db:
            self.assertIsNone(await db.scalar(select(SubscriptionPrice)))
            self.assertEqual(await db.scalar(select(func.count()).select_from(PaymentQrCode)), 0)
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "verified")
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 0)


if __name__ == "__main__":
    unittest.main()
