from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import and_, func, or_, select

from app.config import settings
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.services.course_miniapp_access_service import CourseMiniAppAccessService
from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services import course_double_xp as double_xp
from app.services import course_streak_freeze as freezes
from app.services import course_streak_journey as journey
from app.services.learner_age import public_identity
from app.services import course_widget_looks as widget_looks
from app.services import study_time
from app.services.course_moments import (
    FIRST_GOALS, GOAL_CHOICES, claim_daily_goal_beat, comeback_moment, goal_bonus, lesson_clock, note_time_offer, pending_moment,
    plan_after_award, plan_earnback_done, plan_freeze_used, plan_milestone, record_run,
)


LEAGUES = (
    ("Bronze", 0, 500),
    ("Silver", 500, 1500),
    ("Gold", 1500, 3000),
    ("Sapphire", 3000, None),
)
# A finished lesson studied again. A day of repeats never gives more than one new lesson (20 XP).
REPEAT_TYPE, REPEAT_XP, REPEATS_A_DAY = "lesson_repeat", 5, 4
# The answer to a completion can be lost, and the client then sends it again: no repeat yet.
REPEAT_AFTER = timedelta(hours=1)


class CourseGamificationService:
    def __init__(self, session):
        self.session = session
        self.profiles = CourseMiniAppProfileService(session)

    @staticmethod
    def league_for_xp(xp_total: int) -> str:
        xp_total = max(0, int(xp_total or 0))
        return next(name for name, low, high in reversed(LEAGUES) if xp_total >= low)

    @staticmethod
    def _league_range(xp_total: int) -> tuple[int, int | None]:
        xp_total = max(0, int(xp_total or 0))
        return next((low, high) for _, low, high in reversed(LEAGUES) if xp_total >= low)

    @staticmethod
    def _local_day(offset_minutes: int, now: datetime | None = None) -> date:
        now = now or datetime.now(timezone.utc)
        return (now + timedelta(minutes=max(-720, min(840, int(offset_minutes or 0))))).date()

    @staticmethod
    def _week_start(day: date) -> date:
        return day - timedelta(days=day.weekday())

    @classmethod
    def _weekly_reset(cls, offset_minutes: int, now: datetime | None = None) -> tuple[str, int]:
        now_utc = now or datetime.now(timezone.utc)
        offset = timedelta(minutes=max(-720, min(840, int(offset_minutes or 0))))
        local_now = now_utc + offset
        next_reset_day = cls._week_start(local_now.date()) + timedelta(days=7)
        next_reset_utc = datetime.combine(
            next_reset_day,
            datetime.min.time(),
            tzinfo=timezone.utc,
        ) - offset
        return next_reset_utc.isoformat(), max(0, int((next_reset_utc - now_utc).total_seconds()))

    @staticmethod
    def next_streak(last_activity_date: date | None, current_streak: int, day: date) -> tuple[int, bool]:
        if last_activity_date == day:
            return max(1, int(current_streak or 0)), False
        if last_activity_date == day - timedelta(days=1):
            return max(1, int(current_streak or 0) + 1), True
        return 1, True

    @staticmethod
    def visible_streak(profile, day: date) -> int:
        """ALR-06: the streak the learner sees on their local ``day``.

        The one rule for the learner snapshot and the admin views: the stored
        streak counts only while yesterday or today was a study day, or while
        the freeze reserve covers the gap (ALR-05).
        """
        if profile is None:
            return 0
        if (profile.last_activity_date not in {day, day - timedelta(days=1)}
                and not freezes.coverable_gap(profile, day)):
            return 0
        return int(profile.current_streak or 0)

    @classmethod
    def visible_streak_now(cls, profile, now: datetime | None = None) -> int:
        """``visible_streak`` on the learner's current local day."""
        if profile is None:
            return 0
        return cls.visible_streak(profile, cls._local_day(profile.timezone_offset_minutes, now))

    @classmethod
    async def visible_streaks_for_users(cls, session, user_ids, *, now: datetime) -> dict[int, int]:
        """Read visible course streaks in one query; never create missing profiles."""
        ids = [int(value) for value in user_ids if value]
        if not ids:
            return {}
        profiles = (
            await session.execute(
                select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id.in_(ids))
            )
        ).scalars().all()
        return {
            int(profile.user_id): cls.visible_streak_now(profile, now)
            for profile in profiles
        }

    async def record_run(self, user, snapshot: dict, reported: object) -> None:
        """Keep the lesson's run of correct answers beside its award. No XP."""
        if snapshot.get("duplicate"):
            return
        profile = await self.profiles.get_or_create(user.id)
        kept = record_run(profile, date.fromisoformat(snapshot["local_date"]), reported)
        if kept:
            snapshot["run"] = kept

    async def award(
        self,
        user,
        *,
        activity_type: str,
        activity_ref: str,
        base_xp: int,
        level: str | None = None,
    ) -> dict:
        activity_type = str(activity_type or "").strip().lower()[:32]
        activity_ref = str(activity_ref or "").strip()[:120]
        if not activity_type or not activity_ref:
            raise ValueError("Gamification activity type and ref are required")
        profile = await self.profiles.get_or_create(user.id)
        existing_result = await self.session.execute(
            select(CourseXpEvent).where(
                CourseXpEvent.user_id == user.id,
                CourseXpEvent.activity_ref == activity_ref,
            )
        )
        existing = existing_result.scalar_one_or_none()
        if existing:
            return await self.snapshot(user, profile=profile, awarded_xp=0, duplicate=True)

        day = self._local_day(profile.timezone_offset_minutes)
        # get_or_create holds this learner's row lock. Move the snapshot's
        # daily aggregate here, so a beat can share the normal profile write.
        daily_before = await self._daily_xp(user.id, day)
        first_lesson = await double_xp.before_award(self.session, user.id, activity_type, day)
        previous_streak = int(profile.current_streak or 0)
        previous_activity_date = profile.last_activity_date
        # ALR-33/34/35: closed, every line below behaves as before.
        journey_open = journey.is_open(settings, user.id)
        lesson = activity_type in journey.LESSON_TYPES
        # The lesson that brings a learner back after a long pause, and the ten minutes after it.
        if journey_open:
            journey.came_back(profile, day)
        comeback_boost = journey_open and journey.boosted(profile, day, activity_type=activity_type)
        # ALR-05: freezes cover the missed days only when the reserve covers
        # them all; the streak then resumes as if yesterday was kept.
        frozen_days = freezes.use_freezes(profile, day)
        resumed_from = day - timedelta(days=1) if frozen_days else previous_activity_date
        streak, first_activity_today = self.next_streak(
            resumed_from,
            profile.current_streak,
            day,
        )
        streak_reset = bool(
            first_activity_today
            and previous_streak > 0
            and resumed_from is not None
            and resumed_from not in {day, day - timedelta(days=1)}
        )
        if streak_reset:
            freezes.record_break(profile, previous_streak=previous_streak,
                                 previous_activity_date=previous_activity_date)
        can_win_back = bool(journey_open and streak_reset and journey.broke(
            settings, profile, day, lost=previous_streak))
        streak_bonus = 5 if first_activity_today else 0
        study_xp = max(1, min(200, int(base_xp or 0)))
        # Yesterday's lesson makes the first lesson of today count twice.
        # A lesson is never counted more than twice.
        extra_type, extra_ref = double_xp.ACTIVITY_TYPE, double_xp.reward_ref(day)
        if comeback_boost and first_lesson != double_xp.READY:
            extra_type, extra_ref = journey.BOOST_TYPE, journey.boost_ref(activity_ref)
        extra_xp = study_xp if comeback_boost or first_lesson == double_xp.READY else 0
        awarded_xp = study_xp + streak_bonus
        profile.xp_total = int(profile.xp_total or 0) + awarded_xp + extra_xp
        profile.current_streak = streak
        previous_longest = int(profile.longest_streak or 0)
        profile.longest_streak = max(int(profile.longest_streak or 0), streak)
        profile.last_activity_date = day
        # ALR-33: the lost streak comes back with the last lesson it needs.
        won_back = freezes.count_earnback(profile, day, lesson=lesson) if journey_open else None
        restored = bool(won_back and won_back["completed"])
        if restored:
            streak = won_back["streak"]
        # ALR-16: only this transition knows that a streak just (re)started.
        now = study_time.local_now(profile.timezone_offset_minutes)
        plan_after_award(profile, day=day, streak=streak, previous_streak=previous_streak,
                         previous_activity_date=resumed_from,
                         first_activity_today=first_activity_today, clock=study_time.offered_clock(now),
                         choices=FIRST_GOALS if journey_open else GOAL_CHOICES, ask=not can_win_back)
        # ALR-22: each streak day opens the next widget panda scene, a special lesson its own one.
        widget_looks.unlock_on_award(profile, day=day, streak=streak, previous_longest=previous_longest,
                                     previous_activity_date=resumed_from,
                                     first_activity_today=first_activity_today,
                                     hour=now.hour, after_freeze=bool(frozen_days))
        freeze_earned = (freezes.earn_for_streak(profile, streak=streak, first_activity_today=first_activity_today)
                         or freezes.starter(profile, first_activity_today=first_activity_today))
        plan_freeze_used(profile, day=day, streak=streak, days=len(frozen_days),
                         remaining=freezes.reserve(profile))
        event = CourseXpEvent(
            user_id=user.id,
            activity_type=activity_type,
            activity_ref=activity_ref,
            xp=awarded_xp,
            activity_date=day,
            week_start=self._week_start(day),
        )
        self.session.add(event)
        if extra_xp:
            self.session.add(CourseXpEvent(
                user_id=user.id, activity_type=extra_type, activity_ref=extra_ref,
                xp=extra_xp, activity_date=day, week_start=self._week_start(day)))
        daily_xp = daily_before + awarded_xp + extra_xp
        beat = self.daily_goal_crossed(profile, daily_xp=daily_xp, earned=awarded_xp + extra_xp)
        if beat and not claim_daily_goal_beat(profile, day):
            beat = None
        await self.session.flush()
        # ALR-17: reaching the chosen streak goal credits its promised XP once.
        goal_xp = 0
        bonus = goal_bonus(profile, day=day, streak=streak, first_activity_today=first_activity_today,
                           restored_from=won_back["lost"] if restored else None)
        if bonus is not None:
            bonus_ref, bonus_xp = bonus
            taken = await self.session.execute(select(CourseXpEvent.id).where(
                CourseXpEvent.user_id == user.id, CourseXpEvent.activity_ref == bonus_ref))
            if taken.scalar_one_or_none() is None:
                goal_xp = bonus_xp
                profile.xp_total = int(profile.xp_total or 0) + goal_xp
                daily_xp += goal_xp
                # Include all the XP from this award, even if the base award
                # alone crossed the goal. Otherwise the bonus can cross it.
                if beat:
                    beat["xp"] = daily_xp
                else:
                    beat = self.daily_goal_crossed(profile, daily_xp=daily_xp, earned=goal_xp)
                    if beat and not claim_daily_goal_beat(profile, day):
                        beat = None
                self.session.add(CourseXpEvent(
                    user_id=user.id, activity_type="streak_goal", activity_ref=bonus_ref, xp=goal_xp,
                    activity_date=day, week_start=self._week_start(day)))
                await self.session.flush()
        if restored:
            plan_earnback_done(profile, day=day, streak=streak, lost=won_back["lost"], returned=won_back["returned"])
        # ALR-18: the goal reached (only when its XP was credited now) or a new record.
        plan_milestone(profile, day=day, streak=streak, previous_longest=previous_longest,
                       first_activity_today=first_activity_today,
                       goal_days=int(bonus[0].rsplit(":", 1)[1]) if goal_xp else None, goal_xp=goal_xp,
                       ladder=journey_open, restored=restored)

        analytics = CourseMiniAppAnalyticsService(self.session)
        shared = {
            "telegram_id": user.telegram_id,
            "user_id": user.id,
            "level": level,
            "dedupe_key": activity_ref,
        }
        await analytics.record_server_event(
            event_name="xp_earned",
            payload={"activity_type": activity_type, "xp": awarded_xp, "streak_bonus": streak_bonus},
            **shared,
        )
        await analytics.record_server_event(
            event_name="league_points_earned",
            payload={"activity_type": activity_type, "xp": awarded_xp},
            **shared,
        )
        for kind, xp, ref in (("streak_goal", goal_xp, bonus[0] if bonus else None),
                              (extra_type, extra_xp, extra_ref)):
            if xp:
                await analytics.record_server_event(
                    event_name="xp_earned",
                    payload={"activity_type": kind, "xp": xp, "streak_bonus": 0},
                    **{**shared, "dedupe_key": ref},
                )
        if first_activity_today:
            await analytics.record_server_event(
                event_name="streak_updated",
                payload={"streak": streak, "activity_date": day.isoformat()},
                **shared,
            )
        snapshot = await self.snapshot(
            user,
            profile=profile,
            awarded_xp=awarded_xp + extra_xp + goal_xp,
            duplicate=False,
            streak_updated=first_activity_today,
            previous_streak=previous_streak,
            streak_reset=streak_reset,
            activity_date=day,
            award_daily_xp=daily_xp,
        )
        snapshot["goal_xp"] = goal_xp
        snapshot["freeze_used"] = len(frozen_days)
        snapshot["freeze_earned"] = freeze_earned
        # ALR-21: the award that first takes today's XP to the daily goal.
        snapshot["daily_goal_reached"] = beat
        if first_lesson or comeback_boost:
            # What the second half gave today; the first lesson of a day opened tomorrow's.
            snapshot["double_xp"] = {"xp": extra_xp, "tomorrow": bool(first_lesson)}
        if won_back:
            # The step after a lesson that counted towards the lost streak.
            snapshot["streak_journey"]["counted"] = won_back["counted"]
        return snapshot

    async def award_repeat(self, user, *, level: str, lesson_order: int) -> dict:
        """A completion of a lesson that is already finished.

        Studied again on a later day it is study like any other: it keeps the streak and
        gives a little XP, once a day for each lesson. The same completion sent twice, and
        what is over the day's limit, only gets the current state (``duplicate``).
        """
        profile = await self.profiles.get_or_create(user.id)
        day, part = self._local_day(profile.timezone_offset_minutes), f"v3-part:{level}:{lesson_order}"
        rows = (await self.session.execute(select(
            CourseXpEvent.activity_type, CourseXpEvent.activity_date, CourseXpEvent.created_at,
        ).where(CourseXpEvent.user_id == user.id, or_(
            CourseXpEvent.activity_ref == f"{part}:complete",
            and_(CourseXpEvent.activity_type == REPEAT_TYPE, CourseXpEvent.activity_date == day),
        )))).all()
        repeats = sum(kind == REPEAT_TYPE for kind, _, _ in rows)
        recent = datetime.now(timezone.utc) - REPEAT_AFTER
        just_finished = any(kind != REPEAT_TYPE and (
            finished == day or (at if at.tzinfo else at.replace(tzinfo=timezone.utc)) > recent)
            for kind, finished, at in rows)
        if just_finished or repeats >= REPEATS_A_DAY:
            return await self.snapshot(user, profile=profile, duplicate=True)
        return await self.award(user, activity_type=REPEAT_TYPE, base_xp=REPEAT_XP, level=level,
                                activity_ref=f"{part}:repeat:{day.isoformat()}")

    async def grant_bonus(self, user, profile, *, activity_type: str, activity_ref: str, xp: int, day: date) -> None:
        """Record a reward that is not study: it never starts, keeps or resumes a
        streak. The caller holds the learner's row lock and has checked the ref."""
        profile.xp_total = int(profile.xp_total or 0) + xp
        self.session.add(CourseXpEvent(
            user_id=user.id, activity_type=activity_type, activity_ref=activity_ref, xp=xp,
            activity_date=day, week_start=self._week_start(day)))
        await self.session.flush()
        if not xp:
            return
        analytics = CourseMiniAppAnalyticsService(self.session)
        for event_name, extra in (("xp_earned", {"streak_bonus": 0}), ("league_points_earned", {})):
            await analytics.record_server_event(
                event_name=event_name, telegram_id=user.telegram_id, user_id=user.id, level=None,
                dedupe_key=activity_ref, payload={"activity_type": activity_type, "xp": xp, **extra})

    @staticmethod
    def daily_goal_crossed(profile, *, daily_xp: int, earned: int) -> dict | None:
        """ALR-21: ``{goal, xp}`` when this award took today's XP from below the
        learner's daily goal to the goal or above; ``None`` otherwise.

        The caller claims the day separately because the learner can change
        the goal after crossing it. A duplicate award never reaches here.
        """
        goal = CourseMiniAppProfileService.resolve_daily_goal_xp(profile)
        if goal <= 0 or earned <= 0:
            return None
        before = daily_xp - earned
        if before < goal <= daily_xp:
            return {"goal": goal, "xp": daily_xp}
        return None

    async def _daily_xp(self, user_id: int, day: date) -> int:
        result = await self.session.execute(
            select(func.coalesce(func.sum(CourseXpEvent.xp), 0)).where(
                CourseXpEvent.user_id == user_id,
                CourseXpEvent.activity_date == day,
            )
        )
        return int(result.scalar_one() or 0)

    async def snapshot(
        self,
        user,
        *,
        profile: CourseMiniAppProfile | None = None,
        awarded_xp: int = 0,
        duplicate: bool = False,
        streak_updated: bool = False,
        previous_streak: int | None = None,
        streak_reset: bool = False,
        activity_date: date | None = None,
        award_daily_xp: int | None = None,
    ) -> dict:
        profile = profile or await self.profiles.get_or_create(user.id)
        day = activity_date or self._local_day(profile.timezone_offset_minutes)
        week_start = self._week_start(day)
        weekly_result = await self.session.execute(
            select(func.coalesce(func.sum(CourseXpEvent.xp), 0)).where(
                CourseXpEvent.user_id == user.id,
                CourseXpEvent.week_start == week_start,
            )
        )
        weekly_xp = int(weekly_result.scalar_one() or 0)
        daily_xp = award_daily_xp if award_daily_xp is not None else await self._daily_xp(user.id, day)
        # One read for the week strip and the five-day home calendar, which can
        # cross the week start. An event's week_start is always its day's week.
        recent_from = day - timedelta(days=freezes.RECENT_DAYS - 1)
        activity_days_result = await self.session.execute(
            select(CourseXpEvent.activity_date)
            .where(
                CourseXpEvent.user_id == user.id,
                or_(
                    CourseXpEvent.week_start == week_start,
                    CourseXpEvent.activity_date.between(recent_from, day),
                ),
                # A chest can be opened on a day without study.
                CourseXpEvent.activity_type.not_in(journey.NOT_STUDY),
            )
            .distinct()
            .order_by(CourseXpEvent.activity_date)
        )
        activity_days = [value for value in activity_days_result.scalars().all() if isinstance(value, date)]
        week_activity_dates = [
            value.isoformat() for value in activity_days if self._week_start(value) == week_start
        ]
        recent_studied = {value for value in activity_days if recent_from <= value <= day}
        last_activity_date = profile.last_activity_date
        display_streak = self.visible_streak(profile, day)
        chest_progress = int(profile.xp_total or 0) % 100
        # ALR-10: each hundred of XP earns one chest, and it waits for the learner.
        chest_ready = freezes.chest_ready(profile, profile.xp_total)
        weekly_reset_at, weekly_reset_seconds = self._weekly_reset(profile.timezone_offset_minutes)
        return {
            "xp": int(profile.xp_total or 0),
            "awarded_xp": int(awarded_xp or 0),
            "duplicate": bool(duplicate),
            "streak": display_streak,
            "longest_streak": int(profile.longest_streak or 0),
            "previous_streak": int(
                (profile.current_streak if previous_streak is None else previous_streak) or 0
            ),
            "streak_updated": bool(streak_updated),
            "streak_reset": bool(streak_reset),
            "activity_date": activity_date.isoformat() if activity_date else None,
            "last_activity_date": last_activity_date.isoformat() if last_activity_date else None,
            "local_date": day.isoformat(),
            "week_start": week_start.isoformat(),
            "week_activity_dates": week_activity_dates,
            # Home presence: the five-day widget calendar, which crosses week starts.
            "recent_days": freezes.recent_days(profile, day, recent_studied),
            "league": self.league_for_xp(profile.xp_total),
            "weekly_xp": weekly_xp,
            "daily_xp": daily_xp,
            "league_points": weekly_xp,
            "weekly_reset_day": "monday",
            "weekly_reset_at": weekly_reset_at,
            "weekly_reset_seconds": weekly_reset_seconds,
            # ALR-15: at most one once-only moment, for today only.
            "moment": await self._moment(user, profile, day),
            # ALR-33/34/35: ``None`` while it is closed for this learner.
            "streak_journey": (journey.view(profile, day, streak=display_streak)
                               if journey.is_open(settings, user.id) else None),
            # ALR-05: the freeze reserve, this week's covered days, the Pro repair.
            **freezes.snapshot_fields(profile, day, week_start, is_pro=self._is_pro(user)),
            # ALR-22: the widget's unlocked panda looks and its special state.
            **widget_looks.snapshot_fields(profile, day, display_streak=display_streak),
            "reward_chest": {
                "ready": chest_ready,
                "progress": chest_progress,
                "next_xp": (0 if chest_ready
                            else (freezes.CHEST_AT - chest_progress) % 100 or 100),
            },
        }

    async def _moment(self, user, profile, day: date) -> dict | None:
        """Today's pending moment; ALR-31 adds the study time the ignition may offer."""
        moment = pending_moment(profile, day)
        if (moment is None and journey.is_open(settings, user.id)
                and journey.is_comeback_day(profile, day) and profile.last_activity_date != day):
            return comeback_moment(profile, day)
        if moment is None or moment["kind"] != "ignite":
            return moment
        offer = await study_time.offer(self.session, user, profile, clock=lesson_clock(profile))
        note_time_offer(profile, offer is not None)
        return {**moment, "study_time": offer} if offer is not None else moment

    @staticmethod
    def _is_pro(user) -> bool:
        try:
            return bool(CourseMiniAppAccessService.is_paid_user(user))
        except (AttributeError, TypeError, ValueError):
            return False

    async def repair_streak(self, user, profile=None) -> int | None:
        """ALR-05: the Pro learner's monthly repair; the restored streak or ``None``."""
        profile = profile or await self.profiles.get_or_create(user.id)
        day = self._local_day(profile.timezone_offset_minutes)
        return freezes.repair(profile, day, is_pro=self._is_pro(user))

    async def leaderboard(
        self,
        user,
        limit: int | None = None,
        timezone_offset_minutes: int | None = None,
    ) -> dict:
        profile = await self.profiles.get_or_create(user.id)
        if timezone_offset_minutes is not None:
            profile.timezone_offset_minutes = max(-720, min(840, int(timezone_offset_minutes)))
        snapshot = await self.snapshot(user, profile=profile)
        day = self._local_day(profile.timezone_offset_minutes)
        query, weekly_xp = self._league_query(self._week_start(day))
        rows = (await self.session.execute(query.order_by(weekly_xp.desc(), User.id.asc()))).all()
        ranked = []
        current_rank = 0
        max_items = max(1, min(500, int(limit))) if limit else None
        for index, row in enumerate(rows, 1):
            if int(row[0]) == int(user.id):
                current_rank = index
            if max_items is None or index <= max_items or int(row[0]) == int(user.id):
                ranked.append(self._leaderboard_row(index, row, user))
        if current_rank and profile.last_known_rank is None:
            profile.last_known_rank = current_rank
        return {**snapshot, "rank": current_rank or 1, "league_size": len(rows), "leaderboard": ranked}

    async def rank_window(self, user, *, neighbours: bool = False) -> tuple[int, list[dict]]:
        """The user's weekly rank, and with `neighbours` the rows just above and below.

        Same order, rank and row fields as `leaderboard`, but the database
        returns at most three rows instead of every learner: lesson completion
        needs only these (NXT-001 4.1).
        """
        profile = await self.profiles.get_or_create(user.id)
        day = self._local_day(profile.timezone_offset_minutes)
        query, weekly_xp = self._league_query(self._week_start(day))
        # A CTE, so the ranking runs once although the neighbour filter reads
        # it again for the user's own position.
        ranked = query.add_columns(
            func.row_number().over(order_by=(weekly_xp.desc(), User.id.asc())).label("position")
        ).cte("ranked")
        if neighbours:
            mine = select(ranked.c.position).where(ranked.c.id == user.id).scalar_subquery()
            window = ranked.c.position.between(mine - 1, mine + 1)
        else:
            window = ranked.c.id == user.id
        rows = (await self.session.execute(
            select(ranked).where(window).order_by(ranked.c.position)
        )).all()
        current_rank = next((int(row[-1]) for row in rows if int(row[0]) == int(user.id)), 0)
        if current_rank and profile.last_known_rank is None:
            profile.last_known_rank = current_rank
        board = [self._leaderboard_row(int(row[-1]), row, user) for row in rows] if neighbours else []
        return current_rank or 1, board

    @staticmethod
    def _league_query(week_start: date):
        """Every learner with a profile and their weekly XP, before ordering."""
        weekly = (
            select(
                CourseXpEvent.user_id.label("user_id"),
                func.sum(CourseXpEvent.xp).label("weekly_xp"),
            )
            .where(CourseXpEvent.week_start == week_start)
            .group_by(CourseXpEvent.user_id)
            .subquery()
        )
        weekly_xp = func.coalesce(weekly.c.weekly_xp, 0)
        query = (
            select(
                User.id,
                User.telegram_id,
                User.full_name,
                User.username,
                CourseMiniAppProfile.display_name,
                User.status,
                User.payment_status,
                User.end_date,
                CourseMiniAppProfile.xp_total,
                CourseMiniAppProfile.avatar_key,
                CourseProgress.level,
                CourseProgress.completed_lessons_count,
                weekly_xp.label("weekly_xp"),
                User.child_until,
            )
            .join(CourseMiniAppProfile, CourseMiniAppProfile.user_id == User.id)
            .outerjoin(CourseProgress, CourseProgress.user_id == User.id)
            .outerjoin(weekly, weekly.c.user_id == User.id)
        )
        return query, weekly_xp

    @staticmethod
    def _leaderboard_row(rank: int, row, user) -> dict:
        (
            user_id,
            telegram_id,
            full_name,
            username,
            profile_display_name,
            status,
            payment_status,
            end_date,
            xp_total,
            avatar_key,
            course_level,
            completed_lessons_count,
            weekly_xp,
            child_until,
        ) = tuple(row)[:14]
        is_current_user = int(user_id) == int(user.id)
        name, username = public_identity(
            user_id, str(profile_display_name or full_name or "HSK Student").strip()[:40], username,
            None if is_current_user else child_until,
        )
        return {
            "rank": rank,
            "name": name,
            "telegram_id": int(telegram_id) if telegram_id else None,
            "user_id": int(user_id),
            "username": username,
            "avatar_key": str(avatar_key or "").strip()[:32],
            "xp": int(weekly_xp or 0),
            "league_points": int(weekly_xp or 0),
            "total_xp": int(xp_total or 0),
            "course_level": str(course_level or "").strip()[:32],
            "completed_lessons": int(completed_lessons_count or 0),
            "is_paid": CourseMiniAppAccessService.is_paid_user(
                SimpleNamespace(status=status, payment_status=payment_status, end_date=end_date)
            ),
            "is_current_user": is_current_user,
        }

    async def open_reward_chest(self, user) -> dict:
        profile = await self.profiles.get_or_create(user.id)
        snapshot = await self.snapshot(user, profile=profile)
        if not snapshot["reward_chest"]["ready"]:
            return {"ok": False, "error": "reward_chest_not_ready", **snapshot}
        # ALR-10: a freeze while the reserve has room, otherwise XP.
        opened_at = int(profile.xp_total or 0)
        freezes.mark_chest(profile, opened_at)
        if freezes.chest_gives_freeze(profile):
            return {"ok": True, "reward_type": "freeze", "reward_value": 1,
                    **await self.snapshot(user, profile=profile)}
        reward_xp = (5, 10, 20)[opened_at % 3]
        # A chest can wait for days, so its XP is a gift and never keeps a streak.
        day = self._local_day(profile.timezone_offset_minutes)
        await self.grant_bonus(user, profile, activity_type="reward_chest", xp=reward_xp, day=day,
                               activity_ref=f"reward-chest:{user.id}:{opened_at // 100}:{opened_at}")
        return {"ok": True, "reward_type": "xp", "reward_value": reward_xp,
                **await self.snapshot(user, profile=profile, awarded_xp=reward_xp, activity_date=day)}
