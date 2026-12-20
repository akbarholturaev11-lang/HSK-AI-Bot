from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from app.db.models.discount_campaign import DiscountCampaign
from app.repositories.bot_feedback_repo import BotFeedbackRepository
from app.repositories.discount_campaign_repo import DiscountCampaignRepository
from app.repositories.referral_repo import ReferralRepository
from app.services.account_identity import account_user_id, actual_telegram_id


REFERRAL_DISCOUNT_REQUIRED = 3
# §6.3 checkout/notice client vocabulary: Telegram = Mini App + Bot chat,
# Android = Direct checkout (Play never opens external checkout).
DISCOUNT_CLIENTS = ("telegram", "pwa", "android")


def client_scope(value) -> frozenset | None:
    """NULL keeps every client; a stored subset never includes Desktop or new clients."""
    if value is None:
        return None
    return frozenset(item for item in str(value).split(",") if item in DISCOUNT_CLIENTS)


def client_scope_text(values) -> str | None:
    if values is None:
        return None
    return ",".join(item for item in DISCOUNT_CLIENTS if item in set(values))


def checkout_client_for_source(source) -> str | None:
    """Map an existing checkout/invoice source to the scope vocabulary."""
    return {"miniapp": "telegram", "bot": "telegram", "telegram": "telegram",
            "pwa": "pwa", "android": "android", "android_subscription": "android"}.get(str(source or ""))


@dataclass
class DiscountChoice:
    source: str = "none"
    percent: int = 0
    campaign_id: Optional[int] = None
    title: Optional[str] = None
    title_tj: Optional[str] = None
    title_ru: Optional[str] = None
    title_uz: Optional[str] = None
    reason: Optional[str] = None
    reason_tj: Optional[str] = None
    reason_ru: Optional[str] = None
    reason_uz: Optional[str] = None
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    plan_type: Optional[str] = None
    payment_method: Optional[str] = None
    quota_total: Optional[int] = None
    repeat_interval_days: Optional[int] = None
    details: Optional[str] = None


