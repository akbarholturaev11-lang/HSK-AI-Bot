from __future__ import annotations

import secrets
from datetime import datetime
from typing import Any

from aiogram import Bot
from sqlalchemy import select

from app.db.models.conversion_funnel_event import ConversionFunnelEvent
from app.services.conversion_funnel_service import ConversionFunnelService
from app.services.account_identity import owner_clause
from app.services.desktop_auth_service import DesktopAuthService
from app.services.hsk30_unlock_service import HSK30_UNLOCK_PLAN_TYPE
from app.services.subscription_entry_analytics_service import (
    SubscriptionEntryAnalyticsService,
)
from app.services.pro_trial_service import ProTrialService
from app.services.subscription_miniapp_service import SubscriptionMiniAppService
from app.services.user_access_state_service import (
    UserAccessState,
    UserAccessStateService,
)


DESKTOP_SUBSCRIPTION_SOURCE = "desktop_subscription"
DESKTOP_SUBSCRIPTION_MODE = "subscription"
HSK30_UNLOCK_MODE = "hsk30_unlock"
DESKTOP_SUBSCRIPTION_STAGES = {
    "payment_instructions_viewed",
    "payment_receipt_selected",
}


class DesktopSubscriptionError(RuntimeError):
    def __init__(self, code: str, *, status_code: int):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


