package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Quests: the chests of the plan of the day (`today`, which has the tasks),
 * the week with the Panda and the month. The course map carries this block
 * only for a learner who has Quests.
 */
@Serializable
data class CourseQuestsDto(
    @SerialName("local_day") val localDay: String = "",
    /** The one plan chest that waits now, today's or yesterday's. */
    @SerialName("chest") val chest: QuestChestDto? = null,
    @SerialName("week") val week: QuestWeekDto = QuestWeekDto(),
    @SerialName("month") val month: QuestMonthDto = QuestMonthDto(),
)

@Serializable
data class QuestChestDto(
    @SerialName("day") val day: String = "",
    /** `first`, `all` or `both`; the server reads it back when the chest opens. */
    @SerialName("chest") val chest: String = "",
    @SerialName("yesterday") val yesterday: Boolean = false,
)

@Serializable
data class QuestWeekDto(
    @SerialName("start") val start: String = "",
    @SerialName("goal") val goal: Int = 0,
    @SerialName("me") val me: Int = 0,
    @SerialName("panda") val panda: Int = 0,
    @SerialName("pace") val pace: Int = 0,
    /** `locked`, `ready` or `opened`. */
    @SerialName("chest") val chest: String = "locked",
)

@Serializable
data class QuestMonthDto(
    /** `2026-12`. */
    @SerialName("month") val month: String = "",
    @SerialName("opened") val opened: Int = 0,
    @SerialName("goal") val goal: Int = 0,
)

/** [chest] is `first`, `all`, `both` or `week`; [day] the day it was earned, for the week its Monday. */
@Serializable
data class QuestChestRequest(
    @SerialName("chest") val chest: String,
    @SerialName("day") val day: String,
)

@Serializable
data class QuestRewardDto(
    @SerialName("type") val type: String = "xp",
    @SerialName("value") val value: Int = 0,
)

/** `POST api/v3/android/quests/chest`; a repeated request gets the first reward told again. */
@Serializable
data class QuestChestResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("rewards") val rewards: List<QuestRewardDto> = emptyList(),
    /** The month whose badge this chest completed, as `2026-12`. */
    @SerialName("badge") val badge: String? = null,
    @SerialName("xp") val xp: Int = 0,
    @SerialName("daily_xp") val dailyXp: Int = 0,
    @SerialName("weekly_xp") val weeklyXp: Int = 0,
    @SerialName("quests") val quests: CourseQuestsDto = CourseQuestsDto(),
)
