package com.pomp.hskai.data.repository

import com.pomp.hskai.core.audio.TtsCache
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.settings.LessonResumePoint
import com.pomp.hskai.core.hanzi.CharacterStrokes
import com.pomp.hskai.core.time.AppClock
import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.data.local.BundledStrokes
import com.pomp.hskai.data.local.WordAudioSource
import androidx.compose.ui.geometry.Offset
import com.pomp.hskai.core.diagnostics.DiagTags
import com.pomp.hskai.core.network.apiCall
import com.pomp.hskai.data.api.AndroidCourseApi
import com.pomp.hskai.data.api.AndroidFoundationApi
import com.pomp.hskai.data.api.CourseCompleteRequest
import com.pomp.hskai.data.api.CourseCompleteResponse
import com.pomp.hskai.data.api.CourseLessonResponse
import com.pomp.hskai.data.api.LessonUnlockRequest
import com.pomp.hskai.data.api.LessonUnlockResponse
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseTrackSwitchRequest
import com.pomp.hskai.data.api.Hsk30PromoMarkResponse
import com.pomp.hskai.data.api.CourseMistakeDto
import com.pomp.hskai.data.api.CourseRunReportDto
import com.pomp.hskai.data.api.FoundationCompleteRequest
import com.pomp.hskai.data.api.FoundationCompleteResponse
import com.pomp.hskai.data.api.FoundationResponseDto
import com.pomp.hskai.data.api.LanguageRequest
import com.pomp.hskai.data.api.NotificationsRequest
import com.pomp.hskai.data.api.OkResponse
import com.pomp.hskai.data.api.QuestChestRequest
import com.pomp.hskai.data.api.QuestChestResponse
import com.pomp.hskai.data.api.QuestFriendRequest
import com.pomp.hskai.data.api.QuestFriendResponse
import com.pomp.hskai.data.api.RewardChestOpenResponse
import com.pomp.hskai.data.lesson.LessonParser
import com.pomp.hskai.data.lesson.LessonPlan
import com.pomp.hskai.data.local.CourseMapCacheEntity
import com.pomp.hskai.data.local.CourseMapDao
import com.pomp.hskai.data.local.LessonCacheDao
import com.pomp.hskai.data.local.LessonCacheEntity
import com.pomp.hskai.domain.model.CourseMap
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.Lesson
import java.io.ByteArrayOutputStream
import java.util.TimeZone
import java.util.UUID
import kotlinx.coroutines.CoroutineDispatcher
import com.pomp.hskai.core.time.PhoneLook
import com.pomp.hskai.core.time.ServerClock
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.json.Json

data class CourseMapSnapshot(
    val map: CourseMap,
    val isStale: Boolean,
    val fetchedAtMillis: Long,
    val refreshError: ApiError? = null,
    /** Live response only: never replay a purchase prompt from disk. */
    val proExpiryNotice: String? = null,
    val proExpiryTitle: String? = null,
    /** Live response only: the server's own time at this answer, kept running by the phone. */
    val answered: ServerClock? = null,
)

