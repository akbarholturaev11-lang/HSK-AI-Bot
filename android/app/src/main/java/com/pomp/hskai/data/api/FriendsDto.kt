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

@Serializable
data class FriendsSettingsRequest(@SerialName("friends_on") val friendsOn: Boolean)

@Serializable
data class FriendsSettingsResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("friends_on") val friendsOn: Boolean = false,
)

@Serializable
data class FriendsOverviewResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("enabled") val enabled: Boolean = false,
    @SerialName("friends_on") val friendsOn: Boolean = false,
    /** False under the age rule: friends come only by a code or an invitation. */
    @SerialName("rating_add") val ratingAdd: Boolean = true,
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
