import re

from aiogram import F, Router
from aiogram.filters import CommandStart, CommandObject
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from app.bot.handlers.android_app import send_android_app
from app.bot.fsm.onboarding import OnboardingStates, QA_MODE_LEVEL_CHOICE_KEY
from app.bot.keyboards.course_miniapp import friend_miniapp_keyboard
from app.bot.keyboards.onboarding import (
    course_mode_entry_keyboard,
    daily_practice_check_keyboard,
    daily_practice_finish_keyboard,
    language_keyboard,
    trial_lesson_selection_keyboard,
)
from app.bot.utils.i18n import bot_locale_map, t
from app.bot.utils.menu_bar import send_menu_bar
from app.bot.utils.qa_entry import send_qa_entry
from app.config import settings
from app.repositories.referral_repo import ReferralRepository
from app.repositories.user_repo import UserRepository
from app.services.conversion_funnel_service import ConversionFunnelService
from app.services.course_engine_service import CourseEngineService
from app.services.course_friends_service import is_open as friends_open
from app.services.daily_practice_service import DailyPracticeService
from app.services.referral_service import (
    discount_platform_from_payload,
    normalize_referral_code,
)
from app.services.onboarding_service import (
    ONBOARDING_MODE_CHOICE_MODE,
    OnboardingService,
    onboarding_stage,
)


router = Router()

FRIEND_START_PREFIX = "fr_"


async def _open_friend(message: Message, state: FSMContext, session, user, code: str) -> bool:
    """A friend link opened by somebody who already studies here.

    Only opens "add friend" in the Mini App. It never attaches a referral,
    also when nobody invited this learner before.
    """
    if not friends_open(settings, user) or onboarding_stage(user) or not (user.language and user.level):
        return False
    await state.clear()
    await message.answer(
        t("bot.friends.openText", user.language), reply_markup=friend_miniapp_keyboard(user.language, code),
    )
    return True


async def _send_android_referral_apk(
    message: Message, session, user, payload: str | None,
) -> bool:
    """Send the APK only after this Telegram account has the invite owner."""
    if discount_platform_from_payload(payload) != "android":
        return False
    referrer = await UserRepository(session).get_by_referral_code(
        normalize_referral_code(payload)
    )
    referral = await ReferralRepository(session).get_by_invited_user_telegram_id(
        user.telegram_id
    )
    if (
        not referrer
        or not referral
        or (referral.referrer_user_id != referrer.id if referral.referrer_user_id is not None else referral.referrer_telegram_id != referrer.telegram_id)
        or referral.discount_platform != "android"
    ):
        return False

    if onboarding_stage(user) == "language":
        language_code = str(getattr(message.from_user, "language_code", "") or "").lower()
        if language_code.startswith("ru"):
            lang = "ru"
        elif language_code.startswith(("tg", "tj")):
            lang = "tj"
        else:
            lang = "uz"
    else:
        lang = str(getattr(user, "language", "") or "")
        if lang not in {"uz", "ru", "tj"}:
            lang = "uz"
    copy = bot_locale_map('inline.handlers.start.helper_send_android_referral_apk.copy1')
    await message.answer(copy[lang])
    sent = await send_android_app(
        message.bot,
        message.chat.id,
        user.telegram_id,
        session,
        source="android_referral_start",
        language=lang,
    )
    return sent

def _mode_choice_text(lang: str) -> str:
    texts = bot_locale_map('inline.handlers.start.helper_mode_choice_text.copy1')
    return texts.get(lang, texts["ru"])


def _course_level_candidates(level: str | None) -> tuple[str, ...]:
    normalized = (level or "").strip().lower()
    fallback_map = {
        "beginner": ("hsk1",),
        "hsk1": ("hsk1",),
        "hsk2": ("hsk2", "hsk1"),
        "hsk3": ("hsk3", "hsk2", "hsk1"),
        "hsk4": ("hsk4", "hsk3", "hsk2", "hsk1"),
    }
    return fallback_map.get(normalized, ("hsk1",))