data class LessonSnapshot(
    val lesson: Lesson,
    val isHalfPreview: Boolean,
    val previewCardLimit: Int,
    val completionAllowed: Boolean,
    val completionError: String?,
    /** Read from disk because the request never reached the server. */
    val isStale: Boolean = false,
    /** Original served order, before optional cards are trimmed or inserted. */
    val resumeMaterialRefs: List<String> = lesson.cards.map { it.materialRef },
) {
    internal fun resumeIndex(point: LessonResumePoint): Int {
        val cards = lesson.cards
        if (point.index <= 0 && point.materialRef == null) return 0
        val exact = point.materialRef?.let { ref -> cards.indexOfFirst { it.materialRef == ref } } ?: -1
        if (exact >= 0) return exact
        // Old APK positions use the original deck. An omitted optional card
        // resumes at the next retained material, preserving teaching order.
        for (ref in resumeMaterialRefs.drop(point.index.coerceIn(0, (resumeMaterialRefs.size - 1).coerceAtLeast(0)))) {
            val index = cards.indexOfFirst { it.materialRef == ref }
            if (index >= 0) return index
        }
        return cards.lastIndex.coerceAtLeast(0)
    }

    internal fun resumePoint(index: Int): LessonResumePoint {
        val cards = lesson.cards
        val card = cards.getOrNull(index) ?: return LessonResumePoint(index)
        val canonical = resumeMaterialRefs.indexOf(card.materialRef).takeIf { it >= 0 }
            // A synthetic picture deck has no original position. If it later
            // disappears, resume at the following original card, still unshown.
            ?: cards.drop(index + 1).firstNotNullOfOrNull { next ->
                resumeMaterialRefs.indexOf(next.materialRef).takeIf { it >= 0 }
            } ?: (resumeMaterialRefs.size - 1).coerceAtLeast(0)
        return LessonResumePoint(canonical, card.materialRef)
    }
}

