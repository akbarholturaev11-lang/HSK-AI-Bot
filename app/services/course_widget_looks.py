"""The Android widget's Panda collection and its special states (ALR-22).

Owner task 2026-12-23: 20 drawn scenes, each kept with the day it was opened.
The scenes are numbered as in ``scripts/widget_scene_art.mjs``.

- 17 daily scenes, 4 to 20 in this order: one on each streak day.
- 3 scenes for a special lesson: in the morning (1), in the evening (2) and on
  the return after a day a freeze covered (3). They need a streak of four days
  and a day that is no streak milestone. When several fit, one of them is
  chosen at random. A special scene takes the place of the day's own one, which
  then opens on the next streak day.
- The widget draws these scenes once today's lesson is done: the newest one on
  the day it was opened, all the open ones in turn afterwards. Its pictures for
  waiting, late and danger are nobody's reward any more.
- Before this there were 19 looks, one per streak day. Those days stay earned:
  ``n`` of them open the first ``min(n, 17)`` daily scenes, without a date.
  A learner without a count starts from the longest streak.
- The once-only unlock screen is keyed ``widget-look:<day>:<scene>``; it lives
  beside the other moments in ``moment_state`` and never blocks them.
- A learner's very first finished lesson ends with the day-1 streak alone
  (owner 2026-12-23), so that day's screen waits for the day's next award.
- The widget's named but unused specials get a server source:
  ``new_user`` (today started the learner's first streak), ``comeback``
  (today ended a long break, the same threshold as the Smart reminders) and
  ``streak_broken`` (the streak was lost and no lesson yet, short of a long
  break). Nothing here is estimated on the client.
"""
from __future__ import annotations

import random
from datetime import date

from app.services.course_moments import COMEBACK_AFTER_DAYS, _state, _store, widget_look_key

LOOKS_TOTAL = 20
MORNING, EVENING, AFTER_FREEZE = 1, 2, 3
DAILY = tuple(range(4, LOOKS_TOTAL + 1))
SPECIAL_FROM_STREAK = 4
MILESTONES = frozenset({3, 7, 14, 30, 50})
SPECIAL_BY_TRIGGER = {"first": "new_user", "comeback": "comeback"}


def _widget(state: dict) -> dict:
    value = state.get("widget")
    return value if isinstance(value, dict) else {}


def _daily(widget: dict, longest_streak) -> int:
    """How many daily scenes are open; ``longest_streak`` counts for a learner without a number."""
    kept = widget.get("n")
    count = kept if type(kept) is int else int(longest_streak or 0)
    return max(0, min(len(DAILY), count))


def _dates(widget: dict) -> dict:
    value = widget.get("got")
    return value if isinstance(value, dict) else {}


def opened(profile) -> dict[int, str | None]:
    """The open scenes in their numbers' order, each with its day where it is known."""
    widget = _widget(_state(profile))
    dates = _dates(widget)
    daily = DAILY[:_daily(widget, getattr(profile, "longest_streak", 0))]
    return {scene: dates.get(str(scene)) for scene in range(1, LOOKS_TOTAL + 1)
            if scene in daily or scene not in DAILY and str(scene) in dates}


def first_lesson_ended(profile) -> bool:
    """The last award was the learner's very first: it ends with the day-1 streak alone."""
    return bool(_widget(_state(profile)).get("wait"))


def is_milestone(streak: int) -> bool:
    return streak in MILESTONES or streak > 0 and (streak % 100 == 0 or streak % 365 == 0)


def _special_scenes(streak: int, hour: int | None, after_freeze: bool) -> list[int]:
    """The special scenes this lesson fits, open already or not."""
    if streak < SPECIAL_FROM_STREAK or is_milestone(streak):
        return []
    fits = {MORNING: hour is not None and 6 <= hour < 12, EVENING: hour is not None and hour >= 18,
            AFTER_FREEZE: after_freeze}
    return [scene for scene, fit in fits.items() if fit]


def unlock_on_award(profile, *, day: date, streak: int, previous_longest: int,
                    previous_activity_date: date | None, first_activity_today: bool,
                    hour: int | None = None, after_freeze: bool = False, choose=random.choice) -> int | None:
    """Open the scene this award earned; returns its number, otherwise ``None``.

    The day's own scene comes with the award that counts a new streak day, a
    special one with any award it fits: ``hour`` is the learner's local hour,
    ``after_freeze`` says that this very award came back after a covered day.
    The ignition trigger of a streak that starts today is kept for the widget's
    special state.
    """
    state = _state(profile)
    before = _widget(state)
    # ``day`` belonged to the 19 looks; a scene's day is in ``got``.
    widget = {key: value for key, value in before.items() if key not in {"wait", "day"}}
    streak = int(streak or 0)
    new_day = first_activity_today and streak > 0
    # Seeded before this award, so today's day is counted once.
    daily, dates = _daily(before, previous_longest), _dates(before)
    if new_day and streak == 1:
        gap = (day - previous_activity_date).days if previous_activity_date else None
        trigger = "first" if gap is None else "comeback" if gap >= COMEBACK_AFTER_DAYS else "restart"
        widget["ignite"] = {"d": day.isoformat(), "t": trigger}
        if trigger == "first":
            widget["wait"] = 1
    special = [scene for scene in _special_scenes(streak, hour, after_freeze) if str(scene) not in dates]
    scene = choose(special) if special else None
    if scene is None and new_day and daily < len(DAILY):
        scene = DAILY[daily]
        daily += 1
    if scene is not None:
        widget |= {"new": scene, "got": {**dates, str(scene): day.isoformat()}}
    if new_day or scene is not None:
        widget["n"] = daily
    if widget != before:
        state["widget"] = widget
        _store(profile, state)
    return scene


def screen_key(profile, day: date) -> str | None:
    """The unlock screen that is still to be shown on ``day``: once, on the scene's own day."""
    widget = _widget(_state(profile))
    key = widget_look_key(widget)
    if key is None or widget.get("wait") or widget.get("shown") == key:
        return None
    return key if _dates(widget)[str(widget["new"])] == day.isoformat() else None


def cover_screen(profile) -> None:
    """Another widget screen has already shown today's scene, so its own one is not needed."""
    state = _state(profile)
    widget = _widget(state)
    key = widget_look_key(widget)
    if key is not None and widget.get("shown") != key:
        state["widget"] = {**widget, "shown": key}
        _store(profile, state)


def snapshot_fields(profile, day: date, *, display_streak: int) -> dict:
    scenes = opened(profile)
    newest = _widget(_state(profile)).get("new")
    looks = {
        "unlocked": len(scenes),
        "total": LOOKS_TOTAL,
        "open": {str(scene): on for scene, on in scenes.items()},
        # The scene opened last and its day: that day the widget draws exactly it.
        "newest": newest if newest in scenes else None,
        "newest_day": scenes.get(newest),
        "moment_key": screen_key(profile, day),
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
