from datetime import datetime, timedelta, timezone
import re
from types import SimpleNamespace
from typing import Optional

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from sqlalchemy import func, select

from app.bot.utils.i18n import t
from app.config import settings
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.referral import Referral
from app.db.models.message import Message
from app.db.models.desktop import DesktopDevice
from app.db.models.user import User
from app.repositories.user_repo import UserRepository
from app.repositories.referral_repo import ReferralRepository, referral_owner_clause, referral_user_join
from app.services.account_identity import actual_telegram_id
from app.public_site.render import public_origin
from app.services.ai_usage_budget_service import AIUsageBudgetService, REFERRAL_TRIAL_PLAN_TYPE
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_access_service import CourseMiniAppAccessService
from app.services.discount_service import DiscountService
from app.services.learner_age import is_child
from app.services.referral_notify_service import ReferralNotifyService
from app.services.subscription_progress_service import SubscriptionProgressService


REFERRAL_START_PREFIX = "ref_"
DISCOUNT_PAYLOAD = re.compile(r"^r([ai])_([0-9a-f]{8})$")


def discount_platform_from_payload(payload: Optional[str]) -> str:
    match = DISCOUNT_PAYLOAD.fullmatch(str(payload or "").strip())
    if not match:
        return "unknown"
    return {"a": "android", "i": "ios"}[match.group(1)]


def normalize_referral_code(referral_code: Optional[str]) -> str:
    """Return the stored referral code behind a ``/start`` payload.

    Codes are bare hex (``secrets.token_hex(4)``), but the desktop and Android
    clients handed out ``?start=ref_<code>`` links for a while. Those links are
    already in circulation, so the prefix is tolerated here instead of leaving
    every invite sent from those clients unattributed.
    """

    code = str(referral_code or "").strip()
    match = DISCOUNT_PAYLOAD.fullmatch(code)
    if match:
        return match.group(2)
    if code.startswith(REFERRAL_START_PREFIX):
        code = code[len(REFERRAL_START_PREFIX):]
    return code


def _site_origin(settings_obj) -> str:
    known = getattr(settings_obj, "PUBLIC_SITE_URL", "") or getattr(settings_obj, "MINI_APP_BASE_URL", "")
    return public_origin(settings_obj if known else settings)


def public_apps_url(settings_obj, code: str, *, trial: bool = False) -> str:
    if not code:
        return ""
    suffix = "&mode=trial" if trial else ""
    return f"{_site_origin(settings_obj)}/apps?ref={code}{suffix}"


def public_friend_url(settings_obj, code: str) -> str:
    """The short address behind the friend link and QR; `app/api/friend_link.py`."""
    return f"{_site_origin(settings_obj)}/i/{code}" if code else ""


REFERRAL_TRIAL_REQUIRED_ACTIVE = 5
REFERRAL_TRIAL_ACCESS_DAYS = 3
REFERRAL_TRIAL_AI_BUDGET_USD = 2.0


