"""The age rule (owner, 2026-12-22): 13, or the country's age of digital consent.

A younger learner can become a friend only through an exact code or an invite
link. In the rating and in challenges others see an ordinary first name that is
not theirs, and no Telegram username, so nobody can open a chat with them.

The age comes from the birth date a Telegram profile shows the bot, the country
from the time zone of the learner's device; see `course_friends_service`. Where
Telegram says nothing, the learner is asked for the birth year once, and only when
it is needed: to add somebody from the rating or to see who asked them from there
(owner, same day). `users.child_until` keeps only when the protection ends,
`GROWN_UP` for an age that needs none, and NULL while the age is unknown.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import date, datetime, timezone

from app.config import settings

DEFAULT_CONSENT_AGE = 13
# Device time zones of countries with a higher age: GDPR Article 8 and national
# laws, collected on 2026-12-22 from secondary sources
# (openspec/changes/course-friends/design.md). Where they disagree the higher
# age is used. Every other zone, and an unknown one, uses the default.
CONSENT_AGE = {
    **dict.fromkeys((
        "Africa/Ceuta", "Asia/Famagusta", "Asia/Nicosia", "Asia/Seoul", "Asia/Shanghai", "Asia/Urumqi",
        "Atlantic/Canary", "Europe/Madrid", "Europe/Nicosia", "Europe/Rome", "Europe/Sofia", "Europe/Vienna",
        "Europe/Vilnius"), 14),
    **dict.fromkeys(("Europe/Athens", "Europe/Copenhagen", "Europe/Ljubljana", "Europe/Paris", "Europe/Prague"), 15),
    **dict.fromkeys((
        "Europe/Amsterdam", "Europe/Berlin", "Europe/Bratislava", "Europe/Bucharest", "Europe/Budapest",
        "Europe/Busingen", "Europe/Dublin", "Europe/Luxembourg", "Europe/Oslo", "Europe/Vaduz", "Europe/Warsaw",
        "Europe/Zagreb"), 16),
}

# "The age is known and needs no protection". A fixed day, so it tells nothing
# about the birth date of a grown-up learner.
GROWN_UP = date(1970, 1, 1)

# Ordinary names on purpose: a special one would point at a child.
ALIASES = (
    "Aziz", "Malika", "Timur", "Dilnoza", "Rustam", "Nigora", "Jasur", "Kamola",
    "Farrux", "Zarina", "Bekzod", "Madina", "Sardor", "Nilufar", "Daler", "Shahnoza",
    "Umed", "Parvina", "Alisher", "Gulnora", "Firdavs", "Sevara", "Olim", "Mehrona",
    "Karim", "Lola", "Anvar", "Sitora", "Behruz", "Umida", "Islom", "Feruza",
)


def protected_until(year: int, zone: str | None, today: date, *, month: int = 12) -> date:
    """The first day without protection: the month after the birthday, so the birth date itself is not kept.

    With a year alone the birthday counts as December, so nobody is let out early.
    """
    years, month = divmod(month, 12)
    end = date(year + CONSENT_AGE.get(zone, DEFAULT_CONSENT_AGE) + years, month + 1, 1)
    return end if end > today else GROWN_UP


def is_child(child_until: date | None, now: datetime | None = None) -> bool:
    return child_until is not None and child_until > (now or datetime.now(timezone.utc)).date()


def alias(user_id: int) -> str:
    """The same name every time, and no way back to the account."""
    secret = str(getattr(settings, "DESKTOP_AUTH_SIGNING_SECRET", "") or getattr(settings, "BOT_TOKEN", "") or "")
    digest = hmac.new(secret.encode(), f"public-name:{int(user_id)}".encode(), hashlib.sha256).digest()
    return ALIASES[digest[0] % len(ALIASES)]


def public_identity(user_id: int, name: str, username: str | None, child_until: date | None) -> tuple[str, str]:
    """What learners who are not this person's friends see: a name and a Telegram username."""
    if is_child(child_until):
        return alias(user_id), ""
    return name, str(username or "").strip().lstrip("@")[:32]
