"""When the app may ask for reminders and offer the home-screen widget.

Owner task 2026-12-23 (OpenSpec `course-reminder-optin`), closed until
``COURSE_REMINDER_OPTIN_ENABLED``. One server rule for the iPhone PWA and
Android; the Telegram Mini App has no system permission and gets nothing.

The server decides from what the account knows: its age, its days, how often
each screen was already shown. The phone adds only what it alone can know:
whether notifications are allowed there, and whether a widget stands on its
home screen. So a decision says "may be shown", and a phone that has the
permission (or a widget) shows nothing.

- ``banner`` (E7) and ``sheet`` (E12) come with the course map.
- ``ask`` (E8-E11) and ``widget`` (E3-E6, E14) come with a finished lesson.
- E14 is the screen of a new widget scene. It comes with or without a widget;
  only for a phone without one is it an offer. ``look`` offers it on the course
  map when no lesson's end has shown it.
- E1 and E2 stand among the onboarding questions; ``onboarding`` only opens them.

Counts live in ``moment_state["optin"][<channel>]``, so a new install or a
second phone does not start again. Every decision carries a key with its
number, and a report counts only the next number: a repeated or late report
changes nothing. A learner who turned study reminders off in our own settings
is asked nothing (Smart D14). Nothing here sends, grants or charges anything.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select

from app.db.models.smart_reminder import SmartReminderConsent, SmartReminderPreference
from app.services import course_streak_freeze as freezes
from app.services import course_widget_looks as widget_looks
from app.services.course_moments import _state, _store
from app.services.monitoring.backend import report_server_failure

logger = logging.getLogger(__name__)

CHANNELS = ("android", "pwa")
# E7: a banner on the course home.
BANNER_ACCOUNT_AGE = timedelta(days=2)
BANNER_SAME_VIEW = timedelta(minutes=60)
BANNER_CLOSED_FOR = timedelta(hours=1)
BANNER_DAILY_TIMES = 7
BANNER_THEN_DAYS = 7
# E8-E11: one reason at a lesson's end. The order turns; its place is kept.
REASONS = ("friend", "freeze", "streak", "league")
ASK_TIMES = 8
ASK_TIMES_PER_REASON = 2
# E12: a sheet on the course home.
SHEET_EVERY = timedelta(days=5)
SHEET_AFTER_ASK_DAYS = 3
# E3-E6: the widget at a lesson's end.
WIDGET_STREAK_DAYS = (1, 2, 3)
REWARD_FROM_STREAK = 8
REWARD_TIMES = 3
REWARD_EVERY_DAYS = 7
QUIET_TIMES = 2
QUIET_EVERY_DAYS = 4
WIDGET_ANY_EVERY_DAYS = 3
# The 2x XP boost and the friends' streak are separate tasks that are not
# built yet. Until they are, no reward is promised and no friend is named.
REWARD_READY = False

ASKS = ("onboarding", "banner", "lesson_end", "sheet")
OFFERS = ("widget_onboarding", "widget_day", "widget_reward", "widget_look", "widget_quiet", "widget_settings")
KEY = re.compile(r"(?P<screen>[a-z_]+):(?P<n>[1-9]\d{0,3})(?::(?P<reason>friend|freeze|streak|league))?")
SCREENS = {"onboarding": "E1", "widget_onboarding": "E2", "widget_reward": "E4", "widget_quiet": "E6", "widget_look": "E14",
           "banner": "E7", "sheet": "E12", "widget_settings": "E13"}
REASON_SCREENS = {"streak": "E8", "freeze": "E9", "league": "E10", "friend": "E11"}
DEVICES_KEPT = 8


class OptinReport(BaseModel):
    """``optin`` on the preferences call of the PWA and Android.

    ``shown`` counts a screen, the answers and ``result`` (what the system
    window left behind) describe it. ``state`` tells that this phone's
    permission changed since the last report.
    """

    model_config = ConfigDict(extra="forbid")

    key: str = Field(max_length=32, pattern=(
        r"^(state|(onboarding|banner|sheet|widget_onboarding|widget_day|widget_reward|widget_look|widget_quiet|"
        r"widget_settings)"
        r":[1-9]\d{0,3}|lesson_end:[1-9]\d{0,3}:(friend|freeze|streak|league))$"))
    action: Literal["shown", "accept", "later", "never", "close", "result", "changed"]
    permission: Literal["granted", "askable", "blocked"] | None = None

    @model_validator(mode="after")
    def _complete(self):
        if (self.key == "state") != (self.action == "changed"):
            raise ValueError("a state report only says what changed")
        if self.action in {"result", "changed"} and self.permission is None:
            raise ValueError("a permission is required")
        return self


@dataclass(frozen=True)
class Facts:
    """What the account knows at ``now``; ``day`` is the learner's local day."""

    now: datetime
    day: date
    opened_at: datetime
    opened_day: date
    # The learner's very first finished lesson: it ends with the day-1 streak alone.
    first_lesson: bool = False
    streak: int = 0
    freezes: int = 0
    in_league: bool = False
    friend_streak: bool = False
    # The widget's open scenes, and whether the newest one still has to be shown today.
    looks: int = 0
    new_look: bool = False


