"""Native inbox uses existing owned rows without acknowledging their delivery."""
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.android_features import create_android_features_router
from app.db.base import Base
from app.db.models.account_notice_delivery import AccountNoticeDelivery
from app.db.models.course_user_notification import CourseUserNotification
from app.db.models.payment import Payment
from app.db.models.user import User
from app.services.desktop_auth_service import DesktopAuthService
from tests.test_android_features_api import _settings, _user


class AndroidInboxTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as db:
            # Native-only accounts must not share all rows with NULL Telegram ids.
            db.add_all([_user(1, None, "Native"), _user(2, 2002, "Telegram")])
            await db.commit()
        app = FastAPI()
        app.include_router(create_android_features_router(session_factory=self.sessions, settings_obj=_settings()))
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://android.test")

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.engine.dispose()

    async def read(self, channel="direct", owner=1):
        async with self.sessions() as db:
            user = await db.get(User, owner)
        with patch.object(DesktopAuthService, "authenticate", AsyncMock(return_value=SimpleNamespace(user=user))):
            return await self.client.get("/api/v3/android/notifications", params={"channel": channel},
                                         headers={"Authorization": "Bearer owned-test"})

    async def seed(self):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            for uid, tid in ((1, None), (2, 2002)):
                db.add(CourseUserNotification(user_id=uid, telegram_id=tid, key="daily_goal",
                    language="uz", title=f"course-{uid}", body="Lesson", action="course"))
                db.add(AccountNoticeDelivery(user_id=uid, telegram_id=tid, key="daily_limit_renewed",
                    language="uz", title=f"account-{uid}", body="Neutral notice", action="course",
                    status="android_pending", android_targets=1))
                db.add(AccountNoticeDelivery(user_id=uid, telegram_id=tid, key="discount_offer",
                    language="uz", title=f"offer-{uid}", body="Private offer", action="subscription",
                    status="android_pending", android_targets=1))
                db.add(Payment(id=uid, user_id=uid, user_telegram_id=tid, plan_type="1_month",
                    amount=89, currency="somoni", payment_status="rejected", reviewed_at=now,
                    submitted_at=now - timedelta(days=1), admin_comment="private reviewer comment"))
            db.add(CourseUserNotification(user_id=1, key="subscription_offer", language="uz",
                title="Offer", body="Renew", action="subscription"))
            await db.commit()

    async def test_native_owner_course_account_payment_and_no_delivery_ack(self):
        await self.seed()
        response = await self.read()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        data = response.json()
        self.assertEqual(len(data["notifications"]), 2)
        self.assertEqual({n["title"] for n in data["notices"]}, {"account-1", "offer-1"})
        self.assertEqual([r["payment_id"] for r in data["payment_reviews"]], [1])
        self.assertEqual(data["payment_action"]["payment_id"], 1)
        for secret in ("private reviewer comment", "telegram_payload", "android_targets", "account-2"):
            self.assertNotIn(secret, response.text)
        async with self.sessions() as db:
            for row in (await db.scalars(select(AccountNoticeDelivery))).all():
                self.assertEqual(row.status, "android_pending")
                self.assertIsNone(row.android_shown_at)
                self.assertIsNone(row.telegram_sent_at)

    async def test_play_filters_promotions_without_losing_neutral_history(self):
        await self.seed()
        response = await self.read("play")
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual([r["key"] for r in data["notifications"]], ["daily_goal"])
        self.assertEqual([r["key"] for r in data["notices"]], ["daily_limit_renewed"])
        self.assertIsNone(data["payment_action"])
        self.assertEqual(len(data["payment_reviews"]), 1)

    async def test_linked_owner_gets_legacy_rows_but_not_another_canonical_owner(self):
        await self.seed()
        async with self.sessions() as db:
            db.add(AccountNoticeDelivery(telegram_id=2002, key="daily_limit_renewed", language="uz",
                title="Legacy owned", body="Neutral", action="course", status="telegram_sent"))
            db.add(AccountNoticeDelivery(user_id=1, telegram_id=2002, key="daily_limit_renewed", language="uz",
                title="Foreign canonical owner", body="Private", action="course", status="telegram_sent"))
            await db.commit()
        response = await self.read(owner=2)
        self.assertIn("Legacy owned", response.text)
        self.assertNotIn("Foreign canonical owner", response.text)
        self.assertNotIn("account-1", response.text)

    async def test_bounded_history_and_pending_retry_clears_active_rejection(self):
        await self.seed()
        async with self.sessions() as db:
            for i in range(25):
                db.add(AccountNoticeDelivery(user_id=1, key="daily_limit_renewed", language="uz",
                    title=str(i), body="Neutral", action="course", status="android_pending"))
                db.add(CourseUserNotification(user_id=1, key="daily_goal", language="uz",
                    title=str(i), body="Lesson", action="course"))
                db.add(Payment(user_id=1, plan_type="1_month", amount=89, currency="TJS",
                    payment_status="approved", reviewed_at=datetime.now(timezone.utc),
                    submitted_at=datetime.now(timezone.utc) - timedelta(days=1)))
            db.add(Payment(user_id=1, plan_type="1_month", amount=89, currency="TJS",
                payment_status="pending", submitted_at=datetime.now(timezone.utc)))
            await db.commit()
        data = (await self.read()).json()
        self.assertEqual(len(data["notifications"]), 8)
        self.assertEqual(len(data["notices"]), 20)
        self.assertEqual(len(data["payment_reviews"]), 10)
        self.assertIsNone(data["payment_action"])

    async def test_missing_and_invalid_bearer_are_rejected(self):
        for headers in ({}, {"Authorization": "Bearer forged"}):
            response = await self.client.get("/api/v3/android/notifications", headers=headers)
            self.assertEqual(response.status_code, 401, response.text)

    async def test_read_failure_returns_retryable_no_store_error(self):
        with patch("app.services.learner_inbox_service.account_inbox", AsyncMock(side_effect=RuntimeError("private db detail"))):
            response = await self.read()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private db detail", response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