async def _resolve_lessons_for_user_level(engine: CourseEngineService, level: str | None):
    candidates = _course_level_candidates(level)
    for candidate in candidates:
        lessons = await engine.lesson_repo.list_by_level(candidate)
        if lessons:
            return lessons, candidate
    return [], candidates[0]


def _lesson_choice_text(lang: str, level: str | None) -> str:
    label = (level or "HSK").upper()
    if label == "BEGINNER":
        label = "HSK1"
    texts = bot_locale_map('inline.handlers.start.helper_lesson_choice_text.dynamic1', label=label)
    return texts.get(lang, texts["ru"])




async def _start_trial_lesson(
    *,
    callback: CallbackQuery,
    state: FSMContext,
    session,
    lesson_id: int,
    show_menu: bool = False,
) -> None:
    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        pass

    await _start_lesson_for_user(
        telegram_id=callback.from_user.id,
        respond=callback.message.answer,
        state=state,
        session=session,
        lesson_id=lesson_id,
        source="trial_lesson_pick",
        show_menu=show_menu,
    )


async def _start_lesson_for_user(
    *,
    telegram_id: int,
    respond,
    state: FSMContext | None,
    session,
    lesson_id: int,
    source: str,
    show_menu: bool = False,
) -> bool:
    user_repo = UserRepository(session)
    engine = CourseEngineService(session)

    user = await user_repo.get_by_telegram_id(telegram_id)
    if not user:
        await respond(t("access_start_first", "ru"))
        return False

    lang = user.language if user.language else "ru"
    lesson = await engine.lesson_repo.get_by_id(lesson_id)
    if not lesson or lesson.level not in _course_level_candidates(user.level):
        await respond(t("course_lesson_not_unlocked", lang))
        return False

    user.voice_mode = "none"
    user.expiry_reminder_sent_at = None
    await session.flush()

    if state:
        await state.clear()

    from app.bot.handlers.course import send_course_miniapp_entry

    await send_course_miniapp_entry(
        session=session,
        telegram_id=telegram_id,
        respond=respond,
        state=state,
        source=source,
        level=getattr(lesson, "level", None),
        lesson=getattr(lesson, "lesson_order", None),
    )
    return True


