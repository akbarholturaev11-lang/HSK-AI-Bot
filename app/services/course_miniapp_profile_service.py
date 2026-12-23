import json
from datetime import datetime, timezone

from sqlalchemy import select

from app.services.account_identity import owner_clause
from app.services.onboarding_goal_selection import (
    normalize_onboarding_goals, normalize_streak_target, read_onboarding_goals,
)

from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.user import User


DEFAULT_GOAL = "hsk_exam"
COURSE_GOALS = {"hsk_exam", "study_china", "work_china", "daily_communication", "travel"}
COURSE_DAILY_MINUTES = {5, 10, 15, 20, 30}
COURSE_START_MODES = {"lesson_1", "continue", "placement"}
COURSE_FOUNDATION_ID = "starter0_hsk1"
COURSE_FOUNDATION_VERSION = 1
# The study day Starter 0 counts as. XP is a finished course part's own amount.
FOUNDATION_ACTIVITY_TYPE = "foundation"
FOUNDATION_ACTIVITY_REF = f"foundation:{COURSE_FOUNDATION_ID}:v{COURSE_FOUNDATION_VERSION}"
FOUNDATION_XP = 20

# Onboardingdagi "nimaga ko'proq urg'u beraylik" javobi. Bu o'z-o'zini tashxis
# EMAS — reja qurishda boshlang'ich taxmin (prior) bo'lib, real natijalar
# to'plangach ta'siri so'nadi. "none" = "farqi yo'q", ya'ni prior umuman yo'q.
COURSE_PREFERRED_FOCUS = {"speaking", "listening", "vocabulary", "grammar", "none"}

# daily_minutes -> (kunlik reja task soni, kunlik XP maqsadi).
#
# XP miqdorlari mavjud koddan: dars qismi 20, xato takrori 5, skill drill 8,
# test/voice 10, kunning birinchi faoliyatiga +5 bonus.
#
# Reja — POL, maqsad — SHIFT: 1-2 tasklik rejalar maqsadni to'liq yopadi,
# 3-4 tasklikda maqsad biroz yuqori turadi (halqa avtomatik emas, intilishli).
# 30 daqiqa 4 task oladi, aks holda 20 daqiqadan farqlanmasdi.
COURSE_DAILY_TARGETS = {
    5: (1, 25),
    10: (2, 30),
    15: (2, 35),
    20: (3, 40),
    30: (4, 50),
}
_DEFAULT_DAILY_MINUTES = 10

# Foydalanuvchi maqsadni o'zi tanlaganda shu oraliqqa qisiladi.
DAILY_GOAL_XP_MIN = 10
DAILY_GOAL_XP_MAX = 500


