package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/*
 * Course friends (`POST api/v3/android/friends/...`), the same answers as on the
 * web. A person is named only by the opaque reference the rating rows carry.
 */

/** What the learner sees of another one; the server decides it. */
object FriendState {
    const val NONE = "none"
    const val ASKED = "asked"
    const val ASKS_YOU = "asks_you"
    const val FRIEND = "friend"
    const val BLOCKED = "blocked"
    const val SELF = "self"
}

@Serializable
class FriendsOverviewRequest

@Serializable
data class FriendCodeRequest(@SerialName("code") val code: String)

/** Exactly one of [personRef] and [code] names the other learner. */
@Serializable
data class FriendActionRequest(
    @SerialName("action") val action: String,
    @SerialName("person_ref") val personRef: String? = null,
    @SerialName("code") val code: String? = null,
)

/** Exactly one of them: a switch, or the birth year the age rule asks for once. */
@Serializable
data class FriendsSettingsRequest(
    @SerialName("friends_on") val friendsOn: Boolean? = null,
    @SerialName("birth_year") val birthYear: Int? = null,
    @SerialName("quests_on") val questsOn: Boolean? = null,
    @SerialName("reminders_on") val remindersOn: Boolean? = null,
)

@Serializable
data class FriendsSettingsResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("friends_on") val friendsOn: Boolean = false,
    /** The answer to a birth year. */
    @SerialName("rating_add") val ratingAdd: Boolean = true,
)

@Serializable
data class FriendsOverviewResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("enabled") val enabled: Boolean = false,
    @SerialName("friends_on") val friendsOn: Boolean = false,
    /** False under the age rule: friends come only by a code or an invitation. */
    @SerialName("rating_add") val ratingAdd: Boolean = true,
    /** The age is unknown: asked before adding somebody from the rating, and to see [waiting]. */
    @SerialName("age_needed") val ageNeeded: Boolean = false,
    /** Requests from the rating that show who asked once the age is known. */
    @SerialName("waiting") val waiting: Int = 0,
    /** Friend quests and the reminders friends send; `null` for a learner without Quests. */
    @SerialName("quests_on") val questsOn: Boolean? = null,
    @SerialName("reminders_on") val remindersOn: Boolean? = null,
    @SerialName("invite") val invite: FriendInviteDto? = null,
    @SerialName("people") val people: List<FriendPersonDto> = emptyList(),
)

@Serializable
data class FriendInviteDto(
    @SerialName("code") val code: String = "",
    @SerialName("link") val link: String = "",
    /** The QR of [link] as rows of 0 and 1, without the quiet zone. */
    @SerialName("qr") val qr: List<String> = emptyList(),
)

@Serializable
data class FriendPersonResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("person") val person: FriendPersonDto = FriendPersonDto(),
)

@Serializable
data class FriendPersonDto(
    @SerialName("person_ref") val personRef: String = "",
    @SerialName("name") val name: String = "",
    @SerialName("avatar_key") val avatarKey: String = "",
    @SerialName("state") val state: String = FriendState.NONE,
    /** Who came by whose invitation: `active`, `pending` or `inviter`. */
    @SerialName("invite") val invite: String? = null,
    // Study facts, sent only for a friend.
    @SerialName("weekly_xp") val weeklyXp: Int = 0,
    @SerialName("streak") val streak: Int = 0,
    @SerialName("studied_today") val studiedToday: Boolean = false,
)
