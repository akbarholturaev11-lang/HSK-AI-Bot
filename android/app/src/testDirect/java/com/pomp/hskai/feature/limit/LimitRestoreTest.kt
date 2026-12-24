package com.pomp.hskai.feature.limit

import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.ProOfferVideoDto
import java.io.IOException
import kotlinx.coroutines.test.runTest
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Response

class LimitRestoreTest {
    private val origin = "https://api.example.test"
    private val video = ProOfferVideoDto("ad:7", "/uploads/course_ads/a.mp4", "https://shop.example.test/p", "Open", 15)
    private val asked = mutableListOf<RestoreStep>()

    private fun repository(vararg answers: () -> Response<RestoreReply>, token: ApiResult<String> = ApiResult.Success("t")):
        LimitRestoreRepository {
        val queue = ArrayDeque(answers.toList())
        return LimitRestoreRepository(object : LimitRestoreApi {
            override suspend fun restore(auth: String, body: RestoreStep): Response<RestoreReply> {
                assertEquals("Bearer t", auth)
                asked += body
                return queue.removeFirst()()
            }
        }, { token }, pause = 1)
    }

    private fun refused(code: String): () -> Response<RestoreReply> = {
        Response.error(409, """{"ok":false,"error":"$code"}""".toResponseBody("application/json".toMediaType()))
    }
    private val offline: () -> Response<RestoreReply> = { throw IOException("offline") }

    @Test fun `only our own file or the Shop's with a length is played`() {
        assertEquals(Film("ad:7", "$origin/uploads/course_ads/a.mp4", 15, "https://shop.example.test/p", "Open"), video.film(origin))
        assertNull(video.copy(mediaUrl = "https://other.test/a.mp4").film(origin))
        assertNull(video.copy(mediaUrl = "").film(origin))
        val shop = video.copy(id = "laklak:prd_1", mediaUrl = "https://shop.example.test/v/a.mp4", buttonText = null)
        assertEquals(Film("laklak:prd_1", "https://shop.example.test/v/a.mp4", 15, "https://shop.example.test/p", null),
            shop.film(origin))
        for (bad in listOf("http://shop.example.test/a.mp4", "https://a@shop.example.test/a.mp4", "/a.mp4", "file:///a"))
            assertNull(shop.copy(mediaUrl = bad).film(origin))
        assertNull(video.copy(durationSeconds = 0).film(origin))
        // A link of another kind is left out and the video still plays; a link without words gets ours.
        for (link in listOf("intent://x", null)) assertNull(video.copy(linkUrl = link).film(origin)!!.link)
        assertEquals("https://shop.example.test/p" to null, video.copy(buttonText = " ").film(origin)!!.let { it.link to it.linkText })
    }

    @Test fun `a lost network and an early clock are asked again`() = runTest {
        val repository = repository(offline, { Response.success(RestoreReply(true, 31)) },
            refused("restore_too_early"), offline, { Response.success(RestoreReply(true)) })
        assertEquals(31, repository.begin("ad:7"))
        assertTrue(repository.finish(31))
        assertEquals(List(2) { RestoreStep(video = "ad:7") } + List(3) { RestoreStep(view_id = 31) }, asked)
    }

    @Test fun `a refusal is final`() = runTest {
        assertNull(repository(refused("restore_not_available")).begin("ad:7"))
        assertFalse(repository(refused("restore_not_found")).finish(31))
        assertNull(repository({ Response.success(RestoreReply(true, 0)) }).begin("ad:7"))
        assertNull(repository(token = ApiResult.Failure(ApiError.SessionExpired)).begin("ad:7"))
        assertEquals(3, asked.size)
    }
}
