package com.pomp.hskai.data.repository

import androidx.compose.ui.geometry.Offset
import com.pomp.hskai.core.audio.TtsCache
import com.pomp.hskai.data.local.WordAudioSource
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidCourseApi
import com.pomp.hskai.data.api.AndroidFoundationApi
import com.pomp.hskai.data.api.FoundationCompleteRequest
import com.pomp.hskai.data.api.FoundationCompleteResponse
import com.pomp.hskai.data.api.FoundationPayloadDto
import com.pomp.hskai.data.api.FoundationResponseDto
import com.pomp.hskai.data.api.CourseFoundationDto
import com.pomp.hskai.data.api.CourseCompleteRequest
import com.pomp.hskai.data.api.CourseCompleteResponse
import com.pomp.hskai.data.api.CourseLessonDto
import com.pomp.hskai.data.api.CourseLessonResponse
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseMistakeDto
import com.pomp.hskai.data.api.StrokeDataDto
import com.pomp.hskai.data.api.DictionaryResponse
import com.pomp.hskai.data.api.CourseUnitDto
import com.pomp.hskai.data.api.CourseUserDto
import com.pomp.hskai.data.api.LanguageRequest
import com.pomp.hskai.data.api.NotificationsRequest
import com.pomp.hskai.data.api.LocalizedText
import com.pomp.hskai.data.api.OkResponse
import com.pomp.hskai.data.api.QuestChestRequest
import com.pomp.hskai.data.api.QuestChestResponse
import com.pomp.hskai.data.api.QuestFriendRequest
import com.pomp.hskai.data.api.QuestFriendResponse
import com.pomp.hskai.data.api.RewardChestOpenResponse
import com.pomp.hskai.data.api.LessonUnlockRequest
import com.pomp.hskai.data.api.LessonUnlockResponse
import com.pomp.hskai.data.local.CourseMapCacheEntity
import com.pomp.hskai.data.local.CourseMapDao
import com.pomp.hskai.data.local.LessonCacheDao
import com.pomp.hskai.data.local.LessonCacheEntity
import com.pomp.hskai.domain.model.LessonAccess
import com.pomp.hskai.data.api.CourseHsk30Dto
import com.pomp.hskai.data.api.CourseHsk30PromoDto
import com.pomp.hskai.data.api.Hsk30PromoMarkResponse
import com.pomp.hskai.feature.course.CourseViewModel
import java.io.IOException
import java.net.SocketTimeoutException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.ResponseBody
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.Before
import org.junit.After
import retrofit2.Response

private class FakeCourseMapDao : CourseMapDao {
    val rows = mutableMapOf<String, CourseMapCacheEntity>()
    var clearCalls = 0

    override suspend fun find(level: String) = rows[level]

    override suspend fun findMostRecent() = rows.values.maxByOrNull { it.fetchedAtMillis }

    override suspend fun upsert(entity: CourseMapCacheEntity) {
        rows[entity.level] = entity
    }

    override suspend fun clear() {
        clearCalls++
        rows.clear()
    }
}

private class FakeLessonCacheDao : LessonCacheDao {
    val rows = mutableMapOf<Pair<String, Int>, LessonCacheEntity>()
    var clearCalls = 0

    override suspend fun find(level: String, lessonOrder: Int) = rows[level to lessonOrder]

    override suspend fun upsert(entity: LessonCacheEntity) {
        rows[entity.level to entity.lessonOrder] = entity
    }

    override suspend fun clear() {
        clearCalls++
        rows.clear()
    }
}

private class FakeTtsCache : TtsCache {
    val entries = mutableMapOf<String, ByteArray>()
    var cleared = 0

    override suspend fun read(key: String): ByteArray? = entries[key]

    override suspend fun write(key: String, audio: ByteArray) {
        entries[key] = audio
    }

    override suspend fun clear() {
        cleared++
        entries.clear()
    }
}

private val lessonPayload = Json.parseToJsonElement(
    """{"source_lesson":1,"part_no":1,"part_count":1,"checkpoint":false,"title":{"uz":"1-dars"},"subtitle":{"uz":"1-qism"},"sections":[{"section_no":1,"cards":[{"type":"pronunciation","phrase":"你好","pinyin":"nǐ hǎo","translation":{"uz":"salom"}},{"type":"tone_drill_v2"}]}]}"""
).jsonObject

private open class FakeCourseApi : AndroidCourseApi {
    var lastAuthorization: String? = null
    var lastTimezoneOffset: Int? = null

    /** Counted so a cache read can be proven to touch nothing. */
    var mapCalls = 0
    var mapTransportFailure: IOException? = null

    override suspend fun courseMap(
        authorization: String,
        timezoneOffsetMinutes: Int,
    ): Response<CourseMapDto> {
        mapCalls++
        lastAuthorization = authorization
        lastTimezoneOffset = timezoneOffsetMinutes
        mapTransportFailure?.let { throw it }
        return Response.success(sampleMap())
    }

    override suspend fun switchCourseTrack(
        authorization: String,
        body: com.pomp.hskai.data.api.CourseTrackSwitchRequest,
    ): Response<com.pomp.hskai.data.api.OkResponse> = throw NotImplementedError()

    override suspend fun markHsk30PromoShown(
        authorization: String,
    ): Response<com.pomp.hskai.data.api.Hsk30PromoMarkResponse> = throw NotImplementedError()

    override suspend fun skipTestQuestions(
        authorization: String,
        lessonOrder: Int,
    ): Response<com.pomp.hskai.data.api.CourseSkipTestResponse> = throw NotImplementedError()

    override suspend fun lesson(
        authorization: String,
        lessonOrder: Int,
        accessRef: String,
    ): Response<CourseLessonResponse> = throw NotImplementedError()

    override suspend fun stroke(
        authorization: String,
        char: String,
    ): Response<StrokeDataDto> = Response.success(
        StrokeDataDto(
            strokes = listOf("M 0 0 L 100 0 L 100 20 L 0 20 Z"),
            medians = listOf(listOf(listOf(0f, 10f), listOf(100f, 10f))),
        )
    )

    override suspend fun unlockLesson(
        authorization: String,
        body: LessonUnlockRequest,
    ): Response<LessonUnlockResponse> = throw NotImplementedError()


    var ttsCalls = 0

    override suspend fun tts(
        authorization: String,
        text: String,
        rate: String,
    ): Response<ResponseBody> {
        ttsCalls++
        return Response.success("audio".toResponseBody())
    }

    override suspend fun complete(
        authorization: String,
        body: CourseCompleteRequest,
    ): Response<CourseCompleteResponse> = throw NotImplementedError()

    override suspend fun openRewardChest(
        authorization: String,
    ): Response<RewardChestOpenResponse> = Response.success(
        RewardChestOpenResponse(ok = true, rewardType = "xp", rewardValue = 10)
    )