class ReferralService:
    def __init__(self, session):
        self.session = session
        self.user_repo = UserRepository(session)
        self.referral_repo = ReferralRepository(session)
        self.referral_notify_service = ReferralNotifyService(session)
        self.subscription_progress_service = SubscriptionProgressService(session)

    def _as_utc(self, dt: datetime) -> datetime:
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    async def _ensure_trial_counter_started_at(
        self,
        referrer,
        fallback: Optional[datetime] = None,
    ) -> datetime:
        started_at = referrer.referral_trial_count_started_at
        if started_at:
            return started_at

        started_at = fallback or datetime.now(timezone.utc)
        referrer.referral_trial_count_started_at = started_at
        await self.session.flush()
        return started_at

    async def get_trial_activation_progress(self, referrer) -> int:
        if not referrer:
            return 0

        started_at = await self._ensure_trial_counter_started_at(referrer)
        count = await self.referral_repo.count_active_since(
            referrer_telegram_id=referrer,
            started_at=started_at,
        )
        return min(count, REFERRAL_TRIAL_REQUIRED_ACTIVE)

    async def build_trial_progress_text(self, referrer) -> tuple[str, str]:
        await self.user_repo.ensure_referral_code(referrer)
        active_count = await self.get_trial_activation_progress(referrer)
        joined_count = await self.referral_repo.count_by_referrer(referrer)
        referral_link = public_apps_url(settings, referrer.referral_code, trial=True)
        lang = referrer.language if referrer.language else "ru"
        return lang, t(
            "referral_invite_text",
            lang,
            link=referral_link,
            joined_count=joined_count,
            count=active_count,
            required=REFERRAL_TRIAL_REQUIRED_ACTIVE,
            days=REFERRAL_TRIAL_ACCESS_DAYS,
        )

    async def list_miniapp_referrals(
        self,
        referrer,
        *,
        timezone_offset_minutes: int | None = None,
        limit: int = 100,
    ) -> list[dict]:
        if not referrer:
            return []

        offset = max(-720, min(840, int(timezone_offset_minutes or 0)))
        day = CourseGamificationService._local_day(offset)
        week_start = CourseGamificationService._week_start(day)
        weekly = (
            select(
                CourseXpEvent.user_id.label("user_id"),
                func.sum(CourseXpEvent.xp).label("weekly_xp"),
            )
            .where(CourseXpEvent.week_start == week_start)
            .group_by(CourseXpEvent.user_id)
            .subquery()
        )
        max_items = max(1, min(200, int(limit or 100)))
        result = await self.session.execute(
            select(
                Referral.status,
                Referral.created_at,
                Referral.activated_at,
                User.id,
                User.telegram_id,
                User.full_name,
                User.username,
                CourseMiniAppProfile.display_name,
                CourseMiniAppProfile.avatar_key,
                User.status,
                User.payment_status,
                User.end_date,
                CourseMiniAppProfile.xp_total,
                CourseProgress.level,
                CourseProgress.completed_lessons_count,
                func.coalesce(weekly.c.weekly_xp, 0),
                User.child_until,
            )
            .join(User, referral_user_join("invited"))
            .outerjoin(CourseMiniAppProfile, CourseMiniAppProfile.user_id == User.id)
            .outerjoin(CourseProgress, CourseProgress.user_id == User.id)
            .outerjoin(weekly, weekly.c.user_id == User.id)
            .where(referral_owner_clause("referrer", referrer))
            .order_by(Referral.created_at.desc(), User.id.asc())
            .limit(max_items)
        )

        items = []
        for index, (
            ref_status,
            created_at,
            activated_at,
            user_id,
            telegram_id,
            full_name,
            username,
            profile_display_name,
            avatar_key,
            status,
            payment_status,
            end_date,
            xp_total,
            course_level,
            completed_lessons_count,
            weekly_xp,
            child_until,
        ) in enumerate(result.all(), 1):
            if is_child(child_until):
                username = None  # The name is known by the invitation; a chat with a child is not offered.
            items.append(
                {
                    "rank": index,
                    "name": str(profile_display_name or full_name or username or "HSK Student").strip()[:40],
                    "avatar_key": str(avatar_key or "").strip()[:32],
                    "telegram_id": int(telegram_id) if telegram_id else None,
                    "username": str(username or "").strip().lstrip("@")[:32],
                    "status": str(ref_status or "pending"),
                    "joined_at": created_at.isoformat() if created_at else "",
                    "activated_at": activated_at.isoformat() if activated_at else "",
                    "xp": int(weekly_xp or 0),
                    "league_points": int(weekly_xp or 0),
                    "total_xp": int(xp_total or 0),
                    "course_level": str(course_level or "").strip()[:32],
                    "completed_lessons": int(completed_lessons_count or 0),
                    "is_paid": CourseMiniAppAccessService.is_paid_user(
                        SimpleNamespace(status=status, payment_status=payment_status, end_date=end_date)
                    ),
                    "is_current_user": False,
                    "user_id": int(user_id),
                }
            )
        return items

    async def remember_trial_progress_message(
        self,
        referrer,
        chat_id: int,
        message_id: int,
    ) -> None:
        await self.user_repo.set_referral_trial_progress_message(
            referrer,
            chat_id=chat_id,
            message_id=message_id,
        )
        await self.session.commit()

    async def update_trial_progress_message(self, bot: Bot, referrer) -> None:
        chat_id = getattr(referrer, "referral_trial_progress_chat_id", None)
        message_id = getattr(referrer, "referral_trial_progress_message_id", None)
        if not chat_id or not message_id:
            return

        _, text = await self.build_trial_progress_text(referrer)
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                disable_web_page_preview=True,
                parse_mode="HTML",
            )
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return
            await self.user_repo.clear_referral_trial_progress_message(referrer)
        except TelegramForbiddenError:
            await self.user_repo.clear_referral_trial_progress_message(referrer)
        except Exception:
            return
        await self.session.commit()

    async def _grant_trial_access_if_ready(
        self,
        referrer,
        activated_at: Optional[datetime],
    ) -> bool:
        if not referrer:
            return False

        if referrer.payment_status == "approved":
            return False

        started_at = await self._ensure_trial_counter_started_at(
            referrer,
            fallback=activated_at,
        )
        active_count = await self.referral_repo.count_active_since(
            referrer_telegram_id=referrer,
            started_at=started_at,
        )
        if active_count < REFERRAL_TRIAL_REQUIRED_ACTIVE:
            return False

        now = datetime.now(timezone.utc)
        reward_end = now + timedelta(days=REFERRAL_TRIAL_ACCESS_DAYS)
        current_end = self._as_utc(referrer.end_date) if referrer.end_date else None
        if referrer.status == "active" and current_end and current_end > reward_end:
            reward_end = current_end

        referrer.status = "active"
        referrer.start_date = now
        referrer.end_date = reward_end
        referrer.questions_used = 0
        referrer.last_limit_reset_at = now
        referrer.daily_limit_offer_sent_at = None
        referrer.expiry_reminder_sent_at = None
        referrer.selected_plan_type = None
        referrer.pending_checkout_msg_id = None
        referrer.referral_trial_count_started_at = reward_end

        await AIUsageBudgetService(self.session).create_fixed_budget(
            telegram_id=referrer,
            plan_type=REFERRAL_TRIAL_PLAN_TYPE,
            amount=int(REFERRAL_TRIAL_AI_BUDGET_USD),
            currency="usd",
            total_budget_usd=REFERRAL_TRIAL_AI_BUDGET_USD,
            starts_at=now,
            ends_at=reward_end,
        )

        await self.session.flush()
        return True

    async def qualifying_question_count(self, user) -> int:
        # Native Assistant persists these user turns only after a successful
        # model answer. Procedural help, failed requests and replayed requests
        # never add another qualifying turn. Keep legacy quota counters intact.
        await self.session.flush()
        native_count = await self.session.scalar(select(func.count()).select_from(Message).where(
            Message.user_id == user.id, Message.role == "user",
            Message.conversation_id.is_not(None), Message.content_type.in_(("text", "image", "voice")),
        )) or 0
        return int(getattr(user, "questions_used", 0) or 0) + int(native_count)

    async def attach_referral_if_needed(
        self, invited_user_telegram_id, referral_code: Optional[str],
        bot: Optional[Bot] = None, *, commit: bool = True,
    ) -> None:
        if not referral_code:
            return
        invited_user = await self.user_repo.get_by_actor(invited_user_telegram_id)
        if not invited_user or invited_user.status == "blocked":
            return
        existing = await self.referral_repo.get_by_invited_user_telegram_id(invited_user)
        if invited_user.referrer_id or invited_user.referred_by_telegram_id or existing:
            if existing and commit:
                await self.activate_referral_if_eligible(bot, invited_user)
            return
        code = normalize_referral_code(referral_code)
        if not re.fullmatch(r"[0-9a-f]{8}", code):
            return
        referrer = await self.user_repo.get_by_referral_code(code)
        if not referrer or referrer.id == invited_user.id or referrer.status == "blocked":
            return
        await self.user_repo.set_referred_by(invited_user, referrer)
        await self.referral_repo.create(
            referrer_telegram_id=referrer, invited_user_telegram_id=invited_user,
            discount_platform=discount_platform_from_payload(referral_code),
        )
        if not commit:
            return
        await self.session.commit()
        if discount_platform_from_payload(referral_code) == "android":
            await self.qualify_android_discount_referral(invited_user)
        await self.activate_referral_if_eligible(bot, invited_user)
        if bot and actual_telegram_id(referrer):
            await self.update_trial_progress_message(bot, referrer)

    async def qualify_android_discount_referral(self, invited_user_telegram_id) -> bool:
        """Count an Android invite only after a verified native account session."""
        referral = await self.referral_repo.get_by_invited_user_telegram_id(
            invited_user_telegram_id, for_update=True,
        )
        if not referral or referral.discount_platform != "android":
            return False
        if referral.discount_qualified_at is not None:
            return False
        invited_user = await self.user_repo.get_by_actor(invited_user_telegram_id)
        if not invited_user or invited_user.status == "blocked":
            return False
        linked = await self.session.scalar(
            select(DesktopDevice.id)
            .where(DesktopDevice.user_id == invited_user.id)
            .where(DesktopDevice.platform == "android")
            .where(DesktopDevice.revoked_at.is_(None))
            .limit(1)
        )
        if not linked:
            return False
        referrer = await self.referral_repo.get_referrer(referral, lock=True)
        if not referrer or referrer.status == "blocked":
            return False
        referral.discount_qualified_at = datetime.now(timezone.utc)
        referral.counts_for_discount = True
        await DiscountService(self.session).sync_referral_discount_progress(referrer)
        await self.session.commit()
        return True

    async def activate_referral_if_eligible(
        self,
        bot: Optional[Bot],
        invited_user_telegram_id,
    ) -> None:
        referral = await self.referral_repo.get_by_invited_user_telegram_id(
            invited_user_telegram_id,
            for_update=True,
        )
        if not referral:
            return

        if referral.status == "active":
            return

        invited_user = await self.user_repo.get_by_actor(invited_user_telegram_id)
        if not invited_user or invited_user.status == "blocked":
            return

        if await self.qualifying_question_count(invited_user) < 2:
            return

        await self.referral_repo.activate(referral)

        referrer = await self.referral_repo.get_referrer(referral, lock=True)
        if not referrer or referrer.status == "blocked":
            await self.session.commit()
            return

        bonus_given_now = False

        if not referral.bonus_granted:
            await self.user_repo.add_bonus_questions(referrer, 5)
            referral.bonus_granted = True
            bonus_given_now = True

        if (
            referrer.discount_offer_started_at
            and referral.activated_at
            and self._as_utc(referral.activated_at)
            >= self._as_utc(referrer.discount_offer_started_at)
            and referral.discount_platform in {"ios", "legacy"}
            and referral.discount_qualified_at is None
        ):
            referral.discount_qualified_at = referral.activated_at
            referral.counts_for_discount = True
            await DiscountService(self.session).sync_referral_discount_progress(referrer)

        trial_activation_progress = await self.get_trial_activation_progress(referrer)
        trial_access_unlocked = await self._grant_trial_access_if_ready(
            referrer=referrer,
            activated_at=referral.activated_at,
        )

        await self.session.commit()
        if not bot or actual_telegram_id(referrer) is None:
            return

        await self.update_trial_progress_message(bot, referrer)

        if bonus_given_now and not referrer.discount_progress_message_id:
            await self.referral_notify_service.notify_bonus_received(
                bot=bot,
                referrer_user=referrer,
                count=trial_activation_progress,
                required=REFERRAL_TRIAL_REQUIRED_ACTIVE,
            )
        if trial_access_unlocked:
            await self.referral_notify_service.notify_trial_access_unlocked(
                bot=bot,
                referrer_user=referrer,
                days=REFERRAL_TRIAL_ACCESS_DAYS,
            )

        await self.subscription_progress_service.update_discount_progress_message(
            bot=bot,
            referrer_user=referrer,
        )