class DiscountService:
    def __init__(self, session):
        self.session = session
        self.repo = DiscountCampaignRepository(session)
        self.feedback_repo = BotFeedbackRepository(session)
        self.referral_repo = ReferralRepository(session)

    async def sync_referral_discount_progress(self, user) -> tuple[int, bool]:
        if not user:
            return 0, False

        changed = False
        if getattr(user, "discount_used", False):
            if getattr(user, "discount_eligible", False):
                user.discount_eligible = False
                changed = True
            if changed:
                await self.session.flush()
            return int(getattr(user, "discount_referral_count", 0) or 0), False

        started_at = getattr(user, "discount_offer_started_at", None)
        if not started_at:
            if int(getattr(user, "discount_referral_count", 0) or 0) != 0:
                user.discount_referral_count = 0
                changed = True
            if getattr(user, "discount_eligible", False):
                user.discount_eligible = False
                changed = True
            if changed:
                await self.session.flush()
            return 0, False

        count = await self.referral_repo.count_discount_qualified_since(
            referrer_telegram_id=user,
            started_at=started_at,
        )
        eligible = count >= REFERRAL_DISCOUNT_REQUIRED
        if int(getattr(user, "discount_referral_count", 0) or 0) != count:
            user.discount_referral_count = count
            changed = True
        if bool(getattr(user, "discount_eligible", False)) != eligible:
            user.discount_eligible = eligible
            changed = True
        if changed:
            await self.session.flush()
        return count, eligible

    async def get_best_discount(
        self,
        *,
        user,
        plan_type: str,
        payment_method: Optional[str],
        include_admin_campaigns: bool = False,
        client: Optional[str] = None,
    ) -> DiscountChoice:
        choices: list[DiscountChoice] = []

        _, referral_discount_available = await self.sync_referral_discount_progress(user)
        if referral_discount_available:
            choices.append(
                DiscountChoice(
                    source="referral",
                    percent=20,
                    title="Referral 3/3",
                    details="3 ta do'st taklif qilgani uchun referral chegirma.",
                )
            )

        if include_admin_campaigns:
            now = datetime.now(timezone.utc)
            for campaign in await self.repo.list_current(now):
                if not self._matches_campaign(campaign, user, plan_type, payment_method, client):
                    continue
                choice = await self._campaign_choice(campaign, user, now)
                if choice:
                    choices.append(choice)

        if not choices:
            return DiscountChoice()

        return max(
            choices,
            key=lambda item: (item.percent, 1 if item.source == "admin_campaign" else 0),
        )

    async def get_best_admin_discount(
        self,
        *,
        user,
        plan_type: str,
        payment_method: Optional[str],
        client: Optional[str] = None,
    ) -> DiscountChoice:
        choices: list[DiscountChoice] = []
        now = datetime.now(timezone.utc)

        for campaign in await self.repo.list_current(now):
            if not self._matches_campaign(campaign, user, plan_type, payment_method, client):
                continue
            choice = await self._campaign_choice(campaign, user, now)
            if choice:
                choices.append(choice)

        if not choices:
            return DiscountChoice()

        return max(choices, key=lambda item: item.percent)

    async def get_campaign_discount(
        self,
        *,
        campaign_id: int,
        user,
        plan_type: str,
        payment_method: Optional[str],
        client: Optional[str] = None,
    ) -> DiscountChoice:
        campaign = await self.repo.get_by_id(campaign_id)
        now = datetime.now(timezone.utc)

        if not campaign or not campaign.is_active:
            return DiscountChoice()
        # Direct campaign buttons are sent by admin; once a user has that
        # button, checkout must work even before the configured starts_at.
        if campaign.ends_at <= now:
            return DiscountChoice()
        if not self._matches_campaign(campaign, user, plan_type, payment_method, client):
            return DiscountChoice()

        choice = await self._campaign_choice(campaign, user, now)
        return choice or DiscountChoice()

    async def get_feedback_price_discount(
        self,
        *,
        user,
        feedback_id: Optional[int] = None,
    ) -> DiscountChoice:
        if not user or actual_telegram_id(user) is None:
            return DiscountChoice()
        if feedback_id is not None:
            feedback = await self.feedback_repo.get_available_price_offer(
                feedback_id=feedback_id,
                telegram_id=user.telegram_id,
            )
        else:
            feedback = await self.feedback_repo.get_latest_available_price_offer(user.telegram_id)

        if not feedback:
            return DiscountChoice()

        reason = (
            "user bot limitlari kam deb belgilagan."
            if feedback.disliked_code == "limits"
            else "user obuna narxini qimmat deb belgilagan."
        )
        return DiscountChoice(
            source="feedback_price_offer",
            percent=20,
            title="Feedback 20%",
            details=f"Bot feedback #{feedback.id}: {reason}",
        )

    def _matches_campaign(
        self,
        campaign: DiscountCampaign,
        user,
        plan_type: str,
        payment_method: Optional[str],
        client: Optional[str] = None,
    ) -> bool:
        scope = client_scope(getattr(campaign, "checkout_clients", None))
        if scope is not None and client not in scope:
            # A scoped price is shown and accepted only on its clients; an
            # unknown caller (Desktop, legacy path) never gets it.
            return False
        target_user_id = getattr(campaign, "target_user_id", None)
        if target_user_id is not None:
            if target_user_id != account_user_id(user):
                return False
        elif campaign.target_telegram_id is not None:
            if campaign.target_telegram_id != actual_telegram_id(user):
                return False

        checks = [
            (campaign.audience_status, getattr(user, "status", None)),
            (campaign.audience_language, getattr(user, "language", None)),
            (campaign.audience_level, getattr(user, "level", None)),
            (campaign.payment_method, payment_method),
            (campaign.plan_type, plan_type),
        ]
        return all(expected is None or expected == actual for expected, actual in checks)

    async def _campaign_choice(
        self,
        campaign: DiscountCampaign,
        user,
        now: datetime,
    ) -> Optional[DiscountChoice]:
        last_usage = await self.repo.get_user_last_usage(campaign.id, user)
        if campaign.repeat_interval_days:
            if last_usage and last_usage.submitted_at:
                next_allowed = last_usage.submitted_at.timestamp() + campaign.repeat_interval_days * 86400
                if now.timestamp() < next_allowed:
                    return None
            usage_rule = f"har {campaign.repeat_interval_days} kunda qayta olish mumkin"
        else:
            if last_usage:
                return None
            usage_rule = "bir userga 1 marta"

        used = await self.repo.count_used(
            campaign.id,
            now=now,
            exclude_user=user,
        )
        if campaign.quota_total and used >= campaign.quota_total:
            return None

        quota_text = "limitsiz"
        if campaign.quota_total:
            quota_text = f"{used + 1}/{campaign.quota_total}"

        details = (
            f"Admin kampaniya #{campaign.id}: {campaign.title}; "
            f"limit: {quota_text}; qoida: {usage_rule}; "
            f"amal qiladi: {campaign.starts_at:%Y-%m-%d %H:%M} - {campaign.ends_at:%Y-%m-%d %H:%M} UTC."
        )
        return DiscountChoice(
            source="admin_campaign",
            percent=campaign.percent,
            campaign_id=campaign.id,
            title=campaign.title,
            title_tj=campaign.title_tj,
            title_ru=campaign.title_ru,
            title_uz=campaign.title_uz,
            reason=campaign.reason,
            reason_tj=campaign.reason_tj,
            reason_ru=campaign.reason_ru,
            reason_uz=campaign.reason_uz,
            starts_at=campaign.starts_at,
            ends_at=campaign.ends_at,
            plan_type=campaign.plan_type,
            payment_method=campaign.payment_method,
            quota_total=campaign.quota_total,
            repeat_interval_days=campaign.repeat_interval_days,
            details=details,
        )
