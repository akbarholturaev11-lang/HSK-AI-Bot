"""When a learner sees a Pro offer, which one, and what stays free.

``app/services/entitlements`` answers "is it open, how much is left". This
module asks it and answers "do we offer now, and what", never the other way
round. A new Pro or limited feature adds one record to ``DOORS``; clients only
show the answer and hold no selling condition of their own.
Plan: ``openspec/changes/pro-conversion-journey``.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services import limit_restore
from app.services.entitlements import actions as A
from app.services.entitlements.decision import LEGACY_LIMIT_ERROR
from app.services.entitlements.state import EntitlementState, resolve_state

logger = logging.getLogger(__name__)

TELEGRAM, PWA, ANDROID_DIRECT, ANDROID_PLAY = "telegram", "pwa", "android_direct", "android_play"
# The same clients in the admin's ad settings; Google Play offers nothing.
AD_CLIENTS = {TELEGRAM: "miniapp", PWA: "pwa", ANDROID_DIRECT: "android"}
TRIAL, PRICE, NONE = "trial", "price", "none"

LIMIT_REACHED, LOCKED_TAP, AFTER_SUCCESS = "limit_reached", "locked_tap", "after_success"


@dataclass(frozen=True)
class Door:
    moment: str
    action: str | None  # the entitlement it asks; None only for after_success
    benefit: str  # one sentence, UZ/RU/TJ catalog key
    free_path: str  # wait | practice
    back_to: str  # where the learner stopped
    clients: frozenset[str]
    sources: frozenset[str]  # the Pro window's names for this place


DOORS = {
    "lesson_limit": Door(
        moment=LIMIT_REACHED,
        action=A.LESSON_START,
        benefit="proOffer.lesson",
        free_path="wait",
        back_to="lesson",
        clients=frozenset({TELEGRAM, PWA, ANDROID_DIRECT}),
        sources=frozenset({"v3_locked_lesson", "course_limit", "course_lesson_limit"}),
    ),
    # The crown in the course header (owner, 2026-12-23): it opens only when the
    # learner taps it, while free lessons are still left today.
    "lesson_icon": Door(
        moment=LOCKED_TAP,
        action=A.LESSON_START,
        benefit="proOffer.lesson",
        free_path="wait",
        back_to="course",
        clients=frozenset({TELEGRAM, PWA, ANDROID_DIRECT}),
        sources=frozenset({"v3_lesson_icon", "course_icon"}),
    ),
    # Lenta: the day's new parts are watched. Earlier parts stay open meanwhile.
    "story_part": Door(
        moment=LIMIT_REACHED,
        action=A.STORY_PART,
        benefit="proOffer.story",
        free_path="wait",
        back_to="stories",
        clients=frozenset({TELEGRAM, PWA, ANDROID_DIRECT}),
        sources=frozenset({"v3_story_limit", "story_limit"}),
    ),
}

# Every place that stops a learner at a limit. The 20% offer belongs to these
# places only (owner, 2026-12-23).
LIMIT_SOURCES = frozenset({
    "v3_locked_lesson", "v3_pronunciation_limit", "v3_recognition_limit", "v3_memorize_limit",
    "v3_test_limit", "v3_mistake_review", "v3_voice_limit", "v3_qa_limit", "v3_story_limit",
    "course_limit", "course_lesson_limit", "practice_limit", "practice_placement", "practice_mock",
    "practice_mistakes", "recognition_limit", "pronunciation_limit", "voice_limit", "story_limit",
})

# In these places (TJ, UZ, RU, CN) the Google Play build turns its "check access"
# button into "Get Pro", which opens the subscription window in the browser; the
# rest keeps today's screen (owner, 2026-12-23). The phone's time zone decides;
# its language does not, because Russian is common in Dushanbe. It has its own
# name in PRO_OFFER_DOORS, so opening the limit window elsewhere does not open it.
PLAY_BUTTON = "play_button"
# The Telegram message of `play_limit_note.py`, also with a name of its own.
PLAY_NOTE = "play_telegram"
PLAY_PRO_ZONES = frozenset({
    "Asia/Dushanbe", "Asia/Tashkent", "Asia/Samarkand",
    "Asia/Shanghai", "Asia/Urumqi", "Asia/Chongqing", "Asia/Harbin", "Asia/Kashgar", "PRC",
    "Europe/Moscow", "Europe/Kaliningrad", "Europe/Samara", "Europe/Volgograd", "Europe/Kirov",
    "Europe/Astrakhan", "Europe/Saratov", "Europe/Ulyanovsk", "Asia/Yekaterinburg", "Asia/Omsk",
    "Asia/Novosibirsk", "Asia/Barnaul", "Asia/Tomsk", "Asia/Novokuznetsk", "Asia/Krasnoyarsk",
    "Asia/Irkutsk", "Asia/Chita", "Asia/Yakutsk", "Asia/Khandyga", "Asia/Vladivostok",
    "Asia/Ust-Nera", "Asia/Magadan", "Asia/Sakhalin", "Asia/Srednekolymsk", "Asia/Kamchatka",
    "Asia/Anadyr", "W-SU",
})

SERVED = frozenset({EntitlementState.PRO_ACTIVE, EntitlementState.TEMP_ACCESS, EntitlementState.BLOCKED})


def _listed(settings_obj, name: str) -> list[str]:
    return str(getattr(settings_obj, name, "") or "").replace(" ", "").split(",")


def is_open(settings_obj, user_id: int, door_key: str = "lesson_limit") -> bool:
    """Whether this learner has the door; False behaves exactly as before it."""
    if door_key not in DOORS and door_key not in (PLAY_BUTTON, PLAY_NOTE):
        return False
    return (door_key in _listed(settings_obj, "PRO_OFFER_DOORS")
            or str(int(user_id)) in _listed(settings_obj, "PRO_OFFER_ALLOWLIST"))


def android_client(channel: str | None) -> str:
    """A build that does not name its channel is Play, the strict side."""
    return ANDROID_DIRECT if channel == "direct" else ANDROID_PLAY


def play_opens_browser(settings_obj, user, client: str, time_zone: str) -> bool:
    """Google Play keeps its own limit screen; only the button's action differs here."""
    return (client == ANDROID_PLAY and time_zone in PLAY_PRO_ZONES
            and resolve_state(user) not in SERVED and is_open(settings_obj, user.id, PLAY_BUTTON))


