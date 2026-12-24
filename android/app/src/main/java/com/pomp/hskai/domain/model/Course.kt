package com.pomp.hskai.domain.model

import com.pomp.hskai.data.api.AndroidHintDto
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.CourseOptinDto
import com.pomp.hskai.data.api.CourseRunDto
import com.pomp.hskai.data.api.HomePresenceDto
import com.pomp.hskai.data.api.ProOfferDto
import com.pomp.hskai.data.api.RecentDayDto
import com.pomp.hskai.data.api.StreakFreezesDto
import com.pomp.hskai.data.api.StreakJourneyDto
import com.pomp.hskai.data.api.StreakRepairDto
import com.pomp.hskai.data.api.WidgetLooksDto
import com.pomp.hskai.data.api.WidgetSpecialDto

/** Where the learner stands on a node of the path. */
enum class LessonStatus { DONE, CURRENT, LOCKED }

/**
 * Why a lesson can or cannot be started, as decided by the server.
 *
 * The distinction between [NotReached] and [PremiumLocked] matters: a lesson
 * inside the free allowance that simply has not been reached yet must never
 * show a paywall. Only [showsPaywall] destinations may offer a subscription.
 *
 * There used to be a fourth state here, `AdUnlockable`: a locked lesson an ad
 * could open in the admin's "ads" mode. That mode is gone — hitting a lock
 * shows the paywall, never a video — and the server no longer sends the flag
 * behind it, so the state has been removed rather than left to sit dead.
 */
sealed interface LessonAccess {
    data object Open : LessonAccess
    data object HalfPreview : LessonAccess
    data object PremiumLocked : LessonAccess
    data object NotReached : LessonAccess

    val showsPaywall: Boolean
        get() = this is HalfPreview || this is PremiumLocked

    /** Locked for a free learner. */
    val isPremiumLocked: Boolean
        get() = this is PremiumLocked
}

data class CourseLesson(
    val order: Int,
    val sourceLesson: Int,
    val part: Int,
    val partCount: Int,
    val isCheckpoint: Boolean,
    val status: LessonStatus,
    val access: LessonAccess,
    val hanziPreview: String,
    val pinyinPreview: String,
    val subtitle: String,
) {
    val isCurrent: Boolean get() = status == LessonStatus.CURRENT
    val canOfferSkipTest: Boolean
        get() = status == LessonStatus.LOCKED && access == LessonAccess.NotReached && part == 1
}

data class CourseMilestone(
    val title: String,
    val status: String,
)

data class CourseUnit(
    val number: Int,
    val title: String,
    val lessons: List<CourseLesson>,
    val isLocked: Boolean = false,
    val milestone: CourseMilestone? = null,
)

/** Exact server snapshot for the course reward chest. */
data class RewardChest(
    val ready: Boolean,
    val progress: Int,
    val nextXp: Int,
)

data class CourseProgress(
    val completedLessons: Int,
    val xp: Int,
    val dailyXp: Int,
    val weeklyXp: Int,
    val streak: Int,
    val longestStreak: Int,
    val league: String,
    val weekActivityDates: List<String>,
    val localDate: String?,
    val weekStart: String?,
    val rewardChest: RewardChest?,
    /** A once-only moment still pending on the server (ALR-15); drawn on the course home. */
    val moment: CourseMomentDto? = null,
    /** ALR-30: the year in review or the month's recap, as a course map badge for its window. */
    val recapBadge: CourseMomentDto? = null,
    /** ALR-05: the freeze reserve and this week's kept days, exactly as the server sent them. */
    val streakFreezes: StreakFreezesDto? = null,
    /** ALR-05: the Pro learner's monthly repair offer, or null. */
    val streakRepair: StreakRepairDto? = null,
    /** ALR-22: the widget panda looks and the widget's special state, as the server sent them. */
    val widgetLooks: WidgetLooksDto? = null,
    val widgetSpecial: WidgetSpecialDto? = null,
    /** The learner's last day with XP, for the calm line after a long break. */
    val lastActivityDate: String? = null,
    /** Home presence: the five-day widget calendar, as the server sent it. */
    val recentDays: List<RecentDayDto> = emptyList(),
    /** ALR-33 to ALR-35: the streak journey, exactly as the server sent it; null while it is closed. */
    val streakJourney: StreakJourneyDto? = null,
) {
    val hasRewardChest: Boolean get() = rewardChest?.ready == true
}

