from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from aiogram import Bot
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.utils.course_miniapp import course_study_miniapp_url
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.services.bot_block_status_service import BotBlockStatusService
from app.services.account_identity import actual_telegram_id
from app.services.course_notification_service import (
    CourseNotificationService,
    local_day_dedupe,
    notification_copy,
)
from app.services.course_gamification_service import CourseGamificationService
from app.services.learner_age import public_identity
from app.services.notification_i18n import notification_message
from app.services.notification_template_service import (
    CAPTION_MAX,
    KEY_OVERTAKEN,
    NotificationTemplateService,
)

# On-disk root for admin-uploaded reminder media (see /uploads/notifications route).
MEDIA_ROOT = "app/static/uploads/notifications"

# Fallback when a profile has no saved timezone. Saved Mini App offsets come
# from the user's device and must be respected, including real UTC (0).
DEFAULT_OFFSET_MIN = 5 * 60  # UTC+5

# D38: the D1 recovery sender is gone. Smart's coordination and baseline still
# read assignments recorded before; their holdout simply runs out.
D1_RECOVERY_EXPERIMENT = "d1_recovery_v1"
D1_RECOVERY_ASSIGNED_EVENT = "d1_recovery_assigned"
D1_RECOVERY_HOLDOUT = timedelta(hours=48)


def _canonical_band(level: str | None) -> str:
    n = (level or "").strip().lower()
    if n in ("hsk1", "hsk2", "hsk3", "hsk4"):
        return n
    if n == "beginner":
        return "hsk1"
    return "hsk1"


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _button(
    lang: str,
    *,
    level: str | None = None,
    lesson: int | None = None,
    source: str = "motivation_reminder",
    autostart: bool = False,
):
    # Tugma to'g'ridan-to'g'ri foydalanuvchining joriy darsiga olib boradi
    # (xarita emas). Dars aniqlanmasa, kurs xaritasi ochiladi.
    if source == D1_RECOVERY_EXPERIMENT:
        message_key = "reminder.returnLesson"
        labels = {
            "uz": "▶️ Darsga qaytish",
            "ru": "▶️ Вернуться к уроку",
            "tj": "▶️ Ба дарс баргаштан",
        }
    elif lesson and lesson > 1:
        message_key = "reminder.continueLessonNumber"
        labels = {
            "uz": f"▶️ Davom etish · {lesson}-dars",
            "ru": f"▶️ Продолжить · урок {lesson}",
            "tj": f"▶️ Идома · дарси {lesson}",
        }
    else:
        message_key = "reminder.continueLesson"
        labels = {
            "uz": "▶️ Darsni davom ettirish",
            "ru": "▶️ Продолжить урок",
            "tj": "▶️ Идомаи дарс",
        }
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=notification_message(
                        message_key, lang, labels.get(lang, labels["ru"]), lesson=lesson
                    ),
                    web_app=WebAppInfo(
                        url=course_study_miniapp_url(
                            lang=lang,
                            level=level,
                            lesson=lesson,
                            tab="course",
                            source=source,
                            autostart=autostart,
                        )
                    ),
                )
            ]
        ]
    )


