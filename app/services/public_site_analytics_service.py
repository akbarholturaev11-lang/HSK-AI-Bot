from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import hmac
import re
import time

from sqlalchemy import case, func, select
from sqlalchemy.dialects.postgresql import insert

from app.db.models.public_site_traffic import (
    PUBLIC_SITE_TRAFFIC_SOURCES,
    PublicSiteTrafficDaily,
)


SOURCE_LABELS = {
    "instagram": "Instagram",
    "tiktok": "TikTok",
    "youtube": "YouTube",
    "other": "Бошқа манба",
}


def normalize_public_site_source(source: str | None) -> str | None:
    value = str(source or "").strip().lower()
    if not value:
        return None
    if value in {"instagram", "ig", "insta"}:
        return "instagram"
    if value in {"tiktok", "tik_tok"}:
        return "tiktok"
    if value in {"youtube", "you_tube", "yt"}:
        return "youtube"
    return "other"


# Explicit campaign labels, not proof of organic search, AI citations or
# unique visitors. Historical daily traffic buckets stay unchanged.
SIGNUP_DECLARED_SOURCES = frozenset({
    "google", "bing", "chatgpt", "perplexity", "gemini", "claude",
    "instagram", "tiktok", "youtube", "facebook", "threads", "telegram",
})
SIGNUP_SOURCE_CONTEXT_TTL = 1800


def allowed_signup_source(settings_obj, source):
    if (getattr(settings_obj, "PWA_SIGNUP_SOURCE_ENABLED", False)
            and isinstance(source, str) and source in SIGNUP_DECLARED_SOURCES):
        return source
    return None


def _source_context_mac(settings_obj, body):
    secret = str(getattr(settings_obj, "DESKTOP_AUTH_SIGNING_SECRET", "") or "").encode()
    if len(secret) < 32:
        return None
    return hmac.new(secret, ("pwa-signup-source-v1:" + body).encode(),
                    hashlib.sha256).hexdigest()


def issue_signup_source_context(settings_obj, source, *, now=None):
    """Server-only helper for the future consented website handoff.

    No account or visitor identifier, identity proof, reward or access grant.
    Do not expose a public issuer until the privacy/consent handoff is approved.
    """
    source = allowed_signup_source(settings_obj, source)
    if source is None:
        return None
    body = f"{source}.{int(time.time() if now is None else now)}"
    mac = _source_context_mac(settings_obj, body)
    return f"{body}.{mac}" if mac else None


def read_signup_source_context(settings_obj, token, *, consent=False, now=None):
    if consent is not True or not getattr(settings_obj, "PWA_SIGNUP_SOURCE_ENABLED", False):
        return None
    if not isinstance(token, str) or not re.fullmatch(r"[a-z]{2,20}\.[0-9]{1,12}\.[0-9a-f]{64}", token):
        return None
    source, issued, mac = token.split(".")
    if allowed_signup_source(settings_obj, source) is None:
        return None
    age = int(time.time() if now is None else now) - int(issued)
    if not 0 <= age <= SIGNUP_SOURCE_CONTEXT_TTL:
        return None
    expected = _source_context_mac(settings_obj, f"{source}.{issued}")
    return source if expected and hmac.compare_digest(expected, mac) else None


class PublicSiteAnalyticsService:
    def __init__(self, session):
        self.session = session

    async def record_source_visit(self, source: str, *, today: date | None = None) -> None:
        visit_day = today or datetime.now(timezone.utc).date()
        statement = insert(PublicSiteTrafficDaily).values(
            visit_day=visit_day,
            source=source,
            visits=1,
        )
        statement = statement.on_conflict_do_update(
            index_elements=[PublicSiteTrafficDaily.visit_day, PublicSiteTrafficDaily.source],
            set_={"visits": PublicSiteTrafficDaily.visits + 1},
        )
        await self.session.execute(statement)
        await self.session.commit()

    async def source_stats(self, *, today: date | None = None) -> list[dict]:
        current_day = today or datetime.now(timezone.utc).date()
        week_start = current_day - timedelta(days=6)
        month_start = current_day - timedelta(days=29)
        statement = (
            select(
                PublicSiteTrafficDaily.source,
                func.sum(
                    case(
                        (PublicSiteTrafficDaily.visit_day >= week_start, PublicSiteTrafficDaily.visits),
                        else_=0,
                    )
                ).label("visits_7_days"),
                func.sum(
                    case(
                        (PublicSiteTrafficDaily.visit_day >= month_start, PublicSiteTrafficDaily.visits),
                        else_=0,
                    )
                ).label("visits_30_days"),
                func.sum(PublicSiteTrafficDaily.visits).label("visits_all_time"),
            )
            .group_by(PublicSiteTrafficDaily.source)
        )
        rows = (await self.session.execute(statement)).all()
        totals = {
            row.source: {
                "visits_7_days": int(row.visits_7_days or 0),
                "visits_30_days": int(row.visits_30_days or 0),
                "visits_all_time": int(row.visits_all_time or 0),
            }
            for row in rows
        }
        return [
            {
                "source": source,
                "label": SOURCE_LABELS[source],
                **totals.get(source, {
                    "visits_7_days": 0,
                    "visits_30_days": 0,
                    "visits_all_time": 0,
                }),
            }
            for source in PUBLIC_SITE_TRAFFIC_SOURCES
        ]
