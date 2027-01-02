package com.pomp.hskai.data.repository

import com.pomp.hskai.R
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidStoriesApi
import com.pomp.hskai.data.api.StoryAskRequest
import com.pomp.hskai.data.api.StorySeenDto
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

/** What Lenta sends and reads, against the bodies of `app/api/story_series.py`. */
class StoriesRepositoryTest {
    private val server = MockWebServer()
    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }
    private var expired = 0
    private lateinit var stories: StoriesRepository

    @Before
    fun setUp() {
        server.start()
        stories = StoriesRepository(
            api = Retrofit.Builder().baseUrl(server.url("/"))
                .addConverterFactory(json.asConverterFactory("application/json".toMediaType())).build().create(AndroidStoriesApi::class.java),
            channel = "play", accessToken = { ApiResult.Success("token") }, onSessionExpired = { expired++ },
        )
    }

    @After fun tearDown() = server.shutdown()

    private fun <T> answered(body: String, code: Int = 200, call: suspend () -> T): T {
        server.enqueue(MockResponse().setResponseCode(code).setHeader("Content-Type", "application/json").setBody(body))
        return runBlocking { call() }
    }

    private fun sent(path: String): Set<String> = server.takeRequest(1, TimeUnit.SECONDS)!!.run {
        assertEquals("/api/v3/android/stories/$path", this.path)
        assertEquals("Bearer token", getHeader("Authorization"))
        val body = json.parseToJsonElement(this.body.readUtf8()).jsonObject
        body.map { (key, value) -> "$key=$value" }.toSet()
    }

    @Test
    fun `a feed is read with its texts, words and closed films`() {
        val result = answered("""{"ok":true,"limit":{"remaining":0},"saved":["我"],"new":["想"],"due":[],"later":1,
            "series":[{"series":"cafe","title":"Kafe","next":2,"parts":[1,2],"done":[1],"poster":"https://media.hskai.app/p.webp","ratio":1.184}],
            "parts":[{"series":"cafe","part":2,"seconds":31.5,"ratio":1.184,"video":null,"light":null,"poster":"p","end":"e",
              "lines":[{"at":0.4,"to":2.1,"zh":"我想。","tr":"Xohlayman.","words":["我","想","。"],"ask":[["Nega?","Chunki."]]}],
              "words":{"想":{"p":"xiǎng","m":"xohlamoq","g":"xohlash","ex":["我想喝水。","Wǒ xiǎng hē shuǐ.","Suv ichmoqchiman."]}},
              "chars":{"想":{"parts":[["心",null,"yurak"]],"hint":"yurakda"}}}]}""") { stories.feed("uz") }
        val feed = (result as ApiResult.Success).value
        assertEquals(0, feed.limit.remaining)
        val part = feed.parts.single()
        assertNull(part.video)
        assertEquals("xohlash", part.words.getValue("想").gloss)
        assertEquals(listOf("心", null, "yurak"), part.chars.getValue("想").parts.single())
        assertEquals(setOf("language=\"uz\"", "channel=\"play\""), sent("feed"))
    }

    @Test
    fun `the end of a part goes with the words that were opened`() {
        answered("""{"ok":true,"correct":false,"right":2,"next":null}""") { stories.finish("cafe", 6, 0, mapOf("想" to 3)) }
        assertEquals(setOf("series=\"cafe\"", "part=6", "answer=0", "lookups={\"想\":3}"), sent("finish"))
    }

    @Test
    fun `what became of the films that are not over`() {
        answered("""{"ok":true}""") { stories.seen(listOf(StorySeenDto("cafe", 1, 14), StorySeenDto("tea", 2, 9, place = 21))) }
        assertEquals(setOf("parts=[{\"series\":\"cafe\",\"part\":1,\"seconds\":14},{\"series\":\"tea\",\"part\":2,\"seconds\":9,\"place\":21}]"), sent("seen"))
        val feed = answered("""{"ok":true,"series":[{"series":"cafe","left":true}],"parts":[{"series":"tea","part":2,"place":21}]}""") { stories.feed("uz") }
        assertEquals(true to 21, (feed as ApiResult.Success).value.run { series.single().left to parts.single().place })
    }

    @Test
    fun `the star, its list and a question`() {
        val list = answered("""{"ok":true,"saved":["阿明"],"described":{"阿明":{"p":"Ā Míng","m":{"uz":"ism"}}}}""") { stories.savedWords() }
        assertEquals("ism", (list as ApiResult.Success).value.described.getValue("阿明").meaning["uz"])
        sent("words")
        answered("""{"ok":true,"saved":[]}""") { stories.save("想", saved = false) }
        assertEquals(setOf("word=\"想\"", "saved=false"), sent("words"))
        val answer = answered("""{"ok":true,"status":"processing"}""") { stories.ask(StoryAskRequest("uz", "cafe", 1, "id", 0, null, "Nega?")) }
        assertEquals("processing", (answer as ApiResult.Success).value.status)
        assertTrue("without a word there is no word", sent("ask").none { it.startsWith("word") })
    }

    @Test
    fun `refusals keep their own codes`() {
        fun code(name: String, status: Int = 409) = (answered("""{"ok":false,"error":"$name"}""", status) { stories.start("uz", "cafe", 3) } as ApiResult.Failure).error
        assertEquals("story_part_order", (code("story_part_order") as ApiError.Server).code)
        assertEquals("stories_closed", (code("stories_closed", 404) as ApiError.Server).code)
        assertEquals(R.string.hsk_course_stories_full, code("saved_words_full").messageRes)
        assertEquals(0, expired)
        val limit = answered("""{"ok":false,"error":"free_feature_limit_reached","limit_text":"Ertaga","reset_at":"2026-12-27T00:00:00Z",
            "offer":{"door":"story_part","offer":"price","opens_at":"2026-12-27T00:00:00Z"}}""", 403) { stories.start("uz", "cafe", 3) }
        val spent = (limit as ApiResult.Failure).error as ApiError.LimitReached
        assertEquals("Ertaga", spent.limitText)
        assertEquals("story_part", spent.offer?.door)
    }
}
