package com.pomp.hskai.data.repository

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AdaptiveAnswerRequestDto
import com.pomp.hskai.data.api.AdaptiveAnswerResponseDto
import com.pomp.hskai.data.api.AdaptivePlanDto
import com.pomp.hskai.data.api.AdaptivePlanRequestDto
import com.pomp.hskai.data.api.AndroidAdaptiveApi
import java.io.IOException
import kotlin.coroutines.cancellation.CancellationException
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/** What became of one personal review answer. */
sealed interface AdaptiveAnswerOutcome {
    /** The server checked it; [response] carries its verdict. */
    data class Verified(val response: AdaptiveAnswerResponseDto) : AdaptiveAnswerOutcome

    /** No connection or a 5xx: kept on this phone and sent before the next plan. */
    data object Saved : AdaptiveAnswerOutcome

    /** The server refused it (stale plan, feature off, another account): the lesson just goes on. */
    data object Rejected : AdaptiveAnswerOutcome
}

/**
 * In-lesson personal review (UIUX-007). Nothing here touches the lesson's own
 * score, hearts, streak, XP or completion — those stay in [CourseRepository].
 *
 * Every failure is quiet: a plan that does not come is no review at all, and
 * an answer that cannot be sent waits in a small in-memory outbox (the same
 * limits as the Mini App's: ten answers, 36 hours). The server accepts a
 * repeated answer idempotently and rejects another account's plan, so a queued
 * answer can never be credited to the wrong learner.
 */
class AdaptiveLessonRepository(
    private val api: AndroidAdaptiveApi,
    private val accessToken: suspend () -> ApiResult<String>,
    private val now: () -> Long = System::currentTimeMillis,
    private val planTimeoutMillis: Long = PLAN_TIMEOUT_MILLIS,
) {
    private data class Pending(val body: AdaptiveAnswerRequestDto, val at: Long)

    private val outbox = mutableListOf<Pending>()
    // Phone-graded answers whose own request is still on its way; a flush leaves them be.
    private val inFlight = mutableSetOf<Pair<Long, String>>()
    private val lock = Mutex()

    /** Null when the feature is off for this learner, or on any failure. */
    suspend fun plan(level: String, lessonOrder: Int, language: String): AdaptivePlanDto? {
        val token = (accessToken() as? ApiResult.Success)?.value ?: return null
        flush(token)
        return try {
            val response = withTimeoutOrNull(planTimeoutMillis) {
                api.plan(
                    authorization = "Bearer $token",
                    body = AdaptivePlanRequestDto(level, lessonOrder, MISTAKE_REVIEW_FORMATS, language, localGrading = true),
                )
            } ?: return null
            val body = response.body()
            if (!response.isSuccessful || body == null || !body.ok || !body.enabled) null else body.plan
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: Exception) {
            null
        }
    }

    /**
     * Records one answer. With [localCorrect] the phone has already shown its
     * verdict (NXT-001 3.7), so the caller does not wait on this; the server
     * still grades it and its verdict alone counts.
     */
    suspend fun answer(
        planId: Long,
        itemId: String,
        selectedIndex: Int? = null,
        selectedTokens: List<String>? = null,
        localCorrect: Boolean? = null,
    ): AdaptiveAnswerOutcome {
        val body = AdaptiveAnswerRequestDto(planId, itemId, selectedIndex, selectedTokens, localCorrect)
        // A phone-graded answer is already on screen and nobody waits for it:
        // it sits in the outbox until the server has it, so leaving the lesson
        // while it is in flight cannot lose it. A repeat is idempotent.
        val graded = localCorrect != null
        if (graded) lock.withLock { inFlight += body.key() }
        try {
            if (graded) queue(body)
            val token = (accessToken() as? ApiResult.Success)?.value
            if (token == null) {
                queue(body)
                return AdaptiveAnswerOutcome.Saved
            }
            return when (val sent = send(token, body)) {
                null -> {
                    queue(body)
                    AdaptiveAnswerOutcome.Saved
                }
                else -> {
                    if (graded) settle(body)
                    sent
                }
            }
        } finally {
            if (graded) withContext(NonCancellable) { lock.withLock { inFlight -= body.key() } }
        }
    }

    private fun AdaptiveAnswerRequestDto.key() = planId to itemId

    /** Answers still waiting; for tests and diagnostics only. */
    suspend fun pendingCount(): Int = lock.withLock { outbox.size }

    /**
     * Sends what the outbox holds. Called once a lesson's completion has
     * settled (NXT-001 3.7), besides the flush before every plan. Quiet: a
     * failure keeps the answers for the next flush.
     */
    suspend fun flushPending() {
        if (lock.withLock { outbox.isEmpty() }) return
        val token = (accessToken() as? ApiResult.Success)?.value ?: return
        flush(token)
    }

    /** Null means "try again later"; anything else is final. */
    private suspend fun send(token: String, body: AdaptiveAnswerRequestDto): AdaptiveAnswerOutcome? = try {
        val response = api.answer(authorization = "Bearer $token", body = body)
        val payload = response.body()
        when {
            response.code() >= 500 -> null
            response.isSuccessful && payload != null && payload.ok -> AdaptiveAnswerOutcome.Verified(payload)
            else -> AdaptiveAnswerOutcome.Rejected
        }
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (_: IOException) {
        null
    } catch (_: Exception) {
        AdaptiveAnswerOutcome.Rejected
    }

    private suspend fun queue(body: AdaptiveAnswerRequestDto) = lock.withLock {
        outbox.removeAll { it.body.planId == body.planId && it.body.itemId == body.itemId }
        outbox += Pending(body, now())
        while (outbox.size > OUTBOX_MAX) outbox.removeAt(0)
    }

    private suspend fun settle(body: AdaptiveAnswerRequestDto) = lock.withLock {
        outbox.removeAll { it.body.planId == body.planId && it.body.itemId == body.itemId }
    }

    private suspend fun flush(token: String) {
        val pending = lock.withLock {
            val fresh = outbox.filter { now() - it.at < OUTBOX_TTL_MILLIS }
            val busy = fresh.filter { it.body.key() in inFlight }
            outbox.clear()
            outbox += busy
            fresh - busy.toSet()
        }
        if (pending.isEmpty()) return
        val keep = pending.filter { send(token, it.body) == null }
        lock.withLock {
            // Answers queued while this flush ran are newer; they win.
            val newer = outbox.toList()
            outbox.clear()
            outbox += keep.filter { old -> newer.none { it.body.planId == old.body.planId && it.body.itemId == old.body.itemId } }
            outbox += newer
            while (outbox.size > OUTBOX_MAX) outbox.removeAt(0)
        }
    }

    companion object {
        const val OUTBOX_MAX = 10
        const val OUTBOX_TTL_MILLIS = 36L * 60 * 60 * 1000
        const val PLAN_TIMEOUT_MILLIS = 6_000L
    }
}
