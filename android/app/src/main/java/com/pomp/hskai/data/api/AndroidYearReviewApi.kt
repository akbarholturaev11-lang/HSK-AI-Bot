package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.Header

/** ALR-19: the signed-in learner's own year in review (read-only). */
interface AndroidYearReviewApi {
    @GET("api/v3/android/course/year-review")
    suspend fun yearReview(
        @Header("Authorization") authorization: String,
    ): Response<YearReviewResponseDto>
}

@Serializable
data class YearReviewResponseDto(
    @SerialName("ok") val ok: Boolean = false,
    /** Null outside the 20 December – 10 January window. */
    @SerialName("review") val review: YearReviewDto? = null,
)

/**
 * `course_year_review.build`: every value is counted on the server from the
 * learner's own rows; Android only draws it and leaves a zero card out.
 */
@Serializable
data class YearReviewDto(
    @SerialName("year") val year: Int = 0,
    @SerialName("key") val key: String = "",
    @SerialName("days") val days: Int = 0,
    @SerialName("lessons") val lessons: Int = 0,
    @SerialName("xp") val xp: Int = 0,
    @SerialName("words") val words: Int = 0,
    @SerialName("longest_streak") val longestStreak: Int = 0,
    @SerialName("level") val level: String? = null,
    @SerialName("top_month") val topMonth: Int? = null,
    @SerialName("persona") val persona: String? = null,
)
