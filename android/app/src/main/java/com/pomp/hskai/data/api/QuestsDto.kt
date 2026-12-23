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
    /** A lesson today doubles the first lesson of tomorrow. */
    @SerialName("double") val double: QuestDoubleDto? = null,
    /** Only for a learner who has friends to study the week with. */
    @SerialName("friends") val friends: QuestFriendsDto? = null,
)

@Serializable
data class QuestDoubleDto(
    /** `earn`, `locked` until tomorrow, or `ready`. */
    @SerialName("state") val state: String = "",
)

/** A friend as Quests shows them; [personRef] is the only name of theirs that goes back to the server. */
@Serializable
data class QuestPersonDto(
    @SerialName("person_ref") val personRef: String = "",
    @SerialName("name") val name: String = "",
    @SerialName("avatar_key") val avatarKey: String = "",
    @SerialName("streak") val streak: Int = 0,
    @SerialName("studied_today") val studiedToday: Boolean = false,
    /** In a shared week: what they collected in it, and whether a reminder can go today. */
    @SerialName("xp") val xp: Int = 0,
    @SerialName("can_nudge") val canNudge: Boolean = false,
    /** In a friend's question: the goal it would start with. */
    @SerialName("goal") val goal: Int = 0,
)

@Serializable
data class QuestFriendsDto(
    @SerialName("can_offer") val canOffer: Boolean = false,
    @SerialName("waiting") val waiting: QuestPersonDto? = null,
    @SerialName("invites") val invites: List<QuestPersonDto> = emptyList(),
)

/** [action]: `partners`, `offer`, `cancel`, `accept`, `decline` or `nudge` with its [line]. */
@Serializable
data class QuestFriendRequest(
    @SerialName("action") val action: String,
    @SerialName("person_ref") val personRef: String? = null,
    @SerialName("line") val line: String? = null,
)

/** `POST api/v3/android/quests/friend`: the people to ask, or the new state; [started] names a begun week's friend. */
@Serializable
data class QuestFriendResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("people") val people: List<QuestPersonDto> = emptyList(),
    @SerialName("started") val started: QuestPersonDto? = null,
    @SerialName("quests") val quests: CourseQuestsDto? = null,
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
    /** Who studies the week with the learner in the Panda's place, and the moment it ends for both. */
    @SerialName("friend") val friend: QuestPersonDto? = null,
    @SerialName("ends_at") val endsAt: String? = null,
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
