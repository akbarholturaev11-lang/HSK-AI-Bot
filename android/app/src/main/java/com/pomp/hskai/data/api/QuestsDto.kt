package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Quests: chests for the plan of the day (`today`), which has the tasks. The
 * course map carries this block only for a learner who has Quests.
 */
@Serializable
data class CourseQuestsDto(
    @SerialName("local_day") val localDay: String = "",
    /** `goal` or a task type to `locked`, `ready` or `opened`. */
    @SerialName("chests") val chests: Map<String, String> = emptyMap(),
)

@Serializable
data class QuestChestRequest(@SerialName("chest") val chest: String)

@Serializable
data class QuestRewardDto(
    @SerialName("type") val type: String = "xp",
    @SerialName("value") val value: Int = 0,
)

/** `POST api/v3/android/quests/chest`; a repeated request gets the first reward told again. */
@Serializable
data class QuestChestResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("reward") val reward: QuestRewardDto = QuestRewardDto(),
    @SerialName("xp") val xp: Int = 0,
    @SerialName("daily_xp") val dailyXp: Int = 0,
    @SerialName("weekly_xp") val weeklyXp: Int = 0,
    @SerialName("quests") val quests: CourseQuestsDto = CourseQuestsDto(),
)
