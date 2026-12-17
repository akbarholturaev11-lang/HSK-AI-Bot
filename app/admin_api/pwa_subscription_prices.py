"""First-party subscription prices with exact passkey proof and raw-state CAS.

Canonical currency/default/normalization and writes remain owned by the shared
subscription service. No billing, access, payment or external MCP mutation.
"""
import asyncio
import hashlib
import json
import logging
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import Field, TypeAdapter, ValidationError, field_validator, model_validator
from sqlalchemy import or_, select, text

from app.admin_api.pwa_access_grants import CommandError, StepId
from app.admin_api.pwa_approval import _utc
from app.admin_api.pwa_google_transport import _PRIVATE_HEADERS, _reply
from app.admin_api.pwa_payment_review import StrictModel
from app.admin_api.pwa_read import read_transaction
from app.admin_api.pwa_sessions import (
    ADMIN_PWA_COOKIE_NAME, _authorized_pwa_owner, authenticate_admin_pwa_session,
)
from app.admin_api.pwa_step_up import _enabled, consume_step_up_in_mutation, operation_digest
from app.admin_api.pwa_webauthn_transport import _body, _guard_post
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.bot_setting import BotSetting
from app.db.models.subscription_price import SubscriptionPrice
from app.db.models.payment_qr_code import PaymentQrCode
from app.db.models.discount_campaign import DiscountCampaign
from app.services.payment_qr_code_service import PaymentQrCodeService
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.subscription_currency_service import (
    SUBSCRIPTION_USD_RATE_KEYS, VISA_AUTO_RATE_ENABLED_KEY, SubscriptionCurrencyService,
)
from app.services.subscription_price_service import (
    DEFAULT_SUBSCRIPTION_PRICES, PAYMENT_METHODS, PLANS, SubscriptionPriceService,
)

logger = logging.getLogger(__name__)


_FX_KEYS = tuple(sorted((VISA_AUTO_RATE_ENABLED_KEY, *SUBSCRIPTION_USD_RATE_KEYS.values())))
_FX_MAX = Decimal("1000000000")  # Same ceiling as the existing Telegram editor.
_FX_UNIT = Decimal("0.0001")
_Revision = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class PriceReadRequest(StrictModel):
    kind: Literal["fx"] | None = None
    observe: bool = False

    @model_validator(mode="after")
    def observation_is_opt_in(self):
        if self.observe and self.kind != "fx":
            raise ValueError("Only the FX drawer can observe the rate source")
        return self


class PrepareSubscriptionPrice(StrictModel):
    method: Literal["visa", "alipay", "wechat"]
    plan: Literal["10_days", "1_month", "3_months"]
    amount: Annotated[int, Field(strict=True, ge=1, le=1_000_000)]


class SubscriptionPriceCommand(PrepareSubscriptionPrice):
    expected_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]

    def operation(self):
        return {"action": "subscription.prices", "target": f"{self.method}-{self.plan}",
                "payload": self.model_dump()}


class ExecuteSubscriptionPrice(SubscriptionPriceCommand):
    step_up_id: StepId


class PrepareFxAuto(StrictModel):
    kind: Literal["fx_auto"]
    enabled: bool


class PrepareFxRate(StrictModel):
    kind: Literal["fx_rate"]
    code: Literal["tjs", "uzs", "rub", "cny"]
    rate: Annotated[str, Field(pattern=r"^[0-9]{1,10}(?:\.[0-9]{1,4})?$", max_length=15)]

    @field_validator("rate")
    @classmethod
    def canonical_rate(cls, value: str) -> str:
        rate = Decimal(value)
        if not _FX_UNIT <= rate <= _FX_MAX:
            raise ValueError("Exchange rate is outside the legacy editor bounds")
        return f"{rate:.4f}"


class _FxProof(StrictModel):
    expected_hash: _Revision

    def operation(self):
        target = "fx-auto" if self.kind == "fx_auto" else f"fx-rate-{self.code}"
        return {"action": "subscription.prices", "target": target, "payload": self.model_dump()}


class FxAutoCommand(PrepareFxAuto, _FxProof):
    pass


class FxRateCommand(PrepareFxRate, _FxProof):
    pass


class ExecuteFxAuto(FxAutoCommand):
    step_up_id: StepId


class ExecuteFxRate(FxRateCommand):
    step_up_id: StepId


_PREPARE = TypeAdapter(PrepareSubscriptionPrice | PrepareFxAuto | PrepareFxRate)
_EXECUTE = TypeAdapter(ExecuteSubscriptionPrice | ExecuteFxAuto | ExecuteFxRate)