    override suspend fun openQuestChest(
        authorization: String,
        body: QuestChestRequest,
    ): Response<QuestChestResponse> = throw NotImplementedError()

    override suspend fun questFriend(
        authorization: String,
        body: QuestFriendRequest,
    ): Response<QuestFriendResponse> = throw NotImplementedError()

    override suspend fun setLanguage(
        authorization: String,
        body: LanguageRequest,
    ): Response<OkResponse> = Response.success(OkResponse(ok = true))

    override suspend fun setNotifications(
        authorization: String,
        body: NotificationsRequest,
    ): Response<OkResponse> = Response.success(OkResponse(ok = true))

    override suspend fun dictionary(
        authorization: String,
        ifNoneMatch: String?,
    ): Response<DictionaryResponse> = Response.success(DictionaryResponse(ok = true))
}

private open class FakeFoundationApi(
    private val completion: FoundationCompleteResponse = FoundationCompleteResponse(
        ok = true,
        foundation = CourseFoundationDto(required = true, completed = true, status = "completed"),
    ),
    private val statusCompleted: Boolean = true,
) : AndroidFoundationApi {
    var foundationCalls = 0
    var completionCalls = 0

    override suspend fun foundation(
        authorization: String,
    ): Response<FoundationResponseDto> {
        foundationCalls++
        return Response.success(
            FoundationResponseDto(
                ok = true,
                foundation = FoundationPayloadDto(
                    requiredObjectives = listOf("meaning", "build", "listen"),
                    cards = listOf(lessonPayload),
                ),
                status = CourseFoundationDto(
                    required = true,
                    completed = statusCompleted,
                    status = if (statusCompleted) "completed" else "required",
                ),
            )
        )
    }

    override suspend fun completeFoundation(
        authorization: String,
        body: FoundationCompleteRequest,
    ): Response<FoundationCompleteResponse> {
        completionCalls++
        return Response.success(completion)
    }
}

private fun sampleMap(completed: Int = 2) = CourseMapDto(
    ok = true,
    level = "hsk1",
    units = listOf(
        CourseUnitDto(
            number = 1,
            title = LocalizedText(uz = "1-dars", ru = "Урок 1", tj = "Дарси 1"),
            lessons = listOf(
                CourseLessonDto(order = 1, status = "done", completionAllowed = true),
                CourseLessonDto(order = 2, status = "done", completionAllowed = true),
                CourseLessonDto(order = 3, status = "current", previewHalf = true),
                CourseLessonDto(order = 4, status = "locked", lockedPremium = true),
            ),
        )
    ),
    progress = com.pomp.hskai.data.api.CourseProgressDto(completed = completed, xp = 120),
    user = CourseUserDto(name = "Akbar", language = "uz"),
)

class CourseRepositoryTest {

    private val json = Json { ignoreUnknownKeys = true }

    /**
     * The cache used to be reachable only after a request had failed, so every
     * open waited out a full round trip with a copy of the same screen already
     * on disk. These two pin the read that makes the app draw first.
     */
    @Test
    fun `the map on disk is returned without asking the network`() = runTest {
        val dao = FakeCourseMapDao()
        val api = FakeCourseApi()
        val repo = repository(api, dao)

        // Fill the cache the only way anything ever does: one good response.
        repo.courseMap()
        val callsAfterWarmUp = api.mapCalls

        val cached = repo.cachedCourseMap()

        assertEquals(callsAfterWarmUp, api.mapCalls)
        assertEquals(false, cached == null)
        // Not stale: a refresh has not failed, it has not been attempted.
        assertFalse(cached!!.isStale)
        assertNull(cached.refreshError)
    }

    @Test
    fun `expiry notice is present only in live map response`() = runTest {
        val token = "a".repeat(64)
        val api = object : FakeCourseApi() {
            override suspend fun courseMap(authorization: String, timezoneOffsetMinutes: Int): Response<CourseMapDto> =
                Response.success(sampleMap().copy(proExpiryNotice = token))
        }
        val repo = repository(api, FakeCourseMapDao())
        assertEquals(token, (repo.courseMap() as ApiResult.Success).value.proExpiryNotice)
        assertNull(repo.cachedCourseMap()?.proExpiryNotice)
    }

    @Test
    fun `an empty cache asks for nothing and promises nothing`() = runTest {
        val dao = FakeCourseMapDao()
        val api = FakeCourseApi()

        val cached = repository(api, dao).cachedCourseMap()

        assertNull(cached)
        assertEquals(0, api.mapCalls)
    }

    // StudyReminderCoordinator uses courseMap(), not cachedCourseMap(). A
    // failed refresh must never give it a fresh snapshot or a new receipt time.
    @Test
    fun `offline and timeout map refreshes retain stale cache without rewriting it`() = runTest {
        for ((failure, expected) in listOf(
            IOException("isolated offline fixture") to ApiError.Offline,
            SocketTimeoutException("isolated timeout fixture") to ApiError.Timeout,
        )) {
            val dao = FakeCourseMapDao()
            val api = FakeCourseApi()
            val repo = repository(api, dao)
            val online = (repo.courseMap() as ApiResult.Success).value
            val stored = dao.rows.toMap()
            api.mapTransportFailure = failure

            val offline = (repo.courseMap() as ApiResult.Success).value

            assertTrue(offline.isStale)
            assertEquals(expected, offline.refreshError)
            assertEquals(online.map, offline.map)
            assertEquals(online.fetchedAtMillis, offline.fetchedAtMillis)
            assertEquals(stored, dao.rows)
            assertEquals(2, api.mapCalls)
        }
    }

    @Test
    fun `offline token lookup cannot promote a cached map to fresh`() = runTest {
        val dao = FakeCourseMapDao()
        repository(FakeCourseApi(), dao).courseMap()
        val stored = dao.rows.toMap()
        val api = FakeCourseApi()
        val repo = repository(api, dao, token = { ApiResult.Failure(ApiError.Offline) })

        val cached = (repo.courseMap() as ApiResult.Success).value

        assertTrue(cached.isStale)
        assertEquals(ApiError.Offline, cached.refreshError)
        assertEquals(0, api.mapCalls)
        assertEquals(stored, dao.rows)
    }

    @Test
    fun `expired token cannot use a cached course map`() = runTest {
        val dao = FakeCourseMapDao()
        repository(FakeCourseApi(), dao).courseMap()
        val api = FakeCourseApi()
        val repo = repository(api, dao, token = { ApiResult.Failure(ApiError.SessionExpired) })

        assertEquals(ApiResult.Failure(ApiError.SessionExpired), repo.courseMap())
        assertEquals(0, api.mapCalls)
    }

