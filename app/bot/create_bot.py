from app.db.session import async_session_maker
from app.bot.middlewares.blocked_user import BlockedUserMiddleware
from app.bot.middlewares.cleanup import CommandCleanupMiddleware
from app.bot.middlewares.db import DBSessionMiddleware
from app.bot.middlewares.required_channel import RequiredChannelMiddleware
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from app.db.session import init_db

from app.bot.handlers.shop_auth import router as shop_auth_router
from app.bot.handlers.start import router as start_router
from app.bot.handlers.account_deletion import router as account_deletion_router
from app.bot.handlers.desktop_auth import router as desktop_auth_router
from app.bot.handlers.admin_pwa import router as admin_pwa_router
from app.bot.handlers.required_channel import router as required_channel_router
from app.bot.handlers.commands import router as commands_router
from app.bot.handlers.referral import router as referral_router
from app.bot.handlers.subscription import router as subscription_router
from app.bot.handlers.menu import router as menu_router
from app.bot.handlers.payments import router as payments_router
from app.bot.handlers.admin_payments import router as admin_payments_router
from app.bot.handlers.admin_broadcast import router as admin_broadcast_router
from app.bot.handlers.admin_ads import router as admin_ads_router
from app.bot.handlers.release_feedback import router as release_feedback_router
from app.bot.handlers.admin_discount import router as admin_discount_router
from app.bot.handlers.feedback import router as feedback_router
from app.bot.handlers.subscription_churn import router as subscription_churn_router
from app.bot.handlers.messages import router as messages_router
from app.bot.handlers.course import router as course_router
from app.bot.handlers.admin import router as admin_router
from app.bot.handlers.admin_audio import router as admin_audio_router
from app.bot.handlers.admin_android import router as admin_android_router
from app.bot.handlers.android_app import router as android_app_router
from app.bot.handlers.partner import router as partner_router
from app.bot.handlers.admin_partner import router as admin_partner_router
from app.bot.handlers.challenge import router as challenge_router
from app.bot.handlers.bot_membership import router as bot_membership_router


def create_bot(settings):
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher(storage=MemoryStorage())

    dp.message.outer_middleware(CommandCleanupMiddleware())
    dp.message.middleware(DBSessionMiddleware(async_session_maker))
    dp.callback_query.middleware(DBSessionMiddleware(async_session_maker))
    # Bloklangan foydalanuvchi hech qaysi handlerga yetib bormasin —
    # majburiy kanal tekshiruvidan ham oldin to'xtatiladi.
    dp.message.middleware(BlockedUserMiddleware(async_session_maker))
    dp.callback_query.middleware(BlockedUserMiddleware(async_session_maker))
    dp.message.middleware(RequiredChannelMiddleware(async_session_maker))
    dp.callback_query.middleware(RequiredChannelMiddleware(async_session_maker))

    # Telegram emits my_chat_member when a private user blocks/unblocks the bot.
    dp.include_router(bot_membership_router)
    dp.include_router(required_channel_router)
    # Browser admin challenge and native deep links precede generic /start.
    dp.include_router(shop_auth_router)
    dp.include_router(admin_pwa_router)
    dp.include_router(desktop_auth_router)
    dp.include_router(account_deletion_router)  # dedicated /start link before generic onboarding
    dp.include_router(start_router)
    dp.include_router(commands_router)
    dp.include_router(admin_discount_router)
    dp.include_router(admin_broadcast_router)
    dp.include_router(admin_ads_router)
    dp.include_router(release_feedback_router)
    dp.include_router(admin_audio_router)   # admin FSM flows must stay before generic text/photo handlers
    dp.include_router(admin_android_router)  # same reason: the APK upload step reads a raw document
    dp.include_router(admin_partner_router)
    dp.include_router(feedback_router)
    dp.include_router(subscription_churn_router)
    dp.include_router(partner_router)
    dp.include_router(challenge_router)
    dp.include_router(referral_router)
    dp.include_router(subscription_router)
    dp.include_router(menu_router)
    dp.include_router(payments_router)
    dp.include_router(admin_payments_router)
    dp.include_router(android_app_router)
    dp.include_router(course_router)
    dp.include_router(admin_router)
    dp.include_router(messages_router)

    return bot, dp

import asyncio
from app.config import settings


async def main():
    await init_db()
    bot, dp = create_bot(settings)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
