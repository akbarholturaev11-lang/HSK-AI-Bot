package com.pomp.hskai.data.repository

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidLearningLoopApi
import com.pomp.hskai.data.api.LoopAnswerRequestDto
import com.pomp.hskai.data.api.LoopAnswerResponseDto
import com.pomp.hskai.data.api.LoopAudioRequestDto
import com.pomp.hskai.data.api.LoopCollectionDto
import com.pomp.hskai.data.api.LoopCollectionRequestDto
import com.pomp.hskai.data.api.LoopIssueRequestDto
import com.pomp.hskai.data.api.LoopOwnedRequestDto
import com.pomp.hskai.data.api.LoopReceiptDto
import com.pomp.hskai.data.api.LoopShownRequestDto
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withTimeoutOrNull

/** What the Profile words block can show. */
sealed interface LoopCollectionOutcome {
    data class Ready(val collection: LoopCollectionDto) : LoopCollectionOutcome

    /** Control arm, experiment off or no capability: no block at all. */
    data object Off : LoopCollectionOutcome

    /** Network or server failure: keep whatever was shown before. */
    data object Failed : LoopCollectionOutcome
}

/**
 * Learning Loop receipts and the Profile collection (task 3.4).
 *
 * Optional study only: nothing here touches the lesson's score, hearts, XP,
 * streak, resume or completion. Every failure is quiet and gives the lesson
 * as it was planned without the item. Answers are never queued: an item that
 * cannot be graded now is simply "not checked this time".
 */
class LearningLoopRepository(
    private val api: AndroidLearningLoopApi,
    private val accessToken: suspend () -> ApiResult<String>,
    private val timeoutMillis: Long = REQUEST_TIMEOUT_MILLIS,
) {
    private suspend fun <T> call(block: suspend (String) -> T?): T? {
        val token = (accessToken() as? ApiResult.Success)?.value ?: return null
        return try {
            withTimeoutOrNull(timeoutMillis) { block("Bearer $token") }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: Exception) {
            null
        }
    }

    /** Null when the server keeps the base lesson (`enabled:false`) or on any failure. */
    suspend fun issue(
        requestId: String,
        level: String,
        lessonOrder: Int,
        language: String,
        itemId: String,
        purpose: String,
    ): LoopReceiptDto? = call { auth ->
        val response = api.issue(auth, LoopIssueRequestDto(requestId, level, lessonOrder, language, itemId, purpose))
        val body = response.body()
        if (response.isSuccessful && body != null && body.ok && body.enabled) body.receipt else null
    }

    suspend fun start(receiptId: String, purpose: String): Boolean = call { auth ->
        val response = api.start(auth, LoopOwnedRequestDto(receiptId, purpose))
        response.isSuccessful && response.body()?.let { it.ok && it.started } == true
    } == true

    /** The display acknowledgement; passive, never retried. */
    suspend fun shown(receiptId: String, purpose: String, sessionId: String) {
        call { auth -> api.shown(auth, LoopShownRequestDto(receiptId, purpose, sessionId)) }
    }

    suspend fun answer(
        receiptId: String,
        purpose: String,
        selectedIndex: Int? = null,
        selectedTokens: List<String>? = null,
    ): LoopAnswerResponseDto? = call { auth ->
        val response = api.answer(auth, LoopAnswerRequestDto(receiptId, purpose, selectedIndex, selectedTokens))
        response.body()?.takeIf { response.isSuccessful && it.ok }
    }

    /**
     * One line in its role voice. The server names the text and voice from
     * the frozen receipt; a 503, a non-audio body or a timeout is null and the
     * caller falls back to the plain voice.
     */
    suspend fun audio(receiptId: String, purpose: String, part: String, index: Int): ByteArray? = call { auth ->
        val response = api.audio(auth, LoopAudioRequestDto(receiptId, purpose, part, index))
        val body = response.body()
        val type = body?.contentType()
        if (!response.isSuccessful || body == null || type?.type != "audio") {
            body?.close()
            null
        } else {
            body.use { audio -> audio.bytes().takeIf { it.size in 64..MAX_AUDIO_BYTES } }
        }
    }

    suspend fun collection(): LoopCollectionOutcome {
        var off = false
        val collection = call { auth ->
            val response = api.collection(auth, LoopCollectionRequestDto(limit = COLLECTION_LIMIT))
            val body = response.body()
            when {
                !response.isSuccessful || body == null || !body.ok -> null
                !body.enabled || body.collection == null -> { off = true; null }
                else -> body.collection
            }
        }
        return when {
            collection != null -> LoopCollectionOutcome.Ready(collection)
            off -> LoopCollectionOutcome.Off
            else -> LoopCollectionOutcome.Failed
        }
    }

    companion object {
        const val REQUEST_TIMEOUT_MILLIS = 10_000L
        const val COLLECTION_LIMIT = 50
        const val MAX_AUDIO_BYTES = 2 * 1024 * 1024
    }
}
