package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

/** Lenta (`app/api/story_series.py`): the server decides what comes next, what is open today and what is right. */
interface AndroidStoriesApi {
    @POST("api/v3/android/stories/feed")
    suspend fun feed(
        @Header("Authorization") authorization: String,
        @Body body: StoriesFeedRequest,
    ): Response<StoriesFeedDto>

    @POST("api/v3/android/stories/start")
    suspend fun start(
        @Header("Authorization") authorization: String,
        @Body body: StoryStartRequest,
    ): Response<StoryStartDto>

    @POST("api/v3/android/stories/finish")
    suspend fun finish(
        @Header("Authorization") authorization: String,
        @Body body: StoryFinishRequest,
    ): Response<StoryFinishDto>

    @POST("api/v3/android/stories/seen")
    suspend fun seen(
        @Header("Authorization") authorization: String,
        @Body body: StoriesSeenRequest,
    ): Response<StoriesSeenDto>

    @POST("api/v3/android/stories/words")
    suspend fun words(
        @Header("Authorization") authorization: String,
        @Body body: SavedWordsRequest,
    ): Response<SavedWordsDto>

    @POST("api/v3/android/stories/ask")
    suspend fun ask(
        @Header("Authorization") authorization: String,
        @Body body: StoryAskRequest,
    ): Response<StoryAskDto>
}

/** [series] puts one first, with [part] it opens there. */
@Serializable
data class StoriesFeedRequest(
    @SerialName("language") val language: String,
    @SerialName("channel") val channel: String,
    @SerialName("series") val series: String? = null,
    @SerialName("part") val part: Int? = null,
)

@Serializable
data class StoriesFeedDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("limit") val limit: StoriesLimitDto = StoriesLimitDto(),
    @SerialName("saved") val saved: List<String> = emptyList(),
    @SerialName("new") val new: List<String> = emptyList(),
    @SerialName("due") val due: List<String> = emptyList(),
    @SerialName("series") val series: List<StoryCardDto> = emptyList(),
    @SerialName("parts") val parts: List<StoryPartDto> = emptyList(),
)

/** New parts left today; null is without a limit. With none left it is the refusal of the next one, ahead of it. */
@Serializable
data class StoriesLimitDto(
    @SerialName("remaining") val remaining: Int? = null,
    @SerialName("allowed") val allowed: Boolean = true,
    @SerialName("limit_text") val limitText: String? = null,
    @SerialName("reset_at") val resetAt: String? = null,
    @SerialName("offer") val offer: ProOfferDto? = null,
)

@Serializable
data class StoryCardDto(
    @SerialName("series") val series: String,
    @SerialName("title") val title: String = "",
    @SerialName("next") val next: Int? = null,
    @SerialName("parts") val parts: List<Int> = emptyList(),
    @SerialName("done") val done: List<Int> = emptyList(),
    /** Its next part was swiped away: it does not come by itself any more. */
    @SerialName("left") val left: Boolean = false,
    @SerialName("poster") val poster: String = "",
    @SerialName("ratio") val ratio: Float = 0f,
    /** Who made the film, only when the owner has named somebody. */
    @SerialName("credit") val credit: String? = null,
)

/** Everything the screen needs for one part. [video] is null while today's limit keeps it closed. */
@Serializable
data class StoryPartDto(
    @SerialName("series") val series: String,
    @SerialName("part") val part: Int,
    @SerialName("seconds") val seconds: Float = 0f,
    @SerialName("ratio") val ratio: Float = 0f,
    @SerialName("video") val video: String? = null,
    /** The same picture for a slow connection. */
    @SerialName("light") val light: String? = null,
    @SerialName("poster") val poster: String = "",
    @SerialName("end") val end: String = "",
    /** The second Lenta was closed at in the middle of this part; it goes on from there. */
    @SerialName("place") val place: Int? = null,
    @SerialName("lines") val lines: List<StoryLineDto> = emptyList(),
    @SerialName("words") val words: Map<String, StoryWordDto> = emptyMap(),
    @SerialName("chars") val chars: Map<String, StoryCharDto> = emptyMap(),
)

