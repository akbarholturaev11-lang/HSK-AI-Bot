"""Once-only, server-decided learner moments (ALR-05/15/16/17/18/19).

The award that starts a streak at 1 is the only place that knows the
transition (the previous activity day and streak); later reads see only the
new state. So the decision is taken there and stored as ``pending`` on the
learner's course profile. Snapshots and the course map return it until the
learner's local day ends or a client reports it shown, which moves the key to
``shown``. Telegram, the iPhone PWA and Android render the same decision.

Nothing here grants, charges or blocks anything; a lost or ignored moment
simply expires with the local day.

ALR-18 adds two moments decided by the same award: ``goal_reached`` when the
award credits the streak goal's XP, and ``record`` when the streak first beats
the learner's longest streak in a run (7 days or more, and not on the day the
goal is reached). Both use the same ``pending`` slot, bound to the local day.

ALR-05 adds ``freeze_used``: the award that resumes a streak with freezes
plans it in the same slot. A goal reached or a record the same day replaces it.

ALR-19 adds the year in review (``year:YYYY``). It is not decided by an award:
the course home offers it in its window (``course_year_review``) until a
client reports it shown, which stores the key under ``year``.

ALR-33 adds ``earnback_done``: the lesson that won a lost streak back. ALR-35 adds
``comeback``, offered on the course home (not planned by an award) to a learner
who opens the app after a long pause, once a day until the first lesson.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

from app.services.course_streak_freeze import streak_start
from app.services.smart_reminder_messages import LONG_BREAK_AFTER_DAYS

GOAL_CHOICES = (7, 14, 30, 50)
# Owner 2026-12-15: XP in place of Duolingo's gems, same amounts. Credited
# once, on the first activity of the day the streak reaches the goal.
GOAL_XP = {7: 35, 14: 140, 30: 210, 50: 350}
# ALR-34: the goals go on after 50 days, 7 XP for each day of the goal.
GOAL_LADDER = (*GOAL_CHOICES, 75, 100, 150, 200, 250, 300, 365)
FIRST_GOALS = (7, 14, 30)
NEXT_GOALS = 3
ACTIONS = frozenset({"shown", "goal", "close"})
# ALR-19: the year in review is shown once and may be shared from any card.
YEAR_ACTIONS = frozenset({"shown", "share", "close", "done"})
KEY = re.compile(r"ignite:\d{4}-\d{2}-\d{2}")
CLOCK = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
# ALR-18: ``goal-reached:<streak start>:<goal>`` and ``record:<day>:<streak>``.
MILESTONE_KEY = re.compile(r"(goal-reached|record):\d{4}-\d{2}-\d{2}:\d{1,4}")
MILESTONE_KINDS = {"goal-reached": "goal_reached", "record": "record"}
MILESTONE_ACTIONS = {"goal_reached": frozenset({"shown", "goal", "close"}),
                     "record": frozenset({"shown", "close"})}
# ALR-05: ``freeze-used:<day>``.
FREEZE_KEY = re.compile(r"freeze-used:\d{4}-\d{2}-\d{2}")
FREEZE_ACTIONS = frozenset({"shown", "close"})
# ALR-33: ``earnback-done:<day>``; ALR-35: ``comeback:<day>``.
EARNBACK_KEY = re.compile(r"earnback-done:\d{4}-\d{2}-\d{2}")
COMEBACK_KEY = re.compile(r"comeback:\d{4}-\d{2}-\d{2}")
COMEBACK_ACTIONS = frozenset({"shown", "close", "done"})
# ALR-22: ``widget-look:<day>:<scene>``, the Android widget unlock screen (state["widget"]).
WIDGET_LOOK_KEY = re.compile(r"widget-look:\d{4}-\d{2}-\d{2}:\d{1,2}")
WIDGET_LOOK_ACTIONS = frozenset({"shown", "close"})
# ALR-20: the week's (``week:<monday>``) and the month's (``month:<yyyy-mm>``) recap.
RECAP_KEY = re.compile(r"(week:\d{4}-\d{2}-\d{2}|month:\d{4}-\d{2})")
RECAP_CARDS = frozenset({"intro", "days", "lessons", "xp", "words", "streak", "share"})
RECORD_MIN_DAYS = 7
YEAR_KEY = re.compile(r"year:(\d{4})")
YEAR_CARDS = frozenset({"intro", "days", "lessons", "xp", "words", "streak", "level",
                        "reveal", "persona", "share"})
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


def claim_daily_goal_beat(profile, day: date) -> bool:
    """A changed goal must not trigger a second celebration on the same day."""
    state = _state(profile)
    if state.get("daily_goal_day") == day.isoformat():
        return False
    state["daily_goal_day"] = day.isoformat()
    _store(profile, state)
    return True


# The run of correct answers inside lessons (`run` = {n, day}, `best_run`).
# It grants nothing, so a client's own count is enough once it is bounded.
RUN_CARDS_MAX = 300
# A record is worth a beat only over a best that was already long.
RUN_RECORD_FROM = 10


def run_view(profile, local_date: str | None) -> dict:
    """The run the next lesson continues (today's only) and the learner's best."""
    state = _state(profile)
    run = state.get("run") if isinstance(state.get("run"), dict) else {}
    return {"n": _count(run.get("n")) if local_date and run.get("day") == local_date else 0,
            "best": _count(state.get("best_run"))}


def record_run(profile, day: date, reported: object) -> dict | None:
    """Keep a completed lesson's run. A value the lesson cannot have is ignored.

    `reported` is ``{graded, max, end}``. The run may have begun in the day's
    earlier lessons, so it can be longer than this lesson by what they left.
    """
    if not isinstance(reported, dict):
        return None
    graded, longest, end = (reported.get(key) for key in ("graded", "max", "end"))
    if any(type(value) is not int for value in (graded, longest, end)) or not 0 <= graded <= RUN_CARDS_MAX:
        return None
    state = _state(profile)
    run = state.get("run") if isinstance(state.get("run"), dict) else {}
    # A lesson can start before midnight and end after it.
    recent = {day.isoformat(), (day - timedelta(days=1)).isoformat()}
    carried = _count(run.get("n")) if run.get("day") in recent else 0
    if not 0 <= end <= longest <= graded + carried:
        return None
    best = _count(state.get("best_run"))
    state["run"] = {"n": end, "day": day.isoformat()}
    state["best_run"] = max(best, longest)
    _store(profile, state)
    return {"n": end, "best": state["best_run"],
            "record": longest if best >= RUN_RECORD_FROM and longest > best else 0}


def _count(value: object) -> int:
    return value if type(value) is int and value > 0 else 0


def _goal(profile) -> int | None:
    value = getattr(profile, "streak_target_days", None)
    return value if value in GOAL_LADDER else None


def goal_xp(days: int) -> int:
    return GOAL_XP.get(days) or 7 * int(days)


def next_goals(after: int) -> list[int]:
    """The next rungs above a goal that was reached or a streak that is running."""
    return [n for n in GOAL_LADDER if n > int(after or 0)][:NEXT_GOALS]


def ignite_key(day: date) -> str:
    return "ignite:" + day.isoformat()


def plan_after_award(profile, *, day: date, streak: int, previous_streak: int,
                     previous_activity_date: date | None, first_activity_today: bool,
                     clock: str | None = None, choices: tuple[int, ...] = GOAL_CHOICES,
                     ask: bool = True) -> dict | None:
    """Record the ignition moment when this award starts a streak at 1.

    ``clock`` is the lesson's local time the screen may offer for tomorrow
    (ALR-31); ``None`` at night. ``ask`` is off while the lost streak can be won
    back: that step takes the goal's place, and the goal stays as it was.
    """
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
               "ask_goal": ask and (_goal(profile) is None or trigger != "first"), "clock": clock,
               "choices": list(choices)}
    state["pending"] = pending
    _store(profile, state)
    return pending


def plan_milestone(profile, *, day: date, streak: int, previous_longest: int,
                   first_activity_today: bool, goal_days: int | None = None, goal_xp: int = 0,
                   ladder: bool = False, restored: bool = False) -> dict | None:
    """ALR-18: record ``goal_reached`` or ``record`` for this award, if any.

    ``goal_reached`` only when this award credited the goal's XP (``goal_xp``).
    ``record`` once per streak run: the first day the streak is 7 or more and
    longer than the longest streak before this award, and not the day the goal
    is reached. A streak won back (``restored``) can pass its goal on the way; it
    is never a record of its own.
    """
    streak = int(streak or 0)
    if not (first_activity_today or restored) or streak < 1:
        return None
    state = _state(profile)
    if goal_xp > 0 and goal_days in GOAL_LADDER and (streak == goal_days or restored and streak > goal_days):
        start = streak_start(profile, day, streak)
        key = f"goal-reached:{start.isoformat()}:{goal_days}"
        if state.get("shown") == key:
            return None
        pending = {"kind": "goal_reached", "key": key, "day": day.isoformat(), "streak": streak,
                   "xp": int(goal_xp),
                   "next_choices": next_goals(streak) if ladder else [n for n in GOAL_CHOICES if n > goal_days]}
    elif not restored and streak >= RECORD_MIN_DAYS and streak > int(previous_longest or 0):
        run_start = streak_start(profile, day, streak).isoformat()
        if state.get("record_run") == run_start:
            return None
        state["record_run"] = run_start
        pending = {"kind": "record", "key": f"record:{day.isoformat()}:{streak}", "day": day.isoformat(),
                   "streak": streak, "previous_longest": int(previous_longest or 0)}
    else:
        return None
    state["pending"] = pending
    _store(profile, state)
    return pending


def plan_freeze_used(profile, *, day: date, streak: int, days: int, remaining: int) -> dict | None:
    """ALR-05: the award resumed the streak with ``days`` freezes."""
    if int(days or 0) <= 0:
        return None
    key = "freeze-used:" + day.isoformat()
    state = _state(profile)
    if state.get("shown") == key:
        return None
    pending = {"kind": "freeze_used", "key": key, "day": day.isoformat(), "streak": int(streak or 0),
               "days": int(days), "remaining": max(0, int(remaining or 0))}
    state["pending"] = pending
    _store(profile, state)
    return pending


def plan_earnback_done(profile, *, day: date, streak: int, lost: int, returned: list[str]) -> dict:
    """ALR-33: this lesson won the lost streak back."""
    pending = {"kind": "earnback_done", "key": "earnback-done:" + day.isoformat(), "day": day.isoformat(),
               "streak": int(streak), "lost": int(lost), "returned": list(returned)}
    state = _state(profile)
    state["pending"] = pending
    _store(profile, state)
    return pending


def comeback_moment(profile, day: date) -> dict | None:
    """ALR-35: shown on the course home once on a day the learner is back after a long pause."""
    key = "comeback:" + day.isoformat()
    return None if _state(profile).get("comeback_seen") == key else {"kind": "comeback", "key": key}


def back_today(profile, day: date) -> bool:
    """The streak journey marked ``day`` as the return after a long pause."""
    return _state(profile).get("comeback_day") == day.isoformat()


def _acknowledge_comeback(profile, key: str, action: str) -> list[dict]:
    if action not in COMEBACK_ACTIONS or key != "comeback:" + _local_today(profile).isoformat():
        return []
    state = _state(profile)
    facts = []
    if state.get("comeback_seen") != key:
        state["comeback_seen"] = key
        _store(profile, state)
        facts.append({"event": "moment_shown", "key": key, "payload": {"kind": "comeback"}})
    if action != "shown":
        facts.append({"event": "moment_completed", "key": key, "payload": {"kind": "comeback", "action": action}})
    return facts


def _milestone(profile, pending: dict) -> dict:
    if pending["kind"] == "record":
        return {"kind": "record", "key": pending["key"], "streak": int(pending.get("streak") or 0),
                "previous_longest": int(pending.get("previous_longest") or 0)}
    choices = [n for n in pending.get("next_choices") or [] if n in GOAL_LADDER]
    return {"kind": "goal_reached", "key": pending["key"], "streak": int(pending.get("streak") or 0),
            "xp": int(pending.get("xp") or 0), "next_choices": choices,
            "goal": {"current": _goal(profile), "choices": choices,
                     "xp": {str(n): goal_xp(n) for n in choices}}}


def pending_moment(profile, day: date) -> dict | None:
    """The moment to show today, or ``None``; never one from another day."""
    pending = _state(profile).get("pending")
    if not isinstance(pending, dict):
        return None
    if pending.get("kind") == "freeze_used":
        if pending.get("day") != day.isoformat() or not FREEZE_KEY.fullmatch(str(pending.get("key"))):
            return None
        return {"kind": "freeze_used", "key": pending["key"], "streak": int(pending.get("streak") or 0),
                "days": int(pending.get("days") or 0), "remaining": int(pending.get("remaining") or 0)}
    if pending.get("kind") == "earnback_done":
        if pending.get("day") != day.isoformat() or not EARNBACK_KEY.fullmatch(str(pending.get("key"))):
            return None
        return {"kind": "earnback_done", "key": pending["key"], "streak": int(pending.get("streak") or 0),
                "lost": int(pending.get("lost") or 0), "returned": list(pending.get("returned") or [])}
    if pending.get("kind") in MILESTONE_ACTIONS:
        if pending.get("day") != day.isoformat() or not MILESTONE_KEY.fullmatch(str(pending.get("key"))):
            return None
        return _milestone(profile, pending)
    if pending.get("key") != ignite_key(day):
        return None
    choices = [n for n in pending.get("choices") or GOAL_CHOICES if n in GOAL_LADDER]
    return {"kind": "ignite", "key": pending["key"], "trigger": pending.get("trigger"),
            "previous_streak": int(pending.get("previous_streak") or 0),
            "ask_goal": bool(pending.get("ask_goal")),
            "goal": {"current": _goal(profile), "choices": choices,
                     "xp": {str(n): goal_xp(n) for n in choices}}}


def lesson_clock(profile) -> str | None:
    """ALR-31: the local time of the lesson that lit the pending ignition."""
    pending = _state(profile).get("pending")
    clock = pending.get("clock") if isinstance(pending, dict) else None
    return clock if isinstance(clock, str) and CLOCK.fullmatch(clock) else None


def note_time_offer(profile, offered: bool) -> None:
    """Remember, for ``moment_shown``, whether the pending ignition asks a time."""
    state = _state(profile)
    pending = state.get("pending")
    if isinstance(pending, dict) and bool(pending.get("time_offer")) != offered:
        pending["time_offer"] = offered
        _store(profile, state)


def year_key(year: int) -> str:
    return f"year:{int(year)}"


def year_shown(profile, year: int) -> bool:
    return _state(profile).get("year") == year_key(year)


def _local_today(profile) -> date:
    from app.services.course_gamification_service import CourseGamificationService

    return CourseGamificationService._local_day(int(getattr(profile, "timezone_offset_minutes", 0) or 0))


def year_shown_on(profile, day: date) -> bool:
    """ALR-20: the year in review was first reported shown on ``day``."""
    return _state(profile).get("year_day") == day.isoformat()


def week_key(monday: date) -> str:
    return f"week:{monday.isoformat()}"


def month_key(first: date) -> str:
    return f"month:{first.year:04d}-{first.month:02d}"


def recap_shown(profile, key: str) -> bool:
    recap = _state(profile).get("recap")
    return isinstance(recap, dict) and recap.get(key.split(":", 1)[0]) == key


def _acknowledge_recap(profile, key: str, action: str, card: str | None) -> list[dict]:
    """ALR-20: like the year in review: ``shown`` marks the recap seen; ``share``,
    ``close`` and ``done`` are recorded against it (and mark it seen too)."""
    if action not in YEAR_ACTIONS:
        return []
    card = card if card in RECAP_CARDS else None
    kind = key.split(":", 1)[0]
    state = _state(profile)
    recap = state.get("recap") if isinstance(state.get("recap"), dict) else {}
    facts = []
    if recap.get(kind) != key:
        state["recap"] = {**recap, kind: key}
        _store(profile, state)
        facts.append({"event": "moment_shown", "key": key,
                      "payload": {"kind": "recap", "period": kind, "card": card or "intro"}})
    if action == "share":
        facts.append({"event": "moment_completed", "key": key, "dedupe": f"share:{card or 'card'}",
                      "payload": {"kind": "recap", "period": kind, "action": "share", "card": card}})
    elif action in {"close", "done"}:
        facts.append({"event": "moment_completed", "key": key, "dedupe": "end",
                      "payload": {"kind": "recap", "period": kind, "action": action, "card": card}})
    return facts


def _acknowledge_year(profile, key: str, action: str, card: str | None) -> list[dict]:
    """ALR-19: ``shown`` marks the year's review seen; ``share``, ``close`` and
    ``done`` are recorded against it (and mark it seen if ``shown`` was lost)."""
    if action not in YEAR_ACTIONS:
        return []
    card = card if card in YEAR_CARDS else None
    state = _state(profile)
    facts = []
    if state.get("year") != key:
        state["year"] = key
        # ALR-20: no recap on the day the year in review was shown.
        state["year_day"] = _local_today(profile).isoformat()
        _store(profile, state)
        facts.append({"event": "moment_shown", "key": key,
                      "payload": {"kind": "year", "card": card or "intro"}})
    if action == "share":
        # One record per shared card; a repeated share of the same card is one.
        facts.append({"event": "moment_completed", "key": key, "dedupe": f"share:{card or 'card'}",
                      "payload": {"kind": "year", "action": "share", "card": card}})
    elif action in {"close", "done"}:
        facts.append({"event": "moment_completed", "key": key, "dedupe": "end",
                      "payload": {"kind": "year", "action": action, "card": card}})
    return facts


def widget_look_key(widget: dict) -> str | None:
    """The unlock screen's key of the scene opened last (``course_widget_looks``)."""
    scene, dates = widget.get("new"), widget.get("got")
    day = dates.get(str(scene)) if isinstance(dates, dict) else None
    return f"widget-look:{day}:{scene}" if day else None


def _acknowledge_widget_look(profile, key: str, action: str) -> list[dict]:
    """ALR-22: the unlock screen of the scene opened last, once."""
    if action not in WIDGET_LOOK_ACTIONS:
        return []
    state = _state(profile)
    widget = state.get("widget") if isinstance(state.get("widget"), dict) else {}
    if widget_look_key(widget) != key:
        return []
    facts = []
    if widget.get("shown") != key:
        state["widget"] = {**widget, "shown": key}
        _store(profile, state)
        facts.append({"event": "moment_shown", "key": key,
                      "payload": {"kind": "widget_look", "scene": widget["new"]}})
    if action == "close":
        facts.append({"event": "moment_completed", "key": key,
                      "payload": {"kind": "widget_look", "action": action}})
    return facts


def acknowledge(profile, key: str, action: str, card: str | None = None) -> list[dict]:
    """Apply a client report; returns the analytics facts to record.

    ``shown`` ends the pending moment. ``goal``/``close`` complete it (and
    end it too if the ``shown`` report was lost). A stale or foreign key
    changes nothing.
    """
    if isinstance(key, str) and YEAR_KEY.fullmatch(key):
        return _acknowledge_year(profile, key, action, card)
    if not isinstance(key, str):
        return []
    if WIDGET_LOOK_KEY.fullmatch(key):
        return _acknowledge_widget_look(profile, key, action)
    if RECAP_KEY.fullmatch(key):
        return _acknowledge_recap(profile, key, action, card)
    if COMEBACK_KEY.fullmatch(key):
        return _acknowledge_comeback(profile, key, action)
    if MILESTONE_KEY.fullmatch(key):
        kind = MILESTONE_KINDS[key.split(":", 1)[0]]
        if action not in MILESTONE_ACTIONS[kind]:
            return []
    elif FREEZE_KEY.fullmatch(key) or EARNBACK_KEY.fullmatch(key):
        kind = "freeze_used" if FREEZE_KEY.fullmatch(key) else "earnback_done"
        if action not in FREEZE_ACTIONS:
            return []
    elif action in ACTIONS and KEY.fullmatch(key):
        kind = "ignite"
    else:
        return []
    state = _state(profile)
    pending = state.get("pending")
    facts = []
    if isinstance(pending, dict) and pending.get("key") == key:
        state.pop("pending", None)
        state["shown"] = key
        _store(profile, state)
        if kind == "ignite":
            shown = {"kind": "ignite", "trigger": pending.get("trigger"),
                     "ask_goal": bool(pending.get("ask_goal"))}
            if pending.get("time_offer"):
                shown["time_offer"] = True
        else:
            shown = {"kind": kind, "streak": int(pending.get("streak") or 0)}
            if kind == "freeze_used":
                shown["days"] = int(pending.get("days") or 0)
            if kind == "goal_reached":
                shown["xp"] = int(pending.get("xp") or 0)
        facts.append({"event": "moment_shown", "key": key, "payload": shown})
    elif state.get("shown") != key:
        return []
    if action != "shown":
        facts.append({"event": "moment_completed", "key": key,
                      "payload": {"kind": kind, "action": action, "goal": _goal(profile)}})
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
    facts = acknowledge(profile, ack.key, ack.action, getattr(ack, "card", None))
    if not facts:
        return
    # Imported here: the analytics service is not needed by the pure
    # decision helpers above, which the gamification service imports.
    from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService

    analytics = CourseMiniAppAnalyticsService(session)
    for fact in facts:
        await analytics.record_server_event(
            event_name=fact["event"], user_id=user_id, source="course_moments",
            dedupe_key=("moment:" + fact["key"] + ":" + fact["event"]
                        + (":" + fact["dedupe"] if fact.get("dedupe") else "")),
            payload=fact["payload"])


def goal_bonus(profile, *, day: date, streak: int, first_activity_today: bool,
               restored_from: int | None = None) -> tuple[str, int] | None:
    """(activity_ref, xp) when this award brings the streak to its goal.

    A streak grows by one day, except when it is won back: then it goes from
    ``restored_from`` to ``streak`` at once and the goal can be on the way.
    """
    goal, streak = _goal(profile), int(streak or 0)
    if goal is None:
        return None
    reached = restored_from < goal <= streak if restored_from is not None else first_activity_today and streak == goal
    if not reached:
        return None
    start = streak_start(profile, day, streak)
    return f"streak-goal:{start.isoformat()}:{goal}", goal_xp(goal)
