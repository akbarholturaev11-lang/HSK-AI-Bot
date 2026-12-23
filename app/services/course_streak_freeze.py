"""Streak freezes, the Pro repair and the path chest reward (ALR-05 + ALR-10).

Owner decision 2026-12-14 ("gemless Duolingo"):

- The learner keeps a reserve of up to ``FREEZE_MAX`` freezes.
- The award that resumes a streak after missed days uses one freeze per
  missed day, but only when the reserve covers the whole gap. The streak then
  continues as if the days were kept, and a ``freeze_used`` moment is planned.
- A streak run earns +1 freeze the day it reaches ``EARN_AT_STREAK`` days.
  The streak only grows inside a run, so that day comes once per run.
- Pro learners may repair a broken streak once a calendar month, within 48
  hours of the break (the two local days after the missed day). Free learners
  have no repair.
- The path chest gives a freeze while the reserve is below the maximum,
  otherwise XP, and each hundred of XP opens one chest.

Every value here is stored on the learner's own profile row; nothing is
estimated on the client.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

FREEZE_MAX = 2
EARN_AT_STREAK = 7
# The streak shows as broken from the start of the second day after the last
# active day; the repair is offered on that day and the next (48 hours).
REPAIR_FIRST_GAP = 2
REPAIR_LAST_GAP = 3
KEEP_DAYS = 14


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
    _store(profile, state)
    profile.current_streak = plan["streak"]
    if not plan["restarted"]:
        # The covered days end yesterday, so today's lesson continues the run.
        profile.last_activity_date = plan["missed"][-1]
    profile.longest_streak = max(int(getattr(profile, "longest_streak", 0) or 0), plan["streak"])
    return plan["streak"]


def chest_index(xp_total: int) -> int:
    return max(0, int(xp_total or 0)) // 100


def chest_opened(profile, xp_total: int) -> bool:
    return _state(profile).get("chest") == chest_index(xp_total)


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