    @Test
    fun `server session rejection cannot fall back to cached map success`() = runTest {
        val dao = FakeCourseMapDao()
        repository(FakeCourseApi(), dao).courseMap()
        var expired = 0
        val api = object : FakeCourseApi() {
            override suspend fun courseMap(
                authorization: String,
                timezoneOffsetMinutes: Int,
            ): Response<CourseMapDto> {
                mapCalls++
                return Response.error(401, """{"ok":false,"error":"desktop_access_invalid"}""".toResponseBody())
            }
        }
        val repo = repository(api, dao, onSessionExpired = { expired++ })

        assertEquals(ApiResult.Failure(ApiError.SessionExpired), repo.courseMap())
        assertEquals(1, expired)
        assertEquals(1, api.mapCalls)
    }

    @Test
    fun `offline map refresh without valid cache remains a failure`() = runTest {
        val api = FakeCourseApi().apply { mapTransportFailure = IOException("isolated offline fixture") }
        val dao = FakeCourseMapDao()
        val repo = repository(api, dao)
        assertEquals(ApiResult.Failure(ApiError.Offline), repo.courseMap())

        dao.upsert(CourseMapCacheEntity("hsk1", "{corrupt", 123L))
        val stored = dao.rows.toMap()
        assertEquals(ApiResult.Failure(ApiError.Offline), repo.courseMap())
        assertEquals(stored, dao.rows)
    }

    @Test
    fun `successful refresh after offline cache is the only new fresh snapshot`() = runTest {
        val dao = FakeCourseMapDao()
        val api = FakeCourseApi()
        repository(api, dao).courseMap()
        api.mapTransportFailure = IOException("isolated offline fixture")
        val later = CourseRepository(
            api = api,
            accessToken = { ApiResult.Success("synthetic-test-access") },
            dao = dao,
            json = json,
            now = { 1_700_000_060_000L },
            timezoneOffsetMinutes = { 300 },
        )
        val stale = (later.courseMap() as ApiResult.Success).value
        assertTrue(stale.isStale)
        assertEquals(1_700_000_000_000L, stale.fetchedAtMillis)

        api.mapTransportFailure = null
        val fresh = (later.courseMap() as ApiResult.Success).value
        assertFalse(fresh.isStale)
        assertNull(fresh.refreshError)
        assertEquals(1_700_000_060_000L, fresh.fetchedAtMillis)
        assertEquals(fresh.fetchedAtMillis, dao.findMostRecent()!!.fetchedAtMillis)
    }

    /**
     * The medians are what make the animation a stroke being written rather
     * than an outline being traced, and they were being dropped here: the DTO
     * read `strokes` and nothing else, so the screen had no centre line to
     * sweep the brush along.
     */
    @Test
    fun `stroke data carries the centre line of every stroke`() = runTest {
        val repository = repository(api = FakeCourseApi(), dao = FakeCourseMapDao())

        val result = repository.strokes("人")

        val strokes = (result as ApiResult.Success).value
        assertEquals(1, strokes.size)
        assertEquals(
            listOf(Offset(0f, 10f), Offset(100f, 10f)),
            strokes.medians.single(),
        )
    }

    private fun repository(
        api: AndroidCourseApi,
        dao: CourseMapDao,
        token: suspend () -> ApiResult<String> = { ApiResult.Success("access-1") },
        offsetMinutes: Int = 300,
        onSessionExpired: suspend () -> Unit = {},
        ttsCache: TtsCache? = null,
        cdnAudio: WordAudioSource? = null,
        lessonDao: LessonCacheDao? = null,
        foundationApi: AndroidFoundationApi? = null,
    ) = CourseRepository(
        api = api,
        accessToken = token,
        dao = dao,
        lessonDao = lessonDao,
        json = json,
        foundationApi = foundationApi,
        onSessionExpired = onSessionExpired,
        ttsCache = ttsCache,
        cdnAudio = cdnAudio,
        now = { 1_700_000_000_000L },
        timezoneOffsetMinutes = { offsetMinutes },
    )

    private fun lessonApi(
        previewHalf: Boolean = false,
        previewCardLimit: Int = 2,
        completionAllowed: Boolean = true,
        failure: Boolean = false,
    ) = object : FakeCourseApi() {
        var lessonCalls = 0

        override suspend fun lesson(
            authorization: String,
            lessonOrder: Int,
            accessRef: String,
        ): Response<CourseLessonResponse> {
            lessonCalls++
            if (failure) throw IOException("offline")
            return Response.success(
                CourseLessonResponse(
                    ok = true,
                    level = "hsk1",
                    lessonOrder = lessonOrder,
                    previewHalf = previewHalf,
                    previewCardLimit = previewCardLimit,
                    totalCards = 2,
                    completionAllowed = completionAllowed,
                    lesson = lessonPayload,
                )
            )
        }
    }

    private suspend fun CourseRepository.openLesson(order: Int = 1) = lesson(
        level = "hsk1",
        lessonOrder = order,
        language = com.pomp.hskai.core.i18n.AppLanguage.UZBEK,
    )

    @Test
    fun `a confirmed foundation completion does not make a second request`() = runTest {
        val foundation = FakeFoundationApi()
        val repository = repository(
            api = FakeCourseApi(),
            dao = FakeCourseMapDao(),
            foundationApi = foundation,
        )

        val result = repository.completeFoundation(
            speakingBonus = false,
            eventId = "android:foundation:" + "a".repeat(32),
        )

        assertTrue(result is ApiResult.Success)
        assertTrue((result as ApiResult.Success).value.foundation.completed)
        assertEquals(1, foundation.completionCalls)
        assertEquals(0, foundation.foundationCalls)
    }

    @Test
    fun `an incomplete post response is reconciled with server status`() = runTest {
        val foundation = FakeFoundationApi(
            completion = FoundationCompleteResponse(
                ok = true,
                foundation = CourseFoundationDto(
                    required = true,
                    completed = false,
                    status = "required",
                ),
            ),
            statusCompleted = true,
        )
        val repository = repository(
            api = FakeCourseApi(),
            dao = FakeCourseMapDao(),
            foundationApi = foundation,
        )

        val result = repository.completeFoundation(
            speakingBonus = false,
            eventId = "android:foundation:" + "b".repeat(32),
        )

        assertTrue(result is ApiResult.Success)
        assertTrue((result as ApiResult.Success).value.foundation.completed)
        assertEquals(1, foundation.completionCalls)
        assertEquals(1, foundation.foundationCalls)
    }

    @Test
    fun `a lesson opened online reopens from disk when the network is gone`() = runTest {
        val cache = FakeLessonCacheDao()
        repository(lessonApi(), FakeCourseMapDao(), lessonDao = cache).openLesson()
        assertEquals(1, cache.rows.size)

        val offline = repository(
            api = lessonApi(failure = true),
            dao = FakeCourseMapDao(),
            lessonDao = cache,
        )

        val snapshot = (offline.openLesson() as ApiResult.Success).value
        assertTrue(snapshot.isStale)
        assertEquals(2, snapshot.lesson.cards.size)
    }

