from html import escape

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app.db.models.bot_feedback import BotFeedback
from app.db.models.user import User

from app.bot.fsm.feedback import FeedbackStates
from app.bot.keyboards.feedback import (
    LIKE_SUB_OPTIONS,
    PAID_OPTIONS,
    PAID_SUB_NEGATIVE,
    PAID_SUB_POSITIVE,
    admin_feedback_reply_cancel_keyboard,
    feedback_cancel_keyboard,
    feedback_dislike_keyboard,
    feedback_dislike_label,
    feedback_like_keyboard,
    feedback_like_label,
    feedback_like_sub_keyboard,
    feedback_paid_keyboard,
    feedback_paid_label,
    feedback_paid_sub_keyboard,
    feedback_sub_label,
    is_paid_positive,
)
from app.bot.utils.i18n import t
from app.config import settings
from app.repositories.bot_feedback_repo import BotFeedbackRepository
from app.services.admin_notify_service import AdminNotifyService
from app.services.bot_feedback_service import BotFeedbackService
from app.services.user_access_state_service import UserAccessStateService
from app.bot.utils.workflow_message import (
    delete_message_safely,
    edit_callback_workflow_message,
    edit_stored_workflow_message,
)


router = Router()
DISLIKE_DETAIL_REQUIRED_CODES = {"unclear", "pace"}
MAX_FEEDBACK_DETAIL_TEXT = 1000
MAX_ADMIN_REPLY_TEXT = 3000
_ADMIN_REPLY_CHAT_ID = "admin_feedback_reply_chat_id"
_ADMIN_REPLY_MSG_ID = "admin_feedback_reply_msg_id"


def _is_admin(user_id: int) -> bool:
    return user_id in settings.admin_id_list


def _parse_feedback_callback(data: str):
    parts = (data or "").split(":")
    if len(parts) < 3 or parts[0] != "fb":
        return None
    try:
        feedback_id = int(parts[1])
    except ValueError:
        return None
    return feedback_id, parts[2], parts[3:]


def _thanks_text(user, lang: str) -> str:
    key = "feedback_paid_thanks" if UserAccessStateService.is_paid(user) else "feedback_thanks"
    return t(key, lang)


def _paid_sub_question(parent: str, lang: str) -> str:
    key = (
        "feedback_paid_sub_positive_question"
        if is_paid_positive(parent)
        else "feedback_paid_sub_negative_question"
    )
    return t(key, lang)


def _combine_liked(feedback, sub_text: str) -> str:
    base = (feedback.liked_text or "").strip()
    return f"{base} → {sub_text}"[:1000] if base else sub_text[:1000]


async def _load_feedback_context(session, telegram_id: int, feedback_id: int):
    feedback_repo = BotFeedbackRepository(session)
    # The browser submit path locks User -> BotFeedback. Use the same order
    # for genuine Telegram callbacks and FSM text before checking or updating
    # any reward/status. This serializes responses on PostgreSQL, including
    # account linking, without trusting stale feedback.telegram_id metadata.
    user = (await session.execute(
        select(User).where(User.telegram_id == telegram_id)
        .with_for_update().execution_options(populate_existing=True)
    )).scalar_one_or_none()
    if user is None:
        return feedback_repo, None, None
    feedback = (await session.execute(
        select(BotFeedback).where(
            BotFeedback.id == feedback_id, BotFeedback.user_id == user.id,
        ).with_for_update().execution_options(populate_existing=True)
    )).scalar_one_or_none()
    if feedback is None:
        return feedback_repo, None, None
    return feedback_repo, feedback, user


async def _admin_feedback_reply_recipient(session, feedback):
    # PWA-created rows never fabricate a Telegram ID. Use the canonical
    # current owner after an explicit link, not an old transport snapshot.
    user = await session.get(User, feedback.user_id)
    return user if user is not None and user.telegram_id is not None else None


async def _edit_message(target, text: str, reply_markup=None) -> None:
    try:
        await target.edit_text(text, reply_markup=reply_markup, parse_mode="HTML")
    except Exception:
        await target.answer(text, reply_markup=reply_markup, parse_mode="HTML")


async def _edit_stored_message(
    message: Message,
    message_id: int,
    text: str,
    reply_markup=None,
    *,
    delete_input: bool = True,
) -> None:
    try:
        await message.bot.edit_message_text(
            chat_id=message.chat.id,
            message_id=message_id,
            text=text,
            reply_markup=reply_markup,
            parse_mode="HTML",
        )
    except Exception:
        sent = await message.answer(text, reply_markup=reply_markup, parse_mode="HTML")
        message_id = sent.message_id

    if delete_input:
        await delete_message_safely(message)


