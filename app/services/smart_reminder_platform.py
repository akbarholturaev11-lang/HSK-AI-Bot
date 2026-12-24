"""D43: which app an opened account's Smart study reminder goes to. Reads only.

One order for the day's single reminder (D03, D06):

1. the platform the learner locked — only there;
2. an Android app in use;
3. an iPhone PWA opened within the last week;
4. a working Telegram;
5. nothing else is left: an app that was not opened for long will do.

An Android app is in use when all of these hold: notifications are allowed and
the phone reported it to the server within 36 hours (the capability's own
life), a person opened the app or finished a lesson in it within seven days,
and the build judges a grant without the phone's wall clock (X8).

The account's reviewed owner in ``smart_reminder_routing`` does not move with
this choice. Only the day's job does, once, when the day is planned. So a
choice never cancels a planned reminder and nothing jumps in the middle of a
day. ``smart_reminder_reserve`` passes a job the phone surely did not show to
Telegram.

Closed by default: no listed account and zero percent.
"""
from datetime import datetime, time, timedelta, timezone
from functools import lru_cache
import hashlib
import json

from sqlalchemy import and_, or_, select

from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.desktop import DesktopDevice

OPENED_WITHIN = timedelta(days=7)
# The phone is given this long to ask for its grant; less just before midnight.
SILENCE = timedelta(minutes=15)
SILENCE_BEFORE_MIDNIGHT = timedelta(minutes=5)
BEFORE_MIDNIGHT = timedelta(minutes=30)
MAX_OPEN_ROWS = 512  # Work bound for one account's week, not a policy number.
# Only /api/v3/pwa/map writes this key: a page the person opened on the iPhone.
PWA_OPEN_KEY = "pwa-course-v3:miniapp-opened:"


@lru_cache(maxsize=8)
def _listed(raw):
    return frozenset(int(part) for part in (p.strip() for p in raw.split(","))
                     if part.isascii() and part.isdigit() and int(part) > 0)


def choice_bucket(user_id: int) -> int:
    """Stable 0..99 place of an account; a larger percent keeps the earlier ones."""
    digest = hashlib.sha256(f"hsk-smart-platform-choice-v1:{user_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big") % 100


def platform_choice_open(user_id) -> bool:
    """The owner opens each stage: listed accounts first, then a percent."""
    from app.config import settings
    if type(user_id) is not int or user_id <= 0:
        return False
    if user_id in _listed(str(getattr(settings, "SMART_REMINDER_PLATFORM_CHOICE_USER_IDS", "") or "")):
        return True
    percent = getattr(settings, "SMART_REMINDER_PLATFORM_CHOICE_PERCENT", 0)
    return type(percent) is int and choice_bucket(user_id) < percent


def trusts_server_time(app_version) -> bool:
    """The build judges a grant by server time and elapsed time, not by its own clock (X8)."""
    from app.config import settings
    from app.services.desktop_semver import parse_desktop_semver
    try:
        own = parse_desktop_semver(app_version or "")
        first = parse_desktop_semver(str(getattr(settings, "SMART_REMINDER_PLATFORM_MIN_ANDROID", "") or ""))
    except ValueError:
        return False  # An unknown build, or no first build named: Telegram keeps the day.
    return (own.major, own.minor, own.patch) >= (first.major, first.minor, first.patch)


def opened_since(now):
    """Start of the UTC day seven days back.

    `android_app_opened` is written once per device and UTC day, at that day's
    first open. Counting whole days keeps a person who came back later the
    same day; an app unopened for eight days is always outside.
    """
    return datetime.combine((now - OPENED_WITHIN).astimezone(timezone.utc).date(), time.min, timezone.utc)


async def opened_phones(session, user_id, now) -> frozenset:
    """Android devices a person used within a week.

    Never `desktop_devices.last_seen_at`: the hourly background request moves
    it while the app stays closed.
    """
    event = CourseMiniAppEvent
    rows = (await session.scalars(select(event.payload_json).where(
        event.user_id == user_id, event.created_at >= opened_since(now), event.created_at <= now,
        or_(event.event_name == "android_app_opened",
            and_(event.event_name == "lesson_completed", event.source == "android_course")))
        .order_by(event.created_at.desc(), event.id.desc()).limit(MAX_OPEN_ROWS))).all()
    devices = set()
    for raw in rows:
        try:
            payload = json.loads(raw or "{}")
        except (ValueError, TypeError):
            continue
        device = payload.get("device_id") if isinstance(payload, dict) else None
        if isinstance(device, str) and device:
            devices.add(device)
    return frozenset(devices)


async def pwa_opened(session, user_id, now) -> bool:
    event = CourseMiniAppEvent
    return await session.scalar(select(event.id).where(
        event.user_id == user_id, event.event_name == "miniapp_opened",
        event.dedupe_key.startswith(PWA_OPEN_KEY, autoescape=True),
        event.created_at >= opened_since(now), event.created_at <= now).limit(1)) is not None


async def first_choice(session, user_id, destinations, now):
    """The destinations of the first rule that has one; `destinations` when none is used now.

    Every listed phone already reported notifications allowed within 36 hours.
    """
    phones = [d for d in destinations if d.channel == "android"]
    if phones:
        opened = await opened_phones(session, user_id, now)
        versions = dict((await session.execute(select(DesktopDevice.id, DesktopDevice.app_version).where(
            DesktopDevice.user_id == user_id, DesktopDevice.id.in_([d.device_id for d in phones])))).all())
        used = [d for d in phones if d.device_id in opened and trusts_server_time(versions.get(d.device_id))]
        if used:
            return used
    browsers = [d for d in destinations if d.channel == "pwa"]
    if browsers and await pwa_opened(session, user_id, now):
        return browsers
    return [d for d in destinations if d.channel == "telegram"] or list(destinations)


def silence_ends(scheduled_at, day_end):
    """When a phone that never asked for its grant loses the day's reminder.

    A day is always given to an app before its own time (the queue refuses a
    past one), so the phone has the whole wait.
    """
    close = day_end - scheduled_at < BEFORE_MIDNIGHT
    return scheduled_at + (SILENCE_BEFORE_MIDNIGHT if close else SILENCE)