def decide(*, state: str, trial_unused: bool) -> str:
    """The first matching rule answers: active Pro, then the Trial, then the price.

    Quiet time and the cap belong to ``after_success`` only and stand between
    the first two; no such door exists yet.
    """
    if state in SERVED:
        return NONE
    return TRIAL if trial_unused else PRICE


async def trial_unused(session, user) -> bool:
    if getattr(user, "trial_used", False):
        return False  # most learners at a limit end here, without a query
    from app.services.pro_trial_service import ProTrialService

    return bool((await ProTrialService(session).eligibility(user)).get("eligible"))


def _spent(status: dict) -> bool | None:
    """True: no lesson is left today. False: some are. None: this limit does not count lessons."""
    if not status.get("allowed"):
        return True if status.get("error") == LEGACY_LIMIT_ERROR else None
    left = status.get("remaining")
    return None if left is None else left <= 0


async def attach(session, settings_obj, user, status: dict, door_key: str, *, client: str,
                 practice_open: bool | None = None, country: str | None = None) -> None:
    """Add ``offer`` to a limit answer; a closed door returns before any work.

    ``practice_open`` is what the caller already knows; unknown is left out.
    At a spent limit ``video`` is the one the learner may watch for a lesson.
    """
    if not is_open(settings_obj, user.id, door_key):
        return
    door = DOORS[door_key]
    if client not in door.clients or _spent(status) is not (door.moment == LIMIT_REACHED):
        return
    try:
        code = decide(state=status.get("state"), trial_unused=await trial_unused(session, user))
        video = (await limit_restore.offer(session, user, settings_obj, client=AD_CLIENTS[client], country=country)
                 if door.moment == LIMIT_REACHED and door.action == A.LESSON_START else None)
    except Exception:  # noqa: BLE001 - the refusal itself never waits for an offer
        logger.exception("pro offer decision failed")
        from app.services.monitoring.backend import report_server_failure

        report_server_failure("lessons", "server_exception", "pro_offer")
        return
    offer = {"door": door_key, "offer": code, "opens_at": status.get("reset_at"),
             "free_path": door.free_path, "back_to": door.back_to}
    if practice_open is not None:
        offer["practice"] = practice_open
    if not _spent(status):
        offer["left"] = status["remaining"]
    if video is not None:
        offer["video"] = video
    status["offer"] = offer


