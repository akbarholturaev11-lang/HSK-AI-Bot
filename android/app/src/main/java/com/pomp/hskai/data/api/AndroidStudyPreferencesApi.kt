package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

/** Bearer transport for the Mini App's progressive personalization contract. */
interface AndroidStudyPreferencesApi {
    @POST("api/v3/android/preferences/study")
    suspend fun setStudyPreferences(
        @Header("Authorization") authorization: String,
        @Body body: StudyPreferencesRequestDto,
    ): Response<StudyPreferencesResponseDto>
}

@Serializable
data class StudyPreferencesRequestDto(
    @SerialName("goal") val goal: String? = null,
    @SerialName("daily_minutes") val dailyMinutes: Int? = null,
    @SerialName("preferred_focus") val preferredFocus: String? = null,
    /**
     * The daily XP target, which the server has owned since the Mini App
     * stopped keeping it in a JS variable. Android used to hold its own copy
     * in device storage and never send it, so one account read 40 in the Mini
     * App and 50 here.
     */
    @SerialName("daily_goal_xp") val dailyGoalXp: Int? = null,
    /** The streak goal (7, 14, 30 or 50 days) chosen on a moment's goal screen. */
    @SerialName("streak_target_days") val streakTargetDays: Int? = null,
    /** A moment acknowledgement, reported through the same helper the Mini App uses. */
    @SerialName("moment") val moment: MomentAckDto? = null,
    /** ALR-05: the Pro learner's explicit monthly streak repair; left out otherwise. */
    @SerialName("streak_repair") val streakRepair: Boolean? = null,
    /** ALR-31: the learner's study time, read or changed for the signed-in account. */
    @SerialName("study_time") val studyTime: StudyTimeChangeDto? = null,
    /** A reminder ask shown or answered here, or a changed notification permission. */
    @SerialName("optin") val optin: OptinReportDto? = null,
    /** What the learner did with a Pro offer at a limit; counted once a day by the server. */
    @SerialName("pro_offer") val proOffer: ProOfferReportDto? = null,
)

/** [action] is `shown`, `accept` or `later`; [door] and [offer] go back as the server sent them. */
@Serializable
data class ProOfferReportDto(
    @SerialName("door") val door: String,
    @SerialName("offer") val offer: String,
    @SerialName("action") val action: String,
)

/**
 * `StudyTimeChange`: `show` only reads, `keep` saves the offered time softly,
 * `fixed` fixes a picked one, `auto` lets Panda choose. A time is a clock on
 * this device, so its IANA zone comes with it.
 */
@Serializable
data class StudyTimeChangeDto(
    @SerialName("mode") val mode: String,
    /** Where the learner chose it: `streak` or `settings`. */
    @SerialName("place") val place: String,
    @SerialName("time") val time: String? = null,
    @SerialName("timezone") val timezone: String? = null,
)

/** The time in use and why; [time] is null while Panda has nothing to go by. */
@Serializable
data class StudyTimeDto(
    @SerialName("mode") val mode: String = "",
    @SerialName("source") val source: String = "",
    @SerialName("time") val time: String? = null,
)

/**
 * `MomentAck`: the moment key and what the learner did (`shown`, `goal`,
 * `close`; ALR-19 adds `share` and `done` and the story card it came from).
 */
@Serializable
data class MomentAckDto(
    @SerialName("key") val key: String,
    @SerialName("action") val action: String,
    @SerialName("card") val card: String? = null,
)

@Serializable
data class StudyPreferencesResponseDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("study_setup") val studySetup: CourseStudySetupDto? = null,
    @SerialName("streak_target_days") val streakTargetDays: Int? = null,
    @SerialName("study_time") val studyTime: StudyTimeDto? = null,
    @SerialName("optin") val optin: CourseOptinDto? = null,
)
