package com.pomp.hskai.feature.practice

import com.pomp.hskai.core.audio.LessonAudioPlayer
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidCourseApi
import com.pomp.hskai.data.api.AndroidFeatureApi
import com.pomp.hskai.data.api.MistakeReviewAnswerRequest
import com.pomp.hskai.data.api.MistakeReviewAnswerResponse
import com.pomp.hskai.data.api.MistakeReviewCompleteRequest
import com.pomp.hskai.data.api.MistakeReviewCompleteResponse
import com.pomp.hskai.data.api.MistakeReviewKeyDto
import com.pomp.hskai.data.api.MistakeReviewQuestionDto
import com.pomp.hskai.data.api.MistakeReviewSessionDto
import com.pomp.hskai.data.api.MistakeReviewStartRequest
import com.pomp.hskai.data.api.MistakeReviewStartResponse
import com.pomp.hskai.data.api.MistakesOverviewResponse
import com.pomp.hskai.data.local.CourseMapCacheEntity
import com.pomp.hskai.data.local.CourseMapDao
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.data.repository.FeatureRepository
import java.lang.reflect.Proxy
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

private fun <T> unused(type: Class<T>): T = type.cast(Proxy.newProxyInstance(type.classLoader, arrayOf(type)) { _, method, _ ->
    error("Unexpected API call: ${method.name}")
})

private val CHOICE = MistakeReviewQuestionDto(
    id = "r1", prompt = "Tanlang", format = "meaning_choice", options = listOf("salom", "xayr", "rahmat"),
    key = MistakeReviewKeyDto(answerIndex = 0, correctAnswer = "salom", explanation = "你好 = salom"),
)
private val BUILDER = MistakeReviewQuestionDto(
    id = "r2", prompt = "Tuzing", format = "sentence_builder", tokens = listOf("学生", "是", "我"),
    key = MistakeReviewKeyDto(answerTokens = listOf("我", "是", "学生"), correctAnswer = "我是学生"),
)

private class ReviewApi(var questions: List<MistakeReviewQuestionDto>) : AndroidFeatureApi by unused(AndroidFeatureApi::class.java) {
    val starts = mutableListOf<MistakeReviewStartRequest>()
    val answers = mutableListOf<MistakeReviewAnswerRequest>()
    val completes = mutableListOf<MistakeReviewCompleteRequest>()
    var answerReply: suspend (MistakeReviewAnswerRequest) -> Response<MistakeReviewAnswerResponse> = {
        Response.success(MistakeReviewAnswerResponse(ok = true, questionId = it.questionId, correct = true))
    }

    override suspend fun mistakeReviewStart(authorization: String, body: MistakeReviewStartRequest): Response<MistakeReviewStartResponse> {
        starts += body
        return Response.success(MistakeReviewStartResponse(ok = true, session = MistakeReviewSessionDto(id = "review:1", questions = questions)))
    }

    override suspend fun mistakeReviewAnswer(authorization: String, body: MistakeReviewAnswerRequest): Response<MistakeReviewAnswerResponse> {
        answers += body
        return answerReply(body)
    }

    override suspend fun mistakes(
        authorization: String, category: String?, limit: Int, offset: Int, view: String?,
    ): Response<MistakesOverviewResponse> = Response.success(MistakesOverviewResponse(ok = true))

    override suspend fun mistakeReviewComplete(authorization: String, body: MistakeReviewCompleteRequest): Response<MistakeReviewCompleteResponse> {
        completes += body
        return Response.success(MistakeReviewCompleteResponse(ok = true, score = 1, total = body.answers.size))
    }
}

/**
 * NXT-001 3.7 (design decision 15): a Mistakes review answer shows right or
 * wrong at once, graded on the phone from the question's key, and is
 * recorded in order in the background. Finishing waits for those recordings;
 * a failure keeps the session with its error, and Finish tries again.
 */
@OptIn(ExperimentalCoroutinesApi::class)
class MistakeReviewLocalGradingTest {
    private val dispatcher = StandardTestDispatcher()

    @Before fun setUp() = Dispatchers.setMain(dispatcher)
    @After fun tearDown() = Dispatchers.resetMain()

    private val noAudio = object : LessonAudioPlayer {
        override suspend fun play(mp3: ByteArray, speed: Float) = Unit
        override fun release() = Unit
    }
    private val dao = object : CourseMapDao {
        override suspend fun find(level: String): CourseMapCacheEntity? = null
        override suspend fun findMostRecent(): CourseMapCacheEntity? = null
        override suspend fun upsert(entity: CourseMapCacheEntity) = Unit
        override suspend fun clear() = Unit
    }

    private fun model(api: ReviewApi) = PracticeViewModel(
        FeatureRepository(api, accessToken = { ApiResult.Success("test-access") }),
        CourseRepository(unused(AndroidCourseApi::class.java), accessToken = { ApiResult.Success("test-access") },
            dao = dao, json = Json { ignoreUnknownKeys = true }),
        noAudio,
    ).also { it.onCourseChanged("hsk1") }

