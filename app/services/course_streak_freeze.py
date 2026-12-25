"""Streak freezes, the Pro repair and the path chest reward (ALR-05 + ALR-10).

Owner decision 2026-12-14 ("gemless Duolingo"):

- The learner keeps a reserve of up to ``FREEZE_MAX`` freezes.
- The award that resumes a streak after missed days uses one freeze per
  missed day, but only when the reserve covers the whole gap. The streak then
  continues as if the days were kept, and a ``freeze_used`` moment is planned.
- A streak run earns +1 freeze the day it reaches ``EARN_AT_STREAK`` days.
  The streak only grows inside a run, so that day comes once per run.
- Every learner gets one freeze to start with, once, with the first study of a
  day (``starter``), so that a missed second day does not end a streak that has
  just begun (owner, 2026-12-25).
- Pro learners may repair a broken streak once a calendar month, within 48
  hours of the break (the two local days after the missed day). Free learners
  have no repair.
- The path chest gives a freeze while the reserve is below the maximum,
  otherwise XP. Each hundred of XP earns one chest at its ``CHEST_AT``-th XP. It
  waits until it is opened; chests that were passed by do not pile up.

- ALR-33, free for everyone: a broken streak of ``EARNBACK_MIN_STREAK`` days or
  more can be won back with ``need`` lessons within a few local days of the
  first lesson after the break (``open_earnback``, ``count_earnback``). The
  streak then continues as if the missed days were kept, like after a repair.

Every value here is stored on the learner's own profile row; nothing is
estimated on the client.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

FREEZE_MAX = 2
EARN_AT_STREAK = 7
CHEST_AT = 80
# The streak shows as broken from the start of the second day after the last
# active day; the repair is offered on that day and the next (48 hours).
REPAIR_FIRST_GAP = 2
REPAIR_LAST_GAP = 3
# The streak window shows the covered days of the last months.
KEEP_DAYS = 62


def _state(profile) -> dict:
    raw = getattr(profile, "streak_freeze_state", None)
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _store(profile, state: dict) -> None:
    profile.streak_freeze_state = json.dumps(state, separators=(",", ":"), sort_keys=True)


def _day(value) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def reserve(profile) -> int:
    return max(0, min(FREEZE_MAX, int(getattr(profile, "streak_freezes", 0) or 0)))


def missed_days(last: date | None, day: date) -> list[date]:
    """The days strictly between the last active day and ``day``."""
    if last is None or (day - last).days <= 1:
        return []
    return [last + timedelta(days=n) for n in range(1, (day - last).days)]


def coverable_gap(profile, day: date) -> list[date]:
    """The missed days the reserve would cover today, or nothing.

    Only a whole gap is covered; a gap longer than the reserve breaks the
    streak and uses no freeze.
    """
    if int(getattr(profile, "current_streak", 0) or 0) <= 0:
        return []
    gap = missed_days(getattr(profile, "last_activity_date", None), day)
    return gap if 0 < len(gap) <= reserve(profile) else []


def streak_start(profile, day: date, streak: int) -> date:
    """Protected gaps preserve the run's start without adding studied days."""
    return _day(_state(profile).get("run_start")) or day - timedelta(days=streak - 1)


def _add_days(state: dict, days: list[date], source: str) -> None:
    kept = {str(row.get("d")): row for row in state.get("days") or [] if isinstance(row, dict)}
    for value in days:
        kept[value.isoformat()] = {"d": value.isoformat(), "s": source}
    state["days"] = [kept[key] for key in sorted(kept)][-KEEP_DAYS:]


def use_freezes(profile, day: date) -> list[date]:
    """Spend the freezes that cover today's gap; returns the covered days."""
    gap = coverable_gap(profile, day)
    if not gap:
        return []
    profile.streak_freezes = reserve(profile) - len(gap)
    state = _state(profile)
    # Capture the start before the first protected gap. The week-history
    # list is bounded, so recounting frozen days from it would eventually drift.
    state["run_start"] = streak_start(profile, profile.last_activity_date, profile.current_streak).isoformat()
    _add_days(state, gap, "freeze")
    state.pop("break", None)
    _store(profile, state)
    return gap


def earn_for_streak(profile, *, streak: int, first_activity_today: bool) -> int:
    """+1 freeze the day a run reaches 7 days, while the reserve has room."""
    if not first_activity_today or int(streak or 0) != EARN_AT_STREAK or reserve(profile) >= FREEZE_MAX:
        return 0
    profile.streak_freezes = reserve(profile) + 1
    return 1


def starter(profile, *, first_activity_today: bool) -> int:
    """The one freeze every learner starts with; with a full reserve there is nothing to add."""
    state = _state(profile)
    if not first_activity_today or state.get("starter"):
        return 0
    state["starter"] = 1
    _store(profile, state)
    if reserve(profile) >= FREEZE_MAX:
        return 0
    profile.streak_freezes = reserve(profile) + 1
    return 1


