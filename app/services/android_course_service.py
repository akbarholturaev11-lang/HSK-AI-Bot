"""Course v3 adapter for the native Android client.

Android shares every course rule with the desktop client: the same access
policy, the same XP and streak awards, the same mistake persistence and the
same idempotent completion. Nothing is reimplemented here.

The only difference is the analytics and dedupe namespace, so that an Android
completion can never collide with a desktop one and Android never appears in
the desktop funnel.
"""

from __future__ import annotations

from app.services.onboarding_goal_selection import read_onboarding_goals

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.services import course_moments, course_streak_journey
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_levels import is_hsk30_level
from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService
from app.services.course_miniapp_onboarding_service import CourseMiniAppOnboardingService
from app.services.course_track_service import CourseTrackService
from app.services.hsk30_promo_service import Hsk30PromoService
from app.services.hsk30_unlock_service import Hsk30UnlockService
from app.services.course_miniapp_profile_service import (
    COURSE_FOUNDATION_ID,
    COURSE_FOUNDATION_VERSION,
    CourseMiniAppProfileService,
)
from app.services.desktop_course_service import (
    COURSE_V3_DATA_ROOT,
    DesktopCourseError,
    DesktopCourseService,
    course_v3_lesson_card_count,
)
from app.services.course_lesson_plan_service import lesson_plan_for, with_lesson_plan
from app.services.course_v3_parts import is_skip_test_part, total_parts
from app.services import pro_offer
from app.services.entitlements.lesson_access import LessonAccessService
from app.services import course_optin
from app.services import study_time as study_time_service
from app.services.home_presence import home_presence_flags
from app.services.smart_reminder_preferences import (
    SmartReminderActor, SmartReminderError, SmartReminderPreferencesService,
)
from app.services.streak_countdown import is_open, read_rest
from app.services.study_time import StudyTimeChange
from app.services.smart_widget_context import WidgetContextRequest
from app.services.smart_widget_context_service import SmartWidgetContextService
from app.services.course_learning_loop_service import CourseLearningLoopService


__all__ = ["AndroidCourseError", "AndroidCourseService"]

logger = logging.getLogger(__name__)

AndroidCourseError = DesktopCourseError

_FOUNDATION_SOURCE = Path("app/static/course_v3_data/hsk1/lesson_01.json")
_FOUNDATION_REQUIRED_ERROR = "android_foundation_required"
# Next-stage R1 (audit A7). Not `lesson_started`: the D1 recovery and
# unfinished-lesson Telegram reminders read that name, so reusing it would send
# Android learners new messages. This name is server-only (no client route can
# write it) and only the Admin readers and bot-block diagnostics read it.
ANDROID_LESSON_STARTED = "android_lesson_started"


def android_lesson_card_count(lesson: dict[str, Any]) -> int:
    """The cards the Android lesson steps through, its closing questions included.

    The app appends a checkpoint's ``exit_ticket`` (outside ``sections``) as its
    own last section and refuses a lesson whose ``total_cards`` is another number.
    """
    ticket = lesson.get("exit_ticket")
    cards = ticket.get("cards") if isinstance(ticket, dict) else None
    return course_v3_lesson_card_count(lesson) + sum(
        isinstance(card, dict) for card in (cards if isinstance(cards, list) else []))


