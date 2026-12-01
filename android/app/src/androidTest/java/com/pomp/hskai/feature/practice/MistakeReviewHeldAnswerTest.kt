package com.pomp.hskai.feature.practice

import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.audio.LessonAudioPlayer
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidCourseApi
import com.pomp.hskai.data.api.AndroidFeatureApi
import com.pomp.hskai.data.api.MistakeReviewAnswerRequest
import com.pomp.hskai.data.api.MistakeReviewAnswerResponse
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
import java.util.concurrent.CopyOnWriteArrayList
import kotlinx.coroutines.CompletableDeferred
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import retrofit2.Response

private fun <T> unused(type: Class<T>): T = type.cast(Proxy.newProxyInstance(type.classLoader, arrayOf(type)) { _, method, _ ->
    error("Unexpected API call: ${method.name}")
})

/**
 * NXT-001 3.7: in the real review screen, Tekshirish shows right or wrong at
 * once while the answer request is still held by the server.
 */
@RunWith(AndroidJUnit4::class)
class MistakeReviewHeldAnswerTest {
    @get:Rule val compose = createComposeRule()

    private class HeldApi : AndroidFeatureApi by unused(AndroidFeatureApi::class.java) {
        val held = CompletableDeferred<Unit>()
        val answers = CopyOnWriteArrayList<MistakeReviewAnswerRequest>()
        override suspend fun mistakeReviewStart(authorization: String, body: MistakeReviewStartRequest) =
            Response.success(MistakeReviewStartResponse(ok = true, session = MistakeReviewSessionDto(
                id = "review:held",
                questions = listOf(MistakeReviewQuestionDto(
                    id = "r1", prompt = "Tanlang", format = "meaning_choice",
                    options = listOf("salom", "xayr", "rahmat"),
                    key = MistakeReviewKeyDto(answerIndex = 0, correctAnswer = "salom", explanation = "你好 = salom"),
                )),
            )))

        override suspend fun mistakeReviewAnswer(authorization: String, body: MistakeReviewAnswerRequest):
            Response<MistakeReviewAnswerResponse> {
            answers += body
            held.await()
            return Response.success(MistakeReviewAnswerResponse(ok = true, questionId = body.questionId, correct = false))
        }

        override suspend fun mistakes(authorization: String, category: String?, limit: Int, offset: Int, view: String?) =
            Response.success(MistakesOverviewResponse(ok = true))
    }

    private val dao = object : CourseMapDao {
        override suspend fun find(level: String): CourseMapCacheEntity? = null
        override suspend fun findMostRecent(): CourseMapCacheEntity? = null
        override suspend fun upsert(entity: CourseMapCacheEntity) = Unit
        override suspend fun clear() = Unit
    }

    @Test fun feedbackShowsWhileTheAnswerRequestIsHeld() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val api = HeldApi()
        val model = PracticeViewModel(
            FeatureRepository(api, accessToken = { ApiResult.Success("test-access") }),
            CourseRepository(unused(AndroidCourseApi::class.java), accessToken = { ApiResult.Success("test-access") },
                dao = dao, json = Json { ignoreUnknownKeys = true }),
            object : LessonAudioPlayer {
                override suspend fun play(mp3: ByteArray, speed: Float) = Unit
                override fun release() = Unit
            },
        )
        compose.runOnIdle {
            model.onCourseChanged("hsk1")
            model.startMistakeReview()
        }
        compose.setContent {
            val state by model.state.collectAsState()
            PompHskAiTheme {
                MistakesReviewRun(
                    state = state,
                    onSelect = model::answerReview,
                    onAdvance = model::advanceReview,
                    onCancel = {},
                    onSpeak = {},
                )
            }
        }
        compose.waitUntil(5_000) { compose.onAllNodesWithTextCount("xayr") > 0 }

        compose.onNodeWithText("xayr").performClick()
        compose.onNodeWithText(context.getString(R.string.hsk_course_check), ignoreCase = true).performClick()

        compose.onNodeWithText("${context.getString(R.string.mistakes_explanation)}: salom").assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.mistakes_finish), ignoreCase = true).assertIsDisplayed()
        compose.waitUntil(5_000) { api.answers.isNotEmpty() }
        assertEquals("r1", api.answers.single().questionId)
        assertEquals(false, api.answers.single().localCorrect)
        assertTrue("the request is still held", !api.held.isCompleted)
        api.held.complete(Unit)
    }

    private fun androidx.compose.ui.test.junit4.ComposeContentTestRule.onAllNodesWithTextCount(text: String) =
        onAllNodes(androidx.compose.ui.test.hasText(text)).fetchSemanticsNodes().size
}
