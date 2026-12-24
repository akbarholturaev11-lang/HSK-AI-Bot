"""Home presence v1: one learner state for both widgets, the icon and the tap.

Platform-neutral reference (docs/smart-reminders/panda-widgets-icons/
HOME_PRESENCE_CONTRACT.md). It decides nothing about the day itself: the
canonical state, the secured day, the risk and the return band come from the
one widget engine (Android ``WidgetVisualResolver``, fed by the shared smart
widget context), and the streak, freezes, repair offer and five-day calendar
come from the server snapshot. This module only projects those facts onto
stable keys that every client maps to its own resources:

- a presence state with its small (2x1) and medium (4x2) card: pose, panda
  badge, background, flame, count, localization keys and the calendar;
- the launcher icon variant;
- the semantic tap action;
- the next local minute at which the projection can change.

``roll`` carries the last server answer over the learner's midnight without a
network, by the server's own streak and freeze rule.

No platform resource id, intent, activity or account identifier enters it.
``tests/fixtures/home_presence_v1.json`` holds the shared cases;
``scripts/export_home_presence_goldens.py`` freezes the expected results for
the Android JVM tests and, later, the iPhone adapter.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from typing import Any

VERSION = 1
# The engine's urgency steps inside "study time reached" (fractions of the
# span from the personal study minute to midnight). WidgetVisualResolver uses
# the same three numbers; changing one side without the other fails the goldens.
URGENCY_STEPS = (0.33, 0.66, 0.85)
DAY_MINUTES = 24 * 60
# The last hour before the learner's midnight, when the widgets count down.
LAST_HOUR_MINUTE = 23 * 60
# Owner decision 2026-12-24: a streak without today's lesson is urged at least
# this much by these local minutes, whatever the personal study time is.
EVENING_STAGES = ((16 * 60, "waiting"), (20 * 60, "evening"), (22 * 60, "late"), (LAST_HOUR_MINUTE, "final"))
# Yesterday's freeze is told until then.
FREEZE_TOLD_UNTIL = 20 * 60
# An answer older than this says nothing about today (`roll`).
ROLL_DAYS = 7
CALENDAR_KINDS = ("studied", "freeze", "repair", "none")
ENGINE_STATES = ("MORNING", "DAY", "WAITING", "EVENING", "LATE", "CRITICAL", "COMPLETED")
ACCESS = ("active", "unlinked", "stale", "foundation")
SPECIALS = ("milestone", "streak_broken", "comeback", "new_user")
ICONS = ("default", "waiting", "evening", "at_risk", "frozen", "repair",
         "inactive_1", "inactive_2", "inactive_3")
ACTIONS = ("sign_in", "start_foundation", "resume_lesson", "open_lesson", "open_course")
POSES = ("idle", "complete", "trophy", "gift", "fist", "surprise", "laugh", "worried",
         "wave", "point", "read", "write", "think", "cheer", "hug",
         "clock", "bored", "keep", "alarm", "protect", "hourglass", "plead", "iced", "mend", "sad",
         "sleep", "tea", "rain", "knock", "spyglass", "peek", "last_hour")


@dataclass(frozen=True)
class Look:
    """One drawing of a state: the pose, the line, and a shorter line for the 2x1 card.

    ``short`` exists only where the full line does not fit the small card in
    one of the three languages (checked by the rendered gallery).
    """

    pose: str
    line: str
    short: str | None = None


# Every presence state and the looks it may show, in a fixed order. The order
# is part of the contract: a stable hash picks the index, so appending keeps
# today's pick for the other learners, and reordering moves it.
CATALOG: dict[str, tuple[Look, ...]] = {
    "signed_out": (Look("point", "widget_unlinked"),),
    "offline": (Look("read", "widget_stale"),),
    "foundation": (Look("write", "widget_foundation"),),
    "first_lesson": (Look("wave", "widget_duo_ready"),),
    "start": (Look("point", "widget_duo_lets_practice"), Look("wave", "widget_duo_three_minutes")),
    "streak_broken": (Look("sad", "widget_duo_streak_broken"),),
    "inactive_1": (Look("wave", "presence_line_hanzi_waiting"),
                   Look("sleep", "presence_line_wake_panda"),
                   Look("tea", "presence_line_tea_ready")),
    "inactive_2": (Look("read", "presence_line_one_word"),
                   Look("rain", "presence_line_waiting_in_rain"),
                   Look("knock", "presence_line_knock")),
    "inactive_3": (Look("wave", "presence_line_fresh_start"),
                   Look("spyglass", "presence_line_looking_for_you"),
                   Look("peek", "presence_line_still_here")),
    "repairable": (Look("mend", "presence_line_repair"),),
    "frozen": (Look("iced", "moments_line_freeze", "presence_line_frozen_short"),),
    "lesson_paused": (Look("read", "presence_line_resume"),),
    "calm": (Look("idle", "widget_duo_practice_time"), Look("read", "widget_duo_ready"),
             Look("think", "widget_duo_three_minutes")),
    "waiting": (Look("clock", "widget_duo_time_practice"), Look("wave", "widget_duo_lets_practice")),
    "evening": (Look("bored", "widget_duo_practice_now"), Look("keep", "widget_duo_save_streak")),
    "late": (Look("alarm", "widget_duo_getting_late"), Look("protect", "widget_duo_dont_break")),
    "final": (Look("hourglass", "widget_duo_last_chance"), Look("plead", "widget_duo_please_practice")),
    "last_hour": (Look("last_hour", "streak_countdown_line"),),
    "secured": (Look("complete", "widget_duo_great_job"), Look("laugh", "widget_duo_done_today"),
                Look("cheer", "widget_duo_streak_safe"), Look("hug", "widget_duo_see_tomorrow")),
    "new_streak": (Look("cheer", "widget_duo_new_user", "presence_line_first_day_short"),),
    "comeback": (Look("cheer", "widget_duo_comeback"),),
    "milestone": (Look("trophy", "widget_duo_milestone"),),
}

# Card background family per state (the existing widget palette).
BACKGROUND = {
    "signed_out": "ready", "offline": "ready", "foundation": "early", "first_lesson": "ready",
    "start": "early", "streak_broken": "away", "inactive_1": "sleep", "inactive_2": "away",
    "inactive_3": "desert", "repairable": "away", "frozen": "sleep", "lesson_paused": "waiting",
    "calm": "early", "waiting": "waiting", "evening": "evening", "late": "late", "final": "critical",
    "last_hour": "last_hour", "secured": "complete", "new_streak": "complete", "comeback": "complete", "milestone": "complete",
}

SECURED_STATES = frozenset({"secured", "new_streak", "comeback", "milestone"})
COUNTLESS_STATES = frozenset({"signed_out", "offline", "foundation", "first_lesson"})
# States whose look follows the engine's urgency, so the clock can move them.
CLOCK_STATES = frozenset({"calm", "waiting", "evening", "late", "final", "lesson_paused", "frozen"})
URGENCY_STATES = {"MORNING": "calm", "DAY": "calm", "WAITING": "waiting", "EVENING": "evening",
                  "LATE": "late", "CRITICAL": "final", "COMPLETED": "calm"}
# Phases in which the learner asked to be left alone, or nothing is known.
RESTING = frozenset({"paused", "quiet", "unavailable"})
URGENCY_ICON = {"calm": "default", "waiting": "waiting", "evening": "evening",
                "late": "at_risk", "final": "at_risk", "last_hour": "at_risk"}
# The urgency states one unfinished day passes through, in clock order. Along
# this path a look already shown earlier the same day is not shown again.
DAY_PATH = ("calm", "waiting", "evening", "late", "final")


@dataclass(frozen=True)
class PresenceFacts:
    """What the platform adapter knows, already validated and fenced.

    ``state``, ``secured``, ``at_risk``, ``return_band`` and ``special`` are the
    widget engine's output; the rest is the server snapshot of the same fetch.
    ``study_minute`` is the personal study minute only while the engine is in
    a personal phase (``before_study`` / ``study_time_reached``).
    ``quiet_minutes`` are the learner's own quiet-time boundaries: only moments
    at which the look can change. ``countdown`` is true while the server opens
    the running clock for this learner tonight and the device knows the time.
    """

    access: str
    state: str
    local_date: date
    minute: int
    key: str
    streak: int = 0
    xp: int = 0
    secured: bool = False
    at_risk: bool = False
    return_band: int = 0
    special: str | None = None
    special_days: int = 0
    freezes: int = 0
    repair_until: date | None = None
    repair_streak: int = 0
    recent_days: tuple[tuple[date, str], ...] = field(default_factory=tuple)
    lesson_in_progress: bool = False
    study_minute: int | None = None
    phase: str = "neutral"
    countdown: bool = False
    quiet_minutes: tuple[int, ...] = ()

    @classmethod
    def from_json(cls, raw: dict[str, Any]) -> "PresenceFacts":
        days = tuple((date.fromisoformat(row["date"]), str(row["kind"])) for row in raw.get("recent_days") or ())
        repair = raw.get("repair_until")
        return cls(
            access=str(raw["access"]), state=str(raw["state"]),
            local_date=date.fromisoformat(raw["local_date"]), minute=int(raw["minute"]), key=str(raw["key"]),
            streak=int(raw.get("streak") or 0), xp=int(raw.get("xp") or 0),
            secured=bool(raw.get("secured")), at_risk=bool(raw.get("at_risk")),
            return_band=int(raw.get("return_band") or 0), special=raw.get("special"),
            special_days=int(raw.get("special_days") or 0), freezes=int(raw.get("freezes") or 0),
            repair_until=date.fromisoformat(repair) if repair else None,
            repair_streak=int(raw.get("repair_streak") or 0), recent_days=days,
            lesson_in_progress=bool(raw.get("lesson_in_progress")),
            study_minute=raw.get("study_minute"), phase=str(raw.get("phase") or "neutral"),
            countdown=bool(raw.get("countdown")),
            quiet_minutes=tuple(int(value) for value in raw.get("quiet_minutes") or ()),
        )


def fnv1a(value: str) -> int:
    """FNV-1a, 32 bits, over UTF-8; the engine's own stable hash."""
    result = 2_166_136_261
    for byte in value.encode("utf-8"):
        result ^= byte
        result = (result * 16_777_619) & 0xFFFFFFFF
    return result