def record_break(profile, *, previous_streak: int, previous_activity_date: date | None) -> None:
    """Remember the streak that just broke, for the Pro repair window."""
    if int(previous_streak or 0) <= 0 or previous_activity_date is None:
        return
    state = _state(profile)
    start = streak_start(profile, previous_activity_date, previous_streak)
    state.pop("run_start", None)
    state["break"] = {"streak": int(previous_streak), "last": previous_activity_date.isoformat(),
                      "start": start.isoformat()}
    _store(profile, state)


def week_days(profile, week_start: date, day: date) -> list[str]:
    """Days of this week covered by a freeze or a repair, and today's covered gap."""
    end = week_start + timedelta(days=6)
    days = {str(row.get("d")) for row in _state(profile).get("days") or [] if isinstance(row, dict)}
    days.update(value.isoformat() for value in coverable_gap(profile, day))
    return sorted(value for value in days if (parsed := _day(value)) and week_start <= parsed <= end)


RECENT_DAYS = 5


def recent_days(profile, day: date, studied: set[date] | frozenset[date]) -> list[dict]:
    """The home-screen calendar: ``day`` and the four days before it, oldest first.

    ``studied`` holds the local days with an accepted lesson. A day kept by a
    freeze or a repair is never reported as studied, and today's coverable gap
    is shown as the freeze the next lesson will spend, exactly as
    ``week_days``. Every other day is ``none``; a break is never filled in.
    """
    covered = {str(row.get("d")): str(row.get("s") or "freeze")
               for row in _state(profile).get("days") or [] if isinstance(row, dict)}
    covered.update({value.isoformat(): "freeze" for value in coverable_gap(profile, day)})
    rows = []
    for back in range(RECENT_DAYS - 1, -1, -1):
        value = day - timedelta(days=back)
        kind = "studied" if value in studied else covered.get(value.isoformat(), "none")
        # The widgets know one kind of day that was given back afterwards.
        kind = "repair" if kind == "earnback" else kind
        rows.append({"date": value.isoformat(), "kind": kind if kind in {"studied", "freeze", "repair"} else "none"})
    return rows


def _repair_plan(profile, day: date) -> dict | None:
    state = _state(profile)
    if state.get("repair_month") == day.strftime("%Y-%m"):
        return None
    last = getattr(profile, "last_activity_date", None)
    streak = int(getattr(profile, "current_streak", 0) or 0)
    # No lesson since the break: the stored streak is the broken one.
    if (last is not None and streak > 0 and REPAIR_FIRST_GAP <= (day - last).days <= REPAIR_LAST_GAP
            and not coverable_gap(profile, day)):
        return {"streak": streak, "missed": missed_days(last, day), "last": last, "restarted": False}
    broken = state.get("break") if isinstance(state.get("break"), dict) else None
    broken_last = _day(broken.get("last")) if broken else None
    broken_streak = int(broken.get("streak") or 0) if broken else 0
    if (broken_last is None or broken_streak <= 0 or last is None or streak <= 0
            or not REPAIR_FIRST_GAP <= (day - broken_last).days <= REPAIR_LAST_GAP
            or last <= broken_last or last < day - timedelta(days=1)):
        return None
    # A lesson since the break started a new run on consecutive days.
    restart = last - timedelta(days=streak - 1)
    missed = missed_days(broken_last, restart)
    if not missed:
        return None
    return {"streak": broken_streak + streak, "missed": missed, "last": last, "restarted": True}


def repair_offer(profile, day: date, *, is_pro: bool) -> dict | None:
    """What a Pro repair would restore today, or ``None``."""
    if not is_pro:
        return None
    plan = _repair_plan(profile, day)
    if plan is None:
        return None
    broken_last = plan["missed"][0] - timedelta(days=1)
    return {"streak": plan["streak"], "until": (broken_last + timedelta(days=REPAIR_LAST_GAP)).isoformat()}


def repair(profile, day: date, *, is_pro: bool) -> int | None:
    """Apply the Pro repair; returns the restored streak, or ``None``."""
    if not is_pro:
        return None
    plan = _repair_plan(profile, day)
    if plan is None:
        return None
    state = _state(profile)
    if plan["restarted"]:
        broken = state["break"]
        start = _day(broken.get("start")) or _day(broken["last"]) - timedelta(days=int(broken["streak"]) - 1)
    else:
        start = streak_start(profile, plan["last"], plan["streak"])
    state["run_start"] = start.isoformat()
    _add_days(state, plan["missed"], "repair")
    state["repair_month"] = day.strftime("%Y-%m")
    state.pop("break", None)
    # The streak is restored once: by the repair or by lessons.
    state.pop("earnback", None)
    _store(profile, state)
    profile.current_streak = plan["streak"]
    if not plan["restarted"]:
        # The covered days end yesterday, so today's lesson continues the run.
        profile.last_activity_date = plan["missed"][-1]
    profile.longest_streak = max(int(getattr(profile, "longest_streak", 0) or 0), plan["streak"])
    return plan["streak"]


