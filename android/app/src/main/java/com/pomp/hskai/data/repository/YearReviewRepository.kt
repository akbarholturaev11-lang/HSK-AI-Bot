package com.pomp.hskai.data.repository

import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.network.apiCall
import com.pomp.hskai.data.api.AndroidYearReviewApi
import com.pomp.hskai.data.api.YearReviewDto

/** ALR-19: reads the year in review; the moment is reported through [StudyPreferencesRepository]. */
class YearReviewRepository(
    private val api: AndroidYearReviewApi,
    private val accessToken: suspend () -> ApiResult<String>,
    private val onSessionExpired: suspend () -> Unit = {},
) {
    /** The review the server offers today, or null outside its window or on any failure. */
    suspend fun load(): ApiResult<YearReviewDto?> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall { api.yearReview(authorization = "Bearer $token") }
        if (result is ApiResult.Failure) {
            if (result.error is ApiError.SessionExpired) onSessionExpired()
            return result
        }
        val payload = (result as ApiResult.Success).value
        if (!payload.ok) return ApiResult.Failure(ApiError.Unknown)
        return ApiResult.Success(payload.review)
    }
}
