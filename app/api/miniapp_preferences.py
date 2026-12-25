"""Mini App o'quv preferensiyalari: kunlik vaqt, fokus va XP maqsadi.

Onboarding faqat DARAJA va MAQSADni so'raydi — ular birinchi darsdan oldin
ham ma'noli javob beriladigan savollar. Kunlik vaqt va "nimaga urg'u
beraylik" esa birinchi darsdan KEYIN so'raladi: hali bir dars ham
ko'rmagan o'quvchidan buni so'rash past signal beradi.

`daily_goal_xp` ilgari Mini App ichidagi oddiy JS o'zgaruvchi edi
(`dailyGoal=50`) va hech qayerga saqlanmasdi: foydalanuvchi profilda
tanlagan maqsad ilova qayta ochilganda yo'qolardi. Endi server saqlaydi.

Bu router hech qanday kirish/limit qoidasiga tegmaydi — u faqat
o'quvchining o'z sozlamasini yozadi.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Annotated, Callable, Literal, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.config import settings
from app.repositories.user_repo import UserRepository
from app.services import course_moments, course_streak_journey, study_time
from app.services.course_miniapp_profile_service import (
    COURSE_DAILY_MINUTES,
    CourseMiniAppProfileService,
)
from app.services.pro_offer import OfferReport, record_report
from app.services.smart_reminder_preferences import SmartReminderActor, SmartReminderError
from app.services.course_optin import OptinReport
from app.services.study_time import StudyTimeChange
from app.services.telegram_webapp_auth import (
    extract_fresh_verified_webapp_user_id, extract_verified_webapp_user_id,
)


logger = logging.getLogger(__name__)

MAX_PREFERENCES_BODY_BYTES = 4 * 1024
MAX_INIT_DATA_CHARS = 4096

PreferredFocus = Literal["speaking", "listening", "vocabulary", "grammar", "none"]
CourseGoal = Literal[
    "hsk_exam", "study_china", "work_china", "daily_communication", "travel"
]


class PreferencesError(RuntimeError):
    def __init__(self, code: str, *, status_code: int):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


YearReviewCard = Literal[
    "intro", "days", "lessons", "xp", "words", "streak", "level", "reveal", "persona", "share",
]


class MomentAck(BaseModel):
    """ALR-15: a client reports a once-only moment shown or completed.

    ALR-18 adds ``goal-reached:<start>:<goal>`` (``shown``/``goal``/``close``)
    and ``record:<day>:<streak>`` (``shown``/``close``).
    ALR-19 adds the year in review (``year:YYYY``), whose report may name the
    card it came from and may be ``share`` or ``done``.
    ALR-20 adds the week's and the month's recap (``week:<monday>``,
    ``month:<yyyy-mm>``), reported like the year in review.
    """

    model_config = ConfigDict(extra="forbid")

    key: str = Field(
        pattern=r"^(ignite:\d{4}-\d{2}-\d{2}|year:\d{4}|(goal-reached|record):\d{4}-\d{2}-\d{2}:\d{1,4}|(freeze-used|earnback-done|comeback|week):\d{4}-\d{2}-\d{2}|widget-look:\d{4}-\d{2}-\d{2}:\d{1,2}|month:\d{4}-\d{2})$",
        max_length=32,
    )
    action: Literal["shown", "goal", "close", "share", "done"]
    card: Optional[YearReviewCard] = None


class CoursePreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Maqsad savoli onboardingga keyin qo'shilgani uchun eski o'quvchilardan
    # u birinchi darsdan keyin so'raladi.
    goal: Optional[CourseGoal] = None
    daily_minutes: Optional[int] = None
    preferred_focus: Optional[PreferredFocus] = None
    # `None` yuborish "avto rejimga qaytar" degani emas — maydonni umuman
    # yubormaslik "tegma" degani. Avtoga qaytarish uchun `auto` yuboriladi.
    daily_goal_xp: Optional[Annotated[int, Field(ge=10, le=500)]] = None
    daily_goal_auto: bool = False
    # Bu maydon mavjud CourseMiniAppProfile CHECK constraintiga mos. 50 dan
    # yuqorisi faqat seriya yo'li ochiq o'quvchida (course_streak_journey).
    streak_target_days: Optional[Literal[7, 14, 30, 50, 75, 100, 150, 200, 250, 300, 365]] = None
    # ALR-15: acknowledging a moment rides on this call so Telegram and the
    # PWA share one authenticated path; the goal is saved in the same request.
    moment: Optional[MomentAck] = None
    # ALR-05: the Pro learner's explicit monthly streak repair.
    streak_repair: bool = False
    # ALR-31: the learner's own study time (streak screen and Settings).
    study_time: Optional[StudyTimeChange] = None
    # What the learner did with a Pro offer.
    pro_offer: Optional[OfferReport] = None
    # What happened to a reminder ask on this phone (the installed web app only).
    optin: Optional[OptinReport] = None

    @model_validator(mode="after")
    def _at_least_one_change(self):
        if (
            self.goal is None
            and self.daily_minutes is None
            and self.preferred_focus is None
            and self.daily_goal_xp is None
            and not self.daily_goal_auto
            and self.streak_target_days is None
            and self.moment is None
            and not self.streak_repair
            and self.study_time is None
            and self.pro_offer is None
            and self.optin is None
        ):
            raise ValueError("no preference supplied")
        if self.daily_minutes is not None and self.daily_minutes not in COURSE_DAILY_MINUTES:
            raise ValueError("unknown daily_minutes")
        if self.daily_goal_xp is not None and self.daily_goal_auto:
            raise ValueError("daily_goal_xp and daily_goal_auto are exclusive")
        return self


class PreferencesRequest(CoursePreferencesUpdate):
    initData: str = Field(default="", max_length=MAX_INIT_DATA_CHARS)


async def validated_preferences_payload(
    request: Request, model: type[CoursePreferencesUpdate]
) -> CoursePreferencesUpdate:
    content_type = str(request.headers.get("Content-Type", "") or "")
    if content_type.split(";", 1)[0].strip().lower() != "application/json":
        raise PreferencesError("preferences_request_invalid", status_code=415)

    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_PREFERENCES_BODY_BYTES:
            raise PreferencesError("preferences_request_too_large", status_code=413)
    try:
        return model.model_validate_json(bytes(body))
    except (ValidationError, ValueError, TypeError) as exc:
        raise PreferencesError("preferences_request_invalid", status_code=422) from exc


class StreakMonthRequest(BaseModel):
    """The month the streak window shows; none is the learner's current one."""

    model_config = ConfigDict(extra="forbid")

    month: Optional[str] = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