def roll(facts: PresenceFacts, today: date, minute: int, *, resting: bool = False) -> PresenceFacts:
    """The facts of an earlier day, as they stand on ``today`` without a network.

    The server's own rule (``course_streak_freeze``): the missed days are the
    ones after the last lesson, and the reserve covers all of them or none. It
    is only a view: nothing is spent and nothing is sent, and the next server
    answer replaces it. A streak the reserve does not cover becomes zero without
    a word about a break, because a lesson on another device is not known here.
    Neither the running clock nor the personal study time survives the night.
    """
    days = (today - facts.local_date).days
    if days == 0 or facts.access not in {"active", "foundation"}:
        return replace(facts, minute=minute, local_date=today)
    if not 0 < days <= ROLL_DAYS:
        return replace(facts, minute=minute, local_date=today, access="stale")
    missed = days - 1 if facts.secured else days
    kept = facts.streak > 0 and missed <= facts.freezes
    known = {day: kind for day, kind in facts.recent_days if day < facts.local_date}
    known[facts.local_date] = "studied" if facts.secured else "none"
    if kept:
        known.update({today - timedelta(days=back): "freeze" for back in range(1, missed + 1)})
    # A Pro repair that is already open keeps its own date; a new one is the server's to offer.
    offer = facts.secured and days == 1 if facts.streak > 0 else not facts.secured
    return replace(
        facts, local_date=today, minute=minute, state="DAY", phase="quiet" if resting else "neutral",
        streak=facts.streak if kept else 0, freezes=facts.freezes - missed if kept else facts.freezes,
        secured=False, at_risk=False, special=None, special_days=0, study_minute=None, countdown=False,
        return_band=facts.return_band if facts.streak <= 0 and not facts.secured else 0,
        repair_until=facts.repair_until if offer else None, repair_streak=facts.repair_streak if offer else 0,
        recent_days=tuple((day, known.get(day, "none"))
                          for day in (today - timedelta(days=back) for back in range(4, -1, -1))),
    )


