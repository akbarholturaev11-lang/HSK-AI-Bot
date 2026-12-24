package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Exact CourseGamificationService snapshot returned after a Course v3 completion.
 * Keeping this typed prevents native clients from silently dropping Mini App
 * celebration signals such as XP and streak updates.
 */
@Serializable
data class CourseGamificationDto(
    @SerialName("xp") val xp: Int = 0,
    @SerialName("awarded_xp") val awardedXp: Int = 0,
    @SerialName("duplicate") val duplicate: Boolean = false,
    @SerialName("streak") val streak: Int = 0,
    @SerialName("longest_streak") val longestStreak: Int = 0,
    @SerialName("previous_streak") val previousStreak: Int = 0,
    @SerialName("streak_updated") val streakUpdated: Boolean = false,
    @SerialName("streak_reset") val streakReset: Boolean = false,
    @SerialName("activity_date") val activityDate: String? = null,
    @SerialName("last_activity_date") val lastActivityDate: String? = null,
    @SerialName("local_date") val localDate: String? = null,
    @SerialName("week_start") val weekStart: String? = null,
    @SerialName("week_activity_dates") val weekActivityDates: List<String> = emptyList(),
    @SerialName("league") val league: String = "",
    @SerialName("weekly_xp") val weeklyXp: Int = 0,
    @SerialName("daily_xp") val dailyXp: Int = 0,
    @SerialName("league_points") val leaguePoints: Int = 0,
    @SerialName("weekly_reset_day") val weeklyResetDay: String = "monday",
    @SerialName("weekly_reset_at") val weeklyResetAt: String? = null,
    @SerialName("weekly_reset_seconds") val weeklyResetSeconds: Int = 0,
    @SerialName("energy") val energy: CourseEnergyDto = CourseEnergyDto(),
    @SerialName("reward_chest") val rewardChest: RewardChestDto? = null,
    /** ALR-15: at most one once-only moment the server decided to show today. */
    @SerialName("moment") val moment: CourseMomentDto? = null,
    /** XP the server credited this completion for reaching the streak goal (ALR-17). */
    @SerialName("goal_xp") val goalXp: Int = 0,
    /** ALR-05: the freeze reserve and this week's days a freeze or a repair kept. */
    @SerialName("streak_freezes") val streakFreezes: StreakFreezesDto? = null,
    /** ALR-05: the Pro learner's monthly repair, when the server offers one. */
    @SerialName("streak_repair") val streakRepair: StreakRepairDto? = null,
    /** ALR-05: missed days a freeze covered in this completion. */
    @SerialName("freeze_used") val freezeUsed: Int = 0,
    /** ALR-05: 1 when this completion earned a freeze (a 7-day run). */
    @SerialName("freeze_earned") val freezeEarned: Int = 0,
    /** The run of correct answers after this lesson; a record only when the server confirms one. */
    @SerialName("run") val run: CourseRunDto? = null,
    /** ALR-21: set only on the award that first took today's XP to the daily goal. */
    @SerialName("daily_goal_reached") val dailyGoalReached: DailyGoalReachedDto? = null,
    /** ALR-22: the widget's Panda collection after this completion. */
    @SerialName("widget_looks") val widgetLooks: WidgetLooksDto? = null,
    /** ALR-39: only with the first lesson of a day, for a learner who has Quests. */
    @SerialName("double_xp") val doubleXp: DoubleXpDto? = null,
    /** The streak journey; only for a learner who has it. */
    @SerialName("streak_journey") val streakJourney: StreakJourneyDto? = null,
)

/**
 * ALR-33, ALR-34, ALR-35: `course_streak_journey.view`. The way back to a lost
 * streak, the next goals and the ten minutes after a long pause. Without it the
 * streak is as it was.
 */
@Serializable
data class StreakJourneyDto(
    @SerialName("version") val version: Int = 0,
    @SerialName("earnback") val earnback: StreakEarnbackDto? = null,
    @SerialName("goal") val goal: MomentGoalDto? = null,
    @SerialName("boost") val boost: StreakBoostDto? = null,
    /** This award was a lesson and it counted towards the lost streak. */
    @SerialName("counted") val counted: Boolean = false,
)

@Serializable
data class StreakEarnbackDto(
    @SerialName("lost") val lost: Int = 0,
    @SerialName("done") val done: Int = 0,
    @SerialName("need") val need: Int = 0,
    @SerialName("until") val until: String? = null,
    /** Today is one of them: 1 means today is the last day. */
    @SerialName("days_left") val daysLeft: Int = 0,
)