async def _start_first_available_course_lesson(
    *,
    telegram_id: int,
    respond,
    state: FSMContext | None,
    session,
    source: str,
    show_menu: bool = False,
) -> bool:
    user = await UserRepository(session).get_by_telegram_id(telegram_id)
    lang = user.language if user and user.language else "ru"
    engine = CourseEngineService(session)
    lessons, _ = await _resolve_lessons_for_user_level(engine, user.level if user else None)
    if not lessons:
        await respond(t("course_no_lessons_available", lang))
        return False

    return await _start_lesson_for_user(
        telegram_id=telegram_id,
        respond=respond,
        state=state,
        session=session,
        lesson_id=lessons[0].id,
        source=source,
        show_menu=show_menu,
    )


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    session,
    command: CommandObject,
):
    start_payload = command.args.strip() if command and command.args else None
    # Fail closed even for malformed Shop challenges; never fall through into
    # referral/learning onboarding or messaging pairing.
    if start_payload and start_payload.startswith("shop_"):
        from app.bot.handlers.shop_auth import begin_shop_signin
        if re.fullmatch(r"shop_signin_[A-Za-z0-9_-]{43}",start_payload):
            await begin_shop_signin(message,state,session)
        return
    if start_payload and start_payload.startswith(FRIEND_START_PREFIX):
        code = re.fullmatch(r"fr_([0-9a-f]{8})", start_payload)
        known = await UserRepository(session).get_by_telegram_id(message.from_user.id)
        if code and known is not None and await _open_friend(message, state, session, known, code.group(1)):
            return
        # Only a new account can become a referral through a friend link.
        start_payload = code.group(1) if code and known is None else None
    if not start_payload and await UserRepository(session).get_by_telegram_id(message.from_user.id) is None:
        if str(message.chat.type) != "private" or message.chat.id != message.from_user.id:
            return
        onboarding_msg = await message.answer(t("choose_language","tj"),reply_markup=language_keyboard())
        await state.update_data(onboarding_message_id=onboarding_msg.message_id)
        await state.set_state(OnboardingStates.choosing_language)
        return
    service = OnboardingService(session)
    first_name = message.from_user.first_name if message.from_user and message.from_user.first_name else "Friend"

    website_apk = re.fullmatch(
        r"apk_web(?:_(ra|rt)_([0-9a-f]{8}))?", start_payload or ""
    )
    # Preserve an existing invitation while delivering the APK from the
    # website fallback. Only these explicit payloads trigger a file send.
    if website_apk and website_apk.group(2):
        referral_code = (
            ("ra_" if website_apk.group(1) == "ra" else "")
            + website_apk.group(2)
        )
    else:
        referral_code = None if website_apk else start_payload

    user, created = await service.get_or_create_user(
        telegram_id=message.from_user.id,
        full_name=message.from_user.full_name if message.from_user else None,
        username=message.from_user.username if message.from_user else None,
        referral_code=referral_code,
        bot=message.bot,
    )

    await state.clear()

    if website_apk:
        await send_android_app(
            message.bot,
            message.chat.id,
            message.from_user.id,
            session,
            source="website_social_fallback",
        )
        return

    if await _send_android_referral_apk(message, session, user, referral_code):
        return

    stage = onboarding_stage(user)
    if not created and stage == "mode":
        lang = user.language if user and user.language else "ru"
        await message.answer(
            _mode_choice_text(lang),
            reply_markup=course_mode_entry_keyboard(lang),
            parse_mode="HTML",
        )
        return

    if not created and not stage and user.language and user.level:
        if getattr(user, "learning_mode", "qa") == "course":
            from app.bot.handlers.course import send_course_miniapp_entry

            # Kurs kartasi rasm + inline tugma bilan ketadi, unga reply
            # keyboard biriktirib bo'lmaydi. `/start` — userning ochiq
            # harakati, shuning uchun menyu har safar tiklanadi (once=False).
            await send_menu_bar(
                session=session,
                user=user,
                respond=message.answer,
                lang=user.language,
            )
            await send_course_miniapp_entry(
                session=session,
                telegram_id=message.from_user.id,
                respond=message.answer,
                state=state,
                source="start_course_migration",
            )
        else:
            await send_qa_entry(
                session=session,
                user=user,
                respond=message.answer,
                lang=user.language,
            )
        return

    onboarding_msg = await message.answer(
        f"{t('welcome', user.language, name=first_name)}\n\n{t('choose_language', user.language)}",
        reply_markup=language_keyboard(),
    )

    await state.update_data(
        onboarding_message_id=onboarding_msg.message_id,
    )
    await state.set_state(OnboardingStates.choosing_language)


@router.callback_query(OnboardingStates.choosing_language, F.data.in_({"lang:uz", "lang:ru", "lang:tj"}))
async def process_language(callback: CallbackQuery, state: FSMContext, session):
    if callback.data not in {"lang:uz", "lang:ru", "lang:tj"}:
        await callback.answer()
        return
    lang = callback.data.split(":")[1]

    service = OnboardingService(session)

    user, _ = await service.get_or_create_user(
        telegram_id=callback.from_user.id,
        full_name=callback.from_user.full_name if callback.from_user else None,
        username=callback.from_user.username if callback.from_user else None,
    )
    user.language = lang
    user.learning_mode = ONBOARDING_MODE_CHOICE_MODE
    await session.commit()

    await callback.answer()

    data = await state.get_data()
    onboarding_message_id = data.get("onboarding_message_id")

    try:
        if onboarding_message_id:
            await callback.bot.edit_message_text(
                chat_id=callback.message.chat.id,
                message_id=onboarding_message_id,
                text=_mode_choice_text(lang),
                reply_markup=course_mode_entry_keyboard(lang),
                parse_mode="HTML",
            )
    except Exception:
        await callback.message.answer(
            _mode_choice_text(lang),
            reply_markup=course_mode_entry_keyboard(lang),
            parse_mode="HTML",
        )

    await state.clear()




