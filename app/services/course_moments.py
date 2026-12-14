"""Once-only, server-decided learner moments (ALR-15/16/17).

The award that starts a streak at 1 is the only place that knows the
transition (the previous activity day and streak); later reads see only the
new state. So the decision is taken there and stored as ``pending`` on the
learner's course profile. Snapshots and the course map return it until the
learner's local day ends or a client reports it shown, which moves the key to
``shown``. Telegram, the iPhone PWA and Android render the same decision.

Nothing here grants, charges or blocks anything; a lost or ignored moment
simply expires with the local day.
"""
from __future__ import annotations

import json
import re
from datetime import date

from app.services.smart_reminder_messages import LONG_BREAK_AFTER_DAYS

GOAL_CHOICES = (7, 14, 30, 50)
# Owner 2026-12-15: XP in place of Duolingo's gems, same amounts. Credited
# once, on the first activity of the day the streak reaches the goal.
GOAL_XP = {7: 35, 14: 140, 30: 210, 50: 350}
ACTIONS = frozenset({"shown", "goal", "close"})
KEY = re.compile(r"ignite:\d{4}-\d{2}-\d{2}")
# A returning learner meets the same threshold as the Smart `long_break` copy,
# so "comeback" means one thing across reminders and moments.
COMEBACK_AFTER_DAYS = LONG_BREAK_AFTER_DAYS


def _state(profile) -> dict:
    raw = getattr(profile, "moment_state", None)
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _store(profile, state: dict) -> None:
    profile.moment_state = json.dumps(state, separators=(",", ":"), sort_keys=True)


def _goal(profile) -> int | None:
    value = getattr(profile, "streak_target_days", None)
    return value if value in GOAL_CHOICES else None


def ignite_key(day: date) -> str:
    return "ignite:" + day.isoformat()


def plan_after_award(profile, *, day: date, streak: int, previous_streak: int,
                     previous_activity_date: date | None, first_activity_today: bool) -> dict | None:
    """Record the ignition moment when this award starts a streak at 1."""
    if not first_activity_today or int(streak or 0) != 1:
        return None
    key = ignite_key(day)
    state = _state(profile)
    if state.get("shown") == key:
        return None
    gap = (day - previous_activity_date).days if previous_activity_date else None
    if gap is None:
        trigger = "first"
    elif gap >= COMEBACK_AFTER_DAYS:
        trigger = "comeback"
    else:
        trigger = "restart"
    # A goal picked in onboarding is not asked again on the first day; a new
    # streak after a break is a new commitment, so the goal is asked again.
    pending = {"kind": "ignite", "key": key, "trigger": trigger,
               "previous_streak": max(0, int(previous_streak or 0)),
               "ask_goal": _goal(profile) is None or trigger != "first"}
    state["pending"] = pending
    _store(profile, state)
    return pending


def pending_moment(profile, day: date) -> dict | None:
    """The moment to show today, or ``None``; never one from another day."""
    pending = _state(profile).get("pending")
    if not isinstance(pending, dict) or pending.get("key") != ignite_key(day):
        return None
    return {"kind": "ignite", "key": pending["key"], "trigger": pending.get("trigger"),
            "previous_streak": int(pending.get("previous_streak") or 0),
            "ask_goal": bool(pending.get("ask_goal")),
            "goal": {"current": _goal(profile), "choices": list(GOAL_CHOICES),
                     "xp": {str(n): GOAL_XP[n] for n in GOAL_CHOICES}}}


def acknowledge(profile, key: str, action: str) -> list[dict]:
    """Apply a client report; returns the analytics facts to record.

    ``shown`` ends the pending moment. ``goal``/``close`` complete it (and
    end it too if the ``shown`` report was lost). A stale or foreign key
    changes nothing.
    """
    if action not in ACTIONS or not isinstance(key, str) or not KEY.fullmatch(key):
        return []
    state = _state(profile)
    pending = state.get("pending")
    facts = []
    if isinstance(pending, dict) and pending.get("key") == key:
        state.pop("pending", None)
        state["shown"] = key
        _store(profile, state)
        facts.append({"event": "moment_shown", "key": key,
                      "payload": {"kind": "ignite", "trigger": pending.get("trigger"),
                                  "ask_goal": bool(pending.get("ask_goal"))}})
    elif state.get("shown") != key:
        return []
    if action != "shown":
        facts.append({"event": "moment_completed", "key": key,
                      "payload": {"kind": "ignite", "action": action, "goal": _goal(profile)}})
    return facts


async def record_ack(session, profile, user_id: int, ack) -> None:
    """Apply a client's moment report and record its analytics facts.

    The one place the acknowledgement is applied, for the Telegram/PWA
    preferences call and the Android one alike. ``ack`` has ``key`` and
    ``action`` (``MomentAck``). Call it after any goal in the same request is
    saved, so ``moment_completed`` records the saved value.
    """
    if ack is None:
        return
    facts = acknowledge(profile, ack.key, ack.action)
    if not facts:
        return
    # Imported here: the analytics service is not needed by the pure
    # decision helpers above, which the gamification service imports.
    from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService

    analytics = CourseMiniAppAnalyticsService(session)
    for fact in facts:
        await analytics.record_server_event(
            event_name=fact["event"], user_id=user_id, source="course_moments",
            dedupe_key="moment:" + fact["key"] + ":" + fact["event"], payload=fact["payload"])


def goal_bonus(profile, *, day: date, streak: int, first_activity_today: bool) -> tuple[str, int] | None:
    """(activity_ref, xp) when this award brings the streak exactly to its goal."""
    goal = _goal(profile)
    if not first_activity_today or goal is None or int(streak or 0) != goal:
        return None
    start = date.fromordinal(day.toordinal() - goal + 1)
    return f"streak-goal:{start.isoformat()}:{goal}", GOAL_XP[goal]
