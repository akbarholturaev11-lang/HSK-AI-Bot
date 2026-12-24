package com.pomp.hskai.core.network

import com.pomp.hskai.data.api.ProOfferDto
import com.pomp.hskai.data.api.ProOfferVideoDto
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Response

/**
 * How a failed response becomes something the UI can show.
 *
 * The one thing worth protecting here is the reset instant: without it a
 * learner whose daily allowance is spent sees a dead end instead of the hour
 * their practice comes back.
 */
class ApiErrorMappingTest {

    private fun failure(code: Int, body: String): Response<Unit> =
        Response.error(code, body.toResponseBody("application/json".toMediaType()))

    @Test
    fun `a spent daily allowance keeps the instant it reopens`() {
        val error = failure(
            403,
            """{"ok":false,"error":"free_feature_limit_reached",""" +
                """"reset_at":"2026-09-16T00:00:00+00:00","lifetime":false}""",
        ).toApiError()

        assertTrue(error is ApiError.LimitReached)
        assertEquals("2026-09-16T00:00:00+00:00", (error as ApiError.LimitReached).resetAt)
    }

    @Test
    fun `a refused lesson carries the server's Pro offer and an older server none`() {
        val offered = failure(
            403,
            """{"ok":false,"error":"free_feature_limit_reached","reset_at":"2099-01-01T00:00:00+00:00",""" +
                """"offer":{"door":"lesson_limit","offer":"trial","opens_at":"2099-01-01T00:00:00+00:00",""" +
                """"free_path":"wait","back_to":"lesson"}}""",
        ).toApiError() as ApiError.LimitReached
        assertEquals(ProOfferDto("lesson_limit", "trial", "2099-01-01T00:00:00+00:00"), offered.offer)
        assertNull((failure(403, """{"ok":false,"error":"free_feature_limit_reached"}""")
            .toApiError() as ApiError.LimitReached).offer)
    }

    @Test
    fun `the offer at a spent limit may name a video that gives a lesson back`() {
        val offer = (failure(
            403,
            """{"ok":false,"error":"free_feature_limit_reached","offer":{"door":"lesson_limit","offer":"price",""" +
                """"video":{"id":"laklak:prd_1","media_url":"https://shop.example.test/v/a.mp4",""" +
                """"duration_seconds":15,"link_url":"https://shop.example.test/p/a","button_text":null}}}""",
        ).toApiError() as ApiError.LimitReached).offer!!
        assertEquals(ProOfferVideoDto("laklak:prd_1", "https://shop.example.test/v/a.mp4",
            "https://shop.example.test/p/a", null, 15), offer.video)
        // Asked a moment too soon is asked again; the other refusals are final, so none may turn into "unknown".
        for (code in listOf("restore_too_early", "restore_not_available", "restore_not_found")) {
            assertEquals(code, (failure(409, """{"ok":false,"error":"$code"}""").toApiError() as ApiError.Server).code)
        }
    }

    @Test
    fun `an allowance that never reopens reports no instant`() {
        // A once-ever limit has no tomorrow, so the block must not promise one.
        val error = failure(
            403,
            """{"ok":false,"error":"free_feature_limit_reached","reset_at":null,"lifetime":true}""",
        ).toApiError()

        assertTrue(error is ApiError.LimitReached)
        assertNull((error as ApiError.LimitReached).resetAt)
    }

    @Test
    fun `an older server that sends no instant still maps to the limit`() {
        val error = failure(403, """{"ok":false,"error":"free_feature_limit_reached"}""")
            .toApiError()

        assertTrue(error is ApiError.LimitReached)
        assertNull((error as ApiError.LimitReached).resetAt)
    }

    @Test
    fun `other failures are unchanged`() {
        val error = failure(404, """{"ok":false,"error":"mistake_review_empty"}""").toApiError()
        assertTrue(error is ApiError.Server)
        assertEquals("mistake_review_empty", (error as ApiError.Server).code)
    }

    @Test
    fun `referral outage has a specific recoverable message`() {
        val error = failure(
            503,
            """{"ok":false,"error":"android_referral_unavailable"}""",
        ).toApiError()

        assertTrue(error is ApiError.Server)
        assertEquals("android_referral_unavailable", (error as ApiError.Server).code)
        assertEquals(com.pomp.hskai.R.string.error_referral_unavailable, error.messageRes)
    }

    @Test
    fun `a dead session is still recognised before anything else`() {
        val error = failure(401, """{"ok":false,"error":"desktop_session_revoked"}""").toApiError()
        assertEquals(ApiError.SessionExpired, error)
    }

    @Test
    fun `Telegram-only feature guards explain availability without expiring the provider session`() {
        for (code in listOf("payment_telegram_required", "referral_telegram_required", "telegram_account_required")) {
            val error = failure(403, """{"ok":false,"error":"$code"}""").toApiError()
            assertTrue(error is ApiError.Server)
            assertEquals(code, (error as ApiError.Server).code)
            assertEquals(com.pomp.hskai.R.string.error_telegram_account_required, error.messageRes)
        }
    }

    @Test
    fun `friends refusals say what the learner can do`() {
        mapOf(
            "friend_not_found" to com.pomp.hskai.R.string.hsk_course_friends_code_unknown,
            "friend_self" to com.pomp.hskai.R.string.hsk_course_friends_code_own,
            "friend_limit" to com.pomp.hskai.R.string.hsk_course_friends_limit_friends,
            "friend_request_limit" to com.pomp.hskai.R.string.hsk_course_friends_limit_requests,
            "friend_link_only" to com.pomp.hskai.R.string.hsk_course_friends_link_only,
            "friends_off" to com.pomp.hskai.R.string.hsk_course_friends_off_title,
            "friends_disabled" to com.pomp.hskai.R.string.hsk_course_friends_action_error,
            "friend_age_invalid" to com.pomp.hskai.R.string.hsk_course_friends_action_error,
            "friend_age_needed" to com.pomp.hskai.R.string.hsk_course_friends_action_error,
            "challenge_blocked_by_you" to com.pomp.hskai.R.string.error_challenge_opponent,
        ).forEach { (code, text) ->
            assertEquals(ApiError.Server(code, text), failure(409, """{"ok":false,"error":"$code"}""").toApiError())
        }
    }

    @Test
    fun `an unparsable body falls back to the status code`() {
        assertEquals(ApiError.SessionExpired, failure(401, "<html>nope</html>").toApiError())
        assertEquals(ApiError.Unknown, failure(500, "").toApiError())
    }
}
