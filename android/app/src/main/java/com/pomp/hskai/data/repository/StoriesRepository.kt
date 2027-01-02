package com.pomp.hskai.data.repository

import com.pomp.hskai.core.diagnostics.DiagTags
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.network.apiCall
import com.pomp.hskai.data.api.AndroidStoriesApi
import com.pomp.hskai.data.api.SavedWordsDto
import com.pomp.hskai.data.api.SavedWordsRequest
import com.pomp.hskai.data.api.StoriesFeedDto
import com.pomp.hskai.data.api.StoriesFeedRequest
import com.pomp.hskai.data.api.StoriesSeenDto
import com.pomp.hskai.data.api.StoriesSeenRequest
import com.pomp.hskai.data.api.StoryAskDto
import com.pomp.hskai.data.api.StoryAskRequest
import com.pomp.hskai.data.api.StoryFinishDto
import com.pomp.hskai.data.api.StoryFinishRequest
import com.pomp.hskai.data.api.StorySeenDto
import com.pomp.hskai.data.api.StoryStartDto
import com.pomp.hskai.data.api.StoryStartRequest
import retrofit2.Response

/** Everything Lenta asks of the server; a test gives its own. */
interface StoriesSource {
    suspend fun feed(language: String, series: String? = null, part: Int? = null): ApiResult<StoriesFeedDto>
    suspend fun start(language: String, series: String, part: Int): ApiResult<StoryStartDto>
    suspend fun finish(series: String, part: Int, answer: Int?, lookups: Map<String, Int>): ApiResult<StoryFinishDto>
    suspend fun seen(parts: List<StorySeenDto>): ApiResult<StoriesSeenDto>
    suspend fun save(word: String, saved: Boolean): ApiResult<SavedWordsDto>
    suspend fun ask(question: StoryAskRequest): ApiResult<StoryAskDto>
}

/** The words kept with the star, in Lenta and in the dictionary: they belong to the account. */
interface SavedWordsSource {
    suspend fun savedWords(): ApiResult<SavedWordsDto>
    suspend fun save(word: String, saved: Boolean): ApiResult<SavedWordsDto>
}

class StoriesRepository(
    private val api: AndroidStoriesApi,
    /** `direct` or `play`: the server offers no purchase to the second. */
    private val channel: String,
    private val accessToken: suspend () -> ApiResult<String>,
    private val onSessionExpired: suspend () -> Unit = {},
) : StoriesSource, SavedWordsSource {

    override suspend fun feed(language: String, series: String?, part: Int?) =
        signedIn({ it.ok }) { api.feed(it, StoriesFeedRequest(language, channel, series, part)) }

    override suspend fun start(language: String, series: String, part: Int) =
        signedIn({ it.ok }) { api.start(it, StoryStartRequest(language, channel, series, part)) }

    override suspend fun finish(series: String, part: Int, answer: Int?, lookups: Map<String, Int>) =
        signedIn({ it.ok }) { api.finish(it, StoryFinishRequest(series, part, answer, lookups)) }

    override suspend fun seen(parts: List<StorySeenDto>) =
        signedIn({ it.ok }) { api.seen(it, StoriesSeenRequest(parts)) }

    override suspend fun savedWords() = signedIn({ it.ok }) { api.words(it, SavedWordsRequest()) }

    override suspend fun save(word: String, saved: Boolean) =
        signedIn({ it.ok }) { api.words(it, SavedWordsRequest(word, saved)) }

    override suspend fun ask(question: StoryAskRequest) = signedIn({ it.ok }) { api.ask(it, question) }

    private suspend fun <T : Any> signedIn(ok: (T) -> Boolean, call: suspend (String) -> Response<T>): ApiResult<T> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall(DiagTags.STORIES, token) { call("Bearer $token") }
        if (result is ApiResult.Failure && result.error is ApiError.SessionExpired) onSessionExpired()
        return if (result is ApiResult.Success && !ok(result.value)) ApiResult.Failure(ApiError.Unknown) else result
    }
}