def is_open(settings_obj, user_id: int) -> bool:
    """Whether this learner has the new asks at all; False is today's app."""
    if getattr(settings_obj, "COURSE_REMINDER_OPTIN_ENABLED", False) is True:
        return True
    listed = str(getattr(settings_obj, "COURSE_REMINDER_OPTIN_ALLOWLIST", "") or "")
    return str(int(user_id)) in listed.replace(" ", "").split(",")


# ---- the kept counts ----------------------------------------------------------------

def _kept(profile, channel: str) -> dict:
    optin = _state(profile).get("optin")
    value = optin.get(channel) if isinstance(optin, dict) else None
    return value if isinstance(value, dict) else {}


def _keep(profile, channel: str, value: dict) -> None:
    state = _state(profile)
    optin = state.get("optin") if isinstance(state.get("optin"), dict) else {}
    state["optin"] = {**optin, channel: value}
    _store(profile, state)


def _part(kept: dict, name: str) -> dict:
    value = kept.get(name)
    return value if isinstance(value, dict) else {}


def _count(part: dict, name: str = "n") -> int:
    value = part.get(name)
    return value if type(value) is int and value > 0 else 0


def _day(value) -> date | None:
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _time(value) -> datetime | None:
    try:
        return _utc(datetime.fromisoformat(value)) if isinstance(value, str) else None
    except ValueError:
        return None


def _days_since(value, day: date) -> int | None:
    """Whole local days since ``value``; ``None`` when it never happened."""
    last = _day(value)
    return (day - last).days if last else None


def _rested(value, day: date, days: int) -> bool:
    since = _days_since(value, day)
    return since is None or since >= days


# ---- the decisions ------------------------------------------------------------------

def banner(kept: dict, facts: Facts) -> dict | None:
    """E7: at most one viewing a day, after seven days one a week."""
    if facts.now - facts.opened_at <= BANNER_ACCOUNT_AGE:
        return None
    bar = _part(kept, "bar")
    closed, seen, n = _time(bar.get("closed")), _time(bar.get("at")), _count(bar)
    if closed is not None and timedelta(0) <= facts.now - closed < BANNER_CLOSED_FOR:
        return None
    if n and seen is not None:
        if timedelta(0) <= facts.now - seen < BANNER_SAME_VIEW:
            return {"key": f"banner:{n}"}
        if not _rested(bar.get("day"), facts.day, 1 if n < BANNER_DAILY_TIMES else BANNER_THEN_DAYS):
            return None
    return {"key": f"banner:{n + 1}"}


def sheet(kept: dict, facts: Facts) -> dict | None:
    """E12: until the learner says it is not needed."""
    part = _part(kept, "sheet")
    last = _time(part.get("at"))
    if part.get("never") or last is not None and facts.now - last <= SHEET_EVERY:
        return None
    # The account's first day is its onboarding, asked there or not.
    if not ((facts.day - facts.opened_day).days >= SHEET_AFTER_ASK_DAYS
            and _rested(kept.get("on"), facts.day, SHEET_AFTER_ASK_DAYS)
            and _rested(_part(kept, "end").get("day"), facts.day, SHEET_AFTER_ASK_DAYS)):
        return None
    return {"key": f"sheet:{_count(part) + 1}"}


