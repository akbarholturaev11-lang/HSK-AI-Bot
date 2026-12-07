package com.pomp.hskai.data.repository

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidLearningLoopApi
import com.pomp.hskai.data.api.LoopAnswerRequestDto
import com.pomp.hskai.data.api.LoopAnswerResponseDto
import com.pomp.hskai.data.api.LoopAudioRequestDto
import com.pomp.hskai.data.api.LoopCollectionDto
import com.pomp.hskai.data.api.LoopCollectionRequestDto
import com.pomp.hskai.data.api.LoopCollectionResponseDto
import com.pomp.hskai.data.api.LoopIssueRequestDto
import com.pomp.hskai.data.api.LoopIssueResponseDto
import com.pomp.hskai.data.api.LoopObserveRequestDto
import com.pomp.hskai.data.api.LoopOwnedRequestDto
import com.pomp.hskai.data.api.LoopShownRequestDto
import com.pomp.hskai.data.api.LoopShownResponseDto
import com.pomp.hskai.data.api.LoopStartResponseDto
import java.io.IOException
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Response

class LearningLoopRepositoryTest {

    private open class Api : AndroidLearningLoopApi {
        var collectionResponse: () -> Response<LoopCollectionResponseDto> = {
            Response.success(LoopCollectionResponseDto(ok = true, enabled = true, collection = LoopCollectionDto(exposedWords = 7)))
        }
        var audioResponse: () -> Response<ResponseBody> = { Response.success(ByteArray(100).toResponseBody("audio/mpeg".toMediaType())) }
        val collections = mutableListOf<LoopCollectionRequestDto>()

        override suspend fun issue(authorization: String, body: LoopIssueRequestDto) =
            Response.success(LoopIssueResponseDto(ok = true, enabled = false))
        override suspend fun start(authorization: String, body: LoopOwnedRequestDto) =
            Response.success(LoopStartResponseDto(ok = true, started = false))
        override suspend fun shown(authorization: String, body: LoopShownRequestDto) =
            Response.success(LoopShownResponseDto(ok = true, shown = true))
        override suspend fun answer(authorization: String, body: LoopAnswerRequestDto): Response<LoopAnswerResponseDto> =
            throw IOException("offline")
        override suspend fun audio(authorization: String, body: LoopAudioRequestDto) = audioResponse()
        override suspend fun collection(authorization: String, body: LoopCollectionRequestDto): Response<LoopCollectionResponseDto> {
            collections += body
            return collectionResponse()
        }

        val observed = mutableListOf<LoopObserveRequestDto>()
        var observeResponse: () -> Response<ResponseBody> = { Response.success("{}".toResponseBody("application/json".toMediaType())) }

        override suspend fun observe(authorization: String, body: LoopObserveRequestDto): Response<ResponseBody> {
            observed += body
            return observeResponse()
        }
    }

    private fun repository(api: Api, signedIn: Boolean = true) =
        LearningLoopRepository(api, { if (signedIn) ApiResult.Success("t") else ApiResult.Failure(com.pomp.hskai.core.network.ApiError.SessionExpired) })

    @Test
    fun `the base lesson, a refused start and a failed answer are quiet`() = runTest {
        val repo = repository(Api())
        assertNull(repo.issue("r", "hsk1", 1, "uz", "i", "formative"))
        assertFalse(repo.start("receipt", "formative"))
        assertNull(repo.answer("receipt", "formative", selectedIndex = 0))
        assertNull(repository(Api(), signedIn = false).issue("r", "hsk1", 1, "uz", "i", "formative"))
    }

    @Test
    fun `audio is used only when it really is audio`() = runTest {
        val api = Api()
        val repo = repository(api)
        assertEquals(100, repo.audio("receipt", "formative", "turn", 0)?.size)
        api.audioResponse = { Response.success("{}".toResponseBody("application/json".toMediaType())) }
        assertNull(repo.audio("receipt", "formative", "turn", 0))
        api.audioResponse = { Response.error(503, "{}".toResponseBody()) }
        assertNull(repo.audio("receipt", "formative", "turn", 0))
    }