    /**
     * The cached copy is a snapshot, never a second source of truth: a lesson
     * the server last served as a one-card preview must reopen as a one-card
     * preview, not as the whole deck.
     */
    @Test
    fun `a cached preview stays a preview offline`() = runTest {
        val cache = FakeLessonCacheDao()
        repository(
            api = lessonApi(previewHalf = true, previewCardLimit = 1, completionAllowed = false),
            dao = FakeCourseMapDao(),
            lessonDao = cache,
        ).openLesson()

        val snapshot = (
            repository(lessonApi(failure = true), FakeCourseMapDao(), lessonDao = cache)
                .openLesson() as ApiResult.Success
            ).value

        assertTrue(snapshot.isHalfPreview)
        assertEquals(1, snapshot.previewCardLimit)
        assertFalse(snapshot.completionAllowed)
    }

    /**
     * Only a request that never got an answer may be answered from disk. A
     * spent allowance is the server deciding, and the cache must not overrule
     * it — otherwise yesterday's download becomes a way around today's limit.
     */
    @Test
    fun `a refused lesson is never served from the cache`() = runTest {
        val cache = FakeLessonCacheDao()
        repository(lessonApi(), FakeCourseMapDao(), lessonDao = cache).openLesson()

        val refusing = object : FakeCourseApi() {
            override suspend fun lesson(
                authorization: String,
                lessonOrder: Int,
                accessRef: String,
            ): Response<CourseLessonResponse> = Response.error(
                403,
                """{"error":"free_feature_limit_reached"}""".toResponseBody(),
            )
        }

        val result = repository(refusing, FakeCourseMapDao(), lessonDao = cache).openLesson()

        assertTrue(result is ApiResult.Failure)
        assertFalse((result as ApiResult.Failure).error is ApiError.Offline)
    }

    @Test
    fun `an expired session never opens a cached lesson`() = runTest {
        val cache = FakeLessonCacheDao()
        repository(lessonApi(), FakeCourseMapDao(), lessonDao = cache).openLesson()

        val result = repository(
            api = lessonApi(failure = true),
            dao = FakeCourseMapDao(),
            token = { ApiResult.Failure(ApiError.SessionExpired) },
            lessonDao = cache,
        ).openLesson()

        assertEquals(ApiError.SessionExpired, (result as ApiResult.Failure).error)
    }

    /**
     * Fetching a lesson spends the learner's daily slot on the server, so a
     * lesson that was never opened must never be on disk to open offline.
     */
    @Test
    fun `nothing reaches the cache without an opened lesson`() = runTest {
        val cache = FakeLessonCacheDao()
        val offline = repository(lessonApi(failure = true), FakeCourseMapDao(), lessonDao = cache)

        val result = offline.openLesson(order = 7)

        assertTrue(result is ApiResult.Failure)
        assertTrue(cache.rows.isEmpty())
    }

    @Test
    fun `a lesson cached under one number does not answer for another`() = runTest {
        val cache = FakeLessonCacheDao()
        repository(lessonApi(), FakeCourseMapDao(), lessonDao = cache).openLesson(order = 1)

        val result = repository(lessonApi(failure = true), FakeCourseMapDao(), lessonDao = cache)
            .openLesson(order = 2)

        assertTrue(result is ApiResult.Failure)
    }

    @Test
    fun `logging out drops cached lessons with everything else`() = runTest {
        val cache = FakeLessonCacheDao()
        val repository = repository(lessonApi(), FakeCourseMapDao(), lessonDao = cache)
        repository.openLesson()

        repository.clearCache()

        assertEquals(1, cache.clearCalls)
        assertTrue(cache.rows.isEmpty())
    }

    @Test
    fun `CDN phrase is fetched once then saved for permanent offline replay`() = runTest {
        val api = FakeCourseApi()
        val cache = FakeTtsCache()
        var cdnCalls = 0
        val cdn = WordAudioSource { text ->
            cdnCalls++
            if (text == "你好") "prerendered".toByteArray() else null
        }
        val first = repository(
            api, FakeCourseMapDao(), ttsCache = cache, cdnAudio = cdn,
            token = { ApiResult.Failure(ApiError.SessionExpired) },
        ).ttsAudio("你好")
        val second = repository(
            api, FakeCourseMapDao(), ttsCache = cache, cdnAudio = cdn,
            token = { ApiResult.Failure(ApiError.SessionExpired) },
        ).ttsAudio("你好")

        assertEquals("prerendered", String((first as ApiResult.Success).value))
        assertEquals("prerendered", String((second as ApiResult.Success).value))
        assertEquals(1, cdnCalls)
        assertEquals(0, api.ttsCalls)
        assertEquals(1, cache.entries.size)
    }

    @Test
    fun `CDN miss leaves original authenticated TTS fallback intact`() = runTest {
        val api = FakeCourseApi()
        val cache = FakeTtsCache()
        var cdnCalls = 0
        val cdn = WordAudioSource { cdnCalls++; null }
        val repo = repository(api, FakeCourseMapDao(), ttsCache = cache, cdnAudio = cdn)

        assertEquals("audio", String((repo.ttsAudio("你好") as ApiResult.Success).value))
        assertEquals("audio", String((repo.ttsAudio("你好") as ApiResult.Success).value))
        assertEquals(1, cdnCalls)
        assertEquals(1, api.ttsCalls)
    }

    @Test
    fun `the same phrase is fetched once and replayed from the cache`() = runTest {
        val api = FakeCourseApi()
        val cache = FakeTtsCache()
        val repository = repository(api, FakeCourseMapDao(), ttsCache = cache)

        val first = repository.ttsAudio("\u4f60\u597d")
        val second = repository.ttsAudio("\u4f60\u597d")

        assertEquals("audio", String((first as ApiResult.Success).value))
        assertEquals("audio", String((second as ApiResult.Success).value))
        assertEquals(1, api.ttsCalls)
        assertEquals(1, cache.entries.size)
    }

    @Test
    fun `cached audio plays even when the session can no longer be renewed`() = runTest {
        val api = FakeCourseApi()
        val cache = FakeTtsCache()
        repository(api, FakeCourseMapDao(), ttsCache = cache).ttsAudio("\u4f60\u597d")

        val offline = repository(
            api = api,
            dao = FakeCourseMapDao(),
            token = { ApiResult.Failure(ApiError.SessionExpired) },
            ttsCache = cache,
        )

        assertEquals("audio", String((offline.ttsAudio("\u4f60\u597d") as ApiResult.Success).value))
        assertEquals(1, api.ttsCalls)
    }