@Serializable
data class StoryLineDto(
    @SerialName("at") val at: Float = 0f,
    @SerialName("to") val to: Float = 0f,
    @SerialName("zh") val zh: String = "",
    @SerialName("tr") val tr: String = "",
    @SerialName("words") val words: List<String> = emptyList(),
    /** Ready questions: each is a question and its checked answer. */
    @SerialName("ask") val ask: List<List<String>> = emptyList(),
)

@Serializable
data class StoryWordDto(
    @SerialName("p") val pinyin: String = "",
    @SerialName("m") val meaning: String = "",
    @SerialName("g") val gloss: String = "",
    /** The dictionary words that say a word without a recording of its own. */
    @SerialName("say") val say: List<String> = emptyList(),
    /** An example: hanzi, pinyin, translation. */
    @SerialName("ex") val example: List<String> = emptyList(),
)

@Serializable
data class StoryCharDto(
    /** Each part of the character: itself, its pinyin, its meaning. */
    @SerialName("parts") val parts: List<List<String?>> = emptyList(),
    @SerialName("hint") val hint: String = "",
)

@Serializable
data class StoryStartRequest(
    @SerialName("language") val language: String,
    @SerialName("channel") val channel: String,
    @SerialName("series") val series: String,
    @SerialName("part") val part: Int,
)

@Serializable
data class StoryStartDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("video") val video: String? = null,
    @SerialName("light") val light: String? = null,
    @SerialName("remaining") val remaining: Int? = null,
    /** Comes with the last free part of the day. */
    @SerialName("limit") val limit: StoriesLimitDto? = null,
    @SerialName("check") val check: StoryCheckDto = StoryCheckDto(),
)

@Serializable
data class StoryCheckDto(
    @SerialName("word") val word: String = "",
    @SerialName("options") val options: List<String> = emptyList(),
    @SerialName("right") val right: Int = 0,
)

@Serializable
data class StoryFinishRequest(
    @SerialName("series") val series: String,
    @SerialName("part") val part: Int,
    /** Null: the part was watched to its end and its question left without an answer. */
    @SerialName("answer") val answer: Int?,
    /** How often each word was opened; sent once, with the end of the part. */
    @SerialName("lookups") val lookups: Map<String, Int>,
)

@Serializable
data class StoryFinishDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("correct") val correct: Boolean? = null,
    @SerialName("right") val right: Int? = null,
    @SerialName("next") val next: Int? = null,
)

/** What became of films that are not over. */
@Serializable
data class StoriesSeenRequest(
    @SerialName("parts") val parts: List<StorySeenDto>,
)

@Serializable
data class StorySeenDto(
    @SerialName("series") val series: String,
    @SerialName("part") val part: Int,
    /** How many of its seconds were played. */
    @SerialName("seconds") val seconds: Int,
    /** Where Lenta was closed in it. Null: it was swiped away. */
    @SerialName("place") val place: Int? = null,
)

@Serializable
data class StoriesSeenDto(
    @SerialName("ok") val ok: Boolean = false,
)

/** Without a [word]: the list. With one: save it, or take it out. */
@Serializable
data class SavedWordsRequest(
    @SerialName("word") val word: String? = null,
    @SerialName("saved") val saved: Boolean = true,
)

@Serializable
data class SavedWordsDto(
    @SerialName("ok") val ok: Boolean = false,
    /** The newest first. */
    @SerialName("saved") val saved: List<String> = emptyList(),
    /** Names of a series that the dictionary does not have. */
    @SerialName("described") val described: Map<String, SavedWordNoteDto> = emptyMap(),
)

@Serializable
data class SavedWordNoteDto(
    @SerialName("p") val pinyin: String = "",
    @SerialName("m") val meaning: Map<String, String> = emptyMap(),
)

/** The same [id] is one question however often it is sent. */
@Serializable
data class StoryAskRequest(
    @SerialName("language") val language: String,
    @SerialName("series") val series: String,
    @SerialName("part") val part: Int,
    @SerialName("id") val id: String,
    @SerialName("line") val line: Int,
    @SerialName("word") val word: String? = null,
    @SerialName("text") val text: String,
)

@Serializable
data class StoryAskDto(
    @SerialName("ok") val ok: Boolean = false,
    /** `processing` until there is an answer: the client sends the same request again. */
    @SerialName("status") val status: String = "",
    @SerialName("text") val text: String? = null,
)