    @Test
    fun `the words block is ready, off or failed`() = runTest {
        val api = Api()
        val repo = repository(api)
        assertEquals(7, (repo.collection() as LoopCollectionOutcome.Ready).collection.exposedWords)
        assertEquals(listOf(LoopCollectionRequestDto(50)), api.collections)
        api.collectionResponse = { Response.success(LoopCollectionResponseDto(ok = true, enabled = false)) }
        assertEquals(LoopCollectionOutcome.Off, repo.collection())
        api.collectionResponse = { Response.error(500, "{}".toResponseBody()) }
        assertEquals(LoopCollectionOutcome.Failed, repo.collection())
        api.collectionResponse = { throw IOException("offline") }
        assertEquals(LoopCollectionOutcome.Failed, repo.collection())
    }

    @Test
    fun `requests carry exactly the server's strict fields`() {
        // The shared client Json omits defaults and nulls; the server forbids extras.
        val json = Json { ignoreUnknownKeys = true; explicitNulls = false }
        assertEquals("""{"limit":50}""", json.encodeToString(LoopCollectionRequestDto(50)))
        assertEquals(
            """{"receipt_id":"r","purpose":"mission","selected_index":2}""",
            json.encodeToString(LoopAnswerRequestDto("r", "mission", selectedIndex = 2)),
        )
        assertEquals(
            """{"receipt_id":"r","purpose":"formative","selected_tokens":["我","好"]}""",
            json.encodeToString(LoopAnswerRequestDto("r", "formative", selectedTokens = listOf("我", "好"))),
        )
        // The server's own default for index is 0 too.
        assertEquals(
            """{"receipt_id":"r","purpose":"formative","part":"model"}""",
            json.encodeToString(LoopAudioRequestDto("r", "formative", "model")),
        )
        assertEquals(
            """{"receipt_id":"r","purpose":"formative","part":"turn","index":2}""",
            json.encodeToString(LoopAudioRequestDto("r", "formative", "turn", 2)),
        )
    }

    private val receiptA = "11111111-2222-4333-8444-555555555555"
    private val receiptB = "66666666-7777-4888-9999-000000000000"

    @Test
    fun `an observation waits on the phone, is sent with its age and leaves once accepted`() = runTest {
        val api = Api()
        var now = 1_000_000L
        val store = MemoryLoopObservationStore()
        val repo = LearningLoopRepository(api, { ApiResult.Success("t") }, observations = store, clock = { now })
        repo.record(receiptA, "mission", "fallback", "start_failed")
        repo.record(receiptA, "mission", "fallback", "start_failed") // one per receipt, kind and reason
        api.observeResponse = { throw IOException("offline") }
        now += 5_000
        repo.flushObservations()
        assertEquals(1, store.read().size) // a network failure keeps it
        api.observeResponse = { Response.success("{}".toResponseBody()) }
        now += 70_000
        repo.flushObservations()
        assertEquals(listOf(75_000L), api.observed.drop(1).map { it.pendingMs })
        assertEquals(LoopObserveRequestDto(receiptA, "mission", "fallback", "start_failed", 75_000), api.observed.last())
        assertTrue(store.read().isEmpty())
    }

    @Test
    fun `a dead process loses nothing and the next one sends it`() = runTest {
        val prefs = MemoryPrefs()
        val api = Api()
        var now = 50_000L
        LearningLoopRepository(api, { ApiResult.Success("t") }, observations = PrefsLoopObservationStore(prefs), clock = { now })
            .record(receiptA, "formative", "exit", "lesson_closed")
        // A new process: a new repository over the same private preferences.
        now += 3_600_000
        val next = LearningLoopRepository(api, { ApiResult.Success("t") }, observations = PrefsLoopObservationStore(prefs), clock = { now })
        next.flushObservations()
        assertEquals(listOf(LoopObserveRequestDto(receiptA, "formative", "exit", "lesson_closed", 3_600_000)), api.observed)
        assertTrue(PrefsLoopObservationStore(prefs).read().isEmpty())
    }

