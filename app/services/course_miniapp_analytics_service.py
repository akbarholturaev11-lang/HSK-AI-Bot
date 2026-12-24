import json
import logging
from datetime import datetime, timezone
from typing import Any, Literal

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.db.models.course_miniapp_event import (
    CLIENT_COURSE_MINIAPP_EVENT_NAMES,
    COURSE_MINIAPP_EVENT_NAMES,
    CourseMiniAppEvent,
)
from app.db.models.user import User


MAX_EVENT_PAYLOAD_CHARS = 8000
AnalyticsClient = Literal["telegram", "iphone_pwa", "android"]
# A verified route identifies the client reporting an observed start, not a
# grade or authorization. Leave other browser telemetry unchanged.
ATTRIBUTED_CLIENT_EVENTS = frozenset({
    "lesson_started", "section_started", "section_completed", "foundation_started",
    "training_started", "test_started", "mistake_review_started",
})
logger = logging.getLogger(__name__)

# Server-side notifications and billing/admin transitions are not evidence that
# the learner opened a client or studied. They must not inflate active users.
PASSIVE_SERVER_EVENT_NAMES = frozenset({
    "learning_loop_assigned", "learning_loop_shadow_seen", "learning_loop_fallback",
    "learning_loop_receipt_issued", "learning_loop_receipt_started", "learning_loop_receipt_shown",
    "learning_loop_receipt_revealed", "learning_loop_receipt_answered", "learning_loop_receipt_key_exposed",
    "learning_loop_mission_demonstrated", "learning_loop_result_baseline",
    "learning_loop_plan_observed", "learning_loop_receipt_exit", "learning_loop_receipt_audio",
    "learning_loop_receipt_fallback",
    "subscription_approved",
    "motivation_lesson_unfinished_sent",
    "d1_recovery_assigned",
    "d1_recovery_sent",
    "d1_recovery_send_failed",
    "sales_offer_assigned",
    # Adaptive review happens inside a lesson that already records activity;
    # keeping it passive leaves learner activity identical with the flag on/off.
    "adaptive_assigned",
    "adaptive_answer_verified",
    "adaptive_shadow_planned",
    # The app opens this daily widget offer by itself; seeing it is not activity.
    "android_widget_daily_prompt_viewed",
    # A moment follows the activity that earned it; seeing it is not activity.
    "moment_shown",
    "moment_completed",
    # Choosing a study time is a setting, not study.
    "study_time_saved",
    # Seeing or answering a Pro offer is not study.
    "pro_offer_shown",
    "pro_offer_answered",
    # An ask or an offer opens by itself, and an answer to it is a setting.
    "optin_shown", "optin_answered", "optin_system_result", "reminder_state_changed",
    "widget_offer_shown", "widget_offer_answered",
    # A widget leaves the home screen while the app is closed.
    "android_widget_removed",
    # The countdown card is drawn by itself, and its tap is already counted
    # as the notification's own open.
    "android_streak_countdown_shown", "android_streak_countdown_opened",
    # The app open already refreshed the learner; keeping an opened section
    # passive leaves every activity number as it was.
    "practice_section_opened",
})


