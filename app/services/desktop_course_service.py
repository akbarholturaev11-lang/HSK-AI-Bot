from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.bot.utils.course_miniapp import normalize_miniapp_lang
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.user import User
from app.services.account_identity import owner_clause
from app.repositories.course_lesson_repo import CourseLessonRepository
from app.repositories.course_progress_repo import CourseProgressRepository
from app.services import course_year_review
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_levels import (
    content_level,
    hsk30_content_levels,
    legacy_content_levels,
    level_spec,
    next_level as registry_next_level,
)
from app.services.course_lesson_mistake_material_service import (
    CourseLessonMistakeMaterialError,
    CourseLessonMistakeMaterialService,
)
from app.services.entitlements.lesson_access import LessonAccessService
from app.services.entitlements.state import has_full_access, resolve_state
from app.services.course_miniapp_analytics_service import (
    CourseMiniAppAnalyticsService,
)
from app.services.course_access_policy_service import (
    CourseAccessPolicyService,
)
from app.services.course_notification_service import CourseNotificationService
from app.services.miniapp_hint_service import MiniAppHintService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_mistake_service import CourseMistakeService
from app.services.course_quests_service import CourseQuestsService
from app.services.course_today_service import CourseTodayService
from app.services.course_lesson_plan_service import card_shell_fields
from app.services.course_moments import run_view
from app.services.course_track_service import CourseTrackError, CourseTrackService
from app.services.course_v3_parts import is_skip_test_part, total_parts
from app.services.account_identity import owner_clause
from app.services.course_p3_grammar_localization import apply_native_grammar_locales
from app.services.desktop_auth_service import DesktopAuthService
from app.services.hsk30_feature_service import Hsk30FeatureService
from app.services.hsk30_promo_service import Hsk30PromoService
from app.services.hsk30_unlock_service import Hsk30UnlockService
from app.services.support_contact_service import get_admin_contact_url

logger = logging.getLogger(__name__)

COURSE_V3_LEVELS = frozenset(
    (
        *legacy_content_levels(),
        *(
            level
            for level in hsk30_content_levels()
            if (level_spec(level) and level_spec(level).selectable)
        ),
    )
)
COURSE_V3_LANGUAGES = frozenset({"uz", "ru", "tj"})
COURSE_V3_NEXT_BAND = {
    level: registry_next_level(level)
    for level in COURSE_V3_LEVELS
    if registry_next_level(level)
}
COURSE_V3_DATA_ROOT = Path(__file__).resolve().parents[1] / "static" / "course_v3_data"
DESKTOP_PREVIEW_COMPLETION_ERROR = "free_feature_limit_reached"


class DesktopCourseError(RuntimeError):
    def __init__(self, code: str, *, status_code: int, detail: dict | None = None):
        super().__init__(code)
        self.code = code
        self.status_code = status_code
        self.detail = detail or {}


def normalize_course_v3_level(value: str | None) -> str:
    normalized = content_level(value)
    return normalized if normalized in COURSE_V3_LEVELS else "hsk1"


def course_v3_lesson_card_count(lesson: dict[str, Any]) -> int:
    """Count the cards the desktop renderer can step through."""

    total = 0
    sections = lesson.get("sections")
    if not isinstance(sections, list):
        return 0
    for section in sections:
        if not isinstance(section, dict):
            continue
        cards = section.get("cards")
        if isinstance(cards, list):
            total += sum(isinstance(card, dict) for card in cards)
    return total


def apply_course_v3_progress_marks(data: dict[str, Any], *, completed: int) -> None:
    """Stars: the mark a finished part carries on the map.

    Access is NOT decided here. `LessonAccessService.apply_map` runs straight
    after and writes every lesson's status, completion right and lock reason
    itself, so this leaves only what it does not touch. It used to apply the
    level-based "N free parts" rule too; that rule is gone, and its output was
    overwritten anyway.
    """
    for unit in data.get("units", []):
        if not isinstance(unit, dict):
            continue
        for lesson in unit.get("lessons", []):
            if not isinstance(lesson, dict):
                continue
            try:
                lesson_order = int(lesson.get("n") or 0)
            except (TypeError, ValueError):
                lesson_order = 0
            if lesson_order <= completed:
                lesson.setdefault("stars", 2)
            else:
                lesson.pop("stars", None)