async def attach_lessons(session, settings_obj, user, status: dict, *, client: str,
                         practice_open: bool | None = None, country: str | None = None) -> None:
    """The course map: the crown in the header, and the offer behind it or behind the limit.

    A learner without a counted lesson limit (Pro) has no crown.
    """
    spent = _spent(status)
    if spent is None:
        return
    if is_open(settings_obj, user.id, "lesson_icon"):
        status["icon"] = True
    await attach(session, settings_obj, user, status, "lesson_limit" if spent else "lesson_icon",
                 client=client, practice_open=practice_open, country=country)


def trial_source(settings_obj, user_id: int, door_key: str | None, default: str) -> str:
    """The place a Trial started from: a known open door, or the route's own name."""
    return door_key if door_key and is_open(settings_obj, user_id, door_key) else default


async def discount_allowed(session, settings_obj, user, source: str | None) -> bool:
    """The 20% offer: only at a limit, and never while a Trial is still unused."""
    if not is_open(settings_obj, user.id):
        return True
    return source in LIMIT_SOURCES and not await trial_unused(session, user)


async def record_browser_opening(session, user_id: int) -> None:
    """Google Play's button opened the subscription window; once a day for each learner."""
    from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService

    day = datetime.now(timezone.utc).date().isoformat()
    await CourseMiniAppAnalyticsService(session).record_server_event(
        event_name="pro_offer_answered", user_id=user_id, source="pro_offer",
        dedupe_key=f"pro-offer:play-browser:{day}",
        payload={"door": "limit_screen", "moment": LIMIT_REACHED, "offer": PRICE,
                 "client": ANDROID_PLAY, "action": "accept"})


class OfferReport(BaseModel):
    """What the learner did with an offer, sent with the preferences call."""

    model_config = ConfigDict(extra="forbid")

    door: str = Field(min_length=1, max_length=32, pattern=r"^[a-z_]+$")
    offer: Literal["trial", "price"]
    action: Literal["shown", "accept", "later"]


async def record_report(session, settings_obj, profile, user_id: int, report: OfferReport | None, *,
                        client: str) -> None:
    """Count one report a day for each door, client and answer. It is not study activity."""
    if report is None or not is_open(settings_obj, user_id, report.door):
        return
    from app.services import course_daily_window
    from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService

    day = course_daily_window.local_day_key(getattr(profile, "timezone_offset_minutes", 0) or 0)
    payload = {"door": report.door, "moment": DOORS[report.door].moment, "offer": report.offer,
               "client": client}
    shown = report.action == "shown"
    if not shown:
        payload["action"] = report.action
    await CourseMiniAppAnalyticsService(session).record_server_event(
        event_name="pro_offer_shown" if shown else "pro_offer_answered",
        user_id=user_id, source="pro_offer",
        dedupe_key=f"pro-offer:{report.door}:{client}:{day}:{report.offer}:{report.action}",
        payload=payload)
