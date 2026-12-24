package com.pomp.hskai.feature.lesson

import com.pomp.hskai.core.audio.LessonAudioPlayer
import com.pomp.hskai.core.audio.VoiceRecorder
import com.pomp.hskai.core.audio.VoiceRecording
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.settings.LessonResumeStore
import com.pomp.hskai.data.api.AndroidCourseApi
import com.pomp.hskai.data.api.CourseCompleteRequest
import com.pomp.hskai.data.api.CourseCompleteResponse
import com.pomp.hskai.data.api.CourseLearningReviewDto
import com.pomp.hskai.data.api.CourseLessonResponse
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.StrokeDataDto
import com.pomp.hskai.data.api.VoicePronounceResponse
import com.pomp.hskai.data.api.DictionaryResponse
import com.pomp.hskai.data.api.LanguageRequest
import com.pomp.hskai.data.api.NotificationsRequest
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
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.MatchPairsCard
import com.pomp.hskai.domain.model.SentenceBuilderCard
import com.pomp.hskai.domain.model.UnsupportedCard
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.jsonObject
import okhttp3.ResponseBody
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

private const val LESSON_BODY = """
{"ok":true,"lesson":{
 "source_lesson":1,"part_no":1,"part_count":3,"checkpoint":false,
 "title":{"uz":"1-dars","ru":"Урок 1","tj":"Дарси 1"},
 "subtitle":{"uz":"1-qism","ru":"Часть 1","tj":"Қисми 1"},
 "sections":[{"section_no":1,"section_purpose":"practice","cards":[
   {"type":"active_word","word":{"no":1,"zh":"你","pinyin":"nǐ","pos":"pron.",
    "meaning":{"uz":"sen","ru":"ты","tj":"ту"}}},
   {"type":"hanzi_choice","prompt":{"uz":"?","ru":"?","tj":"?"},
    "title":{"uz":"Tanlang","ru":"?","tj":"?"},
    "options":["你","好"],"correct_index":0,
    "explanation":{"uz":"你 = sen","ru":"?","tj":"?"}},
   {"type":"sentence_builder","sentence":{"uz":"Salom!","ru":"?","tj":"?"},
    "tokens":["好","你"],"answer_tokens":["你","好"],
    "explanation":{"uz":"你好！","ru":"?","tj":"?"}},
   {"type":"match_pairs","pairs":[["你",{"uz":"sen","ru":"ты","tj":"ту"}],
    ["好",{"uz":"yaxshi","ru":"хорошо","tj":"хуб"}]],
    "explanation":{"uz":"Juftliklar","ru":"?","tj":"?"}},
   {"type":"tone_drill_v2"},
   {"type":"pronunciation","phrase":"你","pinyin":"nǐ",
    "translation":{"uz":"sen","ru":"ты","tj":"ту"}}
 ]}]}}
"""

internal class NoopDao : CourseMapDao {
    override suspend fun find(level: String): CourseMapCacheEntity? = null
    override suspend fun findMostRecent(): CourseMapCacheEntity? = null
    override suspend fun upsert(entity: CourseMapCacheEntity) = Unit
    override suspend fun clear() = Unit
}

private fun lessonPayload() = Json.parseToJsonElement(LESSON_BODY)
    .jsonObject
    .getValue("lesson")
    .jsonObject

