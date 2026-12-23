"""The Android widget's daily panda unlock and its special states (ALR-22).

Owner reference 2026-12-15: after each streak day the learner unlocks a new
panda look for the home-screen widget, sees it once in a carousel (unlocked
looks in colour, locked ones in grey) and the widget really draws it.

- The widget owns one base look per state; ``LOOKS_TOTAL`` more drawings are
  unlocked one per streak day, in the order Android's ``WidgetArt`` keeps.
  The two lists must stay the same length (tests on both sides).
- A learner who already had streak days before this shipped starts with as
  many looks as their longest streak, because they did earn those days.
- The once-only unlock screen is keyed ``widget-look:<day>``; it lives beside
  the other moments in ``moment_state`` and never blocks them.
- A learner's very first finished lesson ends with the day-1 streak alone
  (owner 2026-12-23), so that day's screen waits for the day's next award.
- The widget's named but unused specials get a server source:
  ``new_user`` (today started the learner's first streak), ``comeback``
  (today ended a long break, the same threshold as the Smart reminders) and
  ``streak_broken`` (the streak was lost and no lesson yet, short of a long
  break). Nothing here is estimated on the client.
"""
from __future__ import annotations

from datetime import date

from app.services.course_moments import COMEBACK_AFTER_DAYS, _state, _store

LOOKS_TOTAL = 19
SPECIAL_BY_TRIGGER = {"first": "new_user", "comeback": "comeback"}


def _widget(state: dict) -> dict:
    value = state.get("widget")
    return value if isinstance(value, dict) else {}


def look_key(day: date) -> str:
    return "widget-look:" + day.isoformat()


def first_lesson_ended(profile) -> bool:
    """The last award was the learner's very first: it ends with the day-1 streak alone."""
    return bool(_widget(_state(profile)).get("wait"))


def unlocked(profile) -> int:
    """Looks unlocked so far; legacy learners are seeded from their longest streak."""
    stored = _widget(_state(profile)).get("n")
    if isinstance(stored, int) and not isinstance(stored, bool):
        return max(0, min(LOOKS_TOTAL, stored))
    return max(0, min(LOOKS_TOTAL, int(getattr(profile, "longest_streak", 0) or 0)))


def unlock_on_award(profile, *, day: date, streak: int, previous_longest: int,
                    previous_activity_date: date | None, first_activity_today: bool) -> int | None:
    """Unlock the next look on the award that counts a new streak day.

    Returns the number unlocked after this award when a look was unlocked
    now, otherwise ``None``. The ignition trigger of a streak that starts
    today is kept for the widget's special state.
    """
    state = _state(profile)
    widget = dict(_widget(state))
    if not first_activity_today or int(streak or 0) <= 0:
        if widget.pop("wait", None):
            state["widget"] = widget
            _store(profile, state)
        return None
    widget.pop("wait", None)
    count = widget.get("n")
    if not isinstance(count, int) or isinstance(count, bool):
        # Seed before this award, so today's day is counted once.
        count = max(0, min(LOOKS_TOTAL, int(previous_longest or 0)))
    if int(streak) == 1:
        gap = (day - previous_activity_date).days if previous_activity_date else None
        trigger = "first" if gap is None else "comeback" if gap >= COMEBACK_AFTER_DAYS else "restart"
        widget["ignite"] = {"d": day.isoformat(), "t": trigger}
        if trigger == "first":
            widget["wait"] = 1
    gained = None
    if count < LOOKS_TOTAL:
        count += 1
        widget["day"] = day.isoformat()
        gained = count
    widget["n"] = count
    state["widget"] = widget
    _store(profile, state)
    return gained


def snapshot_fields(profile, day: date, *, display_streak: int) -> dict:
    widget = _widget(_state(profile))
    count = unlocked(profile)
    new_today = widget.get("day") == day.isoformat()
    key = look_key(day)
    looks = {
        "unlocked": count,
        "total": LOOKS_TOTAL,
        # The day the newest look was unlocked; the widget features it that
        # day and the next, so the learner really sees it on the home screen.
        "newest_day": widget.get("day") if count > 0 and isinstance(widget.get("day"), str) else None,
        # The unlock screen, once, on the day of the unlock.
        "moment_key": key if new_today and count > 0 and not widget.get("wait")
                      and widget.get("shown") != key else None,
    }
    return {"widget_looks": looks, "widget_special": special(profile, day, display_streak=display_streak)}


def special(profile, day: date, *, display_streak: int) -> dict | None:
    last = getattr(profile, "last_activity_date", None)
    ignite = _widget(_state(profile)).get("ignite")
    if last == day and isinstance(ignite, dict) and ignite.get("d") == day.isoformat():
        kind = SPECIAL_BY_TRIGGER.get(ignite.get("t"))
        return {"kind": kind, "streak": int(getattr(profile, "current_streak", 0) or 0)} if kind else None
    stored = int(getattr(profile, "current_streak", 0) or 0)
    if last is None or last >= day or display_streak > 0 or stored <= 0:
        return None
    if (day - last).days >= COMEBACK_AFTER_DAYS:
        return None
    return {"kind": "streak_broken", "streak": stored}
