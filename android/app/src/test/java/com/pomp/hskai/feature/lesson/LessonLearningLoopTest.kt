package com.pomp.hskai.feature.lesson

import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.settings.LessonResumePoint
import com.pomp.hskai.core.settings.LessonResumeStore
import com.pomp.hskai.data.api.AndroidCourseApi
import com.pomp.hskai.data.api.AndroidLearningLoopApi
import com.pomp.hskai.data.api.CourseCompleteRequest
import com.pomp.hskai.data.api.CourseCompleteResponse
import com.pomp.hskai.data.api.CourseLessonResponse
import com.pomp.hskai.data.api.LoopAnswerRequestDto
import com.pomp.hskai.data.api.LoopAnswerResponseDto
import com.pomp.hskai.data.api.LoopAudioRequestDto
import com.pomp.hskai.data.api.LoopCollectionRequestDto
import com.pomp.hskai.data.api.LoopCollectionResponseDto
import com.pomp.hskai.data.api.LoopFeedbackDto
import com.pomp.hskai.data.api.LoopIssueRequestDto
import com.pomp.hskai.data.api.LoopIssueResponseDto
import com.pomp.hskai.data.api.LoopOwnedRequestDto
import com.pomp.hskai.data.api.LoopPresentationDto
import com.pomp.hskai.data.api.LoopQuestionDto
import com.pomp.hskai.data.api.LoopReceiptDto
import com.pomp.hskai.data.api.LoopRevealDto
import com.pomp.hskai.data.api.LoopShownRequestDto
import com.pomp.hskai.data.api.LoopShownResponseDto
import com.pomp.hskai.data.api.LoopStartResponseDto
import com.pomp.hskai.data.api.LoopTurnDto
import com.pomp.hskai.data.learningloop.LearningLoopLease
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.data.repository.LearningLoopRepository
import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

private const val ANCHOR = "lesson:hsk1:1:section:1:card:1"
private const val SESSION = "3f2b9c1e-8a4d-4c6b-9e7f-1a2b3c4d5e6f"

private fun loopPlan(family: String = "scene", afterRef: String = ANCHOR) =
    """{"version":1,"omit":[],"learning_loop":{"version":1,"items":[{"item_id":"hsk1.l1.$family.1","family":"$family"}],"anchor":{"after_ref":"$afterRef"}}}"""

/** The base deck with an optional `lesson_plan`; completion can carry a Learning Loop frame. */
private class LoopLessonApi(
    private val plan: String? = loopPlan(),
    previewHalf: Boolean = false,
) : FakeLessonApi(previewHalf = previewHalf) {
    var loopResult: JsonElement? = null

    override suspend fun lesson(authorization: String, lessonOrder: Int, accessRef: String): Response<CourseLessonResponse> {
        val base = checkNotNull(super.lesson(authorization, lessonOrder, accessRef).body())
        if (plan == null) return Response.success(base)
        return Response.success(base.copy(lesson = JsonObject(base.lesson + ("lesson_plan" to Json.parseToJsonElement(plan)))))
    }

    override suspend fun complete(authorization: String, body: CourseCompleteRequest): Response<CourseCompleteResponse> {
        val base = checkNotNull(super.complete(authorization, body).body())
        return Response.success(
            CourseCompleteResponse(
                ok = base.ok,
                completedLesson = base.completedLesson,
                completedLessonsCount = base.completedLessonsCount,
                duplicate = base.duplicate,
                learningLoopPayload = loopResult,
            ),
        )
    }
}

private fun sceneReceipt(request: LoopIssueRequestDto, id: String = "receipt-1") = LoopReceiptDto(
    id = id,
    requestId = request.requestId,
    purpose = "formative",
    keyExposed = true,
    question = LoopQuestionDto(options = listOf("我很好。", "再见。", "谢谢。"), answerIndex = 0),
    presentation = LoopPresentationDto(
        family = "scene",
        sceneLabel = "Kafe",
        setting = "cafe",
        partner = "monkey",
        turns = listOf(LoopTurnDto("A", "你好吗？", "nǐ hǎo ma?", "Qalaysiz?")),
    ),
)

private fun missionReceipt(request: LoopIssueRequestDto) = LoopReceiptDto(
    id = "receipt-m",
    requestId = request.requestId,
    purpose = "mission",
    keyExposed = false,
    question = LoopQuestionDto(prompt = "Choy so'rang", options = listOf("我要茶。", "我是茶。", "茶我要。")),
    presentation = LoopPresentationDto(
        family = "mission",
        sceneLabel = "Kafe",
        setting = "cafe",
        partner = "rabbit",
        turns = listOf(LoopTurnDto("A", "你要什么？", "nǐ yào shénme?", "Nima olasiz?")),
    ),
)