    @Test
    fun `a phrase with no chinese is never fetched or cached`() = runTest {
        val api = FakeCourseApi()
        val cache = FakeTtsCache()

        val result = repository(api, FakeCourseMapDao(), ttsCache = cache).ttsAudio("salom")

        assertTrue(result is ApiResult.Failure)
        assertEquals(0, api.ttsCalls)
        assertTrue(cache.entries.isEmpty())
    }

    @Test
    fun `clearing course progress never deletes previously downloaded pronunciations`() = runTest {
        val api = FakeCourseApi()
        val cache = FakeTtsCache()
        val repository = repository(api, FakeCourseMapDao(), ttsCache = cache)
        repository.ttsAudio("\u4f60\u597d")

        repository.clearCache()

        assertEquals(0, cache.cleared)
        assertEquals(1, cache.entries.size)
        val offline = repository(
            api = api,
            dao = FakeCourseMapDao(),
            token = { ApiResult.Failure(ApiError.SessionExpired) },
            ttsCache = cache,
        )
        assertEquals("audio", String((offline.ttsAudio("\u4f60\u597d") as ApiResult.Success).value))
        assertEquals(1, api.ttsCalls)
    }

    @Test
    fun `a successful fetch is fresh and gets cached`() = runTest {
        val dao = FakeCourseMapDao()
        val api = FakeCourseApi()

        val result = repository(api, dao).courseMap()

        val snapshot = (result as ApiResult.Success).value
        assertFalse(snapshot.isStale)
        assertNull(snapshot.refreshError)
        assertEquals(4, snapshot.map.totalLessons)
        assertEquals("Bearer access-1", api.lastAuthorization)
        assertEquals(1, dao.rows.size)
        assertEquals(1_700_000_000_000L, dao.rows.getValue("hsk1").fetchedAtMillis)
    }

    @Test
    fun `utc plus zero is sent as a real offset`() = runTest {
        val api = FakeCourseApi()
        repository(api, FakeCourseMapDao(), offsetMinutes = 0).courseMap()
        assertEquals(0, api.lastTimezoneOffset)
    }

    @Test
    fun `an offline refresh falls back to the cache and marks it stale`() = runTest {
        val dao = FakeCourseMapDao()
        val online = FakeCourseApi()
        repository(online, dao).courseMap()

        val offline = object : FakeCourseApi() {
            override suspend fun courseMap(
                authorization: String,
                timezoneOffsetMinutes: Int,
            ): Response<CourseMapDto> = throw IOException("offline")
        }

        val result = repository(offline, dao).courseMap()

        val snapshot = (result as ApiResult.Success).value
        assertTrue(snapshot.isStale)
        assertEquals(ApiError.Offline, snapshot.refreshError)
        assertEquals(LessonAccess.HalfPreview, snapshot.map.lessons[2].access)
        assertEquals(LessonAccess.PremiumLocked, snapshot.map.lessons[3].access)
    }

    @Test
    fun `an offline refresh with an empty cache reports the failure`() = runTest {
        val offline = object : FakeCourseApi() {
            override suspend fun courseMap(
                authorization: String,
                timezoneOffsetMinutes: Int,
            ): Response<CourseMapDto> = throw IOException("offline")
        }

        val result = repository(offline, FakeCourseMapDao()).courseMap()

        assertEquals(ApiError.Offline, (result as ApiResult.Failure).error)
    }

    @Test
    fun `an expired session does not silently serve an empty map`() = runTest {
        val result = repository(
            FakeCourseApi(),
            FakeCourseMapDao(),
            token = { ApiResult.Failure(ApiError.SessionExpired) },
        ).courseMap()

        assertEquals(ApiError.SessionExpired, (result as ApiResult.Failure).error)
    }

    @Test
    fun `an expired session never uses cached entitlement as authentication`() = runTest {
        val dao = FakeCourseMapDao()
        repository(FakeCourseApi(), dao).courseMap()

        val result = repository(
            FakeCourseApi(),
            dao,
            token = { ApiResult.Failure(ApiError.SessionExpired) },
        ).courseMap()

        assertEquals(ApiError.SessionExpired, (result as ApiResult.Failure).error)
    }

    @Test
    fun `a runtime server revocation invalidates auth and never serves cached access`() = runTest {
        val dao = FakeCourseMapDao()
        repository(FakeCourseApi(), dao).courseMap()
        var invalidations = 0
        val revoked = object : FakeCourseApi() {
            override suspend fun courseMap(
                authorization: String,
                timezoneOffsetMinutes: Int,
            ): Response<CourseMapDto> = Response.error(
                401,
                """{"ok":false,"error":"desktop_session_revoked"}""".toResponseBody(),
            )
        }

        val result = repository(
            api = revoked,
            dao = dao,
            onSessionExpired = { invalidations++ },
        ).courseMap()

        assertEquals(ApiError.SessionExpired, (result as ApiResult.Failure).error)
        assertEquals(1, invalidations)
        assertEquals(1, dao.rows.size)
    }

    @Test
    fun `lesson obeys the server preview limit instead of deriving half locally`() = runTest {
        val api = object : FakeCourseApi() {
            override suspend fun lesson(
                authorization: String,
                lessonOrder: Int,
                accessRef: String,
            ): Response<CourseLessonResponse> = Response.success(
                CourseLessonResponse(
                    ok = true,
                    level = "hsk1",
                    lessonOrder = lessonOrder,
                    previewHalf = true,
                    previewCardLimit = 1,
                    totalCards = 2,
                    completionAllowed = false,
                    completionError = "free_preview_completed",
                    lesson = lessonPayload,
                )
            )
        }

        val result = repository(api, FakeCourseMapDao()).lesson(
            level = "hsk1",
            lessonOrder = 1,
            language = com.pomp.hskai.core.i18n.AppLanguage.UZBEK,
        )

        val snapshot = (result as ApiResult.Success).value
        assertEquals(1, snapshot.previewCardLimit)
        assertFalse(snapshot.completionAllowed)
        assertEquals("free_preview_completed", snapshot.completionError)
    }

    @Test
    fun `lesson rejects a mismatched server access envelope`() = runTest {
        val api = object : FakeCourseApi() {
            override suspend fun lesson(
                authorization: String,
                lessonOrder: Int,
                accessRef: String,
            ): Response<CourseLessonResponse> = Response.success(
                CourseLessonResponse(
                    ok = true,
                    level = "hsk4",
                    lessonOrder = lessonOrder,
                    previewHalf = false,
                    previewCardLimit = 2,
                    totalCards = 2,
                    completionAllowed = true,
                    lesson = lessonPayload,
                )
            )
        }

        val result = repository(api, FakeCourseMapDao()).lesson(
            level = "hsk1",
            lessonOrder = 1,
            language = com.pomp.hskai.core.i18n.AppLanguage.UZBEK,
        )

        assertEquals(ApiError.Unknown, (result as ApiResult.Failure).error)
    }

