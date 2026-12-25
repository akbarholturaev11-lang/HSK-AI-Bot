from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select

from app.config import settings
from app.db.models.ai_usage import AIUsageBudget, AIUsageEvent
from app.services.ai_service import AIUsageResult
from app.services.account_identity import account_user_id, actual_telegram_id, owner_clause
from app.services.subscription_currency_service import DEFAULT_USD_CNY_RATE, DEFAULT_VISA_LOCAL_RATES, SubscriptionCurrencyService


USD_TO_SOMONI = float(DEFAULT_VISA_LOCAL_RATES["tjs"])
USD_TO_YUAN = float(DEFAULT_USD_CNY_RATE)
PROFIT_MARGIN = 0.50
RAILWAY_SHARE_USD = 0.0
SEGMENT_COUNT = 2
COOLDOWN_HOURS = 6
REFERRAL_TRIAL_PLAN_TYPE = "referral_trial_3_days"
RELEASE_FEEDBACK_TRIAL_PLAN_TYPE = "release_feedback_trial"
PRO_TRIAL_PLAN_TYPE = "pro_trial_7_days"
PAYMENT_PREVIEW_PLAN_TYPE = "payment_review_preview"
# Unverified receipts can be false. Never allocate an unrestricted AI budget.
PAYMENT_PREVIEW_AI_CAP_USD = 0.50
BUDGET_EPSILON_USD = 0.000001

MODEL_PRICING_USD_PER_1M = {
    "gpt-4o-mini": (0.15, 0.60),
    "o4-mini": (1.10, 4.40),
    "gpt-4o-mini-transcribe": (1.25, 5.00),
    # Gemini (asosiy provayder), 1M token uchun (input, output) USD.
    # 2026-09-22 da Google'ning rasmiy narx sahifasidan olindi.
    "gemini-3.5-flash-lite": (0.30, 2.50),
    # Gemini Live audio tariflari. Audio tarifini transkript tokenlariga ham
    # qo'llash qasddan yuqoriroq hisob beradi; xarajat past ko'rsatilmaydi.
    # Manba: Gemini API pricing, 2026-10-02.
    "gemini-3.8-live": (3.00, 12.00),
    # Qwen jonli ovozi, Singapur narxi. Audio tarifi matn tokenlariga ham
    # qo'llanadi (matn arzonroq), ya'ni xarajat past ko'rsatilmaydi.
    # Manba: Alibaba Cloud Model Studio pricing, 2026-12-24.
    "qwen-audio-3.1-realtime-flash": (0.93, 1.87),
    "gemini-3.5-flash": (1.50, 9.00),
    # DIQQAT: bu aksiya narxi — 2026-12-31 gacha. 2027-01-01 dan
    # (1.50, 7.50) bo'ladi. O'sha sanada shu qatorni yangilash kerak,
    # aks holda xarajat hisobi ikki barobar kam ko'rsatadi.
    "gemini-3.6-flash": (0.75, 3.75),
    # Eski modellar ataylab qoldirildi: `ai_usage_events` dagi tarixiy
    # yozuvlar shu nomlarga ishora qiladi va olib tashlansa o'sha davr
    # xarajati nolga aylanadi.
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-flash": (0.30, 2.50),
    "gemini-2.5-pro": (1.25, 10.00),
}


@dataclass(frozen=True)
class BudgetAccessResult:
    allowed: bool
    message_key: str = ""
    cooldown_hours: int = COOLDOWN_HOURS
    budget_depleted: bool = False


@dataclass(frozen=True)
class BudgetRecordResult:
    cost_usd: float
    cooldown_started: bool = False
    message_key: str = ""
    cooldown_hours: int = COOLDOWN_HOURS
    budget_depleted: bool = False