class CourseRepository(
    private val api: AndroidCourseApi,
    private val accessToken: suspend () -> ApiResult<String>,
    private val dao: CourseMapDao,
    private val lessonDao: LessonCacheDao? = null,
    private val json: Json,
    private val foundationApi: AndroidFoundationApi? = null,
    private val onSessionExpired: suspend () -> Unit = {},
    private val ttsCache: TtsCache? = null,
    /** The writing order shipped in the APK. Absent in tests. */
    private val bundledStrokes: BundledStrokes? = null,
    /** Immutable R2 corpus; absent in tests or when the CDN is not configured. */
    private val cdnAudio: WordAudioSource? = null,
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO,
    private val now: () -> Long = System::currentTimeMillis,
    private val timezoneOffsetMinutes: () -> Int = {
        TimeZone.getDefault().getOffset(System.currentTimeMillis()) / 60_000
    },
    /** UIUX-008: whether this device can draw a picture-deck emoji. */
    private val pictureDrawable: (String) -> Boolean = { true },
    /** This phone's clocks; absent in tests that do not ask the time. */
    private val phone: (() -> PhoneLook)? = null,
) {

    /**
     * The map already on disk, with nothing asked of the network.
     *
     * The cache used to be reachable only after a request had failed, so every
     * single open waited out a full round trip before anything was drawn —
     * with a perfectly good copy of the same screen sitting on disk. On a 4G
     * connection that is seconds of empty screen, every time, for data that
     * had not changed.
     *
     * It is not marked stale here. "Stale" means the refresh failed, and while
     * one is still in flight nobody knows that yet; the failure path below
     * still marks it, which is when the banner belongs on screen.
     */
    suspend fun cachedCourseMap(): CourseMapSnapshot? {
        val entity = dao.findMostRecent() ?: return null
        val dto = runCatching {
            json.decodeFromString(CourseMapDto.serializer(), entity.payloadJson)
        }.getOrNull() ?: return null
        return CourseMapSnapshot(
            map = CourseMapper.toDomain(dto),
            isStale = false,
            fetchedAtMillis = entity.fetchedAtMillis,
        )
    }

    suspend fun courseMap(): ApiResult<CourseMapSnapshot> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> {
                if (result.error is ApiError.SessionExpired) return result
                return cached(result.error)
            }
            is ApiResult.Success -> result.value
        }

        val sent = phone?.invoke()
        val response = apiCall(DiagTags.PROGRESS, token) {
            api.courseMap("Bearer $token", timezoneOffsetMinutes())
        }
        val received = phone?.invoke()
        return when (response) {
            is ApiResult.Failure -> {
                notifySessionExpired(response.error)
                cached(response.error)
            }
            is ApiResult.Success -> {
                val dto = response.value
                if (!dto.ok || dto.units.isEmpty()) {
                    cached(ApiError.Unknown)
                } else {
                    val fetchedAt = now()
                    if (sent != null) LearnerZone.told(sent.phone, dto.learnerZone)
                    dao.upsert(
                        CourseMapCacheEntity(
                            level = dto.level,
                            payloadJson = json.encodeToString(CourseMapDto.serializer(), dto.copy(proExpiryNotice = null, proExpiryTitle = null)),
                            fetchedAtMillis = fetchedAt,
                        )
                    )
                    ApiResult.Success(
                        CourseMapSnapshot(
                            map = CourseMapper.toDomain(dto),
                            isStale = false,
                            fetchedAtMillis = fetchedAt,
                            proExpiryNotice = dto.proExpiryNotice?.takeIf { it.matches(Regex("[a-f0-9]{64}")) },
                            proExpiryTitle = dto.proExpiryTitle?.takeIf { !it.isBlank() && it.length <= 160 },
                            answered = dto.homePresence?.serverTimeMs?.takeIf { it > 0 && sent != null && received != null }
                                ?.let { ServerClock.heard(it, sent!!.elapsed, received!!) }?.also(AppClock::heard),
                        )
                    )
                }
            }
        }
    }

    suspend fun switchCourseTrack(
        targetTrack: String,
        level: String? = null,
    ): ApiResult<OkResponse> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.switchCourseTrack(
                "Bearer $token",
                CourseTrackSwitchRequest(
                    targetTrack = targetTrack,
                    level = level,
                ),
            )
        }
        if (result is ApiResult.Success) clearCache()
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        return result
    }

    suspend fun markHsk30PromoShown(): ApiResult<Hsk30PromoMarkResponse> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.markHsk30PromoShown("Bearer $token")
        }
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        return result
    }

    suspend fun foundation(): ApiResult<FoundationResponseDto> {
        val transport = foundationApi ?: return ApiResult.Failure(ApiError.Unknown)
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall { transport.foundation("Bearer $token") }
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        if (result is ApiResult.Success) {
            val payload = result.value
            if (
                !payload.ok ||
                payload.foundation.id != FOUNDATION_ID ||
                payload.foundation.version != FOUNDATION_VERSION ||
                payload.foundation.cards.isEmpty() ||
                payload.foundation.requiredObjectives != FOUNDATION_REQUIRED_OBJECTIVES
            ) {
                return ApiResult.Failure(ApiError.Unknown)
            }
        }
        return result
    }

    suspend fun completeFoundation(
        speakingBonus: Boolean,
        eventId: String = newFoundationEventId(),
    ): ApiResult<FoundationCompleteResponse> {
        val transport = foundationApi ?: return ApiResult.Failure(ApiError.Unknown)
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = withTimeoutOrNull(FOUNDATION_SAVE_TIMEOUT_MILLIS) {
            apiCall {
                transport.completeFoundation(
                    "Bearer $token",
                    FoundationCompleteRequest(
                        foundationId = FOUNDATION_ID,
                        foundationVersion = FOUNDATION_VERSION,
                        speakingBonus = speakingBonus,
                        eventId = eventId,
                    ),
                )
            }
        } ?: ApiResult.Failure(ApiError.Timeout)

        if (
            result is ApiResult.Success &&
            result.value.ok &&
            result.value.foundation.completed
        ) {
            return result
        }
        if (result is ApiResult.Failure && result.error is ApiError.SessionExpired) {
            notifySessionExpired(result.error)
            return result
        }

        /*
         * A slow connection can lose the POST response after the server has
         * already committed the idempotent event. Re-read the canonical status
         * before telling the learner to retry; otherwise Continue appears
         * stuck even though Starter 0 is complete on the server.
         */
        val confirmed = foundation()
        if (confirmed is ApiResult.Success && confirmed.value.status.completed) {
            return ApiResult.Success(
                FoundationCompleteResponse(
                    ok = true,
                    duplicate = true,
                    foundation = confirmed.value.status,
                )
            )
        }

        val failure = when (result) {
            is ApiResult.Failure -> result
            is ApiResult.Success -> ApiResult.Failure(ApiError.Unknown)
        }
        notifySessionExpired(failure.error)
        return failure
    }

    /** Read-only quiz material, deliberately separate from the playable lesson/cache. */
    suspend fun skipTestQuestions(
        level: String,
        lessonOrder: Int,
        language: AppLanguage,
    ): ApiResult<List<ChoiceCard>> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        return when (val result = apiCall { api.skipTestQuestions("Bearer $token", lessonOrder) }) {
            is ApiResult.Failure -> {
                notifySessionExpired(result.error)
                result
            }
            is ApiResult.Success -> {
                val response = result.value
                val requestedLevel = level.trim().lowercase()
                if (!response.ok || response.level.trim().lowercase() != requestedLevel ||
                    response.lessonOrder != lessonOrder
                ) return ApiResult.Failure(ApiError.Unknown)
                val sourceRef = Regex(
                    "lesson:${Regex.escape(requestedLevel)}:$lessonOrder:section:[1-9][0-9]*:card:[1-9][0-9]*"
                )
                val questions = response.questions.map { question ->
                    if (!sourceRef.matches(question.materialRef)) {
                        return ApiResult.Failure(ApiError.Unknown)
                    }
                    val parsed = LessonParser.parseSkipQuestion(
                        card = question.card,
                        language = language,
                        materialRef = question.materialRef,
                    ) ?: return ApiResult.Failure(ApiError.Unknown)
                    if (parsed.options.size < 2 || parsed.correctIndex !in parsed.options.indices) {
                        return ApiResult.Failure(ApiError.Unknown)
                    }
                    parsed
                }
                ApiResult.Success(questions)
            }
        }
    }

    suspend fun lesson(
        level: String,
        lessonOrder: Int,
        language: AppLanguage,
        /** The ad view that opened this lesson, when one did. */
        accessRef: String = "",
    ): ApiResult<LessonSnapshot> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return cachedLesson(level, lessonOrder, language, result.error)
            is ApiResult.Success -> result.value
        }
        return when (
            val result = apiCall(DiagTags.LESSON_OPEN, token) { api.lesson("Bearer $token", lessonOrder, accessRef) }
        ) {
            is ApiResult.Failure -> {
                notifySessionExpired(result.error)
                cachedLesson(level, lessonOrder, language, result.error)
            }
            is ApiResult.Success -> {
                val envelope = result.value
                val snapshot = snapshotOf(envelope, level, lessonOrder, language)
                    ?: return ApiResult.Failure(ApiError.Unknown)
                // Written only now, after the server said yes and the payload
                // parsed. A malformed or refused lesson is never stored.
                lessonDao?.upsert(
                    LessonCacheEntity(
                        level = level.trim().lowercase(),
                        lessonOrder = lessonOrder,
                        envelopeJson = json.encodeToString(
                            CourseLessonResponse.serializer(),
                            envelope,
                        ),
                        fetchedAtMillis = now(),
                    )
                )
                ApiResult.Success(snapshot)
            }
        }
    }

    /**
     * Builds the snapshot, or null when the envelope does not agree with what
     * was asked for.
     *
     * One path for fresh and cached envelopes alike, so a lesson off the disk
     * can never come out more permissive than the server last made it.
     */
    private fun snapshotOf(
        envelope: CourseLessonResponse,
        level: String,
        lessonOrder: Int,
        language: AppLanguage,
        isStale: Boolean = false,
    ): LessonSnapshot? {
        val requestedLevel = level.trim().lowercase()
        val responseLevel = envelope.level.trim().lowercase()
        if (
            !envelope.ok ||
            envelope.lessonOrder != lessonOrder ||
            responseLevel != requestedLevel ||
            envelope.previewHalf == envelope.completionAllowed
        ) {
            return null
        }
        val parsed = runCatching {
            LessonParser.parse(
                payload = envelope.lesson,
                level = responseLevel,
                lessonOrder = lessonOrder,
                language = language,
            )
        }.getOrNull()
        val cardCount = parsed?.cards?.size ?: 0
        if (
            parsed == null ||
            cardCount <= 0 ||
            envelope.totalCards != cardCount ||
            envelope.previewCardLimit !in 1..cardCount
        ) {
            return null
        }
        // UIUX-008: the learner's lesson-length plan and picture deck, applied
        // after the total_cards check above so that check keeps counting the
        // lesson the server served. A preview or a disk copy shows the lesson
        // as served: the deck needs the network to score, and a preview's
        // card limit is counted on the unplanned lesson.
        val lesson = if (envelope.completionAllowed && !isStale) {
            runCatching {
                LessonPlan.apply(parsed, envelope.lesson, language, pictureDrawable)
            }.getOrDefault(parsed).takeIf { it.cards.isNotEmpty() } ?: parsed
        } else {
            parsed
        }
        val limit = if (envelope.completionAllowed) {
            lesson.cards.size
        } else {
            envelope.previewCardLimit.coerceIn(1, cardCount)
        }
        return LessonSnapshot(
            lesson = lesson,
            isHalfPreview = envelope.previewHalf,
            previewCardLimit = limit,
            completionAllowed = envelope.completionAllowed,
            completionError = envelope.completionError,
            isStale = isStale,
            resumeMaterialRefs = parsed.cards.map { it.materialRef },
        )
    }

    /**
     * The lesson as it was last served, for a request that never got an answer.
     *
     * Deliberately narrower than the course map's fallback: only [ApiError.Offline]
     * and [ApiError.Timeout] qualify. If the server answered at all — a spent
     * allowance, a lesson that is no longer unlocked, an expired session — that
     * answer stands, and the disk copy must not talk over it.
     *
     * Serving it grants nothing new. The backend spends the daily slot on the
     * GET itself, so every row in this table is a lesson already paid for, and
     * reopening one has never cost a second slot.
     */
    private suspend fun cachedLesson(
        level: String,
        lessonOrder: Int,
        language: AppLanguage,
        error: ApiError,
    ): ApiResult<LessonSnapshot> {
        if (error !is ApiError.Offline && error !is ApiError.Timeout) {
            return ApiResult.Failure(error)
        }
        val row = lessonDao?.find(level.trim().lowercase(), lessonOrder)
            ?: return ApiResult.Failure(error)
        val envelope = runCatching {
            json.decodeFromString(CourseLessonResponse.serializer(), row.envelopeJson)
        }.getOrNull() ?: return ApiResult.Failure(error)
        val snapshot = snapshotOf(envelope, level, lessonOrder, language, isStale = true)
            ?: return ApiResult.Failure(error)
        return ApiResult.Success(snapshot)
    }

    /** Stroke outlines for one character; the server proxies and caches them. */
    suspend fun strokes(char: String): ApiResult<CharacterStrokes> {
        val single = char.trim()
        if (single.length != 1) return ApiResult.Failure(ApiError.Unknown)

        // The APK carries every character the dictionary can open, so the
        // writing order draws with no connection and without a round trip for
        // something that only changes with a release. Anything outside that
        // set — a character met in a lesson, say — still asks the server.
        bundledStrokes?.find(single)?.let { return ApiResult.Success(it) }

        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        return when (val result = apiCall { api.stroke("Bearer $token", single) }) {
            is ApiResult.Failure -> result
            is ApiResult.Success -> ApiResult.Success(
                CharacterStrokes(
                    outlines = result.value.strokes,
                    // A payload without medians still draws; the stroke simply
                    // appears whole instead of being written.
                    medians = result.value.medians.map { points ->
                        points.mapNotNull { point ->
                            if (point.size >= 2) Offset(point[0], point[1]) else null
                        }
                    },
                )
            )
        }
    }

    suspend fun ttsAudio(text: String): ApiResult<ByteArray> {
        val phrase = text.trim()
        if (phrase.isEmpty() || phrase.length > MAX_TTS_TEXT_LENGTH || !CJK.containsMatchIn(phrase)) {
            return ApiResult.Failure(ApiError.Unknown)
        }
        // Served before the token is asked for, and deliberately so: the phrase
        // is already drawn on the screen that is asking to hear it, so replaying
        // our own copy of its audio opens nothing a session would have gated.
        // It also makes the second tap instant and survives a dropped network.
        // Permanent disk cache first: an already played phrase must never
        // touch the CDN, the API or the authentication service again.
        val cacheKey = ttsCacheKey(phrase)
        ttsCache?.read(cacheKey)?.let { return ApiResult.Success(it) }
        // Public, pre-generated audio bypasses Railway and synthesis.
        // On the first successful fetch, save permanently for offline replay.
        cdnAudio?.find(phrase)?.let { audio ->
            ttsCache?.write(cacheKey, audio)
            return ApiResult.Success(audio)
        }
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        return when (
            val result = apiCall {
                api.tts(
                    authorization = "Bearer $token",
                    text = phrase,
                    rate = DEFAULT_TTS_RATE,
                )
            }
        ) {
            is ApiResult.Failure -> {
                notifySessionExpired(result.error)
                result
            }
            is ApiResult.Success -> withContext(ioDispatcher) {
                val body = result.value
                val declared = body.contentLength()
                if (declared > MAX_TTS_AUDIO_BYTES) {
                    body.close()
                    return@withContext ApiResult.Failure(ApiError.Unknown)
                }
                runCatching {
                    body.byteStream().use { input ->
                        val output = ByteArrayOutputStream()
                        val buffer = ByteArray(TTS_BUFFER_BYTES)
                        while (true) {
                            val read = input.read(buffer)
                            if (read < 0) break
                            if (output.size() + read > MAX_TTS_AUDIO_BYTES) {
                                throw IllegalStateException("TTS response exceeds limit")
                            }
                            output.write(buffer, 0, read)
                        }
                        output.toByteArray().takeIf { it.isNotEmpty() }
                            ?: throw IllegalStateException("Empty TTS response")
                    }
                }.fold(
                    onSuccess = {
                        ttsCache?.write(cacheKey, it)
                        ApiResult.Success(it)
                    },
                    onFailure = { ApiResult.Failure(ApiError.Unknown) },
                )
            }
        }
    }

    /** Rate is part of the key: the same phrase sounds different slowed down. */
    private fun ttsCacheKey(phrase: String): String = "$DEFAULT_TTS_RATE|$phrase"

    /**
     * Opens a not-yet-reached lesson after the skip-ahead test, the way the
     * Mini App has always allowed.
     *
     * The score is reported, not enforced: the server records it and opens the
     * lesson either way, and a spent daily allowance is refused there rather
     * than guessed at here.
     */
    suspend fun unlockLesson(
        lessonOrder: Int,
        score: Int,
        expectedLevel: String,
    ): ApiResult<LessonUnlockResponse> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall(DiagTags.LESSON_OPEN, token) {
            api.unlockLesson(
                "Bearer $token",
                LessonUnlockRequest(
                    lessonOrder = lessonOrder,
                    score = score,
                    expectedLevel = expectedLevel.trim().lowercase(),
                ),
            )
        }
        if (result is ApiResult.Success && (!result.value.ok ||
            result.value.lessonOrder != lessonOrder ||
            result.value.completedLessonsCount < lessonOrder - 1)
        ) return ApiResult.Failure(ApiError.Unknown)
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        // The map's progress moved on the server, so the cached copy is stale.
        if (result is ApiResult.Success) clearCache()
        return result
    }

    suspend fun completeLesson(
        lessonOrder: Int,
        expectedLevel: String,
        eventId: String = newEventId(),
        mistakes: List<CourseMistakeDto> = emptyList(),
        accessRef: String = "",
        run: CourseRunReportDto? = null,
    ): ApiResult<CourseCompleteResponse> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall(DiagTags.LESSON_COMPLETE, token) {
            api.complete(
                "Bearer $token",
                CourseCompleteRequest(
                    lessonOrder = lessonOrder,
                    eventId = eventId,
                    expectedLevel = expectedLevel.trim().lowercase(),
                    accessRef = accessRef,
                    mistakes = mistakes,
                    run = run,
                ),
            )
        }
        if (result is ApiResult.Success && !result.value.ok) {
            return ApiResult.Failure(ApiError.Unknown)
        }
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        return result
    }

    suspend fun openRewardChest(): ApiResult<RewardChestOpenResponse> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall { api.openRewardChest("Bearer $token") }
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        return result
    }

    suspend fun openQuestChest(chest: String, day: String): ApiResult<QuestChestResponse> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall(DiagTags.QUESTS, token) {
            api.openQuestChest("Bearer $token", QuestChestRequest(chest = chest, day = day))
        }
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        return result
    }

    /** One command of the week with a friend; the answer carries the new state of Quests. */
    suspend fun questFriend(request: QuestFriendRequest): ApiResult<QuestFriendResponse> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall(DiagTags.QUESTS, token) { api.questFriend("Bearer $token", request) }
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        return result
    }

    suspend fun setLanguage(language: AppLanguage): ApiResult<OkResponse> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.setLanguage("Bearer $token", LanguageRequest(language.backendCode))
        }
        if (result is ApiResult.Success) dao.clear()
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        return result
    }

    suspend fun setNotifications(enabled: Boolean): ApiResult<OkResponse> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall {
            api.setNotifications("Bearer $token", NotificationsRequest(enabled))
        }
        if (result is ApiResult.Failure) notifySessionExpired(result.error)
        return result
    }

    suspend fun clearCache() {
        dao.clear()
        lessonDao?.clear()
        // Never erase downloaded pronunciations when account state or lessons change.
    }

    private suspend fun cached(error: ApiError): ApiResult<CourseMapSnapshot> {
        if (error is ApiError.SessionExpired) return ApiResult.Failure(error)
        val entity = dao.findMostRecent() ?: return ApiResult.Failure(error)
        val dto = runCatching {
            json.decodeFromString(CourseMapDto.serializer(), entity.payloadJson)
        }.getOrNull() ?: return ApiResult.Failure(error)
        return ApiResult.Success(
            CourseMapSnapshot(
                map = CourseMapper.toDomain(dto),
                isStale = true,
                fetchedAtMillis = entity.fetchedAtMillis,
                refreshError = error,
            )
        )
    }

    private suspend fun notifySessionExpired(error: ApiError) {
        if (error is ApiError.SessionExpired) onSessionExpired()
    }

    companion object {
        private const val MAX_TTS_TEXT_LENGTH = 240
        private const val MAX_TTS_AUDIO_BYTES = 16 * 1024 * 1024
        private const val TTS_BUFFER_BYTES = 8 * 1024
        private const val DEFAULT_TTS_RATE = "-10%"
        private const val FOUNDATION_ID = "starter0_hsk1"
        private const val FOUNDATION_VERSION = 1
        private const val FOUNDATION_SAVE_TIMEOUT_MILLIS = 30_000L
        private val FOUNDATION_REQUIRED_OBJECTIVES = listOf("meaning", "build", "listen")
        private val CJK = Regex("[\\u4E00-\\u9FFF]")

        /**
         * A plain UUIDv4. The Learning Loop result is joined to the lesson by
         * this id (the receipt's `shown` sends it as `session_id`), and the
         * server accepts only a canonical UUID there.
         */
        fun newEventId(): String = UUID.randomUUID().toString()

        fun newFoundationEventId(): String =
            "android:foundation:" + UUID.randomUUID().toString().replace("-", "")
    }
}
