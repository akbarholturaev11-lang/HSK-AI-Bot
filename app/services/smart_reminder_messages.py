"""Situation-aware, non-repeating copy for the Smart study reminder (D33).

One selector for Telegram, iPhone PWA and Android. The day's variant key is
chosen once, stored on the job and reused by retries, the Android claim and
the inbox. Admin custom text for a language still wins over the library.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import hashlib
from html import escape
import logging
import re

from sqlalchemy import func, select, update

from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.smart_reminder import SmartReminderAttempt, SmartReminderJob
from app.services.course_daily_window import local_day_key
from app.services.course_streak_freeze import coverable_gap
from app.services.learning_signals import LEARNING_ACTIVITY_TYPES
from app.services.notification_i18n import notification_message
from app.services.notification_template_service import KEY_SMART_STUDY, NotificationTemplateService


# Situation -> number of catalog variants `smart.msg.<situation>.v<n>.title|body`.
POOLS = {"daily": 8, "streak": 6, "comeback": 8, "long_break": 10, "review": 6, "slipping": 6, "habit": 8}
COMEBACK_AFTER_DAYS = 2
LONG_BREAK_AFTER_DAYS = 8
# D36: a review reminder needs this many distinct due words; the count shown
# is capped so the query stays bounded.
REVIEW_MIN_WORDS = 3
REVIEW_COUNT_CAP = 99
# D37 (ALR-12): rhythm from verified study days of the last four weeks. A
# habit of HABIT_DAYS a week that drops by SLIP_DROP days is slipping; a
# learner who never reaches REGULAR_DAYS a week is intermittent.
RHYTHM_DAYS = 28
HABIT_DAYS = 3
SLIP_DROP = 2
REGULAR_DAYS = 4
TITLE_MAX = 60
BODY_MAX = 160
# Copy that says the learner studied yesterday; untrue on a day a freeze covers.
SAYS_YESTERDAY = frozenset({"streak.v6"})
logger = logging.getLogger(__name__)
_KEY = re.compile(r"(daily|streak|comeback|long_break|review|slipping|habit)\.v([1-9][0-9]?)")
_MAX_KEYS = 256
JOB = SmartReminderJob.__table__
ATTEMPT = SmartReminderAttempt.__table__


@dataclass(frozen=True)
class MessageFacts:
    today: date | None = None
    last_study_day: date | None = None
    streak: int = 0
    due_words: int = 0
    study_days: tuple[date, ...] = ()
    # The streak lives only because the freeze reserve covers the missed days.
    frozen: bool = False
    # The reserve itself: with one left, tonight cannot break the streak.
    freezes: int = 0


@dataclass(frozen=True)
class SmartStudyContent:
    """`text` keeps `{lesson}` so every caller formats it exactly as before."""
    text: str
    media_type: str = "none"
    media_path: str | None = None
    content_key: str | None = None
    streak: int = 0
    due_words: int = 0
    freezes: int = 0

    @property
    def opens_practice(self) -> bool:
        return opens_practice(self.content_key)

    @property
    def streak_ends_tonight(self) -> bool:
        """The copy speaks of a streak and no freeze would cover today."""
        return situation_of(self.content_key) == "streak" and self.streak > 0 and self.freezes <= 0

    def params(self, lesson):
        values = {"template_service": KEY_SMART_STUDY, "lesson": lesson}
        if self.content_key:
            values |= {"content_key": self.content_key, "streak": self.streak}
            if opens_practice(self.content_key):
                values["words"] = self.due_words
        return values


def is_key(value) -> bool:
    match = _KEY.fullmatch(value) if isinstance(value, str) else None
    return bool(match) and int(match.group(2)) <= POOLS[match.group(1)]


def situation_of(key) -> str:
    """ALR-12b: the stored variant's situation, `none` without a library key."""
    return key.split(".", 1)[0] if is_key(key) else "none"


def opens_practice(key) -> bool:
    """D36: only a stored `review` variant opens Practice; everything else,
    custom Admin text included, keeps the lesson destination."""
    return is_key(key) and key.startswith("review.")


def _gap(facts: MessageFacts) -> int | None:
    return ((facts.today - facts.last_study_day).days
            if facts.today and facts.last_study_day else None)