private val reveal = LoopRevealDto(
    model = LoopTurnDto("B", "我很好。", "wǒ hěn hǎo.", "Yaxshiman."),
    continuation = listOf(LoopTurnDto("A", "太好了！", "tài hǎo le!", "Juda yaxshi!")),
)

private class FakeLoopApi(
    var onIssue: suspend (LoopIssueRequestDto) -> LoopReceiptDto? = { sceneReceipt(it) },
    var startOk: Boolean = true,
    var onAnswer: (LoopAnswerRequestDto) -> LoopAnswerResponseDto? = {
        LoopAnswerResponseDto(ok = true, correct = it.selectedIndex == 0, unaided = true, verified = true,
            feedback = LoopFeedbackDto(correctIndex = 0, correctAnswer = "我很好。"), presentation = reveal)
    },
    var audioOk: Boolean = true,
) : AndroidLearningLoopApi {
    val issues = mutableListOf<LoopIssueRequestDto>()
    val starts = mutableListOf<LoopOwnedRequestDto>()
    val shown = mutableListOf<LoopShownRequestDto>()
    val answers = mutableListOf<LoopAnswerRequestDto>()
    val audio = mutableListOf<LoopAudioRequestDto>()

    override suspend fun issue(authorization: String, body: LoopIssueRequestDto): Response<LoopIssueResponseDto> {
        issues += body
        val receipt = onIssue(body)
        return Response.success(LoopIssueResponseDto(ok = true, enabled = receipt != null, receipt = receipt))
    }

    override suspend fun start(authorization: String, body: LoopOwnedRequestDto): Response<LoopStartResponseDto> {
        starts += body
        return Response.success(LoopStartResponseDto(ok = startOk, started = startOk))
    }

    override suspend fun shown(authorization: String, body: LoopShownRequestDto): Response<LoopShownResponseDto> {
        shown += body
        return Response.success(LoopShownResponseDto(ok = true, shown = true))
    }

    override suspend fun answer(authorization: String, body: LoopAnswerRequestDto): Response<LoopAnswerResponseDto> {
        answers += body
        val response = onAnswer(body) ?: throw IOException("offline")
        return Response.success(response)
    }

    override suspend fun audio(authorization: String, body: LoopAudioRequestDto): Response<ResponseBody> {
        audio += body
        if (!audioOk) return Response.error(503, "{}".toResponseBody())
        return Response.success("role:${body.part}:${body.index}".padEnd(80, '.').toResponseBody("audio/mpeg".toMediaType()))
    }

    override suspend fun collection(authorization: String, body: LoopCollectionRequestDto): Response<LoopCollectionResponseDto> =
        Response.success(LoopCollectionResponseDto(ok = true, enabled = false))
}

private data class LoopOfficial(val correct: Int, val graded: Int, val hearts: Int, val streak: Int, val index: Int)

private fun LessonUiState.loopOfficial() = LoopOfficial(correctCount, gradedAnswered, hearts, answerStreak, cardIndex)

@OptIn(ExperimentalCoroutinesApi::class)
class LessonLearningLoopTest {

    private val dispatcher = StandardTestDispatcher()
    private var clock = 10_000L

    @Before
    fun setUp() = Dispatchers.setMain(dispatcher)

    @After
    fun tearDown() = Dispatchers.resetMain()

    private fun viewModel(
        api: AndroidCourseApi = LoopLessonApi(),
        loop: AndroidLearningLoopApi? = FakeLoopApi(),
        audioPlayer: FakeLessonAudioPlayer = FakeLessonAudioPlayer(),
        attempt: String = "attempt-1",
        resumeStore: LessonResumeStore? = null,
    ) = LessonViewModel(
        repository = CourseRepository(
            api = api,
            accessToken = { ApiResult.Success("access-1") },
            dao = NoopDao(),
            json = Json { ignoreUnknownKeys = true },
            ioDispatcher = dispatcher,
        ),
        audioPlayer = audioPlayer,
        level = "hsk1",
        lessonOrder = 1,
        language = AppLanguage.UZBEK,
        resumeStore = resumeStore,
        learningLoopRepository = loop?.let { LearningLoopRepository(it, { ApiResult.Success("access-1") }) },
        learningLoopLease = LearningLoopLease(clock = { clock }),
        eventIdFactory = { SESSION },
    ).also { it.beginAttempt(attempt) }

