"""Buyer-facing lava.top checkout: overview block, start, status, cancel.

Provider IO never runs inside a DB transaction. ``start`` reserves a local row
under the user lock first (so parallel taps cannot create two subscriptions),
calls lava, then stores the real contract id.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from sqlalchemy import and_, func, or_, select

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.db.models.lava import LavaInvoice
from app.db.models.user_identity import UserIdentity
from app.repositories.payment_repo import PaymentRepository
from app.repositories.user_repo import UserRepository
from app.services.discount_service import DiscountService
from app.services.lava import events, ledger
from app.services.lava.client import LavaError
from app.services.lava.config import LavaConfig, LavaConfigService, effective_mode
from app.services.lava.terms import LAVA_PAYMENT_METHOD, LAVA_SOURCES, LOCAL_CONTRACT_PREFIX, normalize_email
from app.services.user_access_state_service import UserAccessStateService

logger = logging.getLogger(__name__)

RESERVATION_SECONDS = 90
STARTS_PER_HOUR = 6
STATUS_RECHECK_SECONDS = 8
# lava's payment widget supports EN/RU/ES only; RU is the closest for UZ/RU/TJ buyers.
BUYER_LANGUAGE = "RU"


class LavaCheckoutError(Exception):
    def __init__(self, code: str, status: int = 409):
        super().__init__(code)
        self.code = code
        self.status = status


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    value = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    return value.astimezone(timezone.utc).isoformat()


DISCOUNT_MODES = ("referral_discount", "admin_discount", "feedback_discount", "exit_discount")
CHECKOUT_CONTEXT_MODES = ("", "subscription", *DISCOUNT_MODES)


@dataclass(frozen=True)
class LavaDiscount:
    source: str
    percent: int
    campaign_id: int | None
    promo_code: str


def discounted(amount: Decimal | None, percent: int) -> Decimal | None:
    if amount is None:
        return None
    return (amount * Decimal(100 - percent) / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _active_subscription_clause(user_id: int):
    return and_(
        LavaInvoice.user_id == user_id, LavaInvoice.kind.in_(("first", "external")),
        LavaInvoice.status.in_(ledger.GRANTED_STATUSES),
        or_(LavaInvoice.subscription_status.is_(None), LavaInvoice.subscription_status == "active"),
    )


class LavaCheckoutService:
    def __init__(self, runtime: events.LavaRuntime):
        self.runtime = runtime
        self.settings = runtime.settings

    async def _blocked_reason(self, session, user) -> str | None:
        if await PaymentRepository(session).get_latest_pending_by_user(user):
            return "payment_pending"
        open_chargeback = await session.scalar(select(func.count(LavaInvoice.id)).where(
            LavaInvoice.user_id == user.id, LavaInvoice.status == "chargeback_open"))
        if open_chargeback:
            return "chargeback_open"
        active = await session.scalar(select(func.count(LavaInvoice.id)).where(
            _active_subscription_clause(user.id)))
        if active:
            return "subscription_active"
        return None

    async def _subscription(self, session, user) -> dict | None:
        row = (await session.execute(select(LavaInvoice).where(
            LavaInvoice.user_id == user.id, LavaInvoice.kind.in_(("first", "external")),
            LavaInvoice.status.in_(ledger.GRANTED_STATUSES),
        ).order_by(LavaInvoice.paid_at.desc()).limit(1))).scalar_one_or_none()
        if row is None:
            return None
        status = row.subscription_status or "active"
        # Keep management available for active renewals, but let a learner
        # buy again once the cancelled subscription's paid access has ended.
        if status == "cancelled" and not UserAccessStateService.is_paid(user, now=_now()):
            return None
        return {
            "plan_type": row.plan_type,
            "status": status,
            "auto_renew": status == "active",
            "pro_until": _iso(getattr(user, "end_date", None)),
        }

    async def _buyer_email(self, session, user_id: int) -> str | None:
        previous = await session.scalar(select(LavaInvoice.buyer_email).where(
            LavaInvoice.user_id == user_id, LavaInvoice.payment_id.is_not(None),
            LavaInvoice.buyer_email.is_not(None),
        ).order_by(LavaInvoice.paid_at.desc().nulls_last(), LavaInvoice.id.desc()).limit(1))
        if email := normalize_email(previous):
            return email
        # The canonical owner is already verified. The linked Google address
        # supplies receipt delivery only and never identifies a payer.
        google_email = await session.scalar(select(UserIdentity.email_display).where(
            UserIdentity.user_id == user_id, UserIdentity.provider == "google",
            UserIdentity.email_verified.is_(True),
        ))
        return normalize_email(google_email)

    async def resolve_discount(self, session, user, config: LavaConfig, *, plan_type: str,
                               mode: str | None, campaign_id: int | None = None,
                               feedback_id: int | None = None, source: str | None = None) -> LavaDiscount | None:
        """The same server-owned discount rules as the manual checkout, but a
        discount reaches lava only through an admin-mapped promo code."""
        if not config.promo_codes:
            return None
        from app.services.discount_service import checkout_client_for_source
        client = checkout_client_for_source(source)
        service = DiscountService(session)
        mode = mode or "subscription"
        if mode == "exit_discount":
            # Never trust the client mode alone. A per-account accepted,
            # unexpired PWA offer and an actual provider promo are mandatory.
            from app.services.pwa_exit_offer_service import PwaExitOfferService, EXIT_PERCENT
            if not await PwaExitOfferService(session, self.settings).active(user):
                return None
            choice = await service.get_best_discount(
                user=user, plan_type=plan_type, payment_method=LAVA_PAYMENT_METHOD,
                include_admin_campaigns=True, client=client,
            )
            if choice.percent > EXIT_PERCENT and config.promo_code(choice.source, choice.percent):
                return LavaDiscount(
                    source=choice.source, percent=int(choice.percent),
                    campaign_id=choice.campaign_id,
                    promo_code=config.promo_code(choice.source, choice.percent),
                )
            promo = config.promo_code("exit_offer", EXIT_PERCENT)
            return LavaDiscount(
                source="exit_offer", percent=EXIT_PERCENT, campaign_id=None, promo_code=promo
            ) if promo else None
        if mode == "admin_discount":
            choice = (await service.get_campaign_discount(
                campaign_id=campaign_id, user=user, plan_type=plan_type, payment_method=LAVA_PAYMENT_METHOD,
                client=client)
                if campaign_id else await service.get_best_admin_discount(
                    user=user, plan_type=plan_type, payment_method=LAVA_PAYMENT_METHOD, client=client))
        elif mode == "feedback_discount":
            choice = await service.get_feedback_price_discount(user=user, feedback_id=feedback_id)
        else:
            choice = await service.get_best_discount(user=user, plan_type=plan_type,
                                                     payment_method=LAVA_PAYMENT_METHOD,
                                                     include_admin_campaigns=True, client=client)
        if not choice or choice.percent <= 0:
            return None
        code = config.promo_code(choice.source, choice.percent)
        if not code:
            return None
        return LavaDiscount(source=choice.source, percent=int(choice.percent),
                            campaign_id=choice.campaign_id, promo_code=code)

    async def overview_block(self, session_factory, user, *, supports_lava: bool, context_mode: str | None = None,
                             campaign_id: int | None = None, feedback_id: int | None = None,
                             source: str = "miniapp") -> dict | None:
        # Own the SQL scope: catalog IO must never retain a caller's transaction.
        async with session_factory() as session:
            current = await UserRepository(session).get_by_user_id(user.id)
            if current is None or current.status == "blocked":
                return None
            config = await LavaConfigService(session).load()
            block = await self._overview_state(session, current, config, supports_lava=supports_lava,
                context_mode=context_mode, campaign_id=campaign_id, feedback_id=feedback_id, source=source)
        if block is None or block["mode"] == "manual_only":
            return block
        if block["blocked_reason"]:
            return {**block, "plans": []}
        try:
            # Shown prices only: start() below reads a fresh catalog for the invoice.
            products = await self.runtime.products(allow_stale=True)
        except LavaError as exc:
            logger.warning("lava catalog unavailable: code=%s status=%s", exc.code, exc.http_status)
            self._report_catalog_failure(source, overview=True)
            return {**block, "plans": [], "plans_by_currency": {}}
        from app.services.lava.preflight import find_offer
        prices = {}
        for template in block["plans"]:
            term = config.terms[template["plan_type"]]
            product, offer = find_offer(products, term.offer_id)
            if offer is None or product.product_type != "SUBSCRIPTION":
                continue
            for currency in config.enabled_currencies:
                price = offer.price_for(currency, term.periodicity)
                if price is None or price.amount <= 0:
                    continue
                row = {**template, "currency": currency, "amount": str(price.amount)}
                if template.get("discount_percent"):
                    row["base_amount"] = row["amount"]
                    row["amount"] = str(discounted(price.amount, template["discount_percent"]))
                prices.setdefault(currency, []).append(row)
        return {**block, "plans": prices.get(config.currency, []), "plans_by_currency": prices}

    async def _overview_state(self, session, user, config: LavaConfig, *, supports_lava: bool,
                              context_mode: str | None, campaign_id: int | None,
                              feedback_id: int | None, source: str | None = None) -> dict | None:
        mode = effective_mode(config, self.settings, client_supports_lava=supports_lava)
        discount_flow = (context_mode or "subscription") in DISCOUNT_MODES
        subscription = await self._subscription(session, user) if supports_lava and not discount_flow else None
        plans = []
        if mode != "manual_only":
            for term in config.sellable_terms():
                row = {"plan_type": term.plan_type, "months": term.months, "days": term.days}
                discount = await self.resolve_discount(session, user, config, plan_type=term.plan_type,
                    mode=context_mode, campaign_id=campaign_id, feedback_id=feedback_id, source=source)
                if discount is not None:
                    row["discount_percent"] = discount.percent
                elif discount_flow:
                    continue
                plans.append(row)
            if discount_flow and not plans:
                return None
        if mode == "manual_only" and subscription is None:
            return None
        blocked_reason = await self._blocked_reason(session, user)
        email = await self._buyer_email(session, user.id) if plans and not blocked_reason else None
        return {"mode": mode, "currency": config.currency, "plans": plans,
                "blocked_reason": blocked_reason, "subscription": subscription, "email": email}

    @staticmethod
    def _report_catalog_failure(source: str, *, overview: bool = False) -> None:
        from app.services.monitoring.backend import report_server_failure
        from app.services.monitoring.catalog import ROUTE_MAP
        routes = {
            "pwa": "/api/v3/pwa/subscription/overview" if overview else "/api/v3/pwa/subscription/lava/start",
            "android": "/api/v3/android/subscription/lava/overview" if overview else "/api/v3/android/subscription/lava/start",
            "miniapp": "/api/subscription-miniapp/overview" if overview else "/api/subscription-miniapp/lava/start",
        }
        route = routes.get(source)
        if route in ROUTE_MAP:
            feature, site = ROUTE_MAP[route]
            report_server_failure(feature, "provider_failed", site)

    async def start(self, session_factory, *, user_id: int, plan_type: str, email: str,
                    source: str, language: str | None, supports_lava: bool = True,
                    context_mode: str | None = None, campaign_id: int | None = None,
                    feedback_id: int | None = None,
                    analytics_attempt_id: str | None = None,
                    analytics_source: str | None = None,
                    pwa_inline_return: bool = False, currency: str | None = None) -> dict:
        if source not in LAVA_SOURCES:
            raise LavaCheckoutError("invalid_source", 400)
        if (context_mode or "") not in CHECKOUT_CONTEXT_MODES:
            raise LavaCheckoutError("invalid_request", 400)
        if context_mode == "exit_discount" and source not in {"pwa", "android", "miniapp"}:
            raise LavaCheckoutError("invalid_request", 400)
        buyer_email = normalize_email(email)
        if buyer_email is None:
            raise LavaCheckoutError("invalid_email", 400)
        now = _now()
        reservation = f"{LOCAL_CONTRACT_PREFIX}{uuid.uuid4().hex[:29]}"
        async with session_factory() as session:
            async with session.begin():
                user = await UserRepository(session).get_by_user_id(user_id, lock=True)
                if user is None or user.status == "blocked":
                    raise LavaCheckoutError("user_not_found", 404)
                config = await LavaConfigService(session).load()
                if effective_mode(config, self.settings, client_supports_lava=supports_lava) == "manual_only":
                    raise LavaCheckoutError("lava_unavailable")
                term = config.terms.get(plan_type)
                if term is None or not term.sellable:
                    raise LavaCheckoutError("plan_unavailable")
                # Legacy callers omit currency and keep the old configured default.
                selected_currency = config.currency if currency is None else currency
                if selected_currency not in config.enabled_currencies:
                    raise LavaCheckoutError("plan_unavailable")
                if source == "android" and await session.scalar(select(LavaInvoice.id).where(
                        LavaInvoice.user_id == user.id, LavaInvoice.source == "android",
                        LavaInvoice.review_reason == "create_uncertain").limit(1)):
                    raise LavaCheckoutError("checkout_needs_review")
                reason = await self._blocked_reason(session, user)
                if reason:
                    raise LavaCheckoutError(reason)
                in_flight = await session.scalar(select(func.count(LavaInvoice.id)).where(
                    LavaInvoice.user_id == user.id, LavaInvoice.status == "created",
                    LavaInvoice.contract_id.like(f"{LOCAL_CONTRACT_PREFIX}%"),
                    LavaInvoice.created_at > now - timedelta(seconds=RESERVATION_SECONDS)))
                if in_flight:
                    raise LavaCheckoutError("checkout_in_progress")
                recent = await session.scalar(select(func.count(LavaInvoice.id)).where(
                    LavaInvoice.user_id == user.id, LavaInvoice.kind == "first",
                    LavaInvoice.created_at > now - timedelta(hours=1)))
                if recent >= STARTS_PER_HOUR:
                    raise LavaCheckoutError("too_many_attempts", 429)
                discount = await self.resolve_discount(session, user, config, plan_type=plan_type,
                                                       mode=context_mode, campaign_id=campaign_id,
                                                       feedback_id=feedback_id, source=source)
                if (context_mode or "subscription") in DISCOUNT_MODES and discount is None:
                    # A discount link must never silently become a full price.
                    raise LavaCheckoutError("discount_unavailable")
                row = LavaInvoice(
                    contract_id=reservation, kind="first", user_id=user.id, plan_type=plan_type,
                    offer_id=term.offer_id, periodicity=term.periodicity, currency=selected_currency,
                    expected_amount=None,
                    buyer_email=buyer_email, source=source,
                    pwa_inline_attempt_id=(analytics_attempt_id if source == "pwa" else None),
                    pwa_inline_source=(analytics_source if source == "pwa" else None),
                    android_inline_attempt_id=(analytics_attempt_id if source == "android" else None),
                    android_inline_source=(analytics_source if source == "android" else None),
                    promo_code=discount.promo_code if discount else None,
                    discount_source=discount.source if discount else None,
                    discount_percent=discount.percent if discount else None,
                    discount_campaign_id=discount.campaign_id if discount else None,
                    status="created", review_reason="reserving", created_at=now, updated_at=now,
                )
                session.add(row)
                await session.flush()
                reserved_id = row.id
                offer_id, periodicity, currency = term.offer_id, term.periodicity, selected_currency
                promo_code = discount.promo_code if discount else None
                discount_percent = discount.percent if discount else 0
        try:
            from app.services.lava.preflight import find_offer
            products = await self.runtime.products()
            product, offer = find_offer(products, offer_id)
            price = offer.price_for(currency, periodicity) if offer is not None and product.product_type == "SUBSCRIPTION" else None
            if price is None or price.amount <= 0:
                raise LavaCheckoutError("plan_unavailable")
        except (LavaError, LavaCheckoutError) as exc:
            async with session_factory() as session, session.begin():
                row = await session.get(LavaInvoice, reserved_id, with_for_update=True)
                if row is not None:
                    row.status = "failed"
                    row.review_reason = "catalog_unavailable" if isinstance(exc, LavaError) else "catalog_price_unavailable"
            if isinstance(exc, LavaError):
                logger.warning("lava catalog unavailable: code=%s status=%s", exc.code, exc.http_status)
                self._report_catalog_failure(source)
                raise LavaCheckoutError("provider_unavailable", 503) from None
            raise
        async with session_factory() as session, session.begin():
            row = await session.get(LavaInvoice, reserved_id, with_for_update=True)
            if row is None:
                raise LavaCheckoutError("user_not_found", 404)
            if row.status != "created" or row.contract_id != reservation:
                raise LavaCheckoutError("checkout_in_progress")
            row.expected_amount = discounted(price.amount, discount_percent) if discount_percent else price.amount
        if pwa_inline_return and source == "pwa":
            # The PWA paywall navigates to the provider in the same window, so
            # the provider must bring the learner back into the app. The
            # outcome hint is UI-only; access still comes from the webhook.
            success_url = self._return_url(language, pwa_checkout_id=reserved_id, outcome="success")
            failure_url = self._return_url(language, pwa_checkout_id=reserved_id, outcome="fail")
            cancel_url = self._return_url(language, pwa_checkout_id=reserved_id, outcome="cancel")
        else:
            success_url = failure_url = cancel_url = self._return_url(language)
        try:
            created = await self.runtime.client().create_invoice(
                email=buyer_email, offer_id=offer_id, currency=currency, periodicity=periodicity,
                buyer_language=BUYER_LANGUAGE, promo_code=promo_code,
                success_url=success_url, failure_url=failure_url, cancel_url=cancel_url,
            )
        except LavaError as exc:
            # Keep the upstream failure diagnosable without logging email,
            # API keys, provider response bodies, or buyer/invoice identifiers.
            logger.warning(
                "lava invoice create failed: code=%s upstream_status=%s uncertain=%s reason=%s fields=%s",
                exc.code, exc.http_status, exc.uncertain,
                exc.validation_reason, ",".join(exc.validation_fields) or "none",
            )
            async with session_factory() as session, session.begin():
                row = await session.get(LavaInvoice, reserved_id, with_for_update=True)
                row.status = "failed"
                row.review_reason = "create_uncertain" if exc.uncertain else "create_rejected"
            if source == "pwa":
                # The generic middleware deliberately ignores 503 responses.
                # Report actual provider failures only, never local validation
                # or region selection. Keep the existing ledger alerts below.
                from app.services.monitoring.backend import report_server_failure
                report_server_failure("pwa_pro_checkout", "provider_failed", "v3_pwa_subscription_lava_start")
            if exc.uncertain:
                await self.runtime.notifier.admin_alert("needs_review", invoice_id=reserved_id,
                                                        detail="invoice create uncertain")
            elif promo_code:
                # Most likely an unknown/expired promo code in the lava cabinet.
                await self.runtime.notifier.admin_alert("promo_rejected", invoice_id=reserved_id,
                                                        detail=promo_code, throttle_seconds=600)
            raise LavaCheckoutError("provider_unavailable", 503) from None
        async with session_factory() as session, session.begin():
            row = await session.get(LavaInvoice, reserved_id, with_for_update=True)
            row.contract_id = created.contract_id
            row.review_reason = None
            if created.amount is not None and created.currency == currency:
                row.expected_amount = created.amount
        return {"ok": True, "checkout_id": reserved_id, "payment_url": created.payment_url,
                "amount": None if created.amount is None else str(created.amount),
                "currency": created.currency or currency}

    def _return_url(self, language: str | None, *, pwa_checkout_id: int | None = None,
                    outcome: str | None = None) -> str | None:
        lang = (language or "ru")[:2]
        lang = lang if lang in {"uz", "ru", "tj"} else "ru"
        try:
            from app.public_site.render import public_origin
            origin = public_origin(self.settings)
        except ValueError:
            return None
        if pwa_checkout_id is not None:
            # Fixed same-origin app path (no client-supplied redirect target).
            query = urlencode({"lang": lang, "pro_checkout": int(pwa_checkout_id),
                               "pro_return": outcome if outcome in {"success", "fail", "cancel"} else "cancel"})
            return origin + "/iphone-pwa/course?" + query
        return origin + f"/pay/lava/return?lang={lang}"

    async def status(self, session_factory, *, user_id: int, checkout_id: int) -> dict:
        async with session_factory() as session:
            row = await session.get(LavaInvoice, checkout_id)
            if row is None or row.user_id != user_id:
                raise LavaCheckoutError("checkout_not_found", 404)
            contract_id, status, checked = row.contract_id, row.status, row.last_checked_at
        recheck = (
            status in ledger.APPLICABLE_STATUSES and not contract_id.startswith(LOCAL_CONTRACT_PREFIX)
            and (checked is None or _now() - (checked if checked.tzinfo else checked.replace(tzinfo=timezone.utc))
                 > timedelta(seconds=STATUS_RECHECK_SECONDS))
        )
        if recheck:
            async with session_factory() as session, session.begin():
                locked = await session.get(LavaInvoice, checkout_id, with_for_update=True)
                locked.last_checked_at = _now()
            result, _, _ = await events.verify_and_apply(self.runtime, contract_id)
            logger.info("lava.top status recheck for checkout %s: %s", checkout_id, result)
        async with session_factory() as session:
            row = await session.get(LavaInvoice, checkout_id)
            user = await UserRepository(session).get_by_user_id(user_id)
            public = {"paid": "paid", "chargeback_won": "paid", "failed": "failed", "expired": "failed"}
            return {"ok": True, "checkout_id": checkout_id,
                    "status": public.get(row.status, "pending" if row.status == "created" else row.status),
                    "plan_type": row.plan_type,
                    "pro_until": _iso(getattr(user, "end_date", None)) if row.status == "paid" else None}

    async def cancel(self, session_factory, *, user_id: int) -> dict:
        async with session_factory() as session:
            row = (await session.execute(select(LavaInvoice).where(
                _active_subscription_clause(user_id)).order_by(LavaInvoice.paid_at.desc()).limit(1)
            )).scalar_one_or_none()
            if row is None:
                raise LavaCheckoutError("subscription_not_found", 404)
            contract_id, email = row.contract_id, row.buyer_email
        if not email:
            raise LavaCheckoutError("subscription_email_missing", 409)
        try:
            await self.runtime.client().cancel_subscription(parent_contract_id=contract_id, email=email)
        except LavaError as exc:
            if exc.http_status == 404:
                # lava no longer has an active subscription: record cancellation.
                pass
            elif exc.uncertain:
                return {"ok": False, "error": "cancel_uncertain"}
            else:
                raise LavaCheckoutError("provider_unavailable", 503) from None
        row, _ = await ledger.mark_subscription(session_factory, contract_id, status="cancelled")
        async with session_factory() as session:
            user = await UserRepository(session).get_by_user_id(user_id)
            return {"ok": True, "status": "cancelled",
                    "pro_until": _iso(getattr(user, "end_date", None))}
