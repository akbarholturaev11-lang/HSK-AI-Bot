from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html import escape

from sqlalchemy import and_, func, select

from app.db.models.subscription_entry_event import SubscriptionEntryEvent
from app.db.models.user import User
from app.services.account_identity import actual_telegram_id


logger = logging.getLogger(__name__)
# R3: route-set clients of a subscription entry. Desktop rows keep NULL.
ENTRY_CLIENTS = frozenset({"telegram", "iphone_pwa", "android"})


@dataclass(frozen=True)
class SubscriptionSourceStats:
    source: str
    label: str
    total_all: int
    unique_all: int
    total_week: int
    unique_week: int


class SubscriptionEntryAnalyticsService:
    SOURCE_GROUP_LABELS = {
        "subscription_page": "Obuna sahifasi",
        "android_subscription": "Android -> Obuna",
        "android_onboarding_plan": "Android · Onboarding obuna tanlovi",
        "android_course_expired": "Android · Kurs obunasi tugagan",
        "android_course_limit": "Android · Kurs limiti",
        "android_course_icon": "Android · Kurs sarlavhasidagi toj",
        "android_course_lesson_limit": "Android · Dars ichidagi limit",
        "android_practice_limit": "Android · Mashq limiti",
        "android_practice_placement": "Android · Daraja testi limiti",
        "android_practice_mock": "Android · Test limiti",
        "android_practice_mistakes": "Android · Xatolar mashqi limiti",
        "android_recognition_limit": "Android · Ieroglif mashqi limiti",
        "android_pronunciation_limit": "Android · Talaffuz limiti",
        "android_voice_limit": "Android · Voice limiti",
        "android_story_limit": "Android · Lenta limiti",
        "desktop_subscription": "Desktop -> Obuna",
        "course_locked_lesson": "Qulflangan dars",
        "pronunciation_limit": "Talaffuz limiti",
        "voice_limit": "AI Voice limiti",
        "memorize_limit": "So'z yodlash limiti",
        "mistake_review_limit": "Xatolarni takrorlash limiti",
        "recognition_limit": "Rasm/ieroglif limiti",
        "test_limit": "Test limiti",
        "profile": "Profil",
        "broadcast": "Broadcast",
    }
    SOURCE_GROUP_ALIASES = {
        "subscription_page": {
            "subscription",
            "subscription_miniapp",
            "command_subscription",
            "menu_subscription",
            "subscription_open",
            "direct_subscription",
        },
        "android_subscription": {"android_subscription"},
        "desktop_subscription": {"desktop_subscription"},
        "course_locked_lesson": {"course_locked", "locked_lesson", "v3_locked_lesson"},
        "pronunciation_limit": {"pronunciation_limit", "pron_limit", "v3_pronunciation_limit"},
        "recognition_limit": {"recognition_limit", "v3_recognition_limit", "photo_limit", "image_limit"},
        "test_limit": {"test_limit", "v3_test_limit"},
        "voice_limit": {"voice_limit", "v3_voice_limit"},
        "memorize_limit": {"memorize_limit", "v3_memorize_limit"},
        "mistake_review_limit": {"mistake_review_limit", "v3_mistake_review"},
        "profile": {"profile", "profile_subscription", "v3_profile"},
        "broadcast": {"broadcast", "admin_broadcast", "admin_miniapp_broadcast"},
    }
    SOURCE_LABELS = {
        "command_subscription": "/subscription",
        "menu_subscription": "Menyu -> Obuna",
        "profile_subscription": "Profil -> Obuna",
        "subscription_open": "Obuna callback",
        "qa_limit": "QA limit",
        "qa_daily_limit": "QA kunlik limit",
        "voice_required": "Voice limit",
        "voice_translator": "Voice translator",
        "voice_transcribe": "Voice transcribe",
        "course_locked": "Kurs paywall",
        "course_expired": "Kurs obunasi tugagan",
        "course_trial_completed": "Kurs trial tugadi",
        "trial_soft_paywall": "Trial soft paywall",
        "study_miniapp": "Kurs Mini App",
        "v3_profile": "Course v3 — Profil",
        "v3_paywall": "Course v3 — Paywall",
        "v3_locked_lesson": "Course v3 — Qulflangan dars",
        "v3_lesson_icon": "Course v3 — Sarlavhadagi toj",
        "v3_level_up": "Course v3 — Daraja oshdi",
        "v3_ad": "Course v3 — Reklama",
        "v3_lesson_end_ad": "Course v3 — Dars yakuni reklamasi",
        "v3_qa_limit": "Course v3 — QA limit",
        "v3_voice_trial_used": "Course v3 — Voice trial tugadi",
        "v3_pronunciation_limit": "Course v3 — Talaffuz limiti",
        "v3_mistake_review": "Course v3 — Xatolar mashqi limiti",
        "v3_voice_limit": "Course v3 — AI Voice limiti",
        "v3_memorize_limit": "Course v3 — So'z yodlash limiti",
        "v3_recognition_limit": "Course v3 — Ieroglif limiti",
        "v3_test_limit": "Course v3 — Test limiti",
        "v3_story_limit": "Course v3 — Lenta limiti",
        "course_voice": "Kurs voice",
        "admin_discount": "Admin chegirma",
        "release_feedback_try": "Release feedback",
        "payment_rejected": "Rad to'lov qayta urinish",
        "photo_limit": "Foto limit",
        "daily_limit": "Daily limit",
        "required_channel_course": "Kanal checkpoint -> Kurs",
        "unknown": "Noma'lum",
    }

    def __init__(self, session):
        self.session = session

    @classmethod
    def normalize_source(cls, source: str | None) -> str:
        raw = str(source or "").strip().lower()
        if not raw:
            return "unknown"
        normalized = re.sub(r"[^a-z0-9_.:-]+", "_", raw).strip("_")
        return (normalized or "unknown")[:80]

    @classmethod
    def normalize_mode(cls, mode: str | None) -> str:
        raw = str(mode or "").strip().lower()
        normalized = re.sub(r"[^a-z0-9_.:-]+", "_", raw).strip("_")
        return (normalized or "subscription")[:40]

    @classmethod
    def source_label(cls, source: str) -> str:
        group_key = cls.source_group_key(source)
        if group_key in cls.SOURCE_GROUP_LABELS:
            return cls.SOURCE_GROUP_LABELS[group_key]
        if group_key in cls.SOURCE_LABELS:
            return cls.SOURCE_LABELS[group_key]
        return group_key.replace("_", " ").replace("miniapp", "Mini App").title()

    @classmethod
    def source_group_key(cls, source: str | None) -> str:
        normalized = cls.normalize_source(source)
        for group_key, aliases in cls.SOURCE_GROUP_ALIASES.items():
            if normalized in aliases:
                return group_key
        return normalized

    async def record_entry(
        self,
        *,
        telegram_id: int | None = None,
        user=None,
        source: str | None = None,
        mode: str | None = None,
        plan_type: str | None = None,
        payment_method: str | None = None,
        campaign_id: int | None = None,
        feedback_id: int | None = None,
        client: str | None = None,
        return_entry_id: bool = False,
    ) -> bool | int:
        """`client` is the calling route's own client (R3), never caller text;
        an unknown value is stored as NULL, so the row stays Overall-only."""
        user_id = getattr(user, "id", None)
        # The authenticated account owns this event; caller metadata cannot
        # replace its Telegram identity or attach a native entry to another user.
        telegram_id = actual_telegram_id(getattr(user, "telegram_id", telegram_id) if user is not None else telegram_id)
        if user_id is None and telegram_id is None:
            return False

        event = SubscriptionEntryEvent(
            user_id=user_id,
            telegram_id=telegram_id,
            source=self.normalize_source(source),
            mode=self.normalize_mode(mode),
            plan_type=(str(plan_type).strip()[:32] if plan_type else None),
            payment_method=(str(payment_method).strip()[:16] if payment_method else None),
            campaign_id=campaign_id,
            feedback_id=feedback_id,
            client=client if client in ENTRY_CLIENTS else None,
        )

        try:
            self.session.add(event)
            entry_id = None
            if return_entry_id:
                await self.session.flush()
                entry_id = event.id
            await self.session.commit()
            return entry_id if return_entry_id and entry_id is not None else True
        except Exception:
            logger.exception("Failed to record subscription entry event")
            try:
                await self.session.rollback()
            except Exception:
                logger.exception("Failed to rollback subscription entry event")
            return False

    async def confirms_android_provider_entry(
        self, *, entry_id: int, user_id: int, source: str,
    ) -> bool:
        """Verify a committed Android Lava opening for the same owner and source.

        This is advisory analytics, never checkout authorization.
        """
        try:
            async with self.session.begin_nested():
                found = await self.session.scalar(select(SubscriptionEntryEvent.id).where(
                    SubscriptionEntryEvent.id == entry_id,
                    SubscriptionEntryEvent.user_id == user_id,
                    SubscriptionEntryEvent.source == self.normalize_source(source),
                    SubscriptionEntryEvent.client == "android",
                    SubscriptionEntryEvent.mode == "subscription",
                    SubscriptionEntryEvent.payment_method == "lava",
                    SubscriptionEntryEvent.created_at >= datetime.now(timezone.utc) - timedelta(hours=24),
                ))
            return found is not None
        except Exception:
            logger.exception("Failed to verify Android subscription entry")
            return False

    async def _counts_by_source(self, *, since: datetime | None = None) -> dict[str, tuple[int, int]]:
        stmt = select(
            SubscriptionEntryEvent.source,
            SubscriptionEntryEvent.telegram_id,
            func.coalesce(SubscriptionEntryEvent.user_id, User.id).label("account_id"),
        ).select_from(SubscriptionEntryEvent).outerjoin(User, and_(
            SubscriptionEntryEvent.user_id.is_(None),
            User.telegram_id == SubscriptionEntryEvent.telegram_id,
        ))
        if since is not None:
            stmt = stmt.where(SubscriptionEntryEvent.created_at >= since)

        grouped: dict[str, dict] = {}
        for row in (await self.session.execute(stmt)).fetchall():
            group_key = self.source_group_key(str(row.source or "unknown"))
            bucket = grouped.setdefault(group_key, {"total": 0, "users": set()})
            bucket["total"] += 1
            account_id = getattr(row, "account_id", None)
            if account_id is not None:
                bucket["users"].add(("user", int(account_id)))
            elif row.telegram_id:
                bucket["users"].add(("telegram", int(row.telegram_id)))
        return {
            source: (int(data["total"]), len(data["users"]))
            for source, data in grouped.items()
        }

    async def source_stats(self, *, week_ago: datetime, limit: int = 8) -> list[SubscriptionSourceStats]:
        all_counts = await self._counts_by_source()
        week_counts = await self._counts_by_source(since=week_ago)
        sources = set(all_counts) | set(week_counts)

        rows = [
            SubscriptionSourceStats(
                source=source,
                label=self.source_label(source),
                total_all=all_counts.get(source, (0, 0))[0],
                unique_all=all_counts.get(source, (0, 0))[1],
                total_week=week_counts.get(source, (0, 0))[0],
                unique_week=week_counts.get(source, (0, 0))[1],
            )
            for source in sources
        ]
        rows.sort(
            key=lambda item: (
                item.unique_week,
                item.total_week,
                item.unique_all,
                item.total_all,
            ),
            reverse=True,
        )
        return rows[:limit]

    async def admin_text(self, *, week_ago: datetime, limit: int = 8) -> str:
        rows = await self.source_stats(week_ago=week_ago, limit=limit)
        lines = ["<b>💎 OBUNA MANBALARI</b>"]
        if not rows:
            lines.append("  hali yo'q")
            return "\n".join(lines)

        for row in rows:
            lines.append(
                f"  {escape(row.label)}: "
                f"user <b>{row.unique_all}</b>/<b>+{row.unique_week}</b> · "
                f"kirish <b>{row.total_all}</b>/<b>+{row.total_week}</b>"
            )
        return "\n".join(lines)
