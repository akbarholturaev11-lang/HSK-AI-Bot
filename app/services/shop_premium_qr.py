"""Premium QR → HSK AI Pro offer: the parent's single atomic claim (§11.3).

HSK AI Shop prints one opaque random code per eligible unit and signs a P7
claim token for it (Shop S10.02a). HSK AI stays the sole Pro entitlement and
discount authority (S10.03a): after the learner is authenticated on a parent
surface, this service verifies the Shop token, applies the owner offer policy
and turns the code into exactly one personal ``DiscountCampaign`` for that
account, through the existing discount and checkout domain. No new coupon
engine, no entitlement grant, no trial shortening.

* The offer window starts at the server time of the successful claim; a
  rescan, another device or another account never extends or moves it.
* A scan alone never consumes a code: only an authenticated claim does.
* The code id never leaves the token: rows hold ``shopqr:`` + SHA-256.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db.models.bot_setting import BotSetting
from app.db.models.discount_campaign import DiscountCampaign
from app.repositories.bot_setting_repo import BotSettingRepository
from app.repositories.discount_campaign_repo import DiscountCampaignRepository
from app.services.entitlements.state import EntitlementState, resolve_state
from app.services.shop_p7 import PURPOSE_PREMIUM_QR, P7Error, p7_config, verify_shop_token

PREMIUM_QR_POLICY_KEY = "shop_premium_qr_policy"
CLAIM_LOCK_KEY = "shop_premium_qr_claims"
CLAIM_REF_PREFIX = "shopqr:"
LIMITS = {"discount_percent": (1, 90), "offer_hours": (1, 720), "max_claims": (1, 100_000)}
DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "discount_percent": 20,
    "offer_hours": 72,
    "free_enabled": True,
    "trial_enabled": True,
    "pro_enabled": False,
    "max_claims": 100,
}
# Learner-visible offer copy in all three learner languages.
OFFER_COPY = {
    "title": "HSK AI Shop QR",
    "title_uz": "QR sovg‘a chegirmasi",
    "title_ru": "Подарочная скидка по QR",
    "title_tj": "Тахфифи тӯҳфавӣ бо QR",
    "reason": "HSK AI Shop QR",
    "reason_uz": "HSK AI Shop mahsulotidagi QR kod uchun",
    "reason_ru": "За QR-код на товаре HSK AI Shop",
    "reason_tj": "Барои рамзи QR дар маҳсулоти HSK AI Shop",
}


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


@dataclass(frozen=True)
class PremiumQrPolicy:
    enabled: bool = False
    discount_percent: int = 20
    offer_hours: int = 72
    free_enabled: bool = True
    trial_enabled: bool = True
    pro_enabled: bool = False
    max_claims: int = 100
    saved_at: str | None = None

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any], *, saved_at: str | None = None) -> "PremiumQrPolicy":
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
        return cls(**values, saved_at=saved_at if isinstance(saved_at, str) else None)

    @classmethod
    def from_raw(cls, raw: str | None) -> "PremiumQrPolicy":
        try:
            data = json.loads(raw) if raw else None
            return cls.from_payload(data, saved_at=data.get("saved_at")) if isinstance(data, dict) else cls()
        except (TypeError, ValueError):
            return cls()

    def storage_payload(self) -> dict[str, Any]:
        return {key: getattr(self, key) for key in DEFAULTS} | {"saved_at": self.saved_at}

    def allows(self, state: str) -> bool:
        if state in (EntitlementState.FREE, EntitlementState.EXPIRED):
            return self.free_enabled
        if state == EntitlementState.TRIAL_ACTIVE:
            return self.trial_enabled
        if state in (EntitlementState.PRO_ACTIVE, EntitlementState.TEMP_ACCESS):
            return self.pro_enabled
        return False


def claim_ref(code_id: str) -> str:
    return CLAIM_REF_PREFIX + hashlib.sha256(code_id.encode("utf-8")).hexdigest()


def _offer(row: DiscountCampaign) -> dict:
    return {"percent": int(row.percent), "ends_at": _utc(row.ends_at).isoformat()}


async def load_policy(session) -> PremiumQrPolicy:
    raw = await session.scalar(select(BotSetting.value).where(BotSetting.key == PREMIUM_QR_POLICY_KEY))
    return PremiumQrPolicy.from_raw(raw)


async def claim_premium_qr(session, user, token: Any, settings_obj: Any, *, now: datetime | None = None) -> dict:
    """Claim one Shop Premium QR code for ``user`` inside the caller's transaction.

    Returns ``{"status": "claimed" | "already_claimed", "offer": {...}}`` or
    raises ``P7Error`` with a stable code; nothing is written on refusal.
    """
    now = _utc(now or datetime.now(timezone.utc))
    config = p7_config(settings_obj)
    if config is None:
        raise P7Error("shop_unavailable", 503)
    claims = verify_shop_token(token, config, purpose=PURPOSE_PREMIUM_QR, now=now)
    policy = await load_policy(session)
    if not policy.enabled:
        raise P7Error("offer_unavailable", 409)
    if not policy.allows(resolve_state(user, now=now)):
        raise P7Error("offer_ineligible", 403)
    ref = claim_ref(claims["jti"])
    repo = BotSettingRepository(session)
    # One writer at a time: the budget count, the no-stacking check and the
    # insert observe the same committed set (unique index is the backstop).
    await repo.lock_key(CLAIM_LOCK_KEY)
    existing = await session.scalar(select(DiscountCampaign).where(DiscountCampaign.external_claim_ref == ref))
    if existing is not None:
        if existing.target_user_id == user.id:
            return {"status": "already_claimed", "offer": _offer(existing)}
        raise P7Error("code_used", 409)
    active = await session.scalar(select(func.count()).select_from(DiscountCampaign).where(
        DiscountCampaign.target_user_id == user.id,
        DiscountCampaign.external_claim_ref.like(CLAIM_REF_PREFIX + "%"),
        DiscountCampaign.is_active.is_(True),
        DiscountCampaign.ends_at > now,
    ))
    if active:
        raise P7Error("offer_already_active", 409)
    used = await session.scalar(select(func.count()).select_from(DiscountCampaign).where(
        DiscountCampaign.external_claim_ref.like(CLAIM_REF_PREFIX + "%")))
    if used >= policy.max_claims:
        raise P7Error("offer_budget_exhausted", 409)
    try:
        async with session.begin_nested():
            row = await DiscountCampaignRepository(session).create(
                **OFFER_COPY, percent=policy.discount_percent, starts_at=now,
                ends_at=now + timedelta(hours=policy.offer_hours), target_user_id=user.id,
                quota_total=1, notify_enabled=False,
            )
            row.external_claim_ref = ref
            await session.flush()
    except IntegrityError:
        raise P7Error("code_used", 409) from None
    return {"status": "claimed", "offer": _offer(row)}