    /** Plays the rest of the base deck with fixed answers; the loop item, if shown, is answered by [onLoop]. */
    private fun TestScope.finishDeck(model: LessonViewModel, onLoop: (LearningLoopCardState) -> Unit = {}) {
        var guard = 0
        while (model.state.value.outcome is LessonOutcome.InProgress && guard++ < 40) {
            val loop = model.state.value.learningLoop
            if (loop != null) {
                onLoop(loop)
                advanceUntilIdle()
                model.continueLearningLoop()
                continue
            }
            when (val card = model.state.value.currentCard) {
                is com.pomp.hskai.domain.model.ChoiceCard -> model.answerChoice(card, 1)
                is com.pomp.hskai.domain.model.SentenceBuilderCard -> model.answerBuilder(card, card.answerTokens)
                is com.pomp.hskai.domain.model.MatchPairsCard -> model.answerMatchPairs(card)
                null -> break
                else -> Unit
            }
            model.advance()
            advanceUntilIdle()
        }
    }

    @Test
    fun `a scene after its anchor is shown once, graded at once and moves nothing official`() = runTest(dispatcher) {
        val loopApi = FakeLoopApi()
        val api = LoopLessonApi()
        val model = viewModel(api, loopApi)
        advanceUntilIdle()

        // The receipt is asked for while the anchor card is on screen.
        val issue = loopApi.issues.single()
        assertEquals(LoopIssueRequestDto(issue.requestId, "hsk1", 1, "uz", "hsk1.l1.scene.1", "formative"), issue)
        assertTrue(issue.requestId.isNotBlank())

        val before = model.state.value.loopOfficial()
        model.advance()
        val shown = model.state.value.learningLoop!!
        assertEquals("receipt-1", shown.receipt.id)
        assertEquals("the base card behind it is the next one", 1, model.state.value.cardIndex)
        advanceUntilIdle()
        assertEquals(listOf(LoopOwnedRequestDto("receipt-1", "formative")), loopApi.starts)
        assertEquals(listOf(LoopShownRequestDto("receipt-1", "formative", SESSION)), loopApi.shown)

        // Nothing advances behind it.
        model.advance()
        assertEquals(1, model.state.value.cardIndex)

        model.answerLearningLoop(selectedIndex = 1)
        model.answerLearningLoop(selectedIndex = 0)
        // The scene's key is exposed: the verdict is on screen before the server answers.
        assertEquals(false, model.state.value.learningLoop?.correct)
        assertEquals(0, model.state.value.learningLoop?.correctIndex)
        advanceUntilIdle()
        val revealed = model.state.value.learningLoop!!
        assertEquals(listOf(1), loopApi.answers.map { it.selectedIndex })
        assertEquals("我很好。", revealed.model?.zh)
        assertEquals(listOf("太好了！"), revealed.continuation.map { it.zh })
        assertEquals(
            "a wrong item costs no heart or streak and the index stays",
            before.copy(index = 1),
            model.state.value.loopOfficial(),
        )

        model.continueLearningLoop()
        assertNull(model.state.value.learningLoop)
        assertEquals(1, model.state.value.cardIndex)

        finishDeck(model) { error("the item is shown only once") }
        assertTrue(model.state.value.outcome is LessonOutcome.Completed)
        assertEquals(1, loopApi.issues.size)
    }

    @Test
    fun `the completion request is the same with or without the item`() = runTest(dispatcher) {
        val plain = LoopLessonApi(plan = null)
        val without = viewModel(plain, loop = null)
        advanceUntilIdle()
        finishDeck(without)

        val looped = LoopLessonApi()
        val with = viewModel(looped, FakeLoopApi())
        advanceUntilIdle()
        finishDeck(with) { with.answerLearningLoop(selectedIndex = 0) }

        assertEquals(plain.completions.single(), looped.completions.single())
        assertEquals(SESSION, looped.completions.single().eventId)
        val a = without.state.value.outcome as LessonOutcome.Completed
        val b = with.state.value.outcome as LessonOutcome.Completed
        assertEquals(a.correct to a.graded, b.correct to b.graded)
    }

    @Test
    fun `a mission waits for the server verdict and then shows the model`() = runTest(dispatcher) {
        val loopApi = FakeLoopApi(
            onIssue = { missionReceipt(it) },
            onAnswer = {
                LoopAnswerResponseDto(ok = true, correct = false, feedback = LoopFeedbackDto(correctIndex = 0, correctAnswer = "我要茶。"),
                    presentation = LoopRevealDto(model = LoopTurnDto("B", "我要茶。", "wǒ yào chá.", "Choy olaman.")))
            },
        )
        val model = viewModel(LoopLessonApi(plan = loopPlan("mission")), loopApi)
        advanceUntilIdle()
        assertEquals("mission", loopApi.issues.single().purpose)
        model.advance()
        model.answerLearningLoop(selectedIndex = 2)
        val checking = model.state.value.learningLoop!!
        assertTrue(checking.checking)
        assertNull("no verdict before the server's", checking.correct)
        advanceUntilIdle()
        val judged = model.state.value.learningLoop!!
        assertFalse(judged.checking)
        assertEquals(false, judged.correct)
        assertEquals(0, judged.correctIndex)
        assertEquals("我要茶。", judged.model?.zh)
    }

