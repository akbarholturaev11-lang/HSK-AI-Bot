"""Versioned verified catalog snapshot pushed by HSK AI Shop (§11.2/§11.6).

Shop S12.04d / S14.03a: the parent never calls the Shop per lesson. The Shop
publishes a bounded, signed snapshot of its eligible offers; the parent keeps
only the latest verified revision (the one Shop datum the plan allows the
parent to store) and the recommendation policy reads it with its own
freshness limit, so a stale or missing snapshot is NO_SHOW.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator
from sqlalchemy import select

from app.db.models.bot_setting import BotSetting
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.shop_p7 import PURPOSE_CATALOG_SNAPSHOT, P7Error, p7_config, verify_shop_token
from app.services.shop_recommendation_policy import CatalogSnapshot, SnapshotOffer, SnapshotVideo, _valid_destination

SNAPSHOT_KEY = "shop_catalog_snapshot"
SNAPSHOT_MAX_CHARS = 262_144
MAX_OFFERS = 500
VIDEO_SECONDS = (5, 120)  # as CourseAdService.normalize_duration
# Learning needs the parent can match against its own evidence (S12.04a).
LEARNING_TAGS = ("vocabulary", "characters", "writing", "grammar", "pronunciation", "listening",
                 "hsk1", "hsk2", "hsk3", "hsk4", "hsk5", "hsk6")
Ref = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
Title = Annotated[str, StringConstraints(min_length=1, max_length=120)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class OfferTitles(_Strict):
    uz: Title | None = None  # the Shop writes its goods in Tajik and Russian
    ru: Title
    tj: Title


class OfferVideo(_Strict):
    """The product's own video. The file stays on the Shop's address; the parent stores no copy."""

    url: Annotated[str, StringConstraints(max_length=500)]
    duration_seconds: Annotated[int, Field(ge=VIDEO_SECONDS[0], le=VIDEO_SECONDS[1])]
    # Learners of which interface languages may see it; speech in one language is not for all.
    languages: Annotated[list[Literal["uz", "ru", "tj"]], Field(min_length=1, max_length=3)]


class Offer(_Strict):
    ref: Ref
    source: Literal["laklak", "china_preorder"]
    available: bool
    url: Annotated[str, StringConstraints(max_length=500)]
    tags: Annotated[list[Literal[LEARNING_TAGS]], Field(max_length=8)]
    titles: OfferTitles
    video: OfferVideo | None = None

    @field_validator("url")
    @classmethod
    def _https(cls, value):
        if not _valid_destination(value):
            raise ValueError("https destination required")
        return value


class SnapshotClaims(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, frozen=True)
    revision: Ref
    generated_at: int
    offers: Annotated[list[Offer], Field(max_length=MAX_OFFERS)]


def origin_of(url: str) -> str | None:
    """``https://host`` of a clean https address, else None."""
    return f"https://{urlsplit(url).netloc}" if _valid_destination(url) else None


def _video(item: dict) -> SnapshotVideo | None:
    video = item.get("video")
    return SnapshotVideo(video["url"], video["duration_seconds"], tuple(video["languages"])) if video else None


def _iso(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


async def accept_snapshot(session, token: Any, settings_obj: Any, *, now: datetime | None = None) -> dict:
    """Verify and store a Shop snapshot if it is newer than the stored one."""
    now = now or datetime.now(timezone.utc)
    config = p7_config(settings_obj)
    if config is None:
        raise P7Error("shop_unavailable", 503)
    if not isinstance(token, str) or len(token) > SNAPSHOT_MAX_CHARS:
        raise P7Error("p7_token_invalid", 400)
    claims = verify_shop_token(token, config, purpose=PURPOSE_CATALOG_SNAPSHOT, now=now, max_chars=SNAPSHOT_MAX_CHARS)
    try:
        snapshot = SnapshotClaims.model_validate(claims)
    except ValidationError:
        raise P7Error("snapshot_invalid", 422) from None
    if snapshot.generated_at > now.timestamp() + 60 or len({offer.ref + offer.source for offer in snapshot.offers}) != len(snapshot.offers):
        raise P7Error("snapshot_invalid", 422)
    if any(offer.video and origin_of(offer.video.url) != config.shop_origin for offer in snapshot.offers):
        raise P7Error("snapshot_invalid", 422)
    repo = BotSettingRepository(session)
    await repo.lock_key(SNAPSHOT_KEY)
    stored = _stored(await session.scalar(select(BotSetting.value).where(BotSetting.key == SNAPSHOT_KEY)))
    if stored is not None:
        if stored["revision"] == snapshot.revision and stored["generated_at"] == snapshot.generated_at:
            return {"status": "unchanged", "revision": snapshot.revision}
        if snapshot.generated_at <= stored["generated_at"]:
            raise P7Error("snapshot_stale", 409)
    payload = {"revision": snapshot.revision, "generated_at": snapshot.generated_at,
               "received_at": now.isoformat(), "offers": [offer.model_dump() for offer in snapshot.offers]}
    await repo.set(SNAPSHOT_KEY, json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return {"status": "stored", "revision": snapshot.revision, "offers": len(snapshot.offers)}


def _stored(raw: str | None) -> dict | None:
    try:
        data = json.loads(raw) if raw else None
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict) or type(data.get("generated_at")) is not int or not isinstance(data.get("revision"), str):
        return None
    return data


async def load_snapshot(session) -> CatalogSnapshot | None:
    """The latest verified snapshot for the policy's freshness check, or None."""
    data = _stored(await session.scalar(select(BotSetting.value).where(BotSetting.key == SNAPSHOT_KEY)))
    if data is None:
        return None
    try:
        offers = tuple(SnapshotOffer(product_ref=item["ref"], source=item["source"], available=item["available"] is True,
                                     url=item["url"], tags=tuple(item.get("tags") or ()), video=_video(item))
                       for item in data.get("offers", []))
    except (KeyError, TypeError):
        return None
    return CatalogSnapshot(revision=data["revision"], generated_at=datetime.fromtimestamp(data["generated_at"], timezone.utc),
                           offers=offers)