async def _edit_admin_reply_block(message: Message, state: FSMContext, text: str) -> None:
    await edit_stored_workflow_message(
        message,
        state,
        text,
        chat_id_key=_ADMIN_REPLY_CHAT_ID,
        message_id_key=_ADMIN_REPLY_MSG_ID,
    )


def _extract_dislike_detail(message: Message, lang: str):
    if message.text:
        text = (message.text or "").strip()
        if text and not text.startswith("/"):
            return text[:MAX_FEEDBACK_DETAIL_TEXT], None, None

    if message.photo:
        caption = (message.caption or "").strip()
        return (
            caption[:MAX_FEEDBACK_DETAIL_TEXT] or t("feedback_dislike_detail_screenshot_note", lang),
            message.photo[-1].file_id,
            "photo",
        )

    if message.document and (message.document.mime_type or "").startswith("image/"):
        caption = (message.caption or "").strip()
        return (
            caption[:MAX_FEEDBACK_DETAIL_TEXT] or t("feedback_dislike_detail_screenshot_note", lang),
            message.document.file_id,
            "document",
        )

    return None, None, None


@router.callback_query(F.data.startswith("fb:"))
async def feedback_callback_handler(callback: CallbackQuery, state: FSMContext, session):
    parsed = _parse_feedback_callback(callback.data or "")
    if not parsed:
        await callback.answer()
        return

    feedback_id, action, args = parsed
    code = args[0] if args else None
    feedback_repo, feedback, user = await _load_feedback_context(
        session,
        callback.from_user.id,
        feedback_id,
    )
    lang = user.language if user and user.language else "ru"

    if not feedback or not user:
        await callback.answer(t("feedback_not_found", lang), show_alert=True)
        return

    if feedback.status == "completed":
        await callback.answer(t("feedback_already_completed", lang), show_alert=True)
        return

    if action == "cancel_other":
        data = await state.get_data()
        field = data.get("field")
        parent = str(data.get("sub_parent") or "")
        await state.clear()
        if field == "paid_sub" and parent:
            await _edit_message(
                callback.message,
                _paid_sub_question(parent, lang),
                feedback_paid_sub_keyboard(feedback.id, parent, lang),
            )
        elif field == "liked_sub" and parent:
            await _edit_message(
                callback.message,
                t("feedback_like_sub_question", lang),
                feedback_like_sub_keyboard(feedback.id, parent, lang),
            )
        elif field in {"disliked", "disliked_detail"}:
            await _edit_message(
                callback.message,
                t("feedback_dislike_question", lang),
                feedback_dislike_keyboard(feedback.id, lang),
            )
        elif UserAccessStateService.is_paid(user):
            await _edit_message(
                callback.message,
                t("feedback_paid_question", lang),
                feedback_paid_keyboard(feedback.id, lang),
            )
        else:
            await _edit_message(
                callback.message,
                t("feedback_like_question", lang),
                feedback_like_keyboard(feedback.id, lang),
            )
        await callback.answer()
        return

    # ── Obunachi oqimi: "obuna arzidimi?" → aniqlashtiruvchi savol → rahmat ──
    if action == "paid" and code in PAID_OPTIONS:
        await feedback_repo.save_liked(
            feedback,
            f"paid_{code}",
            feedback_paid_label(code, lang),
        )
        await _edit_message(
            callback.message,
            _paid_sub_question(code, lang),
            feedback_paid_sub_keyboard(feedback.id, code, lang),
        )
        await session.commit()
        await callback.answer()
        return

    if action == "psub" and len(args) >= 2:
        parent, sub = args[0], args[1]
        allowed = PAID_SUB_POSITIVE if is_paid_positive(parent) else PAID_SUB_NEGATIVE
        if parent not in PAID_OPTIONS or sub not in allowed:
            await callback.answer()
            return

        if sub == "other":
            await state.set_state(FeedbackStates.waiting_other_text)
            await state.update_data(
                feedback_id=feedback.id,
                field="paid_sub",
                sub_parent=parent,
                message_id=callback.message.message_id,
            )
            await _edit_message(
                callback.message,
                t("feedback_sub_other_prompt", lang),
                feedback_cancel_keyboard(feedback.id, lang),
            )
            await callback.answer()
            return

        await feedback_repo.save_disliked(feedback, f"paid_{sub}", feedback_sub_label(sub, lang))
        await BotFeedbackService(session).finish_feedback(
            feedback, user, platform="telegram_bot",
        )
        await session.commit()
        await _edit_message(callback.message, _thanks_text(user, lang))
        await AdminNotifyService().notify_bot_feedback(
            bot=callback.bot,
            feedback=feedback,
            user=user,
            platform="telegram_bot",
        )
        await callback.answer()
        return

    if action == "like" and code:
        if code == "other":
            await state.set_state(FeedbackStates.waiting_other_text)
            await state.update_data(
                feedback_id=feedback.id,
                field="liked",
                message_id=callback.message.message_id,
            )
            await _edit_message(
                callback.message,
                t("feedback_other_like_prompt", lang),
                feedback_cancel_keyboard(feedback.id, lang),
            )
            await callback.answer()
            return

        await feedback_repo.save_liked(feedback, code, feedback_like_label(code, lang))
        if code in LIKE_SUB_OPTIONS:
            await _edit_message(
                callback.message,
                t("feedback_like_sub_question", lang),
                feedback_like_sub_keyboard(feedback.id, code, lang),
            )
        else:
            await _edit_message(
                callback.message,
                t("feedback_dislike_question", lang),
                feedback_dislike_keyboard(feedback.id, lang),
            )
        await session.commit()
        await callback.answer()
        return

    if action == "lsub" and len(args) >= 2:
        parent, sub = args[0], args[1]
        if parent not in LIKE_SUB_OPTIONS or sub not in LIKE_SUB_OPTIONS[parent]:
            await callback.answer()
            return

        if sub == "other":
            await state.set_state(FeedbackStates.waiting_other_text)
            await state.update_data(
                feedback_id=feedback.id,
                field="liked_sub",
                sub_parent=parent,
                message_id=callback.message.message_id,
            )
            await _edit_message(
                callback.message,
                t("feedback_sub_other_prompt", lang),
                feedback_cancel_keyboard(feedback.id, lang),
            )
            await callback.answer()
            return

        await feedback_repo.save_liked(
            feedback,
            parent,
            _combine_liked(feedback, feedback_sub_label(sub, lang)),
        )
        await _edit_message(
            callback.message,
            t("feedback_dislike_question", lang),
            feedback_dislike_keyboard(feedback.id, lang),
        )
        await session.commit()
        await callback.answer()
        return

    if action == "dislike" and code:
        if code == "other":
            await state.set_state(FeedbackStates.waiting_other_text)
            await state.update_data(
                feedback_id=feedback.id,
                field="disliked",
                message_id=callback.message.message_id,
            )
            await _edit_message(
                callback.message,
                t("feedback_other_dislike_prompt", lang),
                feedback_cancel_keyboard(feedback.id, lang),
            )
            await callback.answer()
            return

        if code in DISLIKE_DETAIL_REQUIRED_CODES:
            await state.set_state(FeedbackStates.waiting_dislike_detail)
            await state.update_data(
                feedback_id=feedback.id,
                field="disliked_detail",
                dislike_code=code,
                dislike_label=feedback_dislike_label(code, lang),
                message_id=callback.message.message_id,
            )
            await _edit_message(
                callback.message,
                t("feedback_dislike_detail_prompt", lang),
                feedback_cancel_keyboard(feedback.id, lang),
            )
            await callback.answer()
            return

        await feedback_repo.save_disliked(feedback, code, feedback_dislike_label(code, lang))
        await BotFeedbackService(session).finish_feedback(
            feedback, user, platform="telegram_bot",
        )
        await session.commit()
        await _edit_message(callback.message, _thanks_text(user, lang))
        await AdminNotifyService().notify_bot_feedback(
            bot=callback.bot,
            feedback=feedback,
            user=user,
            platform="telegram_bot",
        )
        await callback.answer()
        return

    await callback.answer()