def streak_open(facts: PresenceFacts) -> bool:
    """A living streak that has no lesson today, and a learner who did not ask to be left alone."""
    return (facts.access == "active" and facts.streak > 0 and not facts.secured
            and facts.phase not in RESTING)


def ends_tonight(facts: PresenceFacts) -> bool:
    """A streak that midnight breaks, and a clock that may run for it.

    The same condition as the reminder card: a living streak, no lesson today
    and no freeze in reserve. A rest or quiet time the learner chose is never
    interrupted.
    """
    return streak_open(facts) and facts.countdown and facts.freezes <= 0


def urgency(facts: PresenceFacts) -> str:
    """The stronger of the engine's personal step and the evening's own hours."""
    own = URGENCY_STATES.get(facts.state, "calm")
    if not streak_open(facts):
        return own
    hours = [state for start, state in EVENING_STAGES if facts.minute >= start]
    return max([own, *hours], key=DAY_PATH.index)


def presence_state(facts: PresenceFacts) -> str:
    """The one presence state, by fixed priority.

    Access first, so an old or foreign cache can never speak; then the secured
    day (a lesson today wins over every warning); then the last hour of a
    streak that ends tonight, whatever else the day holds; then the facts that only an
    unfinished day has, the dated repair offer before the paused lesson, which
    can wait; then the day's urgency. A freeze is told until 20:00 and never
    hides a streak that is at risk again tonight, and a lesson left open before
    a long break does not replace the invitation back.
    """
    if facts.access == "unlinked":
        return "signed_out"
    if facts.access == "stale":
        return "offline"
    if facts.access == "foundation":
        return "foundation"
    if facts.xp <= 0 and facts.streak <= 0 and not facts.secured:
        return "first_lesson"
    if facts.secured:
        if facts.special == "milestone":
            return "milestone"
        if facts.special == "comeback":
            return "comeback"
        if facts.special == "new_user":
            return "new_streak"
        return "secured"
    if ends_tonight(facts) and facts.minute >= LAST_HOUR_MINUTE:
        return "last_hour"
    stage = urgency(facts)
    if facts.repair_until is not None and facts.repair_until >= facts.local_date:
        return "repairable"
    if facts.lesson_in_progress and facts.return_band <= 0:
        return "lesson_paused"
    if (facts.streak > 0 and _yesterday_kind(facts) == "freeze"
            and (facts.minute < FREEZE_TOLD_UNTIL or stage == "calm")):
        return "frozen"
    if facts.streak <= 0:
        if facts.return_band >= 1:
            return "inactive_%d" % min(3, facts.return_band)
        if facts.special == "streak_broken":
            return "streak_broken"
        return "start"
    return stage