data class CourseUser(
    val name: String,
    val initials: String,
    val avatarUrl: String,
    val isPaid: Boolean,
    val referralCode: String,
)

/** Mini App Starter 0 state; the server remains the only authority. */
data class CourseFoundation(
    val id: String,
    val version: Int,
    val required: Boolean,
    val completed: Boolean,
    val status: String,
) {
    val mustComeFirst: Boolean get() = required && !completed
}

/**
 * Server-owned progressive-personalization state.
 * `pending` becomes true only after the learner has completed at least one part.
 */
data class CourseHsk30Access(
    val featureEnabled: Boolean,
    val paidAccess: Boolean,
    val permanentlyUnlocked: Boolean,
    val paymentPending: Boolean = false,
    val provisionalAccess: Boolean = false,
    val paymentRejected: Boolean = false,
    val allowed: Boolean,
    val reason: String,
)

data class CourseHsk30Promo(
    val eligible: Boolean,
    val reason: String,
    val recommendedLevel: String,
    val shownCount: Int,
    val maxShows: Int,
)

data class CourseHsk30NewBadge(
    val isNew: Boolean,
    val enabledAt: String?,
    val newUntil: String?,
)

data class CourseHsk30(
    val activeTrack: String,
    val activeLevel: String,
    val savedLevelHsk20: String = "hsk1",
    val savedLevelHsk30: String = "nhsk1",
    val hasSavedHsk30: Boolean = false,
    val access: CourseHsk30Access,
    val liveLevels: List<String>,
    val paymentEnabled: Boolean,
    val priceTjs: Int,
    val priceDisplay: String,
    val promo: CourseHsk30Promo,
    val newBadge: CourseHsk30NewBadge = CourseHsk30NewBadge(
        isNew = false,
        enabledAt = null,
        newUntil = null,
    ),
)

data class CourseStudySetup(
    val goal: String,
    val goalChosen: Boolean,
    val dailyMinutes: Int,
    val preferredFocus: String?,
    val dailyGoalXp: Int,
    val dailyGoalIsCustom: Boolean,
    val planSize: Int,
    val pendingGoal: Boolean,
    val pending: Boolean,
)

/** Server-owned daily-plan access state. Android only renders it. */
enum class TodayTaskAccess { OPEN, AD, LOCKED }

data class TodayTask(
    val type: String,
    val ref: String?,
    val skill: String?,
    val role: String?,
    val done: Boolean,
    val access: TodayTaskAccess,
    val available: Boolean,
)

data class CourseToday(
    val goalXp: Int,
    val doneXp: Int,
    val streak: Int,
    val total: Int,
    val done: Int,
    val complete: Boolean,
    val tasks: List<TodayTask>,
    val level: String,
    val localDay: String,
)

/** The chest of the plan of the day that waits now. [kind] goes back to the server as it came. */
data class QuestChest(val day: String, val kind: String, val yesterday: Boolean)

enum class QuestChestState { LOCKED, READY, OPENED }

/** A friend in Quests. [ref] goes back to the server as it came. */
data class QuestPerson(
    val ref: String,
    val name: String,
    val avatarKey: String = "",
    val streak: Int = 0,
    val studiedToday: Boolean = false,
)

/** The friend of a shared week, what they collected in it, and whether a reminder can go today. */
data class QuestMate(val person: QuestPerson, val xp: Int, val canNudge: Boolean)

/** A friend asks to study the week together; [goal] is what the two would collect. */
data class QuestInvite(val person: QuestPerson, val goal: Int)

/** Beside the learner's own week. [waiting]: the friend who was asked and has not answered. */
data class QuestFriends(val canOffer: Boolean, val waiting: QuestPerson?, val invites: List<QuestInvite>)