class CourseMiniAppProfileService:
    def __init__(self, session):
        self.session = session

    async def get_or_create(self, user_id: int) -> CourseMiniAppProfile:
        user_result = await self.session.execute(
            select(User.id).where(User.id == user_id).with_for_update()
        )
        if user_result.scalar_one_or_none() is None:
            raise ValueError("Course Mini App user not found")

        result = await self.session.execute(
            select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == user_id)
        )
        profile = result.scalar_one_or_none()
        if profile:
            return profile

        profile = CourseMiniAppProfile(user_id=user_id)
        self.session.add(profile)
        await self.session.flush()
        return profile

    async def foundation_status(self, user) -> dict:
        """Return server-backed Starter 0 state without adding a new table."""
        learner_level = str(getattr(user, "level", "") or "").strip().lower()
        completed = False
        # Read by canonical user identity for native Google/Apple accounts;
        # owner_clause also honors unowned historical Telegram events.
        if user is not None:
            result = await self.session.execute(
                select(CourseMiniAppEvent.payload_json)
                .where(
                    owner_clause(CourseMiniAppEvent, user, telegram_column="telegram_id"),
                    CourseMiniAppEvent.event_name == "foundation_completed",
                )
            )
            for raw_payload in result.scalars().all():
                try:
                    event_payload = json.loads(raw_payload or "{}")
                    event_foundation_id = str(
                        event_payload.get("foundation_id") or COURSE_FOUNDATION_ID
                    ).strip()
                    raw_version = event_payload.get("foundation_version")
                    event_version = (
                        COURSE_FOUNDATION_VERSION
                        if str(raw_version or "").strip().lower() == "starter-0-v1"
                        else int(raw_version or 0)
                    )
                except (TypeError, ValueError, json.JSONDecodeError):
                    continue
                if (
                    event_foundation_id == COURSE_FOUNDATION_ID
                    and event_version == COURSE_FOUNDATION_VERSION
                ):
                    completed = True
                    break

        required = learner_level == "beginner"
        return {
            "id": COURSE_FOUNDATION_ID,
            "version": COURSE_FOUNDATION_VERSION,
            "required": required,
            "completed": completed,
            "status": "completed" if completed else "required" if required else "optional",
        }

    async def complete_foundation(
        self, user, *, foundation_id, foundation_version, speaking_bonus=False,
        event_id, source, session_id=None,
    ) -> dict:
        """One canonical completion for all clients; caller commits before ACK.

        Starter 0 is the first finished lesson of a learner who starts from
        zero, so its first completion also takes the ordinary award path: the
        study day, the streak and the day-1 moment are decided there, once.
        ``gamification`` in the answer is the same snapshot a lesson returns.
        """
        from app.repositories.user_repo import UserRepository
        from app.services.course_gamification_service import CourseGamificationService
        from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService

        if (foundation_id != COURSE_FOUNDATION_ID
                or type(foundation_version) is not int
                or foundation_version != COURSE_FOUNDATION_VERSION
                or not isinstance(event_id, str) or not 1 <= len(event_id.strip()) <= 120):
            return {"ok": False, "error": "foundation_invalid"}
        user = await UserRepository(self.session).get_by_user_id(user.id, lock=True)
        if user is None or user.status == "blocked":
            return {"ok": False, "error": "access_blocked"}
        status = await self.foundation_status(user)
        gamification = CourseGamificationService(self.session)
        if status["completed"]:
            # A lost answer or another device: nothing is credited again, but a
            # day-1 moment nobody has shown yet is still in the snapshot.
            return {"ok": True, "duplicate": True, "foundation": status,
                    "gamification": await gamification.snapshot(user, duplicate=True)}
        result = await CourseMiniAppAnalyticsService(self.session).record_server_event(
            event_name="foundation_completed", user_id=user.id,
            telegram_id=user.telegram_id, source=source, level="hsk1",
            session_id=session_id, dedupe_key=event_id.strip(),
            payload={"foundation_id": COURSE_FOUNDATION_ID,
                     "foundation_version": COURSE_FOUNDATION_VERSION,
                     "speaking_bonus": bool(speaking_bonus)},
        )
        if not result.get("ok"):
            return {"ok": False, "error": "foundation_save_failed"}
        status = await self.foundation_status(user)
        if not status["completed"]:
            return {"ok": False, "error": "foundation_save_failed"}
        snapshot = await gamification.award(
            user, activity_type=FOUNDATION_ACTIVITY_TYPE, activity_ref=FOUNDATION_ACTIVITY_REF,
            base_xp=FOUNDATION_XP, level="hsk1",
        )
        return {"ok": True, "duplicate": bool(result.get("duplicate")), "foundation": status,
                "gamification": snapshot}

    @staticmethod
    def normalize_preferred_focus(value) -> str | None:
        """Bo'sh/berilmagan qiymat -> None ("hali so'ralmagan"). Noma'lum -> xato.

        None va "none" farqi ataylab saqlanadi: birinchisi savol berilmaganini,
        ikkinchisi o'quvchi "farqi yo'q" deb javob berganini bildiradi. Reja
        uchun ikkalasi ham prior=0, lekin onboarding oqimi ularni ajratadi.
        """
        focus = str(value or "").strip().lower()
        if not focus:
            return None
        if focus not in COURSE_PREFERRED_FOCUS:
            raise ValueError("Unknown preferred focus")
        return focus

    @staticmethod
    def daily_plan_size(daily_minutes) -> int:
        """Kunlik rejadagi task soni. Noma'lum qiymat -> 10 daqiqalik default."""
        try:
            minutes = int(daily_minutes)
        except (TypeError, ValueError):
            minutes = _DEFAULT_DAILY_MINUTES
        size, _ = COURSE_DAILY_TARGETS.get(
            minutes, COURSE_DAILY_TARGETS[_DEFAULT_DAILY_MINUTES]
        )
        return size

    @classmethod
    def resolve_daily_goal_xp(cls, profile) -> int:
        """Kunlik XP maqsadi: foydalanuvchi tanlagani, bo'lmasa daqiqadan avto.

        Ilgari bu Mini App ichidagi oddiy JS o'zgaruvchi edi (`dailyGoal=50`) va
        hech qayerga saqlanmasdi — ilova qayta ochilganda tanlov yo'qolardi.
        """
        stored = getattr(profile, "daily_goal_xp", None)
        if stored:
            try:
                return cls.clamp_daily_goal_xp(stored)
            except (TypeError, ValueError):
                pass
        try:
            minutes = int(getattr(profile, "daily_minutes", None) or _DEFAULT_DAILY_MINUTES)
        except (TypeError, ValueError):
            minutes = _DEFAULT_DAILY_MINUTES
        _, goal_xp = COURSE_DAILY_TARGETS.get(
            minutes, COURSE_DAILY_TARGETS[_DEFAULT_DAILY_MINUTES]
        )
        return goal_xp

    @classmethod
    def study_setup(cls, profile, *, completed_parts: int = 0) -> dict:
        """Kunlik reja sozlamalari va "hali so'ralmagan savol bormi" bayrog'i.

        Kunlik vaqt va fokus onboardingda ATAYLAB so'ralmaydi: hali bir dars
        ham ko'rmagan o'quvchi ularga ma'noli javob bera olmaydi. Birinchi
        qism tugagach so'raladi.
        """
        try:
            completed = int(completed_parts or 0)
        except (TypeError, ValueError):
            completed = 0
        focus = getattr(profile, "preferred_focus", None)
        # Maqsad savoli onboardingga KEYIN qo'shildi. Undan oldin kelgan
        # o'quvchilarda `goal` bor, lekin u jadval defaulti — tanlov emas.
        # `goal_chosen_at` shu farqni beradi.
        goal_chosen = getattr(profile, "goal_chosen_at", None) is not None
        pending_goal = not goal_chosen and completed >= 1
        pending_focus = focus is None and completed >= 1
        return {
            "goal": getattr(profile, "goal", DEFAULT_GOAL),
            "goal_chosen": goal_chosen,
            "daily_minutes": getattr(profile, "daily_minutes", _DEFAULT_DAILY_MINUTES),
            "preferred_focus": focus,
            "daily_goal_xp": cls.resolve_daily_goal_xp(profile),
            "daily_goal_is_custom": getattr(profile, "daily_goal_xp", None) is not None,
            "streak_target_days": getattr(profile, "streak_target_days", None),
            "plan_size": cls.daily_plan_size(getattr(profile, "daily_minutes", None)),
            "pending_goal": pending_goal,
            "pending": pending_goal or pending_focus,
        }

    @staticmethod
    def clamp_daily_goal_xp(value) -> int:
        goal_xp = int(value)
        return max(DAILY_GOAL_XP_MIN, min(DAILY_GOAL_XP_MAX, goal_xp))

    async def set_daily_goal_xp(self, profile: CourseMiniAppProfile, value) -> int:
        """None -> avto rejimga qaytarish; son -> qisilgan holda saqlash."""
        if value is None:
            profile.daily_goal_xp = None
        else:
            profile.daily_goal_xp = self.clamp_daily_goal_xp(value)
        await self.session.flush()
        return self.resolve_daily_goal_xp(profile)

    @staticmethod
    def validate_preferences(*, goal: str, daily_minutes: int, start_mode: str) -> tuple[str, int, str]:
        goal = str(goal or "").strip().lower()
        start_mode = str(start_mode or "").strip().lower()
        try:
            daily_minutes = int(daily_minutes)
        except (TypeError, ValueError) as error:
            raise ValueError("daily_minutes must be one of 5, 10, 15, 20, 30") from error

        if goal not in COURSE_GOALS:
            raise ValueError("Unknown course goal")
        if daily_minutes not in COURSE_DAILY_MINUTES:
            raise ValueError("daily_minutes must be one of 5, 10, 15, 20, 30")
        if start_mode not in COURSE_START_MODES:
            raise ValueError("Unknown course start mode")
        return goal, daily_minutes, start_mode

    async def save_preferences(
        self,
        profile: CourseMiniAppProfile,
        *,
        goal: str,
        daily_minutes: int,
        start_mode: str,
        timezone_offset_minutes: int = 0,
        complete_onboarding: bool = False,
        preferred_focus=None,
        goal_explicit: bool = False,
        goals: list[str] | None = None,
        streak_target_days: int | None = None,
    ) -> CourseMiniAppProfile:
        goal, daily_minutes, start_mode = self.validate_preferences(
            goal=goal,
            daily_minutes=daily_minutes,
            start_mode=start_mode,
        )
        # Berilmagan bo'lsa mavjud qiymat saqlanadi — eski chaqiruvchilar
        # (bot onboarding oqimi) fokusni tasodifan tozalab yubormasin.
        focus = self.normalize_preferred_focus(preferred_focus)
        verified_goals = normalize_onboarding_goals(goals, primary_goal=goal)
        verified_target = normalize_streak_target(streak_target_days)
        timezone_offset_minutes = max(-720, min(840, int(timezone_offset_minutes or 0)))

        # A legacy scalar update must not leave a conflicting primary-first JSON.
        if verified_goals is not None:
            profile.goals_json = json.dumps(verified_goals, ensure_ascii=False)
        elif profile.goal != goal and getattr(profile, "goals_json", None):
            profile.goals_json = None
        if verified_target is not None:
            profile.streak_target_days = verified_target
        profile.goal = goal
        profile.daily_minutes = daily_minutes
        profile.start_mode = start_mode
        profile.timezone_offset_minutes = timezone_offset_minutes
        if focus is not None:
            profile.preferred_focus = focus
        # Faqat o'quvchi O'ZI tanlaganda belgilanadi. Bot oqimi default
        # maqsad bilan chaqirsa belgi qo'yilmaydi va savol keyin so'raladi.
        if goal_explicit and profile.goal_chosen_at is None:
            profile.goal_chosen_at = datetime.now(timezone.utc)
        if complete_onboarding and profile.onboarding_completed_at is None:
            profile.onboarding_completed_at = datetime.now(timezone.utc)
        await self.session.flush()
        return profile