# All and only values emitted by the course/QA onboarding level keyboards.
# Never interpret a stale language/mode button as a course level.
ONBOARDING_LEVEL_CALLBACKS = frozenset({
    "level:beginner", "level:hsk1", "level:hsk2", "level:hsk3", "level:hsk4",
    "level:nhsk1", "level:nhsk2", "level:nhsk3",
})


@router.callback_query(OnboardingStates.choosing_level, F.data.in_(ONBOARDING_LEVEL_CALLBACKS))
async def process_level(callback: CallbackQuery, state: FSMContext, session):
    if callback.data not in ONBOARDING_LEVEL_CALLBACKS:
        await callback.answer()
        return
    level = callback.data.split(":", 1)[1]
    data = await state.get_data()
    is_qa_mode_level_choice = bool(data.get(QA_MODE_LEVEL_CHOICE_KEY))

    service = OnboardingService(session)

    user, _ = await service.get_or_create_user(
        telegram_id=callback.from_user.id,
        full_name=callback.from_user.full_name if callback.from_user else None,
        username=callback.from_user.username if callback.from_user else None,
    )
    user.level = level
    user.learning_mode = "qa"
    user.voice_mode = "none"
    user.expiry_reminder_sent_at = None
    await session.commit()

    await callback.answer()
    if is_qa_mode_level_choice:
        lang = user.language if user.language else "ru"
        await state.clear()
        try:
            await callback.message.edit_text(
                t("free_mode_info", lang),
                parse_mode="HTML",
            )
        except Exception:
            await callback.message.answer(
                t("free_mode_info", lang),
                parse_mode="HTML",
            )
        await send_qa_entry(
            session=session,
            user=user,
            respond=callback.message.answer,
            lang=lang,
        )
        return

    try:
        await callback.message.delete()
    except Exception:
        pass

    await _start_first_available_course_lesson(
        telegram_id=callback.from_user.id,
        respond=callback.message.answer,
        state=state,
        session=session,
        source="onboarding_first_lesson",
    )


@router.callback_query(F.data == "daily_practice:start")
async def daily_practice_start(callback: CallbackQuery, state: FSMContext, session):
    user = await UserRepository(session).get_by_telegram_id(callback.from_user.id)
    lang = user.language if user and user.language else "ru"
    if not user:
        await callback.answer()
        await callback.message.answer(t("access_start_first", lang))
        return

    service = DailyPracticeService(session)
    await service.mark_started(user)
    await session.commit()

    await callback.answer()
    try:
        await callback.message.edit_text(
            service.practice_text(user, lang),
            reply_markup=daily_practice_check_keyboard(lang),
            parse_mode="HTML",
        )
    except Exception:
        await callback.message.answer(
            service.practice_text(user, lang),
            reply_markup=daily_practice_check_keyboard(lang),
            parse_mode="HTML",
        )
    await state.set_state(OnboardingStates.daily_practice)