def rhythm(facts: MessageFacts) -> str:
    """D37: `lapsed`, `slipping`, `regular`, `intermittent` or `new`.

    Weeks are rolling seven-day spans back from today (week 0 includes today).
    The earlier baseline is the stronger of last week and the average of the
    two weeks before it, so a drop over two weeks is still seen.
    """
    gap = _gap(facts)
    if gap is not None and gap >= LONG_BREAK_AFTER_DAYS:
        return "lapsed"
    if facts.today is None:
        return "new"
    days = {day for day in facts.study_days if 0 <= (facts.today - day).days < RHYTHM_DAYS}
    weeks = [sum(1 for day in days if 7 * n <= (facts.today - day).days < 7 * (n + 1)) for n in range(4)]
    baseline = max(weeks[1], (weeks[2] + weeks[3] + 1) // 2)
    if baseline >= HABIT_DAYS and weeks[0] <= baseline - SLIP_DROP:
        return "slipping"
    if max(weeks[0], baseline) >= REGULAR_DAYS:
        return "regular"
    return "intermittent" if len(days) >= 2 else "new"


def situation(facts: MessageFacts, *, allow_review: bool = True) -> str:
    """First match wins; the boundaries only switch tone, copy names no days.

    D37 adds `slipping` (a habit that is fading, caught before it is a
    comeback) and `habit` (an intermittent learner, instead of `comeback` or
    `daily`). A streak at risk keeps its copy; `review` (D36) keeps replacing
    the generic text on a channel that can open Practice.
    """
    gap = _gap(facts)
    if gap is not None and gap >= LONG_BREAK_AFTER_DAYS:
        return "long_break"
    if (gap == 1 or facts.frozen) and facts.streak >= 2:
        return "streak"
    kind = rhythm(facts)
    if kind == "slipping" and gap is not None and gap >= 1:
        return "slipping"
    if gap is not None and gap >= COMEBACK_AFTER_DAYS:
        return "habit" if kind == "intermittent" else "comeback"
    if allow_review and facts.due_words >= REVIEW_MIN_WORDS:
        return "review"
    return "habit" if kind == "intermittent" else "daily"


def choose(pool: str, *, user_id: int, local_day: date, last_sent: dict[str, date],
           without: frozenset[str] = frozenset()) -> str:
    """Never-sent first, then least recently sent; stable per account/day tie."""
    def rank(key):
        tie = hashlib.sha256(f"{user_id}:{local_day.isoformat()}:{key}".encode()).hexdigest()
        return last_sent.get(key, date.min), tie
    return min({f"{pool}.v{n}" for n in range(1, POOLS[pool] + 1)} - without, key=rank)


def library_text(key: str, lang: str, *, streak: int, words: int = 0) -> str | None:
    """Telegram-style `<b>title</b>\\nbody`; `{lesson}` stays for the caller.

    None when the catalog lacks the variant: callers keep the default text.
    """
    title = notification_message(f"smart.msg.{key}.title", lang, streak=streak, words=words).strip()
    body = notification_message(f"smart.msg.{key}.body", lang, streak=streak, words=words).strip()
    if not title or not body:
        logger.warning("Smart message variant unavailable; reason=smart_catalog_missing")
        return None
    return f"<b>{escape(title, quote=False)}</b>\n{escape(body, quote=False)}"


async def load_facts(session, user_id: int, *, now: datetime) -> MessageFacts:
    """The app's own streak (ALR-06 `visible_streak`), so a run that a freeze
    keeps alive is never called a break while the app and the widget show it."""
    from app.services.course_gamification_service import CourseGamificationService  # it imports this module

    row = (await session.execute(select(
        CourseMiniAppProfile.current_streak, CourseMiniAppProfile.last_activity_date,
        CourseMiniAppProfile.timezone_offset_minutes, CourseMiniAppProfile.streak_freezes,
    ).where(CourseMiniAppProfile.user_id == user_id))).one_or_none()
    if row is None:
        return MessageFacts()
    today = date.fromisoformat(local_day_key(row.timezone_offset_minutes, now=now))
    streak = max(0, CourseGamificationService.visible_streak(row, today))
    return MessageFacts(today, row.last_activity_date, streak,
                        await due_word_count(session, user_id, today=today),
                        await study_days(session, user_id, today=today),
                        frozen=bool(streak and coverable_gap(row, today)),
                        freezes=max(0, int(row.streak_freezes or 0)))


async def study_days(session, user_id: int, *, today: date) -> tuple[date, ...]:
    """Local days with positive learning XP in the last four weeks (D37), at
    most RHYTHM_DAYS rows. Rewards and challenges outcomes are not study."""
    rows = (await session.scalars(select(CourseXpEvent.activity_date).where(
        CourseXpEvent.user_id == user_id, CourseXpEvent.activity_type.in_(LEARNING_ACTIVITY_TYPES),
        CourseXpEvent.xp > 0, CourseXpEvent.activity_date > today - timedelta(days=RHYTHM_DAYS),
        CourseXpEvent.activity_date <= today,
    ).distinct().order_by(CourseXpEvent.activity_date).limit(RHYTHM_DAYS))).all()
    return tuple(rows)


async def due_word_count(session, user_id: int, *, today: date) -> int:
    """Distinct words due on the learner's local day, any skill (D36), capped."""
    due = (select(CourseWordMastery.zh).where(
        CourseWordMastery.user_id == user_id, CourseWordMastery.due_on <= today)
        .distinct().limit(REVIEW_COUNT_CAP).subquery())
    return int(await session.scalar(select(func.count()).select_from(due)) or 0)


async def last_sent_days(session, user_id: int, *, exclude_job_id: str) -> dict[str, date]:
    """Latest local day per variant this account was actually sent (bounded)."""
    started = select(ATTEMPT.c.id).where(
        ATTEMPT.c.job_id == JOB.c.id, ATTEMPT.c.started_at.is_not(None)).exists()
    rows = (await session.execute(select(JOB.c.content_key, func.max(JOB.c.local_day)).where(
        JOB.c.user_id == user_id, JOB.c.category == "study", JOB.c.content_key.is_not(None),
        JOB.c.id != exclude_job_id, started,
    ).group_by(JOB.c.content_key).limit(_MAX_KEYS))).all()
    return {key: day for key, day in rows if is_key(key)}


async def smart_study_content(session, user_id: int, job, lang: str, *, now: datetime,
                              allow_review: bool = True):
    """Resolve the day's text inside the caller's authorization transaction.

    Returns None when the Admin template is disabled. Custom Admin text wins
    and stores no key. Otherwise the job's variant is chosen once and kept.
    `allow_review=False` (an Android build that cannot open Practice) never
    chooses `review`, and renders a stored `review` key as the default text.
    """
    resolved = await NotificationTemplateService(session).resolve(KEY_SMART_STUDY, lang)
    if resolved is None:
        return None
    media = {"media_type": resolved.get("media_type") or "none", "media_path": resolved.get("media_path")}
    if resolved.get("custom"):
        return SmartStudyContent(resolved["text"], **media)
    facts = await load_facts(session, user_id, now=now)
    key = job.get("content_key")
    stored = is_key(key)
    if stored and opens_practice(key) and (not allow_review or facts.due_words < 1):
        # No review promise this device cannot open or that is no longer true.
        return SmartStudyContent(resolved["text"], **media)
    if not stored:
        key = choose(situation(facts, allow_review=allow_review), user_id=user_id, local_day=job["local_day"],
                     last_sent=await last_sent_days(session, user_id, exclude_job_id=job["id"]),
                     without=SAYS_YESTERDAY if facts.frozen else frozenset())
    text = library_text(key, lang, streak=facts.streak, words=facts.due_words)
    if text is None:
        return SmartStudyContent(resolved["text"], **media)
    if not stored:
        await session.execute(update(JOB).where(
            JOB.c.id == job["id"], JOB.c.user_id == user_id, JOB.c.content_key.is_(None),
        ).values(content_key=key))  # Callers hold the job row lock.
    return SmartStudyContent(text, **media, content_key=key, streak=facts.streak, due_words=facts.due_words,
                             freezes=facts.freezes)


async def resolve_for_feed(session, params: dict, lang: str) -> dict | None:
    """Same variant in another UZ/RU/TJ language for the inbox and PWA feed."""
    resolved = await NotificationTemplateService(session).resolve(KEY_SMART_STUDY, lang)
    return feed_variant(resolved, params, lang)


def feed_variant(resolved: dict | None, params: dict, lang: str) -> dict | None:
    """The row's variant from an already resolved template, so a feed page
    reads the template once, not once per Smart row (NXT-001 4.6)."""
    key = params.get("content_key")
    if resolved is None or resolved.get("custom") or not is_key(key):
        return resolved
    streak, words = params.get("streak"), params.get("words")
    text = library_text(key, lang, streak=streak if type(streak) is int else 0,
                        words=words if type(words) is int else 0)
    return resolved if text is None else resolved | {"text": text}