async def streak_month_asked(request: Request) -> str | None:
    return (await validated_preferences_payload(request, StreakMonthRequest)).month


def streak_month_response(month: dict | None, *, invalid: bool = False) -> JSONResponse:
    """Closed for this learner is a plain 404, as if it did not exist."""
    if invalid:
        status, content = 422, {"ok": False, "error": "preferences_request_invalid"}
    elif month is None:
        status, content = 404, {"ok": False, "error": "streak_month_unavailable"}
    else:
        status, content = 200, {"ok": True, "month": month}
    return JSONResponse(status_code=status, content=content, headers={"Cache-Control": "no-store"})


async def apply_study_time(session, user, actor, change: StudyTimeChange) -> dict:
    """ALR-31: one learner's study time through the journaled Smart writer."""
    try:
        return await study_time.apply(session, user, actor, change)
    except SmartReminderError as exc:
        raise PreferencesError(exc.code, status_code=exc.status) from None


async def apply_course_preferences(service, user_id: int, payload: CoursePreferencesUpdate, user=None):
    profile = await service.get_or_create(user_id)
    if payload.streak_repair:
        # Imported here: the gamification service imports this module's peers.
        from app.services.course_gamification_service import CourseGamificationService

        repaired = None
        if user is not None:
            repaired = await CourseGamificationService(service.session).repair_streak(user, profile)
        if repaired is None:
            raise PreferencesError("streak_repair_unavailable", status_code=409)
    before = (
        getattr(profile, "goal", None),
        getattr(profile, "daily_minutes", None),
        getattr(profile, "preferred_focus", None),
    )
    if payload.goal is not None:
        profile.goal = payload.goal
        # O'quvchi maqsadni O'ZI tanladi — endi qayta so'ralmaydi.
        if getattr(profile, "goal_chosen_at", None) is None:
            profile.goal_chosen_at = datetime.now(timezone.utc)
    if payload.daily_minutes is not None:
        profile.daily_minutes = int(payload.daily_minutes)
    if payload.preferred_focus is not None:
        profile.preferred_focus = payload.preferred_focus
    if payload.streak_target_days is not None:
        if not course_streak_journey.goal_allowed(settings, user_id, payload.streak_target_days):
            raise PreferencesError("preferences_request_invalid", status_code=422)
        profile.streak_target_days = int(payload.streak_target_days)
    if payload.daily_goal_auto:
        await service.set_daily_goal_xp(profile, None)
    elif payload.daily_goal_xp is not None:
        await service.set_daily_goal_xp(profile, payload.daily_goal_xp)
    # Sozlama o'zgarsa bugungi reja qayta qurilishi kerak: aks
    # holda o'quvchi kunlik vaqtni qisqartirib ham eski, uzun
    # rejani ko'rib turaverardi.
    # Re-sending the same values must not reshuffle the day's plan.
    after = (profile.goal, profile.daily_minutes, profile.preferred_focus)
    if after != before:
        profile.daily_plan_key = None
        profile.daily_plan_json = None
    if payload.moment is not None:
        # Applied after the goal so `moment_completed` records the saved value.
        await course_moments.record_ack(service.session, profile, user_id, payload.moment)
    return profile