# --------------------------------------------------------------- won back ---

def open_earnback(profile, day: date, *, need: int, days: int) -> None:
    """After ``record_break``: the lost streak can be won back until ``day + days``."""
    state = _state(profile)
    broken = state.get("break") if isinstance(state.get("break"), dict) else {}
    if not _day(broken.get("last")) or int(broken.get("streak") or 0) <= 0:
        return
    state["earnback"] = {
        "lost": int(broken["streak"]), "last": broken["last"], "start": broken.get("start"),
        "day": day.isoformat(), "until": (day + timedelta(days=max(1, int(days)))).isoformat(),
        "need": max(2, int(need)), "done": 0, "days": [],
    }
    _store(profile, state)


def _earnback(state: dict, day: date) -> dict | None:
    """The one that is still open on ``day``; ``until`` is the first day it is over."""
    value = state.get("earnback")
    if not isinstance(value, dict):
        return None
    until, opened = _day(value.get("until")), _day(value.get("day"))
    if until is None or opened is None or _day(value.get("last")) is None or not opened <= day < until:
        return None
    return value


def count_earnback(profile, day: date, *, lesson: bool) -> dict | None:
    """One award while a lost streak can be won back.

    Every day with an award will belong to the restored streak; only a lesson
    counts towards ``need``. Call it with the new streak and activity day already
    on the profile. Returns what happened, or ``None`` when nothing is open.
    """
    state = _state(profile)
    value = _earnback(state, day)
    if value is None:
        if state.pop("earnback", None) is not None:
            _store(profile, state)
        return None
    studied = sorted({*(str(item) for item in value.get("days") or []), day.isoformat()})
    done = int(value.get("done") or 0) + (1 if lesson else 0)
    state["earnback"] = {**value, "days": studied, "done": done}
    if done < int(value["need"]):
        _store(profile, state)
        return {"completed": False, "counted": bool(lesson)}
    lost, last = int(value["lost"]), _day(value["last"])
    covered = {str(row.get("d")) for row in state.get("days") or [] if isinstance(row, dict)}
    missed = [item for item in missed_days(last, day + timedelta(days=1))
              if item.isoformat() not in covered and item.isoformat() not in studied]
    _add_days(state, missed, "earnback")
    start = _day(value.get("start")) or last - timedelta(days=lost - 1)
    state["run_start"] = start.isoformat()
    state.pop("earnback", None)
    state.pop("break", None)
    _store(profile, state)
    streak = lost + len(studied)
    profile.current_streak = streak
    profile.longest_streak = max(int(getattr(profile, "longest_streak", 0) or 0), streak)
    # The week on the screen marks the days that came back.
    return {"completed": True, "counted": True, "lost": lost, "streak": streak,
            "returned": [item.isoformat() for item in missed[-7:]]}


def earnback_view(profile, day: date) -> dict | None:
    """What the learner sees: the lost streak, the lessons done and the days left."""
    value = _earnback(_state(profile), day)
    if value is None:
        return None
    return {"lost": int(value["lost"]), "done": min(int(value.get("done") or 0), int(value["need"])),
            "need": int(value["need"]), "until": value["until"],
            "days_left": (_day(value["until"]) - day).days}


def covered_days(profile, day: date, first: date, last: date) -> list[dict]:
    """The days from ``first`` to ``last`` that a freeze, a repair or lessons gave back."""
    rows = {str(row.get("d")): str(row.get("s") or "freeze") for row in _state(profile).get("days") or []
            if isinstance(row, dict)}
    rows.update({value.isoformat(): "freeze" for value in coverable_gap(profile, day)})
    return [{"date": key, "kind": rows[key]} for key in sorted(rows)
            if (parsed := _day(key)) and first <= parsed <= last]


def chest_index(xp_total: int) -> int:
    """The hundred whose chest is the last one earned; -1 before the first chest."""
    return (max(0, int(xp_total or 0)) + 100 - CHEST_AT) // 100 - 1


def chest_ready(profile, xp_total: int) -> bool:
    opened = _state(profile).get("chest")
    return chest_index(xp_total) > (opened if isinstance(opened, int) else -1)


def mark_chest(profile, xp_total: int) -> None:
    state = _state(profile)
    state["chest"] = chest_index(xp_total)
    _store(profile, state)


def chest_gives_freeze(profile) -> bool:
    """ALR-10: the path chest gives a freeze while the reserve has room."""
    if reserve(profile) >= FREEZE_MAX:
        return False
    profile.streak_freezes = reserve(profile) + 1
    return True


def snapshot_fields(profile, day: date, week_start: date, *, is_pro: bool) -> dict:
    pending = len(coverable_gap(profile, day))
    return {
        "streak_freezes": {
            # The reserve left once today's covered gap is spent.
            "count": reserve(profile) - pending,
            "max": FREEZE_MAX,
            "days": week_days(profile, week_start, day),
        },
        "streak_repair": repair_offer(profile, day, is_pro=is_pro),
    }