    @Test
    fun `an item is never shown 45 seconds after its request was sent`() = runTest(dispatcher) {
        val gate = CompletableDeferred<Unit>()
        val loopApi = FakeLoopApi(onIssue = { gate.await(); sceneReceipt(it) })
        val model = viewModel(LoopLessonApi(), loopApi)
        advanceUntilIdle()
        clock += 45_000
        gate.complete(Unit)
        advanceUntilIdle()
        model.advance()
        assertNull(model.state.value.learningLoop)
        assertEquals(1, model.state.value.cardIndex)

        val second = viewModel(LoopLessonApi(), FakeLoopApi())
        advanceUntilIdle()
        clock += 45_000
        second.advance()
        advanceUntilIdle()
        assertNull("bound in time, shown too late", second.state.value.learningLoop)
    }

    @Test
    fun `going to the background or offline before the item drops it`() = runTest(dispatcher) {
        val loopApi = FakeLoopApi()
        val model = viewModel(LoopLessonApi(), loopApi)
        advanceUntilIdle()
        model.interruptLearningLoop()
        model.advance()
        advanceUntilIdle()
        assertNull(model.state.value.learningLoop)
        assertTrue(loopApi.starts.isEmpty())
    }

    @Test
    fun `a new attempt never inherits the previous one's receipt`() = runTest(dispatcher) {
        val gate = CompletableDeferred<Unit>()
        var calls = 0
        val loopApi = FakeLoopApi(onIssue = { request ->
            if (++calls == 1) gate.await()
            sceneReceipt(request, id = "receipt-$calls")
        })
        val model = viewModel(LoopLessonApi(), loopApi)
        advanceUntilIdle()
        // Process death or an owner switch: the lesson opens again as a new attempt.
        model.beginAttempt("attempt-2")
        advanceUntilIdle()
        gate.complete(Unit)
        advanceUntilIdle()
        assertEquals(2, loopApi.issues.size)
        assertFalse(loopApi.issues[0].requestId == loopApi.issues[1].requestId)
        model.advance()
        assertEquals("receipt-2", model.state.value.learningLoop?.receipt?.id)
    }

    @Test
    fun `after process death a lesson resumed past the anchor asks for nothing`() = runTest(dispatcher) {
        // The receipt lived only in memory; the reopened lesson keeps its plan.
        val loopApi = FakeLoopApi()
        val model = viewModel(LoopLessonApi(), loopApi, resumeStore = ResumeAt(2))
        advanceUntilIdle()
        assertEquals(2, model.state.value.cardIndex)
        assertTrue(loopApi.issues.isEmpty())
        model.advance()
        advanceUntilIdle()
        assertNull(model.state.value.learningLoop)

        // Resumed on the anchor itself, the item is still offered once.
        val onAnchor = FakeLoopApi()
        val again = viewModel(LoopLessonApi(), onAnchor, resumeStore = ResumeAt(0))
        advanceUntilIdle()
        assertEquals(1, onAnchor.issues.size)
    }

    @Test
    fun `failures and old payloads keep the lesson as planned`() = runTest(dispatcher) {
        // Server keeps the base lesson.
        val off = FakeLoopApi(onIssue = { null })
        val a = viewModel(LoopLessonApi(), off)
        advanceUntilIdle()
        a.advance()
        assertNull(a.state.value.learningLoop)
        assertEquals(1, a.state.value.cardIndex)

        // The issue request fails.
        val broken = FakeLoopApi(onIssue = { throw IOException("offline") })
        val b = viewModel(LoopLessonApi(), broken)
        advanceUntilIdle()
        b.advance()
        assertNull(b.state.value.learningLoop)

        // An older payload without a plan, and a free preview, ask for nothing.
        val quiet = FakeLoopApi()
        viewModel(LoopLessonApi(plan = null), quiet)
        viewModel(LoopLessonApi(previewHalf = true), quiet)
        advanceUntilIdle()
        assertTrue(quiet.issues.isEmpty())

        // A receipt that is not what was asked for is not drawn.
        val wrong = FakeLoopApi(onIssue = { missionReceipt(it) })
        val c = viewModel(LoopLessonApi(), wrong)
        advanceUntilIdle()
        c.advance()
        assertNull(c.state.value.learningLoop)
    }