internal open class FakeLessonApi(
    private val previewHalf: Boolean = false,
    private val previewCardLimit: Int = if (previewHalf) 3 else 6,
) : AndroidCourseApi {
    override suspend fun unlockLesson(
        authorization: String,
        body: LessonUnlockRequest,
    ): Response<LessonUnlockResponse> = throw NotImplementedError()

    val completions = mutableListOf<CourseCompleteRequest>()
    var completeOk = true
    var completeDuplicate = false
    var completeLearningResult: JsonElement? = null
    var lastTtsAuthorization: String? = null
    var lastTtsText: String? = null

    override suspend fun courseMap(
        authorization: String,
        timezoneOffsetMinutes: Int,
    ): Response<CourseMapDto> = throw NotImplementedError()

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
    ): Response<CourseLessonResponse> = Response.success(
        CourseLessonResponse(
            ok = true,
            level = "hsk1",
            lessonOrder = lessonOrder,
            previewHalf = previewHalf,
            previewCardLimit = previewCardLimit,
            totalCards = 6,
            completionAllowed = !previewHalf,
            completionError = if (previewHalf) "free_preview_completed" else null,
            lesson = lessonPayload(),
        )
    )

    val strokeRequests = mutableListOf<String>()

    override suspend fun stroke(
        authorization: String,
        char: String,
    ): Response<StrokeDataDto> {
        strokeRequests += char
        return Response.success(
            StrokeDataDto(
                strokes = listOf("M 100 100 L 900 100"),
                medians = listOf(listOf(listOf(100f, 100f), listOf(900f, 100f))),
            )
        )
    }


    override suspend fun tts(
        authorization: String,
        text: String,
        rate: String,
    ): Response<ResponseBody> {
        lastTtsAuthorization = authorization
        lastTtsText = text
        return Response.success("audio:$text".toResponseBody())
    }

    override suspend fun complete(
        authorization: String,
        body: CourseCompleteRequest,
    ): Response<CourseCompleteResponse> {
        completions += body
        return Response.success(
            CourseCompleteResponse(
                ok = completeOk,
                completedLesson = body.lessonOrder,
                completedLessonsCount = body.lessonOrder,
                duplicate = completeDuplicate,
                learningResultPayload = completeLearningResult,
            )
        )
    }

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

/** A deck long enough to make more mistakes than one completion may carry. */
private class ManyChoicesLessonApi(private val count: Int) : FakeLessonApi() {
    override suspend fun lesson(
        authorization: String,
        lessonOrder: Int,
        accessRef: String,
    ): Response<CourseLessonResponse> {
        val cards = List(count) {
            """{"type":"hanzi_choice","prompt":"?","title":"?","options":["你","好"],"correct_index":0,"explanation":"?"}"""
        }.joinToString(",")
        val payload = Json.parseToJsonElement(
            """{"source_lesson":1,"part_no":1,"part_count":1,"checkpoint":false,"title":"1","subtitle":"1",
            "sections":[{"section_no":1,"section_purpose":"practice","cards":[$cards]}]}"""
        ).jsonObject
        val base = checkNotNull(super.lesson(authorization, lessonOrder, accessRef).body())
        return Response.success(base.copy(totalCards = count, lesson = payload))
    }
}

internal class FakeLessonAudioPlayer : LessonAudioPlayer {
    val clips = mutableListOf<ByteArray>()
    val speeds = mutableListOf<Float>()
    var releaseCalls = 0

    override suspend fun play(mp3: ByteArray, speed: Float) {
        clips += mp3
        speeds += speed
    }

    override fun release() {
        releaseCalls++
    }
}

private class FakeVoiceRecorder : VoiceRecorder {
    override var isRecording: Boolean = false
        private set
    var cancelCalls = 0

    override fun start() {
        isRecording = true
    }

    override suspend fun stop(): VoiceRecording {
        check(isRecording)
        isRecording = false
        return VoiceRecording("data:audio/mp4;base64,dGVzdA==", 4)
    }