class DesktopSubscriptionService:
    """Bearer-authenticated adapter around the canonical checkout service.

    Prices, discounts, QR payloads, payment creation and admin delivery remain
    owned by ``SubscriptionMiniAppService``. This adapter only binds those
    operations to the user from a verified desktop session and applies the
    per-client read-only policy for active paid accounts.
    """

    def __init__(
        self,
        session,
        settings_obj,
        *,
        bot: Bot,
        source: str = DESKTOP_SUBSCRIPTION_SOURCE,
        allow_active_paid: bool = False,
    ):
        self.session = session
        self.settings = settings_obj
        self.bot = bot
        # Desktop is frozen and never gains a scoped discount (§6.3).
        self.checkout = SubscriptionMiniAppService(
            session, client="android" if source == "android_subscription" else None)
        self.source = source
        self.allow_active_paid = allow_active_paid

    async def _context(self, access_token: str):
        return await DesktopAuthService(
            self.session,
            self.settings,
        ).authenticate(access_token)

    @staticmethod
    def _checkout_mode(*, entry_source: str | None = None, plan_type: str | None = None) -> str:
        if plan_type == HSK30_UNLOCK_PLAN_TYPE:
            return HSK30_UNLOCK_MODE
        if str(entry_source or "").endswith(("hsk30_onboarding", "hsk30_settings")):
            return HSK30_UNLOCK_MODE
        return DESKTOP_SUBSCRIPTION_MODE

    @staticmethod
    def _expires_at(user) -> str | None:
        value = UserAccessStateService.as_utc(getattr(user, "end_date", None))
        if not isinstance(value, datetime):
            return None
        return value.isoformat().replace("+00:00", "Z")

    @classmethod
    def _access_payload(cls, user) -> dict[str, Any]:
        state = UserAccessStateService.classify(user)
        return {
            "state": state,
            "is_paid": state == UserAccessState.PAID,
            "expires_at": cls._expires_at(user),
        }

    @classmethod
    def _checkout_restriction(
        cls,
        user,
        *,
        allow_active_paid: bool = False,
    ) -> tuple[str, int] | None:
        state = UserAccessStateService.classify(user)
        if state == UserAccessState.PAID and not allow_active_paid:
            return "desktop_subscription_active", 409
        if state == UserAccessState.BLOCKED:
            return "desktop_subscription_blocked", 403
        return None

    def _ensure_checkout_allowed(self, user, *, mode: str = DESKTOP_SUBSCRIPTION_MODE) -> None:
        restriction = self._checkout_restriction(
            user,
            allow_active_paid=self.allow_active_paid,
        )
        if restriction:
            code, status_code = restriction
            raise DesktopSubscriptionError(code, status_code=status_code)

    @staticmethod
    def _service_error(result: dict[str, Any]) -> DesktopSubscriptionError:
        code = str(result.get("error") or "desktop_subscription_failed")
        status_by_code = {
            "access_start_first": 401,
            "user_blocked": 403,
            "payment_telegram_required": 409,
            "referral_telegram_required": 409,
            "payment_invalid_plan": 422,
            "invalid_screenshot": 422,
            "payment_details_missing": 503,
            "qr_not_ready": 503,
            "admin_notification_failed": 503,
            "hsk30_disabled": 403,
            "hsk30_unlock_payment_disabled": 403,
            "hsk30_already_unlocked": 409,
            "hsk30_subscription_active": 409,
            "payment_pending_other_product": 409,
        }
        return DesktopSubscriptionError(
            code,
            status_code=status_by_code.get(code, 400),
        )

    @classmethod
    def _checked_result(cls, result: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(result, dict) or result.get("ok") is not True:
            raise cls._service_error(result if isinstance(result, dict) else {})
        return result

    def _attempt_id(self) -> str:
        prefix = "android" if self.source == "android_subscription" else "desktop"
        return f"{prefix}-{secrets.token_urlsafe(18)}"

    async def _record_checkout_opened(
        self,
        *,
        user,
        attempt_id: str,
        entry_source: str | None = None,
    ) -> None:
        mode = self._checkout_mode(entry_source=entry_source)
        payload = {"attempt_id": attempt_id, "mode": mode}
        if self.source == "android_subscription":
            # Route-owned marker, as on Android Lava rows. Desktop rows are frozen.
            payload["transport"] = "android"
        # Stages answer 409 without this row: checked, retried once, never doubled.
        await ConversionFunnelService().record_checkout_opened(
            user=user,
            telegram_id=user.telegram_id,
            source=entry_source or self.source,
            payload=payload,
        )

    async def trial_status(self, access_token: str) -> dict[str, Any]:
        """7 kunlik bepul Pro taklif qilinadimi."""
        context = await self._context(access_token)
        verdict = await ProTrialService(self.session).eligibility(context.user)
        return {"ok": True, "trial": verdict}

    async def trial_start(self, access_token: str) -> dict[str, Any]:
        """Trialni boshlaydi. Qaror va cheklovlar SERVERDA — klient faqat
        so'raydi (bir hisob bir marta)."""
        context = await self._context(access_token)
        return await ProTrialService(self.session).start(
            context.user, source="desktop_trial", client="desktop"
        )

    async def overview(
        self,
        access_token: str,
        *,
        entry_source: str | None = None,
        provider_entry_id: int | None = None,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        mode = self._checkout_mode(entry_source=entry_source)
        result = self._checked_result(
            await self.checkout.overview(
                context.user,
                bot=self.bot,
                mode=mode,
            )
        )
        access = self._access_payload(context.user)
        restriction = self._checkout_restriction(
            context.user,
            allow_active_paid=self.allow_active_paid,
        )
        pending = result.get("pending_payment") is not None
        read_only_reason = restriction[0] if restriction else None
        if not read_only_reason and pending:
            read_only_reason = "desktop_subscription_pending"

        if restriction:
            # Never expose actionable prices/details for an account that this
            # adapter will refuse to charge.
            result["offer"] = None
            result["discount"] = None
            result["prices"] = {}
            result["card_prices"] = {}
            result["payment_details"] = ""
            result["payment_details_configured"] = False

        result.update(
            {
                "source": self.source,
                "mode": mode,
                "access": access,
                "checkout_allowed": read_only_reason is None,
                "read_only_reason": read_only_reason,
                "attempt_id": None,
            }
        )

        entries = SubscriptionEntryAnalyticsService(self.session)
        already_counted = (
            self.source == "android_subscription"
            and mode == DESKTOP_SUBSCRIPTION_MODE
            and provider_entry_id is not None
            and await entries.confirms_android_provider_entry(
                entry_id=provider_entry_id, user_id=context.user.id,
                source=entry_source or self.source,
            )
        )
        if not already_counted:
            await entries.record_entry(
                telegram_id=context.user.telegram_id,
                user=context.user,
                source=entry_source or self.source,
                mode=mode,
                # R3: route-owned Android namespace only; Desktop rows stay NULL (freeze).
                client="android" if self.source == "android_subscription" else None,
            )

        if result["checkout_allowed"]:
            attempt_id = self._attempt_id()
            result["attempt_id"] = attempt_id
            await self._record_checkout_opened(
                user=context.user,
                attempt_id=attempt_id,
                entry_source=entry_source,
            )
        return result

    async def start_discount(self, access_token: str) -> dict[str, Any]:
        context = await self._context(access_token)
        self._ensure_checkout_allowed(context.user)
        result = self._checked_result(
            await self.checkout.start_discount(
                context.user,
                bot=self.bot,
            )
        )
        result.update(
            {
                "source": self.source,
                "mode": DESKTOP_SUBSCRIPTION_MODE,
                "access": self._access_payload(context.user),
            }
        )
        return result

    async def quote(
        self,
        access_token: str,
        *,
        plan_type: str,
        payment_method: str,
        card_country: str | None,
        card_bank: str | None = None,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        mode = self._checkout_mode(plan_type=plan_type)
        self._ensure_checkout_allowed(context.user, mode=mode)
        if payment_method != "visa" and (card_country is not None or card_bank is not None):
            raise DesktopSubscriptionError(
                "desktop_subscription_request_invalid",
                status_code=422,
            )
        result = self._checked_result(
            await self.checkout.quote(
                telegram_id=context.user,
                plan_type=plan_type,
                payment_method=payment_method,
                card_country=card_country,
                card_bank=card_bank,
                bot=self.bot,
                mode=mode,
            )
        )
        result.update(
            {
                "source": self.source,
                "mode": mode,
                "access": self._access_payload(context.user),
            }
        )
        return result

    async def record_event(
        self,
        access_token: str,
        *,
        attempt_id: str,
        stage: str,
        plan_type: str,
        payment_method: str,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        mode = self._checkout_mode(plan_type=plan_type)
        self._ensure_checkout_allowed(context.user, mode=mode)
        if stage not in DESKTOP_SUBSCRIPTION_STAGES:
            raise DesktopSubscriptionError(
                "invalid_subscription_stage",
                status_code=422,
            )
        expected_prefix = "android-" if self.source == "android_subscription" else "desktop-"
        if not attempt_id.startswith(expected_prefix):
            raise DesktopSubscriptionError(
                "checkout_attempt_not_opened", status_code=409,
            )

        base_event = (
            await self.session.execute(
                select(ConversionFunnelEvent.id)
                .where(
                    owner_clause(ConversionFunnelEvent, context.user, telegram_column="telegram_id"),
                    ConversionFunnelEvent.event_name == "checkout_opened",
                    # Android checkout-open events use the originating section
                    # (for attribution), while follow-up stages use this
                    # adapter's source. The random attempt ID and user bind
                    # the stages together across those source labels.
                    ConversionFunnelEvent.payload_json.like(
                        f'%"attempt_id": "{attempt_id}"%'
                    ),
                    ConversionFunnelEvent.payload_json.not_like('%"stage":%'),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if not base_event:
            raise DesktopSubscriptionError(
                "checkout_attempt_not_opened",
                status_code=409,
            )

        recorded = await ConversionFunnelService().record(
            event_name="checkout_opened",
            user=context.user,
            telegram_id=context.user.telegram_id,
            source=self.source,
            payload={
                "attempt_id": attempt_id,
                "stage": stage,
                "plan_type": plan_type,
                "payment_method": payment_method,
                "mode": mode,
            },
        )
        return {
            "ok": bool(recorded),
            "source": self.source,
        }

    async def submit(
        self,
        access_token: str,
        *,
        plan_type: str,
        payment_method: str,
        card_country: str | None,
        screenshot_data_url: str,
        attempt_id: str | None = None,
        card_bank: str | None = None,
    ) -> dict[str, Any]:
        context = await self._context(access_token)
        mode = self._checkout_mode(plan_type=plan_type)
        self._ensure_checkout_allowed(context.user, mode=mode)
        if payment_method != "visa" and (card_country is not None or card_bank is not None):
            raise DesktopSubscriptionError(
                "desktop_subscription_request_invalid",
                status_code=422,
            )
        result = self._checked_result(
            await self.checkout.submit(
                telegram_id=context.user,
                plan_type=plan_type,
                payment_method=payment_method,
                card_country=card_country,
                card_bank=card_bank,
                screenshot_data_url=screenshot_data_url,
                bot=self.bot,
                mode=mode,
                source="android" if self.source == "android_subscription" else "desktop",
            )
        )
        result.update(
            {
                "source": self.source,
                "mode": mode,
                "access": self._access_payload(context.user),
            }
        )
        if result.get("payment_id") and not result.get("already_pending"):
            await ConversionFunnelService().record(
                event_name="payment_screenshot_submitted",
                user=context.user,
                telegram_id=context.user.telegram_id,
                source=self.source,
                payment_id=int(result["payment_id"]),
                payload={
                    "attempt_id": attempt_id,
                    "plan_type": plan_type,
                    "payment_method": payment_method,
                    "mode": mode,
                },
            )
        return result
