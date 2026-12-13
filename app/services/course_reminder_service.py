from datetime import datetime, timezone, timedelta

from aiogram import Bot
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import extract, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.course_progress import CourseProgress
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.user import User
from app.bot.utils.i18n import t
from app.services.bot_block_status_service import BotBlockStatusService
from app.services.course_notification_service import CourseNotificationService
from app.services.course_progress_summary_service import CourseProgressSummaryService
from app.services.notification_i18n import notification_message

D1_RECOVERY_EXPERIMENT = "d1_recovery_v1"
D1_RECOVERY_ASSIGNED_EVENT = "d1_recovery_assigned"
D1_RECOVERY_HOLDOUT_HOURS = 48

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
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _active_d1_holdout_ids(self, now: datetime) -> set[int]:
        rows = (
            await self.session.execute(
                select(CourseMiniAppEvent.telegram_id)
                .where(
                    CourseMiniAppEvent.event_name == D1_RECOVERY_ASSIGNED_EVENT,
                    CourseMiniAppEvent.source == D1_RECOVERY_EXPERIMENT,
                    CourseMiniAppEvent.created_at >= now - timedelta(hours=D1_RECOVERY_HOLDOUT_HOURS),
                )
                .group_by(CourseMiniAppEvent.telegram_id)
            )
        ).all()
        return {int(row.telegram_id) for row in rows if row.telegram_id}

    async def _build_reminder_text(
        self, progress: CourseProgress, lang: str
    ) -> tuple[str, dict[str, object]]:
        """Return the rendered reminder and the arguments that produced it.

        The arguments travel with the stored notification so the in-app feed can
        be rebuilt if the learner later switches the app to another language.
        """
        summary = await CourseProgressSummaryService(self.session).summarize_last_completed_lesson(progress)
        params: dict[str, object] = {
            "template": "course_reminder_text",
            "vocab": summary["vocab"],
            "dialogues": summary["dialogues"],
        }
        return t(
            "course_reminder_text",
            lang,
            vocab=summary["vocab"],
            dialogues=summary["dialogues"],
        ), params

    async def send_due_reminders(self, bot: Bot) -> None:
        now_utc = datetime.now(timezone.utc)

        result = await self.session.execute(
            select(CourseProgress, User)
            .join(User, CourseProgress.user_id == User.id)
            .where(CourseProgress.reminder_enabled.is_(True))
            .where(CourseProgress.reminder_time.isnot(None))
            # Whole-hour offsets preserve minutes. Retain the local date
            # and hour checks below, including the midnight boundary.
            .where(extract("minute", CourseProgress.reminder_time).in_(
                [(now_utc.minute - delta) % 60 for delta in range(3)]
            ))
            .where(User.status == "active")
            .where(User.telegram_id > 0)
        )
        rows = result.all()
        if not rows:
            return
        d1_holdout_ids = await self._active_d1_holdout_ids(now_utc)

        for progress, user in rows:
            if BotBlockStatusService.is_bot_blocked(user):
                continue
            if int(user.telegram_id) in d1_holdout_ids:
                continue
            if not progress.reminder_time:
                continue

            tz_offset = reminder_tz_offset(progress)
            local_now = now_utc + timedelta(hours=tz_offset)

            # Vaqtni moslashtirish (soat va daqiqa, ±2 daqiqa oynasi)
            rt = progress.reminder_time
            now_mins = local_now.hour * 60 + local_now.minute
            rem_mins = rt.hour * 60 + rt.minute
            if not (0 <= now_mins - rem_mins <= 2):
                continue

            # Bugun allaqachon yuborilganmi?
            if progress.last_reminder_sent_at:
                last_local = progress.last_reminder_sent_at + timedelta(hours=tz_offset)
                if last_local.date() == local_now.date():
                    continue

            lang = user.language if user.language else "ru"
            text, reminder_params = await self._build_reminder_text(progress, lang)
            from app.services.smart_reminder_lifecycle import SmartReminderLifecycleService
            if await SmartReminderLifecycleService(self.session).legacy_send_veto(user.id, "telegram"):
                continue
            try:
                await bot.send_message(
                    chat_id=user.telegram_id,
                    text=text,
                    reply_markup=_reminder_keyboard(lang),
                    parse_mode="HTML",
                )
                await CourseNotificationService(self.session).record_from_text(
                    user,
                    key="lesson_time",
                    lang=lang,
                    text=text,
                    action="course",
                    source="course_reminder",
                    dedupe_key=f"lesson_time:{local_now.date().isoformat()}",
                    params=reminder_params,
                )
                await BotBlockStatusService(self.session).handle_send_success(user, reason="course_reminder")
                progress.last_reminder_sent_at = now_utc
                print(f"CourseReminderService: sent reminder to {user.telegram_id}")
            except Exception as e:
                print(f"CourseReminderService: failed to notify {user.telegram_id}: {e}")
                await BotBlockStatusService(self.session).handle_send_exception(
                    user.telegram_id, e, reason="course_reminder"
                )

        await self.session.commit()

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
