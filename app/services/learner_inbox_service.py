"""Read-only account inbox projection shared by learner PWA and Android.

This never acknowledges transport delivery or changes payment/access state.
"""

from sqlalchemy import or_, select
from app.db.models.account_notice_delivery import AccountNoticeDelivery
from app.db.models.payment import Payment
from app.services.account_identity import owner_clause
from app.services.learner_pwa_push import ACCOUNT_RESTRICTION_KEY
from app.services.payment_notify_service import learner_rejection_reason
from app.services.subscription_currency_service import normalize_visa_price


# Notices scoped to one app (plan §5.3.2, §6.3). The other app never lists
# them; the filter is server-side, so older clients are covered too. A
# PWA-only row has status pwa_only; an Android-only row has reason android_only.
def _scoped_for(client):
    pwa_only = AccountNoticeDelivery.status == "pwa_only"
    android_only = AccountNoticeDelivery.reason == "android_only"
    if client == "pwa":
        return ~android_only
    if client == "android":
        return ~pwa_only
    return ~or_(pwa_only, android_only)


async def account_inbox(db, actor, client=None):
    rows = (await db.execute(
        select(AccountNoticeDelivery)
        .where(owner_clause(
            AccountNoticeDelivery, actor, telegram_column="telegram_id",
        ))
        .where(AccountNoticeDelivery.key != ACCOUNT_RESTRICTION_KEY, _scoped_for(client))
        .order_by(
            AccountNoticeDelivery.created_at.desc(),
            AccountNoticeDelivery.id.desc(),
        )
        .limit(20)
    )).scalars().all()
    notices = [
        {
            "id": row.id,
            "key": row.key,
            "title": row.title,
            "body": row.body,
            "action": row.action if row.action in {"subscription", "course"} else "course",
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in rows
    ]
    # Android/Telegram account notice rows are not a complete
    # record of browser checkout outcomes. Read the authoritative
    # reviewed payments separately, without changing delivery
    # acknowledgements, entitlements or exposing admin comments.
    reviews = (await db.execute(
        select(
            Payment.id, Payment.payment_status,
            Payment.plan_type, Payment.reviewed_at,
            Payment.payment_method, Payment.amount, Payment.currency,
            Payment.local_amount, Payment.local_currency,
            Payment.admin_comment, Payment.card_country,
        )
        .where(owner_clause(
            Payment, actor, telegram_column="user_telegram_id",
        ))
        .where(Payment.payment_status.in_(("approved", "rejected")))
        .where(Payment.reviewed_at.is_not(None))
        .order_by(Payment.reviewed_at.desc(), Payment.id.desc())
        .limit(10)
    )).all()
    language = str(actor.language or "ru")

    def review_view(row, status):
        # Read-only receipt summary. Free-text admin comments
        # stay hidden; only fixed coded reasons are localized.
        local = bool(row.local_amount and row.local_currency)
        _, currency = normalize_visa_price(
            0, str(row.local_currency if local else row.currency or ""),
        )
        return {
            "payment_id": int(row.id),
            "status": status,
            "plan_type": row.plan_type,
            "reviewed_at": row.reviewed_at.isoformat(),
            "payment_method": (
                row.payment_method
                if row.payment_method in {"visa", "alipay", "wechat"} else None
            ),
            "card_country": (
                row.card_country
                if row.payment_method == "visa"
                and row.card_country in {"tj", "uz", "ru", "other"} else None
            ),
            "amount": str(row.local_amount if local else row.amount),
            "currency": currency,
            "reason": (
                learner_rejection_reason(row.admin_comment, language)
                if status == "rejected" else None
            ),
        }

    payment_reviews = [
        review_view(review, review.payment_status) for review in reviews
    ]
    # A historical rejected receipt must not be presented as an
    # *active* failure after the learner submitted a new pending
    # receipt or an approval superseded it. Focus only the newest
    # submitted (not draft) transaction, scoped to this actor.
    latest = (await db.execute(
        select(
            Payment.id, Payment.payment_status,
            Payment.plan_type, Payment.reviewed_at,
            Payment.payment_method, Payment.amount, Payment.currency,
            Payment.local_amount, Payment.local_currency,
            Payment.admin_comment, Payment.card_country,
        )
        .where(owner_clause(
            Payment, actor, telegram_column="user_telegram_id",
        ))
        .where(Payment.payment_status.in_((
            "pending", "approved", "rejected",
        )))
        .order_by(Payment.submitted_at.desc(), Payment.id.desc())
        .limit(1)
    )).one_or_none()
    payment_action = (
        review_view(latest, "rejected")
        if latest is not None
        and latest.payment_status == "rejected"
        and latest.reviewed_at is not None
        else None
    )
    return {"ok": True, "notices": notices,
            "payment_reviews": payment_reviews, "payment_action": payment_action}
