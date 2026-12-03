"""Shared course start reservations and map access for all clients.

A lesson is one numbered mini lesson, as displayed on the course map. Starting
it reserves one slot. Reopening/completing that lesson never spends another.
"""
from sqlalchemy import select

from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.user import User
from app.services.entitlements import actions as A
from app.services.entitlements import decision as D
from app.services.entitlements.engine import EntitlementEngine
from app.services.entitlements.limits_config import WINDOW_NONE
from app.services.entitlements.state import EntitlementState, resolve_state
from app.services.course_miniapp_access_service import COURSE_DAILY_EVENT_NAME
from app.services.course_access_policy_service import CourseAccessPolicyService
from app.services.course_track_service import CourseTrackService


class LessonAccessService:
    def __init__(self, session):
        self.session = session

    @staticmethod
    def reference(level, lesson_order):
        return f"lesson:{level}:{int(lesson_order)}"

    async def _reserved(self, user, reference):
        result = await self.session.execute(select(CourseMiniAppEvent.id).where(
            CourseMiniAppEvent.user_id == user.id,
            CourseMiniAppEvent.event_name == COURSE_DAILY_EVENT_NAME,
            CourseMiniAppEvent.session_id == "lesson",
            CourseMiniAppEvent.dedupe_key.endswith(f":ref:{reference}"),
        ).limit(1))
        return result.scalar_one_or_none() is not None

    async def status(self, user, *, level, lesson_order, completed=0, consume=False, bot=None,
                     limit_hit_in_transaction=False):
        """``limit_hit_in_transaction`` is only for a caller that commits after
        a denial: a denied start then records limit_hit in this transaction."""
        # Serialize starts across Mini App, bot, Android and desktop.
        if consume:
            await self.session.execute(select(User.id).where(User.id == user.id).with_for_update())
        engine = EntitlementEngine(self.session)
        state = resolve_state(user)
        unlimited_course_access = state in {
            EntitlementState.PRO_ACTIVE,
            EntitlementState.TEMP_ACCESS,
        }
        decision = (
            D.allow(
                action=A.LESSON_START,
                state=state,
                limit=None,
                used=0,
                window=WINDOW_NONE,
            )
            if unlimited_course_access
            else await engine.check(user, A.LESSON_START)
        )
        payload = decision.as_dict(language=getattr(user, "language", "ru"))
        reference = self.reference(level, lesson_order)
        if state == EntitlementState.BLOCKED:
            return payload

        # HSK 3.0 access (subscription or one-time unlock) only opens the
        # VERSION/TRACK. It must never turn a free learner into Pro or bypass
        # the centrally configured lesson.start limit.
        hsk30_access_payload = None
        normalized_level = str(level or "").strip().lower()
        if normalized_level.startswith("nhsk"):
            track_service = CourseTrackService(self.session)
            hsk30_access = await track_service.hsk30_access(user)
            access_payload = hsk30_access.payload()
            if not hsk30_access.allowed:
                return {
                    **payload,
                    "ok": False,
                    "allowed": False,
                    "error": hsk30_access.reason,
                    "hsk30_access": access_payload,
                    "limit": None,
                    "remaining": None,
                    "window": "none",
                    "reset_at": None,
                }
            if not await track_service.hsk30_feature.is_level_live(normalized_level):
                return {
                    **payload,
                    "ok": False,
                    "allowed": False,
                    "error": "hsk30_level_not_live",
                    "hsk30_access": {
                        **access_payload,
                        "level_live": False,
                    },
                    "limit": None,
                    "remaining": None,
                    "window": "none",
                    "reset_at": None,
                }
            hsk30_access_payload = {
                **access_payload,
                "level_live": True,
            }

        if (await CourseAccessPolicyService(self.session).get_policy()).free_active:
            free_payload = {
                **payload,
                "ok": True,
                "allowed": True,
                "policy_free": True,
                "limit": None,
                "remaining": None,
                "window": "none",
                "reset_at": None,
            }
            if hsk30_access_payload is not None:
                free_payload["hsk30_access"] = hsk30_access_payload
            return free_payload

        if lesson_order <= completed or await self._reserved(user, reference):
            idempotent_payload = {
                **payload,
                "ok": True,
                "allowed": True,
                "idempotent": True,
            }
            if hsk30_access_payload is not None:
                idempotent_payload["hsk30_access"] = hsk30_access_payload
            return idempotent_payload

        if consume and not unlimited_course_access:
            decision = await engine.consume(
                user, A.LESSON_START, ref=reference, notify_bot=bot,
                limit_hit_in_transaction=limit_hit_in_transaction,
            )
            payload = decision.as_dict(language=getattr(user, "language", "ru"))

        if hsk30_access_payload is not None:
            payload = {**payload, "hsk30_access": hsk30_access_payload}
        return payload

    async def apply_map(self, data, user, *, level, completed):
        status = await self.status(user, level=level, lesson_order=completed + 1, completed=completed)
        data["lesson_limit"] = status
        for unit in data.get("units", []):
            for lesson in unit.get("lessons", []):
                n = int(lesson.get("n") or 0)
                done = n <= completed
                current = n == completed + 1
                for key in ("preview_half", "locked_premium", "ad_required", "ad_unlockable", "completion_error"):
                    lesson.pop(key, None)
                # Progress owns the current marker; entitlement owns access.
                # A spent allowance must keep the next node visible and tappable.
                lesson["status"] = "done" if done else "current" if current else "locked"
                lesson["completion_allowed"] = done or (current and status["allowed"])
                if current and not status["allowed"]:
                    lesson["locked_premium"] = True
                    lesson["completion_error"] = status.get("error", "free_feature_limit_reached")
                elif not done and not current:
                    lesson["completion_error"] = "course_lesson_not_unlocked"
            if any(x.get("status") in {"done", "current"} for x in unit.get("lessons", [])):
                unit.pop("status", None)
            else:
                unit["status"] = "locked"
