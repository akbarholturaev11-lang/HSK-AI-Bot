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
}