    @Test
    fun `a refused start leaves a scene graded on the phone and a mission unchecked`() = runTest(dispatcher) {
        val scene = FakeLoopApi(startOk = false)
        val a = viewModel(LoopLessonApi(), scene)
        advanceUntilIdle()
        a.advance()
        a.answerLearningLoop(selectedIndex = 0)
        advanceUntilIdle()
        val graded = a.state.value.learningLoop!!
        assertEquals(true, graded.correct)
        assertEquals("the gap is filled from the scene's own key", "我很好。", graded.model?.zh)
        assertTrue("an answer is never sent for an unstarted receipt", scene.answers.isEmpty())
        a.continueLearningLoop()
        assertNull(a.state.value.learningLoop)

        val mission = FakeLoopApi(onIssue = { missionReceipt(it) }, onAnswer = { null })
        val b = viewModel(LoopLessonApi(plan = loopPlan("mission")), mission)
        advanceUntilIdle()
        b.advance()
        b.answerLearningLoop(selectedIndex = 0)
        advanceUntilIdle()
        val unchecked = b.state.value.learningLoop!!
        assertTrue(unchecked.unchecked)
        assertNull(unchecked.correct)
        b.continueLearningLoop()
        assertNull(b.state.value.learningLoop)
    }

    @Test
    fun `lines speak in the role voice and fall back to the plain voice`() = runTest(dispatcher) {
        val player = FakeLessonAudioPlayer()
        val loopApi = FakeLoopApi()
        val model = viewModel(LoopLessonApi(), loopApi, player)
        advanceUntilIdle()
        model.advance()
        model.speakLearningLoopLine(LessonViewModel.LOOP_PART_TURN, 0, automatic = true)
        advanceUntilIdle()
        assertTrue(String(player.clips.last()).startsWith("role:turn:0"))
        assertEquals("one clip per line, warmed once", 1, loopApi.audio.count { it.part == "turn" && it.index == 0 })

        val silent = FakeLoopApi(audioOk = false)
        val fallback = FakeLessonAudioPlayer()
        val other = viewModel(LoopLessonApi(), silent, fallback)
        advanceUntilIdle()
        other.advance()
        other.speakLearningLoopLine(LessonViewModel.LOOP_PART_TURN, 0)
        advanceUntilIdle()
        assertEquals("audio:你好吗？", String(fallback.clips.last()))
    }

    @Test
    fun `the result frame is read only for this completion`() = runTest(dispatcher) {
        val frame = Json.parseToJsonElement(
            """{"version":1,"mission":{"statement":"Kafeda choy so'ray olasiz","status":"demonstrated_in_task_mode","response_mode":"tiles",
              "example":{"zh":"我要茶。","pinyin":"wǒ yào chá.","translation":"Choy olaman."}},
              "goal":{"emphasis":"recognition_coverage","recognition_coverage":{"level":"hsk1","exposed_words":40,"vocabulary_words_total":150}},
              "collection":{"change":{"exposed_words":3}},"continue":{"question":"Narxni qanday so'raysiz?"}}"""
        )
        val api = LoopLessonApi().also { it.loopResult = frame }
        val model = viewModel(api, FakeLoopApi())
        advanceUntilIdle()
        finishDeck(model) { model.answerLearningLoop(selectedIndex = 0) }
        val result = (model.state.value.outcome as LessonOutcome.Completed).learningLoop
        assertEquals(true, result?.mission?.demonstrated)
        assertEquals(true, result?.mission?.tiles)
        assertEquals(3, result?.newWords)
        assertEquals("Narxni qanday so'raysiz?", result?.nextQuestion)

        val duplicate = LoopLessonApi().also { it.loopResult = frame; it.completeDuplicate = true }
        val again = viewModel(duplicate, FakeLoopApi())
        advanceUntilIdle()
        finishDeck(again) { again.answerLearningLoop(selectedIndex = 0) }
        assertNull((again.state.value.outcome as LessonOutcome.Completed).learningLoop)
    }
}

/** A remembered resume point, as after process death. */
private class ResumeAt(private val index: Int) : LessonResumeStore {
    override suspend fun lessonResumeIndex(level: String, order: Int) = index
    override suspend fun lessonResumePoint(level: String, order: Int) = LessonResumePoint(index)
    override suspend fun setLessonResumeIndex(level: String, order: Int, index: Int) = Unit
    override suspend fun clearLessonResume(level: String, order: Int) = Unit
}
