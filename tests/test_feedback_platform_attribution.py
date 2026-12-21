"""End-to-end verification that feedback and bug reports are separated by platform
across Telegram Bot, Learner PWA, and Native Android for both Telegram Admin
alerts and Admin PWA Inbox / Read APIs."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.admin_api.pwa_inbox import (
    InboxFeedbackDetailRequest,
    InboxRequest,
    inbox_feedback_detail,
    unified_inbox,
)
from app.admin_api.pwa_read import FeedbackRequest, feedback as admin_feedback_list
from app.api.android_features import create_android_features_router
from app.api.pwa_auth import PWA_SESSION_COOKIE, create_pwa_auth_router
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models.admin_pwa_native_report import AdminPwaNativeReport
from app.db.models.bot_feedback import BotFeedback
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.release_feedback import (
    ReleaseFeedbackCampaign,
    ReleaseFeedbackDelivery,
    ReleaseFeedbackResponse,
)
from app.db.models.user import User
from app.repositories.bot_feedback_repo import BotFeedbackRepository
from app.repositories.release_feedback_repo import ReleaseFeedbackRepository
from app.services.admin_notify_service import AdminNotifyService
from app.services.bot_feedback_service import BotFeedbackService
from app.services.desktop_auth_service import DesktopAuthService
from app.services.pwa_auth_service import PwaAuthService
from app.services.subscription_churn_service import SubscriptionChurnService


class CrossPlatformFeedbackAttributionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            poolclass=StaticPool,
        )
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            # 1 = Android learner, 2 = PWA-only learner, 3 = Telegram bot learner, 4 = Paid Android learner
            db.add_all([
                User(
                    id=1, telegram_id=None, full_name="Android Learner",
                    level="hsk1", language="uz", learning_mode="course",
                    status="free", created_at=now - timedelta(days=5), last_active_at=now,
                ),
                User(
                    id=2, telegram_id=None, full_name="PWA Learner",
                    level="hsk2", language="ru", learning_mode="course",
                    status="free", created_at=now - timedelta(days=12), last_active_at=now,
                ),
                User(
                    id=3, telegram_id=300003, full_name="Bot Learner",
                    level="hsk3", language="tj", learning_mode="qa",
                    status="free", created_at=now - timedelta(days=20), last_active_at=now,
                ),
                User(
                    id=4, telegram_id=None, full_name="Android Pro Learner",
                    level="hsk4", language="uz", learning_mode="course",
                    status="active", payment_status="approved",
                    end_date=now + timedelta(days=30),
                    created_at=now - timedelta(days=40), last_active_at=now,
                ),
                CourseMiniAppEvent(
                    user_id=1, event_name="training_completed", source="android", level="hsk1",
                ),
                CourseMiniAppEvent(
                    user_id=2, event_name="training_completed", source="iphone_pwa", level="hsk2",
                ),
                CourseMiniAppEvent(
                    user_id=4, event_name="training_completed", source="android", level="hsk4",
                ),
                ReleaseFeedbackCampaign(
                    id=901, title="Voice V8 Launch", message_text="Try Voice V8",
                    feature_key="course", status="sent", send_at=now, sent_at=now,
                ),
                ReleaseFeedbackDelivery(
                    campaign_id=901, user_id=2, user_telegram_id=None, status="sent",
                ),
                ReleaseFeedbackDelivery(
                    campaign_id=901, user_id=3, user_telegram_id=300003, status="sent",
                ),
            ])
            await db.commit()

        self.bot = SimpleNamespace(
            send_message=AsyncMock(),
            send_photo=AsyncMock(),
            send_document=AsyncMock(),
        )
        self.admin_patch = patch.object(
            AdminNotifyService, "_feedback_recipient_ids", return_value=[999001],
        )
        self.admin_patch.start()
        self.addCleanup(self.admin_patch.stop)

        self.active_android_uid = 1

        async def fake_android_auth(token: str):
            async with self.sessions() as db:
                return SimpleNamespace(user=await db.get(User, self.active_android_uid))

        self.auth_patch = patch.object(
            DesktopAuthService, "authenticate", side_effect=fake_android_auth,
        )
        self.auth_patch.start()
        self.addCleanup(self.auth_patch.stop)

        self.pwa_settings = SimpleNamespace(
            PWA_AUTH_ENABLED=True,
            IPHONE_PWA_ENABLED=True,
            PUBLIC_SITE_URL="https://hskai.app",
            PWA_SESSION_SECRET="x" * 48,
            DESKTOP_AUTH_SIGNING_SECRET="s" * 48,
            ADMIN_PWA_ENABLED=True,
            ADMIN_PWA_PUSH_ENABLED=False,
        )
        app = FastAPI()
        app.include_router(create_android_features_router(
            session_factory=self.sessions,
            settings_obj=self.pwa_settings,
            bot=self.bot,
        ))
        app.include_router(create_pwa_auth_router(
            session_factory=self.sessions,
            settings_obj=self.pwa_settings,
            bot=self.bot,
        ))
        self.client = AsyncClient(
            transport=ASGITransport(app=app),
            base_url="https://hskai.app",
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.engine.dispose()

    async def _pwa_credentials(self, user_id: int) -> tuple[str, str]:
        async with self.sessions() as db:
            service = PwaAuthService(db, self.pwa_settings)
            user = await db.get(User, user_id)
            cookie = await service._mint_session(
                user,
                SimpleNamespace(installation_key_hash="h" * 64, bind_session_id=None),
            )
            csrf = service.csrf(cookie)
            await db.commit()
        return cookie, csrf

    async def test_android_ordinary_paid_and_bug_report_are_attributed_to_android(self):
        prep = await self.client.post(
            "/api/v3/android/feedback/prepare",
            json={"context": {"kind": "practice", "level": "hsk1"}},
            headers={"Authorization": "Bearer android-token"},
        )
        self.assertEqual(prep.status_code, 200, prep.text)
        fid = prep.json()["ordinary"]["feedback_id"]

        sub = await self.client.post(
            "/api/v3/android/feedback/submit",
            json={
                "feedback_id": fid,
                "liked_code": "course",
                "liked_sub_code": "lessons",
                "disliked_code": "price",
            },
            headers={"Authorization": "Bearer android-token"},
        )
        self.assertEqual(sub.status_code, 200, sub.text)
        self.bot.send_message.assert_awaited_once()
        admin_text = self.bot.send_message.await_args.kwargs["text"]
        self.assertIn("📝 <b>Yangi Android otzivi</b>", admin_text)
        self.assertIn("📱 Platforma: <b>Android ilova</b>", admin_text)
        self.assertIn("⏱ HSK AI'da:", admin_text)
        self.assertNotIn("Yangi bot otzivi", admin_text)
        self.assertNotIn("⏱ Botda:", admin_text)
        self.assertIn("🎁 30 daqiqalik bonus: <b>berildi</b>", admin_text)

        # Paid Android subscriber flow
        self.bot.send_message.reset_mock()
        self.active_android_uid = 4
        prep_paid = await self.client.post(
            "/api/v3/android/feedback/prepare",
            json={"context": {"kind": "practice", "level": "hsk4"}},
            headers={"Authorization": "Bearer android-token"},
        )
        paid_fid = prep_paid.json()["ordinary"]["feedback_id"]
        sub_paid = await self.client.post(
            "/api/v3/android/feedback/submit",
            json={"feedback_id": paid_fid, "paid_code": "worth", "paid_sub_code": "lessons"},
            headers={"Authorization": "Bearer android-token"},
        )
        self.assertEqual(sub_paid.status_code, 200, sub_paid.text)
        paid_admin_text = self.bot.send_message.await_args.kwargs["text"]
        self.assertIn("📝 <b>Yangi obunachi otzivi (Android)</b>", paid_admin_text)
        self.assertIn("📱 Platforma: <b>Android ilova</b>", paid_admin_text)

        # Android bug report
        self.bot.send_message.reset_mock()
        bug = await self.client.post(
            "/api/v3/android/bug-report",
            json={
                "description": "Android audio button unresponsive",
                "app_version": "1.9.0",
                "screen": "course",
                "screenshot_data_url": "",
            },
            headers={"Authorization": "Bearer android-token"},
        )
        self.assertEqual(bug.status_code, 200, bug.text)

        async with self.sessions() as db:
            row = await db.get(BotFeedback, fid)
            self.assertEqual(row.submitted_platform, "android")
            self.assertIsNotNone(row.reward_granted_at)

            inbox = await unified_inbox(db, InboxRequest(source="bot"))
            by_id = {item["source_id"]: item for item in inbox["items"]}
            self.assertEqual(by_id[fid]["platform"], "android")
            self.assertEqual(by_id[paid_fid]["platform"], "android")

            detail = await inbox_feedback_detail(
                db, InboxFeedbackDetailRequest(source="bot", source_id=fid),
            )
            self.assertEqual(detail["platform"], "android")

            native_inbox = await unified_inbox(db, InboxRequest(source="android"))
            self.assertEqual(native_inbox["items"][0]["platform"], "android")

    async def test_pwa_ordinary_release_and_bug_report_are_attributed_to_iphone_pwa(self):
        cookie, csrf = await self._pwa_credentials(2)
        headers = {
            "Origin": "https://hskai.app",
            "X-HSK-PWA-CSRF": csrf,
        }
        cookies = {PWA_SESSION_COOKIE: cookie}

        prep = await self.client.post(
            "/api/v3/pwa/feedback/ordinary/prepare",
            json={"context": {"kind": "practice", "level": "hsk2"}, "presentation": "bot"},
            headers=headers,
            cookies=cookies,
        )
        self.assertEqual(prep.status_code, 200, prep.text)
        fid = prep.json()["ordinary"]["feedback_id"]

        sub = await self.client.post(
            "/api/v3/pwa/feedback/ordinary/submit",
            json={
                "feedback_id": fid,
                "liked_code": "practice",
                "liked_sub_code": "daily",
                "disliked_code": "limits",
            },
            headers=headers,
            cookies=cookies,
        )
        self.assertEqual(sub.status_code, 200, sub.text)
        self.bot.send_message.assert_awaited_once()
        pwa_text = self.bot.send_message.await_args.kwargs["text"]
        self.assertIn("📝 <b>Yangi PWA otzivi</b>", pwa_text)
        self.assertIn("📱 Platforma: <b>HSK AI PWA</b>", pwa_text)
        self.assertIn("⏱ HSK AI'da:", pwa_text)
        self.assertNotIn("Yangi bot otzivi", pwa_text)
        self.assertIn("🎁 30 daqiqalik bonus: <b>berildi</b>", pwa_text)

        # PWA Release feedback rating + follow-up comment for PWA-only learner (telegram_id=None)
        self.bot.send_message.reset_mock()
        rel = await self.client.post(
            "/api/v3/pwa/feedback/release/respond",
            json={"campaign_id": 901, "rating": 5, "comment_text": "PWA Voice is super smooth"},
            headers=headers,
            cookies=cookies,
        )
        self.assertEqual(rel.status_code, 200, rel.text)
        rel_text = self.bot.send_message.await_args.kwargs["text"]
        self.assertIn("📱 Platforma: <b>HSK AI PWA</b>", rel_text)
        self.assertIn("5/5", rel_text)

        self.bot.send_message.reset_mock()
        rel_comment = await self.client.post(
            "/api/v3/pwa/feedback/release/comment",
            json={"campaign_id": 901, "comment_text": "Updated PWA comment"},
            headers=headers,
            cookies=cookies,
        )
        self.assertEqual(rel_comment.status_code, 200, rel_comment.text)
        self.assertIn("📱 Platforma: <b>HSK AI PWA</b>", self.bot.send_message.await_args.kwargs["text"])

        # PWA Shake / Bug Report
        self.bot.send_message.reset_mock()
        bug = await self.client.post(
            "/api/v3/pwa/bug-report",
            json={
                "description": "Safari layout overlap check",
                "app_version": "iphone-pwa",
                "screen": "course",
                "screenshot_data_url": "",
            },
            headers=headers,
            cookies=cookies,
        )
        self.assertEqual(bug.status_code, 200, bug.text)

        async with self.sessions() as db:
            fb_row = await db.get(BotFeedback, fid)
            self.assertEqual(fb_row.submitted_platform, "iphone_pwa")
            self.assertIsNotNone(fb_row.reward_granted_at)

            rel_row = await db.scalar(
                select(ReleaseFeedbackResponse).where(ReleaseFeedbackResponse.campaign_id == 901)
            )
            self.assertEqual(rel_row.submitted_platform, "iphone_pwa")

            rep_row = await db.scalar(select(AdminPwaNativeReport))
            self.assertEqual(rep_row.submitted_platform, "iphone_pwa")

            bot_inbox = await unified_inbox(db, InboxRequest(source="bot"))
            self.assertEqual(bot_inbox["items"][0]["platform"], "iphone_pwa")

            rel_inbox = await unified_inbox(db, InboxRequest(source="release"))
            self.assertEqual(rel_inbox["items"][0]["platform"], "iphone_pwa")
            self.assertEqual(rel_inbox["items"][0]["user_id"], 2)

            rel_detail = await inbox_feedback_detail(
                db, InboxFeedbackDetailRequest(source="release", source_id=rel_row.id),
            )
            self.assertEqual(rel_detail["platform"], "iphone_pwa")
            self.assertEqual(rel_detail["user_id"], 2)
            self.assertEqual(rel_detail["name"], "PWA Learner")

            native_inbox = await unified_inbox(db, InboxRequest(source="android"))
            self.assertEqual(native_inbox["items"][0]["platform"], "iphone_pwa")

            read_bot = await admin_feedback_list(db, FeedbackRequest(source="bot", user_id=2))
            self.assertEqual(read_bot["items"][0]["platform"], "iphone_pwa")
            read_rel = await admin_feedback_list(db, FeedbackRequest(source="release", user_id=2))
            self.assertEqual(read_rel["items"][0]["platform"], "iphone_pwa")

    async def test_telegram_bot_ordinary_churn_and_release_keep_telegram_bot_attribution(self):
        async with self.sessions() as db:
            user = await db.get(User, 3)
            repo = BotFeedbackRepository(db)
            fb = await repo.create_pending(user)
            await repo.save_liked(fb, "course", "Курс")
            await repo.save_disliked(fb, "price", "Нарх")
            await BotFeedbackService(db).finish_feedback(fb, user, platform="telegram_bot")

            churn_fb, _ = await SubscriptionChurnService(db).record_reason(user, "price")
            rel = await ReleaseFeedbackRepository(db).create_response(
                campaign_id=901, user=user, rating=4, comment_text="Botdan javob",
                submitted_platform="telegram_bot",
            )
            await db.commit()

            notify = AdminNotifyService()
            bot_text = notify.build_bot_feedback_text(fb, user)
            self.assertIn("📝 <b>Yangi bot otzivi</b>", bot_text)
            self.assertIn("📱 Platforma: <b>Telegram bot</b>", bot_text)
            self.assertIn("⏱ Botda:", bot_text)

            churn_text = notify.build_bot_feedback_text(churn_fb, user)
            self.assertIn("📱 Platforma: <b>Telegram bot</b>", churn_text)

            rel_text = notify.build_release_feedback_response_text(
                campaign=await db.get(ReleaseFeedbackCampaign, 901),
                response=rel,
                user=user,
            )
            self.assertIn("📱 Platforma: <b>Telegram bot</b>", rel_text)

            inbox = await unified_inbox(db, InboxRequest(source="bot", user_id=3))
            self.assertTrue(all(r["platform"] == "telegram_bot" for r in inbox["items"]))

    def test_admin_pwa_js_renders_distinct_platform_badges_and_titles(self):
        root = Path(__file__).resolve().parents[1]
        script = f"""
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const catalogCode = fs.readFileSync({json.dumps(str(root / "app/static/admin-pwa/catalog.js"))}, "utf8");
const appCode = fs.readFileSync({json.dumps(str(root / "app/static/admin-pwa/app.js"))}, "utf8");
const fns = appCode.slice(appCode.indexOf("const diagnosticPlatforms="), appCode.indexOf("let currentInboxRows=[];"));
const ctx = {{ window: {{}} }};
vm.runInNewContext(catalogCode, ctx);
assert.deepEqual(Object.keys(ctx.window.HSKAI_ADMIN_I18N), ["uz"]);
{{
  const dict = ctx.window.HSKAI_ADMIN_I18N.uz;
  const sandbox = {{
    t: (k) => dict[k] || k,
    esc: (v) => String(v ?? ""),
    icon: () => "",
    date: (v) => String(v || ""),
    number: (v) => String(v ?? 0),
    fixText: (k) => k,
    technicalDescriptions: {{}},
    inboxTechnicalSummary: () => "",
    diagnosticTitle: () => "",
    diagnosticFeature: () => "",
    diagnosticIdentity: () => "",
    diagnosticReopened: () => "",
    autoImportantSources: new Set(["payment", "android", "technical"]),
  }};
  vm.runInNewContext(fns + "\\nthis.inboxKind=inboxKind;this.inboxPlatform=inboxPlatform;this.inboxDetails=inboxDetails;", sandbox);
  assert.equal(sandbox.inboxPlatform({{source:"bot", platform:"android"}}), "Android");
  assert.equal(sandbox.inboxPlatform({{source:"bot", platform:"iphone_pwa"}}), dict.analyticsIphonePwa);
  assert.equal(sandbox.inboxPlatform({{source:"bot", platform:"telegram_bot"}}), "Telegram бот");
  assert.equal(sandbox.inboxPlatform({{source:"bot"}}), "Telegram бот");
  assert.equal(sandbox.inboxPlatform({{source:"android", platform:"iphone_pwa"}}), dict.analyticsIphonePwa);
  assert.equal(sandbox.inboxPlatform({{source:"android", platform:"android"}}), "Android");
  assert.equal(sandbox.inboxKind({{source:"bot", platform:"android"}}), dict.androidFeedback);
  assert.equal(sandbox.inboxKind({{source:"bot", platform:"iphone_pwa"}}), dict.pwaFeedback);
  assert.equal(sandbox.inboxKind({{source:"android", platform:"iphone_pwa"}}), dict.inboxPwaReport);
  const androidHtml = sandbox.inboxDetails({{source:"bot", source_id:1, platform:"android", feedback_parts:{{liked:"A", disliked:"B", paid:false}}, bot_days:5}});
  assert(androidHtml.includes(dict.inboxAndroidFeedbackTitle));
  assert(androidHtml.includes(dict.inboxPlatformAge));
  const pwaHtml = sandbox.inboxDetails({{source:"bot", source_id:2, platform:"iphone_pwa", feedback_parts:{{liked:"A", disliked:"B", paid:false}}, bot_days:5}});
  assert(pwaHtml.includes(dict.inboxPwaFeedbackTitle));
  assert(pwaHtml.includes(dict.inboxPlatformAge));
}}
"""
        res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr or res.stdout)


if __name__ == "__main__":
    unittest.main()
