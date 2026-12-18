"""The retired Telegram Help tutorials never read, publish or mutate saved links."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.bot.handlers import admin, commands, menu
from app.db.base import Base
from app.db.models.bot_setting import BotSetting
from app.db.models.user import User
from app.services.support_contact_service import ADMIN_CONTACT_KEY
from tests import test_main_imports
from tests.test_pwa_telegram_handoff import init_data


CONTACT = "@qa_help_contact"
TUTORIALS = {
    f"help_video_{topic}_{lang}": f"https://example.invalid/{topic}-{lang}/tutorial"
    for topic in ("course_hsk", "qa_mode", "voice_translator", "subscription")
    for lang in ("uz", "ru", "tj")
}


class HelpVideoRetirementTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.addAsyncCleanup(self.engine.dispose)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as db:
            db.add_all(BotSetting(key=key, value=value) for key, value in TUTORIALS.items())
            db.add(BotSetting(key=ADMIN_CONTACT_KEY, value=CONTACT))
            db.add(User(id=1, telegram_id=77, full_name="Learner", language="uz",
                        status="free", payment_status="none", voice_mode="none"))
            await db.commit()
        self.setting_queries = []
        event.listen(self.engine.sync_engine, "before_cursor_execute", self.collect_settings)

    def collect_settings(self, conn, cursor, statement, params, context, executemany):
        if "bot_settings" in statement.lower():
            self.setting_queries.append((statement, params))

    async def assert_saved_tutorials_untouched(self):
        self.assertNotIn("help_video", str(self.setting_queries))
        async with self.sessions() as db:
            for key, value in TUTORIALS.items():
                self.assertEqual((await db.get(BotSetting, key)).value, value)

    async def test_bot_help_command_and_both_menus_present_support_without_tutorials(self):
        for lang, title, contact_text in (
            ("uz", "Yordam bo‘limi", "Muammo bo‘lsa"),
            ("ru", "Раздел помощи", "Если возникла проблема"),
            ("tj", "Бахши ёрӣ", "Агар муаммо бошад"),
        ):
            async with self.sessions() as db:
                (await db.get(User, 1)).language = lang
                await db.commit()
            for surface in ("command", "reply-menu", "promo-menu"):
                with self.subTest(lang=lang, surface=surface):
                    message = SimpleNamespace(from_user=SimpleNamespace(id=77), answer=AsyncMock())
                    state = SimpleNamespace(update_data=AsyncMock(), clear=AsyncMock())
                    async with self.sessions() as db:
                        if surface == "command":
                            await commands.help_command_handler(message, state, db)
                        elif surface == "reply-menu":
                            await menu.handle_help_button(message, state, db)
                        else:
                            callback = SimpleNamespace(from_user=message.from_user, message=message,
                                                       data="promo:action:help", answer=AsyncMock())
                            await menu.handle_promo_action_callback(callback, state, db)
                    message.answer.assert_awaited_once()
                    args, kwargs = message.answer.await_args
                    self.assertIn(title, args[0])
                    self.assertIn(contact_text, args[0])
                    self.assertIn("https://t.me/qa_help_contact", args[0])
                    self.assertNotIn("example.invalid", args[0])
                    self.assertEqual(kwargs["reply_markup"].inline_keyboard[0][0].url,
                                     "https://t.me/qa_help_contact")
        await self.assert_saved_tutorials_untouched()

    async def test_bot_admin_contact_survives_old_video_callback_and_inflight_edit(self):
        async with self.sessions() as db:
            self.assertIn("https://t.me/qa_help_contact", await admin.help_settings_text(db))
            self.assertEqual(
                [button.callback_data for row in admin.help_settings_keyboard().inline_keyboard for button in row],
                ["adm:help_link:admin_contact", "adm:menu"],
            )
            state = SimpleNamespace(update_data=AsyncMock(), set_state=AsyncMock(), clear=AsyncMock(),
                                    get_data=AsyncMock(return_value={"admin_help_target": "course_hsk",
                                                                     "admin_help_lang": "uz"}))
            message = SimpleNamespace(from_user=SimpleNamespace(id=77), text="https://example.invalid/new")
            callback = SimpleNamespace(from_user=message.from_user, data="adm:help_link:course_hsk:uz",
                                       answer=AsyncMock())
            with (
                patch.object(admin, "_is_admin", return_value=True),
                patch.object(admin, "_edit_admin_flow_callback", new_callable=AsyncMock) as show_prompt,
                patch.object(admin, "_edit_admin_flow_message", new_callable=AsyncMock) as show_result,
                patch.object(admin, "delete_message_safely", new_callable=AsyncMock) as delete,
            ):
                await admin.admin_help_link_prompt(callback, state, db)
                self.assertTrue(callback.answer.await_args.kwargs["show_alert"])
                state.set_state.assert_not_awaited()
                show_prompt.assert_not_awaited()
                await admin.admin_help_link_handler(message, state, db)
                state.clear.assert_awaited_once()
                delete.assert_not_awaited()
                self.assertNotIn("example.invalid", show_result.await_args.args[2])
                callback.data = "adm:help_link:admin_contact"
                await admin.admin_help_link_prompt(callback, state, db)
                state.update_data.assert_awaited_once_with(admin_help_target="admin_contact")
                show_prompt.assert_awaited_once()
                state.get_data.return_value = {"admin_help_target": "admin_contact"}
                message.text = "@new_qa_contact"
                await admin.admin_help_link_handler(message, state, db)
            self.assertEqual((await db.get(BotSetting, ADMIN_CONTACT_KEY)).value, "@new_qa_contact")
        await self.assert_saved_tutorials_untouched()

    async def test_legacy_admin_http_returns_empty_video_list_and_refuses_cached_write(self):
        main = test_main_imports.MainModuleImportTests._import_main()
        token = test_main_imports.MainModuleImportTests.FAKE_TOKEN
        owner = {"X-Telegram-Init-Data": init_data(77, bot_token=token)}
        learner = {"X-Telegram-Init-Data": init_data(78, bot_token=token)}
        async with AsyncClient(transport=ASGITransport(app=main.app), base_url="https://hskai.app") as client:
            with (
                patch.object(main, "async_session_maker", self.sessions),
                patch("app.db.session.async_session_maker", self.sessions),
                patch.object(main.settings, "BOT_TOKEN", token),
                patch.object(main.settings, "ADMIN_IDS", "77"),
            ):
                payload = {"key": "course_hsk", "lang": "uz", "value": "https://example.invalid/new"}
                path = "/api/admin-miniapp/help/save"
                self.assertEqual((await client.post(path, json=payload)).status_code, 401)
                self.assertEqual((await client.post(path, json=payload, headers=learner)).status_code, 403)
                rejected = await client.post(path, json=payload, headers=owner)
                self.assertEqual(rejected.status_code, 400, rejected.text)
                self.assertEqual(rejected.json()["error"], "invalid_help_payload")
                response = await client.post("/api/admin-miniapp/management", json={}, headers=owner)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["help"],
                                 {"admin_contact": "https://t.me/qa_help_contact", "links": []})
                response = await client.post(path, json={"target": "admin_contact", "value": "@new_qa_contact"},
                                             headers=owner)
                self.assertEqual(response.status_code, 200, response.text)
        async with self.sessions() as db:
            self.assertEqual((await db.get(BotSetting, ADMIN_CONTACT_KEY)).value, "@new_qa_contact")
        await self.assert_saved_tutorials_untouched()