/** A lesson today doubles the first lesson of tomorrow: still to earn, waiting for tomorrow, or ready today. */
enum class QuestDouble { EARN, LOCKED, READY }

/** The learner and the Panda, or a friend, collect XP together until Sunday. */
data class QuestWeek(
    /** Its Monday. */
    val start: String,
    val goal: Int,
    val me: Int,
    val panda: Int,
    /** What the Panda adds every day; told to the learner. */
    val pace: Int,
    val chest: QuestChestState,
    val mate: QuestMate? = null,
    /** A shared week ends for both at the same moment; the learner's own at their midnight. */
    val endsAt: String? = null,
)

/** Chests opened in the calendar month `2026-12`; [goal] of them bring its badge. */
data class QuestMonth(val month: String, val opened: Int, val goal: Int)

/**
 * Quests. The tasks and their state are in [CourseToday] only, so the plan
 * card and Quests cannot disagree; the server decides every chest.
 */
data class CourseQuests(
    val localDay: String,
    val chest: QuestChest?,
    val week: QuestWeek,
    val month: QuestMonth,
    val double: QuestDouble? = null,
    val friends: QuestFriends? = null,
)

/**
 * What the server says about today's free lesson allowance.
 *
 * [resetAt] is the instant it reopens, or null when the server did not say.
 * The hour is never worked out on the device.
 */
data class CourseLessonLimit(
    val allowed: Boolean,
    val limitText: String?,
    val resetAt: String?,
    val remaining: Int? = null,
    /** Null while the Pro offer is closed for this learner. */
    val offer: ProOfferDto? = null,
    /** Whether the course header shows the crown that opens the limit. */
    val icon: Boolean = false,
    /** How many lessons a day the plan has. */
    val limit: Int? = null,
) {
    // A reserved current part may still be allowed with zero slots left.
    val blocksNewLesson: Boolean get() = !allowed || remaining == 0
}

data class CourseMap(
    val level: String,
    val units: List<CourseUnit>,
    val progress: CourseProgress,
    val user: CourseUser,
    val notificationsEnabled: Boolean,
    val studySetup: CourseStudySetup? = null,
    val today: CourseToday? = null,
    val quests: CourseQuests? = null,
    val foundation: CourseFoundation? = null,
    val hsk30: CourseHsk30? = null,
    /**
     * Small explanation blocks the server chose for this learner.
     *
     * They ride on the map because that is the one call every client makes on
     * open, and because a second endpoint would be a second place to keep the
     * rules in step. Empty is the normal case.
     */
    val hints: List<AndroidHintDto> = emptyList(),
    /** Today's free lesson allowance, as the server reports it. */
    val lessonLimit: CourseLessonLimit? = null,
    /** The bot a shared moment links to; null when the server did not send it. */
    val botUsername: String? = null,
    /** The shared look of lesson, practice and test cards (server `card_shell`). */
    val cardShell: Boolean = false,
    /** The run of correct answers the next lesson continues; null without [cardShell]. */
    val run: CourseRunDto? = null,
    /** Home presence switches for this learner; null from an older server. */
    val homePresence: HomePresenceDto? = null,
    /** Course friends are open for this learner. */
    val friends: Boolean = false,
    /** The reminder asks due now; null while they are closed, and nothing about them is shown. */
    val optin: CourseOptinDto? = null,
    /** Google Play only: the limit window's button opens the subscription window in the browser. */
    val proInBrowser: Boolean = false,
) {
    val lessons: List<CourseLesson> get() = units.flatMap { it.lessons }

    /** Total mini-parts for this level, from the server. Never hardcoded. */
    val totalLessons: Int get() = lessons.size

    /**
     * The node the learner should open next. This is the server's `current`
     * node, which may legitimately be a half preview or a premium lock.
     */
    val currentLesson: CourseLesson?
        get() = lessons.firstOrNull { it.isCurrent }
            ?: lessons.firstOrNull { it.status != LessonStatus.DONE }

    val unitOf: (CourseLesson) -> CourseUnit?
        get() = { lesson -> units.firstOrNull { unit -> lesson in unit.lessons } }
}