@router.callback_query(F.data.startswith("admin_feedback:reply:"))
async def admin_feedback_reply_start(callback: CallbackQuery, state: FSMContext, session):
    if not _is_admin(callback.from_user.id):
        await callback.answer()
        return

    try:
        feedback_id = int((callback.data or "").split(":")[2])
    except (ValueError, IndexError):
        await callback.answer("Otziv ID noto'g'ri", show_alert=True)
        return

    feedback = await BotFeedbackRepository(session).get_by_id(feedback_id)
    if not feedback or feedback.status != "completed":
        await callback.answer("Otziv topilmadi yoki hali tugallanmagan", show_alert=True)
        return

    await state.clear()
    await state.set_state(FeedbackStates.waiting_admin_reply)
    await state.update_data(admin_feedback_id=feedback.id)
    await callback.answer()
    await edit_callback_workflow_message(
        callback,
        state,
        f"✍️ <b>Otziv #{feedback.id}</b> uchun userga yuboriladigan javob matnini yozing.",
        chat_id_key=_ADMIN_REPLY_CHAT_ID,
        message_id_key=_ADMIN_REPLY_MSG_ID,
        reply_markup=admin_feedback_reply_cancel_keyboard(feedback.id),
    )


@router.callback_query(F.data.startswith("admin_feedback:cancel:"))
async def admin_feedback_reply_cancel(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user.id):
        await callback.answer()
        return

    await state.clear()
    await callback.answer("Bekor qilindi")
    if callback.message:
        await callback.message.edit_text("❌ Javob yozish bekor qilindi.")