def ask_gap(n: int) -> int:
    """Days between two lesson-end asks after ``n`` of them."""
    return 2 if n < 4 else 7 if n < 6 else 14


def ask(kept: dict, facts: Facts) -> dict | None:
    """E8-E11: the next fitting reason of the turning order."""
    end = _part(kept, "end")
    n, by = _count(end), _part(end, "by")
    if facts.first_lesson or facts.opened_day >= facts.day or n >= ASK_TIMES:
        return None
    if n and not _rested(end.get("day"), facts.day, ask_gap(n)):
        return None
    fits = {"friend": facts.friend_streak, "freeze": facts.freezes >= 1, "streak": True, "league": facts.in_league}
    start = REASONS.index(end["next"]) if end.get("next") in REASONS else 0
    for reason in REASONS[start:] + REASONS[:start]:
        if fits[reason] and _count(by, reason) < ASK_TIMES_PER_REASON:
            return {"key": f"lesson_end:{n + 1}:{reason}", "reason": reason}
    return None


def _asked_today(kept: dict, day: date) -> bool:
    today = day.isoformat()
    return today in (kept.get("on"), kept.get("asked"), _part(kept, "end").get("day"), _part(kept, "sheet").get("day"))


def widget(kept: dict, facts: Facts, *, asks_now: bool, reward: bool = REWARD_READY) -> dict | None:
    """E3-E6 and E14: the first line that fits, for a phone without our widget."""
    part = _part(kept, "w")
    if facts.first_lesson:
        return None
    if facts.streak in WIDGET_STREAK_DAYS and part.get("streak") != facts.day.isoformat():
        return {"key": f"widget_day:{facts.streak}", "screen": f"E{facts.streak + 2}",
                "reward": reward and facts.streak == 2, "without_reminders": False}
    rested = _rested(part.get("day"), facts.day, WIDGET_ANY_EVERY_DAYS)
    paid = _part(part, "reward")
    if (reward and rested and facts.streak >= REWARD_FROM_STREAK and _count(paid) < REWARD_TIMES and not paid.get("got")
            and _rested(paid.get("day"), facts.day, REWARD_EVERY_DAYS)):
        return {"key": f"widget_reward:{_count(paid) + 1}", "screen": "E4", "reward": True, "without_reminders": False}
    if facts.new_look:
        return {"key": f"widget_look:{facts.looks}", "screen": "E14", "reward": False, "without_reminders": False}
    quiet = _part(part, "quiet")
    # The phone shows this one only where reminders are off. If an ask is due at
    # this very end, such a phone shows the ask, so the offer waits.
    if (rested and not asks_now and not _asked_today(kept, facts.day) and _count(quiet) < QUIET_TIMES
            and _rested(quiet.get("day"), facts.day, QUIET_EVERY_DAYS)):
        return {"key": f"widget_quiet:{_count(quiet) + 1}", "screen": "E6", "reward": False, "without_reminders": True}
    return None


# ---- the reports --------------------------------------------------------------------

def _screen(name: str, n: int, reason: str | None) -> str:
    if reason:
        return REASON_SCREENS[reason]
    if name == "widget_day":
        return f"E{min(n, 3) + 2}"
    return SCREENS[name]


def _count_shown(kept: dict, name: str, n: int, reason: str | None, facts: Facts) -> bool:
    """Count one screen in ``kept``; False for a repeated, late or foreign report."""
    today = facts.day.isoformat()
    if name == "onboarding":
        if kept.get("on"):
            return False
        kept["on"] = today
        return True
    if name in {"banner", "sheet"}:
        slot = "bar" if name == "banner" else "sheet"
        part = _part(kept, slot)
        if n != _count(part) + 1:
            return False
        kept[slot] = {**part, "n": n, "at": facts.now.isoformat(timespec="seconds"), "day": today}
        return True
    if name == "lesson_end":
        end = _part(kept, "end")
        if n != _count(end) + 1:
            return False
        by = _part(end, "by")
        kept["end"] = {"n": n, "day": today, "next": REASONS[(REASONS.index(reason) + 1) % len(REASONS)],
                       "by": {**by, reason: _count(by, reason) + 1}}
        return True
    part = dict(_part(kept, "w"))
    if name == "widget_onboarding":
        if part.get("on"):
            return False
        part["on"] = today
    elif name == "widget_day":
        if n not in WIDGET_STREAK_DAYS or part.get("streak") == today:
            return False
        part["streak"] = today
    elif name == "widget_look":
        if n != facts.looks or _count(part, "look") >= n:
            return False
        part["look"] = n
    elif name in {"widget_reward", "widget_quiet"}:
        slot = name.removeprefix("widget_")
        if n != _count(_part(part, slot)) + 1:
            return False
        part[slot] = {**_part(part, slot), "n": n, "day": today}
    else:  # Settings: the row is always there, so standing on it is no offer.
        return False
    part["day"] = today
    kept["w"] = part
    return True