def _yesterday_kind(facts: PresenceFacts) -> str | None:
    for day, kind in facts.recent_days:
        if (facts.local_date - day).days == 1:
            return kind
    return None


def icon_for(state: str, facts: PresenceFacts) -> str:
    """The launcher icon follows the same state; a finished or unknown day is the brand icon."""
    if state in {"frozen", "repairable"}:
        return {"frozen": "frozen", "repairable": "repair"}[state]
    if state.startswith("inactive_"):
        return state
    if state == "lesson_paused":
        return URGENCY_ICON[urgency(facts)] if facts.streak > 0 else "default"
    return URGENCY_ICON.get(state, "default")


def action_for(state: str, facts: PresenceFacts) -> str:
    if state == "signed_out":
        return "sign_in"
    if state == "foundation":
        return "start_foundation"
    if state == "lesson_paused" or state == "last_hour" and facts.lesson_in_progress:
        return "resume_lesson"
    if state in SECURED_STATES or state in {"offline", "repairable"}:
        return "open_course"
    return "open_lesson"


def flame_for(state: str, facts: PresenceFacts) -> str:
    if state in COUNTLESS_STATES:
        return "none"
    if state in SECURED_STATES:
        return "lit"
    if state == "frozen":
        return "frozen"
    if state == "last_hour" or facts.streak > 0 and (facts.at_risk or streak_open(facts) and urgency(facts) != "calm"):
        return "risk"
    return "calm"


def calendar(facts: PresenceFacts) -> list[dict]:
    """Today and the four days before it; today counts only once it is secured."""
    known = {day: kind for day, kind in facts.recent_days if kind in CALENDAR_KINDS}
    rows = []
    for back in range(4, -1, -1):
        day = date.fromordinal(facts.local_date.toordinal() - back)
        kind = known.get(day, "none")
        if back == 0:
            kind = "studied" if facts.secured else ("none" if kind == "studied" else kind)
        rows.append({"date": day.isoformat(), "weekday": day.isoweekday(), "kind": kind, "today": back == 0})
    return rows


def recompute_minute(state: str, facts: PresenceFacts) -> int | None:
    """The next local minute today at which the projection can change; None is midnight.

    The engine's own boundaries count: the personal study minute and the three
    urgency steps after it. A streak without today's lesson adds the evening's
    fixed hours, and the learner's quiet time its two ends.
    """
    marks = [start for start, _ in EVENING_STAGES] if streak_open(facts) else []
    if facts.access == "active" and facts.streak > 0 and not facts.secured:
        marks += facts.quiet_minutes
    due = facts.study_minute
    if state in CLOCK_STATES and facts.access == "active" and due is not None and 0 <= int(due) < DAY_MINUTES:
        due = int(due)
        marks += [due] + [due + _ceil((DAY_MINUTES - due) * step) for step in URGENCY_STEPS]
    future = [mark for mark in marks if facts.minute < mark < DAY_MINUTES]
    return min(future) if future else None


