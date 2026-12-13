"""Check Mini App profile writes without a live bot, database, or real user."""
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app import main
from tests.test_i18n_miniapp_reservation_asgi import TEST_TOKEN, synthetic_init_data


class TelegramProfilePolishTests(IsolatedAsyncioTestCase):
    async def test_invalid_or_unsigned_profile_edit_never_opens_database(self):
        await _invalid_or_unsigned_profile_edit_never_opens_database()

    async def test_signed_actor_owns_save_and_payload_is_normalized(self):
        await _signed_actor_owns_save_and_payload_is_normalized()


async def _invalid_or_unsigned_profile_edit_never_opens_database():
    app = FastAPI()
    app.add_api_route("/api/v3/profile", main.v3_profile_update, methods=["POST"])
    payload = {"display_name": "Test", "avatar_key": "panda_streak"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://synthetic.test") as client:
        with patch.object(main.settings, "BOT_TOKEN", TEST_TOKEN), patch.object(main, "async_session_maker") as db:
            assert (await client.post("/api/v3/profile", json=payload)).status_code == 401
            signed = {"X-Telegram-Init-Data": synthetic_init_data()}
            for invalid in (
                dict(payload, user_id=900),
                dict(payload, avatar_key="https://example.test/picture"),
                dict(payload, display_name="   "),
            ):
                assert (await client.post("/api/v3/profile", json=invalid, headers=signed)).status_code == 422
            assert (await client.post("/api/v3/profile", json=dict(payload, display_name="X" * 2000), headers=signed)).status_code == 413
            db.assert_not_called()


async def _signed_actor_owns_save_and_payload_is_normalized():
    from contextlib import asynccontextmanager
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from tests.test_i18n_miniapp_reservation_asgi import TEST_ID

    session = SimpleNamespace(commit=AsyncMock())
    profile = SimpleNamespace()
    user_repo = SimpleNamespace(get_by_telegram_id_for_update=AsyncMock(return_value=SimpleNamespace(id=17)))
    profile_repo = SimpleNamespace(get_or_create=AsyncMock(return_value=profile))

    @asynccontextmanager
    async def db():
        yield session

    app = FastAPI()
    app.add_api_route("/api/v3/profile", main.v3_profile_update, methods=["POST"])
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://synthetic.test") as client:
        with (patch.object(main.settings, "BOT_TOKEN", TEST_TOKEN),
              patch.object(main, "async_session_maker", db),
              patch.object(main, "UserRepository", return_value=user_repo),
              patch.object(main, "CourseMiniAppProfileService", return_value=profile_repo)):
            result = await client.post("/api/v3/profile",
                headers={"X-Telegram-Init-Data": synthetic_init_data()},
                json={"display_name": "  Test    Learner ", "avatar_key": "panda_streak"})
    assert result.json() == {"ok": True, "display_name": "Test Learner", "avatar_key": "panda_streak"}
    assert result.headers["Cache-Control"] == "no-store"
    assert (profile.display_name, profile.avatar_key) == ("Test Learner", "panda_streak")
    user_repo.get_by_telegram_id_for_update.assert_awaited_once_with(TEST_ID)
    profile_repo.get_or_create.assert_awaited_once_with(17)
    session.commit.assert_awaited_once()


class TelegramProfileMonitoringTests(IsolatedAsyncioTestCase):
    async def test_profile_failure_uses_existing_content_free_server_diagnostics(self):
        from unittest.mock import MagicMock
        from app.services.monitoring.backend import DiagnosticMiddleware, platform_for_route

        async def unreachable(_scope, _receive, _send):
            raise RuntimeError("synthetic storage failure")

        reporter = MagicMock()
        middleware = DiagnosticMiddleware(unreachable, reporter_obj=reporter)
        scope = {"type": "http", "path": "/api/v3/profile"}
        with self.assertRaises(RuntimeError):
            await middleware(scope, None, None)
        reporter.report.assert_called_once_with(
            "app_shell", "server_exception", "v3_telegram_profile", platform_for_route(scope["path"]),
        )
