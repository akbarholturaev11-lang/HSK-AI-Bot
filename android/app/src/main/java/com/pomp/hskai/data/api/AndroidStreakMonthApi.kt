package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Query

/** One month of the signed-in learner's own streak calendar (read-only). */
interface AndroidStreakMonthApi {
    @GET("api/v3/android/course/streak-month")
    suspend fun streakMonth(
        @Header("Authorization") authorization: String,
        @Query("month") month: String,
    ): Response<StreakMonthResponseDto>
}

@Serializable
data class StreakMonthResponseDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("month") val month: StreakMonthDto? = null,
)

/** `course_streak_journey.month`: the days with study and the ones a freeze, a repair or lessons gave back. */
@Serializable
data class StreakMonthDto(
    @SerialName("month") val month: String = "",
    @SerialName("today") val today: String = "",
    /** The learner's first month; nothing to look at before it. */
    @SerialName("first_month") val firstMonth: String = "",
    @SerialName("studied") val studied: List<String> = emptyList(),
    @SerialName("covered") val covered: List<StreakCoveredDto> = emptyList(),
)

@Serializable
data class StreakCoveredDto(
    @SerialName("date") val date: String = "",
    @SerialName("kind") val kind: String = "",
)