    @Test
    fun `a malformed payload is not cached`() = runTest {
        val dao = FakeCourseMapDao()
        val broken = object : FakeCourseApi() {
            override suspend fun courseMap(
                authorization: String,
                timezoneOffsetMinutes: Int,
            ): Response<CourseMapDto> = Response.success(
                CourseMapDto(ok = true, level = "hsk1", units = emptyList())
            )
        }

        val result = repository(broken, dao).courseMap()

        assertEquals(ApiError.Unknown, (result as ApiResult.Failure).error)
        assertTrue(dao.rows.isEmpty())
    }

    @Test
    fun `completion event ids are canonical UUIDv4 values and unique`() {
        val first = CourseRepository.newEventId()
        val second = CourseRepository.newEventId()

        // The Learning Loop result joins the completion to the receipt's
        // `shown` session id, which the server accepts only as a canonical UUID.
        val parsed = java.util.UUID.fromString(first)
        assertEquals(first, parsed.toString())
        assertEquals(4, parsed.version())
        // Still inside the completion request's event_id rule.
        assertTrue(first.length in 16..80)
        assertTrue(Regex("^[A-Za-z0-9][A-Za-z0-9._:-]+$").matches(first))
        assertTrue(first != second)
        assertFalse(first.contains("desktop"))
    }

    @Test
    fun `completion sends the supplied event id unchanged so retries dedupe`() = runTest {
        val sent = mutableListOf<CourseCompleteRequest>()
        val api = object : FakeCourseApi() {
            override suspend fun complete(
                authorization: String,
                body: CourseCompleteRequest,
            ): Response<CourseCompleteResponse> {
                sent += body
                return Response.success(
                    CourseCompleteResponse(
                        ok = true,
                        completedLesson = body.lessonOrder,
                        completedLessonsCount = body.lessonOrder,
                        duplicate = sent.size > 1,
                    )
                )
            }
        }
        val repository = repository(api, FakeCourseMapDao())
        val eventId = "android:0d1f2e3a4b5c6d7e8f90a1b2c3d4e5f6"

        repository.completeLesson(lessonOrder = 1, expectedLevel = "hsk1", eventId = eventId)
        val retry = repository.completeLesson(lessonOrder = 1, expectedLevel = "hsk1", eventId = eventId)

        assertEquals(2, sent.size)
        assertEquals(listOf(eventId, eventId), sent.map { it.eventId })
        assertEquals(listOf("hsk1", "hsk1"), sent.map { it.expectedLevel })
        assertTrue((retry as ApiResult.Success).value.duplicate)
    }

    @Test
    fun `completion keeps the begun lesson level when the course changes before dispatch`() = runTest {
        var activeLevel = "hsk1"
        var pauseCompletionToken = false
        val tokenStarted = CompletableDeferred<Unit>()
        val resumeToken = CompletableDeferred<Unit>()
        val sent = mutableListOf<CourseCompleteRequest>()
        val api = object : FakeCourseApi() {
            override suspend fun courseMap(
                authorization: String,
                timezoneOffsetMinutes: Int,
            ): Response<CourseMapDto> = Response.success(sampleMap().copy(level = activeLevel))

            override suspend fun lesson(
                authorization: String,
                lessonOrder: Int,
                accessRef: String,
            ): Response<CourseLessonResponse> = Response.success(CourseLessonResponse(
                ok = true,
                level = activeLevel,
                lessonOrder = lessonOrder,
                totalCards = 2,
                previewCardLimit = 2,
                completionAllowed = true,
                lesson = lessonPayload,
            ))

            override suspend fun complete(
                authorization: String,
                body: CourseCompleteRequest,
            ): Response<CourseCompleteResponse> {
                assertEquals("nhsk3", activeLevel)
                assertEquals("Bearer access-1", authorization)
                sent += body
                return Response.success(CourseCompleteResponse(
                    ok = true,
                    completedLesson = body.lessonOrder,
                    completedLessonsCount = body.lessonOrder,
                ))
            }
        }
        val repository = repository(api, FakeCourseMapDao(), token = {
            if (pauseCompletionToken) {
                pauseCompletionToken = false
                tokenStarted.complete(Unit)
                resumeToken.await()
            }
            ApiResult.Success("access-1")
        })
        repository.courseMap()
        val begun = (repository.lesson(
            level = "hsk1",
            lessonOrder = 1,
            language = com.pomp.hskai.core.i18n.AppLanguage.UZBEK,
        ) as ApiResult.Success).value.lesson
        val eventId = "android:0d1f2e3a4b5c6d7e8f90a1b2c3d4e5f6"
        val mistakes = listOf(CourseMistakeDto(
            materialRef = "lesson:hsk1:1:section:1:card:1",
            selectedAnswer = "好",
        ))
        pauseCompletionToken = true
        val completion = async {
            repository.completeLesson(
                lessonOrder = begun.order,
                expectedLevel = begun.level,
                eventId = eventId,
                mistakes = mistakes,
                accessRef = "ad:owned-access",
            )
        }
        tokenStarted.await()

        // A separate course switch is already reflected in the shared map
        // while this old completion still waits for bearer transport.
        activeLevel = "nhsk3"
        val switched = repository.courseMap() as ApiResult.Success
        assertEquals("nhsk3", switched.value.map.level)
        assertTrue(sent.isEmpty())
        resumeToken.complete(Unit)
        assertTrue(completion.await() is ApiResult.Success)

        val request = sent.single()
        assertEquals("hsk1", request.expectedLevel)
        assertEquals(begun.order, request.lessonOrder)
        assertEquals(eventId, request.eventId)
        assertEquals(mistakes, request.mistakes)
        assertEquals("ad:owned-access", request.accessRef)
        val wire = Json.parseToJsonElement(json.encodeToString(CourseCompleteRequest.serializer(), request)).jsonObject
        assertEquals("hsk1", wire.getValue("expected_level").jsonPrimitive.content)
    }

    @Test
    fun `reward chest uses bearer transport and returns server reward`() = runTest {
        var sentAuthorization: String? = null
        val api = object : FakeCourseApi() {
            override suspend fun openRewardChest(
                authorization: String,
            ): Response<RewardChestOpenResponse> {
                sentAuthorization = authorization
                return Response.success(
                    RewardChestOpenResponse(ok = true, rewardType = "xp", rewardValue = 20)
                )
            }
        }

        val result = repository(api, FakeCourseMapDao()).openRewardChest()

        assertEquals("Bearer access-1", sentAuthorization)
        assertEquals(20, (result as ApiResult.Success).value.rewardValue)
    }