@Serializable
data class StreakBoostDto(
    @SerialName("factor") val factor: Int = 2,
    @SerialName("minutes") val minutes: Int = 10,
    /** Null until the first lesson of the return starts the clock. */
    @SerialName("seconds_left") val secondsLeft: Int? = null,
    @SerialName("until_ms") val untilMs: Long? = null,
)

/** ALR-39: what the day after a day with a lesson added to [CourseGamificationDto.awardedXp], and whether tomorrow doubles. */
@Serializable
data class DoubleXpDto(
    @SerialName("xp") val xp: Int = 0,
    @SerialName("tomorrow") val tomorrow: Boolean = false,
)

/** ALR-21: the learner's daily goal and today's XP, both the server's. */
@Serializable
data class DailyGoalReachedDto(
    @SerialName("goal") val goal: Int = 0,
    @SerialName("xp") val xp: Int = 0,
)

/** ALR-05: `course_streak_freeze.snapshot_fields`; every value is the server's. */
@Serializable
data class StreakFreezesDto(
    @SerialName("count") val count: Int = 0,
    @SerialName("max") val max: Int = 2,
    /** This week's ISO dates a freeze or a repair kept. */
    @SerialName("days") val days: List<String> = emptyList(),
)

/** ALR-05: the streak a repair restores and the last day the offer stands. */
@Serializable
data class StreakRepairDto(
    @SerialName("streak") val streak: Int = 0,
    @SerialName("until") val until: String? = null,
)

/**
 * A once-only full-screen moment (`course_moments.pending_moment`). The server
 * decides it; Android only draws it, as the Mini App and the PWA do.
 */
@Serializable
data class CourseMomentDto(
    @SerialName("kind") val kind: String = "",
    @SerialName("key") val key: String = "",
    @SerialName("trigger") val trigger: String? = null,
    @SerialName("previous_streak") val previousStreak: Int = 0,
    @SerialName("ask_goal") val askGoal: Boolean = false,
    @SerialName("goal") val goal: MomentGoalDto? = null,
    /** ALR-19: the year a `year:YYYY` review moment is about. */
    @SerialName("year") val year: Int? = null,
    /** ALR-18: the streak a `goal_reached` or `record` moment marks. */
    @SerialName("streak") val streak: Int = 0,
    /** ALR-18: the goal XP the server credited for `goal_reached`. */
    @SerialName("xp") val xp: Int = 0,
    /** ALR-18: the larger goals offered after `goal_reached`. */
    @SerialName("next_choices") val nextChoices: List<Int> = emptyList(),
    @SerialName("previous_longest") val previousLongest: Int = 0,
    /** ALR-05: how many missed days the freeze covered (`freeze_used`). */
    @SerialName("days") val days: Int = 0,
    /** ALR-05: freezes left after a `freeze_used` moment. */
    @SerialName("remaining") val remaining: Int = 0,
    /**
     * ALR-20: a `recap` moment's period (`week` or `month`) and its first and
     * last day (ISO); its facts ride on [days], [xp], [lessons], [words] and
     * [longestStreak], all counted by the server (`course_recap`).
     */
    @SerialName("period") val period: String? = null,
    @SerialName("start") val start: String? = null,
    @SerialName("end") val end: String? = null,
    @SerialName("lessons") val lessons: Int = 0,
    @SerialName("words") val words: Int = 0,
    @SerialName("longest_streak") val longestStreak: Int = 0,
    /** ALR-31: present only when an `ignite` moment may ask for a study time. */
    @SerialName("study_time") val studyTime: StudyTimeOfferDto? = null,
    /** ALR-33: the streak that `earnback_done` brought back and its missed days of the last week. */
    @SerialName("lost") val lost: Int = 0,
    @SerialName("returned") val returned: List<String> = emptyList(),
)

/** ALR-31: the time tomorrow's button names; null after midnight, when it names none. */
@Serializable
data class StudyTimeOfferDto(
    @SerialName("time") val time: String? = null,
)

/** The streak-goal offer that follows an ignition; the XP is the server's own. */
@Serializable
data class MomentGoalDto(
    @SerialName("current") val current: Int? = null,
    @SerialName("choices") val choices: List<Int> = emptyList(),
    @SerialName("xp") val xp: Map<String, Int> = emptyMap(),
)

@Serializable
data class CourseEnergyDto(
    @SerialName("current") val current: Int = 0,
    @SerialName("max") val max: Int = 5,
    @SerialName("blocks_study") val blocksStudy: Boolean = false,
)
