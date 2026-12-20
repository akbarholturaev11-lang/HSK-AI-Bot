from typing import Optional
from datetime import datetime, timezone

from app.repositories.payment_repo import PaymentRepository
from app.repositories.user_repo import UserRepository
from app.services.payment_review_preview_service import PaymentReviewPreviewService
from app.services.discount_service import DiscountService
from app.services.subscription_price_service import SubscriptionPriceService


# Narxlarning YAGONA manbai — `SubscriptionPriceService`:
# `subscription_prices` jadvali, u bo'sh bo'lsa `DEFAULT_SUBSCRIPTION_PRICES`.
#
# Bu yerda ilgari `PLAN_PRICES` degan ikkinchi jadval bor edi va unda
# `3_months` umuman yo'q edi — ya'ni u jimgina `None` qaytarardi. Uchinchi
# nusxa `app/bot/handlers/subscription.py` da edi. Uchalasi ham bitta
# manbaga keltirildi.
DISCOUNT_PERCENT = 20


class PaymentService:
    def __init__(self, session):
        self.session = session
        self.payment_repo = PaymentRepository(session)
        self.user_repo = UserRepository(session)

    async def _queue_receipt_alert(self, payment):
        """Best-effort, transaction-bound Apple alert; NEVER block checkout."""
        from app.config import settings
        if not (settings.ADMIN_PWA_ENABLED and settings.ADMIN_PWA_PUSH_ENABLED):
            return
        import logging
        try:
            from app.admin_api.pwa_push_outbox import enqueue_automatic_alert
            # Savepoints isolate optional push infra failures from a real
            # payment receipt update/commit. No payload or amount is queued.
            async with self.session.begin_nested():
                await enqueue_automatic_alert(
                    self.session, settings_obj=settings, source="payment",
                    source_id=payment.id, now=datetime.now(timezone.utc))
        except Exception:
            logging.getLogger(__name__).warning("Optional admin payment push enqueue failed")

    async def get_plan_price_value(self, payment_method: str | None, plan_type: str):
        return await SubscriptionPriceService(self.session).get_price(payment_method, plan_type)

    def calculate_discounted_price(self, amount: int) -> int:
        discounted = amount * (100 - DISCOUNT_PERCENT) / 100
        return int(round(discounted))

    def calculate_percent_discounted_price(self, amount: int, percent: int) -> int:
        discounted = amount * (100 - percent) / 100
        return int(round(discounted))

    # Bot chat checkout: Telegram is the §6.3 client for these flows.
    async def get_checkout_info(
        self,
        user,
        plan_type: str,
        force_admin_discount: bool = False,
        admin_discount_campaign_id: Optional[int] = None,
        force_feedback_discount: bool = False,
        feedback_id: Optional[int] = None,
    ):
        price = await self.get_plan_price_value(user.payment_method, plan_type)
        if price is None:
            return None

        base_amount = price.amount
        currency = price.currency

        discount_service = DiscountService(self.session)
        if force_feedback_discount:
            discount = await discount_service.get_feedback_price_discount(
                user=user,
                feedback_id=feedback_id,
            )
        elif force_admin_discount:
            if admin_discount_campaign_id:
                discount = await discount_service.get_campaign_discount(
                    campaign_id=admin_discount_campaign_id,
                    user=user,
                    plan_type=plan_type,
                    payment_method=user.payment_method,
                    client="telegram",
                )
            else:
                discount = await discount_service.get_best_admin_discount(
                    user=user,
                    plan_type=plan_type,
                    payment_method=user.payment_method,
                    client="telegram",
                )
        else:
            discount = await discount_service.get_best_discount(
                user=user,
                plan_type=plan_type,
                payment_method=user.payment_method,
                client="telegram",
            )

        if force_feedback_discount and discount.source != "feedback_price_offer":
            return None
        if force_admin_discount and discount.source != "admin_campaign":
            return None

        discount_applied = discount.percent > 0
        final_amount = self.calculate_percent_discounted_price(base_amount, discount.percent) if discount_applied else base_amount

        return {
            "plan_type": plan_type,
            "base_amount": base_amount,
            "final_amount": final_amount,
            "currency": currency,
            "discount_applied": discount_applied,
            "discount_percent": discount.percent,
            "discount_source": discount.source,
            "discount_campaign_id": discount.campaign_id,
            "discount_title": discount.title,
            "discount_details": discount.details,
        }

    async def create_checkout_draft(
        self,
        telegram_id: int,
        plan_type: str,
        force_admin_discount: bool = False,
        admin_discount_campaign_id: Optional[int] = None,
        force_feedback_discount: bool = False,
        feedback_id: Optional[int] = None,
    ):
        user = await self.payment_repo.resolve_owner(telegram_id, lock=True)
        if not user:
            return None, None, "access_start_first"

        checkout_info = await self.get_checkout_info(
            user=user,
            plan_type=plan_type,
            force_admin_discount=force_admin_discount,
            admin_discount_campaign_id=admin_discount_campaign_id,
            force_feedback_discount=force_feedback_discount,
            feedback_id=feedback_id,
        )
        if not checkout_info:
            return None, None, "payment_invalid_plan"

        draft = await self.payment_repo.get_latest_draft_by_user(user)
        if draft:
            updated = await self.payment_repo.update_checkout(
                draft,
                actor=user,
                plan_type=plan_type,
                amount=checkout_info["final_amount"],
                currency=checkout_info["currency"],
                payment_method=user.payment_method,
                base_amount=checkout_info["base_amount"],
                payment_status="draft",
                discount_source=checkout_info["discount_source"],
                discount_percent=checkout_info["discount_percent"],
                discount_campaign_id=checkout_info["discount_campaign_id"],
                discount_title=checkout_info["discount_title"],
                discount_details=checkout_info["discount_details"],
            )
            if not updated:
                return None, None, "payment_already_reviewed"
            await self.session.commit()
            return draft, checkout_info, ""

        payment = await self.payment_repo.create(
            user_telegram_id=user,
            plan_type=plan_type,
            amount=checkout_info["final_amount"],
            currency=checkout_info["currency"],
            payment_status="draft",
            payment_method=user.payment_method,
            base_amount=checkout_info["base_amount"],
            discount_source=checkout_info["discount_source"],
            discount_percent=checkout_info["discount_percent"],
            discount_campaign_id=checkout_info["discount_campaign_id"],
            discount_title=checkout_info["discount_title"],
            discount_details=checkout_info["discount_details"],
        )
        await self.session.commit()
        return payment, checkout_info, ""

    async def create_pending_payment(
        self,
        telegram_id: int,
        plan_type: str,
        screenshot_file_id: Optional[str] = None,
        force_admin_discount: bool = False,
        admin_discount_campaign_id: Optional[int] = None,
    ):
        user = await self.payment_repo.resolve_owner(telegram_id, lock=True)
        if not user:
            return None, "access_start_first"

        checkout_info = await self.get_checkout_info(
            user=user,
            plan_type=plan_type,
            force_admin_discount=force_admin_discount,
            admin_discount_campaign_id=admin_discount_campaign_id,
        )
        if not checkout_info:
            return None, "payment_invalid_plan"

        payment = await self.payment_repo.create(
            user_telegram_id=user,
            plan_type=plan_type,
            amount=checkout_info["final_amount"],
            currency=checkout_info["currency"],
            screenshot_file_id=screenshot_file_id,
            payment_status="pending",
            payment_method=user.payment_method,
            base_amount=checkout_info["base_amount"],
            discount_source=checkout_info["discount_source"],
            discount_percent=checkout_info["discount_percent"],
            discount_campaign_id=checkout_info["discount_campaign_id"],
            discount_title=checkout_info["discount_title"],
            discount_details=checkout_info["discount_details"],
        )
        if screenshot_file_id:
            await PaymentReviewPreviewService(self.session).claim(user, payment)
            await self._queue_receipt_alert(payment)
        await self.session.commit()
        return payment, ""

    async def get_latest_pending_payment(
        self,
        telegram_id: int,
    ):
        return await self.payment_repo.get_latest_pending_by_user(telegram_id)

    async def attach_or_create_payment_screenshot(
        self,
        telegram_id: int,
        plan_type: str,
        screenshot_file_id: str,
    ):
        # Every writer, including bot resubmission and admin review, must lock
        # the canonical account before touching its payment row.
        user = await self.payment_repo.resolve_owner(telegram_id, lock=True)
        if user is None:
            return None, "access_start_first"
        draft_payment = await self.payment_repo.get_latest_draft_by_user(user)

        if draft_payment:
            checkout_info = await self.get_checkout_info(
                user=user,
                plan_type=plan_type,
                force_admin_discount=draft_payment.discount_source == "admin_campaign",
                admin_discount_campaign_id=draft_payment.discount_campaign_id,
                force_feedback_discount=draft_payment.discount_source == "feedback_price_offer",
            )
            if not checkout_info:
                return None, "payment_invalid_plan"
            updated = await self.payment_repo.update_checkout(
                draft_payment,
                actor=user,
                plan_type=plan_type,
                amount=checkout_info["final_amount"],
                currency=checkout_info["currency"],
                payment_method=user.payment_method,
                base_amount=checkout_info["base_amount"],
                payment_status="pending",
                screenshot_file_id=screenshot_file_id,
                discount_source=checkout_info["discount_source"],
                discount_percent=checkout_info["discount_percent"],
                discount_campaign_id=checkout_info["discount_campaign_id"],
                discount_title=checkout_info["discount_title"],
                discount_details=checkout_info["discount_details"],
            )
            if not updated:
                return None, "payment_already_reviewed"
            await PaymentReviewPreviewService(self.session).claim(user, draft_payment)
            await self._queue_receipt_alert(draft_payment)
            await self.session.commit()
            return draft_payment, "updated"

        pending_payment = await self.payment_repo.get_latest_pending_by_user(user)
        if pending_payment:
            updated = await self.payment_repo.update_screenshot(pending_payment, screenshot_file_id, actor=user)
            if not updated:
                return None, "payment_already_reviewed"
            await PaymentReviewPreviewService(self.session).claim(user, pending_payment)
            await self._queue_receipt_alert(pending_payment)
            await self.session.commit()
            return pending_payment, "updated"

        # The bot selected this plan before receiving the photo. A review
        # which won the account lock clears that selection; the delayed photo
        # must not silently become a new payment after the old one was reviewed.
        if user.selected_plan_type != plan_type:
            return None, "payment_already_reviewed"

        payment, error_key = await self.create_pending_payment(
            telegram_id=user,
            plan_type=plan_type,
            screenshot_file_id=screenshot_file_id,
        )
        if error_key:
            return None, error_key

        return payment, "created"