    override fun cancel() {
        isRecording = false
        cancelCalls++
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class LessonViewModelTest {

    private val dispatcher = StandardTestDispatcher()

    @Before
    fun setUp() = Dispatchers.setMain(dispatcher)

    @After
    fun tearDown() = Dispatchers.resetMain()

    private fun repository(api: AndroidCourseApi) = CourseRepository(
        api = api,
        accessToken = { ApiResult.Success("access-1") },
        dao = NoopDao(),
        json = Json { ignoreUnknownKeys = true },
        ioDispatcher = dispatcher,
    )

    @Test
    fun `the writing sheet walks a phrase one character at a time`() = runTest(dispatcher) {
        val api = FakeLessonApi()
        val model = viewModel(api)
        advanceUntilIdle()

        // A listening card's target is the whole sentence that was said. It
        // used to be drawn into one box, on top of itself.
        model.openWriter(WriterTarget("我想去。", "wǒ xiǎng qù", ""))
        advanceUntilIdle()

        // The full stop has no strokes, so it is not one of the steps.
        assertEquals(listOf("我", "想", "去"), model.state.value.writerChar?.characters)
        assertEquals(0, model.state.value.writerIndex)
        assertEquals(listOf("我"), api.strokeRequests)
        assertTrue(model.state.value.writerStrokes?.isNotEmpty() == true)

        model.showWriterCharacter(1)
        advanceUntilIdle()
        assertEquals(1, model.state.value.writerIndex)
        assertEquals(listOf("我", "想"), api.strokeRequests)

        // Past the end is ignored rather than emptying the sheet.
        model.showWriterCharacter(3)
        advanceUntilIdle()
        assertEquals(1, model.state.value.writerIndex)
        assertEquals(listOf("我", "想"), api.strokeRequests)

        model.closeWriter()
        assertNull(model.state.value.writerChar)
    }

    private fun viewModel(
        api: AndroidCourseApi = FakeLessonApi(),
        audioPlayer: LessonAudioPlayer = FakeLessonAudioPlayer(),
        resumeStore: LessonResumeStore? = null,
        voiceRecorder: VoiceRecorder? = null,
        pronunciationScorer: PronunciationScorer? = null,
        eventIdFactory: () -> String = {
            "android:0d1f2e3a4b5c6d7e8f90a1b2c3d4e5f6"
        },
    ) = LessonViewModel(
        repository = repository(api),
        audioPlayer = audioPlayer,
        level = "hsk1",
        lessonOrder = 1,
        language = AppLanguage.UZBEK,
        eventIdFactory = eventIdFactory,
        resumeStore = resumeStore,
        voiceRecorder = voiceRecorder,
        pronunciationScorer = pronunciationScorer,
    ).also { it.beginAttempt("attempt-1") }

    @Test
    fun `pronunciation card records scores and reveals feedback`() = runTest(dispatcher) {
        val recorder = FakeVoiceRecorder()
        var scoredTarget = ""
        val model = viewModel(
            resumeStore = FakeResumeStore(index = 5),
            voiceRecorder = recorder,
            pronunciationScorer = object : PronunciationScorer {
                override suspend fun score(
                    target: String,
                    targetPinyin: String,
                    language: String,
                    level: String,
                    audioDataUrl: String,
                ): ApiResult<VoicePronounceResponse> {
                    scoredTarget = target
                    return ApiResult.Success(VoicePronounceResponse(ok = true, score = 82, heard = target))
                }
            },
        )
        advanceUntilIdle()

        model.speakPronunciation()
        assertTrue(recorder.isRecording)
        assertTrue(model.state.value.isPronunciationRecording)

        advanceTimeBy(LessonViewModel.PRONUNCIATION_WINDOW_MILLIS)
        advanceUntilIdle()

        assertEquals("你", scoredTarget)
        assertEquals(82, model.state.value.pronunciationScore)
        assertTrue(model.state.value.answer is AnswerState.Checked)
        assertFalse(model.state.value.isPronunciationRecording)
        assertFalse(model.state.value.isPronunciationScoring)
    }

    @Test
    fun `leaving a pronunciation card releases the microphone`() = runTest(dispatcher) {
        val recorder = FakeVoiceRecorder()
        val model = viewModel(
            resumeStore = FakeResumeStore(index = 5),
            voiceRecorder = recorder,
            pronunciationScorer = object : PronunciationScorer {
                override suspend fun score(
                    target: String,
                    targetPinyin: String,
                    language: String,
                    level: String,
                    audioDataUrl: String,
                ) = ApiResult.Success(VoicePronounceResponse(ok = true, score = 90))
            },
        )
        advanceUntilIdle()

        model.speakPronunciation()
        model.endAttempt("attempt-1")

        assertFalse(recorder.isRecording)
        assertTrue(recorder.cancelCalls > 0)
        assertFalse(model.state.value.isPronunciationRecording)
    }

    /** In-memory stand-in for the DataStore-backed resume point. */
    private class FakeResumeStore(var index: Int = 0) : LessonResumeStore {
        var cleared = false

        override suspend fun lessonResumeIndex(level: String, order: Int): Int = index

        override suspend fun setLessonResumeIndex(level: String, order: Int, index: Int) {
            this.index = index
        }

        override suspend fun clearLessonResume(level: String, order: Int) {
            cleared = true
            index = 0
        }
    }

    @Test
    fun `a half-finished lesson opens on the card it was left on`() = runTest {
        val store = FakeResumeStore(index = 2)
        val model = viewModel(resumeStore = store)
        advanceUntilIdle()

        assertEquals(2, model.state.value.cardIndex)
    }

    @Test
    fun `a saved position past the last card falls back to the last card`() = runTest {
        val store = FakeResumeStore(index = 99)
        val model = viewModel(resumeStore = store)
        advanceUntilIdle()

        assertEquals(5, model.state.value.cardIndex)
    }

    @Test
    fun `moving on records the new position`() = runTest {
        val store = FakeResumeStore()
        val model = viewModel(resumeStore = store)
        advanceUntilIdle()

        model.acknowledge()
        advanceUntilIdle()

        assertEquals(1, store.index)
    }

    @Test
    fun `the whole deck is loaded, including the unknown card`() = runTest {
        val model = viewModel()
        advanceUntilIdle()

        val state = model.state.value
        assertFalse(state.isLoading)
        assertEquals(6, state.totalCards)
        assertTrue(state.cards[4] is UnsupportedCard)
        assertEquals(3, state.lesson?.gradedCards?.size)
    }

    @Test
    fun `a correct choice is counted and explained`() = runTest {
        val model = viewModel()
        advanceUntilIdle()
        model.acknowledge()

        val card = model.state.value.currentCard as ChoiceCard
        model.answerChoice(card, 0)

        val answer = model.state.value.answer as AnswerState.Checked
        assertTrue(answer.isCorrect)
        assertEquals("你 = sen", answer.explanation)
        assertEquals(1, model.state.value.correctCount)
        assertEquals(1, model.state.value.gradedAnswered)
    }

    /**
     * The AI chat is asked "what was my mistake?" about the answer the learner
     * actually gave, so the check keeps it — as the learner saw it.
     */
    @Test
    fun `the learner's own answer is kept for the AI chat`() = runTest {
        val model = viewModel()
        advanceUntilIdle()
        model.acknowledge()

        val choice = model.state.value.currentCard as ChoiceCard
        model.answerChoice(choice, 1)
        assertEquals("好", (model.state.value.answer as AnswerState.Checked).chosen)
        model.advance()

        val builder = model.state.value.currentCard as SentenceBuilderCard
        model.answerBuilder(builder, listOf("好", "你"))
        assertEquals("好 你", (model.state.value.answer as AnswerState.Checked).chosen)
    }

    /**
     * The pairs card ends only when every pair is matched, and the Mini App's
     * `cardMatch` calls that right. A stray pick along the way used to fail the
     * whole grid and take a heart; the user saw «Noto'g'ri» under a solved card.
     */
    @Test
    fun `a matched pairs grid is right and costs no heart`() = runTest {
        val api = FakeLessonApi()
        val model = viewModel(api)
        advanceUntilIdle()
        model.acknowledge()
        model.advanceThroughCard()
        val builder = model.state.value.currentCard as SentenceBuilderCard
        model.answerBuilder(builder, builder.answerTokens)
        model.advance()

        val pairs = model.state.value.currentCard as MatchPairsCard
        model.answerMatchPairs(pairs)

        val answer = model.state.value.answer as AnswerState.Checked
        assertTrue(answer.isCorrect)
        assertEquals(LessonUiState.MAX_HEARTS, model.state.value.hearts)
        assertEquals(3, model.state.value.correctCount)
        assertEquals(3, model.state.value.gradedAnswered)

        model.advance()
        model.acknowledge()
        model.acknowledge()
        advanceUntilIdle()
        assertTrue(api.completions.single().mistakes.isEmpty())
    }

    @Test
    fun `a wrong answer is reported with only the selection, never the answer`() = runTest {
        val api = FakeLessonApi()
        val model = viewModel(api)
        advanceUntilIdle()

        model.acknowledge()
        val choice = model.state.value.currentCard as ChoiceCard
        model.answerChoice(choice, 1)
        assertFalse((model.state.value.answer as AnswerState.Checked).isCorrect)
        model.advance()

        val builder = model.state.value.currentCard as SentenceBuilderCard
        model.answerBuilder(builder, listOf("好", "你"))
        model.advance()

        val pairs = model.state.value.currentCard as MatchPairsCard
        model.answerMatchPairs(pairs)
        model.advance()
        model.acknowledge()
        model.acknowledge()
        advanceUntilIdle()

        val sent = api.completions.single()
        assertEquals(2, sent.mistakes.size)
        assertEquals(
            listOf(
                "lesson:hsk1:1:section:1:card:2",
                "lesson:hsk1:1:section:1:card:3",
            ),
            sent.mistakes.map { it.materialRef },
        )
        assertEquals(1, sent.mistakes[0].selectedIndex)
        assertEquals(listOf("好", "你"), sent.mistakes[1].selectedTokens)
    }

    @Test
    fun `answering twice on the same card is ignored`() = runTest {
        val model = viewModel()
        advanceUntilIdle()
        model.acknowledge()

        val card = model.state.value.currentCard as ChoiceCard
        model.answerChoice(card, 1)
        model.answerChoice(card, 0)

        assertFalse((model.state.value.answer as AnswerState.Checked).isCorrect)
        assertEquals(0, model.state.value.correctCount)
        assertEquals(1, model.state.value.gradedAnswered)
    }

    @Test
    fun `finishing reports the completion once with the stable event id`() = runTest {
        val api = FakeLessonApi()
        val model = viewModel(api)
        advanceUntilIdle()
        repeat(6) {
            val card = model.state.value.currentCard
            if (card is ChoiceCard) model.answerChoice(card, card.correctIndex)
            model.advance()
        }
        advanceUntilIdle()

        assertEquals(1, api.completions.size)
        assertEquals(
            "android:0d1f2e3a4b5c6d7e8f90a1b2c3d4e5f6",
            api.completions.single().eventId,
        )
        val outcome = model.state.value.outcome as LessonOutcome.Completed
        assertFalse(outcome.duplicate)
        assertNull(outcome.learningResult)
    }

    @Test
    fun `fresh completion pairs verified review with the opened topic and skips replays`() = runTest {
        val allowCompletion = CompletableDeferred<Unit>()
        val api = object : FakeLessonApi() {
            override suspend fun complete(
                authorization: String,
                body: CourseCompleteRequest,
            ): Response<CourseCompleteResponse> {
                allowCompletion.await()
                return super.complete(authorization, body)
            }
        }.apply {
            completeLearningResult = Json.parseToJsonElement(
                """{"review":{"prompt":"Salom!","correction":"你好！"}}"""
            )
        }
        val model = viewModel(api)
        advanceUntilIdle()
        repeat(6) { model.advanceThroughCard() }
        runCurrent()
        assertTrue(model.state.value.isSubmitting)
        assertEquals(LessonOutcome.InProgress, model.state.value.outcome)

        allowCompletion.complete(Unit)
        advanceUntilIdle()

        val completed = model.state.value.outcome as LessonOutcome.Completed
        assertEquals(
            LessonLearningResult("1-dars", "1-qism", CourseLearningReviewDto("Salom!", "你好！")),
            completed.learningResult,
        )

        api.completeDuplicate = true
        model.beginAttempt("duplicate-attempt")
        advanceUntilIdle()
        repeat(6) { model.advanceThroughCard() }
        advanceUntilIdle()

        val duplicate = model.state.value.outcome as LessonOutcome.Completed
        assertTrue(duplicate.duplicate)
        assertNull(duplicate.learningResult)
    }

    @Test
    fun `an unconfirmed save does not show a learning result and can retry`() = runTest {
        val api = FakeLessonApi().apply {
            completeOk = false
            completeLearningResult = Json.parseToJsonElement("""{"review":null}""")
        }
        val model = viewModel(api)
        advanceUntilIdle()
        repeat(6) { model.advanceThroughCard() }
        advanceUntilIdle()

        assertTrue(model.state.value.outcome is LessonOutcome.Failed)

        api.completeOk = true
        model.retryCompletion()
        advanceUntilIdle()

        val completed = model.state.value.outcome as LessonOutcome.Completed
        assertEquals(LessonLearningResult("1-dars", "1-qism", review = null), completed.learningResult)
        assertEquals(2, api.completions.size)
        assertEquals(1, api.completions.map { it.eventId }.distinct().size)
    }

    @Test
    fun `a failed completion can be retried with the same event id`() = runTest {
        val failing = object : FakeLessonApi() {
            var shouldFail = true
            override suspend fun complete(
                authorization: String,
                body: CourseCompleteRequest,
            ): Response<CourseCompleteResponse> {
                if (shouldFail) {
                    shouldFail = false
                    completions += body
                    throw java.io.IOException("offline")
                }
                return super.complete(authorization, body)
            }
        }
        val model = viewModel(failing)
        advanceUntilIdle()
        repeat(6) { model.advanceThroughCard() }
        advanceUntilIdle()

        assertTrue(model.state.value.outcome is LessonOutcome.Failed)

        model.retryCompletion()
        advanceUntilIdle()

        assertTrue(model.state.value.outcome is LessonOutcome.Completed)
        assertEquals(1, failing.completions.map { it.eventId }.distinct().size)
    }

    @Test
    fun `reopening the same lesson starts a clean attempt with a new event id`() = runTest {
        val api = FakeLessonApi()
        var sequence = 0
        val model = viewModel(api) {
            sequence++
            "android:" + sequence.toString().padStart(32, '0')
        }
        advanceUntilIdle()
        repeat(6) { model.advanceThroughCard() }
        advanceUntilIdle()
        assertTrue(model.state.value.outcome is LessonOutcome.Completed)

        model.beginAttempt("attempt-2")
        advanceUntilIdle()

        assertEquals(LessonOutcome.InProgress, model.state.value.outcome)
        assertEquals(0, model.state.value.cardIndex)
        assertEquals(0, model.state.value.correctCount)
        repeat(6) { model.advanceThroughCard() }
        advanceUntilIdle()

        assertEquals(2, api.completions.size)
        assertEquals(2, api.completions.map { it.eventId }.distinct().size)
    }

    @Test
    fun `completion sends at most fifty mistakes`() = runTest {
        val api = ManyChoicesLessonApi(count = 60)
        val model = viewModel(api)
        advanceUntilIdle()

        repeat(60) {
            val choice = model.state.value.currentCard as ChoiceCard
            model.answerChoice(choice, 1 - choice.correctIndex)
            model.advance()
        }
        advanceUntilIdle()

        assertEquals(LessonViewModel.MAX_MISTAKES_PER_COMPLETION, api.completions.single().mistakes.size)
    }

    @Test
    fun `audio uses bearer endpoint and is handed to the player`() = runTest {
        val api = FakeLessonApi()
        val player = FakeLessonAudioPlayer()
        val model = viewModel(api, audioPlayer = player)
        advanceUntilIdle()

        model.playAudio("你好")
        advanceUntilIdle()

        assertEquals("Bearer access-1", api.lastTtsAuthorization)
        assertEquals("你好", api.lastTtsText)
        assertEquals("audio:你好", player.clips.single().decodeToString())
        assertFalse(model.state.value.isAudioLoading)
    }

    @Test
    fun `ending an attempt before TTS returns never plays stale audio`() = runTest {
        val requestStarted = CompletableDeferred<Unit>()
        val response = CompletableDeferred<Response<ResponseBody>>()
        val api = object : FakeLessonApi() {
            override suspend fun stroke(
                authorization: String,
                char: String,
            ): Response<StrokeDataDto> = throw NotImplementedError()

            override suspend fun tts(
                authorization: String,
                text: String,
                rate: String,
            ): Response<ResponseBody> {
                requestStarted.complete(Unit)
                return response.await()
            }
        }
        val player = FakeLessonAudioPlayer()
        val model = viewModel(api, audioPlayer = player)
        advanceUntilIdle()

        model.playAudio("你好")
        runCurrent()
        assertTrue(requestStarted.isCompleted)

        model.endAttempt("attempt-1")
        response.complete(Response.success("stale-audio".toResponseBody()))
        advanceUntilIdle()

        assertTrue(player.clips.isEmpty())
        assertFalse(model.state.value.isAudioLoading)
        assertTrue(player.releaseCalls >= 2)
    }

    @Test
    fun `a half preview stops midway and never reports a completion`() = runTest {
        val api = FakeLessonApi(previewHalf = true, previewCardLimit = 3)
        val model = viewModel(api)
        advanceUntilIdle()

        repeat(3) { model.advanceThroughCard() }
        advanceUntilIdle()

        assertEquals(LessonOutcome.PreviewExhausted, model.state.value.outcome)
        assertTrue(api.completions.isEmpty())
    }

    @Test
    fun `a load failure surfaces the mapped error`() = runTest {
        val broken = object : FakeLessonApi() {
            override suspend fun lesson(
                authorization: String,
                lessonOrder: Int,
                accessRef: String,
            ): Response<CourseLessonResponse> = throw java.io.IOException("offline")
        }
        val model = viewModel(broken)
        advanceUntilIdle()

        assertEquals(ApiError.Offline, model.state.value.error)
        assertEquals(0, model.state.value.totalCards)
    }

    private fun LessonViewModel.advanceThroughCard() {
        val card = state.value.currentCard
        if (card is ChoiceCard) answerChoice(card, card.correctIndex)
        advance()
    }
}