    @Test
    fun `feedback shows at once while the answer request is held, and Finish waits for it`() = runTest(dispatcher) {
        val api = ReviewApi(listOf(CHOICE, BUILDER))
        val held = CompletableDeferred<Unit>()
        api.answerReply = { body ->
            held.await()
            Response.success(MistakeReviewAnswerResponse(ok = true, questionId = body.questionId, correct = true))
        }
        val vm = model(api)
        vm.startMistakeReview()
        runCurrent()
        assertTrue("the start asks for the keys", api.starts.single().localGrading)

        vm.answerReview(1)
        val wrong = vm.state.value.reviewFeedback
        assertNotNull("no frame waits for the network", wrong)
        assertFalse(wrong!!.correct)
        assertEquals(0, wrong.correctIndex)
        assertEquals("salom", wrong.correctAnswer)
        runCurrent()
        assertEquals("r1", api.answers.single().questionId)
        assertEquals(false, api.answers.single().localCorrect)

        vm.advanceReview()
        vm.answerReviewTokens(listOf("我", "是", "学生"))
        assertEquals(true, vm.state.value.reviewFeedback?.correct)
        assertEquals(1, vm.state.value.reviewStreak)

        vm.advanceReview()
        runCurrent()
        assertTrue(vm.state.value.isCompleting)
        assertTrue("completion waits for the held answers", api.completes.isEmpty())
        assertEquals("answers go one at a time, in order", 1, api.answers.size)

        held.complete(Unit)
        runCurrent()
        assertEquals(listOf("r1", "r2"), api.answers.map { it.questionId })
        assertEquals(listOf("我", "是", "学生"), api.answers[1].selectedTokens)
        assertEquals(true, api.answers[1].localCorrect)
        assertEquals(1, api.completes.size)
        assertEquals(setOf("r1", "r2"), api.completes.single().answers.map { it.questionId }.toSet())
        assertNotNull(vm.state.value.reviewResult)
        assertFalse(vm.state.value.isCompleting)
    }

    @Test
    fun `a failed recording keeps the session with its error, and Finish tries again`() = runTest(dispatcher) {
        val api = ReviewApi(listOf(CHOICE))
        api.answerReply = { Response.error(503, """{"ok":false}""".toResponseBody()) }
        val vm = model(api)
        vm.startMistakeReview()
        runCurrent()
        vm.answerReview(0)
        assertEquals(true, vm.state.value.reviewFeedback?.correct)
        runCurrent()

        vm.advanceReview()
        runCurrent()
        assertNotNull("the existing error shows", vm.state.value.error)
        assertFalse(vm.state.value.isCompleting)
        assertNull(vm.state.value.reviewResult)
        assertTrue(api.completes.isEmpty())
        assertNotNull("the session stays on the phone", vm.state.value.reviewSession)

        api.answerReply = { Response.success(MistakeReviewAnswerResponse(ok = true, questionId = it.questionId, correct = true)) }
        vm.advanceReview()
        runCurrent()
        assertEquals(listOf("r1", "r1", "r1"), api.answers.map { it.questionId })
        assertEquals(1, api.completes.size)
        assertNotNull(vm.state.value.reviewResult)
        assertNull(vm.state.value.error)
    }

    @Test
    fun `without a key the review waits for the server as before`() = runTest(dispatcher) {
        val api = ReviewApi(listOf(CHOICE.copy(key = null)))
        api.answerReply = { Response.success(MistakeReviewAnswerResponse(ok = true, questionId = it.questionId, correct = false, correctIndex = 2)) }
        val vm = model(api)
        vm.startMistakeReview()
        runCurrent()
        vm.answerReview(0)
        assertNull(vm.state.value.reviewFeedback)
        assertEquals(0, vm.state.value.reviewSelectedIndex)
        runCurrent()
        assertEquals("the server's verdict", 2, vm.state.value.reviewFeedback?.correctIndex)
        assertNull(api.answers.single().localCorrect)
    }

    @Test
    fun `leaving the review drops answers it had not sent`() = runTest(dispatcher) {
        val api = ReviewApi(listOf(CHOICE, BUILDER))
        api.answerReply = { Response.error(503, """{"ok":false}""".toResponseBody()) }
        val vm = model(api)
        vm.startMistakeReview()
        runCurrent()
        vm.answerReview(0)
        runCurrent()
        vm.resetReview()
        runCurrent()

        api.answerReply = { Response.success(MistakeReviewAnswerResponse(ok = true, questionId = it.questionId, correct = true)) }
        vm.startMistakeReview()
        runCurrent()
        vm.answerReview(0)
        runCurrent()
        vm.advanceReview()
        vm.answerReviewTokens(listOf("我", "是", "学生"))
        vm.advanceReview()
        runCurrent()
        assertEquals("one failed try, then only the new session's two", 3, api.answers.size)
        assertEquals(1, api.completes.size)
    }
}
