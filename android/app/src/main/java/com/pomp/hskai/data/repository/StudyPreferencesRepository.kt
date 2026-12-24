package com.pomp.hskai.data.repository

import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.network.apiCall
import com.pomp.hskai.data.api.AndroidStudyPreferencesApi
import com.pomp.hskai.data.api.CourseOptinDto
import com.pomp.hskai.data.api.MomentAckDto
import com.pomp.hskai.data.api.OptinReportDto
import com.pomp.hskai.data.api.ProOfferReportDto
import com.pomp.hskai.data.api.StudyPreferencesRequestDto
import com.pomp.hskai.data.api.StudyTimeChangeDto
import com.pomp.hskai.data.api.StudyTimeDto
import com.pomp.hskai.domain.model.CourseStudySetup

class StudyPreferencesRepository(
    private val api: AndroidStudyPreferencesApi,
    private val accessToken: suspend () -> ApiResult<String>,
    private val onSessionExpired: suspend () -> Unit = {},
    private val readLastSetupPromptAskedAtMillis: suspend () -> Long? = { null },
    private val writeLastSetupPromptAskedAtMillis: suspend (Long) -> Unit = {},
) {
    suspend fun setGoal(goal: String): ApiResult<CourseStudySetup> = update(goal = goal)

    suspend fun setDailyMinutes(minutes: Int): ApiResult<CourseStudySetup> =
        update(dailyMinutes = minutes)

    suspend fun setPreferredFocus(focus: String): ApiResult<CourseStudySetup> =
        update(preferredFocus = focus)

    suspend fun setDailyGoalXp(value: Int): ApiResult<CourseStudySetup> =
        update(dailyGoalXp = value)

    /**
     * Reports a moment (ALR-15) and, on its goal screen, saves the streak goal
     * in the same call, exactly as the Mini App's preferences call does. The
     * result is the streak goal the server now holds, so the goal screen can
     * tell a saved choice from a refused one.
     */
    suspend fun reportMoment(
        key: String,
        action: String,
        streakTargetDays: Int? = null,
        card: String? = null,
    ): ApiResult<Int?> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.setStudyPreferences(
                authorization = "Bearer $token",
                body = StudyPreferencesRequestDto(
                    streakTargetDays = streakTargetDays,
                    moment = MomentAckDto(key = key, action = action, card = card),
                ),
            )
        }
        if (result is ApiResult.Failure) {
            if (result.error is ApiError.SessionExpired) onSessionExpired()
            return result
        }
        val payload = (result as ApiResult.Success).value
        if (!payload.ok) return ApiResult.Failure(ApiError.Unknown)
        return ApiResult.Success(payload.streakTargetDays)
    }

    /** The streak goal chosen in the streak window; true only when the server now holds exactly [days]. */
    suspend fun setStreakGoal(days: Int): Boolean {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return false
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.setStudyPreferences(
                authorization = "Bearer $token",
                body = StudyPreferencesRequestDto(streakTargetDays = days),
            )
        }
        if (result is ApiResult.Failure) {
            if (result.error is ApiError.SessionExpired) onSessionExpired()
            return false
        }
        val payload = (result as ApiResult.Success).value
        return payload.ok && payload.streakTargetDays == days
    }

    /**
     * ALR-31: reads or changes the account's study time. The answer is the time
     * the server now uses, so the caller can tell a saved choice from a refused one.
     */
    suspend fun studyTime(change: StudyTimeChangeDto): ApiResult<StudyTimeDto> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.setStudyPreferences(
                authorization = "Bearer $token",
                body = StudyPreferencesRequestDto(studyTime = change),
            )
        }
        if (result is ApiResult.Failure) {
            if (result.error is ApiError.SessionExpired) onSessionExpired()
            return result
        }
        val payload = (result as ApiResult.Success).value
        val state = payload.studyTime
        if (!payload.ok || state == null) return ApiResult.Failure(ApiError.Unknown)
        return ApiResult.Success(state)
    }

    /** Reports a reminder ask; the answer is what the server lets this phone show next. */
    suspend fun reportOptin(report: OptinReportDto): ApiResult<CourseOptinDto?> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.setStudyPreferences(
                authorization = "Bearer $token",
                body = StudyPreferencesRequestDto(optin = report),
            )
        }
        if (result is ApiResult.Failure) {
            if (result.error is ApiError.SessionExpired) onSessionExpired()
            return result
        }
        val payload = (result as ApiResult.Success).value
        if (!payload.ok) return ApiResult.Failure(ApiError.Unknown)
        return ApiResult.Success(payload.optin)
    }

    /** Counts an answer to a Pro offer. Nothing waits for it, and a lost report changes nothing. */
    suspend fun reportProOffer(report: ProOfferReportDto) {
        val token = (accessToken() as? ApiResult.Success)?.value ?: return
        apiCall {
            api.setStudyPreferences("Bearer $token", StudyPreferencesRequestDto(proOffer = report))
        }
    }

    /**
     * ALR-05: the Pro learner's monthly repair. True only when the server
     * restored the streak; a refusal (409) or a failed call leaves it broken.
     */
    suspend fun repairStreak(): Boolean {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return false
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.setStudyPreferences(
                authorization = "Bearer $token",
                body = StudyPreferencesRequestDto(streakRepair = true),
            )
        }
        if (result is ApiResult.Failure) {
            if (result.error is ApiError.SessionExpired) onSessionExpired()
            return false
        }
        return (result as ApiResult.Success).value.ok
    }

    suspend fun lastSetupPromptAskedAtMillis(): Long? = try {
        readLastSetupPromptAskedAtMillis()
    } catch (_: Exception) {
        null
    }

    suspend fun markSetupPromptAskedAtMillis(value: Long) {
        try {
            writeLastSetupPromptAskedAtMillis(value)
        } catch (_: Exception) {
            // Prompt persistence is best-effort UI policy; a storage failure
            // must never block learning or mutate server-owned study state.
        }
    }

    private suspend fun update(
        goal: String? = null,
        dailyMinutes: Int? = null,
        preferredFocus: String? = null,
        dailyGoalXp: Int? = null,
    ): ApiResult<CourseStudySetup> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.setStudyPreferences(
                authorization = "Bearer $token",
                body = StudyPreferencesRequestDto(
                    goal = goal,
                    dailyMinutes = dailyMinutes,
                    preferredFocus = preferredFocus,
                    dailyGoalXp = dailyGoalXp,
                ),
            )
        }
        if (result is ApiResult.Failure) {
            if (result.error is ApiError.SessionExpired) onSessionExpired()
            return result
        }
        val payload = (result as ApiResult.Success).value
        val setup = payload.studySetup
        if (!payload.ok || setup == null) return ApiResult.Failure(ApiError.Unknown)
        return ApiResult.Success(
            CourseStudySetup(
                goal = setup.goal,
                goalChosen = setup.goalChosen,
                dailyMinutes = setup.dailyMinutes,
                preferredFocus = setup.preferredFocus,
                dailyGoalXp = setup.dailyGoalXp,
                dailyGoalIsCustom = setup.dailyGoalIsCustom,
                planSize = setup.planSize,
                pendingGoal = setup.pendingGoal,
                pending = setup.pending,
            )
        )
    }
}