@router.message(StateFilter(FeedbackStates.waiting_admin_reply), F.text)
async def admin_feedback_reply_text_handler(message: Message, state: FSMContext, session):
    if not _is_admin(message.from_user.id):
        return

    text = (message.text or "").strip()
    if text.lower() in {"/cancel", "cancel", "bekor"}:
        await delete_message_safely(message)
        await _edit_admin_reply_block(message, state, "❌ Javob yozish bekor qilindi.")
        await state.clear()
        return

    if not text or text.startswith("/"):
        await delete_message_safely(message)
        await _edit_admin_reply_block(message, state, "Userga yuboriladigan oddiy matn yozing yoki /cancel yuboring.")
        return

    data = await state.get_data()
    feedback_id = int(data.get("admin_feedback_id") or 0)
    feedback_repo = BotFeedbackRepository(session)
    feedback = await feedback_repo.get_by_id(feedback_id)
    if not feedback:
        await delete_message_safely(message)
        await _edit_admin_reply_block(message, state, "Otziv topilmadi.")
        await state.clear()
        return

    user = await _admin_feedback_reply_recipient(session, feedback)
    if user is None:
        await delete_message_safely(message)
        await _edit_admin_reply_block(
            message, state, "❌ Userning Telegram akkaunti ulanmagan."
        )
        await state.clear()
        return
    lang = user.language if user.language else feedback.language or "ru"
    reply_text = text[:MAX_ADMIN_REPLY_TEXT]
    user_message = t(
        "feedback_admin_reply_user_message",
        lang,
        text=escape(reply_text),
    )

    try:
        await message.bot.send_message(
            chat_id=user.telegram_id,
            text=user_message,
            parse_mode="HTML",
        )
    except Exception:
        await delete_message_safely(message)
        await _edit_admin_reply_block(message, state, "❌ Javob userga yuborilmadi. Ehtimol user botni bloklagan.")
        await state.clear()
        return

    await feedback_repo.mark_admin_reply(
        feedback,
        admin_telegram_id=message.from_user.id,
        reply_text=reply_text,
    )
    await session.commit()
    await delete_message_safely(message)
    await _edit_admin_reply_block(message, state, "✅ Javob userga yuborildi.")
    await state.clear()


@router.message(StateFilter(FeedbackStates.waiting_admin_reply))
async def admin_feedback_reply_non_text_handler(message: Message, state: FSMContext, session):
    if not _is_admin(message.from_user.id):
        return

    await delete_message_safely(message)
    await _edit_admin_reply_block(message, state, "Faqat matn yuboring yoki /cancel bilan bekor qiling.")


