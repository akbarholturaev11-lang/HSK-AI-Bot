from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CourseMiniAppProfile(Base):
    __tablename__ = "course_miniapp_profiles"
    __table_args__ = (
        CheckConstraint(
            "goal IN ('hsk_exam', 'study_china', 'work_china', 'daily_communication', 'travel')",
            name="goal",
        ),
        CheckConstraint("daily_minutes IN (5, 10, 15, 20, 30)", name="daily_minutes"),
        CheckConstraint("streak_target_days IS NULL OR streak_target_days IN "
                        "(7, 14, 30, 50, 75, 100, 150, 200, 250, 300, 365)", name="streak_target_days"),
        # ALR-05: the reserve of streak freezes.
        CheckConstraint("streak_freezes >= 0 AND streak_freezes <= 2", name="streak_freezes"),
        CheckConstraint(
            "start_mode IN ('lesson_1', 'continue', 'placement')",
            name="start_mode",
        ),
        CheckConstraint(
            "preferred_focus IN ('speaking', 'listening', 'vocabulary', 'grammar', 'none')",
            # Naming convention "ck_%(table_name)s_" prefiksini o'zi qo'shadi,
            # shuning uchun bu yerda faqat qisqa nom (qolgan CHECK'lar kabi).
            name="preferred_focus",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    goal: Mapped[str] = mapped_column(String(32), default="hsk_exam", nullable=False)
    # Ordered primary-first goal selection for new onboarding; NULL = legacy scalar.
    goals_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # An aspiration only: never a substitute for verified current_streak.
    streak_target_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # ALR-15/16/17: tiny JSON with the pending once-only moment and the key
    # last reported shown (`app/services/course_moments.py`).
    moment_state: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # ALR-05 + ALR-10: the freeze reserve (0..2) and a tiny JSON with the days
    # a freeze or repair covered, the last repair month, the last broken
    # streak and the last path chest opened (`app/services/course_streak_freeze.py`).
    streak_freezes: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    streak_freeze_state: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    daily_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    start_mode: Mapped[str] = mapped_column(String(24), default="continue", nullable=False)
    # Onboardingdagi "nimaga urg'u beraylik" javobi. Kuzatilgan zaiflikning
    # (course_mistakes) O'RNINI BOSMAYDI — reja qurishda faqat boshlang'ich
    # taxmin (prior) bo'lib, real natijalar to'plangach ta'siri so'nadi.
    # NULL = hali so'ralmagan; "none" = "farqi yo'q" deb javob bergan.
    preferred_focus: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    # Maqsad ATAYLAB tanlanganmi. NULL = hali so'ralmagan (maqsad savoli
    # onboardingga keyin qo'shilgani uchun eski o'quvchilarda `goal` faqat
    # jadval defaulti bo'lib qolgan). Birinchi darsdan keyin so'raladi.
    goal_chosen_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    # Kunlik XP maqsadi. NULL bo'lsa daily_minutes dan chiqariladi
    # (CourseMiniAppProfileService.resolve_daily_goal_xp).
    daily_goal_xp: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    timezone_offset_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    xp_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    longest_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_activity_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    # Master switch for the motivational reminders. Default ON; the user turns it
    # off from the Mini App profile (with a warning). See MotivationReminderService.
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Course friends: off hides the learner from friends and stops requests.
    friends_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)
    # A week studied with a friend, and the reminder that friend may send.
    friend_quests_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)
    friend_reminders_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)

    # App profile customisation is deliberately separate from Telegram identity
    # data. Telegram can refresh users.full_name/users.username at any time;
    # these two fields are the learner's explicit in-app choices.
    display_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    avatar_key: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    # Motivational reminder bookkeeping (managed by MotivationReminderService).
    last_known_rank: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    motivation_overtaken_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    motivation_goal_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    motivation_streak_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    onboarding_completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    # HSK 3.0 promo is server-owned across Mini App, Android and Desktop.
    # The total cap is two impressions, with at least three days between them.
    hsk30_promo_shown_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    hsk30_promo_last_shown_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    # Kunlik reja BARQARORLIGI. Kalit: "v1:<level>:<mahalliy sana>". Kalit mos
    # kelsa saqlangan task identity'si o'zgarmaydi — reja kun davomida boshqa
    # tasklarga almashib ketmaydi. Bajarilgan/ochiq holati bu yerda SAQLANMAYDI,
    # u har so'rovda course_xp_events va access servisidan qayta hisoblanadi.
    daily_plan_key: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    daily_plan_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