    @Test
    fun `refused, expired and unreadable observations are dropped, never retried forever`() = runTest {
        val prefs = MemoryPrefs()
        val api = Api()
        var now = 10L
        val repo = LearningLoopRepository(api, { ApiResult.Success("t") }, observations = PrefsLoopObservationStore(prefs), clock = { now })
        repo.record(receiptA, "mission", "audio", "role")
        api.observeResponse = { Response.error(410, "{}".toResponseBody()) }
        repo.flushObservations()
        assertTrue(PrefsLoopObservationStore(prefs).read().isEmpty())
        repo.record(receiptB, "mission", "audio", "plain")
        now += LearningLoopRepository.OBSERVATION_TTL_MILLIS
        api.observed.clear()
        repo.flushObservations()
        assertTrue(api.observed.isEmpty())
        assertTrue(PrefsLoopObservationStore(prefs).read().isEmpty())
        prefs.edit().putString("pending", "not a receipt\tx\ty\tz\t1\n$receiptA\tMISSION\taudio\trole\t1").apply()
        assertTrue(PrefsLoopObservationStore(prefs).read().isEmpty())
    }

    @Test
    fun `the observation request is the server's strict closed vocabulary`() {
        val json = Json { ignoreUnknownKeys = true; explicitNulls = false }
        assertEquals(
            """{"receipt_id":"r","purpose":"probe_immediate","kind":"fallback","reason":"render_failed","pending_ms":0}""",
            json.encodeToString(LoopObserveRequestDto("r", "probe_immediate", "fallback", "render_failed", 0)),
        )
    }
}

/** Plain in-memory preferences for JVM tests. */
private class MemoryPrefs : android.content.SharedPreferences {
    private val values = mutableMapOf<String, Any?>()
    override fun getAll(): MutableMap<String, *> = values.toMutableMap()
    override fun getString(key: String, defValue: String?) = values[key] as? String ?: defValue
    override fun getStringSet(key: String, defValues: MutableSet<String>?) = defValues
    override fun getInt(key: String, defValue: Int) = values[key] as? Int ?: defValue
    override fun getLong(key: String, defValue: Long) = values[key] as? Long ?: defValue
    override fun getFloat(key: String, defValue: Float) = values[key] as? Float ?: defValue
    override fun getBoolean(key: String, defValue: Boolean) = values[key] as? Boolean ?: defValue
    override fun contains(key: String) = key in values
    override fun registerOnSharedPreferenceChangeListener(listener: android.content.SharedPreferences.OnSharedPreferenceChangeListener?) = Unit
    override fun unregisterOnSharedPreferenceChangeListener(listener: android.content.SharedPreferences.OnSharedPreferenceChangeListener?) = Unit
    override fun edit(): android.content.SharedPreferences.Editor = object : android.content.SharedPreferences.Editor {
        val pending = mutableMapOf<String, Any?>()
        val removed = mutableSetOf<String>()
        override fun putString(key: String, value: String?) = apply { pending[key] = value }
        override fun putStringSet(key: String, values: MutableSet<String>?) = apply { pending[key] = values }
        override fun putInt(key: String, value: Int) = apply { pending[key] = value }
        override fun putLong(key: String, value: Long) = apply { pending[key] = value }
        override fun putFloat(key: String, value: Float) = apply { pending[key] = value }
        override fun putBoolean(key: String, value: Boolean) = apply { pending[key] = value }
        override fun remove(key: String) = apply { removed += key }
        override fun clear() = apply { removed += values.keys }
        override fun commit(): Boolean { apply(); return true }
        override fun apply() {
            removed.forEach { values.remove(it) }
            values.putAll(pending)
        }
    }
}