class DesktopCourseService:
    """Bearer-authenticated Course v3 adapter for the native desktop client."""

    # Analytics and dedupe namespace for this native client. Android subclasses
    # it (see AndroidCourseService) so an Android completion never shares a
    # dedupe key with a desktop one and never lands in the desktop funnel.
    # Every other rule — access policy, XP, mistakes, idempotency — is shared.
    CLIENT_NAMESPACE = "desktop"
    _INCLUDE_LEARNING_RESULT = False

    def __init__(self, session, settings_obj, bot=None):
        self.session = session
        self.settings = settings_obj
        # Ixtiyoriy: bo'lsa limit haqidagi xabar Telegram'ga ham ketadi.
        # Bo'lmasa xabar faqat ilova ichidagi lentaga yoziladi.
        self.bot = bot

    async def _context(self, access_token: str):
        # `authenticate` validates token/session/device/user without bootstrap's
        # first-open or app-open analytics side effects.
        return await DesktopAuthService(
            self.session,
            self.settings,
        ).authenticate(access_token)

    async def _locked_context_user(self, context):
        result = await self.session.execute(
            select(User).where(User.id == context.user.id).with_for_update()
            .execution_options(populate_existing=True)
        )
        user = result.scalar_one_or_none()
        if not user:
            raise DesktopCourseError(
                "desktop_course_user_not_found",
                status_code=401,
            )
        return user

    @staticmethod
    def _level(user) -> str:
        return normalize_course_v3_level(getattr(user, "level", None))

    @staticmethod
    def _language(user) -> str:
        return normalize_miniapp_lang(getattr(user, "language", None))

    @staticmethod
    def _display_name(user) -> str:
        return str(
            getattr(user, "full_name", None)
            or getattr(user, "username", None)
            or "HSK Student"
        ).strip()[:60]

    @staticmethod
    def _initials(display_name: str) -> str:
        return (
            "".join(part[:1].upper() for part in display_name.split()[:2]) or "阿"
        )[:2]

    @staticmethod
    def _read_json(path: Path, *, error_code: str) -> dict[str, Any]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError) as exc:
            raise DesktopCourseError(error_code, status_code=500) from exc
        if not isinstance(payload, dict):
            raise DesktopCourseError(error_code, status_code=500)
        return payload

    async def _progress(self, user, *, for_update: bool):
        level = self._level(user)
        repository = CourseProgressRepository(self.session)
        progress = await repository.get_by_user_id(
            user.id,
            for_update=for_update,
        )
        if not progress:
            progress = await repository.create(
                user_id=user.id,
                level=level,
                current_lesson_id=None,
                current_step="intro",
                waiting_for="none",
            )
        elif normalize_course_v3_level(progress.level) != level:
            progress.level = level
            progress.completed_lessons_count = 0
            progress.current_lesson_id = None
            progress.current_step = "intro"
            progress.waiting_for = "none"
            progress.homework_status = "none"
        elif progress.level != level:
            progress.level = level
        return progress

    async def _next_level_release(self, level: str) -> tuple[str | None, str | None]:
        next_band = COURSE_V3_NEXT_BAND.get(level)
        if not next_band:
            return None, None
        if level.startswith("nhsk"):
            if not await Hsk30FeatureService(self.session).is_level_live(next_band):
                return None, next_band
        return next_band, None

    @staticmethod
    def _completion_payload(
        *,
        lesson_order: int,
        next_lesson: int | None,
        completed_lessons_count: int,
        gamification: dict[str, Any],
        duplicate: bool = False,
        next_level: str | None = None,
        next_level_pending: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "ok": True,
            "completed_lesson": lesson_order,
            "next_lesson": next_lesson,
            "completed_lessons_count": completed_lessons_count,
            "next_level": next_level,
            "next_level_pending": next_level_pending,
            "gamification": gamification,
        }
        if duplicate:
            payload["duplicate"] = True
        return payload

    async def course_map(
        self,
        access_token: str,
        *,
        timezone_offset_minutes: int | None = None,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        user = await self._locked_context_user(context)
        level = self._level(user)
        language = self._language(user)
        progress = await self._progress(user, for_update=True)
        profile = await CourseMiniAppProfileService(self.session).get_or_create(
            user.id
        )
        if timezone_offset_minutes is not None:
            profile.timezone_offset_minutes = max(
                -720,
                min(840, int(timezone_offset_minutes)),
            )
            progress.reminder_tz_offset = round(
                profile.timezone_offset_minutes / 60
            )

        gamification = await CourseGamificationService(self.session).snapshot(
            user,
            profile=profile,
        )
        # Darsga ruxsatni barcha klientlar uchun umumiy LessonAccessService hal qiladi.
        access_state = resolve_state(user)
        is_paid = has_full_access(access_state)
        data = self._read_json(
            COURSE_V3_DATA_ROOT / f"{level}.json",
            error_code="course_map_load_failed",
        )
        completed = int(progress.completed_lessons_count or 0)
        display_name = self._display_name(user)

        data["ok"] = True
        data["authenticated"] = True
        data["bot_username"] = (
            str(getattr(self.settings, "BOT_USERNAME", "") or "darsi_chini_bot")
            .strip()
            .lstrip("@")
            or "darsi_chini_bot"
        )
        data["level"] = level
        data["progress"] = {
            "xp": gamification["xp"],
            "streak": gamification["streak"],
            "longest_streak": gamification.get("longest_streak", 0),
            "weekly_xp": gamification["weekly_xp"],
            "league": gamification["league"],
            "completed": completed,
            "daily_xp": gamification.get("daily_xp", 0),
            "last_activity_date": gamification.get("last_activity_date"),
            "local_date": gamification.get("local_date"),
            "week_start": gamification.get("week_start"),
            "week_activity_dates": gamification.get("week_activity_dates", []),
            # Home presence: the Android widgets' five-day calendar.
            "recent_days": gamification.get("recent_days", []),
            "reward_chest": gamification.get("reward_chest"),
            # ALR-05: the freeze reserve, covered days this week and the Pro repair.
            "streak_freezes": gamification.get("streak_freezes"),
            "streak_repair": gamification.get("streak_repair"),
            # ALR-33/34/35: the same block as the Mini App map; None while closed.
            "streak_journey": gamification.get("streak_journey"),
            # ALR-22: the Android widget's panda looks and special state.
            "widget_looks": gamification.get("widget_looks"),
            "widget_special": gamification.get("widget_special"),
            # ALR-15/16: the same pending once-only moment as the Mini App map,
            # so the Android course home can show a streak started elsewhere.
            # ALR-30: and the same recap badge for the course map.
            **(await course_year_review.home_state(
                self.session, user.id, profile, date.fromisoformat(gamification["local_date"]),
                gamification.get("moment"),
            )),
        }
        data["user"] = {
            "name": display_name,
            "avatar": self._initials(display_name),
            "avatar_url": "",
            "language": language,
            "is_paid": is_paid,
            "access_state": access_state,
            "referral_code": getattr(user, "referral_code", None) or "",
        }
        data["notify"] = {
            "enabled": bool(getattr(profile, "notifications_enabled", True))
        }
        data["study_setup"] = CourseMiniAppProfileService.study_setup(
            profile,
            completed_parts=completed,
        )
        track_status = await CourseTrackService(self.session).status(user)
        hsk30_track = (track_status.get("tracks") or {}).get("hsk30") or {}
        hsk30_unlock = await Hsk30UnlockService(self.session).payment_eligibility(
            user,
            include_display_price=True,
        )
        data["hsk30"] = {
            "active_track": track_status.get("active_track") or "hsk20",
            "active_level": track_status.get("active_level") or level,
            "saved_level_hsk20": ((track_status.get("tracks") or {}).get("hsk20") or {}).get("level") or "hsk1",
            "saved_level_hsk30": hsk30_track.get("level") or "nhsk1",
            "has_saved_hsk30": bool(hsk30_track.get("has_state")),
            "access": hsk30_track.get("access") or {},
            "live_levels": list(hsk30_track.get("live_levels") or []),
            "new_badge": hsk30_track.get("new_badge") or {},
            "payment_enabled": bool(hsk30_unlock.get("payment_enabled")),
            "price_tjs": int(hsk30_unlock.get("price_tjs") or 0),
            "price_display": str(hsk30_unlock.get("price_display") or ""),
            "promo": await Hsk30PromoService(self.session).state(user),
        }
        # Mini App bilan AYNI blok. Native klientlar uni hozircha chizmaydi,
        # lekin ma'lumot bir joydan kelgani uchun ikkinchi personalizatsiya
        # tizimi qurilmaydi (ARCHITECTURE_DECISION.md).
        access_policy = await CourseAccessPolicyService(self.session).get_policy()
        quests = CourseQuestsService(self.session, self.settings)
        await quests.keep_last_plan(user, profile=profile, progress=progress)
        today_service = CourseTodayService(self.session)
        today = await today_service.payload(
            user,
            profile=profile,
            progress=progress,
            level=level,
            is_paid=is_paid,
            access_policy=access_policy,
        )
        if today:
            data["today"] = today
            # Quests adds only chests to this same plan; absent = today's app.
            quests_view = await quests.payload(user, profile=profile, today=today)
            if quests_view:
                data["quests"] = quests_view
        data.update(card_shell_fields(self.settings, user.id, run=run_view(profile, gamification.get("local_date"))))
        data["notifications"] = await CourseNotificationService(self.session).list_for_user(user)
        data["admin_contact"] = await get_admin_contact_url(self.session)
        # Mayda tushuntirish blokchalari — Mini App bilan AYNI manba va ayni
        # jadval. Telefonda yopilgan blokcha desktopda qayta chiqmaydi.
        # Ro'yxat bo'sh bo'lishi normal holat; maslahat oqimni to'xtatmaydi.
        data["hints"] = await MiniAppHintService(self.session).hints_for(user)
        apply_course_v3_progress_marks(data, completed=completed)
        await LessonAccessService(self.session).apply_map(
            data, user, level=level, completed=completed
        )
        self.practice_open = today_service.practice_open
        await self.session.commit()
        return data

    async def sync_state(
        self,
        access_token: str,
    ) -> dict[str, Any]:
        """Cheap desktop heartbeat: notifications + fields that can invalidate the map.

        This deliberately avoids the full course-map pipeline: no gamification
        snapshot, Today payload, access-map expansion, hints or admin-contact
        lookup. The client asks for a full map only when one of these compact
        state markers actually changed.
        """
        context = await self._context(access_token)
        user = context.user
        progress = await CourseProgressRepository(self.session).get_by_user_id(
            user.id,
            for_update=False,
        )
        access_state = resolve_state(user)
        return {
            "ok": True,
            "notifications": await CourseNotificationService(
                self.session
            ).list_for_user(user),
            "user": {
                "is_paid": has_full_access(access_state),
                "access_state": access_state,
                "language": self._language(user),
            },
            "level": self._level(user),
            "progress": {
                "completed": int(
                    getattr(progress, "completed_lessons_count", 0) or 0
                ),
            },
        }

    async def switch_course_track(
        self,
        access_token: str,
        *,
        target_track: str,
        level: str | None = None,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        user = await self._locked_context_user(context)
        service = CourseTrackService(self.session)
        before_track = service.track_for_level(getattr(user, "level", None))
        before_level = str(getattr(user, "level", "") or "")
        try:
            current_track = before_track
            allow_locked_hsk30 = self.CLIENT_NAMESPACE == "android"
            if target_track == current_track and level:
                status = await service.change_level(
                    user,
                    level,
                    allow_locked_hsk30=allow_locked_hsk30,
                )
            else:
                status = await service.switch(
                    user,
                    target_track=target_track,
                    requested_level=level,
                    allow_locked_hsk30=allow_locked_hsk30,
                )
        except CourseTrackError as exc:
            raise DesktopCourseError(exc.code, status_code=exc.status_code) from exc
        after_level = str(getattr(user, "level", "") or "")
        after_track = service.track_for_level(after_level)
        if before_track != after_track or before_level != after_level:
            await CourseMiniAppAnalyticsService(self.session).record_server_event(
                event_name="course_track_switched",
                user_id=int(user.id),
                telegram_id=user.telegram_id,
                source="desktop_course_track",
                level=after_level,
                payload={
                    "from_track": before_track,
                    "to_track": after_track,
                    "from_level": before_level,
                    "to_level": after_level,
                },
            )
        await self.session.commit()
        return {"ok": True, **status}

    async def mark_hsk30_promo_shown(
        self,
        access_token: str,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        user = await self._locked_context_user(context)
        result = await Hsk30PromoService(self.session).mark_shown(user)
        if result.get("recorded"):
            await CourseMiniAppAnalyticsService(self.session).record_server_event(
                event_name="hsk30_promo_shown",
                user_id=int(user.id),
                telegram_id=user.telegram_id,
                source="desktop_course_track",
                level=str(getattr(user, "level", "") or ""),
                payload={"shown_count": int(result.get("shown_count") or 0)},
            )
        await self.session.commit()
        return {"ok": True, **result}

    async def lesson(
        self,
        access_token: str,
        *,
        lesson_order: int,
        access_ref: str = "",
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        # Match map/completion lock order: account first, then progress.
        # Reversing these locks can deadlock a concurrent map refresh.
        user = await self._locked_context_user(context)
        level = self._level(user)
        lesson_order = int(lesson_order)
        total = total_parts(level)
        if lesson_order <= 0:
            raise DesktopCourseError(
                "invalid_lesson_order",
                status_code=422,
            )
        if not total or lesson_order > total:
            raise DesktopCourseError(
                "course_no_lesson_found",
                status_code=404,
            )

        progress = await self._progress(user, for_update=True)
        completed = int(progress.completed_lessons_count or 0)
        if lesson_order > completed + 1:
            raise DesktopCourseError(
                "course_lesson_not_unlocked",
                status_code=403,
            )
        # Kontent qulfi uchun YAGONA predikat. Ilgari bu yerda tor
        # `is_paid_user` turardi, Mini App esa kengrog'ini ishlatardi —
        # shuning uchun referral yoki otziv bonusi olgan odam telefonda
        # darsni ochardi, desktopda esa ocholmasdi.
        # No bot: every client shows the limit on its own screen, so the
        # learner is not also told in Telegram (owner decision 2026-09-29).
        limit_status = await LessonAccessService(self.session).status(
            user, level=level, lesson_order=lesson_order, completed=completed, consume=True,
        )
        if not limit_status["allowed"]:
            await self.session.commit()
            raise DesktopCourseError(limit_status.get("error", "free_feature_limit_reached"),
                                     status_code=403, detail=limit_status)
        preview_half = False

        lesson = self._read_json(
            COURSE_V3_DATA_ROOT
            / level
            / f"lesson_{lesson_order:02d}.json",
            error_code="course_lesson_load_failed",
        )
        if (
            normalize_course_v3_level(lesson.get("level")) != level
            or int(lesson.get("lesson_id") or 0) != lesson_order
        ):
            raise DesktopCourseError(
                "course_lesson_load_failed",
                status_code=500,
            )
        total_cards = course_v3_lesson_card_count(lesson)
        if total_cards <= 0:
            raise DesktopCourseError(
                "course_lesson_load_failed",
                status_code=500,
            )
        # Agent-checked P3 grammar display text is inserted only after the
        # existing lesson unlock and entitlement decisions have allowed access.
        # Source SHA mismatch preserves the old lesson payload, never grades.
        lesson = apply_native_grammar_locales(
            lesson, level=level, lesson_order=lesson_order,
            course_data_root=COURSE_V3_DATA_ROOT,
        )
        preview_card_limit = (
            max(1, total_cards // 2) if preview_half else total_cards
        )
        await self.session.commit()
        return {
            "ok": True,
            "level": level,
            "lesson_order": lesson_order,
            "preview_half": preview_half,
            "preview_card_limit": preview_card_limit,
            "total_cards": total_cards,
            "completion_allowed": not preview_half,
            "completion_error": (
                DESKTOP_PREVIEW_COMPLETION_ERROR if preview_half else None
            ),
            "lesson": lesson,
        }

    async def complete(
        self,
        access_token: str,
        *,
        lesson_order: int,
        event_id: str,
        mistakes: list[dict[str, Any]] | None = None,
        access_ref: str = "",
        expected_level: str | None = None,
        run: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        user = await self._locked_context_user(context)
        lesson_order = int(lesson_order)
        event_id = str(event_id or "").strip()
        event_dedupe_key = f"{self.CLIENT_NAMESPACE}-course-complete:{event_id}"
        level = self._level(user)
        if expected_level is not None and str(expected_level).strip().lower() != level:
            raise DesktopCourseError("course_context_changed", status_code=409)

        existing_result = await self.session.execute(
            select(CourseMiniAppEvent).where(
                owner_clause(CourseMiniAppEvent, user, telegram_column="telegram_id"),
                CourseMiniAppEvent.event_name == "lesson_completed",
                CourseMiniAppEvent.dedupe_key == event_dedupe_key,
            )
        )
        existing_event = existing_result.scalar_one_or_none()
        if existing_event:
            if (
                int(existing_event.lesson_order or 0) != lesson_order
                or str(existing_event.level or "").strip().lower() != level
            ):
                raise DesktopCourseError(
                    "desktop_course_event_conflict",
                    status_code=409,
                )
            try:
                stored = json.loads(existing_event.payload_json or "{}")
            except (TypeError, ValueError):
                stored = {}
            stored_result = stored.get("result") if isinstance(stored, dict) else None
            if isinstance(stored_result, dict) and stored_result.get("ok") is True:
                return {**stored_result, "duplicate": True}
            raise DesktopCourseError(
                "desktop_course_event_conflict",
                status_code=409,
            )

        total = total_parts(level)
        if lesson_order <= 0:
            raise DesktopCourseError(
                "invalid_lesson_order",
                status_code=422,
            )
        if not total or lesson_order > total:
            raise DesktopCourseError(
                "course_no_lesson_found",
                status_code=404,
            )

        lesson_repository = CourseLessonRepository(self.session)
        legacy_lesson = await lesson_repository.get_by_level_and_order(
            level,
            lesson_order,
        )
        # Analitika uchun barcha klientlarda bir xil kengaytirilgan kirishni qayd etamiz.
        # Kontent qulfi uchun esa yagona LessonAccessService ishlaydi.
        is_paid = has_full_access(resolve_state(user))
        progress_repository = CourseProgressRepository(self.session)
        progress = await self._progress(user, for_update=True)
        completed = int(progress.completed_lessons_count or 0)
        gamification_service = CourseGamificationService(self.session)
        if lesson_order <= completed:
            snapshot = await gamification_service.award_repeat(user, level=level, lesson_order=lesson_order)
            await self.session.commit()
            next_level = None
            next_level_pending = None
            if lesson_order >= total:
                next_level, next_level_pending = await self._next_level_release(level)
            return self._completion_payload(
                lesson_order=lesson_order,
                next_lesson=lesson_order + 1 if lesson_order < total else None,
                completed_lessons_count=completed,
                gamification=snapshot,
                duplicate=snapshot["duplicate"],
                next_level=next_level,
                next_level_pending=next_level_pending,
            )
        if lesson_order != completed + 1:
            raise DesktopCourseError("course_lesson_not_unlocked", status_code=403)
        # No bot: every client shows the limit on its own screen, so the
        # learner is not also told in Telegram (owner decision 2026-09-29).
        limit_status = await LessonAccessService(self.session).status(
            user, level=level, lesson_order=lesson_order, completed=completed, consume=True,
        )
        if not limit_status["allowed"]:
            await self.session.commit()
            raise DesktopCourseError(limit_status.get("error", "free_feature_limit_reached"),
                                     status_code=403, detail=limit_status)

        legacy_lesson_id = getattr(legacy_lesson, "id", None)
        await progress_repository.set_current_lesson_and_step(
            progress=progress,
            lesson_id=legacy_lesson_id,
            step="intro",
            waiting_for="none",
        )
        await progress_repository.mark_lesson_completed(progress)
        snapshot = await gamification_service.award(
            user,
            activity_type="lesson",
            activity_ref=f"v3-part:{level}:{lesson_order}:complete",
            base_xp=20,
            level=level,
        )
        if run is not None:
            await gamification_service.record_run(user, snapshot, run)

        has_next = lesson_order < total
        next_lesson = lesson_order + 1 if has_next else None
        next_level = None
        next_level_pending = None
        if not has_next:
            next_level, next_level_pending = await self._next_level_release(level)
            if next_level:
                user.level = next_level

        await progress_repository.set_current_lesson_and_step(
            progress=progress, lesson_id=legacy_lesson_id,
            step="intro" if has_next else "completed", waiting_for="none",
        )
        if has_next:
            await progress_repository.set_homework_status(progress, "none")

        completion_result = self._completion_payload(
            lesson_order=lesson_order,
            next_lesson=next_lesson,
            completed_lessons_count=int(progress.completed_lessons_count or 0),
            gamification=snapshot,
            next_level=next_level,
            next_level_pending=next_level_pending,
        )
        analytics_result = await CourseMiniAppAnalyticsService(
            self.session
        ).record_server_event(
            event_name="lesson_completed",
            telegram_id=user.telegram_id,
            user_id=user.id,
            source=f"{self.CLIENT_NAMESPACE}_course",
            level=level,
            lesson_id=legacy_lesson_id,
            lesson_order=lesson_order,
            session_id=event_id,
            dedupe_key=event_dedupe_key,
            payload={
                "lesson_order": lesson_order,
                "is_paid": is_paid,
                "next_lesson": next_lesson,
                "device_id": context.device.id,
                "result": completion_result,
            },
        )
        if not analytics_result.get("ok"):
            raise DesktopCourseError(
                "desktop_course_save_failed",
                status_code=503,
            )

        canonical_mistakes = mistakes or []
        if canonical_mistakes:
            try:
                canonical_mistakes = (
                    CourseLessonMistakeMaterialService.canonicalize_items(
                        level=level,
                        lesson_order=lesson_order,
                        lang=self._language(user),
                        items=canonical_mistakes,
                    )
                )
            except CourseLessonMistakeMaterialError:
                canonical_mistakes = []
        recorded_mistakes = 0
        if canonical_mistakes:
            recorded_mistakes = await CourseMistakeService(self.session).record_items(
                user,
                canonical_mistakes,
                source="lesson",
                level=level,
                lesson_id=legacy_lesson_id,
                lesson_order=lesson_order,
            )

        await self.session.commit()

        persisted_progress = await CourseProgressRepository(
            self.session
        ).get_by_user_id(user.id)
        persisted_event = (
            await self.session.execute(
                select(CourseMiniAppEvent.id).where(
                    owner_clause(CourseMiniAppEvent, user, telegram_column="telegram_id"),
                    CourseMiniAppEvent.event_name == "lesson_completed",
                    CourseMiniAppEvent.dedupe_key == event_dedupe_key,
                )
            )
        ).scalar_one_or_none()
        if (
            not analytics_result.get("ok")
            or not persisted_event
            or not persisted_progress
            or int(persisted_progress.completed_lessons_count or 0)
            < lesson_order
        ):
            raise DesktopCourseError(
                "desktop_course_save_failed",
                status_code=503,
            )
        if self._INCLUDE_LEARNING_RESULT and lesson_order == 1:
            # This response-only block stays outside analytics and replay data.
            completion_result = {
                **completion_result,
                "learning_result": CourseLessonMistakeMaterialService.learning_result(
                    canonical_mistakes, recorded=recorded_mistakes,
                ),
            }
        return completion_result

    async def unlock_lesson(
        self,
        access_token: str,
        *,
        lesson_order: int,
        score: int,
        expected_level: str | None = None,
    ) -> dict[str, Any]:
        """Open a not-yet-reached lesson after the Mini App's skip-ahead test.

        The Mini App has offered this since Course v3: a locked lesson can be
        opened by passing a short test built from that lesson's own cards. The
        rules are the ones that matter and they live here, so a native client
        cannot reach a different decision — in particular it cannot use the
        skip test to step past a spent daily allowance, which is the one way
        this could have become a paywall bypass.

        The score is recorded, not judged: the client decides what to do with a
        weak result (the Mini App asks the learner to confirm), and either way
        the lesson opens. Refusing here would only teach people to retake the
        test until it passed.
        """
        context = await self._context(access_token)
        user = await self._locked_context_user(context)
        lesson_order = int(lesson_order)
        level = self._level(user)
        # A quiz belongs to the course from which its questions were read.
        # This is a precondition, never an override of the server-owned band.
        if expected_level is not None and str(expected_level).strip().lower() != level:
            raise DesktopCourseError("course_context_changed", status_code=409)

        if lesson_order <= 0:
            raise DesktopCourseError("invalid_lesson_order", status_code=422)
        total = total_parts(level)
        if not total or lesson_order > total:
            raise DesktopCourseError("course_no_lesson_found", status_code=404)

        # Spending the daily allowance closes the skip test too. Without this
        # a locked lesson would be a way around the very limit the next lesson
        # is already refusing.
        limit_status = await LessonAccessService(self.session).status(
            user,
            level=level,
            lesson_order=lesson_order,
        )
        if not limit_status["allowed"]:
            await self.session.commit()
            raise DesktopCourseError(
                limit_status.get("error", "free_feature_limit_reached"),
                status_code=403,
                detail=limit_status,
            )

        # Desktop is frozen; Android uses the mobile first-part rule.
        if self.CLIENT_NAMESPACE == "android" and not is_skip_test_part(level, lesson_order):
            raise DesktopCourseError("course_lesson_not_unlocked", status_code=403)

        legacy_lesson = await CourseLessonRepository(
            self.session
        ).get_by_level_and_order(level, lesson_order)
        legacy_lesson_id = getattr(legacy_lesson, "id", None)

        progress_repository = CourseProgressRepository(self.session)
        progress = await self._progress(user, for_update=True)
        progress.level = level
        # Everything before this lesson counts as behind the learner. `max`
        # keeps it from walking progress backwards when an earlier lesson is
        # unlocked a second time.
        progress.completed_lessons_count = max(
            int(progress.completed_lessons_count or 0),
            lesson_order - 1,
        )
        await progress_repository.set_current_lesson_and_step(
            progress=progress,
            lesson_id=legacy_lesson_id,
            step="intro",
            waiting_for="none",
        )
        await progress_repository.set_homework_status(progress, "none")

        completed_lessons_count = int(progress.completed_lessons_count or 0)
        await CourseMiniAppAnalyticsService(self.session).record_server_event(
            event_name="test_completed",
            telegram_id=user.telegram_id,
            user_id=user.id,
            source=f"{self.CLIENT_NAMESPACE}_course_skip_test",
            level=level,
            lesson_id=legacy_lesson_id,
            lesson_order=lesson_order,
            dedupe_key=(
                f"{self.CLIENT_NAMESPACE}-course-skip-test:{level}:{lesson_order}"
            ),
            payload={
                "score": max(0, min(100, int(score or 0))),
                "unlock_completed_lessons_count": completed_lessons_count,
            },
        )
        await self.session.commit()
        return {
            "ok": True,
            "lesson_order": lesson_order,
            "completed_lessons_count": completed_lessons_count,
        }

    async def set_language(
        self,
        access_token: str,
        *,
        language: str,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        user = await self._locked_context_user(context)
        language = str(language or "").strip().lower()
        if language not in COURSE_V3_LANGUAGES:
            raise DesktopCourseError(
                "invalid_language",
                status_code=422,
            )
        user.language = language
        await self.session.commit()
        return {"ok": True, "language": language}

    async def set_notifications(
        self,
        access_token: str,
        *,
        enabled: bool,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        user = await self._locked_context_user(context)
        profile = await CourseMiniAppProfileService(self.session).get_or_create(
            user.id
        )
        profile.notifications_enabled = bool(enabled)
        await self.session.commit()
        return {
            "ok": True,
            "notifications": bool(profile.notifications_enabled),
            "notify": {"enabled": bool(profile.notifications_enabled)},
        }

    async def record_native_event(
        self,
        access_token: str,
        *,
        event_name: str,
        event_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        user = context.user
        allowed = {
            "desktop_ai_pack_started",
            "desktop_ai_pack_completed",
            "desktop_offline_ai_used",
        }
        if event_name not in allowed:
            raise DesktopCourseError(
                "desktop_course_event_invalid",
                status_code=422,
            )
        event_id = str(event_id or "").strip()
        if not 16 <= len(event_id) <= 80:
            raise DesktopCourseError(
                "desktop_course_event_invalid",
                status_code=422,
            )
        result = await CourseMiniAppAnalyticsService(
            self.session
        ).record_server_event(
            event_name=event_name,
            telegram_id=user.telegram_id,
            user_id=user.id,
            source="desktop_native",
            level=self._level(user),
            session_id=event_id,
            dedupe_key=f"desktop-native:{event_id}",
            payload={
                "device_id": context.device.id,
                **dict(payload or {}),
            },
        )
        if not result.get("ok"):
            raise DesktopCourseError(
                "desktop_course_save_failed",
                status_code=503,
            )
        await self.session.commit()
        return {
            "ok": True,
            "recorded": bool(result.get("recorded")),
            "duplicate": bool(result.get("duplicate")),
        }