@router.callback_query(F.data == "daily_practice:complete")
async def daily_practice_complete(callback: CallbackQuery, state: FSMContext, session):
    user = await UserRepository(session).get_by_telegram_id(callback.from_user.id)
    lang = user.language if user and user.language else "ru"
    if not user:
        await callback.answer()
        await callback.message.answer(t("access_start_first", lang))
        return

    service = DailyPracticeService(session)
    if not getattr(user, "daily_practice_started_at", None):
        await service.mark_started(user)
    await service.mark_completed(user)
    user.learning_mode = "qa"
    user.voice_mode = "none"
    if user.payment_status != "approved" and user.status != "blocked":
        user.status = "trial"
        user.start_date = None
        user.end_date = None
    await session.commit()
    await ConversionFunnelService().record(
        event_name="course_cta_seen",
        user=user,
        source="daily_practice_completion",
    )

    await callback.answer()
    try:
        await callback.message.edit_text(
            service.completion_text(user, lang),
            reply_markup=daily_practice_finish_keyboard(lang),
            parse_mode="HTML",
        )
    except Exception:
        await callback.message.answer(
            service.completion_text(user, lang),
            reply_markup=daily_practice_finish_keyboard(lang),
            parse_mode="HTML",
        )
    await state.clear()


@router.callback_query(F.data == "daily_practice:course")
async def daily_practice_course(callback: CallbackQuery, state: FSMContext, session):
    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        pass
    await _start_first_available_course_lesson(
        telegram_id=callback.from_user.id,
        respond=callback.message.answer,
        state=state,
        session=session,
        source="daily_practice_course",
    )


@router.callback_query(OnboardingStates.choosing_trial_lesson, F.data == "trial_lesson:first")
async def process_trial_first_lesson(callback: CallbackQuery, state: FSMContext, session):
    user = await UserRepository(session).get_by_telegram_id(callback.from_user.id)
    lang = user.language if user and user.language else "ru"
    engine = CourseEngineService(session)
    lessons, _ = await _resolve_lessons_for_user_level(engine, user.level if user else None)
    if not lessons:
        await callback.answer()
        await callback.message.answer(t("course_no_lessons_available", lang))
        return

    await _start_trial_lesson(
        callback=callback,
        state=state,
        session=session,
        lesson_id=lessons[0].id,
    )


@router.callback_query(OnboardingStates.choosing_trial_lesson, F.data == "trial_lesson:choose")
async def process_trial_lesson_choose(callback: CallbackQuery, state: FSMContext, session):
    user = await UserRepository(session).get_by_telegram_id(callback.from_user.id)
    lang = user.language if user and user.language else "ru"
    engine = CourseEngineService(session)
    lessons, resolved_level = await _resolve_lessons_for_user_level(engine, user.level if user else None)
    if not lessons:
        await callback.answer()
        await callback.message.answer(t("course_no_lessons_available", lang))
        return

    await state.update_data(trial_lesson_level=resolved_level)
    await callback.answer()
    await callback.message.edit_text(
        _lesson_choice_text(lang, resolved_level),
        reply_markup=trial_lesson_selection_keyboard(lessons, page=0, lang=lang),
        parse_mode="HTML",
    )


@router.callback_query(OnboardingStates.choosing_trial_lesson, F.data.startswith("trial_lesson:page:"))
async def process_trial_lesson_page(callback: CallbackQuery, state: FSMContext, session):
    user = await UserRepository(session).get_by_telegram_id(callback.from_user.id)
    lang = user.language if user and user.language else "ru"
    try:
        page = int(callback.data.split(":")[-1])
    except Exception:
        page = 0

    engine = CourseEngineService(session)
    lessons, resolved_level = await _resolve_lessons_for_user_level(engine, user.level if user else None)
    await callback.answer()
    await callback.message.edit_text(
        _lesson_choice_text(lang, resolved_level),
        reply_markup=trial_lesson_selection_keyboard(lessons, page=page, lang=lang),
        parse_mode="HTML",
    )


@router.callback_query(OnboardingStates.choosing_trial_lesson, F.data.startswith("trial_lesson:pick:"))
async def process_trial_lesson_pick(callback: CallbackQuery, state: FSMContext, session):
    try:
        lesson_id = int(callback.data.split(":")[-1])
    except Exception:
        await callback.answer()
        return

    await _start_trial_lesson(
        callback=callback,
        state=state,
        session=session,
        lesson_id=lesson_id,
    )