def with_android_card_count(result: dict[str, Any]) -> dict[str, Any]:
    """The lesson answer with Android's own card total and preview limit."""
    lesson = result.get("lesson")
    if not isinstance(lesson, dict):
        return result
    total = android_lesson_card_count(lesson)
    return {**result, "total_cards": total,
            "preview_card_limit": max(1, total // 2) if result.get("preview_half") else total}


_SKIP_CHOICE_TYPES = frozenset({
    "meaning_guess", "translation_choice", "hanzi_choice", "pinyin_choice",
    "quick_quiz", "gap_fill", "listening_choice", "dialog_cloze",
})


class AndroidCourseService(DesktopCourseService):
    CLIENT_NAMESPACE = "android"
    _INCLUDE_LEARNING_RESULT = True

    async def _foundation_status(self, user) -> dict:
        return await CourseMiniAppProfileService(self.session).foundation_status(user)

    async def _require_foundation_complete(self, access_token: str):
        context = await self._context(access_token)
        status = await self._foundation_status(context.user)
        if bool(status.get("required")) and not bool(status.get("completed")):
            raise DesktopCourseError(_FOUNDATION_REQUIRED_ERROR, status_code=403)
        return context

    async def _optin(self, context, site: str, view, **facts):
        """The reminder ask and widget offer due now, for this phone."""
        if not course_optin.is_open(self.settings, context.user.id):
            return None
        profile = await CourseMiniAppProfileService(self.session).get_or_create(context.user.id)
        return await course_optin.safely(self.session, view(
            self.session, context.user, profile, self.settings, channel="android",
            device_id=context.device.id, **facts), site)

    async def _safe_rank(self, user) -> int:
        """Return the current leaderboard rank without breaking completion UX.

        Rank-up is a secondary celebration signal. A leaderboard lookup must
        never turn an otherwise successful lesson completion into a 5xx.
        """
        try:
            snapshot = await CourseGamificationService(self.session).leaderboard(user)
        except Exception:
            return 0
        return int(snapshot.get("rank") or 0)

    async def course_map(
        self,
        access_token: str,
        *,
        timezone_offset_minutes: int | None = None,
        widget_request: WidgetContextRequest | None = None,
        learning_loop_capability: str | None = None,
        offer_client: tuple[str, str] | None = None,
        country: str | None = None,
    ) -> dict:
        """Return Course v3 plus the same server-owned Starter 0 state as Mini App."""
        if widget_request is not None:
            current = await self._context(access_token)
            actor = SmartReminderActor(current.user.id, "android", device_id=current.device.id,
                                       session_id=current.session.id)
            # Refuse current block/deletion/revocation before the normal map's
            # existing writes. Legacy calls add no Smart reads or behavior.
            with self.session.no_autoflush:
                await SmartReminderPreferencesService(self.session)._lock(actor)
        result = await super().course_map(
            access_token,
            timezone_offset_minutes=timezone_offset_minutes,
        )
        context = await self._context(access_token)
        foundation = await self._foundation_status(context.user)
        result["foundation"] = foundation
        if offer_client is not None:
            if pro_offer.play_opens_browser(self.settings, context.user, *offer_client):
                result["pro_in_browser"] = True
            await pro_offer.attach_lessons(
                self.session, self.settings, context.user, result["lesson_limit"],
                client=offer_client[0], practice_open=self.practice_open, country=country)
        from app.services.subscription_expiry_notice import subscription_expiry_payload
        result.update(await subscription_expiry_payload(self.session, context.user))
        from app.services.course_friends_service import is_open as friends_open
        if friends_open(self.settings, context.user):
            result["friends"] = True
        # Reminder asks on the course home; absent leaves the app as it is today.
        optin = await self._optin(context, "v3_android_course_map", course_optin.home)
        if optin is not None:
            result["optin"] = optin

        track_status = await CourseTrackService(self.session).status(context.user)
        hsk30_track = (track_status.get("tracks") or {}).get("hsk30") or {}
        hsk30_unlock = await Hsk30UnlockService(self.session).payment_eligibility(
            context.user,
            include_display_price=True,
        )
        result["hsk30"] = {
            "active_track": track_status.get("active_track") or "hsk20",
            "active_level": track_status.get("active_level") or str(
                getattr(context.user, "level", "") or ""
            ),
            "saved_level_hsk20": ((track_status.get("tracks") or {}).get("hsk20") or {}).get("level") or "hsk1",
            "saved_level_hsk30": hsk30_track.get("level") or "nhsk1",
            "has_saved_hsk30": bool(hsk30_track.get("has_state")),
            "access": hsk30_track.get("access") or {},
            "live_levels": list(hsk30_track.get("live_levels") or []),
            "new_badge": hsk30_track.get("new_badge") or {},
            "payment_enabled": bool(hsk30_unlock.get("payment_enabled")),
            "price_tjs": int(hsk30_unlock.get("price_tjs") or 0),
            "price_display": str(hsk30_unlock.get("price_display") or ""),
            "promo": await Hsk30PromoService(self.session).state(context.user),
        }

        # Required Starter 0 is a real prerequisite, not merely a visual card.
        # Keep completed history visible, but make every unfinished path node
        # unreachable until the server records the shared foundation event.
        if bool(foundation.get("required")) and not bool(foundation.get("completed")):
            for unit in result.get("units", []):
                if not isinstance(unit, dict):
                    continue
                for lesson in unit.get("lessons", []):
                    if not isinstance(lesson, dict) or lesson.get("status") == "done":
                        continue
                    lesson["status"] = "locked"
                    lesson["completion_allowed"] = False
                    lesson["completion_error"] = _FOUNDATION_REQUIRED_ERROR
                    lesson.pop("preview_half", None)
                    lesson.pop("locked_premium", None)
        loop = await CourseLearningLoopService(self.session).resolve_map(
            context.user, client="android", capability=learning_loop_capability,
        )
        await self.session.commit()
        if loop is not None:
            result["learning_loop"] = loop
        if widget_request is not None:
            current = await self._context(access_token)
            actor = SmartReminderActor(current.user.id, "android", device_id=current.device.id,
                                       session_id=current.session.id)
            result["widget_context"] = await SmartWidgetContextService(self.session).project(
                actor, widget_request, expected_level=result["level"],
                authenticated_until=datetime.fromtimestamp(current.claims["exp"], timezone.utc),
            )
        # Home presence: what the Android home screen may follow for this learner.
        # The rest times go with the widgets' own request; a plain map asks nothing of Smart.
        listed = is_open(self.settings, context.user.id)
        rest = await read_rest(self.session, context.user.id) if listed or widget_request is not None else None
        now = datetime.now(timezone.utc)
        result["home_presence"] = home_presence_flags(
            self.settings, context.user, rest=rest and rest.wire(), now=now,
            countdown=listed and not rest.tonight(now))
        return result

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
        current_track = before_track
        if target_track == current_track and level:
            status = await service.change_level(
                user,
                level,
                allow_locked_hsk30=True,
            )
        else:
            status = await service.switch(
                user,
                target_track=target_track,
                requested_level=level,
                allow_locked_hsk30=True,
            )
        after_level = str(getattr(user, "level", "") or "")
        after_track = service.track_for_level(after_level)
        if before_track != after_track or before_level != after_level:
            await CourseMiniAppAnalyticsService(self.session).record_server_event(
                event_name="course_track_switched",
                user_id=int(context.user.id),
                telegram_id=context.user.telegram_id,
                source="android_course_track",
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

    async def mark_hsk30_promo_shown(self, access_token: str) -> dict[str, Any]:
        context = await self._context(access_token)
        result = await Hsk30PromoService(self.session).mark_shown(context.user)
        if result.get("recorded"):
            await CourseMiniAppAnalyticsService(self.session).record_server_event(
                event_name="hsk30_promo_shown",
                user_id=int(context.user.id),
                telegram_id=context.user.telegram_id,
                source="android_course_track",
                level=str(getattr(context.user, "level", "") or ""),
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
        learning_loop_capability: str | None = None,
        offer_client: tuple[str, str] | None = None,
        country: str | None = None,
    ) -> dict[str, Any]:
        context = await self._require_foundation_complete(access_token)
        # The parent commits before returning, which expires ORM objects.
        user_id, telegram_id = context.user.id, context.user.telegram_id
        try:
            result = await super().lesson(
                access_token,
                lesson_order=lesson_order,
                access_ref=access_ref,
            )
        except DesktopCourseError as exc:
            if offer_client is not None:
                await pro_offer.attach(
                    self.session, self.settings, context.user, exc.detail, "lesson_limit",
                    client=offer_client[0], country=country)
            raise
        await self._record_lesson_start(user_id=user_id, telegram_id=telegram_id, result=result)
        result = with_android_card_count(result)
        # UIUX-008: only a lesson the learner can complete gets a plan; the
        # helper never raises and returns the unchanged lesson on any failure.
        lesson = result.get("lesson")
        if result.get("completion_allowed") and isinstance(lesson, dict):
            level = str(result.get("level") or "")
            order = int(result.get("lesson_order") or 0)
            # Learning Loop admission is read-only and fails to the base plan;
            # the parent's commit expired the user, so read it again first.
            loop_context = None
            if learning_loop_capability is not None:
                from app.services.course_exercise_receipt_service import learning_loop_lesson_context
                current = await self._context(access_token)
                loop_context = await learning_loop_lesson_context(
                    self.session, current.user, level=level, lesson_order=order,
                    capability=learning_loop_capability,
                )
            plan = await lesson_plan_for(
                self.session, self.settings, user_id=int(user_id),
                level=level, lesson_order=order, lesson=lesson, learning_loop=loop_context,
            )
            result["lesson"] = with_lesson_plan(lesson, plan)
            if loop_context is not None:
                # 4.2: passive offered/non-delivery fact; the parent already
                # committed the lesson, and a failure here changes nothing.
                from app.services.course_exercise_receipt_service import record_plan_observation
                await record_plan_observation(self.session, int(user_id), loop_context, plan,
                    client="android", level=level, lesson_order=order)
        return result

    async def _record_lesson_start(self, *, user_id: int, telegram_id: int | None, result: dict) -> None:
        """One start per account, level, lesson and UTC day, after the lesson
        was allowed. Best-effort: the lesson is already committed and returned
        unchanged whatever happens here."""
        level = str(result.get("level") or "")
        lesson_order = int(result.get("lesson_order") or 0)
        day = datetime.now(timezone.utc).date().isoformat()
        try:
            recorded = await CourseMiniAppAnalyticsService(self.session).record_server_event(
                event_name=ANDROID_LESSON_STARTED,
                telegram_id=telegram_id,
                user_id=user_id,
                source=f"{self.CLIENT_NAMESPACE}_course",
                level=level,
                lesson_order=lesson_order,
                dedupe_key=f"{self.CLIENT_NAMESPACE}-lesson-start:{level}:{lesson_order}:{day}",
                analytics_client="android",
            )
            if recorded.get("recorded"):
                await self.session.commit()
        except Exception:
            logger.exception("Android lesson start analytics failed")
            try:
                await self.session.rollback()
            except Exception:
                logger.exception("Android lesson start analytics rollback failed")

    async def skip_test_questions(
        self,
        access_token: str,
        *,
        lesson_order: int,
    ) -> dict[str, Any]:
        """Read the locked lesson's quiz without starting or opening the lesson.

        The Mini App builds its skip test from checked-in lesson cards. Android
        needs the same material before the normal lesson-order guard allows a
        lesson fetch. Foundation and course entitlement still apply, exactly as
        they do when the skip result is submitted, and no start is consumed.
        """
        await self._require_foundation_complete(access_token)
        context = await self._context(access_token)
        user = context.user
        level = self._level(user)
        lesson_order = int(lesson_order)
        if lesson_order <= 0:
            raise DesktopCourseError("invalid_lesson_order", status_code=422)
        total = total_parts(level)
        if not total or lesson_order > total:
            raise DesktopCourseError("course_no_lesson_found", status_code=404)
        access = await LessonAccessService(self.session).status(
            user,
            level=level,
            lesson_order=lesson_order,
            consume=False,
        )
        if not access["allowed"]:
            raise DesktopCourseError(
                access.get("error", "free_feature_limit_reached"),
                status_code=403,
                detail=access,
            )
        if not is_skip_test_part(level, lesson_order):
            raise DesktopCourseError("course_lesson_not_unlocked", status_code=403)
        lesson = self._read_json(
            COURSE_V3_DATA_ROOT / level / f"lesson_{lesson_order:02d}.json",
            error_code="course_lesson_load_failed",
        )
        if (
            str(lesson.get("level") or "").strip().lower() != level
            or int(lesson.get("lesson_id") or 0) != lesson_order
            or course_v3_lesson_card_count(lesson) <= 0
        ):
            raise DesktopCourseError("course_lesson_load_failed", status_code=500)
        questions = []
        for section_index, section in enumerate(lesson.get("sections") or [], start=1):
            if not isinstance(section, dict):
                continue
            section_no = int(section.get("section_no") or section_index)
            for card_no, card in enumerate(section.get("cards") or [], start=1):
                if isinstance(card, dict) and card.get("type") in _SKIP_CHOICE_TYPES:
                    questions.append({
                        "material_ref": f"lesson:{level}:{lesson_order}:section:{section_no}:card:{card_no}",
                        "card": card,
                    })
        # Native lesson cards also include a checkpoint's versioned exit ticket.
        ticket = lesson.get("exit_ticket") or {}
        for card_no, card in enumerate(ticket.get("cards") or [], start=1):
            if isinstance(card, dict) and card.get("type") in {"choice", "listen_choice"}:
                questions.append({
                    "material_ref": f"lesson:{level}:{lesson_order}:section:99:card:{card_no}",
                    "card": card,
                })
        return {
            "ok": True,
            "level": level,
            "lesson_order": lesson_order,
            "questions": questions,
        }

    async def unlock_lesson(
        self,
        access_token: str,
        *,
        lesson_order: int,
        score: int,
        expected_level: str | None = None,
    ) -> dict[str, Any]:
        await self._require_foundation_complete(access_token)
        return await super().unlock_lesson(
            access_token,
            lesson_order=lesson_order,
            score=score,
            expected_level=expected_level,
        )

    async def complete(
        self,
        access_token: str,
        *,
        lesson_order: int,
        event_id: str,
        mistakes: list[dict[str, Any]] | None = None,
        access_ref: str = "",
        expected_level: str | None = None,
        learning_loop_capability: str | None = None,
        run: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        await self._require_foundation_complete(access_token)
        context = await self._context(access_token)
        user_id = int(context.user.id)
        result_level = self._level(context.user)
        rank_before = await self._safe_rank(context.user)
        result = await super().complete(
            access_token,
            lesson_order=lesson_order,
            event_id=event_id,
            mistakes=mistakes,
            access_ref=access_ref,
            expected_level=expected_level,
            run=run,
        )
        if bool(result.get("duplicate")):
            rank_after = rank_before
        else:
            after_context = await self._context(access_token)
            rank_after = await self._safe_rank(after_context.user)
            self.finished_by = user_id
        result["rank_before"] = rank_before
        result["rank_after"] = rank_after
        # Outside the stored answer: a repeated completion is asked again now.
        optin = await self._optin(context, "v3_android_course_complete", course_optin.lesson_end,
                                  gamification=result.get("gamification") or {})
        if optin is not None:
            result["optin"] = optin
        if learning_loop_capability:
            from app.services.course_learning_loop_result_service import attach_learning_loop_result
            result = await attach_learning_loop_result(self.session, context.user, result,
                level=result_level, lesson_order=lesson_order, session_id=event_id, client="android",
                capability=learning_loop_capability)
        return result

    async def foundation(self, access_token: str) -> dict:
        """Return the checked-in Starter 0 payload used by the Mini App."""
        context = await self._context(access_token)
        try:
            lesson = json.loads(_FOUNDATION_SOURCE.read_text(encoding="utf-8"))
            foundation = lesson.get("foundation")
        except (OSError, json.JSONDecodeError) as exc:
            raise DesktopCourseError(
                "android_foundation_unavailable",
                status_code=503,
            ) from exc
        if not isinstance(foundation, dict) or not isinstance(foundation.get("cards"), list):
            raise DesktopCourseError("android_foundation_unavailable", status_code=503)
        if (
            str(foundation.get("id") or "") != COURSE_FOUNDATION_ID
            or int(foundation.get("version") or 0) != COURSE_FOUNDATION_VERSION
        ):
            raise DesktopCourseError("android_foundation_unavailable", status_code=503)

        status = await self._foundation_status(context.user)
        return {
            "ok": True,
            "foundation": foundation,
            "status": status,
        }

    async def complete_foundation(
        self,
        access_token: str,
        *,
        foundation_id: str,
        foundation_version: int,
        speaking_bonus: bool,
        event_id: str,
    ) -> dict:
        """Persist Starter 0 completion through the Mini App event contract."""
        if (
            str(foundation_id or "").strip() != COURSE_FOUNDATION_ID
            or int(foundation_version or 0) != COURSE_FOUNDATION_VERSION
        ):
            raise DesktopCourseError("android_foundation_invalid", status_code=409)
        dedupe_key = str(event_id or "").strip()[:120]
        if not dedupe_key:
            raise DesktopCourseError("android_request_invalid", status_code=422)

        context = await self._context(access_token)
        result = await CourseMiniAppProfileService(self.session).complete_foundation(
            context.user, foundation_id=foundation_id,
            foundation_version=foundation_version, speaking_bonus=speaking_bonus,
            event_id=dedupe_key, source="android_course",
        )
        if not result.get("ok"):
            raise DesktopCourseError("android_foundation_save_failed", status_code=503)
        await self.session.commit()
        return result

    async def onboarding_status(self, access_token: str) -> dict:
        """Return the canonical onboarding state for the authenticated learner."""
        context = await self._context(access_token)
        profile = await CourseMiniAppProfileService(self.session).get_or_create(
            context.user.id
        )
        track_status = await CourseTrackService(self.session).status(context.user)
        hsk30_unlock = await Hsk30UnlockService(self.session).payment_eligibility(
            context.user,
            include_display_price=True,
        )
        hsk30_track = (track_status.get("tracks") or {}).get("hsk30") or {}
        hsk30_access = hsk30_track.get("access") or {}
        completed = profile.onboarding_completed_at is not None
        optin = not completed and await self._optin(context, "v3_android_course_onboarding", course_optin.onboarding)
        await self.session.commit()
        return {
            "ok": True,
            "completed": completed,
            "li_enabled": bool(getattr(self.settings, "ANDROID_LI_ONBOARDING_ENABLED", False)),
            **({"optin": True} if optin else {}),
            "level": str(getattr(context.user, "level", "") or ""),
            "profile": {
                "goal": profile.goal,
                "goals": read_onboarding_goals(getattr(profile, "goals_json", None), primary_goal=profile.goal),
                "streak_target_days": getattr(profile, "streak_target_days", None),
                "preferred_focus": getattr(profile, "preferred_focus", None),
                "daily_minutes": profile.daily_minutes,
                "start_mode": profile.start_mode,
                "timezone_offset_minutes": profile.timezone_offset_minutes,
            },
            "hsk30": {
                "enabled": bool(hsk30_access.get("feature_enabled")),
                "allowed": bool(hsk30_access.get("allowed")),
                "paid_access": bool(hsk30_access.get("paid_access")),
                "permanently_unlocked": bool(
                    hsk30_access.get("permanently_unlocked")
                ),
                "payment_pending": bool(hsk30_access.get("payment_pending")),
                "provisional_access": bool(hsk30_access.get("provisional_access")),
                "payment_rejected": bool(hsk30_access.get("payment_rejected")),
                "live_levels": list(hsk30_track.get("live_levels") or []),
                "new_badge": hsk30_track.get("new_badge") or {},
                "payment_enabled": bool(hsk30_unlock.get("payment_enabled")),
                "price_tjs": int(hsk30_unlock.get("price_tjs") or 0),
                "price_display": str(hsk30_unlock.get("price_display") or ""),
            },
        }

    async def complete_onboarding(
        self,
        access_token: str,
        *,
        level: str,
        goal: str,
        daily_minutes: int,
        start_mode: str,
        language: str | None = None,
        timezone_offset_minutes: int = 0,
        activation_variant: str | None = None,
        goals: list[str] | None = None,
        streak_target_days: int | None = None,
        preferred_focus: str | None = None,
    ) -> dict:
        """Complete onboarding through the exact service used by the Mini App."""
        context = await self._context(access_token)
        guest_resume = activation_variant == "native_li_guest_v1"
        has_li_choices = any(value is not None for value in (goals, streak_target_days, preferred_focus))
        if (guest_resume or has_li_choices) and not getattr(self.settings, "ANDROID_LI_ONBOARDING_ENABLED", False):
            raise DesktopCourseError("android_li_onboarding_disabled", status_code=422)
        try:
            service = CourseMiniAppOnboardingService(self.session)
            if guest_resume:
                # get_or_create takes the same User lock as canonical saves.
                # Do not apply anonymous choices over a completed profile or
                # an account that has already started lessons.
                profile = await service.profile_service.get_or_create(context.user.id)
                progress = await service.engine.progress_repo.get_by_user_id(context.user.id, for_update=True)
                if profile.onboarding_completed_at is not None or (
                    progress and (progress.current_lesson_id or progress.completed_lessons_count)
                ):
                    raise DesktopCourseError("android_li_guest_not_fresh", status_code=409)
                tracks = (await CourseTrackService(self.session).status(context.user)).get("tracks") or {}
                if any(track.get("completed_lessons_count") for track in tracks.values()):
                    raise DesktopCourseError("android_li_guest_not_fresh", status_code=409)
                hsk30 = tracks.get("hsk30") or {}
                if is_hsk30_level(level) and (
                    not (hsk30.get("access") or {}).get("allowed") or level not in (hsk30.get("live_levels") or [])
                ):
                    raise DesktopCourseError("android_li_guest_track_locked", status_code=403)
            return await service.complete(
                context.user,
                level=level,
                goal=goal,
                daily_minutes=daily_minutes,
                start_mode=start_mode,
                language=language,
                timezone_offset_minutes=timezone_offset_minutes,
                activation_variant=activation_variant,
                goals=goals, streak_target_days=streak_target_days, preferred_focus=preferred_focus,
                analytics_client="android",
            )
        except ValueError as exc:
            raise DesktopCourseError("android_request_invalid", status_code=422) from exc

    async def year_review(self, access_token: str) -> dict:
        """ALR-19: the same read-only year in review as the Mini App and the PWA."""
        from app.services import course_year_review

        context = await self._context(access_token)
        return {"ok": True, "review": await course_year_review.review_for(self.session, context.user.id)}

    async def streak_month(self, access_token: str, month: str | None) -> dict:
        """The same month of the streak calendar as the Mini App and the PWA."""
        context = await self._context(access_token)
        try:
            value = await course_streak_journey.calendar(self.session, self.settings, context.user.id, month)
        except ValueError as exc:
            raise DesktopCourseError("android_request_invalid", status_code=422) from exc
        if value is None:
            raise DesktopCourseError("streak_month_unavailable", status_code=404)
        return {"ok": True, "month": value}

    async def set_study_preferences(
        self,
        access_token: str,
        *,
        goal: str | None = None,
        daily_minutes: int | None = None,
        preferred_focus: str | None = None,
        daily_goal_xp: int | None = None,
        streak_target_days: int | None = None,
        moment=None,
        streak_repair: bool = False,
        study_time: StudyTimeChange | None = None,
        offer_report: pro_offer.OfferReport | None = None,
        offer_client: str = "",
        optin: course_optin.OptinReport | None = None,
    ) -> dict:
        """Persist the same progressive-personalization answers as Mini App."""
        study_answer = not (
            goal is None
            and daily_minutes is None
            and preferred_focus is None
            and daily_goal_xp is None
        )
        if (not study_answer and streak_target_days is None and moment is None and not streak_repair
                and study_time is None and offer_report is None and optin is None):
            raise DesktopCourseError("android_request_invalid", status_code=422)
        if streak_target_days is not None and streak_target_days not in course_moments.GOAL_LADDER:
            raise DesktopCourseError("android_request_invalid", status_code=422)

        context = await self._context(access_token)
        if streak_target_days is not None and not course_streak_journey.goal_allowed(
                self.settings, context.user.id, streak_target_days):
            raise DesktopCourseError("android_request_invalid", status_code=422)
        progress = await self._progress(context.user, for_update=True)
        service = CourseMiniAppProfileService(self.session)
        profile = await service.get_or_create(context.user.id)
        before = (profile.goal, profile.daily_minutes, profile.preferred_focus)

        # A request that only carries the streak goal or a moment report
        # leaves the study answers exactly as they are.
        if study_answer:
            next_goal = str(goal or profile.goal)
            next_minutes = int(daily_minutes if daily_minutes is not None else profile.daily_minutes)
            try:
                await service.save_preferences(
                    profile,
                    goal=next_goal,
                    daily_minutes=next_minutes,
                    start_mode=profile.start_mode,
                    timezone_offset_minutes=profile.timezone_offset_minutes,
                    preferred_focus=preferred_focus,
                    goal_explicit=goal is not None,
                )
            except (TypeError, ValueError) as exc:
                raise DesktopCourseError("android_request_invalid", status_code=422) from exc

        if streak_repair:
            # ALR-05: the same Pro monthly repair as the Mini App and the PWA.
            if await CourseGamificationService(self.session).repair_streak(context.user, profile) is None:
                raise DesktopCourseError("streak_repair_unavailable", status_code=409)

        if streak_target_days is not None:
            profile.streak_target_days = int(streak_target_days)

        if daily_goal_xp is not None:
            # The same setter the Mini App's preferences endpoint calls, so the
            # two clients cannot clamp or store it differently.
            try:
                await service.set_daily_goal_xp(profile, daily_goal_xp)
            except (TypeError, ValueError) as exc:
                raise DesktopCourseError("android_request_invalid", status_code=422) from exc

        # Re-sending the same answers must not reshuffle today's plan.
        if (profile.goal, profile.daily_minutes, profile.preferred_focus) != before:
            profile.daily_plan_key = None
            profile.daily_plan_json = None
        # The same acknowledgement as the Mini App's preferences call, applied
        # after the goal so `moment_completed` records the saved value.
        await course_moments.record_ack(self.session, profile, context.user.id, moment)
        await pro_offer.record_report(self.session, self.settings, profile, context.user.id,
                                      offer_report, client=offer_client)
        chosen = {}
        if study_time is not None:
            # ALR-31: the same journaled writer and answer as the web clients.
            try:
                chosen["study_time"] = await study_time_service.apply(
                    self.session, context.user, SmartReminderActor(
                        context.user.id, "android", device_id=context.device.id,
                        session_id=context.session.id), study_time)
            except SmartReminderError as exc:
                raise DesktopCourseError(exc.code, status_code=exc.status) from None
        if optin is not None:
            fresh = await course_optin.record(
                self.session, context.user, profile, self.settings, optin, channel="android",
                device_id=context.device.id)
            if fresh is not None:
                chosen["optin"] = fresh
        await self.session.commit()
        return {
            "ok": True,
            "study_setup": service.study_setup(
                profile,
                completed_parts=int(progress.completed_lessons_count or 0),
            ),
            "streak_target_days": getattr(profile, "streak_target_days", None),
            **chosen,
        }

    async def open_reward_chest(self, access_token: str) -> dict:
        """Open the exact same server-owned chest the Mini App opens."""
        context = await self._context(access_token)
        user = await self._locked_context_user(context)
        result = await CourseGamificationService(self.session).open_reward_chest(user)
        await self.session.commit()
        return result
