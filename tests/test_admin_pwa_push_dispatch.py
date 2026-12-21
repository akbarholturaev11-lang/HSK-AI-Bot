"""Apple Web Push worker security/recovery with mocked provider, no live APNs."""
import asyncio
import base64
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from sqlalchemy import select

from app.admin_api.pwa_push_outbox import enqueue_automatic_alert
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.admin_pwa_push import AdminPwaPushSubscription
from app.db.models.admin_pwa_push_outbox import AdminPwaPushOutbox
from app.db.models.message import Message
from app.db.models.user import User
from app.services.admin_pwa_push_dispatch import dispatch_batch, sender_config
from tests import test_admin_pwa_payment_review as fixtures
from tests import test_admin_pwa_settings_postgres as pg
from tests import test_admin_pwa_push as push_fixtures
from tests.test_admin_pwa_push_outbox import AdminPwaPushOutboxTests


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


class AdminPwaAppleDeliveryTests(AdminPwaPushOutboxTests):
    """Inherits prior atomic enqueue and per-device subscription coverage."""

    async def enable_sender(self):
        await self.configure()
        private = ec.generate_private_key(ec.SECP256R1())
        self.settings.ADMIN_PWA_PUSH_VAPID_PUBLIC_KEY = b64(
            private.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint))
        self.settings.ADMIN_PWA_PUSH_VAPID_PRIVATE_KEY = b64(
            private.private_numbers().private_value.to_bytes(32, "big"))
        self.settings.ADMIN_PWA_PUSH_VAPID_SUBJECT = "mailto:ops@example.com"
        self.settings.ADMIN_PWA_PUSH_SEND_ENABLED = True

    async def test_real_pywebpush_encrypts_and_signs_without_network(self):
        """Exercise the pinned encoder/VAPID integration, not just a fake sender."""
        from types import SimpleNamespace
        from unittest.mock import patch
        from app.services.admin_pwa_push_dispatch import _webpush

        await self.enable_sender()
        receiver = ec.generate_private_key(ec.SECP256R1())
        subscription = {
            "endpoint": "https://web.push.apple.com/isolated-no-network",
            "keys": {
                "p256dh": b64(receiver.public_key().public_bytes(
                    Encoding.X962, PublicFormat.UncompressedPoint)),
                "auth": b64(bytes(range(16))),
            },
        }
        captured = []
        def intercept_post(url, *args, **kwargs):
            captured.append((url, kwargs))
            return SimpleNamespace(status_code=201, text="", headers={})

        # pywebpush performs RFC 8291 encryption and VAPID signing, then
        # reaches this intercepted HTTP boundary; no provider request occurs.
        with patch("requests.post", side_effect=intercept_post):
            code = await _webpush(
                subscription,
                self.settings.ADMIN_PWA_PUSH_VAPID_PRIVATE_KEY,
                self.settings.ADMIN_PWA_PUSH_VAPID_SUBJECT,
                source='android',
            )
        self.assertEqual(code, 201)
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0][0], subscription["endpoint"])
        opts = captured[0][1]
        headers = {str(key).lower(): str(value) for key, value in opts["headers"].items()}
        self.assertEqual(headers.get("content-encoding"), "aes128gcm")
        self.assertEqual(headers.get("ttl"), "180")
        self.assertTrue(headers.get("authorization", "").lower().startswith("vapid "))
        self.assertIsInstance(opts["data"], bytes)
        self.assertNotIn(b"important", opts["data"])

    async def test_push_payload_contains_only_allowlisted_source(self):
        import json
        from types import SimpleNamespace
        from unittest.mock import patch
        from app.services.admin_pwa_push_dispatch import _webpush

        await self.enable_sender()
        sent = []
        def provider(**kwargs):
            sent.append(json.loads(kwargs["data"]))
            return SimpleNamespace(status_code=201)
        sources = ("payment", "android", "technical", "bot", "release", "diagnostic")
        with patch("pywebpush.webpush", side_effect=provider):
            for source in sources:
                self.assertEqual(await _webpush(
                    {}, self.settings.ADMIN_PWA_PUSH_VAPID_PRIVATE_KEY,
                    self.settings.ADMIN_PWA_PUSH_VAPID_SUBJECT, source=source), 201)
            for source in ("diagnostic", "payment"):
                self.assertEqual(await _webpush({}, self.settings.ADMIN_PWA_PUSH_VAPID_PRIVATE_KEY,
                    self.settings.ADMIN_PWA_PUSH_VAPID_SUBJECT, source=source, kind="reopened"), 201)
            with self.assertRaises(ValueError):
                await _webpush({}, self.settings.ADMIN_PWA_PUSH_VAPID_PRIVATE_KEY,
                               self.settings.ADMIN_PWA_PUSH_VAPID_SUBJECT, source="secret")
        self.assertEqual(sent, [
            {"kind": "important", "source": source} for source in sources
        ] + [{"kind": "reopened", "source": "diagnostic"}, {"kind": "important", "source": "payment"}])

    async def test_payment_push_takes_priority_over_earlier_feedback(self):
        await self.enable_sender()
        self.assertEqual((await self.post("subscribe",
                                          self.subscription(count=1))).status_code, 200)
        feedback = await self.bot_source()
        self.assertEqual((await self.triage(row_id=feedback,
                                           revision=0)).status_code, 200)
        async with self.sessions() as db:
            await enqueue_automatic_alert(
                db, settings_obj=self.settings, source="payment",
                source_id=self.payment_id, now=datetime.now(timezone.utc))
            await db.commit()
        sent = []
        async def provider(subscription, key, subject, source):
            sent.append(source)
            return 201
        result = await dispatch_batch(self.sessions, settings_obj=self.settings,
                                      limit=1, sender=provider)
        self.assertEqual(result["accepted"], 1, result)
        self.assertEqual(sent, ["payment"])
        async with self.sessions() as db:
            rows = (await db.scalars(select(AdminPwaPushOutbox))).all()
            self.assertEqual({(row.source, row.state) for row in rows},
                             {("payment", "accepted"), ("bot", "pending")})

    async def test_enrolled_canonical_owner_keeps_alerts_after_unlink_but_not_revocation(self):
        await self.enable_sender()
        enrolled = await self.post("subscribe", self.subscription(platform="iphone"))
        self.assertEqual(enrolled.status_code, 200, enrolled.text)
        subscription_id = enrolled.json()["subscription_id"]
        now = datetime.now(timezone.utc)
        self.settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = True
        self.settings.admin_id_list = []
        async with self.sessions() as db:
            async with db.begin():
                owner = await db.get(User, 101)
                owner.telegram_id = None
                db.add(AdminPwaAuthority(user_id=101, role="owner", granted_by_user_id=101,
                                         granted_at=now - timedelta(minutes=1)))
                report = Message(user_id=1, role="assistant", content_type="app_error_context",
                                 content="Synthetic report", created_at=now)
                db.add(report)
                await db.flush()
                for source, record_id in (("payment", self.payment_id), ("technical", report.id)):
                    self.assertEqual(await enqueue_automatic_alert(
                        db, settings_obj=self.settings, source=source, source_id=record_id,
                        now=now,
                    ), 1)
        # Keep a previously enrolled, still eligible device working.
        provider = AsyncMock(return_value=201)
        first = await dispatch_batch(self.sessions, settings_obj=self.settings, now=now,
                                     limit=1, sender=provider)
        self.assertEqual(first["accepted"], 1, first)
        provider.assert_awaited_once()
        self.assertEqual(provider.await_args.args[-1], "payment")

        later = now + timedelta(minutes=2)
        # A stored revocation now disqualifies the device at both enqueue and
        # claim, even if the canonical account later has an allowlisted link.
        self.settings.admin_id_list = [9001]
        async with self.sessions() as db:
            async with db.begin():
                authority = await db.get(AdminPwaAuthority, 101)
                authority.revoked_at = later
                (await db.get(User, 101)).telegram_id = 9001
                self.assertEqual(await enqueue_automatic_alert(
                    db, settings_obj=self.settings, source="payment",
                    source_id=self.payment_id + 1, now=later,
                ), 0)
        provider.reset_mock()
        after = await dispatch_batch(self.sessions, settings_obj=self.settings, now=later,
                                     sender=provider)
        self.assertEqual(after["claimed"], 0, after)
        provider.assert_not_awaited()
        async with self.sessions() as db:
            protected = await db.get(AdminPwaPushSubscription, subscription_id)
            queued = (await db.scalars(select(AdminPwaPushOutbox).where(
                AdminPwaPushOutbox.source == "technical",
            ))).one()
            self.assertIsNone(protected.revoked_at)
            self.assertEqual((queued.state, queued.attempts), ("pending", 0))

    async def test_disabled_or_wrong_key_never_claims_or_sends(self):
        await self.configure()
        device = await self.post("subscribe", self.subscription(count=1))
        self.assertEqual(device.status_code, 200, device.text)
        row_id = await self.bot_source()
        self.assertEqual((await self.triage(row_id=row_id, revision=0)).status_code, 200)
        called = []
        async def fake(*a):
            called.append(a)
            return 201
        self.assertIsNone(sender_config(self.settings))
        self.assertFalse((await dispatch_batch(self.sessions, settings_obj=self.settings,
                                               sender=fake))["enabled"])
        self.settings.ADMIN_PWA_PUSH_SEND_ENABLED = True
        self.assertFalse((await dispatch_batch(self.sessions, settings_obj=self.settings,
                                               sender=fake))["enabled"])
        self.assertEqual(called, [])
        async with self.sessions() as db:
            row = (await db.scalars(select(AdminPwaPushOutbox))).one()
            self.assertEqual((row.state, row.attempts), ("pending", 0))

    async def test_two_apple_devices_delivery_is_source_scoped_at_most_once_per_outbox(self):
        await self.enable_sender()
        i = await self.post("subscribe", self.subscription(count=1, platform="iphone"))
        m = await self.post("subscribe", self.subscription(count=2, platform="mac"))
        self.assertEqual(i.status_code, 200)
        self.assertEqual(m.status_code, 200)
        row_id = await self.bot_source()
        self.assertEqual((await self.triage(row_id=row_id, revision=0)).status_code, 200)
        sent = []
        async def fake(payload, key, subject, source):
            sent.append((payload, key, subject, source))
            return 201
        result = await dispatch_batch(self.sessions, settings_obj=self.settings, limit=10, sender=fake)
        self.assertEqual(result["accepted"], 2, result)
        self.assertEqual(result["claimed"], 2, result)
        self.assertEqual({p["endpoint"] for p,_,_,_ in sent}, {
            "https://web.push.apple.com/synthetic-device-1",
            "https://web.push.apple.com/synthetic-device-2",
        })
        self.assertTrue(all(key == self.settings.ADMIN_PWA_PUSH_VAPID_PRIVATE_KEY for _, key, _, _ in sent))
        self.assertTrue(all(subject == "mailto:ops@example.com" for _, _, subject, _ in sent))
        self.assertEqual({source for _, _, _, source in sent}, {"bot"})
        self.assertNotIn("Student", str(result))
        self.assertNotIn("Student", str(sent))
        self.assertEqual((await dispatch_batch(self.sessions, settings_obj=self.settings,
                                               sender=fake))["claimed"], 0)
        async with self.sessions() as db:
            events = (await db.scalars(select(AdminPwaPushOutbox))).all()
            self.assertEqual({(r.state, r.attempts) for r in events}, {("accepted",1)})

    async def test_410_retires_only_stale_device_and_preserves_mac(self):
        await self.enable_sender()
        i=(await self.post("subscribe",self.subscription(count=1,platform="iphone"))).json()
        m=(await self.post("subscribe",self.subscription(count=2,platform="mac"))).json()
        row_id=await self.bot_source()
        await self.triage(row_id=row_id,revision=0)
        async def provider(subscription,*_):
            return 410 if subscription["endpoint"].endswith("device-1") else 201
        out=await dispatch_batch(self.sessions,settings_obj=self.settings,limit=10,sender=provider)
        self.assertEqual(out["accepted"],1,out)
        self.assertEqual(out["dead"],1,out)
        active=(await self.post("list",{})).json()["subscriptions"]
        self.assertEqual([r["id"] for r in active],[m["subscription_id"]])
        async with self.sessions() as db:
            iphone=await db.get(AdminPwaPushSubscription,i["subscription_id"])
            self.assertIsNotNone(iphone.revoked_at)

    async def test_timeout_retries_bounded_and_not_in_the_same_batch(self):
        await self.enable_sender()
        self.assertEqual((await self.post("subscribe",self.subscription(count=4))).status_code,200)
        row_id=await self.bot_source()
        await self.triage(row_id=row_id,revision=0)
        called=[]
        async def timeout(*_):
            called.append(True)
            raise TimeoutError("private endpoint hidden")
        out=await dispatch_batch(self.sessions,settings_obj=self.settings,limit=10,sender=timeout)
        self.assertEqual(out["retry"],1,out)
        self.assertEqual(len(called),1)
        again=await dispatch_batch(self.sessions,settings_obj=self.settings,limit=10,sender=timeout)
        self.assertEqual(again["claimed"],0,again)
        async with self.sessions() as db:
            entry=(await db.scalars(select(AdminPwaPushOutbox))).one()
            self.assertEqual(entry.attempts,1)
            self.assertIsNotNone(entry.next_attempt_at)
            self.assertEqual(entry.state,"retry")

    async def test_no_push_for_non_actionable_or_cancelled_source(self):
        await self.enable_sender()
        self.assertEqual((await self.post("subscribe",self.subscription(count=5))).status_code,200)
        row_id=await self.bot_source()
        await self.triage(row_id=row_id,revision=0)
        self.assertEqual((await self.triage(row_id=row_id,revision=1,
                                            operation="clear_important")).status_code,200)
        called=[]
        async def provider(*_):
            called.append(1)
            return 201
        out=await dispatch_batch(self.sessions,settings_obj=self.settings,sender=provider)
        self.assertEqual(out["claimed"],0,out)
        self.assertEqual(called,[])
        async with self.sessions() as db:
            entry=(await db.scalars(select(AdminPwaPushOutbox))).one()
            self.assertEqual(entry.state,"cancelled")


