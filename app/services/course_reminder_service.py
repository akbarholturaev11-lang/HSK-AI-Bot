from datetime import datetime, timezone, timedelta

from aiogram import Bot
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.course_progress import CourseProgress
from app.db.models.user import User
from app.bot.utils.i18n import t
from app.services.bot_block_status_service import BotBlockStatusService
from app.services.course_progress_summary_service import CourseProgressSummaryService
from app.services.notification_i18n import notification_message

# Mini App telefondan aniqlagan zona /api/v3/map?tz= orqali keladi va
# progress.reminder_tz_offset ga yoziladi. Mini App hali ochilmagan bo'lsa
# modeldagi standart (UTC+5) ishlaydi.
DEFAULT_REMINDER_TZ_OFFSET = 5


def reminder_tz_offset(progress) -> int:
    # UTC+0 ham haqiqiy zona — `or` bilan yozib bo'lmaydi, 0 falsy.
    value = getattr(progress, "reminder_tz_offset", None)
    if value is None:
        return DEFAULT_REMINDER_TZ_OFFSET
    try:
        return int(value)
    except (TypeError, ValueError):
        return DEFAULT_REMINDER_TZ_OFFSET


def reminder_tz_label(progress) -> str:
    return f"UTC{reminder_tz_offset(progress):+d}"


def _reminder_keyboard(lang: str):
    labels = {
        "uz": "📖 Darsni davom ettirish",
        "ru": "📖 Продолжить урок",
        "tj": "📖 Идома додани дарс",
    }
    builder = InlineKeyboardBuilder()
    builder.button(
        text=notification_message("reminder.courseContinue", lang, labels.get(lang, labels["ru"])),
        callback_data="course:continue",
    )
    return builder.as_markup()


class CourseReminderService:
    """Weekly progress report. D38: the legacy daily course reminder is gone;
    Smart is the only study reminder."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def send_weekly_progress_reports(self, bot: Bot) -> None:
        now_utc = datetime.now(timezone.utc)
        # reminder_tz_offset is in whole hours, so the minute is invariant.
        if now_utc.minute > 2:
            return

        result = await self.session.execute(
            select(CourseProgress, User)
            .join(User, CourseProgress.user_id == User.id)
            .where(CourseProgress.completed_lessons_count > 0)
            .where(User.status == "active")
            .where(User.telegram_id > 0)
        )
        rows = result.all()
        summary_service = CourseProgressSummaryService(self.session)

        for progress, user in rows:
            if BotBlockStatusService.is_bot_blocked(user):
                continue
            tz_offset = reminder_tz_offset(progress)
            local_now = now_utc + timedelta(hours=tz_offset)

            if local_now.weekday() != 0:
                continue
            if not (9 * 60 <= local_now.hour * 60 + local_now.minute <= 9 * 60 + 2):
                continue

            if progress.last_weekly_progress_sent_at:
                last_local = progress.last_weekly_progress_sent_at + timedelta(hours=tz_offset)
                if last_local.isocalendar()[:2] == local_now.isocalendar()[:2]:
                    continue

            baseline = getattr(progress, "weekly_progress_baseline_lessons_count", 0) or 0
            summary = await summary_service.summarize_completed_range(
                progress,
                start_after=baseline,
            )

            if summary["lessons"] <= 0 and baseline > 0:
                continue

            lang = user.language if user.language else "ru"
            total_lessons = getattr(progress, "completed_lessons_count", 0) or 0

            try:
                await bot.send_message(
                    chat_id=user.telegram_id,
                    text=t(
                        "course_weekly_progress_text",
                        lang,
                        lessons=summary["lessons"],
                        vocab=summary["vocab"],
                        dialogues=summary["dialogues"],
                        total_lessons=total_lessons,
                    ),
                    reply_markup=_reminder_keyboard(lang),
                    parse_mode="HTML",
                )
                await BotBlockStatusService(self.session).handle_send_success(user, reason="course_weekly_progress")
                progress.last_weekly_progress_sent_at = now_utc
                progress.weekly_progress_baseline_lessons_count = total_lessons
                print(f"CourseReminderService: sent weekly progress to {user.telegram_id}")
            except Exception as e:
                print(f"CourseReminderService: failed weekly progress for {user.telegram_id}: {e}")
                await BotBlockStatusService(self.session).handle_send_exception(
                    user.telegram_id, e, reason="course_weekly_progress"
                )

        await self.session.commit()