def _ceil(value: float) -> int:
    whole = int(value)
    return whole if whole >= value else whole + 1


def pick(key: str, local_date: date, state: str) -> int:
    """The look index of one state for one learner and day.

    A stable hash chooses where to start. Along ``DAY_PATH`` the choice then
    skips a look whose pose or line an earlier state of the same day already
    showed, so the panda and its words do not repeat while the evening
    closes in. It needs no memory of what was drawn: the earlier choices are
    the same pure function of the key, the day and the state.
    """
    def hashed(name: str) -> int:
        return fnv1a("%s|%s|%s" % (key, local_date.isoformat(), name)) % len(CATALOG[name])

    if state not in DAY_PATH:
        return hashed(state)
    shown: set[str] = set()
    for name in DAY_PATH:
        pool = CATALOG[name]
        start = hashed(name)
        index = next((i for i in ((start + step) % len(pool) for step in range(len(pool)))
                      if pool[i].pose not in shown and pool[i].line not in shown), start)
        if name == state:
            return index
        shown |= {pool[index].pose, pool[index].line}
    raise AssertionError(state)


def project(facts: PresenceFacts) -> dict:
    """The whole home-screen frame for one learner moment."""
    state = presence_state(facts)
    looks = CATALOG[state]
    index = pick(facts.key, facts.local_date, state)
    look = looks[index]
    # The count is the server's streak, shown only while it means something:
    # never for another account's, an old or a not-yet-started day.
    shows_count = state not in COUNTLESS_STATES and (facts.streak > 0 or facts.secured)
    count = max(0, facts.streak) if shows_count else None
    badge = "snow" if state == "frozen" else None
    said = {"key": look.line}
    if state == "repairable":
        said["args"] = [max(0, facts.repair_streak)]
    small_said = dict(said, key=look.short) if look.short else said
    headline = {"key": "presence_streak_days", "quantity": count} if count is not None else said
    line = said if count is not None else None
    flame = flame_for(state, facts) if count is not None else "none"
    return {
        "version": VERSION,
        "state": state,
        "small": {"key": "small.%s.%d" % (state, index), "pose": look.pose, "badge": badge,
                  "background": BACKGROUND[state], "flame": flame, "count": count,
                  "line": small_said},
        "medium": {"key": "medium.%s.%d" % (state, index), "pose": look.pose, "badge": badge,
                   "background": BACKGROUND[state], "flame": flame, "count": count,
                   "headline": headline, "line": line,
                   "calendar": calendar(facts) if count is not None else []},
        "icon": icon_for(state, facts),
        "action": action_for(state, facts),
        # The clients draw a clock that runs to local midnight in place of the line.
        "countdown": state == "last_hour",
        "recompute_minute": recompute_minute(state, facts),
    }


def catalog_json() -> dict:
    """The catalog as data, so a client can prove it carries the same table."""
    return {state: [{"pose": look.pose, "line": look.line} | ({"short": look.short} if look.short else {})
                    for look in looks]
            for state, looks in CATALOG.items()} | {"_background": dict(BACKGROUND)}


def home_presence_flags(settings_obj, user, *, countdown: bool = False, rest: dict | None = None,
                        now: datetime | None = None) -> dict:
    """Server switches for the Android home screen of one learner.

    The dynamic launcher icon stays off until a live launcher pass approves
    it: it needs the global flag and the learner's internal id in the
    allowlist (``*`` is the deliberate all-user switch). ``countdown`` is the
    answer of ``streak_countdown.open_tonight`` for the same learner, ``rest``
    the times they asked to be left alone (``streak_countdown.Rest.wire``), or
    None where this request did not read them.
    ``server_time_ms`` is read last: a phone keeps the time from it by its time
    since boot, so its own clock may be wrong by any amount.
    """
    raw = str(getattr(settings_obj, "ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS", "") or "").strip()
    enabled = bool(getattr(settings_obj, "ANDROID_DYNAMIC_APP_ICON_ENABLED", False))
    allowed = False
    if enabled and raw == "*":
        allowed = True
    elif enabled and raw:
        try:
            ids = {int(value.strip()) for value in raw.split(",") if value.strip()}
        except ValueError:
            ids = set()
        allowed = int(getattr(user, "id", 0) or 0) in ids
    moment = now or datetime.now(timezone.utc)
    return {"version": VERSION, "dynamic_icon": allowed, "countdown": countdown, "rest": rest,
            "server_time_ms": int(moment.timestamp() * 1000)}