    @Test
    fun `clearing the cache wipes cached progress`() = runTest {
        val dao = FakeCourseMapDao()
        repository(FakeCourseApi(), dao).courseMap()
        assertEquals(1, dao.rows.size)

        repository(FakeCourseApi(), dao).clearCache()

        assertEquals(1, dao.clearCalls)
        assertTrue(dao.rows.isEmpty())
    }
}

private class PromoCourseApi : FakeCourseApi() {
    var eligible = true
    var failMap = false
    var markCalls = 0
    var reply: CompletableDeferred<Hsk30PromoMarkResponse>? = null
    var recorded = true

    override suspend fun courseMap(
        authorization: String,
        timezoneOffsetMinutes: Int,
    ): Response<CourseMapDto> {
        if (failMap) throw IOException("offline")
        return Response.success(sampleMap().copy(hsk30 = CourseHsk30Dto(
            activeTrack = "hsk20",
            promo = CourseHsk30PromoDto(eligible = eligible),
        )))
    }

    override suspend fun markHsk30PromoShown(
        authorization: String,
    ): Response<Hsk30PromoMarkResponse> {
        markCalls++
        return Response.success(reply?.await() ?: Hsk30PromoMarkResponse(
            ok = true, recorded = recorded, eligible = false,
            reason = "cooldown", shownCount = 1,
        ))
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class CoursePromoViewModelTest {
    @Before
    fun setMainDispatcher() { Dispatchers.setMain(StandardTestDispatcher()) }

    @After
    fun resetMainDispatcher() { Dispatchers.resetMain() }

    private fun repository(api: PromoCourseApi) = CourseRepository(
        api = api,
        accessToken = { ApiResult.Success("promo-access") },
        dao = FakeCourseMapDao(),
        json = Json { ignoreUnknownKeys = true },
    )

    @Test
    fun `reminder waits for acknowledgement and duplicate requests share one claim`() = runTest {
        val api = PromoCourseApi()
        api.reply = CompletableDeferred()
        val vm = CourseViewModel(repository(api))
        runCurrent()
        vm.markHsk30PromoShown()
        vm.markHsk30PromoShown()
        runCurrent()
        assertEquals(1, api.markCalls)
        assertTrue(vm.state.value.isClaimingHsk30Promo)
        assertFalse(vm.state.value.hsk30PromoVisible)

        api.reply!!.complete(Hsk30PromoMarkResponse(
            ok = true, recorded = true, eligible = false, shownCount = 1,
        ))
        runCurrent()
        assertTrue(vm.state.value.hsk30PromoVisible)
        assertFalse(vm.state.value.isClaimingHsk30Promo)
        vm.dismissHsk30Promo()
        vm.markHsk30PromoShown()
        runCurrent()
        assertFalse(vm.state.value.hsk30PromoVisible)
        assertEquals(1, api.markCalls)
    }

    @Test
    fun `another clients server claim prevents a duplicate reminder`() = runTest {
        val api = PromoCourseApi().apply { recorded = false }
        val vm = CourseViewModel(repository(api))
        runCurrent()
        vm.markHsk30PromoShown()
        runCurrent()
        assertFalse(vm.state.value.hsk30PromoVisible)
        assertFalse(vm.state.value.map!!.hsk30!!.promo.eligible)
        assertEquals(1, api.markCalls)
    }

    @Test
    fun `refresh sees an admin enable after the first load`() = runTest {
        val api = PromoCourseApi().apply { eligible = false }
        val vm = CourseViewModel(repository(api))
        runCurrent()
        vm.markHsk30PromoShown()
        runCurrent()
        assertEquals(0, api.markCalls)
        api.eligible = true
        vm.load()
        runCurrent()
        vm.markHsk30PromoShown()
        runCurrent()
        assertTrue(vm.state.value.hsk30PromoVisible)
        assertEquals(1, api.markCalls)
    }

    @Test
    fun `stale offline map never claims a release reminder`() = runTest {
        val api = PromoCourseApi()
        val repository = repository(api)
        repository.courseMap()
        api.failMap = true
        val vm = CourseViewModel(repository)
        runCurrent()
        assertTrue(vm.state.value.isStale)
        vm.markHsk30PromoShown()
        runCurrent()
        assertEquals(0, api.markCalls)
        assertFalse(vm.state.value.hsk30PromoVisible)
    }
}

private class TrackSwitchCourseApi : FakeCourseApi() {
    var currentMap = sampleMap()
    var switchCalls = 0
    var lastSwitch: com.pomp.hskai.data.api.CourseTrackSwitchRequest? = null
    var switchReply: CompletableDeferred<OkResponse>? = null
    var nextMapReply: CompletableDeferred<CourseMapDto>? = null
    var switchFailure: Exception? = null
    var mapFailure: Exception? = null
    var beforeMap: suspend () -> Unit = {}

    override suspend fun courseMap(
        authorization: String,
        timezoneOffsetMinutes: Int,
    ): Response<CourseMapDto> {
        mapCalls++
        beforeMap()
        mapFailure?.let { throw it }
        return Response.success(nextMapReply?.await() ?: currentMap)
    }

    override suspend fun switchCourseTrack(
        authorization: String,
        body: com.pomp.hskai.data.api.CourseTrackSwitchRequest,
    ): Response<OkResponse> {
        switchCalls++
        lastSwitch = body
        switchFailure?.let { throw it }
        val reply = switchReply?.await() ?: OkResponse(ok = true)
        if (reply.ok) {
            val level = body.level ?: if (body.targetTrack == "hsk30") "nhsk1" else "hsk1"
            currentMap = sampleMap().copy(
                level = level,
                hsk30 = CourseHsk30Dto(activeTrack = body.targetTrack, activeLevel = level),
            )
        }
        return Response.success(reply)
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class CourseTrackSwitchViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    private val json = Json { ignoreUnknownKeys = true }

    @Before
    fun setMainDispatcher() { Dispatchers.setMain(dispatcher) }

    @After
    fun resetMainDispatcher() { Dispatchers.resetMain() }

    private fun repository(api: TrackSwitchCourseApi, dao: FakeCourseMapDao = FakeCourseMapDao()) =
        CourseRepository(
            api = api,
            accessToken = { ApiResult.Success("track-access") },
            dao = dao,
            json = json,
        )

    @Test
    fun `switch stays busy until the requested fresh map arrives then emits one completion`() = runTest(dispatcher) {
        val api = TrackSwitchCourseApi()
        val dao = FakeCourseMapDao()
        val vm = CourseViewModel(repository(api, dao))
        runCurrent()
        api.switchReply = CompletableDeferred()
        vm.switchCourseTrack("hsk30", "nhsk2")
        vm.switchCourseTrack("hsk30", "nhsk3")
        vm.load()
        runCurrent()
        assertEquals(1, api.switchCalls)
        assertEquals("nhsk2", api.lastSwitch!!.level)
        assertTrue(vm.state.value.isSwitchingTrack)
        assertNull(vm.state.value.completedTrackSwitch)

        api.nextMapReply = CompletableDeferred()
        api.switchReply!!.complete(OkResponse(ok = true))
        runCurrent()
        assertEquals(2, api.mapCalls)
        assertTrue(vm.state.value.isSwitchingTrack)
        assertTrue(vm.state.value.isRefreshing)
        assertNull(vm.state.value.completedTrackSwitch)
        api.nextMapReply!!.complete(api.currentMap)
        runCurrent()

        assertFalse(vm.state.value.isSwitchingTrack)
        assertFalse(vm.state.value.isRefreshing)
        assertEquals("nhsk2", vm.state.value.map!!.level)
        assertEquals("hsk30", vm.state.value.completedTrackSwitch!!.track)
        assertEquals("nhsk2", vm.state.value.completedTrackSwitch!!.level)
        assertEquals(1, dao.clearCalls)
        assertEquals(setOf("nhsk2"), dao.rows.keys)
        assertNull(vm.state.value.trackError)
        vm.consumeTrackSwitchCompletion()
        assertNull(vm.state.value.completedTrackSwitch)
        vm.load()
        runCurrent()
        assertNull(vm.state.value.completedTrackSwitch)
    }

    @Test
    fun `failed POST keeps the previous map and error can be consumed or retried`() = runTest(dispatcher) {
        val api = TrackSwitchCourseApi()
        val dao = FakeCourseMapDao()
        val vm = CourseViewModel(repository(api, dao))
        runCurrent()
        api.switchFailure = IOException("offline")
        vm.switchCourseTrack("hsk30", "nhsk3")
        runCurrent()

        assertFalse(vm.state.value.isSwitchingTrack)
        assertEquals(ApiError.Offline, vm.state.value.trackError)
        assertEquals("hsk1", vm.state.value.map!!.level)
        assertEquals(0, dao.clearCalls)
        assertEquals(1, api.mapCalls)
        assertNull(vm.state.value.completedTrackSwitch)
        vm.consumeTrackError()
        assertNull(vm.state.value.trackError)

        api.switchFailure = null
        vm.retryTrackSwitch()
        runCurrent()
        assertEquals(2, api.switchCalls)
        assertEquals("nhsk3", vm.state.value.map!!.level)
        assertEquals("nhsk3", vm.state.value.completedTrackSwitch!!.level)
    }

    private fun assertConfirmationFailure(failure: Exception, expected: ApiError) = runTest(dispatcher) {
        val api = TrackSwitchCourseApi()
        val vm = CourseViewModel(repository(api))
        runCurrent()
        api.mapFailure = failure
        vm.switchCourseTrack("hsk30", "nhsk2")
        runCurrent()
        assertFalse(vm.state.value.isSwitchingTrack)
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(expected, vm.state.value.trackError)
        assertNull(vm.state.value.completedTrackSwitch)
        assertNull(vm.state.value.map)

        vm.consumeTrackError()
        api.mapFailure = null
        vm.retryTrackSwitch()
        runCurrent()
        assertEquals("Confirmation retry must not repeat the committed POST", 1, api.switchCalls)
        assertEquals(3, api.mapCalls)
        assertEquals("nhsk2", vm.state.value.map!!.level)
        assertNull(vm.state.value.trackError)
        assertEquals("nhsk2", vm.state.value.completedTrackSwitch!!.level)
    }

    @Test
    fun `map timeout exposes its reason and retry only fetches confirmation`() =
        assertConfirmationFailure(SocketTimeoutException("slow map"), ApiError.Timeout)

    @Test
    fun `map failure hides the previous track and retry only fetches confirmation`() =
        assertConfirmationFailure(IOException("offline map"), ApiError.Offline)

    @Test
    fun `stale cached response propagates refresh error instead of confirming a switch`() = runTest(dispatcher) {
        val api = TrackSwitchCourseApi()
        val dao = FakeCourseMapDao()
        val vm = CourseViewModel(repository(api, dao))
        runCurrent()
        // An older in-flight GET can repopulate the cache after the POST cleared it.
        api.beforeMap = {
            dao.upsert(CourseMapCacheEntity(
                level = "hsk1",
                payloadJson = json.encodeToString(CourseMapDto.serializer(), sampleMap()),
                fetchedAtMillis = 1L,
            ))
        }
        api.mapFailure = IOException("offline map")
        vm.switchCourseTrack("hsk30", "nhsk1")
        runCurrent()
        assertEquals(ApiError.Offline, vm.state.value.trackError)
        assertNull(vm.state.value.completedTrackSwitch)
        assertNull(vm.state.value.map)
        assertFalse(vm.state.value.isSwitchingTrack)
    }

    @Test
    fun `fresh wrong level is not a completed switch and can be confirmed without another POST`() = runTest(dispatcher) {
        val api = TrackSwitchCourseApi()
        val vm = CourseViewModel(repository(api))
        runCurrent()
        api.nextMapReply = CompletableDeferred()
        vm.switchCourseTrack("hsk30", "nhsk3")
        runCurrent()
        api.nextMapReply!!.complete(api.currentMap.copy(level = "nhsk1"))
        runCurrent()
        assertEquals(ApiError.Unknown, vm.state.value.trackError)
        assertNull(vm.state.value.completedTrackSwitch)
        assertNull(vm.state.value.map)

        api.nextMapReply = null
        vm.retryTrackSwitch()
        runCurrent()
        assertEquals(1, api.switchCalls)
        assertEquals("nhsk3", vm.state.value.completedTrackSwitch!!.level)
    }

    @Test
    fun `ordinary offline refresh preserves the existing stale cache fallback`() = runTest(dispatcher) {
        val api = TrackSwitchCourseApi()
        val vm = CourseViewModel(repository(api))
        runCurrent()
        api.mapFailure = IOException("offline")
        vm.load()
        runCurrent()
        assertEquals("hsk1", vm.state.value.map!!.level)
        assertTrue(vm.state.value.isStale)
        assertNull(vm.state.value.trackError)
        assertNull(vm.state.value.completedTrackSwitch)
    }

    @Test
    fun `a 200 response with ok false never emits switch completion`() = runTest(dispatcher) {
        val api = TrackSwitchCourseApi()
        val vm = CourseViewModel(repository(api))
        runCurrent()
        api.switchReply = CompletableDeferred(OkResponse(ok = false))
        vm.switchCourseTrack("hsk30", "nhsk1")
        runCurrent()
        assertEquals(ApiError.Unknown, vm.state.value.trackError)
        assertFalse(vm.state.value.isSwitchingTrack)
        assertNull(vm.state.value.completedTrackSwitch)
        assertEquals(1, api.mapCalls)
    }
}
