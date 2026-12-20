"""Shop challenges precede generic onboarding and never authorize by polling."""
from aiogram import F,Router
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardButton,InlineKeyboardMarkup
from app.bot.generated.bot_i18n import bot_message
from app.config import settings
from app.services.shop_customer_auth_service import ShopCustomerIssuer
from app.services.pwa_auth_service import PwaAuthError

router = Router()


def private_sender(event):
    message = getattr(event,"message",None) or event
    sender = getattr(event,"from_user",None)
    return bool(sender and message.chat.type == "private" and message.chat.id == sender.id
        and not getattr(message,"forward_origin",None) and not getattr(message,"via_bot",None))


def language(event):
    code = str(getattr(event.from_user,"language_code","") or "")
    return "ru" if code.startswith("ru") else "tj"


@router.message(CommandStart(deep_link=True),F.text.regexp(r"^/start(?:@\w+)?\s+shop_signin_[A-Za-z0-9_-]{43}\s*$"))
async def begin_shop_signin(message,state,session):
    if not private_sender(message):
        return
    lang = language(message)
    attempt = message.text.strip().split()[-1][len("shop_signin_"):]
    try:
        await ShopCustomerIssuer(session,settings).shop_telegram_challenge(attempt_id=attempt,
            telegram_id=message.from_user.id,chat_id=message.chat.id,private=True)
    except PwaAuthError:
        await message.answer(bot_message("shopCustomer.invalid",lang))
        return
    await state.clear()
    await message.answer(bot_message("shopCustomer.confirm",lang),reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=bot_message("shopCustomer.approve",lang),callback_data="shop_ok:"+attempt)]]))


@router.callback_query(F.data.regexp(r"^shop_ok:[A-Za-z0-9_-]{43}$"))
async def confirm_shop_signin(callback,session):
    if not private_sender(callback):
        await callback.answer()
        return
    lang = language(callback)
    try:
        destination = await ShopCustomerIssuer(session,settings).shop_telegram_challenge(
            attempt_id=callback.data.split(":",1)[1],telegram_id=callback.from_user.id,
            chat_id=callback.message.chat.id,private=True,approve=True)
        await session.commit()
    except PwaAuthError:
        await callback.answer(bot_message("shopCustomer.invalid",lang),show_alert=True)
        return
    await callback.message.edit_text(bot_message("shopCustomer.confirm",lang),reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=bot_message("shopCustomer.return",lang),url=destination)]]))
    await callback.answer()