class AIUsageBudgetService:
    def __init__(self, session):
        self.session = session

    def _as_utc(self, dt: datetime) -> datetime:
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    async def _live_or_manual_usd_rates(self):
        rates, _ = await SubscriptionCurrencyService(self.session).live_or_manual_usd_rates()
        return rates

    def _amount_to_usd(self, amount: int, currency: str, rates) -> Optional[float]:
        currency_key = (currency or "").strip().lower()
        if currency_key in {"somoni", "tjs", "сомони"}:
            return amount / float(rates["tjs"])
        if currency_key in {"usd", "$"}:
            return float(amount)
        if currency_key in {"¥", "cny", "yuan", "юань"}:
            return amount / float(rates["cny"])
        return None

    def _ai_budget_usd(self, amount: int, currency: str, rates) -> Optional[float]:
        revenue_usd = self._amount_to_usd(amount, currency, rates)
        if revenue_usd is None:
            return None
        return max((revenue_usd * (1 - PROFIT_MARGIN)) - RAILWAY_SHARE_USD, 0.0)

    async def create_for_payment(
        self,
        payment,
        starts_at: datetime,
        ends_at: datetime,
        *,
        preserve_existing: bool = False,
    ) -> Optional[AIUsageBudget]:
        canonical_id = getattr(payment, "user_id", None)
        telegram_id = actual_telegram_id(getattr(payment, "user_telegram_id", None))
        if canonical_id is None and telegram_id is None:
            return None
        rates = await self._live_or_manual_usd_rates()
        from app.services.payment_amounts import payment_amount
        total_budget = self._ai_budget_usd(payment_amount(payment), payment.currency, rates)
        budget_amount = payment.amount
        budget_currency = payment.currency
        if total_budget is None and getattr(payment, "base_amount", None):
            total_budget = self._ai_budget_usd(payment.base_amount, "TJS", rates)
            budget_amount = payment.base_amount
            budget_currency = "TJS"
        if total_budget is None:
            return None

        # A paid renewal is scheduled after the current subscription period.
        # Keep its budget alive until its own end date; the new payment gets a
        # separate budget row for the next period.
        if not preserve_existing:
            await self.expire_active_budgets(telegram_id, user_id=canonical_id)

        now = datetime.now(timezone.utc)
        segment_budget = total_budget / SEGMENT_COUNT
        budget = AIUsageBudget(
            user_id=canonical_id,
            user_telegram_id=telegram_id,
            payment_id=payment.id,
            plan_type=payment.plan_type,
            amount=budget_amount,
            currency=budget_currency,
            total_budget_usd=total_budget,
            segment_1_budget_usd=segment_budget,
            segment_2_budget_usd=segment_budget,
            segment_1_spent_usd=0.0,
            segment_2_spent_usd=0.0,
            current_window_spent_usd=0.0,
            window_started_at=now,
            cooldown_until=None,
            starts_at=starts_at,
            ends_at=ends_at,
            status="active",
            created_at=now,
            updated_at=now,
        )
        self.session.add(budget)
        await self.session.flush()
        return budget

    async def create_fixed_budget(
        self,
        *,
        telegram_id: int,
        plan_type: str,
        amount: int,
        currency: str,
        total_budget_usd: float,
        starts_at: datetime,
        ends_at: datetime,
        user_id: int | None = None,
    ) -> AIUsageBudget:
        await self.expire_active_budgets(telegram_id, user_id=user_id)

        now = datetime.now(timezone.utc)
        segment_budget = total_budget_usd / SEGMENT_COUNT
        budget = AIUsageBudget(
            user_id=user_id if user_id is not None else account_user_id(telegram_id),
            user_telegram_id=actual_telegram_id(telegram_id),
            payment_id=None,
            plan_type=plan_type,
            amount=amount,
            currency=currency,
            total_budget_usd=total_budget_usd,
            segment_1_budget_usd=segment_budget,
            segment_2_budget_usd=segment_budget,
            segment_1_spent_usd=0.0,
            segment_2_spent_usd=0.0,
            current_window_spent_usd=0.0,
            window_started_at=now,
            cooldown_until=None,
            starts_at=starts_at,
            ends_at=ends_at,
            status="active",
            created_at=now,
            updated_at=now,
        )
        self.session.add(budget)
        await self.session.flush()
        return budget

    async def create_payment_preview_budget(self, user, payment) -> AIUsageBudget:
        """Create a capped, non-revenue budget without replacing paid/trial budgets.

        If a real budget is currently active, the preview starts after it ends.
        Receipt access itself lasts until admin review; only AI spending is capped.
        """
        now = datetime.now(timezone.utc)
        starts_at = now
        existing = await self.get_active_budget(user)
        if existing:
            starts_at = max(now, self._as_utc(existing.ends_at))
        # A paid subscriber may have no tracked AI budget (legacy/imported
        # grants). The receipt preview must never preempt their paid term.
        if getattr(user, "status", None) == "active" and getattr(user, "end_date", None):
            # Existing paid/referral/feedback windows keep their original AI budget.
            starts_at = max(starts_at, self._as_utc(user.end_date))
        if (getattr(user, "pro_trial_ends_at", None)
                and not getattr(user, "pro_trial_revoked_at", None)):
            trial_end = self._as_utc(user.pro_trial_ends_at)
            if trial_end > now:
                starts_at = max(starts_at, trial_end)
        budget = AIUsageBudget(
            user_id=account_user_id(user),
            user_telegram_id=actual_telegram_id(user),
            payment_id=int(payment.id),
            plan_type=PAYMENT_PREVIEW_PLAN_TYPE,
            amount=0,
            currency="USD",
            total_budget_usd=PAYMENT_PREVIEW_AI_CAP_USD,
            segment_1_budget_usd=PAYMENT_PREVIEW_AI_CAP_USD / 2,
            segment_2_budget_usd=PAYMENT_PREVIEW_AI_CAP_USD / 2,
            segment_1_spent_usd=0.0,
            segment_2_spent_usd=0.0,
            current_window_spent_usd=0.0,
            window_started_at=now,
            cooldown_until=None,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(days=3650),
            status="active",
            created_at=now,
            updated_at=now,
        )
        self.session.add(budget)
        await self.session.flush()
        return budget

    async def expire_payment_preview_budget(self, payment_id: int) -> None:
        result = await self.session.execute(
            select(AIUsageBudget).where(
                AIUsageBudget.payment_id == int(payment_id),
                AIUsageBudget.plan_type == PAYMENT_PREVIEW_PLAN_TYPE,
                AIUsageBudget.status == "active",
            )
        )
        for budget in result.scalars().all():
            await self.expire_budget(budget)

    async def can_use_payment_preview_ai(
        self, telegram_id: int, payment_id: int, *, user_id=None
    ) -> BudgetAccessResult:
        """Fail closed for a missing, revoked, exhausted or ambiguous cap."""
        result = await self.session.execute(
            select(AIUsageBudget).where(
                owner_clause(AIUsageBudget, telegram_id, user_id=user_id),
                AIUsageBudget.payment_id == int(payment_id),
                AIUsageBudget.plan_type == PAYMENT_PREVIEW_PLAN_TYPE,
            ).limit(2)
        )
        previews = list(result.scalars().all())
        # Older duplicate receipt claims could leave multiple budget rows.
        # Never choose a fresh cap or crash while reading that historical state.
        if len(previews) != 1:
            return BudgetAccessResult(allowed=False, message_key="ai_budget_depleted", budget_depleted=True)
        preview = previews[0]
        if preview.status != "active" or self.is_total_budget_depleted(preview):
            return BudgetAccessResult(allowed=False, message_key="ai_budget_depleted", budget_depleted=True)
        # A receipt preview may be scheduled behind an existing paid/trial
        # budget. If the original budget disappeared, do not treat the gap
        # as an unlimited AI allowance.
        if self._as_utc(preview.starts_at) > datetime.now(timezone.utc):
            if await self.get_active_budget(telegram_id, user_id=user_id) is None:
                return BudgetAccessResult(allowed=False, message_key="ai_budget_depleted", budget_depleted=True)
        return await self.can_use_ai(telegram_id, user_id=user_id)

    async def expire_active_budgets(self, telegram_id: int, *, user_id=None) -> None:
        budgets = await self._list_active_budgets(telegram_id, user_id=user_id)
        now = datetime.now(timezone.utc)
        for budget in budgets:
            budget.status = "expired"
            budget.updated_at = now
        if budgets:
            await self.session.flush()

    async def expire_budget(self, budget: AIUsageBudget) -> None:
        budget.status = "expired"
        budget.updated_at = datetime.now(timezone.utc)
        await self.session.flush()

    def is_fixed_trial_budget(self, budget: AIUsageBudget) -> bool:
        # Belgilangan (fixed) trial byudjetlari 2-segment va 6 soatlik
        # cooldown mashinasini chetlab o'tadi: ular allaqachon kichik va
        # qat'iy summa, ustiga tezlik cheklovi qo'yish faqat trialni
        # sinab ko'rayotgan odamni to'xtatib qo'yardi.
        return budget.plan_type in {
            REFERRAL_TRIAL_PLAN_TYPE,
            RELEASE_FEEDBACK_TRIAL_PLAN_TYPE,
            PRO_TRIAL_PLAN_TYPE,
            PAYMENT_PREVIEW_PLAN_TYPE,
        }

    def total_spent_usd(self, budget: AIUsageBudget) -> float:
        return float(budget.segment_1_spent_usd or 0.0) + float(budget.segment_2_spent_usd or 0.0)

    def remaining_total_budget_usd(self, budget: AIUsageBudget) -> float:
        return max(float(budget.total_budget_usd or 0.0) - self.total_spent_usd(budget), 0.0)

    def is_total_budget_depleted(self, budget: AIUsageBudget) -> bool:
        return self.remaining_total_budget_usd(budget) <= BUDGET_EPSILON_USD

    async def _list_active_budgets(self, telegram_id: int, *, user_id=None) -> list[AIUsageBudget]:
        result = await self.session.execute(
            select(AIUsageBudget)
            .where(owner_clause(AIUsageBudget, telegram_id, user_id=user_id))
            .where(AIUsageBudget.status == "active")
            .order_by(AIUsageBudget.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_latest_budget(
        self,
        telegram_id: int,
        plan_type: Optional[str] = None,
        *, user_id=None,
    ) -> Optional[AIUsageBudget]:
        query = select(AIUsageBudget).where(owner_clause(AIUsageBudget, telegram_id, user_id=user_id))
        if plan_type:
            query = query.where(AIUsageBudget.plan_type == plan_type)
        query = query.order_by(AIUsageBudget.created_at.desc()).limit(1)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_active_budget(self, telegram_id: int, *, user_id=None) -> Optional[AIUsageBudget]:
        now = datetime.now(timezone.utc)
        budgets = await self._list_active_budgets(telegram_id, user_id=user_id)
        eligible: list[AIUsageBudget] = []
        changed = False
        for budget in budgets:
            starts_at = self._as_utc(budget.starts_at)
            ends_at = self._as_utc(budget.ends_at)
            if ends_at <= now:
                budget.status = "expired"
                budget.updated_at = now
                changed = True
                continue
            # Renewals create a future budget. It must not displace the
            # current one before the paid period rolls over.
            if starts_at <= now:
                eligible.append(budget)

        active = eligible[0] if eligible else None
        for duplicate in eligible[1:]:
            duplicate.status = "expired"
            duplicate.updated_at = now
            changed = True
        if changed:
            await self.session.flush()
        return active

    def _segment_bounds(self, budget: AIUsageBudget, now: datetime) -> tuple[int, datetime, datetime]:
        starts_at = self._as_utc(budget.starts_at)
        ends_at = self._as_utc(budget.ends_at)
        midpoint = starts_at + ((ends_at - starts_at) / SEGMENT_COUNT)
        if now < midpoint:
            return 1, starts_at, midpoint
        return 2, midpoint, ends_at

    def _segment_budget(self, budget: AIUsageBudget, segment: int) -> float:
        return budget.segment_1_budget_usd if segment == 1 else budget.segment_2_budget_usd

    def _segment_spent(self, budget: AIUsageBudget, segment: int) -> float:
        return budget.segment_1_spent_usd if segment == 1 else budget.segment_2_spent_usd

    def _set_segment_spent(self, budget: AIUsageBudget, segment: int, value: float) -> None:
        if segment == 1:
            budget.segment_1_spent_usd = value
        else:
            budget.segment_2_spent_usd = value

    def _remaining_segment_budget(self, budget: AIUsageBudget, segment: int) -> float:
        return max(self._segment_budget(budget, segment) - self._segment_spent(budget, segment), 0.0)

    def _remaining_segment_days(self, segment_end: datetime, now: datetime) -> float:
        seconds = max((segment_end - now).total_seconds(), 0.0)
        return max(seconds / 86400, 1.0)

    def _current_threshold_usd(self, budget: AIUsageBudget, segment: int, segment_end: datetime, now: datetime) -> float:
        remaining_budget = self._remaining_segment_budget(budget, segment)
        daily_budget = remaining_budget / self._remaining_segment_days(segment_end, now)
        return daily_budget * 2

    def _should_reset_window(
        self,
        budget: AIUsageBudget,
        segment_start: datetime,
        now: datetime,
    ) -> bool:
        window_started_at = self._as_utc(budget.window_started_at)
        if window_started_at < segment_start:
            return True
        if window_started_at.date() != now.date():
            return True
        if budget.cooldown_until and self._as_utc(budget.cooldown_until) <= now:
            return True
        return False

    async def _refresh_window_if_needed(self, budget: AIUsageBudget, now: datetime) -> None:
        _, segment_start, _ = self._segment_bounds(budget, now)
        if not self._should_reset_window(budget, segment_start, now):
            return
        budget.current_window_spent_usd = 0.0
        budget.window_started_at = now
        budget.cooldown_until = None
        budget.updated_at = now
        await self.session.flush()

    async def can_use_ai(self, telegram_id: int, *, user_id=None) -> BudgetAccessResult:
        budget = await self.get_active_budget(telegram_id, user_id=user_id)
        if not budget:
            return BudgetAccessResult(allowed=True)

        now = datetime.now(timezone.utc)
        if self.is_fixed_trial_budget(budget):
            if self.is_total_budget_depleted(budget):
                await self.expire_budget(budget)
                return BudgetAccessResult(
                    allowed=False,
                    message_key="ai_budget_depleted",
                    budget_depleted=True,
                )
            return BudgetAccessResult(allowed=True)

        if budget.cooldown_until and self._as_utc(budget.cooldown_until) > now:
            return BudgetAccessResult(allowed=False, message_key="ai_budget_cooldown")

        await self._refresh_window_if_needed(budget, now)

        segment, _, segment_end = self._segment_bounds(budget, now)
        if self._remaining_segment_budget(budget, segment) <= 0:
            await self._start_cooldown(budget, now)
            return BudgetAccessResult(allowed=False, message_key="ai_budget_cooldown")

        threshold = self._current_threshold_usd(budget, segment, segment_end, now)
        if threshold > 0 and budget.current_window_spent_usd >= threshold:
            await self._start_cooldown(budget, now)
            return BudgetAccessResult(allowed=False, message_key="ai_budget_cooldown")

        return BudgetAccessResult(allowed=True)

    def billing_tier(self, result: AIUsageResult) -> str:
        if result.model.startswith("gemini-") and settings.GEMINI_BILLING_TIER == "free":
            return "free"
        return "paid_estimate" if result.model in MODEL_PRICING_USD_PER_1M else "unpriced"

    def calculate_cost_usd(self, result: AIUsageResult) -> float:
        if self.billing_tier(result) == "free":
            return 0.0
        pricing = MODEL_PRICING_USD_PER_1M.get(result.model)
        if not pricing:
            return 0.0
        input_price, output_price = pricing
        return (
            (result.prompt_tokens / 1_000_000) * input_price
            + (result.completion_tokens / 1_000_000) * output_price
        )

    async def record_usage(
        self,
        telegram_id: int,
        result: Optional[AIUsageResult],
        source: str,
        *, user_id=None,
    ) -> BudgetRecordResult:
        if not result:
            return BudgetRecordResult(cost_usd=0.0)

        cost_usd = self.calculate_cost_usd(result)
        budget = await self.get_active_budget(telegram_id, user_id=user_id)
        now = datetime.now(timezone.utc)

        event = AIUsageEvent(
            budget_id=budget.id if budget else None,
            user_id=user_id if user_id is not None else account_user_id(telegram_id),
            user_telegram_id=actual_telegram_id(telegram_id),
            source=source,
            model=result.model,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            total_tokens=result.total_tokens,
            cost_usd=cost_usd,
            billing_tier=self.billing_tier(result),
            created_at=now,
        )
        self.session.add(event)

        if not budget or cost_usd <= 0:
            await self.session.flush()
            return BudgetRecordResult(cost_usd=cost_usd)

        await self._refresh_window_if_needed(budget, now)
        segment, _, segment_end = self._segment_bounds(budget, now)

        self._set_segment_spent(
            budget,
            segment,
            self._segment_spent(budget, segment) + cost_usd,
        )
        budget.current_window_spent_usd += cost_usd
        budget.updated_at = now

        if self.is_fixed_trial_budget(budget):
            budget_depleted = self.is_total_budget_depleted(budget)
            await self.session.flush()
            return BudgetRecordResult(
                cost_usd=cost_usd,
                budget_depleted=budget_depleted,
                message_key="ai_budget_depleted_notice" if budget_depleted else "",
            )

        threshold = self._current_threshold_usd(budget, segment, segment_end, now)
        cooldown_started = threshold > 0 and budget.current_window_spent_usd >= threshold
        if cooldown_started:
            await self._start_cooldown(budget, now, flush=False)

        await self.session.flush()
        return BudgetRecordResult(
            cost_usd=cost_usd,
            cooldown_started=cooldown_started,
            message_key="ai_budget_cooldown_notice" if cooldown_started else "",
        )

    async def _start_cooldown(self, budget: AIUsageBudget, now: datetime, *, flush: bool = True) -> None:
        budget.cooldown_until = now + timedelta(hours=COOLDOWN_HOURS)
        budget.updated_at = now
        if flush:
            await self.session.flush()