@router.message(StateFilter(FeedbackStates.waiting_other_text), F.text)
async def feedback_other_text_handler(message: Message, state: FSMContext, session):
    data = await state.get_data()
    feedback_id = data.get("feedback_id")
    field = data.get("field")
    message_id = data.get("message_id")

    feedback_repo, feedback, user = await _load_feedback_context(
        session,
        message.from_user.id,
        int(feedback_id or 0),
    )
    lang = user.language if user and user.language else "ru"

    if not feedback or not user or feedback.status == "completed":
        await _edit_stored_message(
            message,
            int(message_id or message.message_id),
            t("feedback_not_found", lang),
        )
        await state.clear()
        return

    text = (message.text or "").strip()
    if not text:
        await _edit_stored_message(
            message,
            int(message_id or feedback.prompt_message_id or message.message_id),
            t("feedback_other_empty", lang),
            feedback_cancel_keyboard(feedback.id, lang),
        )
        return

    if field == "liked":
        await feedback_repo.save_liked(feedback, "other", text[:1000])
        await state.clear()
        await session.commit()
        await _edit_stored_message(
            message,
            int(message_id or feedback.prompt_message_id or message.message_id),
            t("feedback_dislike_question", lang),
            feedback_dislike_keyboard(feedback.id, lang),
        )
        return

    if field == "liked_sub":
        parent = str(data.get("sub_parent") or feedback.liked_code or "other")
        await feedback_repo.save_liked(feedback, parent, _combine_liked(feedback, text))
        await state.clear()
        await session.commit()
        await _edit_stored_message(
            message,
            int(message_id or feedback.prompt_message_id or message.message_id),
            t("feedback_dislike_question", lang),
            feedback_dislike_keyboard(feedback.id, lang),
        )
        return

    if field in {"disliked", "paid_sub"}:
        code = "paid_other" if field == "paid_sub" else "other"
        await feedback_repo.save_disliked(feedback, code, text[:1000])
        await BotFeedbackService(session).finish_feedback(
            feedback, user, platform="telegram_bot",
        )
        await state.clear()
        await session.commit()
        await _edit_stored_message(
            message,
            int(message_id or feedback.prompt_message_id or message.message_id),
            _thanks_text(user, lang),
        )
        await AdminNotifyService().notify_bot_feedback(
            bot=message.bot,
            feedback=feedback,
            user=user,
            platform="telegram_bot",
        )
        return

    await _edit_stored_message(
        message,
        int(message_id or feedback.prompt_message_id or message.message_id),
        t("feedback_not_found", lang),
    )
    await state.clear()


@router.message(StateFilter(FeedbackStates.waiting_dislike_detail))
async def feedback_dislike_detail_handler(message: Message, state: FSMContext, session):
    data = await state.get_data()
    feedback_id = data.get("feedback_id")
    message_id = data.get("message_id")
    dislike_code = data.get("dislike_code")
    dislike_label = data.get("dislike_label")

    feedback_repo, feedback, user = await _load_feedback_context(
        session,
        message.from_user.id,
        int(feedback_id or 0),
    )
    lang = user.language if user and user.language else "ru"

    if (
        not feedback
        or not user
        or feedback.status == "completed"
        or dislike_code not in DISLIKE_DETAIL_REQUIRED_CODES
    ):
        await _edit_stored_message(
            message,
            int(message_id or message.message_id),
            t("feedback_not_found", lang),
        )
        await state.clear()
        return

    detail_text, attachment_file_id, attachment_type = _extract_dislike_detail(message, lang)
    if not detail_text and not attachment_file_id:
        await _edit_stored_message(
            message,
            int(message_id or feedback.prompt_message_id or message.message_id),
            t("feedback_dislike_detail_required", lang),
            feedback_cancel_keyboard(feedback.id, lang),
        )
        return

    label = str(dislike_label or feedback_dislike_label(dislike_code, lang))
    disliked_text = f"{label}\n\nDetail: {detail_text or '-'}"
    await feedback_repo.save_disliked(
        feedback,
        dislike_code,
        disliked_text,
        attachment_file_id=attachment_file_id,
        attachment_type=attachment_type,
    )
    await BotFeedbackService(session).finish_feedback(
        feedback, user, platform="telegram_bot",
    )
    await state.clear()
    await session.commit()
    await _edit_stored_message(
        message,
        int(message_id or feedback.prompt_message_id or message.message_id),
        _thanks_text(user, lang),
        delete_input=attachment_file_id is None,
    )
    await AdminNotifyService().notify_bot_feedback(
        bot=message.bot,
        feedback=feedback,
        user=user,
        platform="telegram_bot",
    )


@router.message(StateFilter(FeedbackStates.waiting_other_text))
async def feedback_other_non_text_handler(message: Message, state: FSMContext, session):
    data = await state.get_data()
    user = await UserRepository(session).get_by_telegram_id(message.from_user.id)
    lang = user.language if user and user.language else "ru"
    feedback_id = int(data.get("feedback_id") or 0)
    await _edit_stored_message(
        message,
        int(data.get("message_id") or message.message_id),
        t("feedback_other_text_only", lang),
        feedback_cancel_keyboard(feedback_id, lang),
    )
