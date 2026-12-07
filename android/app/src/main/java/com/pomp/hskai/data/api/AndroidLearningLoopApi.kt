package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.Headers
import retrofit2.http.POST

/** The one capability this client declares; the server, not the phone, decides the arm. */
const val LEARNING_LOOP_CAPABILITY_HEADER = "X-HSK-Course-Capabilities: learning_loop_v1"

/**
 * Learning Loop receipts (task 3.4): one scene or mission after its anchor
 * card, bound to a private server receipt. The owner comes from the Bearer
 * token only. Text, voice and grading keys come from the frozen receipt; the
 * phone names a receipt, its purpose and, for audio, a line position.
 */
interface AndroidLearningLoopApi {
    @Headers(LEARNING_LOOP_CAPABILITY_HEADER)
    @POST("api/v3/android/learning-loop/receipts/issue")
    suspend fun issue(
        @Header("Authorization") authorization: String,
        @Body body: LoopIssueRequestDto,
    ): Response<LoopIssueResponseDto>

    @Headers(LEARNING_LOOP_CAPABILITY_HEADER)
    @POST("api/v3/android/learning-loop/receipts/start")
    suspend fun start(
        @Header("Authorization") authorization: String,
        @Body body: LoopOwnedRequestDto,
    ): Response<LoopStartResponseDto>

    @Headers(LEARNING_LOOP_CAPABILITY_HEADER)
    @POST("api/v3/android/learning-loop/receipts/shown")
    suspend fun shown(
        @Header("Authorization") authorization: String,
        @Body body: LoopShownRequestDto,
    ): Response<LoopShownResponseDto>

    @Headers(LEARNING_LOOP_CAPABILITY_HEADER)
    @POST("api/v3/android/learning-loop/receipts/answer")
    suspend fun answer(
        @Header("Authorization") authorization: String,
        @Body body: LoopAnswerRequestDto,
    ): Response<LoopAnswerResponseDto>

    @Headers(LEARNING_LOOP_CAPABILITY_HEADER)
    @POST("api/v3/android/learning-loop/receipts/audio")
    suspend fun audio(
        @Header("Authorization") authorization: String,
        @Body body: LoopAudioRequestDto,
    ): Response<ResponseBody>

    /** A passive exit/audio/fallback fact (4.2); the body is not read. */
    @Headers(LEARNING_LOOP_CAPABILITY_HEADER)
    @POST("api/v3/android/learning-loop/receipts/observe")
    suspend fun observe(
        @Header("Authorization") authorization: String,
        @Body body: LoopObserveRequestDto,
    ): Response<ResponseBody>

    @Headers(LEARNING_LOOP_CAPABILITY_HEADER)
    @POST("api/v3/android/learning-loop/collection")
    suspend fun collection(
        @Header("Authorization") authorization: String,
        @Body body: LoopCollectionRequestDto,
    ): Response<LoopCollectionResponseDto>
}

@Serializable
data class LoopIssueRequestDto(
    @SerialName("request_id") val requestId: String,
    @SerialName("level") val level: String,
    @SerialName("lesson_order") val lessonOrder: Int,
    @SerialName("language") val language: String,
    @SerialName("item_id") val itemId: String,
    @SerialName("purpose") val purpose: String,
)

/**
 * Closed vocabulary only (kind/reason); [pendingMs] is how long it waited on
 * the phone. The server stamps the fact when it accepts it.
 */
@Serializable
data class LoopObserveRequestDto(
    @SerialName("receipt_id") val receiptId: String,
    @SerialName("purpose") val purpose: String,
    @SerialName("kind") val kind: String,
    @SerialName("reason") val reason: String,
    @SerialName("pending_ms") val pendingMs: Long,
)

@Serializable
data class LoopOwnedRequestDto(
    @SerialName("receipt_id") val receiptId: String,
    @SerialName("purpose") val purpose: String,
)

@Serializable
data class LoopShownRequestDto(
    @SerialName("receipt_id") val receiptId: String,
    @SerialName("purpose") val purpose: String,
    /** The lesson attempt's UUID; the completion sends the same value as its event id. */
    @SerialName("session_id") val sessionId: String,
)

/** Exactly one of [selectedIndex] / [selectedTokens]; the other is null and not sent. */
@Serializable
data class LoopAnswerRequestDto(
    @SerialName("receipt_id") val receiptId: String,
    @SerialName("purpose") val purpose: String,
    @SerialName("selected_index") val selectedIndex: Int? = null,
    @SerialName("selected_tokens") val selectedTokens: List<String>? = null,
)

@Serializable
data class LoopAudioRequestDto(
    @SerialName("receipt_id") val receiptId: String,
    @SerialName("purpose") val purpose: String,
    /** `turn`, `model` or `continuation`. */
    @SerialName("part") val part: String,
    @SerialName("index") val index: Int = 0,
)

