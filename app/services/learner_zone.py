"""The zone a learner lives by when the phone's own zone is set wrong (OpenSpec `learner-zone`).

Many phones here keep a foreign zone while the clock was moved by hand to the
local time: Moscow is chosen, the screen shows Tashkent. Such a clock is wrong
by whole hours, and those hours are exactly what the zone is wrong by. This is
the only place that decides it; the clients send what the phone says and follow
the answer, so the streak's day, Smart and the widgets can never disagree.
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.services.smart_reminder_rollout import legacy_zone

# The phone's own clock in epoch milliseconds, sent beside its zone offset.
PHONE_CLOCK_HEADER = "X-Phone-Clock"
HOUR_MS = 3_600_000
# Under this a clock is merely wrong; the widgets and Smart already allow for that.
MIN_ERROR_MS = 45 * 60_000
# How far from whole hours a hand-set clock may stand.
TOLERANCE_MS = 10 * 60_000
MIN_OFFSET, MAX_OFFSET = -720, 840


def corrected_offset(offset: int | None, phone_ms: int | None, now_ms: int) -> int | None:
    """The learner's offset in minutes, or None where the phone's zone stands."""
    if offset is None or phone_ms is None:
        return None
    ahead = phone_ms - now_ms
    hours = round(ahead / HOUR_MS)
    if abs(ahead) <= MIN_ERROR_MS or abs(ahead - hours * HOUR_MS) > TOLERANCE_MS:
        return None
    learner = offset + hours * 60
    # A clock lost by days is no zone, and only whole hours have a fixed zone to name.
    return learner if MIN_OFFSET <= learner <= MAX_OFFSET and learner % 60 == 0 else None


def _phone_ms(request) -> int | None:
    raw = request.headers.get(PHONE_CLOCK_HEADER) or ""
    return int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 15 else None


def corrected(request, offset: int | None, settings_obj, *, now: datetime | None = None) -> int | None:
    if getattr(settings_obj, "LEARNER_ZONE_FIX_ENABLED", False) is not True:
        return None
    moment = now or datetime.now(timezone.utc)
    return corrected_offset(offset, _phone_ms(request), int(moment.timestamp() * 1000))


def learner_offset(request, offset: int | None, settings_obj, *, now: datetime | None = None) -> int | None:
    """What an endpoint keeps in place of the phone's own [offset]."""
    fixed = corrected(request, offset, settings_obj, now=now)
    return offset if fixed is None else fixed


def map_fields(request, offset: int | None, settings_obj, *, now: datetime | None = None) -> dict[str, str]:
    """What a course map adds: the zone the client must use, only where it is not the phone's."""
    fixed = corrected(request, offset, settings_obj, now=now)
    return {} if fixed is None else {"learner_zone": legacy_zone(fixed // 60)}
