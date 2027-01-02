"""Server monitoring chain (task 1.3) on PostgreSQL.

Backend reporter → PostgreSQL incident → Admin Inbox, through the shared helper
`tests/monitoring_chain.py::assert_monitoring_chain`:
- an integration failure (`report_server_failure` at the Lava ledger site);
- a learner route 5xx through the real `DiagnosticMiddleware`.

Run with MONITORING_TEST_DATABASE_URL or ANALYTICS_TEST_DATABASE_URL pointing at a
disposable `*_test` PostgreSQL database.
"""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.services.lava.notify import ADMIN_ALERT_TEXT, LavaNotifier
from app.services.monitoring import backend
from app.services.monitoring.backend import BackendReporter, DiagnosticMiddleware
from tests.monitoring_chain import PG_URL, assert_monitoring_chain, pg_sessions
from tests.test_monitoring_telegram_chain import signed


def reporter_for(sessions):
    return BackendReporter(session_factory=sessions, settings_obj=SimpleNamespace(MONITORING_MODE="all"),
                           coalesce_seconds=60)


@unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"),
                     "set MONITORING_TEST_DATABASE_URL or ANALYTICS_TEST_DATABASE_URL")
class ServerMonitoringChainTests(unittest.IsolatedAsyncioTestCase):
    async def test_pwa_signin_unexpected_failures_reach_inbox_without_private_data(self):
        import tests.test_pwa_browser_auth as pwa
        from app.api.pwa_auth import create_pwa_auth_router
        from app.services.pwa_auth_service import PwaAuthService

        async with pg_sessions(PG_URL) as sessions:
            settings = pwa.settings(MONITORING_MODE="all", admin_id_list=[])
            reporter = reporter_for(sessions)
            app = FastAPI()
            app.include_router(create_pwa_auth_router(session_factory=sessions, settings_obj=settings))
            for path, method, body, site in (
                ("/api/v3/pwa-auth/start", "start", {"provider": "google"},
                 "v3_pwa_auth_start"),
                ("/api/v3/pwa-auth/telegram/start", "start_telegram", {},
                 "v3_pwa_auth_telegram_start"),
            ):
                with self.subTest(path=path):
                    async def fail_start():
                        async with AsyncClient(transport=ASGITransport(app=app), base_url=pwa.ORIGIN) as client:
                            with patch.object(PwaAuthService, method, new_callable=AsyncMock,
                                              side_effect=RuntimeError("private source and token")) as mocked:
                                denied = await client.post(path, headers={"Origin": "https://invalid.test"}, json=body)
                                self.assertEqual(denied.status_code, 403)
                                mocked.assert_not_called()
                                response = await client.post(path, headers={"Origin": pwa.ORIGIN}, json=body)
                                self.assertEqual(response.status_code, 503)
                                self.assertNotIn("private source", response.text)
                                self.assertNotIn("token", response.text)
                                self.assertNotIn("set-cookie", response.headers)
                                mocked.assert_awaited_once()

                    with patch.object(backend, "reporter", reporter):
                        await assert_monitoring_chain(
                            self, platform="server", feature="auth_session",
                            failure="server_exception", site=site, sessions=sessions,
                            reporter=reporter, trigger=fail_start, inbox_route="/api/admin/v1/inbox/list")

    async def test_pwa_distribution_handoff_failures_reach_inbox(self):
        import tests.test_pwa_browser_auth as pwa
        from app.api.pwa_auth import create_pwa_auth_router
        from app.services.pwa_auth_service import PwaAuthService, PwaAuthError
        from app.db.models.desktop import DesktopLinkRequest, DesktopSession
        from app.db.models.course_miniapp_event import CourseMiniAppEvent
        from sqlalchemy import func, select

        async with pg_sessions(PG_URL) as sessions:
            settings = pwa.settings(MONITORING_MODE="all", admin_id_list=[])
            reporter = reporter_for(sessions)
            app = FastAPI()
            app.include_router(create_pwa_auth_router(session_factory=sessions, settings_obj=settings))
            app.add_middleware(DiagnosticMiddleware, reporter_obj=reporter)
            for path, method, headers, body, site in (
                ("/api/v3/pwa-auth/handoff/start", "issue_handoff",
                 {"X-Telegram-Init-Data": signed(settings.BOT_TOKEN)}, {"language": "uz"},
                 "v3_pwa_auth_handoff_start"),
                ("/api/v3/pwa-auth/handoff/redeem", "redeem_handoff",
                 {"Origin": pwa.ORIGIN}, {"token": "synthetic-secret-" + "x" * 40},
                 "v3_pwa_auth_handoff_redeem"),
            ):
                with self.subTest(path=path):
                    async def fail_handoff():
                        async with AsyncClient(transport=ASGITransport(app=app), base_url=pwa.ORIGIN) as client:
                            with patch.object(PwaAuthService, method, new_callable=AsyncMock,
                                              side_effect=PwaAuthError("pwa_handoff_unavailable", status_code=403)):
                                expected = await client.post(path, headers=headers, json=body)
                                self.assertEqual(expected.status_code, 403)
                            with patch.object(PwaAuthService, method, new_callable=AsyncMock,
                                              side_effect=RuntimeError("private source and token")) as mocked:
                                response = await client.post(path, headers=headers, json=body)
                                self.assertEqual(response.status_code, 503)
                                self.assertEqual(response.json()["error"], "pwa_handoff_unavailable")
                                self.assertNotIn("private source", response.text)
                                self.assertNotIn("token", response.text)
                                self.assertNotIn("set-cookie", response.headers)
                                mocked.assert_awaited_once()
                        async with sessions() as db:
                            for model in (DesktopLinkRequest, DesktopSession, CourseMiniAppEvent):
                                self.assertEqual(await db.scalar(select(func.count()).select_from(model)), 0)

                    with patch.object(backend, "reporter", reporter):
                        await assert_monitoring_chain(
                            self, platform="server", feature="distribution_handoff",
                            failure="server_exception", site=site, sessions=sessions,
                            reporter=reporter, trigger=fail_handoff, inbox_route="/api/admin/v1/inbox/list")

    async def test_learning_loop_result_failure_sites_reach_inbox_without_private_content(self):
        from app.services import course_learning_loop_result_service as results
        from app.services.course_exercise_receipt_service import LearningLoopModeCache
        from app.services.course_learning_loop_service import EXPERIMENT_ID
        from datetime import datetime, timezone

        for site in ("v3_loop_result", "v3_loop_result_evidence", "v3_loop_result_baseline"):
            with self.subTest(site=site):
                async with pg_sessions(PG_URL) as sessions:
                    reporter = reporter_for(sessions)

                    async def failure():
                        async with sessions() as db:
                            user = SimpleNamespace(id=1, level="hsk1")
                            if site == "v3_loop_result":
                                base = {"ok": True, "gamification": {"xp": 20}}
                                with patch.object(results.CourseLearningLoopResultService, "project",
                                        side_effect=RuntimeError("private answer/token")):
                                    response = await results.attach_learning_loop_result(db, user, base,
                                        level="hsk1", lesson_order=2, session_id="opaque", client="android", capability=EXPERIMENT_ID)
                                self.assertIs(response, base)
                            elif site == "v3_loop_result_evidence":
                                with patch.object(results, "mission_target", side_effect=RuntimeError("private answer/token")):
                                    await results.record_demonstration(db, SimpleNamespace(purpose="mission"),
                                        SimpleNamespace(presentation=SimpleNamespace(family="mission")),
                                        correct=True, unaided=True, stamp=datetime.now(timezone.utc))
                            else:
                                with patch.object(results.CourseKnowledgeCollectionService, "project",
                                        side_effect=RuntimeError("private answer/token")):
                                    await results.record_result_baseline(db, user,
                                        SimpleNamespace(client="android", level="hsk1", lesson_order=2, purpose="mission", capability=EXPERIMENT_ID),
                                        session_id="opaque", mode_cache=LearningLoopModeCache(), stamp=datetime.now(timezone.utc))

                    with patch.object(backend, "reporter", reporter):
                        await assert_monitoring_chain(self, platform="server", feature="lessons",
                            failure="server_exception", site=site, sessions=sessions,
                            reporter=reporter, trigger=failure, inbox_route="/api/admin/v1/inbox/list")

    async def test_learning_loop_collection_failure_reaches_inbox_without_private_content(self):
        from app.api.course_exercise_receipts import create_course_exercise_receipts_router
        from app.services.course_knowledge_collection_service import CourseKnowledgeCollectionService
        from tests import test_analytics_platform_chain as transport

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            settings = SimpleNamespace(BOT_TOKEN="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijk")
            app = FastAPI()
            app.include_router(create_course_exercise_receipts_router(session_factory=sessions, settings_obj=settings))
            headers = transport.CoursePlatformChainTests.telegram_headers(SimpleNamespace(settings=settings))

            async def read_failure():
                with patch.object(CourseKnowledgeCollectionService, "project", side_effect=RuntimeError("private answer/token")):
                    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://hskai.app") as client:
                        response = await client.post("/api/v3/learning-loop/collection", headers=headers, json={})
                self.assertEqual(response.status_code, 503)
                self.assertFalse(response.json()["enabled"])
                self.assertNotIn("private", response.text)

            with patch.object(backend, "reporter", reporter):
                await assert_monitoring_chain(self, platform="server", feature="lessons",
                    failure="server_exception", site="v3_loop_collection", sessions=sessions,
                    reporter=reporter, trigger=read_failure, inbox_route="/api/admin/v1/inbox/list")

    async def test_learning_loop_optional_schedule_failure_reaches_inbox_without_private_content(self):
        from app.db.models.user import User
        from app.services import course_knowledge_collection_service as collection

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)

            async def schedule_failure():
                async with sessions() as db:
                    with patch.object(collection.CourseWordMasteryService, "apply_results", side_effect=RuntimeError("private answer/token")):
                        with self.assertLogs(collection.logger, level="WARNING") as logs:
                            await collection.schedule_assessment(db, await db.get(User, 1), {"word": "你", "level": "hsk1"},
                                mode="recognition_choice", correct=True, unaided=True)
                        self.assertNotIn("private", " ".join(logs.output))

            with patch.object(backend, "reporter", reporter):
                await assert_monitoring_chain(self, platform="server", feature="lessons",
                    failure="server_exception", site="v3_loop_mastery", sessions=sessions,
                    reporter=reporter, trigger=schedule_failure, inbox_route="/api/admin/v1/inbox/list")

    async def test_tts_provider_failure_is_unscored_and_reaches_inbox_without_private_text(self):
        import tempfile
        from pathlib import Path
        from app import main
        from app.services import tts_service as tts

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            app = FastAPI()
            app.get("/api/v3/tts")(main.v3_tts)
            app.add_middleware(DiagnosticMiddleware, reporter_obj=reporter)

            async def provider_failure():
                with tempfile.TemporaryDirectory() as directory, \
                     patch.object(tts, "_cache_dir", return_value=Path(directory)), \
                     patch.object(tts, "_bundled_word_audio", return_value=None), \
                     patch.object(tts, "_edge", side_effect=RuntimeError("private sentence")), \
                     patch.object(tts, "_fallback", side_effect=tts.TTSUnavailable("quota")), \
                     patch.object(tts, "_public_mp3_fallback", side_effect=tts.TTSUnavailable("network")), \
                     patch.object(main, "async_session_maker") as route_db:
                    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                        response = await client.get("/api/v3/tts", params={"text": "私密句子。"})
                    self.assertEqual(502, response.status_code)
                    self.assertEqual({"error": "tts_failed"}, response.json())
                    route_db.assert_not_called()

            await assert_monitoring_chain(self, platform="server", feature="lessons",
                failure="server_5xx", site="v3_tts", sessions=sessions,
                reporter=reporter, trigger=provider_failure, inbox_route="/api/admin/v1/inbox/list")

    async def test_voice_failures_reach_inbox_without_private_words(self):
        from sqlalchemy import select

        from app.api.android_live_voice import create_android_live_voice_router
        from app.db.models.diagnostic import DiagnosticIncident
        from app.db.models.voice_practice_session import VoicePracticeSession
        from app.services.ai_provider import AIProviderChain
        from tests.monitoring_chain import admin_client

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            with patch.object(backend, "reporter", reporter):
                # A recorded turn: every speech recognition provider fails.
                chain = AIProviderChain.__new__(AIProviderChain)
                chain._gemini_key, chain._openai = None, object()
                chain._openai_transcribe = AsyncMock(side_effect=RuntimeError("private sentence"))

                async def recognition_failure():
                    with self.assertRaises(RuntimeError):
                        await chain.transcribe(audio_bytes=b"x", filename="x.wav", mime_type="audio/wav", prompt="")

                await assert_monitoring_chain(
                    self, platform="server", feature="voice_practice", failure="provider_failed",
                    site="voice_provider", sessions=sessions, reporter=reporter,
                    trigger=recognition_failure, inbox_route="/api/admin/v1/inbox/list")

                # A Live conversation: the relay cannot open its voice model.
                # The incident is filed under the learner's client.
                async with sessions() as db, db.begin():
                    db.add(VoicePracticeSession(
                        id="synthetic-live", user_id=1, user_telegram_id=1001, role="friend",
                        level="hsk1", language="uz", voice="female", mode="live"))

                def unreachable(settings_obj, item):
                    raise RuntimeError("private sentence and key")

                app = FastAPI()
                app.include_router(create_android_live_voice_router(
                    session_factory=sessions, provider_connector=unreachable, settings_obj=SimpleNamespace(
                        ANDROID_VOICE_LIVE_ENABLED=True, ANDROID_VOICE_LIVE_ALLOWED_USERS="*",
                        ANDROID_VOICE_LIVE_MODEL="gemini-3.8-live", ANDROID_VOICE_LIVE_MAX_SECONDS=180,
                        ANDROID_VOICE_LIVE_SESSION_BUDGET_USD=0.15,
                        GEMINI_API_KEY="test-only", GEMINI_BILLING_TIER="paid")))
                sent = []

                async def send(message):
                    sent.append(message)

                with patch("app.api.android_live_voice.DesktopAuthService.authenticate", AsyncMock(
                        return_value=SimpleNamespace(user=SimpleNamespace(id=1, telegram_id=1001)))):
                    await app({
                        "type": "websocket", "path": "/api/v3/android/voice/live", "root_path": "",
                        "scheme": "wss", "query_string": b"session_id=synthetic-live",
                        "headers": [(b"authorization", b"Bearer test-token")], "subprotocols": [],
                        "client": ("127.0.0.1", 54321), "server": ("example.test", 443),
                        "http_version": "1.1", "asgi": {"version": "3.0", "spec_version": "2.4"},
                    }, AsyncMock(return_value={"type": "websocket.connect"}), send)
                await reporter.drain()

            self.assertEqual(sent[-1]["code"], 1011)
            self.assertNotIn("private", str(sent))
            async with sessions() as db:
                incident = (await db.execute(select(DiagnosticIncident).where(
                    DiagnosticIncident.site_code == "android_voice_live"))).scalar_one()
                self.assertIsNone((await db.get(VoicePracticeSession, "synthetic-live")).live_connection_token)
            self.assertEqual((incident.platform, incident.feature_code, incident.failure_code),
                             ("android", "voice_practice", "server_exception"))
            async with admin_client(sessions) as admin:
                response = await admin.post("/api/admin/v1/inbox/list", json={"source": "diagnostic", "platform": "android"})
            self.assertEqual([row["source_id"] for row in response.json()["items"]], [incident.id])
            self.assertNotIn("private", response.text)

    async def test_learning_loop_retention_failure_reaches_inbox_without_private_content(self):
        from app.services.course_exercise_receipt_service import cleanup_receipt_retention

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)

            async def retention_failure():
                with patch("app.services.course_exercise_receipt_service.purge_expired_receipts",
                           side_effect=RuntimeError("private answer/token")):
                    with self.assertLogs("app.services.course_exercise_receipt_service", level="WARNING") as logs:
                        self.assertIsNone(await cleanup_receipt_retention(sessions))
                    self.assertNotIn("private", " ".join(logs.output))

            with patch.object(backend, "reporter", reporter):
                await assert_monitoring_chain(self, platform="server", feature="lessons",
                    failure="server_exception", site="learning_loop_retention", sessions=sessions,
                    reporter=reporter, trigger=retention_failure, inbox_route="/api/admin/v1/inbox/list")

    async def test_srs_review_evidence_failures_reach_inbox_without_private_content(self):
        from app.db.models.user import User
        from app.services import course_review_evidence as evidence
        from app.services.course_word_mastery_service import CourseWordMasteryService

        for trigger in ("capture", "retention"):
            with self.subTest(trigger=trigger):
                async with pg_sessions(PG_URL) as sessions:
                    reporter = reporter_for(sessions)

                    async def capture_failure():
                        # A CHECK violation inside the savepoint: the review itself stays written.
                        async with sessions() as db:
                            with patch.object(evidence, "normalize_source", return_value="private"), \
                                 self.assertLogs(evidence.logger, level="WARNING") as logs:
                                written = await CourseWordMasteryService(db).apply_results(
                                    await db.get(User, 1), skill="recognition", source="practice",
                                    results=[{"hanzi": "你", "correct": True}])
                            await db.commit()
                        self.assertEqual(written, 1)
                        self.assertNotIn("你", " ".join(logs.output))
                        self.assertNotIn("private", " ".join(logs.output))

                    async def retention_failure():
                        with patch.object(evidence, "purge_expired_review_evidence",
                                          side_effect=RuntimeError("private answer/token")), \
                             self.assertLogs(evidence.logger, level="WARNING") as logs:
                            self.assertIsNone(await evidence.cleanup_review_evidence_retention(sessions))
                        self.assertNotIn("private", " ".join(logs.output))

                    with patch.object(backend, "reporter", reporter):
                        await assert_monitoring_chain(self, platform="server", feature="lessons",
                            failure="server_exception", site="srs_review_evidence", sessions=sessions,
                            reporter=reporter, trigger=capture_failure if trigger == "capture" else retention_failure,
                            inbox_route="/api/admin/v1/inbox/list")

    async def test_learning_loop_receipt_failure_falls_back_and_reaches_inbox(self):
        from app.api.course_exercise_receipts import create_course_exercise_receipts_router
        from app.services.course_exercise_receipt_service import LearningLoopModeCache
        from app.services.course_learning_loop_service import CAPABILITY_HEADER, EXPERIMENT_ID
        from tests import test_analytics_platform_chain as transport
        from uuid import uuid4

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            settings = SimpleNamespace(BOT_TOKEN="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijk")
            app = FastAPI()
            app.include_router(create_course_exercise_receipts_router(session_factory=sessions, settings_obj=settings))
            headers = transport.CoursePlatformChainTests.telegram_headers(SimpleNamespace(settings=settings))

            async def receipt_failure():
                with patch.object(LearningLoopModeCache, "get", side_effect=RuntimeError("private token/answer")):
                    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://hskai.app") as client:
                        response = await client.post("/api/v3/learning-loop/receipts/issue",
                            headers={**headers, CAPABILITY_HEADER: EXPERIMENT_ID}, json={
                                "request_id": str(uuid4()), "level": "hsk1", "lesson_order": 1,
                                "item_id": "greeting.1", "language": "uz", "purpose": "probe_immediate"})
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.json()["enabled"])
                self.assertNotIn("private", response.text)

            with patch.object(backend, "reporter", reporter):
                await assert_monitoring_chain(self, platform="server", feature="lessons",
                    failure="server_exception", site="v3_loop_issue", sessions=sessions,
                    reporter=reporter, trigger=receipt_failure, inbox_route="/api/admin/v1/inbox/list")

    async def test_learning_loop_shown_failure_reaches_inbox_without_private_content(self):
        from app.api.course_exercise_receipts import create_course_exercise_receipts_router
        from app.services.course_exercise_receipt_service import CourseExerciseReceiptService
        from tests import test_analytics_platform_chain as transport
        from uuid import uuid4

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            settings = SimpleNamespace(BOT_TOKEN="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijk")
            app = FastAPI()
            app.include_router(create_course_exercise_receipts_router(session_factory=sessions, settings_obj=settings))
            headers = transport.CoursePlatformChainTests.telegram_headers(SimpleNamespace(settings=settings))

            async def shown_failure():
                with patch.object(CourseExerciseReceiptService, "shown", side_effect=RuntimeError("private token/answer")):
                    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://hskai.app") as client:
                        response = await client.post("/api/v3/learning-loop/receipts/shown", headers=headers,
                            json={"receipt_id":str(uuid4()), "purpose":"mission", "session_id":str(uuid4())})
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private", response.text)

            with patch.object(backend, "reporter", reporter):
                await assert_monitoring_chain(self, platform="server", feature="lessons",
                    failure="server_exception", site="v3_loop_shown", sessions=sessions,
                    reporter=reporter, trigger=shown_failure, inbox_route="/api/admin/v1/inbox/list")

    async def test_learning_loop_allocation_failure_falls_back_and_reaches_inbox(self):
        from app.db.models.user import User
        from app.services.course_learning_loop_service import CourseLearningLoopService, EXPERIMENT_ID

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)

            async def allocation_failure():
                async with sessions() as db:
                    service = CourseLearningLoopService(db)
                    with patch.object(service.settings, "get", side_effect=RuntimeError("private answer/token")):
                        self.assertIsNone(await service.resolve_map(await db.get(User, 1),
                            client="iphone_pwa", capability=EXPERIMENT_ID))
                    await db.commit()

            with patch.object(backend, "reporter", reporter):
                await assert_monitoring_chain(self, platform="server", feature="lessons",
                    failure="server_exception", site="v3_pwa_map", sessions=sessions,
                    reporter=reporter, trigger=allocation_failure, inbox_route="/api/admin/v1/inbox/list")

    async def test_lava_integration_failure_reaches_postgres(self):
        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)

            telegram = SimpleNamespace(send_message=AsyncMock())
            notifier = LavaNotifier(bot=telegram, admin_ids=[2002])

            async def lava_failure():
                await notifier.admin_alert("activation_failed", invoice_id=41)
                telegram.send_message.assert_awaited_once_with(
                    chat_id=2002, text=ADMIN_ALERT_TEXT["activation_failed"] + "\n#lava_invoice_41")

            with patch.object(backend, "reporter", reporter):
                incident = await assert_monitoring_chain(
                    self, platform="server", feature="checkout_payments", failure="provider_failed",
                    site="lava_ledger", sessions=sessions, reporter=reporter, trigger=lava_failure,
                    inbox_route="/api/admin/v1/inbox/list")
            self.assertEqual(incident.severity, "critical")

    async def test_pwa_lava_provider_failure_reaches_inbox(self):
        from sqlalchemy import select
        from app.db.models.diagnostic import DiagnosticIncident
        from app.db.models.lava import LavaInvoice
        from app.services.lava.checkout import LavaCheckoutError, LavaCheckoutService
        from app.services.lava.config import LavaConfigService, config_from_dict
        from tests.lava_fakes import FakeLava, OFFER_ID, make_runtime

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            fake = FakeLava()
            fake.rub_prices = {"MONTHLY": "900.00"}
            runtime = make_runtime(sessions, fake)
            # Isolate invoice POST failure from the separate catalog failure.
            await runtime.products()
            fake.calls.clear()
            fake.unavailable = True
            checkout = LavaCheckoutService(runtime)
            async with sessions() as db, db.begin():
                await LavaConfigService(db).save(config_from_dict({
                    "checkout_mode": "both", "currency": "USD",
                    "plans": {"1_month": {"enabled": True, "offer_id": OFFER_ID,
                                          "price": {"amount": "10.00", "currency": "USD"},
                                          "regional_prices": {"RUB": "900.00"}}},
                }))

            async def start(currency):
                return await checkout.start(
                    sessions, user_id=1, plan_type="1_month", email="buyer@example.com",
                    source="pwa", language="ru", context_mode="subscription",
                    currency=currency)

            async def provider_failure():
                with self.assertRaises(LavaCheckoutError) as ctx:
                    await start("RUB")
                self.assertEqual((ctx.exception.code, ctx.exception.status),
                                 ("provider_unavailable", 503))
                self.assertTrue(any(method == "POST" and path == "/api/v3/invoice"
                                    for method, path in fake.calls))
                async with sessions() as db:
                    invoice = (await db.scalars(select(LavaInvoice))).one()
                    self.assertEqual((invoice.currency, invoice.status), ("RUB", "failed"))

            with patch.object(backend, "reporter", reporter):
                with self.assertRaises(LavaCheckoutError) as invalid:
                    await start("CNY")
                self.assertEqual(invalid.exception.code, "plan_unavailable")
                self.assertFalse(fake.calls)
                await reporter.drain()
                async with sessions() as db:
                    self.assertIsNone(await db.scalar(select(DiagnosticIncident.id)))
                    self.assertIsNone(await db.scalar(select(LavaInvoice.id)))

                incident = await assert_monitoring_chain(
                    self, platform="server", feature="pwa_pro_checkout", failure="provider_failed",
                    site="v3_pwa_subscription_lava_start", sessions=sessions, reporter=reporter,
                    trigger=provider_failure, inbox_route="/api/admin/v1/inbox/list")
                self.assertEqual(incident.severity, "critical")

    async def test_lava_catalog_failure_reaches_subscription_entry_inbox(self):
        from sqlalchemy import select
        from app.db.models.lava import LavaInvoice
        from app.db.models.user import User
        from app.services.lava.checkout import LavaCheckoutService
        from app.services.lava.config import LavaConfigService, config_from_dict
        from tests.lava_fakes import FakeLava, OFFER_ID, make_runtime

        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            fake = FakeLava()
            fake.unavailable = True
            checkout = LavaCheckoutService(make_runtime(sessions, fake))
            async with sessions() as db, db.begin():
                await LavaConfigService(db).save(config_from_dict({
                    "checkout_mode": "both", "currency": "USD",
                    "plans": {"1_month": {"enabled": True, "offer_id": OFFER_ID}},
                }))
                user = await db.get(User, 1)

            async def catalog_failure():
                block = await checkout.overview_block(
                    sessions, user, supports_lava=True, source="pwa")
                self.assertEqual(block["mode"], "both")
                self.assertEqual(block["plans"], [])
                self.assertEqual(block["plans_by_currency"], {})
                self.assertFalse(any(method == "POST" for method, _ in fake.calls))
                async with sessions() as db:
                    self.assertIsNone(await db.scalar(select(LavaInvoice.id)))

            with patch.object(backend, "reporter", reporter):
                incident = await assert_monitoring_chain(
                    self, platform="server", feature="subscription_entries", failure="provider_failed",
                    site="v3_pwa_subscription_overview", sessions=sessions, reporter=reporter,
                    trigger=catalog_failure, inbox_route="/api/admin/v1/inbox/list")
                self.assertEqual(incident.severity, "high")

    async def test_learner_route_5xx_reaches_postgres_through_the_middleware(self):
        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            app = FastAPI()

            from app import main
            from app.db.models.course_progress import CourseProgress
            from sqlalchemy import func, select

            app.post("/api/v3/lesson/complete")(main.v3_course_lesson_complete)
            app.add_middleware(DiagnosticMiddleware, reporter_obj=reporter)

            async def route_5xx():
                # Enter the real signed handler and its real PostgreSQL lookup.
                # Inject the failure at the lesson service boundary, after auth.
                failure = AsyncMock(side_effect=RuntimeError("synthetic lesson service failure"))
                async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False),
                                       base_url="http://test") as client:
                    with (patch.object(main, "async_session_maker", sessions),
                          patch.object(main, "_v3_complete_lesson_for_canonical_actor", failure)):
                        headers = {"X-Telegram-Init-Data": signed(main.settings.BOT_TOKEN)}
                        response = await client.post("/api/v3/lesson/complete", headers=headers, json={"lesson_id": 1})
                        self.assertEqual(response.status_code, 500)
                        failure.assert_awaited_once()
                async with sessions() as db:
                    self.assertEqual(await db.scalar(select(func.count()).select_from(CourseProgress)), 0)

            await assert_monitoring_chain(
                self, platform="server", feature="lessons", failure="server_exception",
                site="v3_lesson_complete", sessions=sessions, reporter=reporter, trigger=route_5xx,
                inbox_route="/api/admin/v1/inbox/list")

    async def test_native_inbox_failure_reaches_admin_inbox(self):
        from uuid import uuid4
        import tests.test_pwa_browser_auth as pwa
        from app.api.android_features import create_android_features_router
        from app.services.desktop_auth_service import DesktopAuthService
        async with pg_sessions(PG_URL) as sessions:
            settings = pwa.settings(MONITORING_MODE="all", admin_id_list=[])
            reporter = reporter_for(sessions)
            app = FastAPI()
            app.include_router(create_android_features_router(session_factory=sessions, settings_obj=settings))
            app.add_middleware(DiagnosticMiddleware, reporter_obj=reporter)
            async with sessions() as db:
                auth = DesktopAuthService(db, settings)
                link = await auth.start_link(platform="android", app_version="1.8.0", installation_key=uuid4().hex * 2)
                await auth.approve_link(display_code=link["display_code"], telegram_id=1001)
                linked = await auth.poll_link(link_request_id=link["link_request_id"], polling_secret=link["polling_secret"])
            async def fail_read():
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                    with patch("app.services.learner_inbox_service.account_inbox", AsyncMock(side_effect=RuntimeError("private notice"))):
                        response = await client.get("/api/v3/android/notifications", headers={"Authorization": "Bearer " + linked["access_token"]})
                        self.assertEqual(response.status_code, 503)
                        self.assertNotIn("private notice", response.text)
            with patch.object(backend, "reporter", reporter):
                await assert_monitoring_chain(
                    self, platform="server", feature="notifications", failure="server_exception",
                    site="v3_android_notifications", sessions=sessions, reporter=reporter, trigger=fail_read,
                    inbox_route="/api/admin/v1/inbox/list")

    async def test_course_friends_failures_reach_inbox_without_private_content(self):
        import tests.test_pwa_browser_auth as pwa
        from app.api.course_friends import create_course_friends_router
        from app.services import course_friends_service as friends

        settings = pwa.settings(COURSE_FRIENDS_ENABLED=True)
        private = AsyncMock(side_effect=RuntimeError("private name and reference"))
        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            app = FastAPI()
            app.include_router(create_course_friends_router(session_factory=sessions, settings_obj=settings))
            app.add_middleware(DiagnosticMiddleware, reporter_obj=reporter)

            async def list_failure():
                headers = {"X-Telegram-Init-Data": signed(settings.BOT_TOKEN)}
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                    # An ordinary refusal is an answer, not a failure.
                    missing = await client.post("/api/v3/friends/person", headers=headers, json={"code": "ffffffff"})
                    self.assertEqual(missing.status_code, 404, missing.text)
                    with patch.object(friends.CourseFriendsService, "_people", private):
                        response = await client.post("/api/v3/friends/overview", headers=headers, json={})
                self.assertEqual((response.status_code, response.json()),
                                 (503, {"ok": False, "error": "friends_unavailable"}))

            async def retention_failure():
                with patch.object(friends, "purge_ended_pairs", private), \
                        self.assertLogs(friends.logger, level="WARNING") as logs:
                    self.assertIsNone(await friends.cleanup_friends_retention(sessions))
                self.assertNotIn("private", " ".join(logs.output))

            with patch.object(backend, "reporter", reporter):
                for site, trigger in (("v3_friends_overview", list_failure), ("friends_retention", retention_failure)):
                    with self.subTest(site=site):
                        await assert_monitoring_chain(
                            self, platform="server", feature="friends", failure="server_exception", site=site,
                            sessions=sessions, reporter=reporter, trigger=trigger,
                            inbox_route="/api/admin/v1/inbox/list")

    async def test_story_series_failures_reach_inbox_without_private_content(self):
        import tests.test_pwa_browser_auth as pwa
        from app.api.story_series import create_story_series_router
        from app.services.story_series_service import StorySeriesService

        settings = pwa.settings(COURSE_STORIES_ENABLED=True, COURSE_STORIES_ALLOWLIST="",
                                COURSE_STORIES_MEDIA_URL="https://media.test")
        private = AsyncMock(side_effect=RuntimeError("private word and question"))
        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            app = FastAPI()
            app.include_router(create_story_series_router(session_factory=sessions, settings_obj=settings))
            app.add_middleware(DiagnosticMiddleware, reporter_obj=reporter)

            def failure(command, method, body):
                async def trigger():
                    headers = {"X-Telegram-Init-Data": signed(settings.BOT_TOKEN)}
                    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                        # An ordinary refusal is an answer, not a failure.
                        missing = await client.post("/api/v3/stories/start", headers=headers,
                                                    json={"series": "no-such-series", "part": 1})
                        self.assertEqual(missing.status_code, 404, missing.text)
                        with patch.object(StorySeriesService, method, private):
                            response = await client.post(f"/api/v3/stories/{command}", headers=headers, json=body)
                    self.assertEqual((response.status_code, response.json()),
                                     (503, {"ok": False, "error": "stories_unavailable"}))
                return trigger

            with patch.object(backend, "reporter", reporter):
                for site, trigger in (("v3_stories_feed", failure("feed", "_order", {})),
                                      ("v3_stories_seen", failure("seen", "_lock", {"parts": [
                                          {"series": "fire", "part": 1, "seconds": 5}]})),
                                      ("v3_stories_words", failure("words", "_lock", {"word": "热"}))):
                    with self.subTest(site=site):
                        await assert_monitoring_chain(
                            self, platform="server", feature="story_series", failure="server_exception", site=site,
                            sessions=sessions, reporter=reporter, trigger=trigger,
                            inbox_route="/api/admin/v1/inbox/list")

    async def test_course_ads_failures_reach_inbox_while_the_learner_loses_nothing(self):
        import tests.test_pwa_browser_auth as pwa
        from app.api.miniapp_ads import create_miniapp_ads_router
        from app.services import shop_advice
        from app.services.ad_placement_service import AdPlacementService

        settings = pwa.settings()
        private = AsyncMock(side_effect=RuntimeError("private mistakes"))
        async with pg_sessions(PG_URL) as sessions:
            async with sessions() as db, db.begin():
                await AdPlacementService(db).save_settings({"version": 2, "placements": {"lesson_end": {"enabled": True}}})
            reporter = reporter_for(sessions)
            app = FastAPI()
            app.include_router(create_miniapp_ads_router(session_factory=sessions, settings_obj=settings))
            app.add_middleware(DiagnosticMiddleware, reporter_obj=reporter)

            def failure(target, method, status):
                async def trigger():
                    headers = {"X-Telegram-Init-Data": signed(settings.BOT_TOKEN)}
                    transport = ASGITransport(app=app, raise_app_exceptions=False)
                    async with AsyncClient(transport=transport, base_url="http://test") as client:
                        with patch.object(target, method, private):
                            response = await client.get("/api/v3/ad?placement=lesson_end&offers=1", headers=headers)
                    self.assertEqual(response.status_code, status, response.text)
                    if status == 200:
                        self.assertIsNone(response.json()["offer"], "the lesson goes on without the card")
                return trigger

            with patch.object(backend, "reporter", reporter):
                for site, trigger in (("shop_advice", failure(shop_advice, "advise", 200)),
                                      ("v3_ad", failure(AdPlacementService, "serve", 500))):
                    with self.subTest(site=site):
                        await assert_monitoring_chain(
                            self, platform="server", feature="course_ads", failure="server_exception", site=site,
                            sessions=sessions, reporter=reporter, trigger=trigger,
                            inbox_route="/api/admin/v1/inbox/list")

    async def test_a_lost_feedback_answer_reaches_inbox_without_its_words(self):
        import tests.test_pwa_browser_auth as pwa
        from app.api.android_features import create_android_features_router
        from app.services.activity_feedback_service import ActivityFeedbackService
        from app.services.desktop_auth_service import DesktopAuthService

        settings = pwa.settings()
        learner = SimpleNamespace(user=SimpleNamespace(id=1, telegram_id=1001))
        async with pg_sessions(PG_URL) as sessions:
            reporter = reporter_for(sessions)
            app = FastAPI()
            app.include_router(create_android_features_router(session_factory=sessions, settings_obj=settings))
            app.add_middleware(DiagnosticMiddleware, reporter_obj=reporter)

            async def trigger():
                with (patch.object(DesktopAuthService, "authenticate", AsyncMock(return_value=learner)),
                      patch.object(ActivityFeedbackService, "submit", AsyncMock(side_effect=RuntimeError("private words")))):
                    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                        response = await client.post("/api/v3/android/feedback/submit", headers={"Authorization": "Bearer x"}, json={
                            "feedback_id": 1, "liked_code": "other", "liked_other_text": "private words", "disliked_code": "fast"})
                self.assertEqual((response.status_code, response.json()), (503, {"ok": False, "error": "feedback_unavailable"}))

            with patch.object(backend, "reporter", reporter):
                await assert_monitoring_chain(
                    self, platform="server", feature="feedback", failure="server_exception", site="v3_android_feedback_submit",
                    sessions=sessions, reporter=reporter, trigger=trigger, inbox_route="/api/admin/v1/inbox/list")

    async def test_saturated_backend_writer_reports_its_drop_to_inbox(self):
        async with pg_sessions(PG_URL) as sessions:
            reporter = BackendReporter(session_factory=sessions, settings_obj=SimpleNamespace(MONITORING_MODE="all"),
                                       concurrency=1, coalesce_seconds=0)

            async def saturate_writer():
                # Simulate an in-flight diagnostic write occupying the sole slot.
                async with reporter._semaphore:
                    reporter.report("lessons", "server_exception", "v3_lesson_start")
                    await asyncio.gather(*tuple(reporter._tasks))
                await reporter.flush_self_dropped()

            await assert_monitoring_chain(
                self, platform="server", feature="monitoring", failure="self_dropped", site="backend_writer",
                sessions=sessions, reporter=reporter, trigger=saturate_writer,
                inbox_route="/api/admin/v1/inbox/list")


if __name__ == "__main__":
    unittest.main()