class CourseMiniAppAnalyticsService:
    CLIENT_EVENT_NAMES = frozenset(CLIENT_COURSE_MINIAPP_EVENT_NAMES)

    def __init__(self, session):
        self.session = session

    @staticmethod
    def trusted_client_payload(payload: dict[str, Any] | None, user) -> dict[str, Any]:
        """Copy client telemetry and replace spoofable learner-entry metadata."""
        trusted = dict(payload or {})
        entry_level = str(getattr(user, "level", "") or "").strip().lower()
        trusted["entry_level"] = entry_level or None
        return trusted

    @staticmethod
    def _payload_json(payload: dict[str, Any] | None, *, analytics_client: AnalyticsClient | None = None) -> str | None:
        if analytics_client is not None:
            # Readers match the server key as the document's final key. A caller
            # `client` already in the dict would keep its earlier position (and
            # the row would silently leave every platform), so it never survives.
            payload = {key: value for key, value in (payload or {}).items() if key != "client"}
            tagged = json.dumps({**payload, "client": analytics_client},
                                ensure_ascii=False, default=str, separators=(",", ":"))
            if len(tagged) <= MAX_EVENT_PAYLOAD_CHARS:
                return tagged
            # Some existing events also hold grading/attempt snapshots. An
            # optional attribution field must never cause their truncation.
            # The row then counts in Overall only; log that it happened.
            logger.warning("Course analytics client tag omitted: tagged payload exceeds %s chars",
                           MAX_EVENT_PAYLOAD_CHARS)
        if not payload:
            return None
        encoded = json.dumps(payload, ensure_ascii=False, default=str, separators=(",", ":"))
        if len(encoded) <= MAX_EVENT_PAYLOAD_CHARS:
            return encoded
        return json.dumps(
            {"truncated": True, "preview": encoded[: MAX_EVENT_PAYLOAD_CHARS - 80]},
            ensure_ascii=False,
            separators=(",", ":"),
        )

    async def _record(
        self,
        *,
        event_name: str,
        telegram_id: int | None = None,
        user_id: int | None = None,
        source: str = "course_miniapp",
        level: str | None = None,
        lesson_id: int | None = None,
        lesson_order: int | None = None,
        session_id: str | None = None,
        dedupe_key: str | None = None,
        payload: dict[str, Any] | None = None,
        analytics_client: AnalyticsClient | None = None,
    ) -> dict:
        event_name = str(event_name or "").strip()
        if event_name not in COURSE_MINIAPP_EVENT_NAMES:
            return {"ok": False, "error": "course_event_not_allowed"}
        if not user_id and not telegram_id:
            return {"ok": False, "error": "course_event_user_required"}

        # Only real learner-facing activity can refresh last_active_at.
        # Background reminders and admin payment approval are passive events.
        if event_name not in PASSIVE_SERVER_EVENT_NAMES:
            await self._touch_user_active(telegram_id, user_id=user_id)
        owner = (CourseMiniAppEvent.user_id == int(user_id) if user_id is not None
                 else CourseMiniAppEvent.telegram_id == int(telegram_id))

        source = str(source or "course_miniapp").strip()[:40] or "course_miniapp"
        level = (str(level).strip()[:32] if level else None) or None
        session_id = (str(session_id).strip()[:80] if session_id else None) or None
        dedupe_key = (str(dedupe_key).strip()[:120] if dedupe_key else None) or None

        if dedupe_key:
            existing_result = await self.session.execute(
                select(CourseMiniAppEvent.id).where(
                    owner,
                    CourseMiniAppEvent.event_name == event_name,
                    CourseMiniAppEvent.dedupe_key == dedupe_key,
                )
            )
            if existing_result.scalar_one_or_none():
                return {"ok": True, "recorded": False, "duplicate": True}

        item = CourseMiniAppEvent(
            user_id=user_id,
            telegram_id=int(telegram_id) if telegram_id is not None else None,
            event_name=event_name,
            source=source,
            level=level,
            lesson_id=lesson_id,
            lesson_order=lesson_order,
            session_id=session_id,
            dedupe_key=dedupe_key,
            payload_json=self._payload_json(payload, analytics_client=analytics_client),
        )
        try:
            async with self.session.begin_nested():
                self.session.add(item)
                await self.session.flush()
        except IntegrityError:
            if dedupe_key:
                duplicate_result = await self.session.execute(
                    select(CourseMiniAppEvent.id).where(
                        owner,
                        CourseMiniAppEvent.event_name == event_name,
                        CourseMiniAppEvent.dedupe_key == dedupe_key,
                    )
                )
                if duplicate_result.scalar_one_or_none():
                    return {"ok": True, "recorded": False, "duplicate": True}
            raise
        return {"ok": True, "recorded": True, "duplicate": False}

    async def _touch_user_active(self, telegram_id: int | None, *, user_id: int | None = None) -> None:
        try:
            await self.session.execute(
                update(User)
                .where(User.id == int(user_id) if user_id is not None else User.telegram_id == int(telegram_id))
                .values(last_active_at=datetime.now(timezone.utc))
            )
        except Exception:
            logger.exception("Failed to update last_active_at for %s", telegram_id)

    async def record_client_event(self, **kwargs) -> dict:
        if kwargs.get("event_name") not in self.CLIENT_EVENT_NAMES:
            return {"ok": False, "error": "course_client_event_not_allowed"}
        return await self._record_safely(**kwargs)

    async def record_server_event(self, **kwargs) -> dict:
        return await self._record_safely(**kwargs)

    async def _record_safely(self, **kwargs) -> dict:
        try:
            # Analytics is best-effort. Isolate it in a savepoint so a telemetry
            # failure can never roll back the caller's course/payment mutation.
            async with self.session.begin_nested():
                return await self._record(**kwargs)
        except Exception:
            logger.exception("Failed to record Course Mini App event: %s", kwargs.get("event_name"))
            return {"ok": False, "recorded": False, "error": "course_event_write_failed"}