def _revision(row):
    # Hash the stored state, including legacy currency and missing-row state;
    # display normalization must never conceal an intervening configuration
    # write. No internal actor/row metadata leaves the server except this hash.
    raw = None if row is None else {
        "id": row.id, "method": row.payment_method, "plan": row.plan_type,
        "amount": row.amount, "currency": row.currency,
        "updated_by": row.updated_by_telegram_id,
        "updated_at": _utc(row.updated_at).isoformat(),
    }
    return hashlib.sha256(json.dumps(raw, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _public_price(method, plan, row):
    if row is None:
        amount, currency = DEFAULT_SUBSCRIPTION_PRICES[(method, plan)]
    else:
        amount, currency = SubscriptionPriceService._normalize_price(
            method, plan, row.amount, row.currency)
    return {"method": method, "plan": plan, "amount": amount, "currency": currency,
            "target": f"{method}-{plan}", "revision_hash": _revision(row)}


async def _row(db, method, plan, *, lock=False):
    if lock:
        await BotSettingRepository(db).lock_key(f"subscription_price:{method}:{plan}")
    query = select(SubscriptionPrice).where(
        SubscriptionPrice.payment_method == method, SubscriptionPrice.plan_type == plan,
    ).execution_options(populate_existing=True)
    return await db.scalar(query.with_for_update() if lock else query)


async def _authenticate(db, cookie, settings_obj):
    actor = await authenticate_admin_pwa_session(db, cookie, settings_obj)
    if actor is None or actor.auth_method != "webauthn":
        raise CommandError("admin_pwa_unauthorized", 401)
    return actor


def _saved_fx_rate_is_manual(raw):
    try:
        value = Decimal(raw) if raw else None
        return bool(value is not None and value.is_finite() and value > 0)
    except (InvalidOperation, TypeError):
        return False


async def _fx_state(db, *, lock=False):
    if lock:
        repo = BotSettingRepository(db)
        for key in _FX_KEYS:
            await repo.lock_key(key)
    rows = (await db.execute(select(BotSetting.key, BotSetting.value, BotSetting.updated_at).where(
        BotSetting.key.in_(_FX_KEYS)).order_by(BotSetting.key))).all()
    stored = {key: (value, updated_at) for key, value, updated_at in rows}
    revision = hashlib.sha256(json.dumps({key: stored.get(key) for key in _FX_KEYS},
        sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()
    service = SubscriptionCurrencyService(db)
    values = {}
    sources = {}
    for code, key in SUBSCRIPTION_USD_RATE_KEYS.items():
        value = await service.get_rate(code)
        if not _FX_UNIT <= value <= _FX_MAX or value != value.quantize(_FX_UNIT):
            # Do not conceal an uneditable stored value by rounding it for the
            # browser, then overwriting it on an unrelated mode change.
            raise CommandError("admin_pwa_fx_rate_unavailable", 503)
        values[code] = f"{value:.4f}"
        sources[code] = "manual" if _saved_fx_rate_is_manual(stored.get(key, (None, None))[0]) else "fallback"
    return {"auto_enabled": await service.is_auto_rate_enabled(), "saved_rates": values,
            "saved_rate_sources": sources, "revision_hash": revision}


def _fx_changed(command, state):
    if command.kind == "fx_auto":
        return command.enabled != state["auto_enabled"]
    return command.rate != state["saved_rates"][command.code]


async def _fx_observation(db, fx):
    values = {code: {"rate": value, "source": fx["saved_rate_sources"][code]}
              for code, value in fx["saved_rates"].items()}
    if not fx["auto_enabled"]:
        return values
    # Outside the private repeatable-read transaction. One explicit drawer
    # read uses the existing checkout feed, never a per-currency fetch/poll.
    try:
        async with asyncio.timeout(5.5):
            observed = await SubscriptionCurrencyService(db).observe_live_usd_rates()
    except TimeoutError:
        observed = None
    if observed is None:
        return {code: item | {"source": "fallback"} for code, item in values.items()}
    rates, defaulted = observed
    for code, rate in rates.items():
        # Do not manufacture a valid four-decimal rate from an anomalous feed
        # value. This diagnostics label does not change checkout conversion.
        values[code] = ({"rate": f"{rate:.4f}", "source": "fallback" if code in defaulted else "auto"}
                        if _FX_UNIT <= rate <= _FX_MAX else {"rate": None, "source": "unavailable"})
    return values


async def read_subscription_prices(db, *, session_cookie, settings_obj, request=None):
    if not _enabled(settings_obj):
        raise CommandError("not_found", 404)
    if request is not None and request.kind == "fx":
        async with read_transaction(db):
            await _authenticate(db, session_cookie, settings_obj)
            fx = await _fx_state(db)
        if request.observe:
            fx["observed"] = await _fx_observation(db, fx)
        return {"fx": fx}
    async with db.begin():
        await _authenticate(db, session_cookie, settings_obj)
        # Exactly nine allowlisted targets, read in one bounded query. Unknown
        # legacy targets do not expand the response or require a table scan.
        rows = (await db.scalars(select(SubscriptionPrice).where(
            SubscriptionPrice.payment_method.in_(PAYMENT_METHODS),
            SubscriptionPrice.plan_type.in_(PLANS),
        ).limit(9))).all()
        stored = {(row.payment_method, row.plan_type): row for row in rows}
        prices = [_public_price(method, plan, stored.get((method, plan)))
                  for method in PAYMENT_METHODS for plan in PLANS]
    return {"prices": prices}


async def prepare_subscription_price(db, *, session_cookie, request, settings_obj):
    if not _enabled(settings_obj):
        raise CommandError("not_found", 404)
    if isinstance(request, (PrepareFxAuto, PrepareFxRate)):
        async with read_transaction(db):
            await _authenticate(db, session_cookie, settings_obj)
            current = await _fx_state(db)
            if not _fx_changed(request, current):
                raise CommandError("admin_pwa_fx_unchanged", 409)
            command_type = FxAutoCommand if request.kind == "fx_auto" else FxRateCommand
            command = command_type(**request.model_dump(), expected_hash=current["revision_hash"])
        return {"operation": command.operation(), "current": current}
    async with db.begin():
        await _authenticate(db, session_cookie, settings_obj)
        row = await _row(db, request.method, request.plan)
        current = _public_price(request.method, request.plan, row)
        command = SubscriptionPriceCommand(**request.model_dump(), expected_hash=_revision(row))
    return {"operation": command.operation(), "current": current}


async def _execute_fx(db, *, session_cookie, request, settings_obj):
    command_type = FxAutoCommand if request.kind == "fx_auto" else FxRateCommand
    command = command_type.model_validate(request.model_dump(exclude={"step_up_id"}))
    operation = command.operation()
    async with db.begin():
        if db.get_bind().dialect.name == "postgresql":
            await db.execute(text("SET LOCAL lock_timeout = '5000'"))
            await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        if not await consume_step_up_in_mutation(db, session_cookie=session_cookie,
                step_up_id=request.step_up_id, settings_obj=settings_obj, **operation):
            raise CommandError("admin_pwa_step_up_denied", 403)
        before = await _fx_state(db, lock=True)
        step = await db.get(AdminPwaStepUp, request.step_up_id)
        session = await db.get(AdminPwaSession, step.session_id, populate_existing=True)
        actor = await db.get(User, step.user_id, populate_existing=True)
        if (not _enabled(settings_obj) or actor is None or not await _authorized_pwa_owner(db, actor, settings_obj, now=datetime.now(timezone.utc), lock=True)
                or session is None or session.revoked_at is not None
                or min(_utc(step.expires_at), _utc(session.expires_at)) <= datetime.now(timezone.utc)):
            raise CommandError("admin_pwa_step_up_denied", 403)
        if command.expected_hash != before["revision_hash"]:
            raise CommandError("confirmation_changed", 409)
        if not _fx_changed(command, before):
            raise CommandError("admin_pwa_fx_unchanged", 409)
        service = SubscriptionCurrencyService(db)
        if command.kind == "fx_auto":
            await service.set_auto_rate_enabled(command.enabled)
        elif not await service.set_rate(command.code, Decimal(command.rate)):
            raise CommandError("admin_pwa_fx_rate_invalid", 400)
        after = await _fx_state(db)
        audit_id = str(uuid4())
        db.add(AdminPwaCommandAudit(id=audit_id, step_up_id=step.id,
            actor_user_id=actor.id, target_user_id=None, action=operation["action"],
            target=operation["target"], payload_hash=operation_digest(**operation),
            result_json=json.dumps({"kind": command.kind, "before": before, "after": after}, sort_keys=True)))
        await db.flush()
    return {"command_id": audit_id, "fx": after}


async def execute_subscription_price(db, *, session_cookie, request, settings_obj):
    if not _enabled(settings_obj):
        raise CommandError("not_found", 404)
    if isinstance(request, (ExecuteFxAuto, ExecuteFxRate)):
        return await _execute_fx(db, session_cookie=session_cookie, request=request, settings_obj=settings_obj)
    command = SubscriptionPriceCommand.model_validate(request.model_dump(exclude={"step_up_id"}))
    operation = command.operation()
    async with db.begin():
        if db.get_bind().dialect.name == "postgresql":
            await db.execute(text("SET LOCAL lock_timeout = '5000'"))
            await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        if not await consume_step_up_in_mutation(db, session_cookie=session_cookie,
                step_up_id=request.step_up_id, settings_obj=settings_obj, **operation):
            raise CommandError("admin_pwa_step_up_denied", 403)
        step = await db.get(AdminPwaStepUp, request.step_up_id)
        session = await db.get(AdminPwaSession, step.session_id)
        actor = await db.get(User, step.user_id)
        row = await _row(db, command.method, command.plan, lock=True)
        now = datetime.now(timezone.utc)
        if (not _enabled(settings_obj) or not await _authorized_pwa_owner(db, actor, settings_obj, now=now, lock=True)
                or min(_utc(step.expires_at), _utc(session.expires_at)) <= now):
            raise CommandError("admin_pwa_step_up_denied", 403)
        if _revision(row) != command.expected_hash:
            raise CommandError("confirmation_changed", 409)
        before = _public_price(command.method, command.plan, row)
        if command.method in ('alipay', 'wechat') and command.amount != before['amount']:
            # A new China price cannot go live until its exact base-price QR
            # has been staged and signed in the dedicated QR editor.
            for qr_scope, required_amount in (
                ('subscription', command.amount),
                ('subscription_20', int(round(command.amount * 0.8))),
            ):
                matching_qr = await db.scalar(select(PaymentQrCode.id).where(
                    PaymentQrCode.scope == qr_scope,
                    PaymentQrCode.payment_method == command.method,
                    PaymentQrCode.plan_type == command.plan,
                    PaymentQrCode.amount == required_amount,
                    PaymentQrCode.currency == '¥',
                ).limit(1))
                if matching_qr is None:
                    raise CommandError('payment_qr_required', 409)
            # Currently active campaigns must not lose their exact QR as a side
            # effect of changing a shared base price. Bound the query to matching
            # method/plan and keep the existing signed price transaction atomic.
            campaigns = (await db.scalars(select(DiscountCampaign).where(
                DiscountCampaign.is_active.is_(True),
                DiscountCampaign.ends_at > now,
                or_(DiscountCampaign.payment_method == command.method,
                    DiscountCampaign.payment_method.is_(None)),
                or_(DiscountCampaign.plan_type == command.plan,
                    DiscountCampaign.plan_type.is_(None)),
            ))).all()
            for campaign in campaigns:
                campaign_amount = int(round(command.amount * (100 - campaign.percent) / 100))
                campaign_qr = await db.scalar(select(PaymentQrCode.id).where(
                    PaymentQrCode.scope == PaymentQrCodeService.admin_campaign_scope(campaign.id),
                    PaymentQrCode.payment_method == command.method,
                    PaymentQrCode.plan_type == command.plan,
                    PaymentQrCode.amount == campaign_amount,
                    PaymentQrCode.currency == '¥',
                ).limit(1))
                if campaign_qr is None:
                    raise CommandError('payment_qr_required', 409)
        price = await SubscriptionPriceService(db).set_price(
            payment_method=command.method, plan_type=command.plan, amount=command.amount,
            updated_by_telegram_id=actor.telegram_id)
        if price is None:
            raise CommandError("invalid_subscription_price", 400)
        row = await _row(db, command.method, command.plan)
        after = _public_price(command.method, command.plan, row)
        audit_id = str(uuid4())
        db.add(AdminPwaCommandAudit(id=audit_id, step_up_id=step.id,
            actor_user_id=actor.id, target_user_id=None, action=operation["action"],
            target=operation["target"], payload_hash=operation_digest(**operation),
            result_json=json.dumps({"before": before, "after": after}, sort_keys=True)))
        await db.flush()
    return {"command_id": audit_id, "price": after}


def create_admin_pwa_subscription_prices_router(*, settings_obj, session_factory):
    router = APIRouter(tags=["admin-pwa-subscription-prices"])

    async def handle(request, task, validate):
        failure = _guard_post(request, settings_obj)
        if failure is not None:
            return failure
        cookie = request.cookies.get(ADMIN_PWA_COOKIE_NAME, "")
        if not cookie:
            return _reply(401, "admin_pwa_unauthorized")
        try:
            parsed = validate(await _body(request, 2048))
        except ValidationError:
            return _reply(400, "admin_pwa_invalid_payload")
        try:
            async with session_factory() as db:
                result = await task(db, session_cookie=cookie, settings_obj=settings_obj, request=parsed)
        except CommandError as exc:
            return _reply(exc.status, str(exc))
        except Exception:
            logger.error("Admin PWA subscription price command unavailable")
            return _reply(503, "admin_pwa_command_unavailable")
        return JSONResponse({"ok": True, **result}, headers=_PRIVATE_HEADERS)

    @router.post("/api/admin/v1/subscription-prices/read")
    async def read(request: Request):
        return await handle(request, read_subscription_prices, PriceReadRequest.model_validate)

    @router.post("/api/admin/v1/subscription-prices/prepare")
    async def prepare(request: Request):
        return await handle(request, prepare_subscription_price, _PREPARE.validate_python)

    @router.post("/api/admin/v1/subscription-prices/save")
    async def save(request: Request):
        return await handle(request, execute_subscription_price, _EXECUTE.validate_python)

    return router
