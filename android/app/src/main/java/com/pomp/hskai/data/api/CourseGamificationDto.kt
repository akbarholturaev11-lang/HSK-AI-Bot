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