def course_preferences_payload(profile) -> dict:
    return {
        "goal": profile.goal,
        "goal_chosen": getattr(profile, "goal_chosen_at", None) is not None,
        "daily_minutes": profile.daily_minutes,
        "preferred_focus": profile.preferred_focus,
        "daily_goal_xp": CourseMiniAppProfileService.resolve_daily_goal_xp(profile),
        "daily_goal_is_custom": profile.daily_goal_xp is not None,
        "streak_target_days": getattr(profile, "streak_target_days", None),
        "plan_size": CourseMiniAppProfileService.daily_plan_size(profile.daily_minutes),
    }


def create_miniapp_preferences_router(
    *,
    session_factory,
    settings_obj,
    profile_service_factory: Callable[..., CourseMiniAppProfileService] = (
        CourseMiniAppProfileService
    ),
) -> APIRouter:
    router = APIRouter(tags=["miniapp-preferences"])

    def _telegram_id(request: Request, payload: PreferencesRequest) -> int:
        """The signed Telegram learner; a new study time needs proof from today."""
        init_data = (
            str(request.headers.get("X-Telegram-Init-Data", "") or "")
            or str(payload.initData or "")
        )[:MAX_INIT_DATA_CHARS]
        telegram_id = (
            extract_verified_webapp_user_id(init_data, settings_obj.BOT_TOKEN)
            if init_data
            else None
        )
        if telegram_id and payload.study_time is not None and payload.study_time.writes:
            # The same age limit as the Smart preferences endpoint.
            telegram_id = extract_fresh_verified_webapp_user_id(
                init_data, settings_obj.BOT_TOKEN, max_age_seconds=86400)
        if not telegram_id:
            raise PreferencesError("invalid_telegram_init_data", status_code=401)
        return int(telegram_id)

    @router.post("/api/v3/year-review")
    async def miniapp_year_review(request: Request):
        """ALR-19: the signed Telegram learner's own year in review (read-only)."""
        from app.services import course_year_review

        init_data = str(request.headers.get("X-Telegram-Init-Data", "") or "")[:MAX_INIT_DATA_CHARS]
        telegram_id = (
            extract_verified_webapp_user_id(init_data, settings_obj.BOT_TOKEN) if init_data else None
        )
        if not telegram_id:
            return JSONResponse(
                status_code=401,
                content={"ok": False, "error": "invalid_telegram_init_data"},
                headers={"Cache-Control": "no-store"},
            )
        try:
            async with session_factory() as session:
                user = await UserRepository(session).get_by_telegram_id(int(telegram_id))
                if not user:
                    return JSONResponse(
                        status_code=403,
                        content={"ok": False, "error": "access_start_first"},
                        headers={"Cache-Control": "no-store"},
                    )
                review = await course_year_review.review_for(session, user.id)
            return JSONResponse(
                content={"ok": True, "review": review},
                headers={"Cache-Control": "no-store"},
            )
        except Exception:
            logger.exception("Mini App year review failed")
            return JSONResponse(
                status_code=503,
                content={"ok": False, "error": "year_review_unavailable"},
                headers={"Cache-Control": "no-store"},
            )

    @router.post("/api/v3/streak/month")
    async def miniapp_streak_month(request: Request):
        """One month of the signed Telegram learner's own streak calendar (read-only)."""
        try:
            asked = await streak_month_asked(request)
            init_data = str(request.headers.get("X-Telegram-Init-Data", "") or "")[:MAX_INIT_DATA_CHARS]
            telegram_id = (
                extract_verified_webapp_user_id(init_data, settings_obj.BOT_TOKEN) if init_data else None
            )
            if not telegram_id:
                raise PreferencesError("invalid_telegram_init_data", status_code=401)
            async with session_factory() as session:
                user = await UserRepository(session).get_by_telegram_id(int(telegram_id))
                if not user:
                    raise PreferencesError("access_start_first", status_code=403)
                month = await course_streak_journey.calendar(session, settings_obj, user.id, asked)
            return streak_month_response(month)
        except PreferencesError as exc:
            return JSONResponse(status_code=exc.status_code, content={"ok": False, "error": exc.code},
                                headers={"Cache-Control": "no-store"})
        except ValueError:
            return streak_month_response(None, invalid=True)
        except Exception:
            logger.exception("Mini App streak month failed")
            return JSONResponse(status_code=503, content={"ok": False, "error": "streak_month_unavailable"},
                                headers={"Cache-Control": "no-store"})

    @router.post("/api/v3/preferences")
    async def miniapp_preferences(request: Request):
        try:
            payload = await validated_preferences_payload(request, PreferencesRequest)
            if payload.optin is not None:
                # Telegram has no system permission of ours to ask for.
                raise PreferencesError("preferences_request_invalid", status_code=422)
            telegram_id = _telegram_id(request, payload)
            async with session_factory() as session:
                user = await UserRepository(session).get_by_telegram_id(telegram_id)
                if not user:
                    return JSONResponse(
                        status_code=403,
                        content={"ok": False, "error": "access_start_first"},
                        headers={"Cache-Control": "no-store"},
                    )
                service = profile_service_factory(session)
                profile = await apply_course_preferences(service, user.id, payload, user=user)
                await record_report(session, settings_obj, profile, user.id, payload.pro_offer, client="telegram")
                chosen = {}
                if payload.study_time is not None:
                    chosen["study_time"] = await apply_study_time(
                        session, user, SmartReminderActor(user.id, "telegram", telegram_id=telegram_id),
                        payload.study_time)
                await session.commit()
                body = course_preferences_payload(profile)
            return JSONResponse(
                content={"ok": True, "profile": body, **chosen},
                headers={"Cache-Control": "no-store"},
            )
        except PreferencesError as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"ok": False, "error": exc.code},
                headers={"Cache-Control": "no-store"},
            )
        except ValueError:
            return JSONResponse(
                status_code=422,
                content={"ok": False, "error": "preferences_request_invalid"},
                headers={"Cache-Control": "no-store"},
            )
        except Exception:
            logger.exception("Mini App preferences update failed")
            return JSONResponse(
                status_code=503,
                content={"ok": False, "error": "preferences_unavailable"},
                headers={"Cache-Control": "no-store"},
            )

    return router
