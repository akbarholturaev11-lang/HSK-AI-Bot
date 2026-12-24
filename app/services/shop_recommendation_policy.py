"""Parent-owned HSK AI Shop learner recommendation policy (NXT-018, Shop S12.04a).

The parent is the learning-informed ranking authority; the Shop owns products,
prices and availability. This module only stores the owner policy in the
existing ``bot_settings`` table and decides SHOW/NO_SHOW from data the caller
already holds: a versioned verified catalog snapshot, the learner's server-side
IP country and the parent's own recently shown history. It never calls the
Shop, never reads raw learning history and never grants anything.

The master switch is OFF by default. Every missing, unknown, stale or
ambiguous input resolves to NO_SHOW so the lesson always continues untouched.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from urllib.parse import urlsplit

SHOP_RECOMMENDATION_POLICY_KEY = "shop_recommendation_policy"
# Owner decision 2026-12-05: TJ only until the owner extends it. Language,
# currency or timezone never substitute for the server-side IP country.
ALLOWED_COUNTRIES: tuple[str, ...] = ("TJ",)
SOURCES: tuple[str, ...] = ("laklak", "china_preorder")
# Old pilot assumptions (48 h / 3 d / 7 d) stay adjustable, not mandatory.
LIMITS = {
    "new_account_hours": (0, 720),
    "account_interval_days": (1, 30),
    "product_repeat_days": (1, 90),
    "snapshot_max_age_hours": (1, 168),
}
DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "laklak_enabled": True,
    "china_preorder_enabled": False,
    "new_account_hours": 48,
    "account_interval_days": 3,
    "product_repeat_days": 7,
    "snapshot_max_age_hours": 24,
}


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


@dataclass(frozen=True)
class ShopRecommendationPolicy:
    enabled: bool = False
    laklak_enabled: bool = True
    china_preorder_enabled: bool = False
    new_account_hours: int = 48
    account_interval_days: int = 3
    product_repeat_days: int = 7
    snapshot_max_age_hours: int = 24
    saved_at: str | None = None

    @classmethod
    def from_raw(cls, raw: str | None) -> "ShopRecommendationPolicy":
        """Read the stored policy; anything malformed falls back to OFF."""
        if not raw:
            return cls()
        try:
            data = json.loads(raw)
        except (TypeError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        try:
            return cls.from_payload(data, saved_at=data.get("saved_at"))
        except ValueError:
            return cls()

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any], *, saved_at: str | None = None) -> "ShopRecommendationPolicy":
        values: dict[str, Any] = {}
        for key, default in DEFAULTS.items():
            value = payload.get(key, default)
            if isinstance(default, bool):
                if type(value) is not bool:
                    raise ValueError(key)
            else:
                low, high = LIMITS[key]
                if type(value) is not int or not low <= value <= high:
                    raise ValueError(key)
            values[key] = value
        if saved_at is not None and not isinstance(saved_at, str):
            saved_at = None
        return cls(**values, saved_at=saved_at)

    def source_enabled(self, source: str) -> bool:
        return (source == "laklak" and self.laklak_enabled
                or source == "china_preorder" and self.china_preorder_enabled)

    def storage_payload(self) -> dict[str, Any]:
        return {key: getattr(self, key) for key in DEFAULTS} | {"saved_at": self.saved_at}

    def public_payload(self) -> dict[str, Any]:
        return self.storage_payload() | {"allowed_countries": list(ALLOWED_COUNTRIES)}


@dataclass(frozen=True)
class SnapshotVideo:
    url: str
    duration_seconds: int
    languages: tuple[str, ...]


@dataclass(frozen=True)
class SnapshotOffer:
    product_ref: str
    source: Literal["laklak", "china_preorder"]
    available: bool
    url: str
    tags: tuple[str, ...] = ()
    video: SnapshotVideo | None = None


@dataclass(frozen=True)
class CatalogSnapshot:
    """A versioned verified catalog snapshot published by the Shop."""

    revision: str
    generated_at: datetime
    offers: tuple[SnapshotOffer, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class RecommendationDecision:
    show: bool
    reason: str
    offer: SnapshotOffer | None = None


def _no_show(reason: str) -> RecommendationDecision:
    return RecommendationDecision(show=False, reason=reason)


def _valid_destination(url: str) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme == "https" and bool(parts.hostname) and not parts.username and not parts.password


def snapshot_fresh(policy: ShopRecommendationPolicy, snapshot: CatalogSnapshot | None, *, now: datetime) -> bool:
    if snapshot is None:
        return False
    generated_at, now = _utc(snapshot.generated_at), _utc(now)
    return generated_at <= now and now - generated_at <= timedelta(hours=policy.snapshot_max_age_hours)


def offer_eligible(policy: ShopRecommendationPolicy, offer: SnapshotOffer) -> bool:
    return (offer.source in SOURCES and policy.source_enabled(offer.source)
            and offer.available is True and _valid_destination(offer.url))


def decide(
    policy: ShopRecommendationPolicy,
    *,
    now: datetime,
    country: str | None,
    snapshot: CatalogSnapshot | None,
    candidate_refs: Sequence[str],
    account_created_at: datetime | None,
    last_account_shown_at: datetime | None,
    product_last_shown: Mapping[str, datetime],
) -> RecommendationDecision:
    """Return SHOW for the first eligible ranked candidate, otherwise NO_SHOW.

    ``candidate_refs`` is the parent's own ranking for a concrete observed
    learning difficulty; an empty list (weak, unknown or resolved evidence)
    is NO_SHOW. ``product_last_shown`` and ``last_account_shown_at`` must be
    the canonical account's cross-device history, not a single device's.
    """
    now = _utc(now)
    if not policy.enabled:
        return _no_show("policy_off")
    if not isinstance(country, str) or country.upper() not in ALLOWED_COUNTRIES:
        return _no_show("region")
    if not candidate_refs:
        return _no_show("no_evidence")
    if snapshot is None:
        return _no_show("snapshot_missing")
    if not snapshot_fresh(policy, snapshot, now=now):
        return _no_show("snapshot_stale")
    if account_created_at is None or now - _utc(account_created_at) < timedelta(hours=policy.new_account_hours):
        return _no_show("new_account")
    if (last_account_shown_at is not None
            and now - _utc(last_account_shown_at) < timedelta(days=policy.account_interval_days)):
        return _no_show("account_interval")
    offers: dict[str, list[SnapshotOffer]] = {}
    for offer in snapshot.offers:
        offers.setdefault(offer.product_ref, []).append(offer)
    repeated = False
    for ref in candidate_refs:
        shown = product_last_shown.get(ref)
        if shown is not None and now - _utc(shown) < timedelta(days=policy.product_repeat_days):
            repeated = True
            continue
        for offer in offers.get(ref, ()):
            if offer_eligible(policy, offer):
                return RecommendationDecision(show=True, reason="eligible", offer=offer)
    return _no_show("product_repeat" if repeated else "no_offer")