@unittest.skipUnless(os.environ.get("ADMIN_PWA_TEST_DATABASE_URL"),
                     "requires disposable PostgreSQL")
class AdminPwaPushDispatchPostgresTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = pg.AdminPwaSettingsPostgresTests.asyncSetUp
    asyncTearDown = pg.AdminPwaSettingsPostgresTests.asyncTearDown
    configure = push_fixtures.AdminPwaApplePushTests.configure
    post = push_fixtures.AdminPwaApplePushTests.post
    subscription = push_fixtures.AdminPwaApplePushTests.subscription
    enable_sender = AdminPwaAppleDeliveryTests.enable_sender

    async def test_locked_owner_defers_claim_without_reserving_device_or_event(self):
        await self.enable_sender()
        enrolled = await self.post("subscribe", self.subscription())
        self.assertEqual(enrolled.status_code, 200, enrolled.text)
        subscription_id = enrolled.json()["subscription_id"]
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            async with db.begin():
                self.assertEqual(await enqueue_automatic_alert(
                    db, settings_obj=self.settings, source="payment",
                    source_id=self.payment_id, now=now,
                ), 1)
        provider = AsyncMock(return_value=201)
        async with self.sessions() as owner:
            async with owner.begin():
                self.assertEqual(await owner.scalar(select(User.id).where(
                    User.id == 101,
                ).with_for_update()), 101)
                output = await asyncio.wait_for(dispatch_batch(
                    self.sessions, settings_obj=self.settings, now=now, sender=provider,
                ), timeout=3)
                self.assertEqual(output["claimed"], 0, output)
                provider.assert_not_awaited()
                row = (await owner.scalars(select(AdminPwaPushOutbox).where(
                    AdminPwaPushOutbox.subscription_id == subscription_id,
                ).with_for_update(nowait=True))).one()
                self.assertEqual((row.state, row.attempts), ("pending", 0))
                device = await owner.scalar(select(AdminPwaPushSubscription).where(
                    AdminPwaPushSubscription.id == subscription_id,
                ).with_for_update(nowait=True))
                self.assertIsNone(device.revoked_at)
        output = await dispatch_batch(self.sessions, settings_obj=self.settings,
                                      now=now, sender=provider)
        self.assertEqual(output["accepted"], 1, output)
        provider.assert_awaited_once()

    async def test_inflight_provider_uses_one_claim_without_holding_owner_lock(self):
        await self.enable_sender()
        enrolled = await self.post("subscribe", self.subscription())
        self.assertEqual(enrolled.status_code, 200, enrolled.text)
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            async with db.begin():
                self.assertEqual(await enqueue_automatic_alert(
                    db, settings_obj=self.settings, source="payment",
                    source_id=self.payment_id, now=now,
                ), 1)
        entered, release = asyncio.Event(), asyncio.Event()

        async def wait_for_release(*args):
            entered.set()
            await asyncio.wait_for(release.wait(), timeout=5)
            return 201

        provider = AsyncMock(side_effect=wait_for_release)
        first = asyncio.create_task(dispatch_batch(
            self.sessions, settings_obj=self.settings, now=now, sender=provider,
        ))
        try:
            await asyncio.wait_for(entered.wait(), timeout=5)
            async with self.sessions() as owner:
                async with owner.begin():
                    self.assertEqual(await owner.scalar(select(User.id).where(
                        User.id == 101,
                    ).with_for_update(nowait=True)), 101)
                    row = (await owner.scalars(select(AdminPwaPushOutbox)
                           .with_for_update(nowait=True))).one()
                    self.assertEqual((row.state, row.attempts), ("leased", 1))
            duplicate = await dispatch_batch(
                self.sessions, settings_obj=self.settings, now=now, sender=provider,
            )
            self.assertEqual(duplicate["claimed"], 0, duplicate)
            provider.assert_awaited_once()
        finally:
            release.set()
            completed = await asyncio.wait_for(first, timeout=5)
        self.assertEqual(completed["accepted"], 1, completed)