class MotivationReminderService:
    """Sends motivational reminders for rating, unfinished lessons, goals and streaks.

    All reminders are gated to at most once per user per local day and pull their
    text/media from admin-editable templates. Triggers are computed from real
    Mini App data (XP leaderboard, last_activity_date, current_streak).
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.templates = NotificationTemplateService(session)

    @staticmethod
    def _local_now(offset_minutes: int, now: datetime) -> datetime:
        return now + timedelta(minutes=max(-720, min(840, int(offset_minutes or 0))))

    @staticmethod
    def _profile_offset(profile) -> int:
        raw = getattr(profile, "timezone_offset_minutes", None)
        if raw is None:
            raw = DEFAULT_OFFSET_MIN
        try:
            offset = int(raw)
        except (TypeError, ValueError):
            offset = DEFAULT_OFFSET_MIN
        return max(-720, min(840, offset))

    @staticmethod
    def _xp_gap_to_above(above_weekly_xp: int, my_weekly_xp: int) -> int:
        return max(1, int(above_weekly_xp or 0) - int(my_weekly_xp or 0))

    async def send_due_reminders(self, bot: Bot) -> None:
        now = datetime.now(timezone.utc)

        # One query: recently active, reachable users that have a Mini App profile.
        # Course Mini App reminders are a learning loop, not a paid-only feature:
        # trial/free/expired users can still use the limited course surfaces.
        rows = (
            await self.session.execute(
                select(CourseMiniAppProfile, User)
                .join(User, CourseMiniAppProfile.user_id == User.id)
                .where(User.status != "blocked")
                .where(User.last_active_at >= now - timedelta(days=14))
                .where(
                    or_(
                        User.bot_blocked_at.is_(None),
                        User.bot_unblocked_at >= User.bot_blocked_at,
                    )
                )
            )
        ).all()
        if not rows:
            return

        offsets_by_user = {
            int(profile.user_id): self._profile_offset(profile)
            for profile, _ in rows
        }

        # Weekly XP per user for the current week (drives league ranking).
        weekly_xp: dict[int, int] = {}
        days = {
            CourseGamificationService._local_day(offset, now)
            for offset in offsets_by_user.values()
        }
        week_starts = {CourseGamificationService._week_start(d) for d in days}
        if week_starts:
            wx_rows = (
                await self.session.execute(
                    select(
                        CourseXpEvent.user_id,
                        func.sum(CourseXpEvent.xp),
                    )
                    .where(CourseXpEvent.week_start.in_(week_starts))
                    .group_by(CourseXpEvent.user_id)
                )
            ).all()
            weekly_xp = {int(uid): int(xp or 0) for uid, xp in wx_rows}

        # Build per-league ranking (weekly_xp desc, xp_total desc) to detect overtakes.
        league_members: dict[str, list[tuple[CourseMiniAppProfile, User, int]]] = {}
        for profile, user in rows:
            league = CourseGamificationService.league_for_xp(profile.xp_total)
            league_members.setdefault(league, []).append(
                (profile, user, weekly_xp.get(int(profile.user_id), 0))
            )
        ranks: dict[int, tuple[int, list]] = {}
        for members in league_members.values():
            members.sort(
                key=lambda item: (
                    -int(item[2] or 0),
                    -int(item[0].xp_total or 0),
                    int(item[1].id or 0),
                )
            )
            for index, (profile, _user, _wx) in enumerate(members, 1):
                ranks[int(profile.user_id)] = (index, members)

        changed = False
        # Diagnostic funnel: counts why each profile was reached or skipped so the
        # production logs explain "not everyone gets it". Printed once per cycle.
        stats: dict[str, int] = {}

        def bump(key: str) -> None:
            stats[key] = stats.get(key, 0) + 1

        stats["considered"] = len(rows)
        for profile, user in rows:
            # Keep all canonical learners in the league ranking above, but
            # only Telegram-linked learners can receive these bot messages.
            if actual_telegram_id(user) is None:
                bump("skip_telegram_not_linked")
                continue
            # Master switch: the user turned notifications off in the Mini App.
            if not getattr(profile, "notifications_enabled", True):
                bump("skip_notifications_off")
                continue
            lang = user.language if user.language in ("uz", "ru", "tj") else "ru"
            offset = offsets_by_user.get(int(profile.user_id), DEFAULT_OFFSET_MIN)
            local_now = self._local_now(offset, now)
            local_day = local_now.date()

            current_rank, members = ranks.get(int(profile.user_id), (0, []))

            # Overtaken in the rating (rank got worse since last check). D38:
            # this is the only message left here; every study reminder
            # (daily goal, streak, unfinished lesson, D1 recovery) is Smart's.
            if current_rank and await self._maybe_overtaken(
                bot, profile, user, lang, current_rank, members, local_day
            ):
                bump("sent_overtaken")
                changed = True
                profile.last_known_rank = current_rank
                continue
            if current_rank:
                if profile.last_known_rank != current_rank:
                    profile.last_known_rank = current_rank
                    changed = True

        print("MotivationReminderService funnel:", stats)
        if changed:
            await self.session.commit()

    async def _maybe_overtaken(
        self, bot, profile, user, lang, current_rank, members, local_day
    ) -> bool:
        prev_rank = profile.last_known_rank
        # Only notify when we have a baseline and the user actually dropped.
        if prev_rank is None or current_rank <= prev_rank or current_rank <= 1:
            return False
        if profile.motivation_overtaken_date == local_day:
            return False
        # Person now directly above the user.
        above_profile, above_user, above_wx = members[current_rank - 2]
        name = (above_user.full_name or "").strip() or (
            f"@{above_user.username}" if above_user.username else "Bir o'quvchi"
        )
        name, _ = public_identity(above_user.id, name, "", getattr(above_user, "child_until", None))
        my_wx = members[current_rank - 1][2]
        xp_gap = self._xp_gap_to_above(above_wx, my_wx)
        league = CourseGamificationService.league_for_xp(profile.xp_total)
        resolved = await self.templates.resolve(KEY_OVERTAKEN, lang)
        if not resolved:
            return False
        if await self._send(
            bot,
            user,
            resolved,
            lang,
            {
                "name": name[:40],
                "league": league,
                "rank": current_rank,
                "xp_gap": xp_gap,
                "_notification_key": KEY_OVERTAKEN,
                "_local_day": local_day,
            },
        ):
            profile.motivation_overtaken_date = local_day
            return True
        return False

    async def _lesson_deeplink_target(self, user: User) -> tuple[str | None, int | None]:
        """Foydalanuvchining joriy darsi = tugallangan darslar + 1 (Mini App bilan bir xil)."""
        try:
            from app.repositories.course_progress_repo import CourseProgressRepository

            level = _canonical_band(getattr(user, "level", None))
            progress = await CourseProgressRepository(self.session).get_by_user_id(user.id)
            completed = int(getattr(progress, "completed_lessons_count", 0) or 0) if progress else 0
            return level, completed + 1
        except Exception:
            return None, None

    async def _send(
        self,
        bot: Bot,
        user: User,
        resolved: dict,
        lang: str,
        fields: dict,
        *,
        target_level: str | None = None,
        target_lesson: int | None = None,
        source: str = "motivation_reminder",
        autostart: bool = False,
    ) -> bool:
        try:
            text = resolved["text"].format(**fields)
        except (KeyError, IndexError, ValueError):
            text = resolved["text"]
        media_type = resolved.get("media_type") or "none"
        media_path = resolved.get("media_path")
        level, lesson = target_level, target_lesson
        if not level or not lesson:
            level, lesson = await self._lesson_deeplink_target(user)
        markup = _button(
            lang,
            level=level,
            lesson=lesson,
            source=source,
            autostart=autostart,
        )

        async def record_in_app() -> None:
            key = str(fields.get("_notification_key") or "")
            if not key:
                return
            local_day = fields.get("_local_day")
            title, body = notification_copy(key, lang, text)
            await CourseNotificationService(self.session).record(
                user,
                key=key,
                lang=lang,
                title=title,
                body=body,
                action=None,
                source=source,
                level=level,
                lesson_order=lesson,
                dedupe_key=str(fields.get("_dedupe_key") or "")
                or local_day_dedupe(key, local_day if isinstance(local_day, date) else None),
                # Admin-editable templates are stored per language, so the feed
                # can rebuild this item if the learner switches the app later.
                # Underscore keys are internal routing, not format arguments.
                params={
                    "template_service": key,
                    **{
                        name: value
                        for name, value in fields.items()
                        if not name.startswith("_")
                    },
                },
            )

        try:
            if media_type in ("photo", "video") and media_path:
                import os

                full_path = os.path.join(MEDIA_ROOT, media_path)
                if os.path.exists(full_path):
                    caption = text[:CAPTION_MAX]
                    media = FSInputFile(full_path)
                    if media_type == "photo":
                        await bot.send_photo(user.telegram_id, media, caption=caption, reply_markup=markup, parse_mode="HTML")
                    else:
                        await bot.send_video(user.telegram_id, media, caption=caption, reply_markup=markup, parse_mode="HTML")
                    await BotBlockStatusService(self.session).handle_send_success(user, reason="motivation_reminder")
                    await record_in_app()
                    return True
            await bot.send_message(
                user.telegram_id, text, reply_markup=markup, parse_mode="HTML"
            )
            await BotBlockStatusService(self.session).handle_send_success(user, reason="motivation_reminder")
            await record_in_app()
            return True
        except Exception as exc:  # noqa: BLE001 - blocked/deleted users are expected
            print(f"MotivationReminderService: failed to notify {user.telegram_id}: {exc}")
            await BotBlockStatusService(self.session).handle_send_exception(
                user.telegram_id, exc, reason="motivation_reminder"
            )
            return False
