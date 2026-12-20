"""Achievement → LakLak coupon eligibility: parent milestone proofs (§11.4).

Shop S10.04a: HSK AI verifies configured Streak, XP and HSK level completion
milestones on the server; HSK AI Shop receives only an authenticated
milestone proof and the scoped account reference, and owns the LakLak code
pool, coupon benefit and redemption truth. The parent stores nothing new:

* eligibility is read from existing server-owned facts (the course profile's
  longest/current streak and XP total, per-level completed lesson counts);
* each proof's ``jti`` is a deterministic hash of the scoped account and the
  milestone, so every device and retry yields the same identity and the Shop
  grants at most once per account and milestone;
* the account reference is the same client-scoped subject as the P3 Shop
  customer issuer, never a raw users.id;
* rewards are TJ-only by server-side IP country, and OFF by default.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping

from sqlalchemy import func, select

from app.db.models.bot_setting import BotSetting
from app.db.models.course_lessons import CourseLesson
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.services.course_levels import content_level, level_spec
from app.services.shop_p7 import PURPOSE_MILESTONE, P7Error, p7_config, sign_parent_proof
from app.services.shop_recommendation_policy import ALLOWED_COUNTRIES

MILESTONE_POLICY_KEY = "shop_milestone_policy"
STREAK_CHOICES = (3, 7, 14, 30, 60, 100, 180, 365)
XP_CHOICES = (500, 1000, 2500, 5000, 10000, 25000)
PROOF_TTL_SECONDS = 600


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _choices(value: Any, allowed: tuple[int, ...], key: str) -> tuple[int, ...]:
    if not isinstance(value, (list, tuple)) or len(value) > len(allowed):
        raise ValueError(key)
    if any(type(item) is not int or item not in allowed for item in value) or len(set(value)) != len(value):
        raise ValueError(key)
    return tuple(sorted(value))


@dataclass(frozen=True)
class MilestonePolicy:
    enabled: bool = False
    streak_days: tuple[int, ...] = (7, 30, 100)
    xp_totals: tuple[int, ...] = field(default_factory=tuple)
    level_completion: bool = True
    saved_at: str | None = None

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any], *, saved_at: str | None = None) -> "MilestonePolicy":
        enabled = payload.get("enabled", False)
        levels = payload.get("level_completion", True)
        if type(enabled) is not bool or type(levels) is not bool:
            raise ValueError("flags")
        return cls(enabled=enabled,
                   streak_days=_choices(payload.get("streak_days", [7, 30, 100]), STREAK_CHOICES, "streak_days"),
                   xp_totals=_choices(payload.get("xp_totals", []), XP_CHOICES, "xp_totals"),
                   level_completion=levels, saved_at=saved_at if isinstance(saved_at, str) else None)

    @classmethod
    def from_raw(cls, raw: str | None) -> "MilestonePolicy":
        try:
            data = json.loads(raw) if raw else None
            return cls.from_payload(data, saved_at=data.get("saved_at")) if isinstance(data, dict) else cls()
        except (TypeError, ValueError):
            return cls()

    def storage_payload(self) -> dict[str, Any]:
        return {"enabled": self.enabled, "streak_days": list(self.streak_days),
                "xp_totals": list(self.xp_totals), "level_completion": self.level_completion,
                "saved_at": self.saved_at}


async def load_policy(session) -> MilestonePolicy:
    raw = await session.scalar(select(BotSetting.value).where(BotSetting.key == MILESTONE_POLICY_KEY))
    return MilestonePolicy.from_raw(raw)


async def completed_levels(session, user_id: int) -> list[str]:
    """Content levels whose every active lesson is completed, from server rows."""
    rows = (await session.execute(select(CourseProgress.level, CourseProgress.completed_lessons_count)
                                  .where(CourseProgress.user_id == user_id))).all()
    done: set[str] = set()
    for level, completed in rows:
        spec = level_spec(level)
        if spec is None or not completed:
            continue
        key = content_level(level)
        total = await session.scalar(select(func.count()).select_from(CourseLesson).where(
            CourseLesson.level == key, CourseLesson.is_active.is_(True)))
        if total and int(completed) >= int(total):
            done.add(key)
    return sorted(done)


async def achieved_milestones(session, user_id: int, policy: MilestonePolicy) -> list[str]:
    profile = await session.scalar(select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == user_id))
    streak = max(int(getattr(profile, "longest_streak", 0) or 0), int(getattr(profile, "current_streak", 0) or 0))
    xp = int(getattr(profile, "xp_total", 0) or 0)
    reached = [f"streak:{days}" for days in policy.streak_days if streak >= days]
    reached += [f"xp:{total}" for total in policy.xp_totals if xp >= total]
    if policy.level_completion:
        reached += [f"level:{level}" for level in await completed_levels(session, user_id)]
    return reached


async def shop_subject(session, user_id: int, settings_obj: Any) -> str:
    """The same client-scoped subject the P3 Shop customer issuer uses."""
    from app.services.shared_principal_service import PrincipalError, SharedPrincipalService
    from app.services.shop_customer_auth_service import ShopCustomerIssuer

    issuer = ShopCustomerIssuer(session, settings_obj)
    if not issuer.client_id:
        raise P7Error("shop_unavailable", 503)
    try:
        principal = await SharedPrincipalService(session, settings_obj).for_learner(user_id)
    except PrincipalError:
        raise P7Error("account_unavailable", 403) from None
    from app.services.desktop_auth_service import DesktopAuthError
    try:
        return issuer.digest("sub:" + issuer.client_id, principal.id)
    except DesktopAuthError:
        raise P7Error("shop_unavailable", 503) from None


def proof_id(subject: str, milestone: str) -> str:
    return hashlib.sha256(f"p7-milestone|{subject}|{milestone}".encode("utf-8")).hexdigest()


async def milestone_proofs(session, user, settings_obj: Any, *, country: str | None,
                           now: datetime | None = None) -> dict:
    """Signed proofs for every configured milestone the learner has reached."""
    now = _utc(now or datetime.now(timezone.utc))
    config = p7_config(settings_obj)
    if config is None:
        raise P7Error("shop_unavailable", 503)
    policy = await load_policy(session)
    if not policy.enabled:
        return {"status": "off", "milestones": []}
    if country not in ALLOWED_COUNTRIES:
        return {"status": "region", "milestones": []}
    reached = await achieved_milestones(session, user.id, policy)
    if not reached:
        return {"status": "none", "milestones": []}
    subject = await shop_subject(session, user.id, settings_obj)
    issued = int(now.timestamp())
    return {"status": "ok", "milestones": [
        {"milestone": milestone, "proof": sign_parent_proof(config, {
            "purpose": PURPOSE_MILESTONE, "sub": subject, "milestone": milestone,
            "jti": proof_id(subject, milestone), "iat": issued, "exp": issued + PROOF_TTL_SECONDS})}
        for milestone in reached]}
