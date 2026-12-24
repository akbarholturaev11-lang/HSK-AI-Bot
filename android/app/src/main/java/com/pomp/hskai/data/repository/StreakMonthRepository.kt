package com.pomp.hskai.data.repository

import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.network.apiCall
import com.pomp.hskai.data.api.AndroidStreakMonthApi
import com.pomp.hskai.data.api.StreakMonthDto

/** The months of the streak window; the streak itself stays on the course map. */
class StreakMonthRepository(
    private val api: AndroidStreakMonthApi,
    private val accessToken: suspend () -> ApiResult<String>,
    private val onSessionExpired: suspend () -> Unit = {},
) {
    /** [month] is `YYYY-MM`. */
    suspend fun load(month: String): ApiResult<StreakMonthDto> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall { api.streakMonth(authorization = "Bearer $token", month = month) }
        if (result is ApiResult.Failure) {
            if (result.error is ApiError.SessionExpired) onSessionExpired()
            return result
        }
        val payload = (result as ApiResult.Success).value
        val found = payload.month?.takeIf { payload.ok } ?: return ApiResult.Failure(ApiError.Unknown)
        return ApiResult.Success(found)
    }
}