@Serializable
data class LoopCollectionRequestDto(
    // No default: the shared Json omits defaults, and the server's own is 20.
    @SerialName("limit") val limit: Int,
)

@Serializable
data class LoopIssueResponseDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("enabled") val enabled: Boolean = false,
    @SerialName("receipt") val receipt: LoopReceiptDto? = null,
)

@Serializable
data class LoopReceiptDto(
    @SerialName("id") val id: String = "",
    @SerialName("request_id") val requestId: String = "",
    @SerialName("purpose") val purpose: String = "",
    @SerialName("started") val started: Boolean = false,
    @SerialName("key_exposed") val keyExposed: Boolean = false,
    @SerialName("question") val question: LoopQuestionDto = LoopQuestionDto(),
    @SerialName("presentation") val presentation: LoopPresentationDto? = null,
)

/**
 * Public question. A mission never carries [answerIndex]/[answerTokens]
 * before its server verdict; only a formative scene's receipt is key-exposed.
 */
@Serializable
data class LoopQuestionDto(
    @SerialName("prompt") val prompt: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("translation") val translation: String = "",
    @SerialName("options") val options: List<String>? = null,
    @SerialName("tokens") val tokens: List<String>? = null,
    @SerialName("answer_index") val answerIndex: Int? = null,
    @SerialName("answer_tokens") val answerTokens: List<String>? = null,
)

@Serializable
data class LoopPresentationDto(
    @SerialName("family") val family: String = "",
    @SerialName("scene_label") val sceneLabel: String = "",
    @SerialName("setting") val setting: String? = null,
    @SerialName("partner") val partner: String? = null,
    @SerialName("learner_speaker") val learnerSpeaker: String = "B",
    @SerialName("turns") val turns: List<LoopTurnDto> = emptyList(),
)

@Serializable
data class LoopTurnDto(
    @SerialName("speaker") val speaker: String = "",
    @SerialName("zh") val zh: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("translation") val translation: String = "",
)

@Serializable
data class LoopStartResponseDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("started") val started: Boolean = false,
)

@Serializable
data class LoopShownResponseDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("shown") val shown: Boolean = false,
)

@Serializable
data class LoopAnswerResponseDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("correct") val correct: Boolean = false,
    @SerialName("unaided") val unaided: Boolean = false,
    @SerialName("verified") val verified: Boolean = false,
    @SerialName("feedback") val feedback: LoopFeedbackDto = LoopFeedbackDto(),
    @SerialName("presentation") val presentation: LoopRevealDto? = null,
)

@Serializable
data class LoopFeedbackDto(
    @SerialName("correct_index") val correctIndex: Int? = null,
    @SerialName("correct_answer") val correctAnswer: String = "",
)

/** Disclosed only after the first accepted answer: the model line and the rest of the talk. */
@Serializable
data class LoopRevealDto(
    @SerialName("model") val model: LoopTurnDto? = null,
    @SerialName("continuation") val continuation: List<LoopTurnDto> = emptyList(),
)

@Serializable
data class LoopCollectionResponseDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("enabled") val enabled: Boolean = false,
    @SerialName("collection") val collection: LoopCollectionDto? = null,
)

@Serializable
data class LoopCollectionDto(
    @SerialName("scope") val scope: LoopCollectionScopeDto = LoopCollectionScopeDto(),
    @SerialName("vocabulary_words") val vocabularyWords: Int = 0,
    @SerialName("exposed_words") val exposedWords: Int = 0,
    @SerialName("skill_counts") val skillCounts: Map<String, LoopSkillCountDto> = emptyMap(),
    @SerialName("items") val items: List<LoopWordDto> = emptyList(),
)

@Serializable
data class LoopCollectionScopeDto(
    @SerialName("level") val level: String = "",
    @SerialName("levels") val levels: List<String> = emptyList(),
    @SerialName("kind") val kind: String = "current_band",
    @SerialName("receipt_history") val receiptHistory: String = "retained",
    @SerialName("completion_history") val completionHistory: String = "retained",
    @SerialName("vocabulary_limit_reached") val vocabularyLimitReached: Boolean = false,
)

@Serializable
data class LoopSkillCountDto(
    @SerialName("assessed_words") val assessedWords: Int = 0,
)

@Serializable
data class LoopWordDto(
    @SerialName("zh") val zh: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("translation") val translation: String = "",
    @SerialName("modes") val modes: Map<String, LoopWordModeDto> = emptyMap(),
)

@Serializable
data class LoopWordModeDto(
    @SerialName("due_for_review") val dueForReview: Boolean = false,
)