def apply_report(profile, channel: str, report: OptinReport, facts: Facts, *, device_id: str | None = None) -> list[dict]:
    """Apply one report; returns the analytics facts to record."""
    before = _kept(profile, channel)
    kept = dict(before)
    if report.key == "state":
        device = str(device_id or "")[:8]
        known = _part(kept, "phones")
        previous = known.get(device)
        if not device or previous == report.permission:
            return []
        phones = {key: value for key, value in known.items() if key != device}
        kept["phones"] = {**dict(list(phones.items())[-(DEVICES_KEPT - 1):]), device: report.permission}
        _keep(profile, channel, kept)
        return [{"event": "reminder_state_changed", "dedupe": None, "payload": {
            "channel": channel, "previous": previous, "state": report.permission}}] if previous else []
    match = KEY.fullmatch(report.key)
    name, n, reason = match["screen"], int(match["n"]), match["reason"]
    offer = name in OFFERS
    if offer and channel != "android":
        return []
    shown = _count_shown(kept, name, n, reason, facts)
    if report.action == "close" and name == "banner":
        kept["bar"] = {**_part(kept, "bar"), "closed": facts.now.isoformat(timespec="seconds")}
    elif report.action == "never" and name == "sheet":
        kept["sheet"] = {**_part(kept, "sheet"), "never": True}
    elif report.action == "result" and not offer:
        # The system window was really opened today, whatever the answer was.
        kept["asked"] = facts.day.isoformat()
    if kept != before:
        _keep(profile, channel, kept)
    if shown and name in {"widget_day", "widget_reward"}:
        # One widget screen at a lesson's end: this one took the new scene's place.
        widget_looks.cover_screen(profile)
    # A streak can start again, and the Settings row stays: their number repeats.
    base = f"optin:{channel}:{report.key}" + (
        ":" + facts.day.isoformat() if name in {"widget_day", "widget_settings"} else "")
    common = {"screen": _screen(name, n, reason), "reason": reason, "times": n, "channel": channel}
    result = []
    if shown:
        result.append({"event": "widget_offer_shown" if offer else "optin_shown", "dedupe": base, "payload": common})
    if report.action == "result":
        if not offer:
            result.append({"event": "optin_system_result", "dedupe": base,
                           "payload": {**common, "state": report.permission}})
    elif report.action != "shown":
        result.append({"event": "widget_offer_answered" if offer else "optin_answered",
                       "dedupe": f"{base}:{report.action}", "payload": {**common, "action": report.action}})
    return result


# ---- the account --------------------------------------------------------------------

def facts_for(user, profile, *, gamification: dict | None = None, now: datetime | None = None) -> Facts:
    from app.services.course_gamification_service import CourseGamificationService as Game

    now = _utc(now or datetime.now(timezone.utc))
    offset = profile.timezone_offset_minutes
    opened_at = _utc(getattr(user, "created_at", None) or now)
    game, day = gamification or {}, Game._local_day(offset, now)
    return Facts(now=now, day=day, opened_at=opened_at, opened_day=Game._local_day(offset, opened_at),
                 looks=len(widget_looks.opened(profile)), new_look=widget_looks.screen_key(profile, day) is not None,
                 first_lesson=widget_looks.first_lesson_ended(profile), streak=int(game.get("streak") or 0),
                 freezes=freezes.reserve(profile), in_league=int(game.get("weekly_xp") or 0) > 0)


