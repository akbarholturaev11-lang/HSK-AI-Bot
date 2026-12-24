"""Security contract for PWA-only OAuth session, no native/Telegram bypass."""

import unittest
import json
import base64
import os
from email.utils import formatdate
from pathlib import Path
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
import sqlalchemy as sa
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.native_oauth import create_native_oauth_router
from app.api.pwa_auth import create_pwa_auth_router
from app.api.course_tracks import create_course_tracks_router
from app.api.miniapp_entitlements import create_miniapp_entitlements_router
from app.api.miniapp_practice import create_miniapp_practice_router
from app.db.base import Base
from app.db.models.desktop import DesktopDevice, DesktopLinkRequest, DesktopSession
from app.db.models.learner_pwa_push import LearnerPwaPushOutbox, LearnerPwaPushSubscription
from app.db.models.account_notice_delivery import AccountNoticeDelivery
from app.db.models.course_user_notification import CourseUserNotification
from app.db.models.course_progress import CourseProgress
from app.db.models.payment import Payment
from app.db.models.smart_reminder import SmartReminderAttempt, SmartReminderConsent, SmartReminderJob, SmartReminderPreference
from app.db.models.conversion_funnel_event import ConversionFunnelEvent
from app.db.models.user import User
from app.db.models.user_identity import UserIdentity
from app.services.desktop_auth_service import DesktopAuthError, DesktopAuthService
from app.services.bot_block_status_service import BotBlockStatusService
from app.services.identity_link_service import IdentityLinkService
from app.services.oidc_verifier import VerifiedIdentity
from app.services.pwa_auth_service import PWA_OAUTH_COOKIE, PWA_SESSION_COOKIE
from app.services.learner_pwa_push import enqueue_event, dispatch_batch
from app.services.payment_notify_service import PaymentNotifyService
from app.services.notification_delivery_service import NotificationDeliveryService, TelegramNotice


ORIGIN = "https://api.example.test"


def settings(**kwargs):
    values = dict(
        PWA_AUTH_ENABLED=True,
        DESKTOP_AUTH_SIGNING_SECRET="pwa-security-test-" + "x" * 48,
        DESKTOP_AUTH_LINK_TTL_SECONDS=600,
        DESKTOP_AUTH_ACCESS_TTL_SECONDS=900,
        DESKTOP_AUTH_REFRESH_TTL_DAYS=30,
        BOT_USERNAME="pomp_test_bot",
        BOT_TOKEN="123456789:AAExampleBotTokenForInitDataSigning1234",
        GOOGLE_OAUTH_ENABLED=True,
        GOOGLE_ANDROID_WEB_CLIENT_ID="111-web.apps.googleusercontent.com",
        GOOGLE_DESKTOP_CLIENT_ID="222-desktop.apps.googleusercontent.com",
        GOOGLE_DESKTOP_CLIENT_SECRET="desktop-secret",
        APPLE_OAUTH_ENABLED=False,
        APPLE_SERVICE_ID="",
        APPLE_TEAM_ID="",
        APPLE_KEY_ID="",
        APPLE_PRIVATE_KEY="",
        OAUTH_REDIRECT_BASE_URL=ORIGIN,
        OAUTH_ID_TOKEN_MAX_AGE_SECONDS=300,
        OAUTH_HTTP_TIMEOUT_SECONDS=8.0,
    )
    values.update(kwargs)
    return SimpleNamespace(**values)


def user(uid, telegram_id):
    return User(
        id=uid, telegram_id=telegram_id, full_name="Existing learner",
        language="uz", level="hsk1", learning_mode="course", voice_mode="none",
        status="free", payment_status="none", question_limit=5,
        questions_used=0, bonus_questions=0, bonus_questions_used=0,
        discount_referral_count=0, discount_eligible=False, discount_used=False,
        daily_practice_streak=0, created_at=datetime.now(timezone.utc),
        last_active_at=datetime.now(timezone.utc),
    )


def identity():
    return VerifiedIdentity(
        provider="google", subject="existing-sub", email="linked@example.test",
        email_verified=True, display_name="Existing learner",
        audience="222-desktop.apps.googleusercontent.com",
    )


class PwaBrowserAuthTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.settings = settings()
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as session:
            session.add(user(1, 1001))
            await session.commit()
            await IdentityLinkService(session, self.settings).link_to_user(identity(), user_id=1)
            await session.commit()
        app = FastAPI()
        app.include_router(create_native_oauth_router(
            session_factory=self.sessions, settings_obj=self.settings
        ))
        self.receipt_bot = SimpleNamespace()
        app.include_router(create_pwa_auth_router(
            session_factory=self.sessions, settings_obj=self.settings,
            bot=self.receipt_bot,
        ))
        app.include_router(create_course_tracks_router(
            session_factory=self.sessions, settings_obj=self.settings
        ))
        app.include_router(create_miniapp_entitlements_router(
            session_factory=self.sessions, settings_obj=self.settings
        ))
        app.include_router(create_miniapp_practice_router(
            session_factory=self.sessions, settings_obj=self.settings
        ))
        self.client = AsyncClient(
            transport=ASGITransport(app=app), base_url=ORIGIN
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.engine.dispose()

    async def test_live_lava_overview_releases_verified_session_sql_before_provider_read(self):
        import httpx
        from sqlalchemy import event
        from app.services.lava.client import LavaClient
        from app.services.lava.config import LavaConfigService,config_from_dict
        from app.services.subscription_miniapp_service import SubscriptionMiniAppService
        from tests.lava_fakes import API_KEY,WEBHOOK_SECRET,OFFER_ID,FakeLava,make_runtime
        await self.callback(await self.begin())
        for key,value in {'LAVA_ENABLED':True,'LAVA_API_KEY':API_KEY,'LAVA_WEBHOOK_SECRET':WEBHOOK_SECRET}.items():
            setattr(self.settings,key,value)
        async with self.sessions() as db:
            await LavaConfigService(db).save(config_from_dict({'checkout_mode':'both','currency':'USD',
                'plans':{'1_month':{'enabled':True,'offer_id':OFFER_ID}}}))
            await db.commit()
        fake=FakeLava();fake.prices['MONTHLY']='12.00';fake.rub_prices={'MONTHLY':'649.00'}
        runtime=make_runtime(self.sessions,fake);runtime.settings=self.settings
        checked=[0]
        def out(*args):checked[0]+=1
        def back(*args):checked[0]-=1
        def provider(request):
            self.assertEqual(checked[0],0,request.url.path)
            return fake.handler(request)
        runtime.client_factory=lambda:LavaClient(api_key=API_KEY,transport=httpx.MockTransport(provider))
        app=FastAPI();app.include_router(create_pwa_auth_router(session_factory=self.sessions,
            settings_obj=self.settings,lava_runtime_getter=lambda:runtime))
        event.listen(self.engine.sync_engine,'checkout',out);event.listen(self.engine.sync_engine,'checkin',back)
        try:
            async with AsyncClient(transport=ASGITransport(app=app),base_url=ORIGIN,cookies=self.client.cookies) as client:
                csrf=(await client.get('/api/v3/pwa-auth/session')).json()['csrf']
                with patch.object(SubscriptionMiniAppService,'overview',new=AsyncMock(return_value={'ok':True,'prices':{}})):
                    response=await client.post('/api/v3/pwa/subscription/overview',
                        headers={'Origin':ORIGIN,'X-HSK-PWA-CSRF':csrf},
                        json={'mode':'subscription','source':'v3_locked_lesson','supports_lava':True,'inline_preview':True})
                self.assertEqual(response.status_code,200,response.text)
                self.assertEqual(response.headers['cache-control'],'no-store')
                self.assertEqual(response.json()['lava']['plans'][0]['amount'],'12.00')
                self.assertEqual(response.json()['lava']['plans_by_currency']['RUB'][0]['amount'],'649.00')
                self.assertEqual(fake.calls,[('GET','/api/v2/products')])
        finally:
            event.remove(self.engine.sync_engine,'checkout',out);event.remove(self.engine.sync_engine,'checkin',back)

    async def test_trial_only_li_embed_requires_actor_and_keeps_guest_frame_prohibition(self):
        route = "/iphone-pwa/onboarding/li"
        anonymous = await self.client.get(route + "?offer=trial&embedded=1")
        self.assertEqual(anonymous.status_code, 401, anonymous.text)
        public = await self.client.get(route + "?embedded=1")
        self.assertEqual(public.headers["x-frame-options"], "DENY")
        self.assertIn("frame-ancestors 'none'", public.headers["content-security-policy"])
        await self.callback(await self.begin())
        for query in ("?offer=trial&offer=trial&embedded=1", "?offer=other&embedded=1"):
            response = await self.client.get(route + query)
            self.assertEqual(response.status_code, 422, response.text)
        embedded = await self.client.get(route + "?offer=trial&embedded=1")
        self.assertEqual(embedded.status_code, 200, embedded.text[:100])
        self.assertEqual(embedded.headers["x-frame-options"], "SAMEORIGIN")
        self.assertIn("frame-ancestors 'self'", embedded.headers["content-security-policy"])
        self.assertIn("default-src 'self'", embedded.headers["content-security-policy"])
        self.assertEqual(embedded.headers["cache-control"], "no-store")
        self.assertNotIn("Existing learner", embedded.text)
        duplicate = await self.client.get(route + "?offer=trial&embedded=1&embedded=1")
        self.assertEqual(duplicate.headers["x-frame-options"], "DENY")
        status = await self.client.get("/api/v3/pwa/onboarding/status")
        self.assertEqual(status.headers["x-hsk-pwa-user-id"], "1")

    async def test_public_li_shell_contains_no_private_user_or_course_access(self):
        route = "/iphone-pwa/onboarding/li"
        anonymous = await self.client.get(route, follow_redirects=False)
        self.assertEqual(anonymous.status_code, 200)
        self.assertEqual(anonymous.headers.get("cache-control"), "no-store")
        self.assertEqual(anonymous.headers.get("x-frame-options"), "DENY")
        self.assertIn("frame-ancestors 'none'", anonymous.headers.get("content-security-policy", ""))
        self.assertIn("li-onboarding-runtime.js?v=", anonymous.text)
        self.assertIn("hsk-character-pack.js?v=", anonymous.text)
        self.assertNotIn("timer=setTimeout(function(){trail.push(screen)", anonymous.text)
        self.assertNotIn("user_id", anonymous.text)
        self.assertEqual((await self.client.get("/api/v3/pwa/onboarding/status")).status_code, 401)
        self.assertEqual((await self.client.post(
            "/api/v3/pwa/onboarding", headers={"Origin": ORIGIN},
            json={"level": "hsk1", "goal": "hsk_exam", "daily_minutes": 10,
                  "start_mode": "continue", "language": "uz",
                  "timezone_offset_minutes": 0},
        )).status_code, 401)
        await self.callback(await self.begin())
        signed = await self.client.get(route)
        self.assertEqual(signed.status_code, 200)
        self.assertEqual(signed.text, anonymous.text)

    async def test_li_resume_hint_requires_same_origin_and_verified_oauth(self):
        path = "/api/v3/pwa/onboarding/li/resume"
        self.assertEqual((await self.client.post(
            path, headers={"Origin": "https://other.test"},
        )).status_code, 403)
        started = await self.client.post(path, headers={"Origin": ORIGIN})
        self.assertEqual(started.status_code, 200, started.text)
        self.assertIn("__Host-hskai-li-resume", started.headers.get("set-cookie", ""))
        # No cookie hint creates a browser login session or entitlements.
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 401)
        await self.callback(await self.begin())
        redirected = await self.client.get("/iphone-pwa", follow_redirects=False)
        self.assertEqual(redirected.status_code, 303)
        self.assertEqual(redirected.headers["location"], "/iphone-pwa/onboarding/li")
        self.assertIn("max-age=0", redirected.headers.get("set-cookie", "").lower())
        return_again = await self.client.get("/iphone-pwa", follow_redirects=False)
        self.assertEqual(return_again.headers["location"], "/iphone-pwa/course")

    async def test_li_public_track_metadata_never_claims_anonymous_hsk3_access(self):
        from app.services.hsk30_feature_service import Hsk30FeatureService
        with (
            patch.object(Hsk30FeatureService, "is_enabled", new_callable=AsyncMock) as enabled,
            patch.object(Hsk30FeatureService, "live_levels", new_callable=AsyncMock) as levels,
        ):
            enabled.return_value = True
            levels.return_value = ["nhsk1", "nhsk2"]
            result = await self.client.get("/api/v3/pwa/onboarding/public-tracks")
            self.assertEqual(result.status_code, 200, result.text)
            payload = result.json()
            self.assertFalse(payload["tracks"]["hsk30"]["access"]["allowed"])
            self.assertEqual(payload["tracks"]["hsk30"]["live_levels"], ["nhsk1", "nhsk2"])
            self.assertNotIn("user_id", payload)
            self.assertNotIn("unlocked_at", str(payload))

    async def test_the_onboarding_reminder_screen_opens_only_with_its_switch_and_a_web_push(self):
        from datetime import datetime, timezone
        from app.db.models.course_miniapp_profile import CourseMiniAppProfile

        guest, signed = "/api/v3/pwa/onboarding/public-tracks", "/api/v3/pwa/onboarding/status"

        async def opened(path):
            return (await self.client.get(path)).json().get("optin")

        await self.callback(await self.begin())
        for path in (guest, signed):
            self.assertIsNone(await opened(path))
        self.settings.COURSE_REMINDER_OPTIN_ENABLED = True
        for path in (guest, signed):
            self.assertIsNone(await opened(path), "nothing could be sent, so nothing is asked")
        with patch("app.services.learner_pwa_push.subscription_config", return_value=("key", None)):
            for path in (guest, signed):
                self.assertIs(await opened(path), True)
            self.settings.COURSE_REMINDER_OPTIN_ENABLED = False
            self.settings.COURSE_REMINDER_OPTIN_ALLOWLIST = "1"
            self.assertIsNone(await opened(guest))
            self.assertIs(await opened(signed), True)
            async with self.sessions() as db:
                db.add(CourseMiniAppProfile(user_id=1, onboarding_completed_at=datetime.now(timezone.utc)))
                await db.commit()
            self.assertIsNone(await opened(signed))

    async def test_browser_trial_status_uses_verified_user_and_risk_without_grant(self):
        from app.services.pro_trial_service import ProTrialService
        from app.services.trial_risk_service import TrialRiskService

        path = "/api/v3/pwa/trial/status"
        self.assertEqual((await self.client.get(path)).status_code, 401)
        await self.callback(await self.begin())
        with (
            patch.object(ProTrialService, "eligibility", new_callable=AsyncMock) as eligibility,
            patch.object(TrialRiskService, "analyze", new_callable=AsyncMock) as analyze,
            patch.object(TrialRiskService, "evaluate") as evaluate,
        ):
            eligibility.return_value = {"eligible": True, "reason": "", "days": 7}
            analyze.return_value = SimpleNamespace()
            evaluate.return_value = SimpleNamespace(denied=False)
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()["trial"]["eligible"])
            self.assertEqual(response.headers["x-hsk-pwa-user-id"], "1")
            self.assertEqual(eligibility.await_args.args[0].id, 1)
            self.assertEqual(analyze.await_args.kwargs["client"], "iphone_pwa")
            evaluate.return_value = SimpleNamespace(denied=True)
            denied = await self.client.get(path)
            self.assertEqual(denied.status_code, 200)
            self.assertFalse(denied.json()["trial"]["eligible"])
        # Signed Telegram initData can never substitute for PWA browser auth.
        mixed = await self.client.get(path, headers={"X-Telegram-Init-Data": "fake"})
        self.assertEqual(mixed.status_code, 422)

    async def test_browser_trial_status_only_confirms_real_active_entitlement(self):
        from app.services.pro_trial_service import ProTrialService
        path = "/api/v3/pwa/trial/status"
        self.assertEqual((await self.client.get(path)).status_code, 401)
        await self.callback(await self.begin())
        stamp = datetime.now(timezone.utc)
        async with self.sessions() as session:
            actor = await session.get(User, 1)
            actor.trial_used = True
            actor.pro_trial_started_at = stamp - timedelta(hours=2)
            actor.pro_trial_ends_at = stamp + timedelta(days=6)
            actor.pro_trial_revoked_at = None
            await session.commit()
        with patch.object(ProTrialService, "eligibility", new_callable=AsyncMock) as eligibility:
            eligibility.return_value = {"eligible": False, "reason": "trial_already_used", "days": 7}
            verified = await self.client.get(path)
            self.assertEqual(verified.status_code, 200, verified.text)
            info = verified.json()["trial"]
            self.assertFalse(info["eligible"])
            self.assertTrue(info["active"])
            self.assertEqual(info["ends_at"], (stamp + timedelta(days=6)).isoformat())
            self.assertEqual(verified.headers["cache-control"], "no-store")
            # Revoked, expired or paid conversions cannot be mistaken for an
            # active seven-day trial even when trial_used is still true.
            async with self.sessions() as session:
                actor = await session.get(User, 1)
                actor.pro_trial_revoked_at = stamp
                await session.commit()
            revoked = (await self.client.get(path)).json()["trial"]
            self.assertFalse(revoked["active"])
            self.assertIsNone(revoked["ends_at"])
            # Trial-used and an historical expiry date also cannot fabricate
            # Pro status on the browser after a successful or failed payment.
            async with self.sessions() as session:
                actor = await session.get(User, 1)
                actor.pro_trial_revoked_at = None
                actor.pro_trial_ends_at = stamp - timedelta(hours=1)
                await session.commit()
            expired = (await self.client.get(path)).json()["trial"]
            self.assertFalse(expired["active"])
            self.assertIsNone(expired["ends_at"])

    async def test_browser_trial_start_requires_same_origin_csrf_and_real_server_result(self):
        from app.services.pro_trial_service import ProTrialService
        from app.services.trial_risk_service import TrialRiskService

        path = "/api/v3/pwa/trial/start"
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN},
        )).status_code, 401)
        await self.callback(await self.begin())
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            path, headers={"Origin": "https://malicious.test",
                           "X-HSK-PWA-CSRF": csrf},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
                           "X-Telegram-Init-Data": "fake"},
        )).status_code, 422)
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        with (
            patch.object(TrialRiskService, "analyze", new_callable=AsyncMock) as analyze,
            patch.object(TrialRiskService, "evaluate") as evaluate,
            patch.object(TrialRiskService, "record_started",
                         new_callable=AsyncMock) as recorded,
            patch.object(ProTrialService, "start", new_callable=AsyncMock) as start,
        ):
            analyze.return_value = SimpleNamespace()
            evaluate.return_value = SimpleNamespace(denied=True)
            refused = await self.client.post(path, headers=headers)
            self.assertEqual(refused.status_code, 409)
            start.assert_not_awaited()
            recorded.assert_not_awaited()

            evaluate.return_value = SimpleNamespace(denied=False)
            start.return_value = {"ok": False, "error": "trial_already_used"}
            used = await self.client.post(path, headers=headers)
            self.assertEqual(used.status_code, 409)
            recorded.assert_not_awaited()

            start.return_value = {"ok": True, "days": 7,
                                  "ends_at": "2026-11-15T10:00:00+00:00"}
            approved = await self.client.post(path, headers=headers)
            self.assertEqual(approved.status_code, 200, approved.text)
            self.assertTrue(approved.json()["ok"])
            self.assertEqual(start.await_args.args[0].id, 1)
            self.assertEqual(start.await_args.kwargs["source"], "pwa_onboarding")
            recorded.assert_awaited_once()

    async def test_inline_preview_never_counts_fake_checkout(self):
        # Price discovery must not inflate paid-conversion metrics, including
        # on a repeat overview after accepting an exit discount.
        await self.callback(await self.begin())
        info = (await self.client.get("/api/v3/pwa-auth/session")).json()
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": info["csrf"]}
        overview = {
            "source":"v3_locked_lesson",
            "mode":"subscription","plan":"1_month",
            "supports_lava":False,"attempt_id":"inline-qa-preview",
            "inline_preview":True,
        }
        with patch(
            "app.services.subscription_miniapp_service.SubscriptionMiniAppService.overview",
            new=AsyncMock(return_value={"ok": True, "mode": "subscription"})
        ), patch(
            "app.services.conversion_funnel_service.ConversionFunnelService.record",
            new=AsyncMock(return_value=True)
        ) as recorded:
            a=await self.client.post("/api/v3/pwa/subscription/overview",
                                      json=overview,headers=headers)
            self.assertEqual(a.status_code,200,a.text)
            b=await self.client.post("/api/v3/pwa/subscription/overview",
                                      json={**overview,"mode":"exit_discount"},
                                      headers=headers)
            self.assertEqual(b.status_code,200,b.text)
            recorded.assert_not_awaited()
            c=await self.client.post("/api/v3/pwa/subscription/overview",
                                      json={**overview,"inline_preview":False},
                                      headers=headers)
            self.assertEqual(c.status_code,200,c.text)
            self.assertEqual(recorded.await_count,1)

    async def test_inline_learning_pro_uses_canonical_access_and_pending_status(self):
        await self.callback(await self.begin())
        session_info = (await self.client.get("/api/v3/pwa-auth/session")).json()
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": session_info["csrf"]}
        url = "/api/v3/pwa/subscription/overview"
        request = {
            "source": "v3_mistake_review", "mode": "subscription", "inline_preview": True,
        }
        with patch(
            "app.services.subscription_miniapp_service.SubscriptionMiniAppService.overview",
            new=AsyncMock(side_effect=lambda *a, **k: {"ok": True}),
        ):
            for overrides in ({"source": "profile"}, {"mode": "exit_discount"}):
                response = await self.client.post(url, headers=headers, json={**request, **overrides})
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("learning_pro_eligible", response.json())

        now = datetime.now(timezone.utc)
        states = (
            ("free", {}, False, True),
            ("expired", {"status": "expired"}, False, True),
            ("trial", {"pro_trial_ends_at": now + timedelta(days=1)}, False, False),
            ("paid", {"status": "active", "payment_status": "approved",
                      "end_date": now + timedelta(days=1)}, False, False),
            ("temporary", {"status": "active", "end_date": now + timedelta(days=1)}, False, False),
            ("pending", {}, True, False),
            ("blocked", {"status": "blocked"}, False, False),
        )
        for name, values, pending, expected in states:
            with self.subTest(name=name):
                async with self.sessions() as db:
                    actor = await db.get(User, 1)
                    actor.status = "free"
                    actor.payment_status = "none"
                    actor.end_date = None
                    actor.pro_trial_ends_at = None
                    for key, value in values.items():
                        setattr(actor, key, value)
                    await db.commit()

                payload = {"ok": True, "pending_payment": {"status": "pending"} if pending else None}
                with patch(
                    "app.services.subscription_miniapp_service.SubscriptionMiniAppService.overview",
                    new=AsyncMock(return_value=payload),
                ):
                    response = await self.client.post(url, headers=headers, json=request)
                if name == "blocked":
                    self.assertEqual(response.status_code, 401)
                    self.assertNotIn("learning_pro_eligible", response.json())
                    continue
                self.assertEqual(response.status_code, 200)
                self.assertIs(response.json()["learning_pro_eligible"], expected)
                self.assertEqual(response.headers["cache-control"], "no-store")


    async def test_inline_pro_analytics_is_authenticated_and_deduplicated(self):
        path = "/api/v3/pwa/subscription/inline-event"
        event = {
            "event": "pwa_pro_opened",
            "source": "v3_locked_lesson",
            "attempt_id": "inline-qa-123",
            "event_id": "inline-qa-123:1",
            "plan_type": "1_month",
            "method": None,
        }
        self.assertEqual((await self.client.post(path, json=event,
                         headers={"Origin": ORIGIN})).status_code, 401)
        await self.callback(await self.begin())
        a = (await self.client.get("/api/v3/pwa-auth/session")).json()
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": a["csrf"]}
        self.assertEqual((await self.client.post(path,json=event,
                         headers={"Origin":"https://attacker.invalid",
                         "X-HSK-PWA-CSRF":a["csrf"]})).status_code,403)
        for invalid in (
            {**event, "event": "pwa_pro_checkout_paid"},
            {**event, "event_id": "from-another-attempt:1"},
            {**event, "source": "v3_fake"},
            {**event, "user_id": 1000},
        ):
            self.assertEqual((await self.client.post(path,json=invalid,
                             headers=headers)).status_code, 422)
        first = await self.client.post(path,json=event,headers=headers)
        self.assertEqual(first.status_code,200,first.text)
        self.assertTrue(first.json()["recorded"])
        second = await self.client.post(path,json=event,headers=headers)
        self.assertEqual(second.status_code,200,second.text)
        self.assertFalse(second.json()["recorded"])
        ten_day = {**event, "event": "pwa_pro_plan_selected", "event_id": "inline-qa-123:10",
                   "plan_type": "10_days", "method": "manual"}
        result = await self.client.post(path, json=ten_day, headers=headers)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertTrue(result.json()["recorded"])
        async with self.sessions() as db:
            row = (await db.execute(sa.select(ConversionFunnelEvent).where(
                ConversionFunnelEvent.event_name == "pwa_pro_plan_selected",
                ConversionFunnelEvent.user_id == 1,
            ))).scalar_one()
            self.assertEqual(json.loads(row.payload_json)["plan_type"], "10_days")
        next_event = {**event,"event_id":"inline-qa-123:2"}
        self.assertTrue((await self.client.post(
            path,json=next_event,headers=headers)).json()["recorded"])
        async with self.sessions() as db:
            found = (await db.execute(sa.select(ConversionFunnelEvent).where(
                ConversionFunnelEvent.event_name=="pwa_pro_opened",
                ConversionFunnelEvent.user_id==1,
            ))).scalars().all()
            self.assertEqual(len(found),2)
            self.assertTrue(all(row.source=="v3_locked_lesson" for row in found))

    async def test_pwa_exit_offer_requires_session_csrf_and_origin(self):
        path = "/api/v3/pwa/subscription/exit-offer"
        payload = {"action": "view", "source": "v3_locked_lesson"}
        unauthorized = await self.client.post(path, json=payload, headers={"Origin": ORIGIN})
        self.assertEqual(unauthorized.status_code, 401)
        await self.callback(await self.begin())
        actor = (await self.client.get("/api/v3/pwa-auth/session")).json()
        no_csrf = await self.client.post(path, json=payload, headers={"Origin": ORIGIN})
        self.assertEqual(no_csrf.status_code, 403)
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": actor["csrf"]}
        wrong_origin = await self.client.post(
            path, json=payload,
            headers={"Origin": "https://attacker.invalid", "X-HSK-PWA-CSRF": actor["csrf"]},
        )
        self.assertEqual(wrong_origin.status_code, 403)
        for invalid in ({"action": "fake"}, {"action": "claim", "user_id": 1}, {}):
            bad = await self.client.post(path, json=invalid, headers=headers)
            self.assertEqual(bad.status_code, 422)
        valid = await self.client.post(path, json=payload, headers=headers)
        self.assertEqual(valid.status_code, 200, valid.text)
        self.assertEqual(valid.headers["cache-control"], "no-store")
        # Sales are disabled in this isolated PWA auth fixture.
        self.assertFalse(valid.json()["available"])

    async def begin(self):
        response = await self.client.post(
            "/api/v3/pwa-auth/start", headers={"Origin": ORIGIN},
            json={"provider": "google", "language": "uz"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn(PWA_OAUTH_COOKIE, response.cookies)
        self.assertNotIn("polling_secret", response.json())
        state = parse_qs(urlparse(response.json()["authorize_url"]).query)["state"][0]
        return state

    async def callback(self, state, client=None):
        from app.services import google_auth
        with patch.object(google_auth, "exchange_code", return_value="google-id-token"), patch.object(
            google_auth, "verify_desktop_id_token", return_value=identity(),
        ):
            return await (client or self.client).get(
                "/api/v3/native-auth/oauth/callback/google",
                params={"state": state, "code": "auth-code"},
            )

    async def test_public_offer_survives_login_and_required_onboarding_once(self):
        from datetime import datetime, timezone
        from app.db.models.course_miniapp_profile import CourseMiniAppProfile

        guest = await self.client.get("/iphone-pwa?lang=uz&intent=pro&return_url=https://invalid.example")
        self.assertIn("HttpOnly", guest.headers["set-cookie"])
        self.assertIn("Secure", guest.headers["set-cookie"])
        await self.callback(await self.begin())
        pending = await self.client.get("/iphone-pwa")
        self.assertEqual(pending.headers["location"], "/iphone-pwa/onboarding/li")
        status = await self.client.get("/api/v3/pwa/onboarding/status")
        self.assertTrue(status.json()["resume_subscription"])
        async with self.sessions() as db:
            db.add(CourseMiniAppProfile(user_id=1, onboarding_completed_at=datetime.now(timezone.utc)))
            await db.commit()
        resumed = await self.client.get("/iphone-pwa/course")
        self.assertEqual(resumed.headers["location"], "/iphone-pwa/checkout")
        self.assertNotIn("__Host-hskai-pwa-purpose", self.client.cookies)
        for query, target in (
            ("", "/iphone-pwa/course"),
            ("?intent=trial", "/iphone-pwa/onboarding/li?offer=trial"),
            ("?intent=pro", "/iphone-pwa/checkout"),
            ("?intent=pro&intent=trial", "/iphone-pwa/course"),
            ("?intent=https://invalid.example", "/iphone-pwa/course"),
        ):
            response = await self.client.get("/iphone-pwa" + query)
            self.assertEqual(response.headers["location"], target)
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).json()["user_id"], 1)

    async def test_the_course_page_marks_the_browser_only_for_friend_links(self):
        from app.db.models.course_miniapp_profile import CourseMiniAppProfile

        await self.callback(await self.begin())
        async with self.sessions() as db:
            db.add(CourseMiniAppProfile(user_id=1, onboarding_completed_at=datetime.now(timezone.utc)))
            await db.commit()
        closed = await self.client.get("/iphone-pwa/course")
        self.assertEqual((closed.status_code, closed.headers.get("set-cookie")), (200, None))
        with patch.object(self.settings, "COURSE_FRIENDS_ENABLED", True, create=True):
            marked = (await self.client.get("/iphone-pwa/course")).headers["set-cookie"]
        self.assertTrue(marked.startswith("__Host-hskai-known=1; HttpOnly; Max-Age=31536000; Path=/;"))
        self.assertIn("Secure", marked)

    async def test_cancelled_public_offer_is_not_resumed(self):
        await self.client.get("/iphone-pwa?intent=trial")
        await self.client.get("/iphone-pwa?auth=cancelled")
        await self.callback(await self.begin())
        self.assertEqual((await self.client.get("/iphone-pwa")).headers["location"], "/iphone-pwa/course")

    async def test_pwa_course_goal_is_saved_to_verified_canonical_profile(self):
        from app.db.models.course_miniapp_profile import CourseMiniAppProfile

        path = "/api/v3/pwa/preferences"
        payload = {"daily_goal_xp": 80}
        response = await self.client.post(path, headers={"Origin": ORIGIN}, json=payload)
        self.assertEqual(response.status_code, 401)
        await self.callback(await self.begin())
        actor = (await self.client.get("/api/v3/pwa-auth/session")).json()
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": actor["csrf"]}
        response = await self.client.post(path, headers={"Origin": ORIGIN}, json=payload)
        self.assertEqual(response.status_code, 403)
        response = await self.client.post(path, headers={**headers, "Origin": "https://other.test"}, json=payload)
        self.assertEqual(response.status_code, 403)
        for invalid in ({"daily_goal_xp": 501}, {**payload, "user_id": 2}, {**payload, "initData": ""}):
            response = await self.client.post(path, headers=headers, json=invalid)
            self.assertEqual(response.status_code, 422, response.text)
        response = await self.client.post(path, headers=headers, json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["profile"]["daily_goal_xp"], 80)
        async with self.sessions() as db:
            profile = (await db.scalars(select(CourseMiniAppProfile))).one()
            self.assertEqual(profile.user_id, actor["user_id"])
            self.assertEqual(profile.daily_goal_xp, 80)

    async def test_pwa_year_review_is_the_verified_owners_and_read_only(self):
        """ALR-19: the browser reads only its signed-in owner's review."""
        from datetime import date
        from unittest.mock import patch

        from app.services.course_gamification_service import CourseGamificationService

        path = "/api/v3/pwa/year-review"
        self.assertEqual((await self.client.post(path, headers={"Origin": ORIGIN}, json={})).status_code, 401)
        await self.callback(await self.begin())
        actor = (await self.client.get("/api/v3/pwa-auth/session")).json()
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": actor["csrf"]}
        for invalid_headers, expected in (
            ({"Origin": ORIGIN}, 403),
            ({**headers, "Origin": "https://other.test"}, 403),
            ({**headers, "X-Telegram-Init-Data": "forged"}, 422),
        ):
            self.assertEqual((await self.client.post(path, headers=invalid_headers, json={})).status_code, expected)
        with patch.object(CourseGamificationService, "_local_day", return_value=date(2026, 7, 1)):
            outside = await self.client.post(path, headers=headers, json={})
        # ALR-30: the review window is 20 – 31 December (gone at 00:00 on 1 January).
        with patch.object(CourseGamificationService, "_local_day", return_value=date(2026, 12, 28)):
            inside = await self.client.post(path, headers=headers, json={})
        self.assertEqual((outside.status_code, outside.json()), (200, {"ok": True, "review": None}))
        self.assertEqual(inside.status_code, 200, inside.text)
        review = inside.json()["review"]
        self.assertEqual((review["key"], review["days"], review["xp"]), ("year:2026", 0, 0))

    async def test_pwa_streak_month_is_the_verified_owners(self):
        from datetime import date
        from unittest.mock import patch

        from app.services.course_gamification_service import CourseGamificationService

        path = "/api/v3/pwa/streak/month"
        self.assertEqual((await self.client.post(path, headers={"Origin": ORIGIN}, json={})).status_code, 401)
        await self.callback(await self.begin())
        actor = (await self.client.get("/api/v3/pwa-auth/session")).json()
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": actor["csrf"]}
        self.assertEqual((await self.client.post(path, headers=headers, json={})).status_code, 404)
        with patch.object(self.settings, "COURSE_STREAK_JOURNEY_ENABLED", True, create=True), \
                patch.object(CourseGamificationService, "_local_day", return_value=date(2026, 12, 21)):
            for invalid, body, expected in (
                ({"Origin": ORIGIN}, {}, 403), ({**headers, "Origin": "https://other.test"}, {}, 403),
                ({**headers, "X-Telegram-Init-Data": "forged"}, {}, 422),
                (headers, {"month": "2027-01"}, 422), (headers, {"month": "x"}, 422), (headers, {"user_id": 2}, 422),
            ):
                self.assertEqual((await self.client.post(path, headers=invalid, json=body)).status_code, expected, body)
            month = await self.client.post(path, headers=headers, json={"month": "2026-11"})
        self.assertEqual((month.status_code, month.json()["month"]["month"], month.json()["month"]["studied"]),
                         (200, "2026-11", []))

    async def test_pwa_streak_target_persistence_owner_guards_and_failed_write(self):
        from app.db.models.course_miniapp_profile import CourseMiniAppProfile
        from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
        from sqlalchemy.ext.asyncio import AsyncSession

        path = "/api/v3/pwa/preferences"
        payload = {"streak_target_days": 14}
        self.assertEqual((await self.client.post(path, headers={"Origin": ORIGIN}, json=payload)).status_code, 401)
        await self.callback(await self.begin())
        actor = (await self.client.get("/api/v3/pwa-auth/session")).json()
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": actor["csrf"]}
        async with self.sessions() as db:
            db.add(user(2, None))
            owner = await CourseMiniAppProfileService(db).get_or_create(actor["user_id"])
            owner.streak_target_days = 7
            owner.xp_total = 137
            owner.current_streak = 3
            owner.daily_plan_key = "preserved-plan"
            owner.daily_plan_json = '[]'
            other = await CourseMiniAppProfileService(db).get_or_create(2)
            other.streak_target_days = 50
            await db.commit()
        for invalid_headers, expected in (
            ({"Origin": ORIGIN}, 403),
            ({**headers, "Origin": "https://other.test"}, 403),
            ({**headers, "X-HSK-PWA-CSRF": "invalid"}, 403),
            ({**headers, "X-Telegram-Init-Data": "forged"}, 422),
        ):
            self.assertEqual((await self.client.post(path, headers=invalid_headers, json=payload)).status_code, expected)
        for invalid in ({"streak_target_days": 99}, {"streak_target_days": "14"},
                        {**payload, "user_id": 2}, {**payload, "initData": "forged"}):
            self.assertEqual((await self.client.post(path, headers=headers, json=invalid)).status_code, 422)
        for days in (7, 14, 30, 50):
            response = await self.client.post(path, headers=headers, json={"streak_target_days": days})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(response.json()["profile"]["streak_target_days"], days)
            # A new DB session exercises the same read serializer used by map.
            async with self.sessions() as db:
                owner = await db.get(CourseMiniAppProfile, actor["user_id"])
                self.assertEqual(CourseMiniAppProfileService.study_setup(owner)["streak_target_days"], days)
                self.assertEqual((owner.xp_total, owner.current_streak, owner.daily_plan_key), (137, 3, "preserved-plan"))
                self.assertEqual((await db.get(CourseMiniAppProfile, 2)).streak_target_days, 50)
        with patch.object(AsyncSession, "commit", new=AsyncMock(side_effect=RuntimeError("isolated write failure"))):
            failed = await self.client.post(path, headers=headers, json={"streak_target_days": 14})
        self.assertEqual(failed.status_code, 503, failed.text)
        self.assertFalse(failed.json()["ok"])
        async with self.sessions() as db:
            self.assertEqual((await db.get(CourseMiniAppProfile, actor["user_id"])).streak_target_days, 50)

    async def test_li_entry_release_switch_is_disabled_by_default_and_guest_only(self):
        # The release switch changes only the unauthenticated entry URL.
        # Never trust an unsigned cookie and never alter returning sessions.
        path = "/iphone-pwa"
        legacy = await self.client.get(path, follow_redirects=False)
        self.assertEqual(legacy.status_code, 200)  # default OFF
        self.settings.PWA_LI_ONBOARDING_ENTRY_ENABLED = True
        guest = await self.client.get(path, follow_redirects=False)
        self.assertEqual(guest.status_code, 303)
        self.assertEqual(guest.headers["location"], "/iphone-pwa/onboarding/li")
        translated = await self.client.get(
            "/iphone-pwa?lang=ru&utm_source=instagram&source=download&ref=secret&request=abcdef",
            follow_redirects=False,
        )
        self.assertEqual(translated.status_code, 303)
        self.assertEqual(
            translated.headers["location"],
            "/iphone-pwa/onboarding/li?lang=ru&utm_source=instagram&source=download",
        )
        duplicate = await self.client.get(
            "/iphone-pwa?lang=tj&utm_source=a&utm_source=b",
            follow_redirects=False,
        )
        self.assertEqual(duplicate.headers["location"], "/iphone-pwa/onboarding/li?lang=tj")
        invalid = await self.client.get("/iphone-pwa?lang=%3Cscript%3E", follow_redirects=False)
        self.assertEqual(invalid.headers["location"], "/iphone-pwa/onboarding/li")
        self.assertEqual(guest.headers["cache-control"], "no-store")
        self.assertEqual(guest.headers["referrer-policy"], "no-referrer")
        public_shell = await self.client.get(guest.headers["location"])
        self.assertEqual(public_shell.status_code, 200)
        self.assertNotIn("user_id", public_shell.text)
        self.assertEqual(
            (await self.client.get("/api/v3/pwa/onboarding/status")).status_code, 401
        )
        self.client.cookies.set(PWA_SESSION_COOKIE, "forged-session")
        forged = await self.client.get(path, follow_redirects=False)
        self.assertEqual(forged.headers["location"], "/iphone-pwa/onboarding/li")
        self.client.cookies.clear()
        await self.callback(await self.begin())
        signed = await self.client.get(path, follow_redirects=False)
        self.assertEqual(signed.status_code, 303)
        self.assertEqual(signed.headers["location"], "/iphone-pwa/course")
        self.settings.PWA_AUTH_ENABLED = False
        disabled = await self.client.get(path, follow_redirects=False)
        self.assertEqual(disabled.status_code, 503)
        self.assertEqual(disabled.json()["error"], "pwa_auth_unavailable")

    async def test_explicit_telegram_login_bypasses_guest_li_redirect_without_auth_bypass(self):
        # The guest Li entry is ON, yet its Telegram button must reach the
        # original browser-bound Telegram approval and polling screen.
        self.settings.PWA_LI_ONBOARDING_ENTRY_ENABLED = True
        path = "/iphone-pwa"
        self.assertEqual(
            (await self.client.get(path, follow_redirects=False)).status_code, 303
        )
        login = await self.client.get(path, params={"login": "1", "lang": "ru"},
                                      follow_redirects=False)
        self.assertEqual(login.status_code, 200)
        self.assertIn('data-provider="telegram"', login.text)
        self.assertIn("no-store", login.headers["cache-control"])
        self.assertEqual((await self.client.get(path, params={"login": "0"},
                         follow_redirects=False)).headers["location"],
                         "/iphone-pwa/onboarding/li")
        self.client.cookies.set(PWA_SESSION_COOKIE, "forged-session")
        self.assertEqual((await self.client.get(path, params={"login": "1"},
                         follow_redirects=False)).status_code, 200)
        self.client.cookies.clear()
        await self.callback(await self.begin())
        signed = await self.client.get(path, params={"login": "1"},
                                       follow_redirects=False)
        self.assertEqual(signed.status_code, 303)
        self.assertEqual(signed.headers["location"], "/iphone-pwa/course")
        self.settings.PWA_AUTH_ENABLED = False
        disabled = await self.client.get(path, params={"login": "1"},
                                         follow_redirects=False)
        self.assertEqual(disabled.status_code, 503)

    async def test_home_screen_entry_skips_login_only_for_verified_browser(self):
        self.assertEqual((await self.client.get("/iphone-pwa")).status_code, 200)
        self.client.cookies.set(PWA_SESSION_COOKIE, "unverified-browser-cookie" * 3)
        self.assertEqual((await self.client.get("/iphone-pwa")).status_code, 200)
        self.client.cookies.clear()
        state = await self.begin()
        await self.callback(state)
        response = await self.client.get("/iphone-pwa", follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/iphone-pwa/course")
        self.assertIn("no-store", response.headers["cache-control"])

    async def test_only_authenticated_embedded_checkout_allows_same_origin_frame(self):
        path = "/iphone-pwa/checkout"
        response = await self.client.get(path, params={"embedded": "1"}, follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/iphone-pwa")
        state = await self.begin()
        await self.callback(state)
        for embedded, frame_options, ancestors in (
            ("0", "DENY", "frame-ancestors 'none'"),
            ("1", "SAMEORIGIN", "frame-ancestors 'self'"),
        ):
            response = await self.client.get(path, params={"embedded": embedded})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["x-frame-options"], frame_options)
            self.assertEqual(response.headers["content-security-policy"], ancestors)
            # Authorized HTML shells revalidate (ETag) instead of re-downloading.
            self.assertEqual(response.headers.get("cache-control"), "private, no-cache")
            self.assertTrue(response.headers.get("etag", "").startswith('W/"'))
            # Task 2.12: the course's checkout cover goes at this page's first
            # paint, through the layers' existing signal, last before </body>.
            self.assertIn("r.layerPainted(window)})})}catch(e){}})();</script></body>", response.text)
            # The PWA checkout sets `tg` to null, so it loads no Telegram SDK.
            self.assertNotIn("telegram-web-app.js", response.text)
            self.assertIn('const tg=PWA_CHECKOUT_HOST?null:(TG_CHECKOUT_EMBEDDED?TG_CHECKOUT_PARENT.Telegram?.WebApp:window.Telegram?.WebApp);', response.text)
        # Telegram's own checkout keeps its bytes, the SDK included.
        source = (Path("app/static") / "subscription.html").read_text(encoding="utf-8")
        self.assertNotIn("layerPainted", source)
        self.assertEqual(source.count('<script src="/assets/telegram-web-app.js?v=20261019-1"></script>'), 1)

    async def test_practice_frames_require_verified_actor_and_allow_only_same_origin(self):
        for feature in ("recognition", "pronunciation", "memorize", "test", "mistakes"):
            response = await self.client.get(f"/iphone-pwa/practice/{feature}?embedded=1")
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.headers["location"], "/iphone-pwa")
        state = await self.begin()
        await self.callback(state)
        for feature in ("recognition", "pronunciation", "memorize", "test", "mistakes"):
            with self.subTest(feature=feature):
                path = f"/iphone-pwa/practice/{feature}"
                for query, frame_options, ancestors in (
                    ("", "DENY", "frame-ancestors 'none'"),
                    ("?embedded=1", "SAMEORIGIN", "frame-ancestors 'self'"),
                    ("?embedded=1&embedded=1", "DENY", "frame-ancestors 'none'"),
                ):
                    response = await self.client.get(path + query)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers["x-frame-options"], frame_options)
                    self.assertEqual(response.headers["content-security-policy"], ancestors)
                    # Authorized HTML shells revalidate (ETag) instead of re-downloading.
                    self.assertEqual(response.headers.get("cache-control"), "private, no-cache")
                    self.assertTrue(response.headers.get("etag", "").startswith('W/"'))

    async def test_course_shell_revalidates_with_etag_only_for_a_verified_session(self):
        path = "/iphone-pwa/course"
        state = await self.begin()
        await self.callback(state)
        first = await self.client.get(path)
        self.assertEqual(first.status_code, 200)
        etag = first.headers["etag"]
        again = await self.client.get(path, headers={"If-None-Match": etag})
        self.assertEqual(again.status_code, 304)
        self.assertEqual(again.content, b"")
        self.assertEqual(again.headers["etag"], etag)
        self.assertEqual(again.headers["cache-control"], "private, no-cache")
        self.assertEqual(again.headers["x-frame-options"], "DENY")
        # Task 2.10: pull-to-refresh compares this date with the running page's
        # document.lastModified; the newest of the page and its injected guide
        # and subscription catalog.
        sources = ["app/static/course-v3.html", "app/static/course_v3_data/li-onboarding-install.js",
                   "app/static/course_v3_data/hsk-li-onboarding-i18n.js",
                   "app/static/course_v3_data/li-onboarding-install.css",
                   "app/static/course_v3_data/hsk-miniapp-i18n.js"]
        modified = formatdate(max(os.stat(name).st_mtime for name in sources), usegmt=True)
        self.assertEqual(first.headers["last-modified"], modified)
        self.assertEqual(again.headers["last-modified"], modified)
        changed = await self.client.get(path, headers={"If-None-Match": 'W/"other"'})
        self.assertEqual(changed.status_code, 200)
        # Without a session the cached validator never yields the shell.
        self.client.cookies.clear()
        anonymous = await self.client.get(path, headers={"If-None-Match": etag},
                                          follow_redirects=False)
        self.assertEqual(anonymous.status_code, 303)
        self.assertEqual(anonymous.headers["location"], "/iphone-pwa")

    async def test_dictionary_and_phrases_are_served_inside_the_worker_scope(self):
        for path, marker in (("/iphone-pwa/dictionary", "hsk-extra.js"),
                             ("/iphone-pwa/phrases", 'backButton.id = "back"')):
            with self.subTest(path=path):
                page = await self.client.get(path, params={"embedded": "1"})
                self.assertEqual(page.status_code, 200)
                self.assertIn(marker, page.text)
                self.assertNotIn("telegram.org", page.text)
                # Task 2.4: no parser-blocking SDK on the PWA path, and the
                # first-paint signal for the course cover right before </body>.
                self.assertNotIn("telegram-web-app.js", page.text)
                self.assertIn("r.layerPainted(window)})})}catch(e){}})();</script></body>", page.text)
                self.assertEqual(page.headers["cache-control"], "private, no-cache")
                self.assertEqual(page.headers["x-frame-options"], "SAMEORIGIN")
                self.assertEqual(page.headers["content-security-policy"], "frame-ancestors 'self'")
                again = await self.client.get(path, params={"embedded": "1"},
                                              headers={"If-None-Match": page.headers["etag"]})
                self.assertEqual(again.status_code, 304)
        # Telegram's own pages keep their bytes, the SDK included.
        for name in ("hsk-lugat.html", "hsk-gaplar.html"):
            source = (Path("app/static") / name).read_text(encoding="utf-8")
            self.assertEqual(source.count('<script src="/assets/telegram-web-app.js?v=20261019-1"></script>'), 1)
            self.assertNotIn("layerPainted", source)
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get("/iphone-pwa/dictionary")).status_code, 503)

    async def test_pwa_limits_reuses_canonical_user_and_rejects_forged_requests(self):
        path = "/api/v3/pwa/limits/status"
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN}, json={"feature": "lesson"},
        )).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN}, json={"feature": "voice"},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            path, headers={**headers, "Origin": "https://evil.test"},
            json={"feature": "voice"},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            path, headers=headers, json={"feature": "voice", "user_id": 999},
        )).status_code, 400)
        with patch(
            "app.api.miniapp_entitlements.CourseMiniAppAccessService.configured_decision",
            new_callable=AsyncMock,
        ) as decision:
            decision.return_value = {"allowed": False, "reason": "daily_limit"}
            response = await self.client.post(
                path, headers=headers, json={"feature": "mistake_review"},
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["reason"], "daily_limit")
            self.assertEqual(response.headers.get("cache-control"), "no-store")
            self.assertEqual(decision.await_args.args[0].id, 1)
            self.assertEqual(decision.await_args.args[1], "training_test")
        self.assertEqual((await self.client.post(
            "/api/v3/limits/status", json={"feature": "lesson"},
        )).status_code, 401)

    async def test_pwa_foundation_is_server_authenticated_not_public_or_telegram(self):
        url = "/api/v3/pwa/lesson/foundation"
        self.assertEqual((await self.client.get(url)).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        with patch(
            "app.api.miniapp_entitlements._read_course_lesson",
            return_value={"foundation": {"cards": [{"id": "first"}]}},
        ) as source:
            response = await self.client.get(url)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["foundation"]["cards"][0]["id"], "first")
            self.assertEqual(response.headers.get("cache-control"), "no-store")
            source.assert_called_once_with("hsk1", 1)
        self.assertEqual(
            (await self.client.get("/api/v3/lesson/foundation")).status_code,
            401,
        )

    async def test_pwa_lesson_start_retains_quota_proofs_and_csrf_guards(self):
        path = "/api/v3/pwa/lesson/start"
        payload = {"lesson_id": 1, "level": "hsk1"}
        unauthenticated = await self.client.post(
            path, headers={"Origin": ORIGIN}, json=payload,
        )
        self.assertEqual(unauthenticated.status_code, 401, unauthenticated.text)
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        for headers in [
            {"Origin": "https://evil.test", "X-HSK-PWA-CSRF": csrf},
            {"Origin": ORIGIN},
            {"Origin": ORIGIN, "X-HSK-PWA-CSRF": "forged"},
        ]:
            rejected = await self.client.post(path, headers=headers, json=payload)
            self.assertEqual(rejected.status_code, 403, rejected.text)
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        injected = await self.client.post(
            path, headers=headers, json={**payload, "user_id": 999},
        )
        self.assertEqual(injected.status_code, 400, injected.text)
        stale = await self.client.post(
            path, headers=headers, json={"lesson_id": 1, "level": "hsk2"},
        )
        self.assertEqual(stale.status_code, 409, stale.text)
        with patch(
            "app.api.miniapp_entitlements.LessonAccessService.status",
            new_callable=AsyncMock,
        ) as status, patch(
            "app.api.miniapp_entitlements.remember_authorized_lesson_start",
            new_callable=AsyncMock,
        ) as grant, patch(
            "app.api.miniapp_entitlements.issue_lesson_completion_proof",
            return_value="test-proof",
        ) as proof:
            status.return_value = {"ok": False, "allowed": False, "error": "limit_reached"}
            denied = await self.client.post(path, headers=headers, json=payload)
            self.assertEqual(denied.status_code, 403, denied.text)
            grant.assert_not_awaited()
            proof.assert_not_called()
            status.return_value = {"ok": True, "allowed": True}
            admitted = await self.client.post(path, headers=headers, json=payload)
            self.assertEqual(admitted.status_code, 200, admitted.text)
            self.assertEqual(admitted.json()["completion_proof"], "test-proof")
            self.assertEqual(admitted.headers.get("cache-control"), "no-store")
            self.assertEqual(status.await_args.args[0].id, 1)
            self.assertEqual(status.await_args.kwargs["consume"], True)
            grant.assert_awaited_once()
            self.assertEqual(grant.await_args.kwargs["user"].id, 1)
            self.assertEqual(proof.call_args.kwargs["user_id"], 1)
        legacy = await self.client.post(
            "/api/v3/lesson/start", json=payload,
        )
        self.assertEqual(legacy.status_code, 401, legacy.text)

    async def test_pwa_first_part_learning_result_uses_persisted_canonical_material(self):
        from app.config import settings as main_settings
        from app.db.models.course_miniapp_event import CourseMiniAppEvent
        from app.db.models.course_mistake import CourseMistake
        from app.services.course_lesson_completion_proof import issue_lesson_completion_proof

        with patch.object(main_settings, "BOT_TOKEN", self.settings.BOT_TOKEN):
            import app.main as main

        await self.callback(await self.begin())
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        cookie = self.client.cookies.get(PWA_SESSION_COOKIE)
        app = FastAPI()
        path = "/api/v3/pwa/lesson/complete"
        app.add_api_route(path, main.pwa_v3_course_lesson_complete, methods=["POST"])
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        payload = {
            "lesson_id": 1,
            "level": "hsk1",
            "completion_proof": issue_lesson_completion_proof(
                user_id=1, level="hsk1", lesson_order=1, secret=self.settings.BOT_TOKEN,
            ),
            "mistakes": [
                {"material_ref": "lesson:hsk1:2:section:1:card:3", "selected_index": 0},
                {
                    "material_ref": "lesson:hsk1:1:section:1:card:3",
                    "selected_index": 0,
                    "question": "FORGED PROMPT",
                    "correct_answer": "FORGED ANSWER",
                },
            ],
        }
        with (
            patch.object(main, "async_session_maker", self.sessions),
            patch.object(main, "settings", self.settings),
            patch("app.services.conversion_funnel_service.async_session_maker", self.sessions),
            patch("app.services.entitlements.shadow.async_session_maker", self.sessions),
        ):
            async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
                denied = await client.post(path, headers=headers, json=payload)
                self.assertEqual(401, denied.status_code, denied.text)
                self.assertNotIn("learning_result", denied.json())
                client.cookies.set(PWA_SESSION_COOKIE, cookie)
                invalid_csrf = await client.post(path, headers={"Origin": ORIGIN}, json=payload)
                self.assertEqual(403, invalid_csrf.status_code, invalid_csrf.text)
                self.assertNotIn("learning_result", invalid_csrf.json())
                invalid_proof = await client.post(
                    path, headers=headers, json={**payload, "completion_proof": "invalid"},
                )
                self.assertEqual(403, invalid_proof.status_code, invalid_proof.text)
                self.assertNotIn("learning_result", invalid_proof.json())
                saved = await client.post(path, headers=headers, json=payload)
                retry = await client.post(path, headers=headers, json=payload)

        self.assertEqual(200, saved.status_code, saved.text)
        self.assertEqual("no-store", saved.headers["cache-control"])
        self.assertEqual(1, saved.json()["completed_lessons_count"])
        self.assertEqual(saved.json()["learning_result"], {
            "review": {"prompt": "你 so'zining ma'nosini tanlang:", "correction": "sen (birlik)"},
        })
        self.assertEqual(200, retry.status_code, retry.text)
        self.assertTrue(retry.json()["duplicate"])
        self.assertNotIn("learning_result", retry.json())
        async with self.sessions() as session:
            mistake = (await session.execute(select(CourseMistake))).scalar_one()
            self.assertEqual(1, mistake.wrong_count)
            self.assertEqual(1, mistake.user_id)
            self.assertEqual("sen (birlik)", mistake.correct_answer)
            event = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "lesson_completed",
            ))).scalar_one()
            self.assertNotIn("learning_result", json.loads(event.payload_json))

    async def test_pwa_skip_test_and_unlock_are_owner_verified_first_part_only(self):
        from app.config import settings as main_settings
        from app.db.models.course_miniapp_event import CourseMiniAppEvent
        with patch.object(main_settings, "BOT_TOKEN", self.settings.BOT_TOKEN):
            import app.main as main
        preview_path = "/api/v3/pwa/lesson/skip-test"
        denied = await self.client.post(preview_path, headers={"Origin": ORIGIN},
                                        json={"level": "hsk1", "lesson_id": 4})
        self.assertEqual(401, denied.status_code, denied.text)
        await self.callback(await self.begin())
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        cookie = self.client.cookies.get(PWA_SESSION_COOKIE)
        app = FastAPI()
        unlock_path = "/api/v3/pwa/lesson/unlock"
        app.add_api_route(unlock_path, main.pwa_v3_course_lesson_unlock, methods=["POST"])
        with patch.object(main, "async_session_maker", self.sessions), patch.object(
            main, "settings", self.settings,
        ):
            async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
                client.cookies.set(PWA_SESSION_COOKIE, cookie)
                for transport, path in ((self.client, preview_path), (client, unlock_path)):
                    bad = await transport.post(path, headers={"Origin": ORIGIN},
                                               json={"level": "hsk1", "lesson_id": 4})
                    self.assertEqual(403, bad.status_code, bad.text)
                    later = await transport.post(path, headers=headers,
                                                 json={"level": "hsk1", "lesson_id": 5})
                    self.assertEqual(403, later.status_code, later.text)
                    self.assertEqual("course_lesson_not_unlocked", later.json()["error"])
                with patch("app.services.entitlements.lesson_access.LessonAccessService.status",
                           new_callable=AsyncMock) as status:
                    status.return_value = {"ok": False, "allowed": False, "error": "free_feature_limit_reached"}
                    for transport, path in ((self.client, preview_path), (client, unlock_path)):
                        spent = await transport.post(path, headers=headers,
                                                     json={"level": "hsk1", "lesson_id": 4})
                        self.assertEqual(403, spent.status_code, spent.text)
                        self.assertEqual("free_feature_limit_reached", spent.json()["error"])
                    async with self.sessions() as db:
                        self.assertIsNone(await db.scalar(select(CourseProgress).where(CourseProgress.user_id == 1)))
                    status.return_value = {"ok": True, "allowed": True}
                    quiz = await self.client.post(preview_path, headers=headers,
                                                  json={"level": "hsk1", "lesson_id": 4})
                    self.assertEqual(200, quiz.status_code, quiz.text)
                    self.assertTrue(quiz.json()["questions"])
                    self.assertLessEqual(len(quiz.json()["questions"]), 6)
                    opened = await client.post(unlock_path, headers=headers,
                                               json={"level": "hsk1", "lesson_id": 4, "score": 80})
                    self.assertEqual(200, opened.status_code, opened.text)
                    self.assertEqual(3, opened.json()["completed_lessons_count"])
                async with self.sessions() as db:
                    progress = await db.scalar(select(CourseProgress).where(CourseProgress.user_id == 1))
                    self.assertEqual(3, progress.completed_lessons_count)
                    events = (await db.execute(select(CourseMiniAppEvent).where(
                        CourseMiniAppEvent.event_name == "test_completed", CourseMiniAppEvent.user_id == 1,
                    ))).scalars().all()
                    self.assertEqual(1, len(events))
                    self.assertEqual("iphone_pwa", json.loads(events[0].payload_json)["client"])

    async def test_pwa_lesson_content_uses_exact_miniapp_policy_without_initdata(self):
        path = "/api/v3/pwa/lesson/content/hsk1/1"
        denied = await self.client.get(path)
        self.assertEqual(denied.status_code, 401, denied.text)
        self.assertEqual(denied.json()["error"], "pwa_session_required")
        state = await self.begin()
        await self.callback(state)
        self.assertEqual((await self.client.get(
            "/api/v3/lesson/content/hsk1/1"
        )).status_code, 401)
        wrong_level = await self.client.get("/api/v3/pwa/lesson/content/hsk2/1")
        self.assertEqual(wrong_level.status_code, 403, wrong_level.text)
        self.assertEqual(wrong_level.json()["error"], "course_level_not_allowed")
        with patch(
            "app.api.miniapp_entitlements.LessonAccessService.status",
            new_callable=AsyncMock,
        ) as access, patch(
            "app.api.miniapp_entitlements._read_course_lesson",
            return_value={"ok": True, "level": "hsk1", "lesson_order": 1},
        ) as read_course:
            access.return_value = {"allowed": True, "idempotent": True}
            permitted = await self.client.get(path)
            self.assertEqual(permitted.status_code, 200, permitted.text)
            self.assertEqual(permitted.json()["lesson_order"], 1)
            self.assertEqual(permitted.headers.get("cache-control"), "no-store")
            read_course.assert_called_once_with("hsk1", 1)
            self.assertEqual(access.await_args.args[0].id, 1)
            self.assertEqual(access.await_args.kwargs["consume"], False)
        async with self.sessions() as db:
            user = await db.get(User, 1)
            user.status = "blocked"
            await db.commit()
        self.assertEqual((await self.client.get(path)).status_code, 401)

    async def test_pwa_lesson_for_google_only_account_needs_no_fake_telegram_id(self):
        state = await self.begin()
        verified = VerifiedIdentity(
            provider="google", subject="pwa-only-lesson-subject",
            email="pwa-only@example.test", email_verified=True,
            display_name="Browser learner",
            audience="222-desktop.apps.googleusercontent.com",
        )
        from app.services import google_auth
        with patch.object(google_auth, "exchange_code", return_value="pwa-only-token"), patch.object(
            google_auth, "verify_desktop_id_token", return_value=verified,
        ):
            done = await self.client.get(
                "/api/v3/native-auth/oauth/callback/google",
                params={"state": state, "code": "pwa-only-code"},
            )
        self.assertEqual(done.status_code, 303, done.text)
        actor = (await self.client.get("/api/v3/pwa-auth/session")).json()
        self.assertFalse(actor["telegram_linked"])
        async with self.sessions() as db:
            owner = await db.get(User, actor["user_id"])
            self.assertIsNone(owner.telegram_id)
            owner.level = "hsk1"
            await db.commit()
        with patch(
            "app.api.miniapp_entitlements.LessonAccessService.status",
            new_callable=AsyncMock,
        ) as access, patch(
            "app.api.miniapp_entitlements._read_course_lesson",
            return_value={"ok": True, "lesson_order": 1},
        ):
            access.return_value = {"allowed": True, "idempotent": True}
            response = await self.client.get(
                "/api/v3/pwa/lesson/content/hsk1/1"
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()["ok"])
            self.assertEqual(access.await_args.args[0].id, actor["user_id"])
            self.assertIsNone(access.await_args.args[0].telegram_id)
        self.assertEqual(
            (await self.client.get("/api/v3/lesson/content/hsk1/1")).status_code,
            401,
        )

    def test_ios_writer_taps_do_not_trigger_browser_zoom_or_break_swipes(self):
        login = (Path("app/static") / "iphone-pwa-login.html").read_text(encoding="utf-8")
        dictionary = (Path("app/static") / "hsk-lugat.html").read_text(encoding="utf-8")
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        phrases = (Path("app/static") / "hsk-gaplar.html").read_text(encoding="utf-8")
        # A focused <select> below 16px causes Safari's accessibility
        # auto-focus zoom, even when it is visually small.
        self.assertIn("font:600 16px var(--hsk-font-ui)", login)
        # Writing canvas must keep one-finger vertical scrolling, own horizontal
        # pointer swipe between characters and accessible two-finger pinch-zoom.
        # Omit the double-tap-to-zoom gesture instead of disabling page zoom.
        self.assertIn("flex-shrink:0;touch-action:pan-y pinch-zoom}", dictionary)
        self.assertIn("rgba(181,146,98,.28);touch-action:pan-y pinch-zoom}", dictionary)
        self.assertIn("box.addEventListener('pointerup'", dictionary)
        self.assertIn("charBoxLg.addEventListener('pointerup'", dictionary)
        # The course's existing writing action still loads this exact shared
        # writer iframe. No extra PWA-only writer implementation is needed.
        self.assertIn('var url="/hsk-lugat.html?theme=light&fast=1&char="+encodeURIComponent(ch)', course)
        self.assertIn('fr.src=url;', course)
        self.assertRegex(dictionary, r"#search\{[^}]*font-size:\s*16px\s*;")
        self.assertIn("#vc-root .kb textarea{flex:1;min-height:46px;max-height:96px;resize:none;font-family:inherit;font-size:16px", course)
        self.assertIn("color: var(--ink); font-size: 16px;", phrases)
        for html in (login, dictionary, course, phrases):
            self.assertNotIn("user-scalable=no", html)
            self.assertNotIn("maximum-scale=1", html)

    def test_pwa_smart_destination_requires_existing_opt_in_and_push_capability(self):
        """An inbox alone is not Smart consent; an active PWA device may be selected."""
        from app.services.smart_reminder_destination import (
            Destination, DestinationEvidence, choose_destination,
        )

        now = datetime.now(timezone.utc)
        unsupported = choose_destination(
            user_id=7,
            destinations=[Destination(7, "pwa")],
            evidence=DestinationEvidence(),
            observed_at=now,
            history_since=now - timedelta(days=7),
        )
        self.assertEqual(unsupported.reason, "no_eligible_destination")
        self.assertIsNone(unsupported.channel)
        self.assertFalse(unsupported.dispatch_allowed)

        pwa = Destination(7, "pwa", device_id="pwa-device-7",
            valid_until=now + timedelta(hours=1))
        for existing_smart_opt_in in (None, False):
            refused = choose_destination(
                user_id=7,
                destinations=[pwa],
                evidence=DestinationEvidence(),
                observed_at=now,
                history_since=now - timedelta(days=7),
                master_enabled=existing_smart_opt_in,
            )
            self.assertEqual(refused.reason,
                "master_off" if existing_smart_opt_in is False else "no_eligible_destination")
            self.assertIsNone(refused.channel)

        selected = choose_destination(
            user_id=7,
            destinations=[pwa],
            evidence=DestinationEvidence(),
            observed_at=now,
            history_since=now - timedelta(days=7),
            master_enabled=True,
        )
        self.assertEqual((selected.channel, selected.device_id), ("pwa", "pwa-device-7"))
        self.assertFalse(selected.dispatch_allowed)

        # A current Android-only manual lock still excludes PWA.
        eligible = choose_destination(
            user_id=7,
            destinations=[
                Destination(7, "pwa"),
                Destination(
                    7, "android", device_id="device-7",
                    valid_until=now + timedelta(hours=1),
                ),
            ],
            evidence=DestinationEvidence(),
            observed_at=now,
            history_since=now - timedelta(days=7),
            master_enabled=True,
            channel_mode="manual_locked",
            preferred_channel="android",
        )
        self.assertEqual(eligible.channel, "android")
        self.assertFalse(eligible.dispatch_allowed)

    def test_browser_course_and_checkout_keep_standalone_identity_only_on_pwa(self):
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        checkout = (Path("app/static") / "subscription.html").read_text(encoding="utf-8")
        login = (Path("app/static") / "iphone-pwa-login.html").read_text(encoding="utf-8")
        # Reuse exact original Mini App and subscription pages; do not make a
        # parallel PWA frontend or an unconditional Mini App install prompt.
        self.assertIn('if(PWA_COURSE_HOST){', course)
        self.assertIn('if(PWA_CHECKOUT_HOST){', checkout)
        self.assertIn('document.documentElement.classList.add("hsk-pwa-browser")', course)
        self.assertIn('document.documentElement.classList.add("hsk-pwa-browser")', checkout)
        for page in (course, checkout, login):
            self.assertIn('/iphone-pwa/manifest.webmanifest', page)
            self.assertIn('/assets/hsk-ai-logo-256.png', page)
            self.assertNotIn('user-scalable=no', page)
            self.assertNotIn('maximum-scale=1', page)
        # Apple standalone metadata is scoped by browser-only pathname in the
        # two reused screens, preserving Telegram/native app behavior.
        self.assertIn('meta.name="apple-mobile-web-app-capable"', course)
        self.assertIn('meta.name="apple-mobile-web-app-status-bar-style"', course)
        self.assertIn('meta.name="apple-mobile-web-app-title"', checkout)
        self.assertIn('manifest.rel="manifest"', course)
        self.assertIn('manifest.rel="manifest"', checkout)
        self.assertIn('glass.href="/course_v3_data/iphone-pwa-glass.css', checkout)

    async def test_iphone_pwa_home_redirects_verified_cookie_before_login_html(self):
        # An existing learner should not briefly see the welcome/login UI
        # before JavaScript detects a valid HttpOnly session.
        anonymous = await self.client.get("/iphone-pwa", follow_redirects=False)
        self.assertEqual(anonymous.status_code, 200, anonymous.text)
        self.assertIn('id="title">Xush kelibsiz', anonymous.text)

        state = await self.begin()
        await self.callback(state)
        returning = await self.client.get("/iphone-pwa", follow_redirects=False)
        self.assertEqual(returning.status_code, 303, returning.text)
        self.assertEqual(returning.headers["location"], "/iphone-pwa/course")
        self.assertEqual(returning.headers["cache-control"], "no-store")
        self.assertNotIn("Xush kelibsiz", returning.text)

    async def test_browser_friends_use_verified_account_not_telegram_identity(self):
        endpoint = "/api/v3/pwa/invite"
        denied = await self.client.get(endpoint)
        self.assertEqual(denied.status_code, 401, denied.text)
        state = await self.begin()
        await self.callback(state)
        malformed = await self.client.get(endpoint, params={"lang": "xx"})
        self.assertEqual(malformed.status_code, 422, malformed.text)
        extra = await self.client.get(endpoint, params={"telegram_id": "999"})
        self.assertEqual(extra.status_code, 422, extra.text)
        allowed = await self.client.get(endpoint, params={"lang": "uz", "tz": 480})
        self.assertEqual(allowed.status_code, 200, allowed.text)
        self.assertEqual(allowed.headers["cache-control"], "no-store")
        self.assertEqual(allowed.headers["x-hsk-pwa-user-id"],
                         str((await self.client.get("/api/v3/pwa-auth/session")).json()["user_id"]))
        body = allowed.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["joined_count"], 0)
        self.assertEqual(body["active_count"], 0)
        self.assertEqual(body["referrals"], [])
        self.assertNotIn("telegram_id", allowed.text)
        self.assertNotIn("user_id", allowed.text)
        self.assertNotIn("username", allowed.text)

    async def test_browser_settings_goal_requires_verified_actor_and_csrf(self):
        path = "/api/v3/pwa/preferences"
        anonymous = await self.client.post(
            path, headers={"Origin": ORIGIN}, json={"daily_goal_xp": 40},
        )
        self.assertEqual(anonymous.status_code, 401, anonymous.text)
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}

        forged = await self.client.post(
            path, headers={**headers, "X-Telegram-Init-Data": "forged"},
            json={"daily_goal_xp": 40},
        )
        self.assertEqual(forged.status_code, 422, forged.text)
        wrong_csrf = await self.client.post(
            path, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": "invalid"},
            json={"daily_goal_xp": 40},
        )
        self.assertEqual(wrong_csrf.status_code, 403, wrong_csrf.text)
        invalid = await self.client.post(path, headers=headers, json={"daily_goal_xp": 900})
        self.assertEqual(invalid.status_code, 422, invalid.text)
        valid = await self.client.post(path, headers=headers, json={"daily_goal_xp": 40})
        self.assertEqual(valid.status_code, 200, valid.text)
        self.assertTrue(valid.json()["ok"])
        self.assertEqual(valid.json()["profile"]["daily_goal_xp"], 40)
        self.assertEqual(valid.headers["cache-control"], "no-store")

    async def test_profile_edit_and_study_reminder_toggle_require_actor_and_csrf(self):
        from app.db.models.course_miniapp_profile import CourseMiniAppProfile
        anonymous = await self.client.post(
            "/api/v3/pwa/profile", headers={"Origin": ORIGIN},
            json={"display_name": "Ali", "avatar_key": "panda_cheer"},
        )
        self.assertEqual(anonymous.status_code, 401, anonymous.text)
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        wrong_csrf = await self.client.post(
            "/api/v3/pwa/profile", headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": "invalid"},
            json={"display_name": "Ali", "avatar_key": ""},
        )
        self.assertEqual(wrong_csrf.status_code, 403, wrong_csrf.text)
        for bad in ({"display_name": "Ali", "avatar_key": "photo"},
                    {"display_name": "   ", "avatar_key": ""},
                    {"display_name": "Ali", "avatar_key": "", "telegram_id": 1}):
            rejected = await self.client.post("/api/v3/pwa/profile", headers=headers, json=bad)
            self.assertEqual(rejected.status_code, 422, rejected.text)
        saved = await self.client.post("/api/v3/pwa/profile", headers=headers,
                                       json={"display_name": "  Ali \n Valiyev ", "avatar_key": "panda_streak"})
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()["display_name"], "Ali Valiyev")
        off = await self.client.post("/api/v3/pwa/notify", headers=headers, json={"enabled": False})
        self.assertEqual(off.status_code, 200, off.text)
        bad_toggle = await self.client.post("/api/v3/pwa/notify", headers=headers, json={"enabled": "no"})
        self.assertEqual(bad_toggle.status_code, 422, bad_toggle.text)
        async with self.sessions() as db:
            profile = (await db.scalars(select(CourseMiniAppProfile))).one()
        self.assertEqual((profile.display_name, profile.avatar_key, profile.notifications_enabled),
                         ("Ali Valiyev", "panda_streak", False))

    async def test_browser_profile_analytics_use_verified_account_not_telegram(self):
        path = "/api/v3/pwa/profile"
        unauthenticated = await self.client.get(path)
        self.assertEqual(unauthenticated.status_code, 401, unauthenticated.text)
        state = await self.begin()
        await self.callback(state)
        response = await self.client.get(path)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["x-hsk-pwa-user-id"],
                         str((await self.client.get("/api/v3/pwa-auth/session")).json()["user_id"]))
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["user"]["name"], "Existing learner")
        self.assertNotIn("telegram_username", data["user"])
        self.assertIn("answer_accuracy", data["stats"])
        self.assertIn("overall", data["stats"]["answer_accuracy"])
        self.assertIn("is_paid", data["subscription"])
        self.assertNotIn("telegram_id", response.text)
        self.assertNotIn("initData", response.text)

    async def test_shared_course_entry_needs_valid_pwa_session_and_flag(self):
        path = "/iphone-pwa/course"
        anonymous = await self.client.get(path, follow_redirects=False)
        self.assertEqual(anonymous.status_code, 303, anonymous.text)
        self.assertEqual(anonymous.headers["location"], "/iphone-pwa")
        self.assertEqual(anonymous.headers["cache-control"], "no-store")
        state = await self.begin()
        await self.callback(state)
        page = await self.client.get(path)
        self.assertEqual(page.status_code, 200, page.text[:200])
        # Authorized HTML shells revalidate (ETag) instead of re-downloading.
        self.assertEqual(page.headers.get("cache-control"), "private, no-cache")
        self.assertTrue(page.headers.get("etag", "").startswith('W/"'))
        self.assertEqual(page.headers["x-frame-options"], "DENY")
        # The exact shared code is now a versioned immutable script. The
        # document still needs this verified session before it is served.
        from app.api.pwa_auth import _pwa_course_runtime, _PWA_RUNTIME_URL
        runtime = await self.client.get(_PWA_RUNTIME_URL, params={"v": _pwa_course_runtime()[2]})
        self.assertEqual(runtime.status_code, 200)
        self.assertIn("var PWA_COURSE_HOST=", runtime.text)
        self.assertIn('location.pathname==="/iphone-pwa/course"', runtime.text)
        # It must serve the original course HTML, never a copied/parallel UI.
        self.assertIn('var INIT_DATA=(tg&&tg.initData)||"";', runtime.text)
        self.assertIn('id="s-course"', page.text)
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(path)).status_code, 503)

    def test_pwa_course_cache_keys_are_per_verified_owner_not_preview(self):
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        source = (Path("app/main.py")).read_text(encoding="utf-8")
        self.assertIn('PWA_COURSE_USER_ID=ownerId;', course)
        self.assertIn('if(PWA_COURSE_HOST)return "pwa:"+String(PWA_COURSE_USER_ID||"unbound")', course)
        self.assertIn('r.headers.get("X-HSK-PWA-User-ID")!==String(PWA_COURSE_USER_ID)', course)
        self.assertIn('throw new Error("pwa_actor_changed")', course)
        self.assertIn('r.status===403&&d&&d.error==="pwa_csrf_invalid"', course)
        self.assertIn('response.headers["X-HSK-PWA-User-ID"] = str(user.id)', source)
        self.assertIn('function foundationCacheKey(id,version)', course)
        self.assertIn('function lessonResumeKey(level,lessonOrder)', course)
        self.assertIn('function lessonMasteryKey(level,lessonOrder)', course)
        # User-scoped browser caches must not be sent as access credentials.
        self.assertNotIn('localStorage.getItem("pwa_session"', course)
        self.assertNotIn('localStorage.setItem("pwa_token"', course)

    def test_pwa_course_allowlist_routes_and_verified_login_forward(self):
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        login = (Path("app/static") / "iphone-pwa-login.js").read_text(encoding="utf-8")
        self.assertIn('"/api/v3/course-tracks":"/api/v3/pwa/course-tracks"', course)
        self.assertIn('"/api/v3/lesson/foundation":"/api/v3/pwa/lesson/foundation"', course)
        self.assertIn('"/api/miniapp/gamification":"/api/v3/pwa/gamification"', course)
        # NXT-019: the PWA opens the real server chest instead of the demo overlay.
        self.assertIn('"/api/miniapp/reward-chest/open":"/api/v3/pwa/reward-chest/open"', course)
        self.assertIn('if(!INIT_DATA&&!PWA_COURSE_HOST){App.renderChestOverlay(15);return}', course)
        self.assertNotIn('if(!INIT_DATA){App.renderChestOverlay(15);return}', course)
        self.assertIn('if(!ratingLoaded&&(INIT_DATA||PWA_COURSE_HOST)){', course)
        self.assertIn('_apiPost("/api/miniapp/gamification",{timezone_offset_minutes:timezoneOffset},opts)', course)
        self.assertIn('_apiGet("/api/miniapp/gamification?tz="+encodeURIComponent(timezoneOffset),opts)', course)
        get_paths = course.split("var PWA_COURSE_GET_PATHS={", 1)[1].split("};", 1)[0]
        self.assertNotIn('"/api/miniapp/gamification"', get_paths)
        self.assertIn('mapped=parsed.pathname.replace("/api/v3/lesson/content/","/api/v3/pwa/lesson/content/")', course)
        self.assertIn("parsed.origin!==location.origin", course)
        # Learning Loop 3.3 adds only the course capability header to the lesson read.
        self.assertIn("var lessonRequest=PWA_COURSE_HOST?_apiGet(lessonDataUrl(lv,n),{headers:loopHeaders()})", course)
        self.assertIn('var foundationRequest=PWA_COURSE_HOST?_apiGet("/api/v3/lesson/foundation")', course)
        self.assertIn("return fetch(mapped+parsed.search,", course)
        self.assertIn('"/api/v3/course-tracks/switch":"/api/v3/pwa/course-tracks/switch"', course)
        self.assertIn('"/api/v3/course-tracks/promo-shown":"/api/v3/pwa/course-tracks/promo-shown"', course)
        self.assertIn('"/api/v3/limits/status":"/api/v3/pwa/limits/status"', course)
        self.assertIn('"/api/v3/lesson/start":"/api/v3/pwa/lesson/start"', course)
        self.assertIn('if(!mapped)return Promise.reject(new Error("pwa_route_unavailable"));', course)
        self.assertIn('delete payload.user_id;delete payload.telegram_id;', course)
        self.assertIn('if(url==="/api/v3/lesson/start")delete payload.lang;', course)
        self.assertIn('credentials:"same-origin",cache:"no-store",redirect:"error"', course)
        self.assertIn('if(!INIT_DATA&&!PWA_COURSE_HOST)return Promise.reject(new Error("auth"));', course)
        self.assertIn('if((!INIT_DATA&&!PWA_COURSE_HOST)||!l||l.status!=="current")', course)
        # Only a server-confirmed sign-in may enter the authenticated course.
        # Telegram OAuth may first re-enter the server redirect at /iphone-pwa
        # to honor an explicit Li onboarding resume hint. The existing
        # session-verified direct course redirect is still mandatory.
        self.assertEqual(login.count('location.replace("/iphone-pwa/course");'), 1)
        self.assertIn('location.replace("/iphone-pwa");', login)
        self.assertIn('await json("/api/v3/pwa-auth/session")', login)
        self.assertIn('reply.status === "complete"', login)
        self.assertNotIn('localStorage.setItem("pwa', login)

    def test_browser_course_map_uses_csrf_post_without_changing_telegram_transport(self):
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        self.assertIn('PWA_COURSE_HOST=location.pathname==="/iphone-pwa/course"', course)
        self.assertIn('if(PWA_COURSE_HOST)INIT_DATA="";', course)
        self.assertIn('if(PWA_COURSE_HOST||!INIT_DATA||q.getAll("source")', course)
        self.assertIn('fetch("/api/v3/pwa-auth/session"', course)
        self.assertIn('method:"POST",headers:{"X-HSK-PWA-CSRF":actor.csrf}', course)
        self.assertIn('url.replace("/api/v3/map?","/api/v3/pwa/map?")', course)
        self.assertIn('credentials:"same-origin",cache:"no-store"', course)
        self.assertIn('location.replace("/iphone-pwa")', course)
        self.assertIn('fetch(url,{headers:Object.assign({"X-Telegram-Init-Data":INIT_DATA}', course)
        self.assertIn('if(!INIT_DATA&&!PWA_COURSE_HOST)', course)
        self.assertNotIn('PWA_COURSE_HOST=!!location.search', course)
        self.assertNotIn('user-scalable=no', course)
        self.assertNotIn('maximum-scale=1', course)

    async def test_pwa_manifest_is_feature_gated_and_source_brand_only(self):
        manifest_path = "/iphone-pwa/manifest.webmanifest"
        response = await self.client.get(manifest_path)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.headers["content-type"].startswith(
            "application/manifest+json"
        ))
        self.assertEqual(response.headers["cache-control"], "no-store")
        manifest = response.json()
        self.assertEqual(manifest["start_url"], "/iphone-pwa/course")
        self.assertEqual(manifest["scope"], "/iphone-pwa")
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["background_color"], "#FDF9F0")
        self.assertEqual(manifest["icons"][0]["src"], "/assets/hsk-ai-logo-256.png")
        html = (Path("app/static") / "iphone-pwa-login.html").read_text(
            encoding="utf-8"
        )
        self.assertIn('rel="manifest" href="/iphone-pwa/manifest.webmanifest"', html)
        self.assertIn('rel="apple-touch-icon" href="/assets/hsk-ai-logo-256.png"', html)
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(manifest_path)).status_code, 503)
        self.assertEqual((await self.client.get("/iphone-pwa")).status_code, 503)

    async def test_pwa_account_notices_are_owned_and_cannot_ack_delivery(self):
        url = "/api/v3/pwa/account-notices"
        self.assertEqual((await self.client.get(url)).status_code, 401)
        async with self.sessions() as db:
            db.add(user(2, 2002))
            db.add(AccountNoticeDelivery(
                user_id=1, telegram_id=1001,
                key="subscription_update", language="uz",
                title="Account alert", body="Existing status",
                action="subscription", status="android_pending",
                android_targets=1, reason="account_notice",
            ))
            db.add(AccountNoticeDelivery(
                user_id=2, telegram_id=2002,
                key="private_notice", language="ru",
                title="Different owner", body="Do not reveal",
                action="course", status="telegram_sent",
                android_targets=0, reason="account_notice",
            ))
            await db.commit()
        state = await self.begin()
        await self.callback(state)
        response = await self.client.get(url)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        rows = response.json()["notices"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Account alert")
        self.assertNotIn("status", rows[0])
        self.assertNotIn("telegram_payload", rows[0])
        async with self.sessions() as db:
            delivered = (await db.execute(
                select(AccountNoticeDelivery).where(AccountNoticeDelivery.user_id == 1)
            )).scalar_one()
            self.assertEqual(delivered.status, "android_pending")
            self.assertIsNone(delivered.android_shown_at)
            self.assertIsNone(delivered.telegram_sent_at)

    async def test_pwa_payment_action_ignores_stale_rejection_after_retry_or_approval(self):
        """Modal eligibility reflects only the owner's latest submitted receipt.

        Review history stays available, but a pending retry or approval must
        not resurrect an old rejection as a mandatory centered warning.
        """
        url = "/api/v3/pwa/account-notices"
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add(user(2, None))
            db.add(Payment(
                id=901, user_id=1, user_telegram_id=1001,
                plan_type="1_month", amount=89, currency="somoni",
                payment_status="rejected",
                submitted_at=now - timedelta(days=4),
                reviewed_at=now - timedelta(days=3),
                admin_comment="Internal-only reviewer note",
            ))
            db.add(Payment(
                id=902, user_id=1, user_telegram_id=1001,
                plan_type="1_month", amount=89, currency="somoni",
                payment_status="pending",
                submitted_at=now - timedelta(days=2),
            ))
            db.add(Payment(
                id=909, user_id=2, user_telegram_id=None,
                plan_type="1_month", amount=89, currency="somoni",
                payment_status="rejected",
                submitted_at=now + timedelta(days=1),
                reviewed_at=now,
                admin_comment="Other user's private data",
            ))
            await db.commit()

        state = await self.begin()
        await self.callback(state)
        pending = await self.client.get(url)
        self.assertEqual(pending.status_code, 200, pending.text)
        self.assertIsNone(pending.json()["payment_action"])
        self.assertEqual(
            [(x["payment_id"], x["status"]) for x in pending.json()["payment_reviews"]],
            [(901, "rejected")],
        )
        self.assertNotIn("Internal-only reviewer note", pending.text)
        self.assertNotIn("Other user's private data", pending.text)
        self.assertNotIn('"payment_id":909', pending.text)

        async with self.sessions() as db:
            retry = await db.get(Payment, 902)
            retry.payment_status = "approved"
            retry.reviewed_at = now - timedelta(days=1)
            await db.commit()
        approved = await self.client.get(url)
        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertIsNone(approved.json()["payment_action"])
        self.assertEqual(
            [(x["payment_id"], x["status"]) for x in approved.json()["payment_reviews"]],
            [(902, "approved"), (901, "rejected")],
        )

        async with self.sessions() as db:
            db.add(Payment(
                id=903, user_id=1, user_telegram_id=1001,
                plan_type="10_days", amount=29, currency="somoni",
                payment_status="rejected",
                submitted_at=now,
                reviewed_at=now + timedelta(minutes=1),
                admin_comment="Do not expose rejection details",
            ))
            await db.commit()
        rejected = await self.client.get(url)
        self.assertEqual(rejected.status_code, 200, rejected.text)
        focus = rejected.json()["payment_action"]
        self.assertEqual(
            {k: v for k, v in focus.items() if k != "reviewed_at"},
            {"payment_id": 903, "status": "rejected", "plan_type": "10_days",
             "payment_method": None, "card_country": None,
             "amount": "29", "currency": "TJS",
             # Free-text admin notes are never exposed as a reason.
             "reason": None},
        )
        restored_date = datetime.fromisoformat(focus["reviewed_at"])
        if restored_date.tzinfo is None:
            # SQLite persists UTC timestamps without timezone information.
            restored_date = restored_date.replace(tzinfo=timezone.utc)
        self.assertEqual(
            restored_date.astimezone(timezone.utc),
            now + timedelta(minutes=1),
        )
        self.assertNotIn("Do not expose rejection details", rejected.text)
        from app.bot.handlers.admin_payments import REJECT_REASON_LABELS
        from app.services.payment_notify_service import learner_rejection_reason
        self.assertTrue(learner_rejection_reason(REJECT_REASON_LABELS["wrong_amount"], "ru"))
        self.assertIsNone(learner_rejection_reason("Do not expose rejection details", "ru"))

        # New pending receipt takes precedence; older rejection remains in
        # historical payment_reviews but cannot trigger an active modal.
        async with self.sessions() as db:
            db.add(Payment(
                id=904, user_id=1, user_telegram_id=1001,
                plan_type="10_days", amount=29, currency="somoni",
                payment_status="pending", submitted_at=now + timedelta(days=1),
            ))
            await db.commit()
        latest = await self.client.get(url)
        self.assertEqual(latest.status_code, 200, latest.text)
        self.assertIsNone(latest.json()["payment_action"])

    async def test_account_switch_keeps_dual_inbox_and_receipt_owner_isolated(self):
        """Verified Google account switching must not leak either notification
        feed or a rejected receipt to a browser-only learner with no TG ID.
        """
        notices_url = "/api/v3/pwa/account-notices"
        course_url = "/api/v3/pwa/notifications"
        payment_url = "/api/v3/pwa/subscription/payment-status"
        async with self.sessions() as db:
            db.add(AccountNoticeDelivery(
                user_id=1, telegram_id=1001,
                key="subscription_update", language="uz",
                title="First owner service notice", body="Private receipt message",
                action="subscription", status="android_pending",
                android_targets=1, reason="account_notice",
            ))
            db.add(CourseUserNotification(
                user_id=1, telegram_id=1001, key="lesson_time",
                source="telegram_reminder", language="uz",
                title="First owner course notice", body="Private lesson",
                action="course",
            ))
            db.add(Payment(
                id=801, user_id=1, user_telegram_id=1001,
                plan_type="1_month", amount=89, currency="somoni",
                payment_status="rejected",
                admin_comment="Private admin-only rejection note",
                reviewed_at=datetime.now(timezone.utc),
            ))
            await db.commit()

        state = await self.begin()
        first = await self.callback(state)
        self.assertEqual(first.status_code, 303, first.text)
        old_cookie = first.cookies[PWA_SESSION_COOKIE]
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            old_device_id = await db.scalar(
                select(DesktopSession.device_id)
                .join(DesktopDevice, DesktopDevice.id == DesktopSession.device_id)
                .where(DesktopDevice.user_id == 1, DesktopDevice.platform == "pwa",
                       DesktopSession.revoked_at.is_(None))
            )
            push_subscription_id = str(uuid4())
            push_event_id = str(uuid4())
            db.add(LearnerPwaPushSubscription(
                id=push_subscription_id, device_id=old_device_id,
                endpoint_hash="e"*64, encrypted_payload="encrypted-test-only",
                created_at=now, updated_at=now,
            ))
            await db.flush()
            db.add(LearnerPwaPushOutbox(
                id=push_event_id, user_id=1, subscription_id=push_subscription_id,
                event_key="f"*64, source="account", source_id=999,
                language="uz", state="pending", attempts=0,
                created_at=now, updated_at=now, next_attempt_at=now,
            ))
            await db.commit()
        first_notices = (await self.client.get(notices_url)).json()
        self.assertEqual(
            [row["title"] for row in first_notices["notices"]],
            ["First owner service notice"],
        )
        self.assertEqual(
            [(row["payment_id"], row["status"]) for row in first_notices["payment_reviews"]],
            [(801, "rejected")],
        )
        self.assertNotIn("admin_comment", first_notices["payment_reviews"][0])
        self.assertEqual(
            [row["title"] for row in (await self.client.get(course_url)).json()["notifications"]],
            ["First owner course notice"],
        )
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        self.assertEqual((await self.client.post(
            payment_url,
            headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf},
            json={"payment_id": 801},
        )).json()["status"], "rejected")

        # A new verified provider subject creates a separate canonical user.
        # It must not inherit the Telegram owner or read old receipts.
        state = await self.begin()
        second_identity = VerifiedIdentity(
            provider="google", subject="independent-pwa-learner",
            email="second-pwa@example.test", email_verified=True,
            display_name="Independent learner",
            audience="222-desktop.apps.googleusercontent.com",
        )
        from app.services import google_auth
        with patch.object(google_auth, "exchange_code", return_value="second-id-token"), patch.object(
            google_auth, "verify_desktop_id_token", return_value=second_identity,
        ):
            second = await self.client.get(
                "/api/v3/native-auth/oauth/callback/google",
                params={"state": state, "code": "second-provider-code"},
            )
        self.assertEqual(second.status_code, 303, second.text)
        own_session = await self.client.get("/api/v3/pwa-auth/session")
        self.assertEqual(own_session.status_code, 200, own_session.text)
        second_user_id = own_session.json()["user_id"]
        self.assertNotEqual(second_user_id, 1)
        self.assertFalse(own_session.json()["telegram_linked"])
        async with self.sessions() as db:
            old_subscription = await db.get(LearnerPwaPushSubscription, push_subscription_id)
            old_event = await db.get(LearnerPwaPushOutbox, push_event_id)
            self.assertIsNotNone(old_subscription.revoked_at)
            self.assertEqual(old_event.state, "cancelled")
            second_user = await db.get(User, second_user_id)
            self.assertIsNone(second_user.telegram_id)
            db.add(AccountNoticeDelivery(
                user_id=second_user_id, telegram_id=None,
                key="subscription_update", language="uz",
                title="Native-only service notice", body="Private native-only",
                action="subscription", status="telegram_failed",
                android_targets=0, reason="account_notice",
            ))
            db.add(CourseUserNotification(
                user_id=second_user_id, telegram_id=None,
                key="lesson_time", source="course_notification",
                language="uz", title="Native-only course notice",
                body="Private native-only lesson", action="course",
            ))
            db.add(Payment(
                id=802, user_id=second_user_id, user_telegram_id=None,
                plan_type="1_month", amount=89, currency="somoni",
                payment_status="pending",
            ))
            db.add(Payment(
                id=803, user_id=second_user_id, user_telegram_id=None,
                plan_type="1_month", amount=89, currency="somoni",
                payment_status="approved",
                reviewed_at=datetime.now(timezone.utc),
            ))
            await db.commit()

        second_account_notices = await self.client.get(notices_url)
        second_course_notices = await self.client.get(course_url)
        self.assertEqual(second_account_notices.status_code, 200, second_account_notices.text)
        self.assertEqual(second_course_notices.status_code, 200, second_course_notices.text)
        self.assertEqual(
            [row["title"] for row in second_account_notices.json()["notices"]],
            ["Native-only service notice"],
        )
        self.assertEqual(
            [(row["payment_id"], row["status"]) for row in second_account_notices.json()["payment_reviews"]],
            [(803, "approved")],
        )
        self.assertEqual(
            [row["title"] for row in second_course_notices.json()["notifications"]],
            ["Native-only course notice"],
        )
        second_csrf = own_session.json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": second_csrf}
        self.assertEqual((await self.client.post(
            payment_url, headers=headers, json={"payment_id": 801},
        )).status_code, 404)
        own_payment = await self.client.post(
            payment_url, headers=headers, json={"payment_id": 802},
        )
        self.assertEqual(own_payment.status_code, 200, own_payment.text)
        self.assertEqual(own_payment.json()["status"], "pending")
        self.assertEqual(own_payment.headers.get("cache-control"), "no-store")

        prior = AsyncClient(
            transport=self.client._transport, base_url=ORIGIN,
            cookies={PWA_SESSION_COOKIE: old_cookie},
        )
        try:
            self.assertEqual((await prior.get(notices_url)).status_code, 401)
            self.assertEqual((await prior.get(course_url)).status_code, 401)
        finally:
            await prior.aclose()
        # Browsing a PWA inbox is not an Android shown/delivery receipt.
        async with self.sessions() as db:
            old_delivery = (await db.execute(
                select(AccountNoticeDelivery).where(AccountNoticeDelivery.user_id == 1)
            )).scalar_one()
            self.assertEqual(old_delivery.status, "android_pending")
            self.assertIsNone(old_delivery.android_shown_at)

    async def test_canonical_feedback_owner_dedupes_telegram_and_provider_accounts(self):
        """One users.id per campaign, including two distinct NULL TG learners."""
        from app.db.models.bot_feedback import BotFeedback
        from app.db.models.release_feedback import (
            ReleaseFeedbackCampaign, ReleaseFeedbackDelivery, ReleaseFeedbackResponse,
        )
        from app.db.models.discount_campaign import DiscountCampaign
        from app.repositories.bot_feedback_repo import BotFeedbackRepository
        from app.repositories.release_feedback_repo import ReleaseFeedbackRepository
        from app.services.release_feedback_service import ReleaseFeedbackService

        async with self.sessions() as db:
            db.add_all([user(2, None), user(3, None)])
            campaign = ReleaseFeedbackCampaign(
                id=77, title="Verified course update", status="sent",
                send_at=datetime.now(timezone.utc),
            )
            db.add(campaign)
            await db.flush()
            owners = [await db.get(User, account) for account in (1, 2, 3)]
            repo = ReleaseFeedbackRepository(db)
            replies = [
                await repo.create_response(
                    campaign_id=77, user=owner, rating=4,
                ) for owner in owners
            ]
            self.assertEqual([row.user_id for row in replies], [1, 2, 3])
            self.assertEqual(
                [row.user_telegram_id for row in replies],
                [1001, None, None],
            )
            for owner, reply in zip(owners, replies):
                existing = await repo.get_response(campaign_id=77, user=owner)
                self.assertEqual(existing.id, reply.id)
            via_telegram = await repo.get_response(
                campaign_id=77, user_telegram_id=1001,
            )
            self.assertEqual(via_telegram.user_id, 1)
            self.assertIsNone(await repo.get_response(
                campaign_id=77, user_telegram_id=None,
            ))
            with self.assertRaisesRegex(ValueError, "feedback_transport_owner_mismatch"):
                await repo.create_response(
                    campaign_id=77, user=owners[1],
                    user_telegram_id=1001, rating=4,
                )

            await repo.create_delivery(
                campaign_id=77, user=owners[1], status="clicked",
            )
            await repo.create_delivery(
                campaign_id=77, user=owners[2], status="clicked",
            )
            linked = await repo.create_delivery(
                campaign_id=77, user_telegram_id=1001, status="sent",
            )
            self.assertEqual(linked.user_id, 1)
            self.assertEqual(await repo.list_delivery_user_ids(77), {1001})
            self.assertEqual(await repo.list_delivery_account_ids(77), {1, 2, 3})
            self.assertEqual(
                (await repo.get_delivery(
                    campaign_id=77, user=owners[2],
                )).user_id, 3,
            )
            first, until = await ReleaseFeedbackService(db).grant_trial_access(
                campaign=campaign, user=owners[1],
            )
            self.assertTrue(first)
            again, same_until = await ReleaseFeedbackService(db).grant_trial_access(
                campaign=campaign, user=owners[1],
            )
            self.assertFalse(again)
            self.assertEqual(same_until, until)
            self.assertIsNone(owners[1].telegram_id)

            discount_id = await ReleaseFeedbackService(db).create_discount_for_response(
                campaign=campaign, response=replies[2], user=owners[2],
            )
            discount = await db.get(DiscountCampaign, discount_id)
            self.assertEqual(discount.target_user_id, 3)
            self.assertIsNone(discount.target_telegram_id)

            pending_google = await BotFeedbackRepository(db).create_pending(owners[1])
            pending_apple = await BotFeedbackRepository(db).create_pending(owners[2])
            self.assertEqual(
                (pending_google.user_id, pending_apple.user_id), (2, 3),
            )
            self.assertIsNone(pending_google.telegram_id)
            self.assertIsNone(pending_apple.telegram_id)

            # A scheduled Telegram-only offer must never look up a NULL
            # transport ID and accidentally target a different native owner.
            from app.services.bot_feedback_service import BotFeedbackService
            pending_google.status = "completed"
            pending_google.disliked_code = "price"
            pending_google.price_offer_due_at = (
                datetime.now(timezone.utc) - timedelta(minutes=1)
            )
            class NoTelegramSend:
                async def send_message(self, **_kwargs):
                    raise AssertionError("Provider-only feedback must not send a Telegram DM")
            sent = await BotFeedbackService(db).send_due_price_discount_offers(
                NoTelegramSend(),
            )
            self.assertEqual(sent, 0)
            self.assertIsNotNone(pending_google.price_offer_sent_at)

            # Account linking can expose an unmapped legacy Telegram record
            # beside a preexisting canonical PWA response. Prefer the real
            # user_id and never throw MultipleResultsFound or reward twice.
            owners[1].telegram_id = 2002
            await db.flush()
            from app.bot.handlers.feedback import _load_feedback_context
            _, permitted_feedback, linked_owner = await _load_feedback_context(
                db, 2002, pending_google.id,
            )
            self.assertEqual(permitted_feedback.id, pending_google.id)
            self.assertEqual(linked_owner.id, 2)
            # The delayed price-offer button must still resolve the same
            # canonical feedback after a native-only learner links Telegram.
            offered = await BotFeedbackRepository(db).get_available_price_offer(
                feedback_id=pending_google.id, telegram_id=2002,
            )
            self.assertEqual(offered.user_id, 2)
            self.assertIsNone(await BotFeedbackRepository(db).get_available_price_offer(
                feedback_id=pending_google.id, telegram_id=1001,
            ))
            latest_offer = await BotFeedbackRepository(db).get_latest_available_price_offer(
                telegram_id=2002,
            )
            self.assertEqual(latest_offer.id, pending_google.id)
            await BotFeedbackRepository(db).mark_latest_price_offer_used(2002)
            self.assertIsNotNone(pending_google.price_offer_used_at)
            _, forbidden_feedback, forbidden_owner = await _load_feedback_context(
                db, 1001, pending_google.id,
            )
            self.assertIsNone(forbidden_feedback)
            self.assertIsNone(forbidden_owner)
            db.add(ReleaseFeedbackResponse(
                campaign_id=77, user_id=None, user_telegram_id=2002,
                rating=1,
            ))
            db.add(ReleaseFeedbackDelivery(
                campaign_id=77, user_id=None, user_telegram_id=2002,
                status="sent",
            ))
            await db.flush()
            resolved = await repo.get_response(campaign_id=77, user=owners[1])
            self.assertEqual(resolved.id, replies[1].id)
            resolved_delivery = await repo.get_delivery(
                campaign_id=77, user=owners[1],
            )
            self.assertEqual(resolved_delivery.user_id, 2)

            with self.assertRaises(IntegrityError):
                async with db.begin_nested():
                    await repo.create_response(
                        campaign_id=77, user=owners[1], rating=3,
                    )
            await db.commit()
            saved = (await db.execute(sa.select(ReleaseFeedbackResponse))).scalars().all()
            deliveries = (await db.execute(sa.select(ReleaseFeedbackDelivery))).scalars().all()
            pending = (await db.execute(sa.select(BotFeedback))).scalars().all()
            self.assertEqual(len(saved), 4)
            self.assertEqual(len(deliveries), 4)
            self.assertEqual(len(pending), 2)

    def test_0146_feedback_migration_backfills_real_owners_and_rejects_data_loss(self):
        """Legacy Telegram IDs are backfilled; provider rows never fake TG IDs."""
        import importlib.util
        from alembic.migration import MigrationContext
        from alembic.operations import Operations

        filename = Path("alembic/versions/0146_pwa_feedback_owner.py")
        spec = importlib.util.spec_from_file_location("test_0146_pwa_feedback", filename)
        revision = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(revision)

        engine = sa.create_engine("sqlite:///:memory:")
        meta = sa.MetaData()
        sa.Table(
            "users", meta, sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("telegram_id", sa.BigInteger, unique=True, nullable=True),
        )
        sa.Table(
            "bot_feedbacks", meta, sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("user_id", sa.Integer, nullable=False),
            sa.Column("telegram_id", sa.BigInteger, nullable=False),
        )
        sa.Table(
            "release_feedback_campaigns", meta,
            sa.Column("id", sa.Integer, primary_key=True),
        )
        for table in ("release_feedback_deliveries", "release_feedback_responses"):
            sa.Table(
                table, meta, sa.Column("id", sa.Integer, primary_key=True),
                sa.Column("campaign_id", sa.Integer, nullable=False),
                sa.Column("user_telegram_id", sa.BigInteger, nullable=False),
                sa.UniqueConstraint("campaign_id", "user_telegram_id",
                    name=f"uq_{table}_campaign_user"),
            )
        meta.create_all(engine)
        try:
            with engine.begin() as conn:
                conn.execute(sa.text("INSERT INTO users VALUES (1,1001),(2,NULL),(3,NULL)"))
                conn.execute(sa.text("INSERT INTO bot_feedbacks VALUES (1,1,1001)"))
                conn.execute(sa.text("INSERT INTO release_feedback_campaigns VALUES (77)"))
                for table in ("release_feedback_deliveries", "release_feedback_responses"):
                    conn.execute(sa.text(
                        f"INSERT INTO {table} (id,campaign_id,user_telegram_id) "
                        "VALUES (1,77,1001),(2,77,9999)"
                    ))
                with Operations.context(MigrationContext.configure(conn)):
                    revision.upgrade()
                    revision.upgrade()  # Empty/latest QA and real legacy both supported
                self.assertTrue(sa.inspect(conn).get_columns("bot_feedbacks"))
                for table in ("release_feedback_deliveries", "release_feedback_responses"):
                    self.assertEqual(
                        conn.execute(sa.text(
                            f"SELECT user_id FROM {table} ORDER BY id"
                        )).scalars().all(), [1, None],
                    )
                    conn.execute(sa.text(
                        f"INSERT INTO {table} (id,campaign_id,user_id,user_telegram_id) "
                        "VALUES (3,77,2,NULL),(4,77,3,NULL)"
                    ))
                    with self.assertRaises(IntegrityError):
                        with conn.begin_nested():
                            conn.execute(sa.text(
                                f"INSERT INTO {table} "
                                "(id,campaign_id,user_id,user_telegram_id) "
                                "VALUES (5,77,2,NULL)"
                            ))
                with self.assertRaisesRegex(RuntimeError, "Refusing downgrade"):
                    with Operations.context(MigrationContext.configure(conn)):
                        revision.downgrade()
                self.assertEqual(conn.execute(sa.text(
                    "SELECT COUNT(*) FROM release_feedback_responses "
                    "WHERE user_telegram_id IS NULL"
                )).scalar_one(), 2)
        finally:
            engine.dispose()

    def test_0146_feedback_migration_accepts_empty_latest_orm_qa_baseline(self):
        """The QA bootstrap uses latest empty ORM tables, not old 0145 DDL."""
        import importlib.util
        from alembic.migration import MigrationContext
        from alembic.operations import Operations

        path = Path("alembic/versions/0146_pwa_feedback_owner.py")
        spec = importlib.util.spec_from_file_location("test_0146_current", path)
        revision = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(revision)

        engine = sa.create_engine("sqlite:///:memory:")
        try:
            with engine.begin() as conn:
                # Register metadata in the existing module-level Base.
                Base.metadata.create_all(conn)
                with Operations.context(MigrationContext.configure(conn)):
                    revision.upgrade()
                    revision.upgrade()
                for table in ("release_feedback_deliveries", "release_feedback_responses"):
                    columns = {c["name"]: c for c in sa.inspect(conn).get_columns(table)}
                    self.assertTrue(columns["user_telegram_id"]["nullable"])
                    self.assertIn("user_id", columns)
                    constraints = {item["name"] for item in sa.inspect(conn).get_unique_constraints(table)}
                    self.assertIn(f"uq_{table}_campaign_account", constraints)
                    indexes = {item["name"] for item in sa.inspect(conn).get_indexes(table)}
                    self.assertIn(f"ix_{table}_user_id", indexes)
        finally:
            engine.dispose()

    async def test_pwa_feedback_choices_reuse_existing_localized_bot_options(self):
        """PWA labels come from the live bot catalog; the app lists its own features."""
        from app.api.pwa_auth import _pwa_feedback_choices
        from app.bot.keyboards.feedback import (
            APP_LIKED_OPTIONS as LIKED_OPTIONS, DISLIKED_OPTIONS, LIKE_SUB_OPTIONS,
            PAID_OPTIONS, APP_PAID_SUB_POSITIVE as PAID_SUB_POSITIVE, PAID_SUB_NEGATIVE,
            feedback_like_label, feedback_dislike_label, feedback_sub_label,
            feedback_paid_label,
        )
        from app.repositories.bot_feedback_repo import BotFeedbackRepository
        for lang in ("uz", "ru", "tj"):
            unpaid = _pwa_feedback_choices(lang, paid=False)
            paid = _pwa_feedback_choices(lang, paid=True)
            self.assertEqual(unpaid["liked"], [
                {"code":code, "label":feedback_like_label(code, lang)}
                for code in LIKED_OPTIONS
            ])
            self.assertEqual(unpaid["disliked"], [
                {"code":code, "label":feedback_dislike_label(code, lang)}
                for code in DISLIKED_OPTIONS
            ])
            for parent, codes in LIKE_SUB_OPTIONS.items():
                self.assertEqual(unpaid["liked_sub"][parent], [
                    {"code":code, "label":feedback_sub_label(code, lang)}
                    for code in codes
                ])
            self.assertEqual(unpaid["disliked_detail_required"],
                             ["other", "pace", "unclear"])
            self.assertEqual(paid["paid"], [
                {"code":code, "label":feedback_paid_label(code, lang)}
                for code in PAID_OPTIONS
            ])
            self.assertEqual(
                [choice["code"] for choice in paid["paid_sub_positive"]],
                list(PAID_SUB_POSITIVE),
            )
            self.assertEqual(
                [choice["code"] for choice in paid["paid_sub_negative"]],
                list(PAID_SUB_NEGATIVE),
            )
            self.assertEqual(_pwa_feedback_choices("not-a-language", paid=False),
                             _pwa_feedback_choices("ru", paid=False))
            # A first answer recorded in the bot (e.g. "photo") stays selectable.
            resumed = _pwa_feedback_choices(lang, paid=False, current="photo")
            self.assertIn("photo", [choice["code"] for choice in resumed["liked"]])
            self.assertEqual(resumed["liked"][-1]["code"], "other")
            self.assertNotIn("photo", [choice["code"] for choice in unpaid["liked"]])

        async with self.sessions() as db:
            person = await db.get(User, 1)
            person.language = "tj"
            person.created_at = datetime.now(timezone.utc) - timedelta(days=3)
            row = await BotFeedbackRepository(db).create_pending(person)
            feedback_id = row.id
            await db.commit()
        state = await self.begin()
        await self.callback(state)
        response = await self.client.get("/api/v3/pwa/feedback/available")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["ordinary"]["feedback_id"], feedback_id)
        self.assertEqual(
            response.json()["ordinary"]["choices"],
            _pwa_feedback_choices("tj", paid=False),
        )
        # A prepared eligible account sees exactly the same server choices.
        async with self.sessions() as db:
            person = await db.get(User, 1)
            person.created_at = datetime.now(timezone.utc) - timedelta(days=3)
            await db.commit()
        session = (await self.client.get("/api/v3/pwa-auth/session")).json()
        prepared = await self.client.post(
            "/api/v3/pwa/feedback/ordinary/prepare",
            json={}, headers={
                "Origin": ORIGIN, "X-HSK-PWA-CSRF": session["csrf"],
            },
        )
        self.assertEqual(prepared.status_code, 200, prepared.text)
        self.assertEqual(
            prepared.json()["ordinary"]["choices"],
            _pwa_feedback_choices("tj", paid=False),
        )

    async def test_pwa_feedback_get_and_prepare_share_original_eligibility(self):
        """A stale or too-new owner cannot see an ordinary prompt via GET."""
        from app.repositories.bot_feedback_repo import BotFeedbackRepository

        async with self.sessions() as db:
            owner = await db.get(User, 1)
            row = await BotFeedbackRepository(db).create_pending(owner)
            feedback_id = row.id
            await db.commit()

        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        get_url = "/api/v3/pwa/feedback/available"
        post_url = "/api/v3/pwa/feedback/ordinary/prepare"
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        self.assertIsNone((await self.client.get(get_url)).json()["ordinary"])
        self.assertIsNone((await self.client.post(
            post_url, headers=headers, json={},
        )).json()["ordinary"])

        async with self.sessions() as db:
            owner = await db.get(User, 1)
            owner.created_at = datetime.now(timezone.utc) - timedelta(days=3)
            owner.last_active_at = datetime.now(timezone.utc) - timedelta(days=8)
            await db.commit()
        self.assertIsNone((await self.client.get(get_url)).json()["ordinary"])
        self.assertIsNone((await self.client.post(
            post_url, headers=headers, json={},
        )).json()["ordinary"])

        async with self.sessions() as db:
            owner = await db.get(User, 1)
            owner.last_active_at = datetime.now(timezone.utc)
            await db.commit()
        fetched = await self.client.get(get_url)
        self.assertEqual(fetched.status_code, 200, fetched.text)
        self.assertEqual(fetched.json()["ordinary"]["feedback_id"], feedback_id)
        prepared = await self.client.post(post_url, headers=headers, json={})
        self.assertEqual(prepared.status_code, 200, prepared.text)
        self.assertEqual(prepared.json()["ordinary"]["feedback_id"], feedback_id)

    async def test_pwa_lesson_feedback_requires_server_saved_lesson_and_existing_eligibility(self):
        """Course feedback cannot be opened from a client-only completion claim."""
        from app.db.models.bot_feedback import BotFeedback

        path = "/api/v3/pwa/feedback/lesson/prepare"
        payload = {"lesson_id": 1, "level": "hsk1"}
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN}, json=payload,
        )).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        self.assertEqual((await self.client.post(
            path, headers={**headers, "X-Telegram-Init-Data": "forged"}, json=payload,
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            path, headers={"Origin": "https://evil.test", "X-HSK-PWA-CSRF": csrf},
            json=payload,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            path, headers=headers, json={**payload, "user_id": 2},
        )).status_code, 422)

        async with self.sessions() as db:
            owner = await db.get(User, 1)
            owner.created_at = datetime.now(timezone.utc) - timedelta(days=3)
            owner.last_active_at = datetime.now(timezone.utc)
            db.add(CourseProgress(
                user_id=1, level="hsk1", completed_lessons_count=0,
            ))
            await db.commit()
        incomplete = await self.client.post(path, headers=headers, json=payload)
        self.assertEqual(incomplete.status_code, 409, incomplete.text)
        self.assertEqual(incomplete.json()["error"], "lesson_not_completed")

        async with self.sessions() as db:
            progress = await db.get(CourseProgress, 1)
            progress.completed_lessons_count = 1
            await db.commit()
        wrong_level = await self.client.post(
            path, headers=headers, json={"lesson_id": 1, "level": "hsk2"},
        )
        self.assertEqual(wrong_level.status_code, 409, wrong_level.text)
        future_lesson = await self.client.post(
            path, headers=headers, json={"lesson_id": 2, "level": "hsk1"},
        )
        self.assertEqual(future_lesson.status_code, 409, future_lesson.text)

        prepared = await self.client.post(path, headers=headers, json=payload)
        self.assertEqual(prepared.status_code, 200, prepared.text)
        feedback_id = prepared.json()["ordinary"]["feedback_id"]
        repeated = await self.client.post(path, headers=headers, json=payload)
        self.assertEqual(repeated.json()["ordinary"]["feedback_id"], feedback_id)
        async with self.sessions() as db:
            rows = (await db.execute(
                select(BotFeedback).where(BotFeedback.user_id == 1)
            )).scalars().all()
            self.assertEqual(len(rows), 1, "existing BotFeedback remains idempotent per learner")

    async def test_pwa_feedback_administrator_reply_uses_current_linked_account(self):
        """Admin reply never tries a provider-only NULL or historical TG ID."""
        from app.repositories.bot_feedback_repo import BotFeedbackRepository
        from app.bot.handlers.feedback import _admin_feedback_reply_recipient, _load_feedback_context
        from app.bot.handlers.release_feedback import _locked_telegram_feedback_user

        async with self.sessions() as db:
            db.add(user(2, None))
            db.add(user(3, None))
            await db.flush()
            owner = await db.get(User, 2)
            feedback = await BotFeedbackRepository(db).create_pending(owner)
            self.assertIsNone(await _admin_feedback_reply_recipient(db, feedback))
            owner.telegram_id = 2002
            await db.flush()
            linked = await _admin_feedback_reply_recipient(db, feedback)
            self.assertEqual(linked.id, 2)
            self.assertEqual(linked.telegram_id, 2002)
            self.assertIsNone(feedback.telegram_id)
            _, matched_feedback, matched_owner = await _load_feedback_context(
                db, 2002, feedback.id,
            )
            self.assertEqual(matched_feedback.id, feedback.id)
            self.assertEqual(matched_owner.id, 2)
            _, rejected, rejected_user = await _load_feedback_context(
                db, 1001, feedback.id,
            )
            self.assertIsNone(rejected)
            self.assertIsNone(rejected_user)
            self.assertEqual(
                (await _locked_telegram_feedback_user(db, 2002)).id, 2
            )
            self.assertIsNone(await _locked_telegram_feedback_user(db, 0))
            owner.telegram_id = None
            await db.flush()
            self.assertIsNone(await _admin_feedback_reply_recipient(db, feedback))
            await db.rollback()

    async def test_pwa_feedback_prepare_preserves_bot_cooldown_and_canonical_owner(self):
        """Browser cannot manufacture recipients or repeatedly create due rows."""
        from app.db.models.bot_feedback import BotFeedback
        from app.repositories.bot_feedback_repo import BotFeedbackRepository

        url = "/api/v3/pwa/feedback/ordinary/prepare"
        feed_url = "/api/v3/pwa/feedback/available"
        self.assertEqual((await self.client.get(feed_url)).status_code, 401)
        self.assertEqual((await self.client.post(
            url, headers={"Origin": ORIGIN}, json={},
        )).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        session = (await self.client.get("/api/v3/pwa-auth/session")).json()
        csrf = session["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        self.assertEqual((await self.client.post(
            url, headers={"Origin": ORIGIN}, json={},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={"user_id": 2},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            url, headers={**headers, "X-Telegram-Init-Data": "fake"}, json={},
        )).status_code, 422)
        young = await self.client.post(url, headers=headers, json={})
        self.assertEqual(young.status_code, 200, young.text)
        self.assertIsNone(young.json()["ordinary"])
        async with self.sessions() as db:
            owner = await db.get(User, 1)
            owner.created_at = datetime.now(timezone.utc) - timedelta(days=3)
            await db.commit()
        ready = await self.client.post(url, headers=headers, json={})
        self.assertEqual(ready.status_code, 200, ready.text)
        feedback_id = ready.json()["ordinary"]["feedback_id"]
        self.assertIsInstance(feedback_id, int)
        again = await self.client.post(url, headers=headers, json={})
        self.assertEqual(again.json()["ordinary"]["feedback_id"], feedback_id)
        projected = (await self.client.get(feed_url)).json()
        self.assertEqual(projected["ordinary"]["feedback_id"], feedback_id)
        self.assertEqual(projected["release"], [])
        async with self.sessions() as db:
            pending = (await db.execute(
                select(BotFeedback).where(BotFeedback.user_id == 1)
            )).scalars().all()
            self.assertEqual(len(pending), 1)
            self.assertIsNone(pending[0].prompted_at)
            # One account cannot bypass the existing two-attempt limit by
            # fetching the same prompt in Safari or from the home screen.
            pending[0].prompt_attempts = 2
            await db.commit()
        self.assertIsNone((await self.client.post(
            url, headers=headers, json={},
        )).json()["ordinary"])
        self.assertIsNone((await self.client.get(feed_url)).json()["ordinary"])
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(feed_url)).status_code, 503)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={},
        )).status_code, 503)

    async def test_pwa_admin_feedback_notified_only_after_commit_and_once(self):
        """Accepted PWA answers use existing Admin channel; replay does not."""
        from app.db.models.release_feedback import (
            ReleaseFeedbackCampaign, ReleaseFeedbackDelivery,
        )
        from app.repositories.bot_feedback_repo import BotFeedbackRepository
        from unittest.mock import patch, AsyncMock

        async with self.sessions() as db:
            db.add(ReleaseFeedbackCampaign(
                id=86, title="PWA admin parity", status="sent",
                send_at=datetime.now(timezone.utc) - timedelta(days=1),
            ))
            await db.flush()
            db.add(ReleaseFeedbackDelivery(
                campaign_id=86, user_id=1, user_telegram_id=1001,
                status="sent",
            ))
            feedback = await BotFeedbackRepository(db).create_pending(await db.get(User, 1))
            feedback_id = feedback.id
            await db.commit()
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        with patch("app.services.admin_notify_service.AdminNotifyService") as admin:
            instance = admin.return_value
            instance.notify_bot_feedback = AsyncMock()
            instance.notify_release_feedback_response = AsyncMock()
            ordinary = await self.client.post(
                "/api/v3/pwa/feedback/ordinary/submit",
                headers=headers,
                json={
                    "feedback_id": feedback_id, "liked_code": "photo",
                    "liked_sub_code": "translate", "disliked_code": "price",
                },
            )
            self.assertEqual(ordinary.status_code, 200, ordinary.text)
            instance.notify_bot_feedback.assert_awaited_once()
            self.assertEqual(
                instance.notify_bot_feedback.await_args.kwargs["user"].id, 1
            )
            self.assertEqual((await self.client.post(
                "/api/v3/pwa/feedback/ordinary/submit", headers=headers,
                json={"feedback_id": feedback_id, "liked_code": "photo",
                      "liked_sub_code": "translate", "disliked_code": "price"},
            )).status_code, 409)
            instance.notify_bot_feedback.assert_awaited_once()

            answer = await self.client.post(
                "/api/v3/pwa/feedback/release/respond", headers=headers,
                json={"campaign_id": 86, "rating": 5},
            )
            self.assertEqual(answer.status_code, 200, answer.text)
            instance.notify_release_feedback_response.assert_awaited_once()
            self.assertEqual(
                instance.notify_release_feedback_response.await_args.kwargs["user"].id, 1
            )
            self.assertEqual((await self.client.post(
                "/api/v3/pwa/feedback/release/respond", headers=headers,
                json={"campaign_id": 86, "rating": 5},
            )).status_code, 409)
            instance.notify_release_feedback_response.assert_awaited_once()

    async def test_pwa_admin_feedback_transport_failure_does_not_rollback_answer(self):
        from app.repositories.bot_feedback_repo import BotFeedbackRepository
        from app.db.models.bot_feedback import BotFeedback
        from unittest.mock import patch, AsyncMock

        async with self.sessions() as db:
            item = await BotFeedbackRepository(db).create_pending(await db.get(User, 1))
            feedback_id = item.id
            await db.commit()
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        with patch("app.services.admin_notify_service.AdminNotifyService") as admin:
            admin.return_value.notify_bot_feedback = AsyncMock(
                side_effect=RuntimeError("simulated admin outage")
            )
            accepted = await self.client.post(
                "/api/v3/pwa/feedback/ordinary/submit",
                headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf},
                json={"feedback_id": feedback_id, "liked_code": "answers",
                      "liked_sub_code": "speed", "disliked_code": "price"},
            )
            self.assertEqual(accepted.status_code, 200, accepted.text)
        async with self.sessions() as db:
            stored = await db.get(BotFeedback, feedback_id)
            self.assertEqual(stored.status, "completed")
            self.assertIsNotNone(stored.reward_granted_at)

    async def test_pwa_ordinary_feedback_submit_reuses_one_bot_reward_and_locked_owner(self):
        from app.db.models.bot_feedback import BotFeedback
        from app.repositories.bot_feedback_repo import BotFeedbackRepository

        url = "/api/v3/pwa/feedback/ordinary/submit"
        async with self.sessions() as db:
            actor = await db.get(User, 1)
            feedback = await BotFeedbackRepository(db).create_pending(actor)
            feedback_id = feedback.id
            await db.commit()
        state = await self.begin()
        await self.callback(state)
        session = (await self.client.get("/api/v3/pwa-auth/session")).json()
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": session["csrf"]}
        valid = {
            "feedback_id": feedback_id,
            "liked_code": "course", "liked_sub_code": "lessons",
            "disliked_code": "unclear", "disliked_detail_text": "Need clearer examples",
        }
        self.assertEqual((await self.client.post(
            url, headers={"Origin": ORIGIN}, json=valid,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={**valid, "user_id": 2},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={**valid, "disliked_detail_text": None},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={**valid, "feedback_id": feedback_id + 1},
        )).status_code, 404)
        accepted = await self.client.post(url, headers=headers, json=valid)
        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertTrue(accepted.json()["completed"])
        replay = await self.client.post(url, headers=headers, json=valid)
        self.assertEqual(replay.status_code, 409, replay.text)
        async with self.sessions() as db:
            stored = await db.get(BotFeedback, feedback_id)
            owner = await db.get(User, 1)
            self.assertEqual(stored.status, "completed")
            self.assertEqual(stored.liked_code, "course")
            self.assertEqual(stored.disliked_code, "unclear")
            self.assertEqual(stored.disliked_text, "Need clearer examples")
            self.assertIsNotNone(stored.reward_granted_at)
            self.assertEqual(owner.status, "active")
            self.assertIsNotNone(owner.end_date)

    async def test_telegram_release_reward_refuses_undelivered_or_failed_campaign(self):
        """Telegram callback data alone must not grant another user's trial."""
        from app.bot.handlers.release_feedback import release_feedback_user_callback
        from app.db.models.release_feedback import (
            ReleaseFeedbackCampaign, ReleaseFeedbackDelivery,
        )
        from unittest.mock import patch, AsyncMock

        async with self.sessions() as db:
            db.add(ReleaseFeedbackCampaign(
                id=97, title="Private rating campaign", status="sent",
                send_at=datetime.now(timezone.utc) - timedelta(hours=2),
            ))
            await db.commit()

        callback = SimpleNamespace(
            data="relfb:97:try",
            from_user=SimpleNamespace(id=1001),
            answer=AsyncMock(),
            message=SimpleNamespace(message_id=15),
        )
        state = SimpleNamespace(set_state=AsyncMock(), update_data=AsyncMock())
        with patch("app.services.release_feedback_service.ReleaseFeedbackService.grant_trial_access",
                   new_callable=AsyncMock) as grant:
            async with self.sessions() as db:
                await release_feedback_user_callback(callback, state, db)
            grant.assert_not_awaited()
            self.assertTrue(callback.answer.await_args.kwargs["show_alert"])

            async with self.sessions() as db:
                db.add(ReleaseFeedbackDelivery(
                    campaign_id=97, user_id=1, user_telegram_id=1001,
                    status="failed",
                ))
                await db.commit()
            callback.answer.reset_mock()
            async with self.sessions() as db:
                await release_feedback_user_callback(callback, state, db)
            grant.assert_not_awaited()
            self.assertTrue(callback.answer.await_args.kwargs["show_alert"])

        # The actual sent delivery remains eligible for rating: the guard
        # may not disable legitimate Telegram feedback during rollout.
        async with self.sessions() as db:
            delivery = (await db.execute(
                select(ReleaseFeedbackDelivery).where(
                    ReleaseFeedbackDelivery.campaign_id == 97,
                )
            )).scalar_one()
            delivery.status = "sent"
            await db.commit()
        callback.data = "relfb:97:rate:1"
        callback.answer.reset_mock()
        with patch("app.bot.handlers.release_feedback._edit_user_feedback_message",
                   new_callable=AsyncMock):
            async with self.sessions() as db:
                await release_feedback_user_callback(callback, state, db)
            state.set_state.assert_awaited_once()
            state.update_data.assert_awaited_once()
            self.assertFalse(callback.answer.await_args.kwargs.get("show_alert", False))

    async def test_pwa_release_comment_after_rating_does_not_repeat_reward(self):
        from app.db.models.release_feedback import (
            ReleaseFeedbackCampaign, ReleaseFeedbackDelivery, ReleaseFeedbackResponse,
        )
        from app.db.models.discount_campaign import DiscountCampaign
        from unittest.mock import patch, AsyncMock

        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add(user(2, None))
            db.add(ReleaseFeedbackCampaign(
                id=88, title="Optional rating comment", status="sent",
                send_at=now - timedelta(days=1),
            ))
            db.add(ReleaseFeedbackCampaign(
                id=89, title="Other account rating", status="sent",
                send_at=now - timedelta(days=1),
            ))
            await db.flush()
            db.add(ReleaseFeedbackDelivery(
                campaign_id=88, user_id=1, user_telegram_id=1001,
                status="clicked",
            ))
            db.add(ReleaseFeedbackDelivery(
                campaign_id=89, user_id=2, user_telegram_id=None,
                status="sent",
            ))
            await db.commit()
        state = await self.begin()
        await self.callback(state)
        session = (await self.client.get("/api/v3/pwa-auth/session")).json()
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": session["csrf"]}
        url = "/api/v3/pwa/feedback/release/comment"
        valid = {"campaign_id": 88, "comment_text": "Clearer lessons are useful"}
        self.assertEqual((await self.client.post(
            url, json=valid, headers={"Origin": ORIGIN},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            url, json={**valid, "user_id": 2}, headers=headers,
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            url, json={**valid, "comment_text": " "}, headers=headers,
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            url, json={**valid, "campaign_id": 89}, headers=headers,
        )).status_code, 404)
        self.assertEqual((await self.client.post(
            url, json=valid, headers=headers,
        )).status_code, 409)
        rated = await self.client.post(
            "/api/v3/pwa/feedback/release/respond",
            headers=headers, json={"campaign_id": 88, "rating": 5},
        )
        self.assertEqual(rated.status_code, 200, rated.text)
        original_discount_id = rated.json()["discount_campaign_id"]
        original_trial_until = rated.json()["trial_until"]
        with patch("app.services.admin_notify_service.AdminNotifyService") as notify:
            notify.return_value.notify_release_feedback_response = AsyncMock()
            added = await self.client.post(url, json=valid, headers=headers)
            self.assertEqual(added.status_code, 200, added.text)
            self.assertTrue(added.json()["updated"])
            notify.return_value.notify_release_feedback_response.assert_awaited_once()
            self.assertEqual(
                notify.return_value.notify_release_feedback_response.await_args.kwargs["event"],
                "comment",
            )
            retry = await self.client.post(url, json=valid, headers=headers)
            self.assertEqual(retry.status_code, 200, retry.text)
            self.assertFalse(retry.json()["updated"])
            notify.return_value.notify_release_feedback_response.assert_awaited_once()
        async with self.sessions() as db:
            response = (await db.execute(
                select(ReleaseFeedbackResponse).where(
                    ReleaseFeedbackResponse.campaign_id == 88,
                )
            )).scalar_one()
            self.assertEqual(response.comment_text, valid["comment_text"])
            self.assertEqual(response.rating, 5)
            self.assertEqual(response.discount_campaign_id, original_discount_id)
            self.assertEqual(response.user_id, 1)
            discounts = (await db.execute(
                select(DiscountCampaign).where(DiscountCampaign.target_user_id == 1)
            )).scalars().all()
            self.assertEqual(len(discounts), 1)
            delivery = (await db.execute(
                select(ReleaseFeedbackDelivery).where(
                    ReleaseFeedbackDelivery.campaign_id == 88,
                )
            )).scalar_one()
            self.assertEqual(
                delivery.trial_granted_until.replace(tzinfo=timezone.utc).isoformat(),
                original_trial_until,
            )

    async def test_pwa_release_sending_campaign_matches_delivered_telegram_recipient(self):
        """One recipient can answer after delivery while the larger batch runs.

        A merely queued/failed recipient does not gain a discount or trial.
        """
        from app.db.models.release_feedback import (
            ReleaseFeedbackCampaign, ReleaseFeedbackDelivery, ReleaseFeedbackResponse,
        )
        from app.db.models.discount_campaign import DiscountCampaign

        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            for cid in (95, 96):
                db.add(ReleaseFeedbackCampaign(
                    id=cid, title=f"Sending batch {cid}", status="sending",
                    send_at=now - timedelta(hours=1),
                ))
            await db.flush()
            db.add(ReleaseFeedbackDelivery(
                campaign_id=95, user_id=1, user_telegram_id=1001, status="sent",
            ))
            db.add(ReleaseFeedbackDelivery(
                campaign_id=96, user_id=1, user_telegram_id=1001, status="failed",
            ))
            await db.commit()

        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        listed = (await self.client.get("/api/v3/pwa/feedback/available")).json()
        self.assertEqual(
            [item["campaign_id"] for item in listed["release"]], [95],
        )
        self.assertEqual((await self.client.post(
            "/api/v3/pwa/feedback/release/respond", headers=headers,
            json={"campaign_id": 96, "rating": 5},
        )).status_code, 404)
        accepted = await self.client.post(
            "/api/v3/pwa/feedback/release/respond", headers=headers,
            json={"campaign_id": 95, "rating": 5},
        )
        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertIsInstance(accepted.json()["discount_campaign_id"], int)
        self.assertTrue(accepted.json()["trial_until"])
        comment = await self.client.post(
            "/api/v3/pwa/feedback/release/comment", headers=headers,
            json={"campaign_id": 95, "comment_text": "Useful new lesson"},
        )
        self.assertEqual(comment.status_code, 200, comment.text)
        self.assertTrue(comment.json()["updated"])
        self.assertEqual((await self.client.post(
            "/api/v3/pwa/feedback/release/respond", headers=headers,
            json={"campaign_id": 95, "rating": 5},
        )).status_code, 409)
        async with self.sessions() as db:
            replies = (await db.execute(
                select(ReleaseFeedbackResponse)
            )).scalars().all()
            self.assertEqual(len(replies), 1)
            self.assertEqual(replies[0].campaign_id, 95)
            self.assertEqual(replies[0].comment_text, "Useful new lesson")
            coupons = (await db.execute(
                select(DiscountCampaign)
            )).scalars().all()
            self.assertEqual(len(coupons), 1)
            self.assertEqual(coupons[0].target_user_id, 1)

    async def test_pwa_release_rating_requires_delivered_canonical_owner_and_one_reward(self):
        from app.db.models.release_feedback import (
            ReleaseFeedbackCampaign, ReleaseFeedbackDelivery, ReleaseFeedbackResponse,
        )
        from app.db.models.discount_campaign import DiscountCampaign

        url = "/api/v3/pwa/feedback/release/respond"
        order = {"campaign_id": 81, "rating": 5}
        self.assertEqual((await self.client.post(
            url, headers={"Origin": ORIGIN}, json=order,
        )).status_code, 401)
        async with self.sessions() as db:
            db.add(user(2, None))
            db.add(ReleaseFeedbackCampaign(
                id=81, title="Verified release", status="sent",
                send_at=datetime.now(timezone.utc) - timedelta(days=1),
            ))
            db.add(ReleaseFeedbackCampaign(
                id=82, title="Never delivered", status="sent",
                send_at=datetime.now(timezone.utc) - timedelta(days=1),
            ))
            await db.flush()
            db.add(ReleaseFeedbackDelivery(
                campaign_id=81, user_id=1, user_telegram_id=1001,
                status="sent",
            ))
            db.add(ReleaseFeedbackDelivery(
                campaign_id=82, user_id=2, user_telegram_id=None,
                status="sent",
            ))
            await db.commit()
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        self.assertEqual((await self.client.post(
            url, headers={"Origin": ORIGIN}, json=order,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={**order, "user_id": 2},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={"campaign_id": 82, "rating": 5},
        )).status_code, 404)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={"campaign_id": 81, "rating": 1},
        )).status_code, 422)
        good = await self.client.post(url, headers=headers, json=order)
        self.assertEqual(good.status_code, 200, good.text)
        self.assertTrue(good.json()["trial_until"])
        discount_id = good.json()["discount_campaign_id"]
        self.assertIsInstance(discount_id, int)
        self.assertEqual(good.headers.get("cache-control"), "no-store")
        repeated = await self.client.post(url, headers=headers, json=order)
        self.assertEqual(repeated.status_code, 409, repeated.text)
        async with self.sessions() as db:
            replies = (await db.execute(
                select(ReleaseFeedbackResponse)
            )).scalars().all()
            self.assertEqual(len(replies), 1)
            self.assertEqual(replies[0].user_id, 1)
            self.assertEqual(replies[0].discount_campaign_id, discount_id)
            discounts = (await db.execute(
                select(DiscountCampaign)
            )).scalars().all()
            self.assertEqual(len(discounts), 1)
            self.assertEqual(discounts[0].target_user_id, 1)
            learner = await db.get(User, 1)
            self.assertEqual(learner.status, "active")

    async def test_pwa_release_feedback_availability_requires_existing_sent_delivery(self):
        """No unrelated campaign, unsent draft or already answered release leaks."""
        from app.db.models.release_feedback import (
            ReleaseFeedbackCampaign, ReleaseFeedbackDelivery, ReleaseFeedbackResponse,
        )
        from app.repositories.release_feedback_repo import ReleaseFeedbackRepository

        async with self.sessions() as db:
            db.add(user(2, None))
            now = datetime.now(timezone.utc)
            for cid, status in ((71, "sent"), (72, "scheduled"), (73, "sent"),
                                (74, "sent"), (75, "sending"), (76, "sending")):
                db.add(ReleaseFeedbackCampaign(
                    id=cid, title=f"Campaign {cid}", status=status,
                    send_at=now - timedelta(days=1),
                ))
            await db.flush()
            db.add(ReleaseFeedbackDelivery(
                campaign_id=71, user_id=1, user_telegram_id=1001,
                status="sent",
            ))
            db.add(ReleaseFeedbackDelivery(
                campaign_id=72, user_id=1, user_telegram_id=1001,
                status="sent",
            ))
            db.add(ReleaseFeedbackDelivery(
                campaign_id=73, user_id=2, user_telegram_id=None,
                status="sent",
            ))
            # A "try" click must not make a still-unanswered release vanish.
            db.add(ReleaseFeedbackDelivery(
                campaign_id=74, user_id=1, user_telegram_id=1001,
                status="clicked",
            ))
            db.add(ReleaseFeedbackDelivery(
                campaign_id=75, user_id=1, user_telegram_id=1001,
                status="sent",
            ))
            db.add(ReleaseFeedbackDelivery(
                campaign_id=76, user_id=1, user_telegram_id=1001,
                status="failed",
            ))
            await db.commit()
        state = await self.begin()
        await self.callback(state)
        url = "/api/v3/pwa/feedback/available"
        ready = await self.client.get(url)
        self.assertEqual(ready.status_code, 200, ready.text)
        self.assertEqual(
            [item["campaign_id"] for item in ready.json()["release"]], [75, 74, 71],
        )
        self.assertNotIn("media_file_id", ready.text)
        async with self.sessions() as db:
            owner = await db.get(User, 1)
            await ReleaseFeedbackRepository(db).create_response(
                campaign_id=71, user=owner, rating=5,
            )
            await db.commit()
        self.assertEqual(
            [item["campaign_id"] for item in (await self.client.get(url)).json()["release"]],
            [75, 74],
        )

    async def test_pwa_inbox_uses_canonical_owner_and_does_not_invent_notices(self):
        url = "/api/v3/pwa/notifications"
        self.assertEqual((await self.client.get(url)).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        with patch(
            "app.services.course_notification_service.CourseNotificationService.list_for_user",
            new_callable=AsyncMock,
        ) as inbox:
            inbox.return_value = [
                {"id": 5, "key": "course_progress", "body": "Existing notice"}
            ]
            response = await self.client.get(url)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["notifications"][0]["id"], 5)
            self.assertEqual(response.headers.get("cache-control"), "no-store")
            self.assertEqual(inbox.await_args.args[0].id, 1)
            inbox.return_value = []
            empty = await self.client.get(url)
            self.assertEqual(empty.json()["notifications"], [])
        # Read-only content must not manufacture Telegram/Android delivery state.
        self.assertEqual(
            (await self.client.get("/api/v3/native-auth/identities")).status_code, 401
        )

    async def test_pwa_recognition_reuses_original_html_and_requires_browser_cookie(self):
        path = "/iphone-pwa/practice/recognition"
        anonymous = await self.client.get(path, follow_redirects=False)
        self.assertEqual(anonymous.status_code, 303, anonymous.text)
        self.assertEqual(anonymous.headers["location"], "/iphone-pwa")
        state = await self.begin()
        await self.callback(state)
        page = await self.client.get(path)
        self.assertEqual(page.status_code, 200, page.text[:150])
        # Authorized HTML shells revalidate (ETag) instead of re-downloading.
        self.assertEqual(page.headers.get("cache-control"), "private, no-cache")
        self.assertTrue(page.headers.get("etag", "").startswith('W/"'))
        self.assertEqual(page.headers["x-frame-options"], "DENY")
        self.assertIn('location.pathname==="/iphone-pwa/practice/recognition"', page.text)
        self.assertIn('function initData()', page.text)
        self.assertIn('recognitionPost("/api/v3/practice/daily-gate"', page.text)
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(path)).status_code, 503)

    async def test_pwa_memorize_reuses_original_html_with_account_cookie(self):
        path = "/iphone-pwa/practice/memorize"
        anonymous = await self.client.get(path, follow_redirects=False)
        self.assertEqual(anonymous.status_code, 303)
        self.assertEqual(anonymous.headers["location"], "/iphone-pwa")
        state = await self.begin()
        await self.callback(state)
        page = await self.client.get(path)
        self.assertEqual(page.status_code, 200, page.text[:160])
        # Authorized HTML shells revalidate (ETag) instead of re-downloading.
        self.assertEqual(page.headers.get("cache-control"), "private, no-cache")
        self.assertTrue(page.headers.get("etag", "").startswith('W/"'))
        self.assertEqual(page.headers.get("x-frame-options"), "DENY")
        self.assertIn('PWA_MEMORIZE_HOST=location.pathname==="/iphone-pwa/practice/memorize"', page.text)
        self.assertIn('LV_READY.then(function(){return runGate(ref)}).then', page.text)
        self.assertNotIn("maximum-scale=1", page.text)
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(path)).status_code, 503)

    def test_pwa_memorize_shares_gate_and_owner_scoped_local_mastery(self):
        source = (Path("app/static") / "course_v3_memorize.html").read_text(encoding="utf-8")
        self.assertIn('"/api/v3/practice/daily-gate":"/api/v3/pwa/practice/daily-gate"', source)
        self.assertIn('"/api/v3/practice/report":"/api/v3/pwa/practice/report"', source)
        self.assertIn('delete payload.initData;delete payload.user_id;delete payload.telegram_id;', source)
        self.assertIn('"X-HSK-PWA-CSRF":s.csrf', source)
        self.assertIn('"/api/v3/pwa/practice/profile"', source)
        self.assertIn('return "pwa:"+String(PWA_MEMORIZE_SESSION.user_id)', source)
        self.assertIn('if(!PWA_MEMORIZE_HOST&&window.CourseAds)', source)
        self.assertNotIn("user-scalable=no", source)

    async def test_pwa_pronunciation_uses_existing_html_and_verified_voice_actor(self):
        page_url = "/iphone-pwa/practice/pronunciation"
        score_url = "/api/v3/pwa/voice/pronounce"
        anonymous = await self.client.get(page_url, follow_redirects=False)
        self.assertEqual(anonymous.status_code, 303)
        self.assertEqual(anonymous.headers["location"], "/iphone-pwa")
        state = await self.begin()
        await self.callback(state)
        page = await self.client.get(page_url)
        self.assertEqual(page.status_code, 200, page.text[:150])
        # Authorized HTML shells revalidate (ETag) instead of re-downloading.
        self.assertEqual(page.headers.get("cache-control"), "private, no-cache")
        self.assertTrue(page.headers.get("etag", "").startswith('W/"'))
        self.assertEqual(page.headers.get("x-frame-options"), "DENY")
        self.assertIn('PWA_PRONUNCIATION_HOST=location.pathname==="/iphone-pwa/practice/pronunciation"', page.text)
        self.assertIn('LV_READY.then(function(){return runGate(ref)})', page.text)
        self.assertNotIn("maximum-scale=1", page.text)

        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        sample = bytes.fromhex("000000146674797069736f6d") + bytes(1300)
        def params():
            return {
                "data": {"target": "你", "target_pinyin": "nǐ"},
                "files": {"audio": ("speech.mp4", sample, "audio/mp4")},
            }

        missing_csrf = await self.client.post(
            score_url, headers={"Origin": ORIGIN}, **params(),
        )
        self.assertEqual(missing_csrf.status_code, 403)
        foreign = await self.client.post(
            score_url, headers={**headers, "Origin": "https://attacker.test"},
            **params(),
        )
        self.assertEqual(foreign.status_code, 403)
        extra = await self.client.post(
            score_url, headers=headers,
            data={"target": "你", "user_id": "999"},
            files={"audio": ("speech.mp4", sample, "audio/mp4")},
        )
        self.assertEqual(extra.status_code, 422)
        with patch(
            "app.services.voice_practice_service.VoicePracticeService.score_pronunciation",
            new_callable=AsyncMock,
        ) as scorer:
            scorer.return_value = {"ok": True, "score": 81, "passed": True, "heard": "你"}
            good = await self.client.post(score_url, headers=headers, **params())
            self.assertEqual(good.status_code, 200, good.text)
            self.assertEqual(good.json()["score"], 81)
            self.assertEqual(good.headers.get("cache-control"), "no-store")
            self.assertEqual(scorer.await_args.args[0].id, 1)
            self.assertEqual(scorer.await_args.kwargs["language"], "uz")
            self.assertEqual(scorer.await_args.kwargs["level"], "hsk1")
            self.assertEqual(scorer.await_args.kwargs["filename"], "voice.mp4")
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(page_url)).status_code, 503)

    def test_pronunciation_pwa_client_does_not_inject_telegram_identity(self):
        source = (Path("app/static") / "course_v3_pronunciation.html").read_text(encoding="utf-8")
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        self.assertIn(
            'if(PWA_PRONUNCIATION_HOST&&(code==="AI_TIMEOUT"||code==="AI_FAILED")){setHint(L.netErr);return;}',
            source,
        )
        self.assertIn('"/api/v3/practice/daily-gate":"/api/v3/pwa/practice/daily-gate"', source)
        self.assertIn('"/api/v3/practice/words":"/api/v3/pwa/practice/words"', source)
        self.assertIn('"/api/v3/practice/report":"/api/v3/pwa/practice/report"', source)
        self.assertIn('"/api/v3/pwa/voice/pronounce"', source)
        self.assertIn('delete payload.initData;delete payload.user_id;delete payload.telegram_id;', source)
        self.assertIn('payload.append("audio",fd.get("audio"))', source)
        self.assertIn('"/course_v3_pronunciation.html":"/iphone-pwa/practice/pronunciation"', course)
        self.assertIn('if(!PWA_PRONUNCIATION_HOST&&window.CourseAds)', source)

    async def test_pwa_mistakes_review_reuses_canonical_engine_and_scored_xp(self):
        path = "/iphone-pwa/practice/mistakes"
        self.assertEqual((await self.client.get(path, follow_redirects=False)).status_code, 303)
        self.assertEqual((await self.client.get("/api/v3/pwa/mistakes")).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        page = await self.client.get(path)
        self.assertEqual(page.status_code, 200, page.text[:160])
        # Authorized HTML shells revalidate (ETag) instead of re-downloading.
        self.assertEqual(page.headers.get("cache-control"), "private, no-cache")
        self.assertTrue(page.headers.get("etag", "").startswith('W/"'))
        self.assertEqual(page.headers.get("x-frame-options"), "DENY")
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        with patch(
            "app.services.course_mistake_service.CourseMistakeService.overview",
            new_callable=AsyncMock,
        ) as overview:
            overview.return_value = {
                "ok": True, "items": [], "targets": [],
                "summary": {"total": 0, "categories": {}},
            }
            inline = await self.client.get("/api/v3/pwa/mistakes?limit=30&offset=0")
            standalone = await self.client.get(
                "/api/v3/pwa/mistakes?view=targets&lang=uz&limit=30",
            )
            self.assertEqual(inline.status_code, 200, inline.text)
            self.assertEqual(standalone.status_code, 200, standalone.text)
            self.assertEqual(overview.await_args.args[0].id, 1)
            self.assertEqual(overview.await_args.kwargs["view"], "targets")

        start_url = "/api/v3/pwa/mistakes/review/start"
        formats = json.loads(page.text.split("var SUPPORTED_FORMATS=", 1)[1].split(";", 1)[0])
        payload = {"ad_supported": False, "access_ref": "pwa-review-1", "formats": formats}
        self.assertEqual((await self.client.post(
            start_url, headers={"Origin": ORIGIN}, json=payload,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            start_url, headers={**headers, "Origin": "https://attacker.test"}, json=payload,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            start_url, headers=headers, json={**payload, "telegram_id": 1001},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            start_url, headers={**headers, "X-Telegram-Init-Data": "forged"},
            json=payload,
        )).status_code, 422)

        with patch(
            "app.services.course_mistake_service.CourseMistakeService.start_review",
            new_callable=AsyncMock,
        ) as start, patch(
            "app.services.course_mistake_service.CourseMistakeService.answer_review_question",
            new_callable=AsyncMock,
        ) as answer, patch(
            "app.services.course_mistake_service.CourseMistakeService.complete_review",
            new_callable=AsyncMock,
        ) as complete:
            start.return_value = {"ok": True, "session": {"id": "review-1", "questions": [{}]}}
            answer.return_value = {"ok": True, "selected_index": 1, "correct": True}
            complete.return_value = {"ok": True, "score": 1, "reward": {"awarded_xp": 10}}
            opened = await self.client.post(start_url, headers=headers, json=payload)
            self.assertEqual(opened.status_code, 200, opened.text)
            self.assertEqual(start.await_args.args[0].id, 1)
            self.assertIs(start.await_args.kwargs["ad_supported"], False)
            self.assertEqual(start.await_args.kwargs["formats"], formats)
            self.assertIs(start.await_args.kwargs["local_grading"], False)
            excessive = await self.client.post(
                start_url, headers=headers, json={**payload, "formats": [formats[0]] * 41},
            )
            self.assertEqual(excessive.status_code, 422)
            start.assert_awaited_once()
            await self.client.post(start_url, headers=headers, json={**payload, "local_grading": True})
            self.assertIs(start.await_args.kwargs["local_grading"], True)
            start.return_value = {"ok": False, "error": "free_feature_limit_reached"}
            limited = await self.client.post(start_url, headers=headers, json=payload)
            self.assertEqual(limited.status_code, 403)
            self.assertEqual(limited.json()["error"], "free_feature_limit_reached")
            marked = await self.client.post(
                "/api/v3/pwa/mistakes/review/answer", headers=headers,
                json={"session_id": "review-1", "question_id": "q1", "selected_index": 1},
            )
            self.assertEqual(marked.status_code, 200, marked.text)
            self.assertEqual(answer.await_args.args[0].id, 1)
            with self.assertLogs("app.services.mistake_drill_factory", "WARNING") as logged:
                checked = await self.client.post(
                    "/api/v3/pwa/mistakes/review/answer", headers=headers,
                    json={"session_id": "review-1", "question_id": "q1", "selected_index": 1,
                          "local_correct": False},
                )
            self.assertEqual(checked.json(), {"ok": True, "selected_index": 1, "correct": True})
            self.assertIn("(iphone_pwa, mistakes): q1", logged.output[0])
            self.assertNotIn("local_correct", answer.await_args.kwargs)
            graded = await self.client.post(
                "/api/v3/pwa/mistakes/review/complete", headers=headers,
                json={"session_id": "review-1", "answers": []},
            )
            self.assertEqual(graded.status_code, 200, graded.text)
            self.assertEqual(graded.json()["reward"]["awarded_xp"], 10)
            self.assertEqual(complete.await_args.args[0].id, 1)
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(path)).status_code, 503)

    def test_mistakes_pwa_stays_in_original_course_and_reads_real_server_xp(self):
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        child = (Path("app/static") / "course_v3_mistakes.html").read_text(encoding="utf-8")
        self.assertIn('"/api/miniapp/mistakes":"/api/v3/pwa/mistakes"', course)
        self.assertIn('"/api/miniapp/mistakes/review/start":"/api/v3/pwa/mistakes/review/start"', course)
        self.assertIn('_apiGet(url).then(function(r)', course)
        self.assertIn('_apiPost("/api/miniapp/mistakes/review/complete"', course)
        self.assertIn('var t=L(),xp=(d.reward&&d.reward.awarded_xp)||0;', course)
        self.assertIn('PWA_MISTAKES_HOST=location.pathname==="/iphone-pwa/practice/mistakes"', child)
        self.assertIn('delete payload.initData;delete payload.user_id;delete payload.telegram_id;', child)
        self.assertIn('"/api/v3/pwa/mistakes/review/answer"', child)
        self.assertNotIn("maximum-scale=1", child)

    async def test_pwa_hsk_exams_use_existing_server_grading_and_user_xp(self):
        page_url = "/iphone-pwa/practice/test"
        start_url = "/api/v3/pwa/exams/start"
        complete_url = "/api/v3/pwa/exams/complete"
        self.assertEqual(
            (await self.client.get(page_url, follow_redirects=False)).status_code, 303,
        )
        self.assertEqual((await self.client.post(
            start_url, headers={"Origin": ORIGIN},
            json={"level": "hsk1", "lang": "uz", "access_ref": "exam-1"},
        )).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        page = await self.client.get(page_url)
        self.assertEqual(page.status_code, 200, page.text[:180])
        # Authorized HTML shells revalidate (ETag) instead of re-downloading.
        self.assertEqual(page.headers.get("cache-control"), "private, no-cache")
        self.assertTrue(page.headers.get("etag", "").startswith('W/"'))
        self.assertEqual(page.headers.get("x-frame-options"), "DENY")
        self.assertNotIn("maximum-scale=1", page.text)
        session = await self.client.get("/api/v3/pwa-auth/session")
        csrf = session.json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        payload = {"level": "hsk1", "lang": "uz", "access_ref": "exam-1"}
        self.assertEqual((await self.client.post(
            start_url, headers={"Origin": ORIGIN}, json=payload,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            start_url, headers={**headers, "Origin": "https://bad.example"}, json=payload,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            start_url, headers=headers,
            json={**payload, "telegram_id": 1001},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            start_url, headers={**headers, "X-Telegram-Init-Data": "bogus"},
            json=payload,
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            start_url, headers=headers, json={**payload, "ad_supported": True},
        )).status_code, 422)

        with patch(
            "app.services.course_hsk_exam_service.CourseHskExamService.start",
            new_callable=AsyncMock,
        ) as start, patch(
            "app.services.course_hsk_exam_service.CourseHskExamService.complete",
            new_callable=AsyncMock,
        ) as complete:
            start.return_value = {
                "ok": True, "session": {"id": "exam-owner-one", "questions": [{}]},
            }
            complete.return_value = {
                "ok": True, "score": 11, "reward": {"awarded_xp": 25},
            }
            opened = await self.client.post(start_url, headers=headers, json=payload)
            self.assertEqual(opened.status_code, 200, opened.text)
            self.assertEqual(start.await_args.args[0].id, 1)
            self.assertIs(start.await_args.kwargs["ad_supported"], False)
            completed = await self.client.post(
                complete_url, headers=headers,
                json={"session_id": "exam-owner-one",
                      "answers": [{"question_id": "q1", "selected_index": 2}]},
            )
            self.assertEqual(completed.status_code, 200, completed.text)
            self.assertEqual(completed.json()["reward"]["awarded_xp"], 25)
            self.assertEqual(complete.await_args.args[0].id, 1)
            self.assertEqual(complete.await_args.kwargs["session_id"], "exam-owner-one")
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(page_url)).status_code, 503)

    def test_existing_exam_screens_use_pwa_server_results_without_forged_xp(self):
        inline = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        standalone = (Path("app/static") / "course_v3_test.html").read_text(encoding="utf-8")
        self.assertIn('"/api/v3/exams/start":"/api/v3/pwa/exams/start"', inline)
        self.assertIn('"/api/v3/exams/complete":"/api/v3/pwa/exams/complete"', inline)
        self.assertIn('_apiPost("/api/v3/exams/start"', inline)
        self.assertIn('_apiPost("/api/v3/exams/complete"', inline)
        self.assertIn("d.reward&&d.reward.awarded_xp", inline)
        self.assertIn('PWA_TEST_HOST=location.pathname==="/iphone-pwa/practice/test"', standalone)
        self.assertIn('"/api/v3/pwa/exams/start"', standalone)
        self.assertIn('"/api/v3/pwa/exams/complete"', standalone)
        self.assertIn('delete payload.initData;delete payload.user_id;delete payload.telegram_id;', standalone)
        # NXT-019 7.4: the placement test is open on the PWA too, through the
        # verified-actor free-attempt gate (never the Telegram initData route).
        self.assertIn('"/api/v3/practice/daily-gate":"/api/v3/pwa/practice/daily-gate"', standalone)
        self.assertIn('PWA_TEST_HOST?testPost("/api/v3/practice/daily-gate",{feature:feature,ref:ref})', standalone)
        self.assertNotIn("pwa_placement_unavailable", standalone)
        self.assertNotIn("pwa_placement_unavailable", inline)

    async def test_pwa_onboarding_uses_canonical_profile_service_and_real_actor(self):
        page_url = "/iphone-pwa/onboarding"
        api_url = "/api/v3/pwa/onboarding"
        self.assertEqual((await self.client.get(
            page_url, follow_redirects=False,
        )).status_code, 303)
        state = await self.begin()
        await self.callback(state)
        page = await self.client.get(page_url)
        self.assertEqual(page.status_code, 200, page.text[:160])
        self.assertEqual(page.headers.get("x-frame-options"), "DENY")
        self.assertEqual(page.headers.get("cache-control"), "no-store")
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        payload = {
            "level": "hsk1", "goal": "hsk_exam", "daily_minutes": 10,
            "start_mode": "lesson_1", "language": "uz",
            "timezone_offset_minutes": 480,
            "activation_variant": "direct_start_v1",
        }
        self.assertEqual((await self.client.post(
            api_url, headers={"Origin": ORIGIN}, json=payload,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            api_url, headers={**headers, "Origin": "https://attacker.example"},
            json=payload,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            api_url, headers=headers,
            json={**payload, "telegram_id": 1},
        )).status_code, 422)
        for invalid_choices in (
            {"goals": ["travel", "hsk_exam"]},
            {"goals": ["hsk_exam", "hsk_exam"]},
            {"goals": []},
            {"streak_target_days": 99},
            {"preferred_focus": "unknown"},
        ):
            self.assertEqual((await self.client.post(
                api_url, headers=headers, json={**payload, **invalid_choices},
            )).status_code, 422)
        with patch(
            "app.services.course_miniapp_onboarding_service.CourseMiniAppOnboardingService.complete",
            new_callable=AsyncMock,
        ) as complete:
            complete.return_value = {
                "ok": True, "level": "hsk1", "tab": "course",
                "lesson": 1, "foundation_required": False,
            }
            result = await self.client.post(api_url, headers=headers, json=payload)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(complete.await_args.args[0].id, 1)
            self.assertEqual(complete.await_args.kwargs["level"], "hsk1")
            self.assertEqual(complete.await_args.kwargs["language"], "uz")
            choices = {**payload, "goals": ["hsk_exam", "travel"],
                       "streak_target_days": 14, "preferred_focus": "speaking"}
            selected = await self.client.post(api_url, headers=headers, json=choices)
            self.assertEqual(selected.status_code, 200, selected.text)
            self.assertEqual(complete.await_args.kwargs["goals"], ["hsk_exam", "travel"])
            self.assertEqual(complete.await_args.kwargs["streak_target_days"], 14)
            self.assertEqual(complete.await_args.kwargs["preferred_focus"], "speaking")
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(page_url)).status_code, 503)

    def test_pwa_original_onboarding_never_fakes_save_or_uses_shared_draft(self):
        source = (Path("app/static") / "course_v3_onboarding.html").read_text(encoding="utf-8")
        self.assertIn('PWA_ONBOARDING_HOST=location.pathname==="/iphone-pwa/onboarding"', source)
        self.assertIn('"/api/v3/pwa/onboarding"', source)
        self.assertIn('"/api/v3/pwa/onboarding/status?"', source)
        self.assertIn('"/api/v3/pwa/course-tracks"', source)
        self.assertIn('if(!INIT_DATA&&!PWA_ONBOARDING_HOST)', source)
        self.assertIn('if(PWA_ONBOARDING_HOST)return;', source)
        self.assertIn('"X-HSK-PWA-CSRF":actor.csrf', source)
        self.assertIn('delete payload.initData;delete payload.user_id;delete payload.telegram_id;', source)

    def test_pwa_lesson_completion_reuses_one_signed_proof_and_one_xp_award(self):
        source = (Path("app") / "main.py").read_text(encoding="utf-8")
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        self.assertEqual(source.count(
            'async def _v3_complete_lesson_for_canonical_actor(',
        ), 1)
        self.assertEqual(source.count(
            'valid_proof = verify_lesson_completion_proof(',
        ), 1)
        self.assertEqual(source.count(
            'activity_ref=f"v3-part:{resolved_level}:{lesson_order}:complete"',
        ), 1)
        self.assertIn('async def v3_course_lesson_complete(request: Request)', source)
        self.assertIn('async def pwa_v3_course_lesson_complete(request: Request)', source)
        self.assertIn('require_same_origin(request, settings)', source)
        self.assertIn('PwaAuthService(session, settings).mutation_actor(', source)
        self.assertIn('get_by_user_id(actor.id, lock=True)', source)
        self.assertIn('return await _v3_complete_lesson_for_canonical_actor(', source)
        self.assertIn('response = await _v3_complete_lesson_for_canonical_actor(', source)
        self.assertIn('"/api/v3/lesson/complete":"/api/v3/pwa/lesson/complete"', course)
        self.assertIn('_apiPost("/api/v3/lesson/complete"', course)
        self.assertIn('completion_proof:LESSON_COMPLETION_PROOF', course)
        self.assertIn('mistakes:(Flow.mistakes||[]).slice(0,50)', course)
        self.assertIn('delete payload.initData;delete payload.user_id;delete payload.telegram_id;', course)

    async def test_pwa_voice_session_text_audio_and_end_keep_canonical_owner(self):
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        start_url = "/api/v3/pwa/voice/session/start"
        msg_url = "/api/v3/pwa/voice/message"
        end_url = "/api/v3/pwa/voice/session/end"
        start_data = {"role": "teacher", "voice": "female"}
        self.assertEqual((await self.client.post(
            start_url, headers={"Origin": ORIGIN}, json=start_data,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            start_url, headers={**headers, "Origin": "https://attacker.invalid"}, json=start_data,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            start_url, headers=headers, json={**start_data, "user_id": 999},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            start_url, headers={**headers, "X-Telegram-Init-Data": "fake"},
            json=start_data,
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            msg_url, headers=headers,
            files={
                "session_id": (None, "voice-1"),
                "telegram_id": (None, "999"),
                "text": (None, "你好"),
            },
        )).status_code, 422)
        with patch(
            "app.services.voice_practice_service.VoicePracticeService.start_session",
            new_callable=AsyncMock,
        ) as start, patch(
            "app.services.voice_practice_service.VoicePracticeService.process_message",
            new_callable=AsyncMock,
        ) as message, patch(
            "app.services.voice_practice_service.VoicePracticeService.end_session",
            new_callable=AsyncMock,
        ) as end, patch(
            "app.services.course_miniapp_analytics_service.CourseMiniAppAnalyticsService.record_server_event",
            new_callable=AsyncMock,
        ) as record:
            start.return_value = {"ok": True, "session_id": "voice-1", "remaining_limit": 2}
            message.return_value = {"ok": True, "chinese_reply": "你好"}
            end.return_value = {"ok": True, "reward": {"xp_awarded": 12}}
            opened = await self.client.post(start_url, headers=headers, json=start_data)
            self.assertEqual(opened.status_code, 200, opened.text)
            self.assertEqual(opened.json()["live_available"], False)
            self.assertEqual(start.await_args.args[0].id, 1)
            self.assertEqual(start.await_args.kwargs["language"], "uz")
            self.assertEqual(start.await_args.kwargs["level"], "hsk1")
            typed = await self.client.post(
                msg_url, headers=headers,
                files={
                    "session_id": (None, "voice-1"),
                    "text": (None, "你好"),
                },
            )
            self.assertEqual(typed.status_code, 200, typed.text)
            self.assertEqual(message.await_args.args[0].id, 1)
            self.assertEqual(message.await_args.kwargs["text"], "你好")
            audio = bytes.fromhex("000000146674797069736f6d") + bytes(1300)
            spoken = await self.client.post(
                msg_url, headers=headers,
                data={"session_id": "voice-1"},
                files={"audio": ("voice.mp4", audio, "audio/mp4")},
            )
            self.assertEqual(spoken.status_code, 200, spoken.text)
            self.assertEqual(message.await_args.args[0].id, 1)
            self.assertEqual(message.await_args.kwargs["audio_bytes"], audio)
            self.assertEqual(message.await_args.kwargs["filename"], "voice.mp4")
            finished = await self.client.post(
                end_url, headers=headers, json={"session_id": "voice-1"},
            )
            self.assertEqual(finished.status_code, 200, finished.text)
            self.assertEqual(finished.json()["reward"]["xp_awarded"], 12)
            self.assertEqual(end.await_args.args[0].id, 1)
            self.assertEqual(record.await_args.kwargs["user_id"], 1)
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.post(
            start_url, headers=headers, json=start_data,
        )).status_code, 503)

    async def test_pwa_live_voice_requires_origin_cookie_csrf_flag_and_session_owner(self):
        import asyncio
        from contextlib import asynccontextmanager

        from app.api.android_live_voice import create_android_live_voice_router
        from app.db.models.voice_practice_session import VoicePracticeSession
        from app.services.pwa_auth_service import PwaAuthService

        self.settings.ANDROID_VOICE_LIVE_ENABLED = True
        self.settings.ANDROID_VOICE_LIVE_ALLOWED_USERS = "*"
        self.settings.ANDROID_VOICE_LIVE_MODEL = "gemini-3.8-live"
        self.settings.ANDROID_VOICE_LIVE_SESSION_BUDGET_USD = 0.15
        self.settings.GEMINI_API_KEY = "fixture-only"
        self.settings.PWA_VOICE_LIVE_ENABLED = False

        own_id = "provider-only-live"
        other_id = "another-learner-live"
        async with self.sessions() as db:
            owner = user(2, None)
            db.add(owner)
            await db.flush()
            db.add_all([
                VoicePracticeSession(
                    id=own_id, user_id=owner.id, role="friend", level="hsk1",
                    language="uz", voice="female", mode="turn",
                ),
                VoicePracticeSession(
                    id=other_id, user_id=1, role="friend", level="hsk1",
                    language="uz", voice="female", mode="live",
                ),
            ])
            auth = PwaAuthService(db, self.settings)
            cookie = await auth._mint_session(owner, SimpleNamespace(
                installation_key_hash="a" * 64, bind_session_id=None,
            ))
            csrf = auth.csrf(cookie)
        self.client.cookies.set(PWA_SESSION_COOKIE, cookie)
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        mode_path = "/api/v3/pwa/voice/session/mode"
        mode_payload = {"session_id": own_id, "mode": "live"}
        provider_sessions = []

        class SilentProvider:
            async def receive(self):
                await asyncio.Event().wait()
                yield

        @asynccontextmanager
        async def provider(settings_obj, live_item):
            async with self.sessions() as db:
                row = await db.get(VoicePracticeSession, live_item.id)
                self.assertEqual(row.user_id, 2)
                self.assertIsNone(row.user_telegram_id)
                self.assertIsNotNone(row.live_connection_token)
            provider_sessions.append(live_item.id)
            yield SilentProvider()

        websocket_app = FastAPI()
        websocket_app.include_router(create_android_live_voice_router(
            session_factory=self.sessions, settings_obj=self.settings,
            provider_connector=provider,
        ))

        async def connect(frame, *, origin=ORIGIN, session_cookie=cookie):
            path = "/api/v3/pwa/voice/live"
            queue = asyncio.Queue()
            queue.put_nowait({"type": "websocket.connect"})
            queue.put_nowait({"type": "websocket.receive", "text": json.dumps(frame)})
            sent = []

            async def send(message):
                sent.append(message)
                if message.get("text") and json.loads(message["text"]).get("type") == "ready":
                    queue.put_nowait({"type": "websocket.receive", "text": '{"type":"stop"}'})

            ws_headers = [(b"host", b"api.example.test"), (b"origin", origin.encode())]
            if session_cookie:
                ws_headers.append((b"cookie", f"{PWA_SESSION_COOKIE}={session_cookie}".encode()))
            await asyncio.wait_for(websocket_app({
                "type": "websocket", "path": path, "root_path": "", "scheme": "wss",
                "query_string": b"", "headers": ws_headers, "subprotocols": [],
                "client": ("127.0.0.1", 54321), "server": ("api.example.test", 443),
                "http_version": "1.1", "asgi": {"version": "3.0", "spec_version": "2.4"},
            }, queue.get, send), timeout=2)
            return sent

        frame = {"type": "auth", "session_id": own_id, "csrf": csrf}
        disabled = await self.client.post(mode_path, headers=headers, json=mode_payload)
        self.assertEqual((disabled.status_code, disabled.json()["code"]), (403, "live_voice_unavailable"))
        self.assertEqual((await connect(frame))[0]["type"], "websocket.close")
        self.settings.PWA_VOICE_LIVE_ENABLED = True
        self.assertEqual((await connect(frame, origin="https://attacker.invalid"))[0]["type"], "websocket.close")
        for test_headers, body, status in (
            ({"Origin": ORIGIN}, mode_payload, 403),
            ({**headers, "Origin": "https://attacker.invalid"}, mode_payload, 403),
            (headers, {**mode_payload, "user_id": 1}, 422),
            (headers, {**mode_payload, "session_id": other_id}, 404),
        ):
            with self.subTest(body=body, status=status):
                response = await self.client.post(mode_path, headers=test_headers, json=body)
                self.assertEqual(response.status_code, status, response.text)
        upgraded = await self.client.post(mode_path, headers=headers, json=mode_payload)
        self.assertEqual(upgraded.json()["mode"], "live", upgraded.text)

        for auth_frame, ws_cookie, expected in (
            (frame, None, "pwa_session_required"),
            ({**frame, "csrf": "mismatch"}, cookie, "pwa_csrf_invalid"),
            ({**frame, "csrf": "é"}, cookie, "pwa_csrf_invalid"),
            ({**frame, "session_id": other_id}, cookie, "SESSION_NOT_FOUND"),
            ({**frame, "user_id": 1}, cookie, "pwa_request_invalid"),
        ):
            with self.subTest(expected=expected):
                sent = await connect(auth_frame, session_cookie=ws_cookie)
                self.assertEqual(json.loads(sent[1]["text"]), {"type": "error", "code": expected})
                self.assertEqual(sent[-1]["code"], 1008)
        self.assertEqual(provider_sessions, [])
        sent = await connect(frame)
        self.assertEqual(json.loads(sent[1]["text"])["type"], "ready")
        self.assertEqual(sent[-1]["code"], 1000)
        self.assertEqual(provider_sessions, [own_id])
        fallback = await self.client.post(mode_path, headers=headers, json={
            **mode_payload, "mode": "turn",
        })
        self.assertEqual(fallback.json()["mode"], "turn", fallback.text)
        async with self.sessions() as db:
            self.assertIsNone((await db.get(VoicePracticeSession, own_id)).live_connection_token)
            self.assertEqual((await db.get(VoicePracticeSession, other_id)).mode, "live")

    async def test_pwa_voice_v8_page_requires_session_and_frames_only_in_course(self):
        path = "/iphone-pwa/practice/voice"
        self.assertEqual(
            (await self.client.get(path, follow_redirects=False)).status_code, 303,
        )
        self.assertEqual(
            (await self.client.get("/api/v3/pwa/voice/me")).status_code, 401,
        )
        state = await self.begin()
        await self.callback(state)
        page = await self.client.get(path)
        self.assertEqual(page.status_code, 200, page.text[:150])
        self.assertEqual(page.headers.get("cache-control"), "no-store")
        self.assertEqual(page.headers.get("x-frame-options"), "DENY")
        self.assertEqual(page.headers.get("content-security-policy"), "frame-ancestors 'none'")
        self.assertIn('<div id="orb" role="button"', page.text)
        self.assertNotIn("maximum-scale=1", page.text)
        self.assertNotIn("user-scalable=no", page.text)
        self.assertIn("#prompt{font-size:16px}", page.text)
        self.assertIn("/course_v3_data/iphone-pwa-inline-pro-bridge.js?v=", page.text)
        self.assertLess(page.text.index("window.showPaywall=function"),
                        page.text.index("iphone-pwa-inline-pro-bridge.js"))
        self.assertNotIn("telegram-web-app.js", page.text)
        self.assertNotIn("data:image/jpeg;base64", page.text)
        embedded = await self.client.get(path + "?embedded=1&lang=uz")
        self.assertEqual(embedded.status_code, 200)
        self.assertEqual(embedded.headers.get("x-frame-options"), "SAMEORIGIN")
        self.assertEqual(embedded.headers.get("content-security-policy"), "frame-ancestors 'self'")
        with patch(
            "app.services.voice_practice_service.VoicePracticeService.user_status",
            new_callable=AsyncMock,
        ) as status:
            status.return_value = {
                "level": "hsk1", "language": "uz", "is_paid": False,
                "remaining_voice_limit": 2,
            }
            result = await self.client.get("/api/v3/pwa/voice/me")
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.headers.get("x-hsk-pwa-user-id"), "1")
            self.assertEqual(result.headers.get("cache-control"), "no-store")
            self.assertEqual(status.await_args.args[0].id, 1)
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(path)).status_code, 503)

    def test_voice_standalone_ui_uses_pwa_actor_and_real_same_service(self):
        html = (Path("app/static") / "course_v3_voice.html").read_text(encoding="utf-8")
        self.assertIn('PWA_VOICE_HOST=location.pathname==="/iphone-pwa/practice/voice"', html)
        self.assertIn('"/api/v3/pwa/voice/me"', html)
        self.assertIn('"/api/v3/pwa/voice/session/start"', html)
        self.assertIn('"/api/v3/pwa/voice/message"', html)
        self.assertIn('"/api/v3/pwa/voice/session/end"', html)
        self.assertIn('voiceMessage(fd).then(jr)', html)
        self.assertIn('voicePost("/api/voice-practice/session/start"', html)
        self.assertIn('voicePost("/api/voice-practice/session/end"', html)
        self.assertIn('delete payload.initData;delete payload.user_id;delete payload.telegram_id;', html)
        self.assertIn('fields.append("session_id",sid)', html)
        self.assertIn('"X-HSK-PWA-CSRF":s.csrf', html)
        self.assertIn('if(!PWA_VOICE_HOST&&window.CourseAds&&CourseAds.showLimitPromo)', html)

    def test_voice_inline_ui_uses_only_authenticated_browser_transport(self):
        html = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        self.assertIn('"/api/voice-practice/session/start":"/api/v3/pwa/voice/session/start"', html)
        self.assertIn('"/api/voice-practice/session/end":"/api/v3/pwa/voice/session/end"', html)
        self.assertIn('function courseVoiceMessage(fd)', html)
        self.assertIn('"/api/v3/pwa/voice/message"', html)
        self.assertIn('fields.append("session_id",sessionId)', html)
        self.assertIn('headers:{"X-HSK-PWA-CSRF":actor.csrf}', html)
        self.assertIn('_apiPost("/api/voice-practice/session/start"', html)
        self.assertIn('courseVoiceMessage(fd).then(jr)', html)
        self.assertIn('_apiPost("/api/voice-practice/session/end"', html)
        self.assertIn('if(openLimitPro("v3_voice_limit",', html)

    async def test_pwa_checkout_reuses_original_receipts_and_account_ownership(self):
        url = "/iphone-pwa/checkout"
        self.assertEqual((await self.client.get(
            url, follow_redirects=False,
        )).status_code, 303)
        self.assertEqual((await self.client.post(
            "/api/v3/pwa/subscription/quote", headers={"Origin": ORIGIN},
            json={"plan_type": "1_month", "payment_method": "visa"},
        )).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        page = await self.client.get(url)
        self.assertEqual(page.status_code, 200, page.text[:200])
        self.assertIn("HSK AI Pro", page.text)
        # Authorized HTML shells revalidate (ETag) instead of re-downloading.
        self.assertEqual(page.headers.get("cache-control"), "private, no-cache")
        self.assertTrue(page.headers.get("etag", "").startswith('W/"'))
        self.assertEqual(page.headers.get("x-frame-options"), "DENY")
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        quote_url = "/api/v3/pwa/subscription/quote"
        order = {"plan_type": "1_month", "payment_method": "visa"}
        self.assertEqual((await self.client.post(
            quote_url, headers={"Origin": ORIGIN}, json=order,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            quote_url, headers={**headers, "Origin": "https://attacker.example"},
            json=order,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            quote_url, headers=headers, json={**order, "user_id": 2},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            quote_url, headers={**headers, "X-Telegram-Init-Data": "fake"}, json=order,
        )).status_code, 422)
        with patch(
            "app.services.subscription_miniapp_service.SubscriptionMiniAppService.overview",
            new_callable=AsyncMock,
        ) as overview, patch(
            "app.services.subscription_miniapp_service.SubscriptionMiniAppService.quote",
            new_callable=AsyncMock,
        ) as quote, patch(
            "app.services.subscription_miniapp_service.SubscriptionMiniAppService.submit",
            new_callable=AsyncMock,
        ) as submit, patch(
            "app.services.subscription_entry_analytics_service.SubscriptionEntryAnalyticsService.record_entry",
            new_callable=AsyncMock,
        ) as entry, patch(
            "app.services.conversion_funnel_service.ConversionFunnelService.record",
            new_callable=AsyncMock,
        ) as funnel, patch(
            "app.repositories.payment_repo.PaymentRepository.get_by_id",
            new_callable=AsyncMock,
        ) as payment:
            overview.return_value = {"ok": True, "mode": "subscription", "pending_payment": None}
            quote.return_value = {"ok": True, "quote": {"pay_amount": 89, "pay_currency": "TJS"}}
            submit.return_value = {
                "ok": True, "status": "pending", "payment_id": 77,
                "provisional_access": False,
            }
            entry.return_value = True
            funnel.return_value = True
            payment.return_value = SimpleNamespace(
                id=77, payment_status="pending", plan_type="1_month",
            )
            ctx = {
                "mode": "subscription", "source": "v3_paywall",
                "plan": "1_month", "attempt_id": "sub-1000-abc",
            }
            opened = await self.client.post(
                "/api/v3/pwa/subscription/overview", headers=headers, json=ctx,
            )
            self.assertEqual(opened.status_code, 200, opened.text)
            self.assertEqual(overview.await_args.args[0].id, 1)
            self.assertIs(overview.await_args.kwargs["bot"], self.receipt_bot)
            self.assertEqual(entry.await_args.kwargs["user"].id, 1)
            # R3: the route sets the client; the body has no field for it.
            self.assertEqual(entry.await_args.kwargs["client"], "iphone_pwa")
            self.assertEqual(funnel.await_args.kwargs["user"].id, 1)
            quoted = await self.client.post(quote_url, headers=headers, json={**ctx, **order})
            self.assertEqual(quoted.status_code, 200, quoted.text)
            self.assertEqual(quote.await_args.kwargs["telegram_id"].id, 1)
            self.assertEqual(quoted.json()["quote"]["pay_amount"], 89)
            submitted = await self.client.post(
                "/api/v3/pwa/subscription/submit", headers=headers,
                json={**ctx, **order, "screenshot_data_url": "data:image/png;base64,aGVsbG8="},
            )
            self.assertEqual(submitted.status_code, 200, submitted.text)
            self.assertEqual(submit.await_args.kwargs["telegram_id"].id, 1)
            self.assertIs(submit.await_args.kwargs["bot"], self.receipt_bot)
            self.assertEqual(submit.await_args.kwargs["source"], "iphone_pwa")
            self.assertEqual(submitted.json()["payment_id"], 77)
            # The payment funnel's receipt step, written as the Telegram route
            # writes it, under the same attempt as the opening.
            receipt = funnel.await_args.kwargs
            self.assertEqual(receipt["event_name"], "payment_screenshot_submitted")
            self.assertEqual((receipt["user_id"], receipt["payment_id"], receipt["source"]), (1, 77, "v3_paywall"))
            self.assertEqual(receipt["payload"], {
                "attempt_id": "sub-1000-abc", "plan_type": "1_month", "payment_method": "visa",
                "mode": "subscription", "transport": "iphone_pwa",
            })
            # A receipt resent to an already pending payment is not a new step;
            # an analytics failure never changes the payment response.
            funnel.reset_mock()
            submit.return_value = {"ok": True, "status": "pending", "payment_id": 77, "already_pending": True}
            again = await self.client.post(
                "/api/v3/pwa/subscription/submit", headers=headers,
                json={**ctx, **order, "screenshot_data_url": "data:image/png;base64,aGVsbG8="},
            )
            self.assertEqual(again.status_code, 200, again.text)
            funnel.assert_not_awaited()
            funnel.side_effect = RuntimeError("analytics down")
            submit.return_value = {"ok": True, "status": "pending", "payment_id": 78}
            failed_analytics = await self.client.post(
                "/api/v3/pwa/subscription/submit", headers=headers,
                json={**ctx, **order, "screenshot_data_url": "data:image/png;base64,aGVsbG8="},
            )
            self.assertEqual(failed_analytics.status_code, 200, failed_analytics.text)
            self.assertEqual(failed_analytics.json()["payment_id"], 78)
            funnel.side_effect = None
            checked = await self.client.post(
                "/api/v3/pwa/subscription/payment-status", headers=headers,
                json={"payment_id": 77},
            )
            self.assertEqual(checked.status_code, 200, checked.text)
            self.assertEqual(payment.await_args.kwargs["actor"].id, 1)
            self.assertEqual(checked.json()["status"], "pending")
            self.assertEqual((await self.client.post(
                "/api/v3/pwa/subscription/payment-status", headers=headers,
                json={"payment_id": 77, "user_id": 2},
            )).status_code, 422)
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.get(url)).status_code, 503)

    async def test_pwa_checkout_stage_event_requires_same_owner_opened_attempt(self):
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        url = "/api/v3/pwa/subscription/event"
        payload = {
            "attempt_id": "sub-111-a1b2c3", "stage": "payment_receipt_selected",
            "source": "iphone_pwa", "mode": "subscription",
            "plan_type": "1_month", "payment_method": "visa",
        }
        self.assertEqual((await self.client.post(
            url, headers={"Origin": ORIGIN}, json=payload,
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={**payload, "user_id": 1},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            url, headers=headers, json={**payload, "attempt_id": "bad';--"},
        )).status_code, 422)
        async with self.sessions() as db:
            db.add(user(2, 1002))
            db.add(ConversionFunnelEvent(
                user_id=2, telegram_id=1002,
                event_name="checkout_opened", source="iphone_pwa",
                payload_json=json.dumps({"attempt_id": "sub-111-a1b2c3", "mode": "subscription"}),
            ))
            await db.commit()
        self.assertEqual((await self.client.post(
            url, headers=headers, json=payload,
        )).status_code, 409)
        async with self.sessions() as db:
            db.add(ConversionFunnelEvent(
                user_id=1, telegram_id=1001,
                event_name="checkout_opened", source="iphone_pwa",
                payload_json=json.dumps({"attempt_id": "sub-111-a1b2c3", "mode": "subscription"}),
            ))
            await db.commit()
        with patch(
            "app.services.conversion_funnel_service.ConversionFunnelService.record",
            new_callable=AsyncMock,
        ) as record:
            record.return_value = True
            response = await self.client.post(url, headers=headers, json=payload)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()["ok"])
            self.assertEqual(record.await_args.kwargs["user"].id, 1)
            self.assertEqual(record.await_args.kwargs["payload"]["stage"], "payment_receipt_selected")

    async def _pwa_checkout_rows(self, attempt):
        async with self.sessions() as db:
            rows = (await db.execute(select(ConversionFunnelEvent.payload_json).where(
                ConversionFunnelEvent.event_name == "checkout_opened",
            ))).scalars().all()
        mine = [p for p in map(json.loads, rows) if p.get("attempt_id") == attempt]
        return [p for p in mine if "stage" not in p], [p["stage"] for p in mine if "stage" in p]

    async def _pwa_checkout(self, overview_attempt, stage_attempt, flaky=None):
        from tests.checkout_funnel_faults import FlakyFunnelSessions
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        with patch(
            "app.services.subscription_miniapp_service.SubscriptionMiniAppService.overview",
            new_callable=AsyncMock,
            return_value={"ok": True, "mode": "subscription", "pending_payment": None,
                          "prices": {"visa": {"1_month": {"final_amount": 89}}}},
        ), patch(
            "app.services.conversion_funnel_service.async_session_maker",
            flaky or FlakyFunnelSessions(self.sessions),
        ):
            opened = await self.client.post(
                "/api/v3/pwa/subscription/overview", headers=headers,
                json={"source": "v3_paywall", "mode": "subscription", "plan": "1_month",
                      "attempt_id": overview_attempt},
            )
            event = await self.client.post(
                "/api/v3/pwa/subscription/event", headers=headers,
                json={"attempt_id": stage_attempt, "stage": "payment_instructions_viewed",
                      "source": "v3_paywall", "mode": "subscription",
                      "plan_type": "1_month", "payment_method": "visa"},
            )
        return opened, event

    async def test_pwa_checkout_opening_survives_one_failed_write(self):
        from tests.checkout_funnel_faults import FlakyFunnelSessions
        attempt = "sub-1794800000000-a1b2c3d4"
        opened, event = await self._pwa_checkout(
            attempt, attempt, FlakyFunnelSessions(self.sessions, drop={1}),
        )
        # The payment overview never depends on the analytics write.
        self.assertEqual(opened.status_code, 200, opened.text)
        self.assertEqual(opened.json()["prices"]["visa"]["1_month"]["final_amount"], 89)
        # Before the fix the opening was silently lost and this answered 409.
        self.assertEqual(event.status_code, 200, event.text)
        base, stages = await self._pwa_checkout_rows(attempt)
        self.assertEqual(len(base), 1)  # recovered once, never duplicated
        self.assertEqual(base[0]["transport"], "iphone_pwa")
        self.assertEqual(stages, ["payment_instructions_viewed"])

    async def test_pwa_checkout_opening_uses_the_stage_route_attempt_id(self):
        # The stage route trims the attempt and accepts only [A-Za-z0-9:.-]
        # up to 80 chars; the opening must be stored under that same id.
        attempt = "sub-1794800000000-a1b2c3d4"
        opened, event = await self._pwa_checkout(f"  {attempt} ", attempt)
        self.assertEqual(opened.status_code, 200, opened.text)
        self.assertEqual(event.status_code, 200, event.text)
        base, stages = await self._pwa_checkout_rows(attempt)
        self.assertEqual((len(base), stages), (1, ["payment_instructions_viewed"]))
        # An id no stage can ever reference opens no dead attempt.
        opened, event = await self._pwa_checkout("sub-1%x", "sub-1%x")
        self.assertEqual(opened.status_code, 200, opened.text)
        self.assertEqual(event.status_code, 422)
        self.assertEqual(await self._pwa_checkout_rows("sub-1%x"), ([], []))

    def test_home_screen_resume_revalidates_server_actor_in_existing_pages(self):
        pages = {
            "course-v3.html": ("PWA_COURSE_HOST", "PWA_COURSE_ACTOR_PROMISE", "pwaCourseActor"),
            "subscription.html": ("PWA_CHECKOUT_HOST", "PWA_CHECKOUT_PROMISE", "checkoutPwaActor"),
            "course_v3_voice.html": ("PWA_VOICE_HOST", "PWA_VOICE_PROMISE", "voicePwaActor"),
            "course_v3_recognition.html": ("PWA_RECOGNITION_HOST", "PWA_RECOGNITION_PROMISE", "recognitionPwaSession"),
            "course_v3_memorize.html": ("PWA_MEMORIZE_HOST", "PWA_MEMORIZE_PROMISE", "memorizePwaSession"),
            "course_v3_pronunciation.html": ("PWA_PRONUNCIATION_HOST", "PWA_PRONUNCIATION_PROMISE", "pronunciationPwaSession"),
            "course_v3_mistakes.html": ("PWA_MISTAKES_HOST", "PWA_MISTAKES_PROMISE", "mistakesPwaSession"),
            "course_v3_test.html": ("PWA_TEST_HOST", "PWA_TEST_PROMISE", "testPwaActor"),
            "course_v3_onboarding.html": ("PWA_ONBOARDING_HOST", "PWA_ONBOARDING_PROMISE", "onboardingPwaActor"),
        }
        for name, (host, cache, verifier) in pages.items():
            with self.subTest(page=name):
                html = (Path("app/static") / name).read_text(encoding="utf-8")
                self.assertIn('function verifyPwaReturn(){', html)
                self.assertIn(f'  if(!{host})return;', html)
                self.assertIn(f'  {cache}=null;', html)
                if name in {
                    "course-v3.html", "subscription.html", "course_v3_recognition.html",
                    "course_v3_memorize.html", "course_v3_pronunciation.html",
                    "course_v3_mistakes.html", "course_v3_test.html",
                }:
                    # A temporary network/5xx failure on Home Screen resume
                    # is not an authenticated logout. Real 401/owner changes
                    # still redirect within each session verifier.
                    self.assertIn(f'  {verifier}()', html)
                    self.assertIn('.catch(function(error){', html)
                    sign_in = (
                        'practiceSignIn()' if name.startswith("course_v3_")
                        else 'location.replace("/iphone-pwa")'
                    )
                    self.assertIn(f'if(error&&error.message==="pwa_session_invalid"){sign_in};', html)
                    status = 'res.status' if name == "course-v3.html" else 'r.status'
                    cleanup = 'if(window.HskDiag)HskDiag.logout(PWA_COURSE_USER_ID);' if name == "course-v3.html" else ''
                    self.assertIn(
                        f'if({status}===401){{{cleanup}{sign_in};throw new Error("pwa_session_required")}}', html,
                    )
                    if sign_in == 'practiceSignIn()':
                        self.assertIn('HskPwaPracticeBoot.signIn()', html)
                        self.assertIn('HskPwaPracticeBoot.acceptActor(s.user_id)', html)
                else:
                    self.assertIn(
                        f'  {verifier}().catch(function(){{location.replace("/iphone-pwa")}});',
                        html
                    )
                self.assertIn('window.addEventListener("pageshow",function(ev){if(ev.persisted)verifyPwaReturn()})', html)
                self.assertIn('document.visibilityState==="visible"', html)
                self.assertNotIn("user-scalable=no", html)

    def test_ios_pwa_text_focus_does_not_disable_pinch_or_legacy_ui(self):
        targets = {
            "course-v3.html": "PWA_COURSE_HOST",
            "subscription.html": "PWA_CHECKOUT_HOST",
            "course_v3_voice.html": "PWA_VOICE_HOST",
            "course_v3_onboarding.html": "PWA_ONBOARDING_HOST",
        }
        for name, flag in targets.items():
            with self.subTest(page=name):
                html = (Path("app/static") / name).read_text(encoding="utf-8")
                # Preserve the exact browser-only host guard. A scoped
                # multi-line block is equivalent to the older one-line guard,
                # but an unconditional class assignment is never acceptable.
                compact = "".join(html.split())
                one_line = f'if({flag})document.documentElement.classList.add("hsk-pwa-browser");'
                guarded_block = f'if({flag}){{document.documentElement.classList.add("hsk-pwa-browser");'
                self.assertTrue(one_line in compact or guarded_block in compact, name)
                self.assertIn('html.hsk-pwa-browser textarea,html.hsk-pwa-browser select{font-size:16px!important}', html)
                self.assertIn('name="viewport"', html)
                self.assertNotIn("user-scalable=no", html)
                self.assertNotIn("maximum-scale=1", html)
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        self.assertIn("touch-action:manipulation", course)
        standalone_voice = (Path("app/static") / "course_v3_voice.html").read_text(encoding="utf-8")
        self.assertIn(".kb textarea{", standalone_voice)

    def test_browser_practice_pro_ctas_use_shared_checkout_with_safe_return(self):
        """Server-owned Pro paths are reachable without a fake Telegram actor."""
        checkout = Path("app/static/subscription.html").read_text(encoding="utf-8")
        course = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        cases = [
            ("course_v3_recognition.html", "PWA_RECOGNITION_HOST", "goPremium", "v3_recognition_limit"),
            ("course_v3_memorize.html", "PWA_MEMORIZE_HOST", "goPremium", "v3_memorize_limit"),
            ("course_v3_pronunciation.html", "PWA_PRONUNCIATION_HOST", "goPremium", "v3_pronunciation_limit"),
            ("course_v3_mistakes.html", "PWA_MISTAKES_HOST", "goPay", "v3_mistake_review"),
            ("course_v3_test.html", "PWA_TEST_HOST", "goPremium", "v3_test_limit"),
            ("course_v3_voice.html", "PWA_VOICE_HOST", "goPremium", "v3_voice_limit"),
        ]
        self.assertIn('const RETURN_TO_COURSE=PARAMS.get("return_to")==="course"', checkout)
        self.assertIn('return map[requestedPage]+"?"+query.toString()', checkout)
        for filename, host, handler, source in cases:
            with self.subTest(page=filename):
                html = (Path("app/static") / filename).read_text(encoding="utf-8")
                self.assertIn(f'function {handler}(){{', html)
                self.assertIn(
                    f'location.href=({host}?"/iphone-pwa/checkout":"/subscription.html")+"?lang="+LANG',
                    html,
                )
                if host != "PWA_VOICE_HOST":
                    self.assertIn(f'HskPwaPracticeBoot.checkout("{source}")', html)
                self.assertIn(f'&source={source}&', html)
                self.assertIn(f'&return_page={filename}&', html)
                self.assertIn(f'"{filename}":"/iphone-pwa/practice/', checkout)
                self.assertNotIn(f'if({host}){{goBack();return}}', html)
                self.assertNotIn(f'({host}?', html.split("function showLimitNow(){")[1].split("\n}")[0] if "function showLimitNow(){" in html else "")
        mistakes = Path("app/static/course_v3_mistakes.html").read_text(encoding="utf-8")
        standalone_voice = Path("app/static/course_v3_voice.html").read_text(encoding="utf-8")
        self.assertIn('$("lim-btn").hidden=false;', mistakes)
        self.assertIn('$("pwb").hidden=false;', standalone_voice)
        for expression in (
            'function premium(){App.goPay("v3_mistake_review")}',
            'function premium(){App.goPay("v3_test_limit")}',
            'function goPremium(){App.goPay("v3_voice_limit")}',
            '$("pwb").hidden=false;',
        ):
            self.assertIn(expression, course)
        self.assertNotIn('hidden=PWA_COURSE_HOST', course)
        self.assertNotIn('if(window.CourseAds&&CourseAds.showLimitPromo){', course)
        # NXT-019 (package 3): five practice limits open the shared inline Pro sheet.
        self.assertEqual(course.count('CourseAds.showLimitPromo'), 0)
        self.assertGreaterEqual(course.count('if(openLimitPro("v3_'), 5)
        # NXT-019 8.2: purchases open the in-page checkout layer on both hosts;
        # each host frames its own canonical checkout page.
        self.assertIn('query.set("mode","subscription");App.openPwaCheckout(query);', course)
        self.assertIn('trial:"/iphone-pwa/onboarding/li",pay:"/iphone-pwa/checkout"', course)
        self.assertIn('frame.src=CHECKOUT_LAYER_HOST[trial?"trial":"pay"]+"?"+query.toString();', course)

    def test_existing_checkout_ui_never_enters_fake_pwa_preview(self):
        html = (Path("app/static") / "subscription.html").read_text(encoding="utf-8")
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        self.assertIn('PWA_CHECKOUT_HOST=location.pathname==="/iphone-pwa/checkout"', html)
        self.assertIn('preview:!INIT_DATA&&!PWA_CHECKOUT_HOST', html)
        self.assertIn('if(!INIT_DATA&&!PWA_CHECKOUT_HOST){', html)
        # Region is non-authoritative local UI state, accessible only after
        # the same verified PWA session supplies a positive owner ID.
        self.assertIn('PWA_CHECKOUT_HOST?Number(PWA_CHECKOUT_ACTOR?.user_id)', html)
        self.assertIn('if(!Number.isSafeInteger(owner)||owner<=0)return "";', html)
        self.assertIn('(PWA_CHECKOUT_HOST?"pwa:":"")+owner', html)
        self.assertIn('if(!key)return "";', html)
        self.assertIn('"/api/v3/pwa/subscription/submit"', html)
        self.assertIn('"/api/v3/pwa/subscription/payment-status"', html)
        self.assertIn('"X-HSK-PWA-CSRF":actor.csrf', html)
        self.assertIn('const response=await checkoutTransport(API.event', html)
        self.assertIn('"/iphone-pwa/practice/voice"', html)
        # NXT-019 8.2: purchases open the in-page checkout layer on both hosts;
        # each host frames its own canonical checkout page.
        self.assertIn('query.set("mode","subscription");App.openPwaCheckout(query);', course)
        self.assertIn('trial:"/iphone-pwa/onboarding/li",pay:"/iphone-pwa/checkout"', course)
        self.assertIn('frame.src=CHECKOUT_LAYER_HOST[trial?"trial":"pay"]+"?"+query.toString();', course)

    async def test_pwa_language_updates_canonical_learner_only_with_csrf(self):
        path = "/api/v3/pwa/language"
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN}, json={"language": "tj"},
        )).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN}, json={"language": "tj"},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            path, headers={**headers, "Origin": "https://not-us.example"},
            json={"language": "tj"},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            path, headers=headers, json={"language": "tg"},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            path, headers=headers, json={"language": "tj", "user_id": 999},
        )).status_code, 422)
        response = await self.client.post(
            path, headers=headers, json={"language": "tj"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"ok": True, "language": "tj"})
        async with self.sessions() as db:
            owner = await db.get(User, 1)
            self.assertEqual(owner.language, "tj")
        self.settings.PWA_AUTH_ENABLED = False
        self.assertEqual((await self.client.post(
            path, headers=headers, json={"language": "uz"},
        )).status_code, 503)

    def test_original_language_picker_uses_same_pwa_session_and_preserves_telegram(self):
        page = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        self.assertIn('"/api/v3/language":"/api/v3/pwa/language"', page)
        self.assertIn('if(!INIT_DATA&&!PWA_COURSE_HOST)return;', page)
        self.assertIn('_apiPost("/api/v3/language",{language:l})', page)
        self.assertIn('"X-HSK-PWA-CSRF":actor.csrf', page)

    async def test_pwa_recognition_profile_uses_real_owner_level_and_progress(self):
        path = "/api/v3/pwa/practice/profile"
        self.assertEqual((await self.client.get(path)).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        with patch(
            "app.api.miniapp_practice.CourseProgressRepository.get_by_user_id",
            new_callable=AsyncMock,
        ) as progress:
            progress.return_value = SimpleNamespace(
                level="hsk1", completed_lessons_count=7,
            )
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["level"], "hsk1")
            self.assertEqual(response.json()["completed_lessons"], 7)
            self.assertEqual(response.headers["cache-control"], "no-store")
            progress.assert_awaited_once_with(1)
            progress.return_value = SimpleNamespace(
                level="hsk2", completed_lessons_count=30,
            )
            wrong_band = await self.client.get(path)
            self.assertEqual(wrong_band.json()["completed_lessons"], 0)
        # The legacy Telegram-only API is not mounted in this isolated
        # router fixture, so it cannot be used to establish browser identity.
        self.assertNotIn("telegram_id", response.json())

    def test_recognition_browser_requests_keep_server_quota_and_telegram_isolation(self):
        source = (Path("app/static") / "course_v3_recognition.html").read_text(encoding="utf-8")
        course = (Path("app/static") / "course-v3.html").read_text(encoding="utf-8")
        self.assertIn('PWA_RECOGNITION_HOST=location.pathname==="/iphone-pwa/practice/recognition"', source)
        self.assertIn('"/api/v3/practice/daily-gate":"/api/v3/pwa/practice/daily-gate"', source)
        self.assertIn('"/api/v3/practice/words":"/api/v3/pwa/practice/words"', source)
        self.assertIn('"/api/v3/practice/report":"/api/v3/pwa/practice/report"', source)
        self.assertIn('"/api/v3/pwa/practice/profile"', source)
        self.assertIn('delete payload.initData;delete payload.user_id;delete payload.telegram_id;', source)
        self.assertIn('"X-HSK-PWA-CSRF":s.csrf', source)
        self.assertIn('if(!PWA_RECOGNITION_HOST&&window.CourseAds)', source)
        self.assertIn('"/course_v3_recognition.html":"/iphone-pwa/practice/recognition"', course)
        # NXT-019 package 4: the host table maps each practice page (Telegram frames its own path).
        self.assertIn("var page=CHECKOUT_LAYER_HOST.practicePath(path);", course)
        self.assertIn('target.searchParams.set("embedded","1");frame.src=target.href;', course)
        self.assertIn("mountPracticeFrame(new URL(page+source.search,location.origin),courseMessage", course)
        self.assertIn('"/course_v3_memorize.html":"/iphone-pwa/practice/memorize"', course)
        self.assertIn("if(!page){", course)
        self.assertIn('if(!PWA_RECOGNITION_HOST)return fetch(url,{', source)
        self.assertNotIn("user-scalable=no", source)

    async def test_pwa_practice_lifetime_gate_shares_telegram_policy_and_owner(self):
        path = "/api/v3/pwa/practice/daily-gate"
        payload = {"feature": "recognition", "ref": "browser-attempt-1"}
        unauthenticated = await self.client.post(
            path, headers={"Origin": ORIGIN}, json=payload,
        )
        self.assertEqual(unauthenticated.status_code, 401, unauthenticated.text)
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        allowed_headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        for headers in [
            {"Origin": ORIGIN},
            {"Origin": "https://attacker.test", "X-HSK-PWA-CSRF": csrf},
        ]:
            denied = await self.client.post(path, headers=headers, json=payload)
            self.assertEqual(denied.status_code, 403, denied.text)
        forged = await self.client.post(
            path, headers=allowed_headers,
            json={**payload, "initData": "forged"},
        )
        self.assertEqual(forged.status_code, 400, forged.text)
        self.assertEqual((await self.client.post(
            path, headers={**allowed_headers, "X-Telegram-Init-Data": "forged"},
            json=payload,
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            path, headers=allowed_headers,
            json={**payload, "user_id": 2002},
        )).status_code, 400)
        with patch(
            "app.api.miniapp_entitlements.CourseAccessPolicyService.get_policy",
            new_callable=AsyncMock,
        ) as policy, patch(
            "app.api.miniapp_entitlements.CourseMiniAppAccessService.consume_daily_use",
            new_callable=AsyncMock,
        ) as consume, patch(
            "app.api.miniapp_entitlements.shadow_compare_gate",
            new_callable=AsyncMock,
        ):
            policy.return_value = SimpleNamespace(free_active=False)
            consume.return_value = {
                "allowed": True, "is_paid": False, "remaining": 0,
            }
            ok = await self.client.post(path, headers=allowed_headers, json=payload)
            self.assertEqual(ok.status_code, 200, ok.text)
            self.assertTrue(ok.json()["allowed"])
            self.assertEqual(ok.headers["cache-control"], "no-store")
            self.assertEqual(consume.await_args.args[0].id, 1)
            self.assertEqual(consume.await_args.kwargs["feature_key"], "recognition")
            self.assertEqual(consume.await_args.kwargs["ref"], "browser-attempt-1")
            self.assertIs(consume.await_args.kwargs["lifetime"], True)
            consume.return_value = {
                "allowed": False, "is_paid": False,
                "error": "free_feature_limit_reached",
            }
            denied = await self.client.post(
                path, headers=allowed_headers,
                json={"feature": "recognition", "ref": "new-attempt-2"},
            )
            self.assertEqual(denied.status_code, 403, denied.text)
            self.assertEqual(denied.json()["ad"]["available"], False)
            self.assertEqual(consume.await_count, 2)
        # Legacy Telegram endpoint keeps signed initData as its only authority.
        legacy = await self.client.post(
            "/api/v3/practice/daily-gate", json=payload,
        )
        self.assertEqual(legacy.status_code, 401, legacy.text)

    async def test_pwa_drill_words_and_report_reuse_canonical_owner_and_guards(self):
        words_path = "/api/v3/pwa/practice/words"
        report_path = "/api/v3/pwa/practice/report"
        self.assertEqual((await self.client.post(
            words_path, headers={"Origin": ORIGIN},
            json={"feature": "recognition", "limit": 3},
        )).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}
        for forbidden in [
            {"feature": "recognition", "limit": 3, "initData": "pretend-telegram"},
            {"feature": "recognition", "limit": 3, "user_id": 999},
        ]:
            response = await self.client.post(words_path, headers=headers, json=forbidden)
            self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual((await self.client.post(
            words_path, headers={"Origin": "https://evil.test", "X-HSK-PWA-CSRF": csrf},
            json={"feature": "recognition", "limit": 3},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            words_path, headers={"Origin": ORIGIN},
            json={"feature": "recognition", "limit": 3},
        )).status_code, 403)
        with patch(
            "app.api.miniapp_practice.CourseWordMasteryService.drill_words",
            new_callable=AsyncMock,
        ) as words:
            words.return_value = {"words": [{"hanzi": "你", "kind": "review"}]}
            response = await self.client.post(
                words_path, headers=headers,
                json={"feature": "recognition", "limit": 3},
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["words"][0]["hanzi"], "你")
            self.assertEqual(response.headers.get("cache-control"), "no-store")
            self.assertEqual(words.await_args.args[0].id, 1)
            self.assertEqual(words.await_args.kwargs["limit"], 3)
        self.assertEqual((await self.client.post(
            "/api/v3/practice/words",
            json={"feature": "recognition", "limit": 3},
        )).status_code, 401)
        report = {
            "feature": "recognition", "level": "hsk1", "language": "uz",
            "mistakes": [{"hanzi": "好", "selected": "坏"}],
            "results": [{"hanzi": "好", "correct": False}],
        }
        self.assertEqual((await self.client.post(
            report_path, headers={"Origin": ORIGIN}, json=report,
        )).status_code, 403)
        with patch(
            "app.api.miniapp_practice.CourseDrillSignalService.record",
            new_callable=AsyncMock,
        ) as mistakes, patch(
            "app.api.miniapp_practice.CourseWordMasteryService.record_drill",
            new_callable=AsyncMock,
        ) as mastery:
            mistakes.return_value = 1
            mastery.return_value = 1
            result = await self.client.post(report_path, headers=headers, json=report)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["recorded"], 1)
            self.assertEqual(result.json()["scheduled"], 1)
            self.assertEqual(mistakes.await_args.args[0].id, 1)
            self.assertEqual(mastery.await_args.args[0].id, 1)
        self.assertEqual((await self.client.post(
            "/api/v3/practice/report", json=report,
        )).status_code, 401)

    async def test_pwa_map_requires_browser_cookie_origin_csrf_and_locked_owner(self):
        # Real map service is shared with Telegram; isolate just the transport
        # to verify the correct canonical actor reaches the single map engine.
        # app.main initializes aiogram at import time. The test needs only a
        # syntactically valid fake token; do not change production validation.
        from app.config import settings as main_settings
        with patch.object(main_settings, "BOT_TOKEN", self.settings.BOT_TOKEN):
            import app.main as main
        from fastapi.responses import JSONResponse

        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        cookie = self.client.cookies.get(PWA_SESSION_COOKIE)
        app = FastAPI()
        app.add_api_route("/api/v3/pwa/map", main.pwa_course_map, methods=["POST"])
        with patch.object(main, "async_session_maker", self.sessions), patch.object(
            main, "settings", self.settings,
        ), patch.object(
            main, "_course_v3_map_for_user", new_callable=AsyncMock,
        ) as shared:
            shared.return_value = JSONResponse({"ok": True, "level": "hsk1"})
            client = AsyncClient(
                transport=ASGITransport(app=app), base_url=ORIGIN,
                cookies={PWA_SESSION_COOKIE: cookie},
            )
            try:
                url = "/api/v3/pwa/map"
                self.assertEqual((await client.get(url)).status_code, 405)
                missing_csrf = await client.post(url, headers={"Origin": ORIGIN})
                self.assertEqual(missing_csrf.status_code, 403, missing_csrf.text)
                wrong_origin = await client.post(
                    url, headers={
                        "Origin": "https://attacker.test",
                        "X-HSK-PWA-CSRF": csrf,
                    },
                )
                self.assertEqual(wrong_origin.status_code, 403, wrong_origin.text)
                forged_tg = await client.post(
                    url, headers={
                        "Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
                        "X-Telegram-Init-Data": "fake",
                    },
                )
                self.assertEqual(forged_tg.status_code, 422, forged_tg.text)
                shared.assert_not_awaited()
                good = await client.post(
                    url + "?tz=480&source=pwa_course_v3",
                    headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf},
                )
                self.assertEqual(good.status_code, 200, good.text)
                self.assertEqual(good.headers["cache-control"], "no-store")
                self.assertEqual(good.headers["x-hsk-pwa-user-id"], "1")
                shared.assert_awaited_once()
                args, kwargs = shared.await_args
                self.assertEqual(args[2].id, 1)
                self.assertEqual(kwargs["telegram_id"], 1001)
                self.assertEqual(kwargs["default_source"], "pwa_course_v3")
                self.assertEqual(args[0].query_params["tz"], "480")
                # A fake owner in a JSON request body is never treated as actor.
                shared.reset_mock()
                again = await client.post(
                    url, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf},
                    json={"user_id": 999},
                )
                self.assertEqual(again.status_code, 200, again.text)
                self.assertEqual(shared.await_args.args[2].id, 1)
            finally:
                await client.aclose()
            anonymous = AsyncClient(
                transport=ASGITransport(app=app), base_url=ORIGIN,
            )
            try:
                denied = await anonymous.post(
                    "/api/v3/pwa/map",
                    headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf},
                )
                self.assertEqual(denied.status_code, 401, denied.text)
            finally:
                await anonymous.aclose()

    async def test_pwa_map_accepts_verified_google_only_actor_without_telegram(self):
        from app.config import settings as main_settings
        with patch.object(main_settings, "BOT_TOKEN", self.settings.BOT_TOKEN):
            import app.main as main
        from fastapi.responses import JSONResponse
        from app.services import google_auth

        state = await self.begin()
        new_identity = VerifiedIdentity(
            provider="google", subject="map-browser-only-subject",
            email="map-browser@example.test", email_verified=True,
            display_name="Browser learner",
            audience="222-desktop.apps.googleusercontent.com",
        )
        with patch.object(google_auth, "exchange_code", return_value="browser-only-token"), patch.object(
            google_auth, "verify_desktop_id_token", return_value=new_identity,
        ):
            callback = await self.client.get(
                "/api/v3/native-auth/oauth/callback/google",
                params={"state": state, "code": "browser-only-code"},
            )
        self.assertEqual(callback.status_code, 303, callback.text)
        me = (await self.client.get("/api/v3/pwa-auth/session")).json()
        self.assertFalse(me["telegram_linked"])
        app = FastAPI()
        app.add_api_route("/api/v3/pwa/map", main.pwa_course_map, methods=["POST"])
        with patch.object(main, "async_session_maker", self.sessions), patch.object(
            main, "settings", self.settings,
        ), patch.object(
            main, "_course_v3_map_for_user", new_callable=AsyncMock,
        ) as shared:
            shared.return_value = JSONResponse({"ok": True, "level": "hsk1"})
            client = AsyncClient(
                transport=ASGITransport(app=app), base_url=ORIGIN,
                cookies={PWA_SESSION_COOKIE: self.client.cookies.get(PWA_SESSION_COOKIE)},
            )
            try:
                result = await client.post(
                    "/api/v3/pwa/map", headers={
                        "Origin": ORIGIN, "X-HSK-PWA-CSRF": me["csrf"],
                    },
                )
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(result.headers["x-hsk-pwa-user-id"], str(me["user_id"]))
                shared.assert_awaited_once()
                self.assertEqual(shared.await_args.args[2].id, me["user_id"])
                self.assertIsNone(shared.await_args.kwargs["telegram_id"])
            finally:
                await client.aclose()

    def test_pwa_map_and_legacy_map_share_single_full_policy_engine(self):
        source = Path("app/main.py").read_text(encoding="utf-8")
        start = source.index("async def _course_v3_map_for_user(")
        stop = source.index('@app.get("/api/v3/invite")', start)
        block = source[start:stop]
        service = block[:block.index('@app.get("/api/v3/map")')]
        self.assertIn("LessonAccessService(session).apply_map(", service)
        self.assertIn("today_service = CourseTodayService(session)", service)
        self.assertIn("await today_service.payload(", service)
        self.assertIn("CourseSalesExperimentService(session).resolve_offer(", service)
        self.assertIn("CourseTrackService(session).hsk30_access(user)", service)
        self.assertIn("progress_repo.get_by_user_id(user.id, for_update=True)", service)
        self.assertIn('data["progress"]', service)
        self.assertIn('data["notifications"]', service)
        self.assertIn("await session.commit()", service)
        self.assertIn('default_source: str = "course_v3"', block)
        self.assertEqual(block.count("await _course_v3_map_for_user("), 2)
        self.assertIn("get_by_telegram_id_for_update(telegram_id)", block)
        self.assertIn("get_by_user_id(actor.id, lock=True)", block)
        self.assertIn('raise PwaAuthError("pwa_session_required")', block)
        self.assertIn("require_same_origin(request, settings)", block)
        self.assertIn('request.headers.get("X-HSK-PWA-CSRF")', block)
        self.assertIn('default_source="pwa_course_v3"', block)
        self.assertIn(
            'request.query_params.get("source") if default_source == "course_v3" else None',
            service,
        )
        self.assertIn('dedupe_prefix = "course-v3" if default_source == "course_v3"', service)
        self.assertNotIn("PWA_SESSION_COOKIE", service)

    async def test_pwa_course_track_routes_require_pwa_session_and_no_native_bypass(self):
        # Legacy Telegram route rejects a PWA cookie even after browser login.
        unauthed = await self.client.get("/api/v3/pwa/course-tracks")
        self.assertEqual(unauthed.status_code, 401)
        unauthed_switch = await self.client.post(
            "/api/v3/pwa/course-tracks/switch",
            headers={"Origin": ORIGIN},
            json={"target_track": "hsk20", "level": "hsk1"},
        )
        self.assertEqual(unauthed_switch.status_code, 401)
        state = await self.begin()
        await self.callback(state)
        legacy = await self.client.get("/api/v3/course-tracks")
        self.assertEqual(legacy.status_code, 401)
        with patch("app.api.course_tracks._status_payload", new_callable=AsyncMock) as shared:
            shared.return_value = {"ok": True, "active_track": "hsk20"}
            response = await self.client.get("/api/v3/pwa/course-tracks")
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["active_track"], "hsk20")
            self.assertEqual(shared.await_args.args[1].id, 1)
        self.assertEqual(response.headers.get("cache-control"), "no-store")

    async def test_pwa_rating_uses_verified_actor_and_shared_leaderboard(self):
        path = "/api/v3/pwa/gamification"
        body = {"timezone_offset_minutes": 330}
        anonymous = await self.client.post(
            path, headers={"Origin": ORIGIN}, json=body,
        )
        self.assertEqual(anonymous.status_code, 401)

        state = await self.begin()
        await self.callback(state)
        owner = (await self.client.get("/api/v3/pwa-auth/session")).json()
        self.assertEqual(
            (await self.client.post(
                path, headers={"Origin": "https://attacker.test",
                               "X-HSK-PWA-CSRF": owner["csrf"]}, json=body,
            )).status_code,
            403,
        )
        self.assertEqual(
            (await self.client.post(
                path, headers={"Origin": ORIGIN}, json=body,
            )).status_code,
            403,
        )
        self.assertEqual(
            (await self.client.post(
                path, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": owner["csrf"],
                               "X-Telegram-Init-Data": "forged=telegram"}, json=body,
            )).status_code,
            422,
        )
        response = await self.client.post(
            path,
            headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": owner["csrf"]},
            json=body,
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["league_size"], 1)
        self.assertEqual(len(payload["leaderboard"]), 1)
        self.assertEqual(payload["leaderboard"][0]["user_id"], 1)
        self.assertTrue(payload["leaderboard"][0]["is_current_user"])
        self.assertEqual(payload["leaderboard"][0]["league"], payload["league"])
        self.assertNotIn("telegram_id", payload["leaderboard"][0])
        self.assertNotIn("username", payload["leaderboard"][0])

    async def test_pwa_reward_chest_uses_verified_actor_and_server_readiness(self):
        path = "/api/v3/pwa/reward-chest/open"
        anonymous = await self.client.post(path, headers={"Origin": ORIGIN}, json={})
        self.assertEqual(anonymous.status_code, 401)

        state = await self.begin()
        await self.callback(state)
        owner = (await self.client.get("/api/v3/pwa-auth/session")).json()
        csrf = owner["csrf"]
        self.assertEqual((await self.client.post(
            path, headers={"Origin": "https://attacker.test", "X-HSK-PWA-CSRF": csrf}, json={},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN}, json={},
        )).status_code, 403)
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
                           "X-Telegram-Init-Data": "forged=telegram"}, json={},
        )).status_code, 422)
        self.assertEqual((await self.client.post(
            path, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf},
            json={"user_id": 999},
        )).status_code, 422)

        # A new account has not earned a chest: the server refuses and no XP is written.
        not_ready = await self.client.post(
            path, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}, json={},
        )
        self.assertEqual(not_ready.status_code, 400, not_ready.text)
        self.assertEqual(not_ready.headers.get("cache-control"), "no-store")
        self.assertFalse(not_ready.json()["ok"])
        self.assertEqual(not_ready.json()["error"], "reward_chest_not_ready")

        with patch(
            "app.services.course_gamification_service.CourseGamificationService.open_reward_chest",
            new_callable=AsyncMock,
        ) as opened:
            opened.return_value = {"ok": True, "reward_type": "xp", "reward_value": 10, "xp": 110}
            response = await self.client.post(
                path, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}, json={},
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["reward_value"], 10)
        self.assertEqual(opened.await_count, 1)
        self.assertEqual(opened.await_args.args[0].id, owner["user_id"])

    async def test_pwa_course_track_mutations_require_origin_csrf_and_canonical_actor(self):
        state = await self.begin()
        await self.callback(state)
        owner = (await self.client.get("/api/v3/pwa-auth/session")).json()
        csrf = owner["csrf"]
        path = "/api/v3/pwa/course-tracks/switch"
        body = {"target_track": "hsk20", "level": "hsk1"}
        self.assertEqual(
            (await self.client.post(path, headers={"Origin": "https://evil.test",
                                                   "X-HSK-PWA-CSRF": csrf}, json=body)).status_code,
            403,
        )
        self.assertEqual(
            (await self.client.post(path, headers={"Origin": ORIGIN}, json=body)).status_code,
            403,
        )
        self.assertEqual(
            (await self.client.post(path, headers={"Origin": ORIGIN,
                                                  "X-HSK-PWA-CSRF": "bad"}, json=body)).status_code,
            403,
        )
        self.assertEqual(
            (await self.client.post(
                path, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf},
                json={**body, "initData": "forged=telegram"},
            )).status_code,
            422,
        )
        with patch("app.api.course_tracks.CourseTrackService.switch", new_callable=AsyncMock) as switch, patch(
            "app.api.course_tracks.CourseTrackService.change_level", new_callable=AsyncMock,
        ) as change_level, patch(
            "app.api.course_tracks.Hsk30UnlockService.payment_eligibility", new_callable=AsyncMock,
        ) as eligibility:
            change_level.return_value = {"active_track": "hsk20", "active_level": "hsk1"}
            switch.return_value = {"active_track": "hsk20", "active_level": "hsk1"}
            eligibility.return_value = {"payment_enabled": False}
            passed = await self.client.post(
                path, headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf}, json=body,
            )
            self.assertEqual(passed.status_code, 200, passed.text)
            self.assertTrue(passed.json()["ok"])
            performed = change_level if change_level.await_count else switch
            self.assertEqual(performed.await_count, 1)
            self.assertEqual(performed.await_args.args[0].id, owner["user_id"])
        self.assertEqual((await self.client.post(
            "/api/v3/pwa/course-tracks/promo-shown",
            headers={"Origin": ORIGIN}, json={},
        )).status_code, 403)

    async def test_origin_required_and_pwa_disabled_fails_closed(self):
        no_origin = await self.client.post(
            "/api/v3/pwa-auth/start", json={"provider": "google"},
        )
        self.assertEqual(no_origin.status_code, 403)
        bad_origin = await self.client.post(
            "/api/v3/pwa-auth/start",
            headers={"Origin": "https://attacker.test"},
            json={"provider": "google"},
        )
        self.assertEqual(bad_origin.status_code, 403)
        self.settings.PWA_AUTH_ENABLED = False
        disabled = await self.client.post(
            "/api/v3/pwa-auth/start",
            headers={"Origin": ORIGIN}, json={"provider": "google"},
        )
        self.assertEqual(disabled.status_code, 503)
        session = await self.client.get("/api/v3/pwa-auth/session")
        self.assertEqual(session.status_code, 503)
        self.assertEqual((await self.client.get("/iphone-pwa")).status_code, 503)
        self.assertEqual((await self.client.get("/iphone-pwa-login.js")).status_code, 503)
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/providers")).status_code, 503)
        self.assertEqual((await self.client.post(
            "/api/v3/pwa/gamification", headers={"Origin": ORIGIN},
            json={"timezone_offset_minutes": 330},
        )).status_code, 503)

    async def test_pwa_google_callback_same_site_as_browser_proof_with_native_isolation(self):
        """Google must return to the PWA cookie host, not Railway/native OAuth."""
        from app.services import google_auth
        from app.services.native_oauth_service import NativeOAuthService

        site_origin = "https://pwa.example.test"
        callback_origin = "https://oauth.example.test"
        self.settings.PUBLIC_SITE_URL = site_origin
        self.settings.OAUTH_REDIRECT_BASE_URL = callback_origin

        started = await self.client.post(
            f"{site_origin}/api/v3/pwa-auth/start",
            headers={"Origin": site_origin},
            json={"provider": "google", "language": "uz"},
        )
        self.assertEqual(started.status_code, 200, started.text)
        self.assertIn(PWA_OAUTH_COOKIE, started.cookies)
        query = parse_qs(urlparse(started.json()["authorize_url"]).query)
        redirect_uri = query["redirect_uri"][0]
        state = query["state"][0]
        self.assertEqual(
            redirect_uri,
            site_origin + "/api/v3/native-auth/oauth/callback/google",
        )
        async with self.sessions() as db:
            oauth = NativeOAuthService(db, self.settings)
            self.assertEqual(oauth.redirect_uri("google", platform="macos"),
                             callback_origin + "/api/v3/native-auth/oauth/callback/google")
            self.assertEqual(oauth.redirect_uri("google", platform="windows"),
                             callback_origin + "/api/v3/native-auth/oauth/callback/google")
            self.assertEqual(oauth.redirect_uri("apple", platform="pwa"),
                             callback_origin + "/api/v3/native-auth/oauth/callback/apple")

        # Simulate the regression: Railway cannot receive a __Host- PWA
        # proof cookie set by the other origin. It must not authenticate.
        wrong_host = await self.client.get(
            f"{callback_origin}/api/v3/native-auth/oauth/callback/google",
            params={"state": state, "code": "auth-code"},
        )
        self.assertIn("pwa_oauth_proof_invalid", wrong_host.text)
        self.assertNotIn(PWA_SESSION_COOKIE, wrong_host.cookies)

        # On the real cookie origin the exact same request succeeds, and
        # the Google token exchange must reuse the start redirect_uri.
        with patch.object(google_auth, "exchange_code", return_value="google-id-token") as exchange, patch.object(
            google_auth, "verify_desktop_id_token", return_value=identity(),
        ):
            completed = await self.client.get(
                redirect_uri, params={"state": state, "code": "auth-code"},
                follow_redirects=False,
            )
        self.assertEqual(completed.status_code, 303, completed.text)
        self.assertEqual(completed.headers["location"], "/iphone-pwa")
        self.assertIn(PWA_SESSION_COOKIE, completed.cookies)
        self.assertEqual(exchange.call_args.kwargs["redirect_uri"], redirect_uri)
        self.assertEqual(
            (await self.client.get(f"{site_origin}/api/v3/pwa-auth/session")).json()["user_id"],
            1,
        )

        legacy_origin = await self.client.post(
            f"{callback_origin}/api/v3/pwa-auth/start",
            headers={"Origin": callback_origin},
            json={"provider": "google", "language": "uz"},
        )
        self.assertEqual(legacy_origin.status_code, 200, legacy_origin.text)

        wrong_origin = await self.client.post(
            f"{site_origin}/api/v3/pwa-auth/start",
            headers={"Origin": "https://attacker.example.test"},
            json={"provider": "google", "language": "uz"},
        )
        self.assertEqual(wrong_origin.status_code, 403)

    async def test_pwa_google_fails_closed_on_invalid_public_origin_without_affecting_desktop(self):
        from app.services.native_oauth_service import NativeOAuthService
        self.settings.PUBLIC_SITE_URL = "https://attacker.test/redirect"
        self.settings.OAUTH_REDIRECT_BASE_URL = "https://oauth.example.test"
        async with self.sessions() as db:
            oauth = NativeOAuthService(db, self.settings)
            self.assertEqual(
                oauth.redirect_uri("google", platform="macos"),
                "https://oauth.example.test/api/v3/native-auth/oauth/callback/google",
            )
            with self.assertRaises(Exception) as caught:
                oauth.redirect_uri("google", platform="pwa")
            self.assertEqual(str(caught.exception), "oauth_provider_unconfigured")

    async def test_pwa_only_rollback_fences_existing_sessions_without_account_deletion(self):
        """Feature OFF must close both browser HTML and API routes, not Telegram.

        Turning it back ON in an isolated test preserves the canonical user's
        existing verified session and progress ownership; no database cleanup
        or native/Telegram token invalidation is a legitimate PWA rollback.
        """
        state = await self.begin()
        await self.callback(state)
        session_url = "/api/v3/pwa-auth/session"
        actor = (await self.client.get(session_url)).json()
        self.assertEqual(actor["user_id"], 1)
        paths = (
            "/iphone-pwa",
            "/iphone-pwa/manifest.webmanifest",
            "/iphone-pwa/course",
            "/iphone-pwa/practice/recognition",
            "/iphone-pwa/practice/memorize",
            "/iphone-pwa/practice/pronunciation",
            "/iphone-pwa/practice/mistakes",
            "/iphone-pwa/practice/test",
            "/iphone-pwa/practice/voice",
            "/iphone-pwa/onboarding",
            "/api/v3/pwa/account-notices",
        )
        for url in paths:
            with self.subTest(enabled=url):
                result = await self.client.get(url, follow_redirects=False)
                self.assertEqual(
                    result.status_code, 303 if url == "/iphone-pwa" else 200,
                    (url, result.text[:160]),
                )
                if url == "/iphone-pwa":
                    self.assertEqual(result.headers["location"], "/iphone-pwa/course")

        self.settings.PWA_AUTH_ENABLED = False
        for url in (session_url, *paths, "/api/v3/pwa/notifications"):
            with self.subTest(disabled=url):
                result = await self.client.get(url, follow_redirects=False)
                self.assertEqual(result.status_code, 503, (url, result.text[:160]))
                self.assertEqual(result.headers.get("cache-control"), "no-store")

        csrf_headers = {"Origin": ORIGIN, "X-HSK-PWA-CSRF": actor["csrf"]}
        forbidden = await self.client.post(
            "/api/v3/pwa/practice/daily-gate",
            headers=csrf_headers,
            json={"feature": "recognition", "ref": "rollback-must-not-consume"},
        )
        self.assertEqual(forbidden.status_code, 503, forbidden.text)
        no_logout = await self.client.post(
            "/api/v3/pwa-auth/logout", headers=csrf_headers,
        )
        self.assertEqual(no_logout.status_code, 503, no_logout.text)
        # Legacy Telegram API is still protected by signed initData, not by
        # the browser feature flag or a valid PWA cookie.
        legacy = await self.client.post(
            "/api/v3/practice/daily-gate",
            json={"feature": "recognition", "ref": "rollback-legacy"},
        )
        self.assertEqual(legacy.status_code, 401, legacy.text)

        self.settings.PWA_AUTH_ENABLED = True
        restored = await self.client.get(session_url)
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertEqual(restored.json()["user_id"], 1)
        self.assertEqual(restored.json()["csrf"], actor["csrf"])
        async with self.sessions() as db:
            original = await db.get(User, 1)
            self.assertEqual((original.telegram_id, original.status), (1001, "free"))
            self.assertIsNotNone(await db.scalar(
                select(UserIdentity.id).where(UserIdentity.user_id == 1)
            ))

    async def test_login_only_page_uses_source_tokens_and_existing_catalog(self):
        page = await self.client.get("/iphone-pwa")
        self.assertEqual(page.status_code, 200, page.text)
        self.assertIn("text/html", page.headers["Content-Type"])
        self.assertIn("script-src 'self'", page.headers["Content-Security-Policy"])
        self.assertIn("/course_v3_data/design-tokens.css", page.text)
        self.assertIn("/course_v3_data/hsk-common-i18n.js", page.text)
        self.assertNotIn("Telegram.WebApp", page.text)
        script = await self.client.get("/iphone-pwa-login.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("HSKAI_COMMON_I18N", script.text)
        self.assertNotIn("Telegram.WebApp.initData", script.text)
        providers = await self.client.get("/api/v3/pwa-auth/providers")
        self.assertEqual(providers.json(), {"ok": True, "providers": ["google"]})

    async def test_android_login_visual_source_and_three_locale_copy(self):
        """Login shell reuses Android entry components, not a second design."""
        response = await self.client.get("/iphone-pwa")
        self.assertEqual(response.status_code, 200)
        html = response.text
        for fragment in (
            "/assets/characters/hsk-character-pack.js",
            "/assets/characters/hsk-character-pack.css",
            'id="panda"',
            'class="hero-panda"',
            "min-height:68px",
            "border-radius:22px",
            'class="tagline"',
            "motif--left",
            "motif--right",
            "font-size:32px",
            ".subtitle{font-size:16px",
            ".provider__label{font-size:16px",
            "color-mix(in srgb,var(--hsk-card-surface) 98%",
            "overflow-y:auto",
        ):
            self.assertIn(fragment, html)
        self.assertLess(html.index('data-provider="telegram"'),
                        html.index('data-provider="google"'))
        self.assertLess(html.index('data-provider="google"'),
                        html.index('data-provider="apple"'))
        self.assertEqual(html.count("provider__chevron"), 4)  # CSS + 3 cards
        js = (Path("app/static") / "iphone-pwa-login.js").read_text(encoding="utf-8")
        self.assertIn('window.HSKCharacters.mount', js)
        self.assertIn('button.dataset.provider === "telegram"', js)
        self.assertIn('message("pwaAuth.telegramPending"', js)
        self.assertNotIn("Telegram.WebApp.initData", js)
        # All new copy lives in one local-first owner; Android's frozen
        # exact phrases are their source, not a second in-page dictionary.
        source = {
            "uz": "values",
            "ru": "values-ru",
            "tj": "values-tg",
        }
        keys = {
            "pwaAuth.welcome": "auth_welcome_greeting",
            "pwaAuth.choose": "auth_choose_method",
            "pwaAuth.tagline": "auth_tagline",
        }
        for lang, folder in source.items():
            with self.subTest(lang=lang):
                catalog = json.loads((Path("localization/ui") / lang / "common.json").read_text(encoding="utf-8"))
                native = ET.parse(Path("android/app/src/main/res") / folder / "strings.xml")
                native_map = {x.attrib["name"]: x.text or "" for x in native.getroot().findall("string")}
                for key, resource in keys.items():
                    self.assertIn(key, catalog["messages"])
                    self.assertEqual(
                        catalog["messages"][key],
                        native_map[resource].replace(r"\u2014", "—"),
                    )
                self.assertTrue(catalog["messages"]["pwaAuth.telegramPending"].strip())
        bundle = (Path("app/static/course_v3_data") / "hsk-common-i18n.js").read_text(encoding="utf-8")
        self.assertIn('"pwaAuth.welcome"', bundle)
        self.assertIn('"pwaAuth.telegramPending"', bundle)

    async def test_telegram_bot_approval_claims_only_the_originating_browser(self):
        from app.services.desktop_auth_service import DesktopAuthService
        started = await self.client.post(
            "/api/v3/pwa-auth/telegram/start",
            headers={"Origin": ORIGIN},
            json={"language": "uz"},
        )
        self.assertEqual(started.status_code, 200, started.text)
        payload = started.json()
        self.assertNotIn("polling_secret", payload)
        self.assertNotIn("display_code", payload)
        self.assertIn("pwa_link_", payload["authorize_url"])
        link_id = payload["link_request_id"]
        body = {"link_request_id": link_id}
        before = await self.client.post(
            "/api/v3/pwa-auth/telegram/claim",
            headers={"Origin": ORIGIN}, json=body,
        )
        self.assertEqual(before.json(), {"ok": True, "status": "pending"})
        stranger = AsyncClient(transport=ASGITransport(app=self.client._transport.app), base_url=ORIGIN)
        try:
            spoof = await stranger.post(
                "/api/v3/pwa-auth/telegram/claim",
                headers={"Origin": ORIGIN}, json=body,
            )
            self.assertEqual(spoof.status_code, 401)
            bad_origin = await self.client.post(
                "/api/v3/pwa-auth/telegram/claim",
                headers={"Origin": "https://evil.example.test"}, json=body,
            )
            self.assertEqual(bad_origin.status_code, 403)
            async with self.sessions() as db:
                service = DesktopAuthService(db, self.settings)
                await service.link_request_confirmation(
                    link_request_id=link_id, telegram_id=1001, platform="pwa",
                )
                await service.approve_link_request(
                    link_request_id=link_id, telegram_id=1001, platform="pwa",
                )
            claim = await self.client.post(
                "/api/v3/pwa-auth/telegram/claim",
                headers={"Origin": ORIGIN}, json=body,
            )
            self.assertEqual(claim.status_code, 200, claim.text)
            self.assertEqual(claim.json()["status"], "complete")
            self.assertIn(PWA_SESSION_COOKIE, claim.cookies)
            self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).json()["user_id"], 1)
            replay = await self.client.post(
                "/api/v3/pwa-auth/telegram/claim",
                headers={"Origin": ORIGIN}, json=body,
            )
            self.assertEqual(replay.status_code, 401)
            self.assertNotIn(PWA_SESSION_COOKIE, replay.cookies)
        finally:
            await stranger.aclose()

    async def test_telegram_denial_reports_cancellation_without_fake_expiry(self):
        started = await self.client.post(
            "/api/v3/pwa-auth/telegram/start",
            headers={"Origin": ORIGIN}, json={"language": "uz"},
        )
        self.assertEqual(started.status_code, 200, started.text)
        rid = started.json()["link_request_id"]
        async with self.sessions() as db:
            service = DesktopAuthService(db, self.settings)
            await service.link_request_confirmation(
                link_request_id=rid, telegram_id=1001, platform="pwa",
            )
            await service.cancel_link_request(
                link_request_id=rid, telegram_id=1001, platform="pwa",
            )
        denied = await self.client.post(
            "/api/v3/pwa-auth/telegram/claim",
            headers={"Origin": ORIGIN}, json={"link_request_id": rid},
        )
        self.assertEqual(denied.status_code, 401, denied.text)
        self.assertEqual(denied.json()["error"], "pwa_telegram_not_approved")
        script = (Path("app/static") / "iphone-pwa-login.js").read_text(encoding="utf-8")
        self.assertIn('error.message === "pwa_telegram_not_approved"', script)
        self.assertIn('"desktopAuth.cancelled"', script)

    async def test_telegram_pwa_and_android_bot_approvals_are_isolated(self):
        started = await self.client.post(
            "/api/v3/pwa-auth/telegram/start",
            headers={"Origin": ORIGIN}, json={"language": "ru"},
        )
        rid = started.json()["link_request_id"]
        async with self.sessions() as db:
            service = DesktopAuthService(db, self.settings)
            from app.services.desktop_auth_service import DesktopAuthError
            with self.assertRaises(DesktopAuthError):
                await service.link_request_confirmation(
                    link_request_id=rid, telegram_id=1001, platform="android",
                )
            with self.assertRaises(DesktopAuthError):
                await service.approve_link_request(
                    link_request_id=rid, telegram_id=1001, platform="android",
                )
            row = await db.get(DesktopLinkRequest, rid)
            self.assertEqual(row.status, "pending")
            self.assertEqual(row.platform, "pwa")

    async def test_telegram_approval_cannot_switch_canonical_account(self):
        started = await self.client.post(
            "/api/v3/pwa-auth/telegram/start",
            headers={"Origin": ORIGIN}, json={"language": "uz"},
        )
        rid = started.json()["link_request_id"]
        async with self.sessions() as db:
            row = await db.get(DesktopLinkRequest, rid)
            row.status = "approved"
            row.approved_user_id = 1
            row.approved_telegram_id = 2002  # Does not match canonical owner.
            await db.commit()
        attempt = await self.client.post(
            "/api/v3/pwa-auth/telegram/claim",
            headers={"Origin": ORIGIN}, json={"link_request_id": rid},
        )
        self.assertEqual(attempt.status_code, 403)
        self.assertNotIn(PWA_SESSION_COOKIE, attempt.cookies)

    async def test_pwa_callback_requires_same_browser_proof(self):
        state = await self.begin()
        other = AsyncClient(transport=self.client._transport, base_url=ORIGIN)
        try:
            missing_proof = await self.callback(state, client=other)
            self.assertNotIn(PWA_SESSION_COOKIE, missing_proof.cookies)
            self.assertIn("pwa_oauth_proof_invalid", missing_proof.text)
            denied_cancel = await other.get(
                "/api/v3/native-auth/oauth/callback/google",
                params={"state": state, "error": "access_denied"},
            )
            self.assertIn("pwa_oauth_proof_invalid", denied_cancel.text)
            async with self.sessions() as db:
                still_pending = (await db.execute(
                    select(DesktopLinkRequest).where(DesktopLinkRequest.platform == "pwa")
                )).scalar_one()
                self.assertEqual(still_pending.status, "pending")
            good = await self.callback(state)
            self.assertEqual(good.status_code, 303)
            self.assertEqual(good.headers.get("location"), "/iphone-pwa")
            self.assertIn(PWA_SESSION_COOKIE, good.cookies)
            self.assertIn("HttpOnly", good.headers.get("set-cookie", ""))
            assert any("Secure" in item for item in good.headers.get_list("set-cookie"))
            assert any("SameSite=lax" in item for item in good.headers.get_list("set-cookie"))
            replay = await self.callback(state)
            self.assertNotIn(PWA_SESSION_COOKIE, replay.cookies)
            self.assertIn("pwa_oauth_proof_invalid", replay.text)
        finally:
            await other.aclose()

    async def test_google_cancel_returns_to_same_browser_without_session(self):
        state = await self.begin()
        cancelled = await self.client.get(
            "/api/v3/native-auth/oauth/callback/google",
            params={"state": state, "error": "access_denied"},
        )
        self.assertEqual(cancelled.status_code, 303, cancelled.text)
        self.assertEqual(cancelled.headers["location"], "/iphone-pwa?auth=cancelled")
        self.assertNotIn(PWA_SESSION_COOKIE, cancelled.cookies)
        # HTTPX may normalize the expired Set-Cookie away from Response.cookies;
        # the response must still instruct the browser to delete its proof.
        self.assertTrue(any(
            PWA_OAUTH_COOKIE in value and "Max-Age=0" in value
            for value in cancelled.headers.get_list("set-cookie")
        ))
        async with self.sessions() as db:
            row = (await db.execute(
                select(DesktopLinkRequest).where(DesktopLinkRequest.platform == "pwa")
            )).scalar_one()
            self.assertEqual(row.status, "failed")
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 401)
        script = (Path("app/static") / "iphone-pwa-login.js").read_text(encoding="utf-8")
        self.assertIn('get("auth") === "cancelled"', script)
        self.assertIn('message("desktopAuth.cancelled", true)', script)

    async def test_apple_cancel_returns_to_same_browser_without_session(self):
        self.settings.APPLE_OAUTH_ENABLED = True
        self.settings.APPLE_SERVICE_ID = "apple.service.test"
        self.settings.APPLE_TEAM_ID = "TESTTEAM"
        self.settings.APPLE_KEY_ID = "TESTKEY"
        self.settings.APPLE_PRIVATE_KEY = "unused-by-mocked-exchange"
        started = await self.client.post(
            "/api/v3/pwa-auth/start", headers={"Origin": ORIGIN},
            json={"provider": "apple", "language": "ru"},
        )
        self.assertEqual(started.status_code, 200, started.text)
        state = parse_qs(urlparse(started.json()["authorize_url"]).query)["state"][0]
        cancelled = await self.client.post(
            "/api/v3/native-auth/oauth/callback/apple",
            data={"state": state, "error": "access_denied"},
        )
        self.assertEqual(cancelled.status_code, 303, cancelled.text)
        self.assertEqual(cancelled.headers["location"], "/iphone-pwa?auth=cancelled")
        self.assertNotIn(PWA_SESSION_COOKIE, cancelled.cookies)
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 401)

    def test_telegram_poll_recovers_after_transient_error_and_is_single_flight(self):
        script = (Path("app/static") / "iphone-pwa-login.js").read_text(encoding="utf-8")
        self.assertIn("telegramClaimInFlight", script)
        self.assertIn("if (!terminal)", script)
        self.assertIn("the next poll can still claim it.", script)
        self.assertIn("telegramClaimInFlight = false", script)
        self.assertIn("function pendingTelegramId()", script)
        self.assertIn("catch (_) { return null; }", script)
        self.assertNotIn("const linkId = sessionStorage.getItem(", script)

    def test_login_bfcache_rechecks_server_cookie_and_recovers_disabled_provider(self):
        """A restored Safari login page cannot keep a stale auth or disabled UI."""
        import subprocess

        script = r"""
const fs = require("fs");
const vm = require("vm");
const handlers = {};
const elements = {};
function el(id) {
  if (!elements[id]) elements[id] = {
    textContent: "", value: "", hidden: false, disabled: false,
    addEventListener() {}, setAttribute() {}, removeAttribute() {},
  };
  return elements[id];
}
const buttons = ["telegram", "google", "apple"].map(provider => ({
  dataset: {provider}, hidden: false, disabled: false,
  addEventListener() {},
}));
el("actions").querySelectorAll = () => buttons;
let signedIn = false;
let sessionReads = 0;
let providerReads = 0;
const redirects = [];
async function fakeFetch(path) {
  if (path === "/api/v3/pwa-auth/session") {
    sessionReads++;
    return signedIn
      ? {ok: true, json: async () => ({ok: true, user_id: 1, language: "uz", csrf: "test-csrf"})}
      : {ok: false, json: async () => ({ok: false, error: "pwa_session_required"})};
  }
  if (path === "/api/v3/pwa-auth/providers") {
    providerReads++;
    return {ok: true, json: async () => ({ok: true, providers: ["google", "apple"]})};
  }
  throw new Error("Unexpected request: " + path);
}
const document = {
  getElementById: el,
  documentElement: {lang: "uz"},
  visibilityState: "visible",
  addEventListener() {},
};
const window = {
  addEventListener(name, callback) {handlers[name] = callback;},
  setInterval: () => 1,
  clearInterval() {},
  HSKCharacters: null,
};
const location = {
  search: "", href: "https://example.test/iphone-pwa",
  replace(url) {redirects.push(url);}, assign() {},
};
const saved = new Map();
const sessionStorage = {
  getItem: key => saved.get(key) || null,
  setItem: (key, value) => saved.set(key, value),
  removeItem: key => saved.delete(key),
};
vm.runInNewContext(fs.readFileSync("app/static/iphone-pwa-login.js", "utf8"), {
  window, document, location, fetch: fakeFetch, sessionStorage,
  URL, URLSearchParams, console,
});
const settle = () => new Promise(resolve => setImmediate(resolve));
(async () => {
  await settle();
  // Simulate Safari retaining disabled controls after an external redirect.
  buttons[0].disabled = true;
  handlers.pageshow({persisted: false});
  await settle();
  const initialReads = sessionReads;
  handlers.pageshow({persisted: true});
  await settle();
  const telegramRecovered = !buttons[0].disabled;
  signedIn = true;
  handlers.pageshow({persisted: true});
  await settle();
  process.stdout.write(JSON.stringify({
    initialReads, sessionReads, providerReads, telegramRecovered,
    redirects, actionsHidden: elements.actions.hidden,
  }));
})().catch(error => {console.error(error); process.exit(1);});
"""
        result = json.loads(subprocess.check_output(["node", "-e", script], text=True))
        self.assertEqual(result["initialReads"], 1)
        self.assertEqual(result["sessionReads"], 3)
        self.assertGreaterEqual(result["providerReads"], 2)
        self.assertTrue(result["telegramRecovered"])
        self.assertEqual(result["redirects"], ["/iphone-pwa/course"])
        self.assertTrue(result["actionsHidden"])

    async def test_existing_telegram_owner_retained_and_logout_is_csrf_protected(self):
        state = await self.begin()
        response = await self.callback(state)
        self.assertIn(PWA_SESSION_COOKIE, response.cookies)
        status = await self.client.get("/api/v3/pwa-auth/session")
        self.assertEqual(status.status_code, 200, status.text)
        self.assertEqual(status.json()["user_id"], 1)
        self.assertTrue(status.json()["telegram_linked"])
        csrf = status.json()["csrf"]
        self.assertEqual(
            (await self.client.post("/api/v3/pwa-auth/logout",
                                    headers={"Origin": ORIGIN})).status_code, 403
        )
        self.assertEqual(
            (await self.client.post("/api/v3/pwa-auth/logout",
                                    headers={"Origin": "https://evil.test",
                                             "X-HSK-PWA-CSRF": csrf})).status_code, 403
        )
        self.assertEqual(
            (await self.client.post("/api/v3/pwa-auth/logout",
                                    headers={"Origin": ORIGIN,
                                             "X-HSK-PWA-CSRF": "wrong"})).status_code, 403
        )
        ok = await self.client.post(
            "/api/v3/pwa-auth/logout",
            headers={"Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf},
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 401)

    async def test_existing_pwa_settings_expose_localized_csrf_logout_for_account_switch(self):
        course = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        logout_action = course[
            course.index("logoutPwa:function()") : course.index("openSocial:function(")
        ]
        logout_row = course[
            course.index("function pwaLogoutSettingsRowHtml()") : course.index("function settingsSheetHtml()")
        ]
        self.assertIn('if(!PWA_COURSE_HOST)return "";', logout_row)
        self.assertIn('+pwaLogoutSettingsRowHtml()', course)
        self.assertIn('onclick="App.logoutPwa()"', logout_row)
        self.assertIn('fetch("/api/v3/pwa-auth/logout"', logout_action)
        self.assertIn('headers:{"X-HSK-PWA-CSRF":actor.csrf}', logout_action)
        self.assertIn('location.replace("/iphone-pwa?lang="+encodeURIComponent(LANG))', logout_action)
        for locale in ("uz", "ru", "tj"):
            messages = json.loads(
                Path(f"localization/ui/{locale}/common.json").read_text(encoding="utf-8")
            )["messages"]
            self.assertTrue(messages.get("action.logout"))

    async def test_provider_login_clears_unfinished_telegram_browser_proof(self):
        telegram_start = await self.client.post(
            "/api/v3/pwa-auth/telegram/start",
            headers={"Origin": ORIGIN}, json={"language": "uz"},
        )
        self.assertEqual(telegram_start.status_code, 200, telegram_start.text)
        request_id = telegram_start.json()["link_request_id"]
        state = await self.begin()
        signed_in = await self.callback(state)
        self.assertEqual(signed_in.status_code, 303, signed_in.text)
        self.assertTrue(any(
            "hskai-pwa-telegram" in value and "Max-Age=0" in value
            for value in signed_in.headers.get_list("set-cookie")
        ))
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 200)
        stale = await self.client.post(
            "/api/v3/pwa-auth/telegram/claim", headers={"Origin": ORIGIN},
            json={"link_request_id": request_id},
        )
        self.assertEqual(stale.status_code, 401)
        self.assertEqual(stale.json()["error"], "pwa_telegram_proof_invalid")
        script = (Path("app/static") / "iphone-pwa-login.js").read_text(encoding="utf-8")
        self.assertIn("sessionStorage.removeItem(telegramStorageKey)", script)
        self.assertIn("stopTelegramPolling()", script)

    async def test_telegram_login_clears_unfinished_provider_browser_proof(self):
        state = await self.begin()
        started = await self.client.post(
            "/api/v3/pwa-auth/telegram/start",
            headers={"Origin": ORIGIN}, json={"language": "ru"},
        )
        self.assertEqual(started.status_code, 200, started.text)
        request_id = started.json()["link_request_id"]
        async with self.sessions() as db:
            service = DesktopAuthService(db, self.settings)
            await service.link_request_confirmation(
                link_request_id=request_id, telegram_id=1001, platform="pwa",
            )
            await service.approve_link_request(
                link_request_id=request_id, telegram_id=1001, platform="pwa",
            )
        claim = await self.client.post(
            "/api/v3/pwa-auth/telegram/claim",
            headers={"Origin": ORIGIN}, json={"link_request_id": request_id},
        )
        self.assertEqual(claim.status_code, 200, claim.text)
        self.assertEqual(claim.json()["status"], "complete")
        self.assertTrue(any(
            PWA_OAUTH_COOKIE in value and "Max-Age=0" in value
            for value in claim.headers.get_list("set-cookie")
        ))
        stale = await self.callback(state)
        self.assertNotIn(PWA_SESSION_COOKIE, stale.cookies)
        self.assertIn("pwa_oauth_proof_invalid", stale.text)
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 200)

    async def test_reauthentication_revokes_only_previous_browser_session(self):
        first_state = await self.begin()
        first_login = await self.callback(first_state)
        old_cookie = first_login.cookies[PWA_SESSION_COOKIE]

        # A separate Safari/Home Screen container has an independently valid
        # PWA session even when it belongs to the same canonical account.
        other = AsyncClient(transport=self.client._transport, base_url=ORIGIN)
        old = AsyncClient(
            transport=self.client._transport, base_url=ORIGIN,
            cookies={PWA_SESSION_COOKIE: old_cookie},
        )
        try:
            independent_start = await other.post(
                "/api/v3/pwa-auth/start", headers={"Origin": ORIGIN},
                json={"provider": "google", "language": "ru"},
            )
            self.assertEqual(independent_start.status_code, 200, independent_start.text)
            other_state = parse_qs(urlparse(
                independent_start.json()["authorize_url"]
            ).query)["state"][0]
            other_login = await self.callback(other_state, client=other)
            self.assertEqual(other_login.status_code, 303, other_login.text)
            self.assertEqual((await other.get("/api/v3/pwa-auth/session")).status_code, 200)
            self.assertEqual((await old.get("/api/v3/pwa-auth/session")).status_code, 200)

            next_state = await self.begin()
            replaced = await self.callback(next_state)
            self.assertEqual(replaced.status_code, 303, replaced.text)
            self.assertNotEqual(replaced.cookies[PWA_SESSION_COOKIE], old_cookie)
            self.assertEqual((await old.get("/api/v3/pwa-auth/session")).status_code, 401)
            self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 200)
            self.assertEqual((await other.get("/api/v3/pwa-auth/session")).status_code, 200)
            async with self.sessions() as db:
                rows = (await db.execute(
                    select(DesktopSession, DesktopDevice)
                    .join(DesktopDevice, DesktopSession.device_id == DesktopDevice.id)
                    .where(DesktopDevice.platform == "pwa")
                )).all()
                self.assertEqual(len(rows), 3)
                self.assertEqual(sum(s.revoked_at is not None for s, _ in rows), 1)
        finally:
            await old.aclose()
            await other.aclose()

    async def test_telegram_approval_replaces_current_browser_session(self):
        first_state = await self.begin()
        first_login = await self.callback(first_state)
        old_cookie = first_login.cookies[PWA_SESSION_COOKIE]
        start = await self.client.post(
            "/api/v3/pwa-auth/telegram/start",
            headers={"Origin": ORIGIN}, json={"language": "uz"},
        )
        self.assertEqual(start.status_code, 200, start.text)
        request_id = start.json()["link_request_id"]
        async with self.sessions() as db:
            service = DesktopAuthService(db, self.settings)
            await service.link_request_confirmation(
                link_request_id=request_id, telegram_id=1001, platform="pwa",
            )
            await service.approve_link_request(
                link_request_id=request_id, telegram_id=1001, platform="pwa",
            )
        claim = await self.client.post(
            "/api/v3/pwa-auth/telegram/claim",
            headers={"Origin": ORIGIN}, json={"link_request_id": request_id},
        )
        self.assertEqual(claim.status_code, 200, claim.text)
        self.assertEqual(claim.json()["status"], "complete")
        self.assertNotEqual(claim.cookies[PWA_SESSION_COOKIE], old_cookie)
        old = AsyncClient(
            transport=self.client._transport, base_url=ORIGIN,
            cookies={PWA_SESSION_COOKIE: old_cookie},
        )
        try:
            self.assertEqual((await old.get("/api/v3/pwa-auth/session")).status_code, 401)
            self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 200)
        finally:
            await old.aclose()

    async def test_browser_cannot_exchange_pwa_oauth_for_native_bearer(self):
        async with self.sessions() as session:
            service = DesktopAuthService(session, self.settings)
            started = await service.start_link(
                platform="pwa", app_version="1.0.0",
                installation_key="p" * 48, flow="google", intent="signin",
            )
            row = await session.get(DesktopLinkRequest, started["link_request_id"])
            row.status = "approved"
            row.approved_user_id = 1
            await session.commit()
            # Even a valid leaked polling secret MUST NOT mint native tokens.
            with self.assertRaises(DesktopAuthError) as exc:
                await service.poll_link(
                    link_request_id=row.id, polling_secret=started["polling_secret"],
                )
            self.assertEqual(exc.exception.code, "desktop_link_invalid")
            rows = (await session.execute(select(DesktopSession))).scalars().all()
            self.assertEqual(rows, [])

    async def test_expiry_and_blocked_account_cannot_restore_session(self):
        state = await self.begin()
        await self.callback(state)
        async with self.sessions() as session:
            device = (await session.execute(
                select(DesktopDevice).where(DesktopDevice.platform == "pwa")
            )).scalar_one()
            login = (await session.execute(
                select(DesktopSession).where(DesktopSession.device_id == device.id)
            )).scalar_one()
            login.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            await session.commit()
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 401)

        new_state = await self.begin()
        await self.callback(new_state)
        async with self.sessions() as session:
            owner = await session.get(User, 1)
            owner.status = "blocked"
            await session.commit()
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 401)

    async def test_identity_unlink_revokes_existing_pwa_sessions(self):
        state = await self.begin()
        await self.callback(state)
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 200)
        async with self.sessions() as db:
            identity_ids = (await db.execute(
                select(UserIdentity.id)
            )).scalars().all()
            self.assertEqual(len(identity_ids), 1)
            await IdentityLinkService(db, self.settings).unlink(identity_ids[0], user_id=1)
            await db.commit()
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 401)

    async def test_new_provider_identity_stays_browser_only_and_has_canonical_user(self):
        original_state = await self.begin()
        original_login = await self.callback(original_state)
        self.assertEqual(original_login.status_code, 303, original_login.text)
        original_cookie = original_login.cookies[PWA_SESSION_COOKIE]
        state = await self.begin()
        new_identity = VerifiedIdentity(
            provider="google", subject="brand-new-provider-subject",
            email="new@example.test", email_verified=True,
            display_name="New student", audience="222-desktop.apps.googleusercontent.com",
        )
        from app.services import google_auth
        with patch.object(google_auth, "exchange_code", return_value="fresh-token"), patch.object(
            google_auth, "verify_desktop_id_token", return_value=new_identity,
        ):
            done = await self.client.get(
                "/api/v3/native-auth/oauth/callback/google",
                params={"state": state, "code": "new-provider-code"},
            )
        self.assertIn(PWA_SESSION_COOKIE, done.cookies)
        me = await self.client.get("/api/v3/pwa-auth/session")
        self.assertEqual(me.status_code, 200)
        self.assertNotEqual(me.json()["user_id"], 1)
        self.assertFalse(me.json()["telegram_linked"])
        async with self.sessions() as db:
            created = await db.get(User, me.json()["user_id"])
            self.assertIsNone(created.telegram_id)
        prior = AsyncClient(
            transport=self.client._transport, base_url=ORIGIN,
            cookies={PWA_SESSION_COOKIE: original_cookie},
        )
        try:
            # A different Google subject must not leave the old learner's
            # browser cookie usable or attribute their data to the new user.
            self.assertEqual((await prior.get("/api/v3/pwa-auth/session")).status_code, 401)
            self.assertNotEqual(me.json()["user_id"], 1)
        finally:
            await prior.aclose()

    async def test_apple_cross_site_post_rotates_session_without_lax_cookie(self):
        from app.services import apple_auth
        state = await self.begin()
        first_login = await self.callback(state)
        original_cookie = first_login.cookies[PWA_SESSION_COOKIE]
        async with self.sessions() as db:
            old_session = (await db.execute(
                select(DesktopSession).where(
                    DesktopSession.refresh_token_hash
                    == DesktopAuthService(db, self.settings)._hash(
                        "pwa-cookie", original_cookie
                    )
                )
            )).scalar_one()
            prior_session_id = old_session.id

        self.settings.APPLE_OAUTH_ENABLED = True
        self.settings.APPLE_SERVICE_ID = "apple.service.test"
        self.settings.APPLE_TEAM_ID = "TESTTEAM"
        self.settings.APPLE_KEY_ID = "TESTKEY"
        self.settings.APPLE_PRIVATE_KEY = "unused-by-mocked-exchange"
        started = await self.client.post(
            "/api/v3/pwa-auth/start", headers={"Origin": ORIGIN},
            json={"provider": "apple", "language": "ru"},
        )
        self.assertEqual(started.status_code, 200, started.text)
        apple_state = parse_qs(urlparse(started.json()["authorize_url"]).query)["state"][0]
        async with self.sessions() as db:
            pending = (await db.execute(
                select(DesktopLinkRequest).where(
                    DesktopLinkRequest.platform == "pwa",
                    DesktopLinkRequest.flow == "apple",
                )
            )).scalar_one()
            self.assertEqual(pending.bind_session_id, prior_session_id)

        # A cross-site Apple form POST sends the OAuth SameSite=None cookie,
        # but not the previous SameSite=Lax browser session cookie.
        callback_browser = AsyncClient(
            transport=ASGITransport(app=self.client._transport.app), base_url=ORIGIN,
            cookies={PWA_OAUTH_COOKIE: started.cookies[PWA_OAUTH_COOKIE]},
        )
        try:
            verified = VerifiedIdentity(
                provider="apple", subject="apple-switch-sub", email=None,
                email_verified=False, display_name=None, audience="apple.service.test",
            )
            with patch.object(apple_auth, "exchange_code", return_value="apple-id-token"), patch.object(
                apple_auth, "verify_id_token_for_service", return_value=verified,
            ), patch.object(apple_auth, "merge_first_authorization_name", return_value=verified):
                done = await callback_browser.post(
                    "/api/v3/native-auth/oauth/callback/apple",
                    data={"state": apple_state, "code": "apple-code"},
                )
            self.assertEqual(done.status_code, 303, done.text)
            self.assertIn(PWA_SESSION_COOKIE, done.cookies)
            new_actor = await callback_browser.get("/api/v3/pwa-auth/session")
            self.assertEqual(new_actor.status_code, 200, new_actor.text)
            self.assertNotEqual(new_actor.json()["user_id"], 1)
            self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 401)
            async with self.sessions() as db:
                old = await db.get(DesktopSession, prior_session_id)
                self.assertIsNotNone(old.revoked_at)
        finally:
            await callback_browser.aclose()

    async def test_apple_form_post_requires_browser_proof_and_separate_cookie(self):
        from app.services import apple_auth
        self.settings.APPLE_OAUTH_ENABLED = True
        self.settings.APPLE_SERVICE_ID = "apple.service.test"
        self.settings.APPLE_TEAM_ID = "TESTTEAM"
        self.settings.APPLE_KEY_ID = "TESTKEY"
        self.settings.APPLE_PRIVATE_KEY = "unused-by-mocked-exchange"

        response = await self.client.post(
            "/api/v3/pwa-auth/start", headers={"Origin": ORIGIN},
            json={"provider": "apple", "language": "uz"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(any("SameSite=none" in v for v in response.headers.get_list("set-cookie")))
        state = parse_qs(urlparse(response.json()["authorize_url"]).query)["state"][0]
        other = AsyncClient(transport=ASGITransport(app=self.client._transport.app), base_url=ORIGIN)
        try:
            denied = await other.post(
                "/api/v3/native-auth/oauth/callback/apple",
                data={"state": state, "code": "apple-code"},
            )
            self.assertIn("pwa_oauth_proof_invalid", denied.text)
            self.assertNotIn(PWA_SESSION_COOKIE, denied.cookies)

            verified = VerifiedIdentity(
                provider="apple", subject="apple-linked-sub", email=None,
                email_verified=False, display_name=None, audience="apple.service.test",
            )
            with patch.object(apple_auth, "exchange_code", return_value="apple-id-token"), patch.object(
                apple_auth, "verify_id_token_for_service", return_value=verified,
            ), patch.object(apple_auth, "merge_first_authorization_name", return_value=verified):
                done = await self.client.post(
                    "/api/v3/native-auth/oauth/callback/apple",
                    data={"state": state, "code": "apple-code"},
                )
            self.assertEqual(done.status_code, 303)
            self.assertEqual(done.headers.get("location"), "/iphone-pwa")
            self.assertIn(PWA_SESSION_COOKIE, done.cookies)
            status = await self.client.get("/api/v3/pwa-auth/session")
            self.assertEqual(status.status_code, 200)
        finally:
            await other.aclose()

    async def test_oversized_login_rejected_without_reserving_oauth(self):
        resp = await self.client.post(
            "/api/v3/pwa-auth/start",
            headers={"Origin": ORIGIN, "Content-Type": "application/json"},
            content=b"x" * 2048,
        )
        self.assertEqual(resp.status_code, 413)
        async with self.sessions() as db:
            self.assertEqual((await db.execute(
                select(DesktopLinkRequest).where(DesktopLinkRequest.platform == "pwa")
            )).scalars().all(), [])

    async def test_learner_push_is_device_bound_encrypted_csrf_protected_and_reversible(self):
        self.settings.PWA_PUSH_ENABLED = True
        self.settings.PWA_PUSH_SEND_ENABLED = False
        self.settings.PWA_PUSH_STORAGE_KEY = Fernet.generate_key().decode("ascii")
        vapid_private = ec.generate_private_key(ec.SECP256R1())
        private_bytes = vapid_private.private_numbers().private_value.to_bytes(32, "big")
        public_bytes = vapid_private.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        encode = lambda value: base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")
        self.settings.PWA_PUSH_VAPID_PRIVATE_KEY = encode(private_bytes)
        self.settings.PWA_PUSH_VAPID_PUBLIC_KEY = encode(public_bytes)
        self.settings.PWA_PUSH_VAPID_SUBJECT = "mailto:security@example.test"

        self.assertEqual((await self.client.get("/api/v3/pwa/push/status")).status_code, 401)
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        status = await self.client.get("/api/v3/pwa/push/status")
        self.assertEqual(status.status_code, 200, status.text)
        self.assertTrue(status.json()["enabled"])
        self.assertFalse(status.json()["subscribed"])

        subscription_key = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint,
        )
        subscription = {
            "endpoint": "https://web.push.apple.com/example/opaque-endpoint-token",
            "keys": {"p256dh": encode(subscription_key), "auth": encode(b"a" * 16)},
        }
        path = "/api/v3/pwa/push/subscribe"
        self.assertEqual((await self.client.post(path, headers={"Origin": ORIGIN}, json=subscription)).status_code, 403)
        self.assertEqual((await self.client.post(path, headers={
            "Origin": "https://evil.test", "X-HSK-PWA-CSRF": csrf,
        }, json=subscription)).status_code, 403)
        self.assertEqual((await self.client.post(path, headers={
            "Origin": ORIGIN, "X-HSK-PWA-CSRF": "forged",
        }, json=subscription)).status_code, 403)
        self.assertEqual((await self.client.post(path, headers={
            "Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
        }, json={**subscription, "user_id": 999})).status_code, 422)

        oversized = await self.client.post(path, headers={
            "Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
            "Content-Type": "application/json",
        }, content=b"{" + b" " * 5000 + b"}")
        self.assertEqual(oversized.status_code, 413, oversized.text)
        for endpoint in (
            "https://fcm.googleapis.com/fcm/send/device-token",
            "https://web.push.apple.com.evil.test/device-token",
            "http://web.push.apple.com/device-token",
        ):
            rejected = await self.client.post(path, headers={
                "Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
            }, json={**subscription, "endpoint": endpoint})
            self.assertEqual(rejected.status_code, 422, endpoint)
        accepted = await self.client.post(path, headers={
            "Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
        }, json=subscription)
        self.assertEqual(accepted.status_code, 200, accepted.text)
        status = await self.client.get("/api/v3/pwa/push/status")
        self.assertTrue(status.json()["subscribed"])
        subscription_id = status.json()["subscription_id"]
        async with self.sessions() as db:
            stored = await db.get(LearnerPwaPushSubscription, subscription_id)
            self.assertIsNotNone(stored)
            self.assertNotIn("opaque-endpoint-token", stored.encrypted_payload)
            decoded = Fernet(self.settings.PWA_PUSH_STORAGE_KEY.encode("ascii")).decrypt(
                stored.encrypted_payload.encode("ascii")
            )
            self.assertIn(b"opaque-endpoint-token", decoded)
            self.assertEqual(stored.device_id, (await db.scalar(
                select(DesktopSession.device_id).where(DesktopSession.revoked_at.is_(None))
            )))
            payment = Payment(
                id=901, user_id=1, user_telegram_id=1001, plan_type="1_month",
                amount=89, currency="TJS", payment_status="rejected", reviewed_at=datetime.now(timezone.utc),
            )
            db.add(payment)
            await db.commit()
            with patch("app.services.payment_notify_service.settings", SimpleNamespace(
                PWA_AUTH_ENABLED=True, PWA_PUSH_ENABLED=True,
            )), patch("app.services.payment_notify_service.AndroidPaymentPushService.notify",
                     new_callable=AsyncMock):
                await PaymentNotifyService(db)._android_push(payment, "rejected", user=await db.get(User, 1))
            payment_events = (await db.scalars(select(LearnerPwaPushOutbox).where(
                LearnerPwaPushOutbox.source == "payment",
                LearnerPwaPushOutbox.source_id == payment.id,
            ))).all()
            self.assertEqual(len(payment_events), 1)
            self.assertEqual(payment_events[0].user_id, 1)
            current_user = await db.get(User, 1)
            account_service = NotificationDeliveryService(db, SimpleNamespace(
                ANDROID_PUSH_NOTICES_ENABLED=False,
                PWA_AUTH_ENABLED=True, PWA_PUSH_ENABLED=True,
            ))
            bot = SimpleNamespace(send_message=AsyncMock())
            with patch.object(BotBlockStatusService, "is_bot_blocked", return_value=False), \
                 patch.object(BotBlockStatusService, "handle_send_success", new_callable=AsyncMock):
                outcome = await account_service.deliver(
                    bot, current_user, key="subscription_update", lang="uz",
                    telegram=TelegramNotice(text="Subscription status changed"),
                    reason="qa_pwa_push", title="Subscription update", body="Renewal details",
                    action="subscription",
                )
            self.assertEqual(outcome, "telegram")
            account_events = (await db.scalars(select(LearnerPwaPushOutbox).where(
                LearnerPwaPushOutbox.source == "account",
            ))).all()
            self.assertEqual(len(account_events), 1)
            # Browser-only provider accounts have no Telegram chat ID. Their
            # existing account notice still persists for the PWA without
            # inventing a Telegram recipient or rejecting the PWA delivery.
            with patch("app.services.notification_delivery_service.actual_telegram_id", return_value=None):
                browser_only_outcome = await account_service.deliver(
                    bot, current_user, key="subscription_update", lang="uz",
                    telegram=TelegramNotice(text="Browser-only subscription update"),
                    reason="qa_browser_only_pwa_push", title="Browser-only notice",
                    body="Available in the signed-in PWA", action="subscription",
                )
            self.assertEqual(browser_only_outcome, "skipped")
            account_events = (await db.scalars(select(LearnerPwaPushOutbox).where(
                LearnerPwaPushOutbox.source == "account",
            ))).all()
            self.assertEqual(len(account_events), 2)

        account_feed = await self.client.get("/api/v3/pwa/account-notices")
        self.assertEqual(account_feed.status_code, 200, account_feed.text)
        self.assertTrue(any(
            item["title"] == "Browser-only notice"
            for item in account_feed.json()["notices"]
        ))

        revoked = await self.client.post("/api/v3/pwa/push/revoke", headers={
            "Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
        }, json={"subscription_id": subscription_id})
        self.assertEqual(revoked.status_code, 200, revoked.text)
        self.assertFalse((await self.client.get("/api/v3/pwa/push/status")).json()["subscribed"])
        async with self.sessions() as db:
            stored = await db.get(LearnerPwaPushSubscription, subscription_id)
            self.assertIsNotNone(stored.revoked_at)
            events = (await db.scalars(select(LearnerPwaPushOutbox))).all()
            self.assertCountEqual([event.source for event in events], ["payment", "account", "account"])
            self.assertTrue(all(event.state == "cancelled" for event in events))

        # A subsequent logout revokes an active server subscription and its queue.
        reenabled = await self.client.post(path, headers={
            "Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
        }, json=subscription)
        self.assertEqual(reenabled.status_code, 200, reenabled.text)
        session_status = await self.client.get("/api/v3/pwa-auth/session")
        logged_out = await self.client.post("/api/v3/pwa-auth/logout", headers={
            "Origin": ORIGIN, "X-HSK-PWA-CSRF": session_status.json()["csrf"],
        })
        self.assertEqual(logged_out.status_code, 200, logged_out.text)
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 401)
        async with self.sessions() as db:
            stored = await db.get(LearnerPwaPushSubscription, subscription_id)
            self.assertIsNotNone(stored.revoked_at)

    async def test_payment_push_names_only_the_decision(self):
        from app.services.notification_i18n import notification_message
        self.settings.PWA_PUSH_ENABLED = True
        self.settings.PWA_PUSH_SEND_ENABLED = True
        self.settings.PWA_PUSH_STORAGE_KEY = Fernet.generate_key().decode("ascii")
        vapid_private = ec.generate_private_key(ec.SECP256R1())
        private_bytes = vapid_private.private_numbers().private_value.to_bytes(32, "big")
        public_bytes = vapid_private.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        encode = lambda value: base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")
        self.settings.PWA_PUSH_VAPID_PRIVATE_KEY = encode(private_bytes)
        self.settings.PWA_PUSH_VAPID_PUBLIC_KEY = encode(public_bytes)
        self.settings.PWA_PUSH_VAPID_SUBJECT = "mailto:security@example.test"
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        subscription_key = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint,
        )
        response = await self.client.post("/api/v3/pwa/push/subscribe", headers={
            "Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
        }, json={
            "endpoint": "https://web.push.apple.com/example/opaque-delivery-token",
            "keys": {"p256dh": encode(subscription_key), "auth": encode(b"b" * 16)},
        })
        self.assertEqual(response.status_code, 200, response.text)
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add(Payment(
                id=4401, user_id=1, user_telegram_id=1001, plan_type="1_month",
                amount=149, currency="somoni", payment_status="rejected",
                submitted_at=now, reviewed_at=now, admin_comment="Summa noto'g'ri",
            ))
            await db.flush()
            self.assertEqual(await enqueue_event(db, user_id=1, source="payment",
                source_id=4401, language="uz", now=now), 1)
            outbox_id = await db.scalar(select(LearnerPwaPushOutbox.id))
            await db.commit()
        delivered = []
        async def accepted_sender(payload, public_payload, private_key, subject, source):
            delivered.append(json.loads(public_payload))
            return 201
        result = await dispatch_batch(self.sessions, settings_obj=self.settings, sender=accepted_sender, now=now, limit=1)
        self.assertEqual(result["accepted"], 1)
        self.assertIn(delivered[0]["title"], {
            notification_message("pwa.push.paymentRejectedTitle", lang, "")
            for lang in ("uz", "ru", "tj")
        })
        self.assertEqual(set(delivered[0]), {"title", "body", "lang", "url", "tag"})
        # The opaque UUID tag may coincidentally contain the amount's digits.
        # Verify its origin separately from the human-readable notification.
        self.assertEqual(delivered[0]["tag"], "hsk-" + outbox_id.replace("-", "")[:24])
        visible = {key: value for key, value in delivered[0].items() if key != "tag"}
        self.assertNotIn("149", json.dumps(visible, ensure_ascii=False))
        self.assertNotIn("Summa", json.dumps(delivered[0], ensure_ascii=False))

    async def test_push_outbox_deduplicates_and_sends_event_copy_with_bounded_cleanup(self):
        self.settings.PWA_PUSH_ENABLED = True
        self.settings.PWA_PUSH_SEND_ENABLED = True
        self.settings.PWA_PUSH_STORAGE_KEY = Fernet.generate_key().decode("ascii")
        vapid_private = ec.generate_private_key(ec.SECP256R1())
        private_bytes = vapid_private.private_numbers().private_value.to_bytes(32, "big")
        public_bytes = vapid_private.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        encode = lambda value: base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")
        self.settings.PWA_PUSH_VAPID_PRIVATE_KEY = encode(private_bytes)
        self.settings.PWA_PUSH_VAPID_PUBLIC_KEY = encode(public_bytes)
        self.settings.PWA_PUSH_VAPID_SUBJECT = "mailto:security@example.test"
        state = await self.begin()
        await self.callback(state)
        csrf = (await self.client.get("/api/v3/pwa-auth/session")).json()["csrf"]
        subscription_key = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint,
        )
        subscription = {
            "endpoint": "https://web.push.apple.com/example/opaque-delivery-token",
            "keys": {"p256dh": encode(subscription_key), "auth": encode(b"b" * 16)},
        }
        response = await self.client.post("/api/v3/pwa/push/subscribe", headers={
            "Origin": ORIGIN, "X-HSK-PWA-CSRF": csrf,
        }, json=subscription)
        self.assertEqual(response.status_code, 200, response.text)

        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            notices = [CourseUserNotification(
                user_id=1, telegram_id=1001, key="daily_goal", source="pwa_push_test",
                language="uz", title="⏳ Bugungi maqsad", body="⏳ Bugungi maqsad\nDarsni davom ettiring 🎯",
                action="course", created_at=now,
            ) for _ in range(2)]
            db.add_all(notices)
            await db.flush()
            self.assertEqual(await enqueue_event(db, user_id=1, source="course",
                source_id=notices[0].id, language="uz", now=now), 1)
            self.assertEqual(await enqueue_event(db, user_id=1, source="course",
                source_id=notices[0].id, language="uz", now=now), 0)
            self.assertEqual(await enqueue_event(db, user_id=1, source="course",
                source_id=notices[1].id, language="uz", now=now), 1)
            await db.commit()

        delivered = []
        async def accepted_sender(payload, public_payload, private_key, subject, source):
            delivered.append((payload, json.loads(public_payload), source))
            return 201
        first = await dispatch_batch(self.sessions, settings_obj=self.settings, sender=accepted_sender, now=now, limit=1)
        self.assertEqual(first["accepted"], 1)
        self.assertEqual(delivered[0][0]["endpoint"], subscription["endpoint"])
        self.assertEqual(delivered[0][2], "course")
        self.assertEqual(delivered[0][1]["title"], "⏳ Bugungi maqsad")
        self.assertEqual(delivered[0][1]["body"], "Darsni davom ettiring 🎯")
        self.assertEqual(delivered[0][1]["lang"], "uz")
        self.assertEqual(delivered[0][1]["url"], "/iphone-pwa/course?notice=1")

        async def gone_sender(*_):
            return 410
        second = await dispatch_batch(self.sessions, settings_obj=self.settings, sender=gone_sender, now=now, limit=1)
        self.assertEqual(second["dead"], 1)
        async with self.sessions() as db:
            rows = (await db.scalars(select(LearnerPwaPushOutbox).order_by(LearnerPwaPushOutbox.created_at))).all()
            self.assertCountEqual([row.state for row in rows], ["accepted", "dead"])
            subscription_row = (await db.scalars(select(LearnerPwaPushSubscription))).one()
            self.assertIsNotNone(subscription_row.revoked_at)

    async def test_all_push_sources_use_current_account_language_and_retry_keeps_tag(self):
        from app.services.learner_pwa_push_copy import account_push_copy, course_push_copy, payment_push_copy
        await self.callback(await self.begin())
        now = datetime.now(timezone.utc)
        fernet = Fernet(Fernet.generate_key())
        endpoint = {"endpoint": "https://web.push.apple.com/test/synthetic", "keys": {}}
        async with self.sessions() as db:
            device_id = await db.scalar(select(DesktopSession.device_id).where(DesktopSession.revoked_at.is_(None)))
            db.add(LearnerPwaPushSubscription(
                id=str(uuid4()), device_id=device_id, endpoint_hash="a" * 64,
                encrypted_payload=fernet.encrypt(json.dumps(endpoint).encode("ascii")).decode("ascii"),
                created_at=now, updated_at=now,
            ))
            await db.commit()
        delivered = []
        async def sender(_, payload, *args):
            delivered.append(json.loads(payload))
            return 503 if len(delivered) == 1 else 201
        with patch("app.services.learner_pwa_push.sender_config",
                   return_value=("test-private-key", "mailto:test@example.test", fernet)):
            for language in ("uz", "ru", "tj"):
                async with self.sessions() as db:
                    actor = await db.get(User, 1)
                    actor.language = language
                    course = CourseUserNotification(
                        user_id=1, telegram_id=1001, key="daily_goal", source="motivation_reminder",
                        language="uz", title="Old title", body="Old text",
                        params={"template_service": "daily_goal", "minutes": 15}, action="course", created_at=now,
                    )
                    account = AccountNoticeDelivery(user_id=1, key="subscription_expiring", language="uz",
                        title="Old title", body="Old text", status="telegram_sent", action="subscription", created_at=now)
                    payment = Payment(user_id=1, user_telegram_id=1001, plan_type="1_month", amount=149,
                        currency="TJS", payment_status="approved", reviewed_at=now)
                    db.add_all([course, account, payment])
                    await db.flush()
                    expected = [await course_push_copy(db, course, language),
                                account_push_copy(account, language), payment_push_copy(payment, language)]
                    for source, row in zip(("course", "account", "payment"), (course, account, payment)):
                        await enqueue_event(db, user_id=1, source=source, source_id=row.id, language="uz", now=now)
                    await db.commit()
                start = len(delivered)
                await dispatch_batch(self.sessions, settings_obj=self.settings, sender=sender, now=now, limit=3)
                self.assertCountEqual([(item["title"], item["body"]) for item in delivered[start:]], expected)
                self.assertTrue(all(item["lang"] == language for item in delivered[start:]))
                self.assertTrue(all("HSK AI" not in item["title"]+item["body"] for item in delivered[start:]))
            # One retry remains. Change preference after enqueue and before retry:
            # it gets fresh language and text, with the same dedupe/click identity.
            async with self.sessions() as db:
                actor = await db.get(User, 1)
                actor.language = "ru"
                await db.commit()
            result = await dispatch_batch(self.sessions, settings_obj=self.settings, sender=sender,
                                          now=now+timedelta(minutes=3), limit=1)
            self.assertEqual(result["accepted"], 1)
            self.assertEqual(delivered[-1]["tag"], delivered[0]["tag"])
            self.assertEqual(delivered[-1]["lang"], "ru")
            self.assertEqual(delivered[-1]["url"], delivered[0]["url"])
            self.assertNotEqual(delivered[-1]["title"], delivered[0]["title"])

    async def test_accepted_telegram_smart_reminder_is_not_mirrored_to_pwa(self):
        from app.services.learner_pwa_push import _smart_study_event_allowed

        now = datetime.now(timezone.utc)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        job_id = str(uuid4())
        async with self.sessions() as db:
            db.add(SmartReminderPreference(
                user_id=1, master_enabled=True, revision=3, grant_epoch=2,
                migration_version=1, time_mode="auto", channel_mode="auto",
            ))
            consent = SmartReminderConsent(
                user_id=1, channel="telegram", source_key="intent:telegram",
                device_id=None, state="on", source="user_intent", revision=3,
                evidence_version=1, action_at=now, observed_at=now,
            )
            job = SmartReminderJob(
                id=job_id, user_id=1, category="study", local_day=date.today(),
                timezone_name="Etc/UTC", day_start_utc=start,
                day_end_utc=start+timedelta(days=1), scheduled_at=start+timedelta(hours=8),
                expires_at=start+timedelta(hours=20), state="provider_accepted",
                preference_revision=3, grant_epoch=2, policy_version="test",
                selected_channel="telegram", course_key="hsk1", lesson_order=1,
                created_at=now, updated_at=now,
            )
            notice = CourseUserNotification(
                user_id=1, telegram_id=1001, key="smart_study", source="smart_telegram",
                language="uz", title="Darsni davom ettiring", body="Private lesson content",
                action="course", level="hsk1", lesson_order=1, dedupe_key="job:"+job_id,
                created_at=now,
            )
            db.add_all([consent, job, notice])
            await db.flush()
            db.add(SmartReminderAttempt(
                id=str(uuid4()), job_id=job_id, attempt_key="a"*64, channel="telegram",
                device_id=None, grant_epoch=2, state="provider_accepted",
                prepared_at=now-timedelta(minutes=1), started_at=now-timedelta(seconds=30),
                resolved_at=now, expires_at=now+timedelta(hours=1), reason_code="accepted",
            ))
            await db.flush()
            self.assertFalse(await _smart_study_event_allowed(db, notice))

            # Turning the original channel consent off suppresses a queued push.
            consent.state = "off"
            consent.revision = 4
            await db.flush()
            self.assertFalse(await _smart_study_event_allowed(db, notice))

            # Re-enabling after this job was planned never revives its old push.
            consent.state = "on"
            await db.flush()
            self.assertFalse(await _smart_study_event_allowed(db, notice))

            consent.revision = 3
            job.state = "unknown"
            await db.flush()
            self.assertFalse(await _smart_study_event_allowed(db, notice))

    async def test_android_smart_reminder_is_not_mirrored_to_pwa(self):
        from app.services.learner_pwa_push import _smart_study_event_allowed

        now = datetime.now(timezone.utc)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        job_id, device_id = str(uuid4()), str(uuid4())
        async with self.sessions() as db:
            device = DesktopDevice(
                id=device_id, user_id=1, telegram_id=1001,
                installation_key_hash="d"*64, platform="android", app_version="2.0.0",
            )
            db.add(device)
            await db.flush()
            preference = SmartReminderPreference(
                user_id=1, master_enabled=True, revision=3, grant_epoch=2,
                migration_version=1, time_mode="auto", channel_mode="auto",
            )
            consent = SmartReminderConsent(
                user_id=1, channel="android", source_key="intent:android:"+device_id,
                device_id=device_id, state="on", source="user_intent", revision=3,
                evidence_version=1, action_at=now, observed_at=now,
            )
            job = SmartReminderJob(
                id=job_id, user_id=1, category="study", local_day=date.today(),
                timezone_name="Etc/UTC", day_start_utc=start,
                day_end_utc=start+timedelta(days=1), scheduled_at=start+timedelta(hours=8),
                expires_at=start+timedelta(hours=20), state="unknown",
                preference_revision=3, grant_epoch=2, policy_version="test",
                selected_channel="android", selected_device_id=device_id,
                course_key="hsk1", lesson_order=1, created_at=now, updated_at=now,
            )
            notice = CourseUserNotification(
                user_id=1, telegram_id=1001, key="smart_study", source="smart_android",
                language="uz", title="Darsni davom ettiring", body="Darsni davom ettiring",
                action="course", level="hsk1", lesson_order=1, dedupe_key="job:"+job_id,
                created_at=now,
            )
            db.add_all([preference, consent, job, notice])
            await db.flush()
            db.add(SmartReminderAttempt(
                id=str(uuid4()), job_id=job_id, attempt_key="c"*64, channel="android",
                device_id=device_id, grant_epoch=2, state="client_posted_unverified",
                prepared_at=now-timedelta(minutes=1), started_at=now-timedelta(seconds=30),
                resolved_at=now, expires_at=now+timedelta(hours=1), reason_code="client_posted_unverified",
            ))
            await db.flush()
            self.assertFalse(await _smart_study_event_allowed(db, notice))
            consent.state = "off"
            consent.revision = 4
            await db.flush()
            self.assertFalse(await _smart_study_event_allowed(db, notice))

    async def test_push_endpoints_fail_closed_when_sender_or_push_is_disabled(self):
        state = await self.begin()
        await self.callback(state)
        status = await self.client.get("/api/v3/pwa/push/status")
        self.assertEqual(status.status_code, 200)
        self.assertFalse(status.json()["enabled"])
        self.assertIsNone(status.json()["public_key"])
        worker = await self.client.get("/iphone-pwa/sw.js")
        self.assertEqual(worker.status_code, 200)
        self.assertEqual(worker.headers.get("service-worker-allowed"), "/iphone-pwa/")
        self.assertIn('addEventListener("push"', worker.text)
        self.assertIn('addEventListener("notificationclick"', worker.text)
        # The worker caches only same-origin, version-pinned static assets.
        # HTML documents, API calls and the worker's own subtree stay network.
        self.assertIn("if (!isVersionedAsset(url)) return;", worker.text)
        self.assertIn('url.searchParams.has("v")', worker.text)
        self.assertIn('url.pathname.indexOf("/api/") !== 0', worker.text)
        self.assertIn('url.pathname.indexOf("/iphone-pwa") !== 0', worker.text)
        self.assertIn("url.origin === self.location.origin", worker.text)
        self.assertNotRegex(worker.text, r"\.html|text/html")
        # Navigations consume the server's preload, never a cached document.
        self.assertIn('request.mode === "navigate"', worker.text)
        self.assertIn("event.preloadResponse", worker.text)
        self.assertIn("return response || fetch(request);", worker.text)

    async def test_native_and_telegram_routes_never_accept_pwa_cookie_as_auth(self):
        state = await self.begin()
        await self.callback(state)
        # Legacy native identity listing is bearer/verified initData only.
        response = await self.client.get("/api/v3/native-auth/identities")
        self.assertEqual(response.status_code, 401)
        self.assertEqual((await self.client.get("/api/v3/pwa-auth/session")).status_code, 200)


if __name__ == "__main__":
    unittest.main()