async def turned_off(session, user_id: int, profile, channel: str, device_id: str | None) -> bool:
    """The learner's own OFF: the account's switch, or this phone's one."""
    if getattr(profile, "notifications_enabled", True) is False:
        return True
    if await session.scalar(select(SmartReminderPreference.master_enabled).where(
            SmartReminderPreference.user_id == user_id)) is False:
        return True
    if channel != "android" or not device_id:
        return False
    states = (await session.scalars(select(SmartReminderConsent.state).where(
        SmartReminderConsent.user_id == user_id, SmartReminderConsent.source == "user_intent",
        SmartReminderConsent.source_key == "intent:android:" + device_id))).all()
    return "off" in states


async def home(session, user, profile, settings_obj, *, channel: str, device_id: str | None = None,
               now: datetime | None = None) -> dict | None:
    """``optin`` of the course map; ``None`` leaves the client as it is today."""
    if channel not in CHANNELS or not is_open(settings_obj, user.id):
        return None
    if await turned_off(session, user.id, profile, channel, device_id):
        return {"banner": None, "sheet": None}
    kept, facts = _kept(profile, channel), facts_for(user, profile, now=now)
    due = {"banner": banner(kept, facts), "sheet": sheet(kept, facts)}
    # Only Android has a widget. The new scene's screen is the same as at a lesson's end.
    return due if channel != "android" else {
        **due, "look": {"key": f"widget_look:{facts.looks}"} if facts.new_look else None}


async def lesson_end(session, user, profile, settings_obj, *, channel: str, gamification: dict,
                     device_id: str | None = None, now: datetime | None = None) -> dict | None:
    """``optin`` of a finished lesson: one ask and one widget offer at most."""
    if channel not in CHANNELS or not is_open(settings_obj, user.id):
        return None
    if await turned_off(session, user.id, profile, channel, device_id):
        return {"ask": None, "widget": None}
    kept, facts = _kept(profile, channel), facts_for(user, profile, gamification=gamification, now=now)
    if _day(gamification.get("local_date")) not in (None, facts.day):
        # A stored answer of an earlier day, sent again: that lesson's end has passed.
        return {"ask": None, "widget": None}
    due = ask(kept, facts)
    offer = widget(kept, facts, asks_now=due is not None) if channel == "android" else None
    if due is not None and due["reason"] == "streak":
        from app.services import study_time

        # The sample notification carries the learner's own time once it is known.
        due["time"] = (await study_time.current(session, user, now=facts.now)).payload()["time"]
    return {"ask": due, "widget": offer}


async def onboarding(session, user, profile, settings_obj, *, channel: str, device_id: str | None = None) -> bool:
    """Whether E1 and E2 may stand among the onboarding questions.

    The client shows them in their one place; the counts come after sign-in. A
    guest has no account yet, so only the switch for everyone opens them.
    """
    if channel == "pwa":
        from app.services.learner_pwa_push import subscription_config

        if subscription_config(settings_obj) is None:  # nothing could be sent, so nothing is asked
            return False
    if user is None:
        return getattr(settings_obj, "COURSE_REMINDER_OPTIN_ENABLED", False) is True
    return is_open(settings_obj, user.id) and not await turned_off(session, user.id, profile, channel, device_id)


async def safely(session, view, site: str):
    """An ask is never worth the map, a finished lesson or the onboarding: a failure means none."""
    try:
        async with session.begin_nested():
            return await view
    except Exception:  # no learner data or exception text in telemetry
        logger.exception("Reminder opt-in decision failed")
        report_server_failure("notifications", "server_exception", site)
        return None


async def record(session, user, profile, settings_obj, report: OptinReport, *, channel: str,
                 device_id: str | None = None, now: datetime | None = None) -> dict | None:
    """Apply a client's report and return the fresh ``optin`` of the course home."""
    if channel not in CHANNELS or not is_open(settings_obj, user.id):
        return None
    from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService

    rows = apply_report(profile, channel, report, facts_for(user, profile, now=now), device_id=device_id)
    analytics = CourseMiniAppAnalyticsService(session)
    for row in rows:
        await analytics.record_server_event(
            event_name=row["event"], user_id=user.id, source="course_optin",
            dedupe_key=row["dedupe"], payload=row["payload"])
    return await home(session, user, profile, settings_obj, channel=channel, device_id=device_id, now=now)
