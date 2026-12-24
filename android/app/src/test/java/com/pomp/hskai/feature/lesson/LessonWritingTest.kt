package com.pomp.hskai.feature.lesson

import androidx.compose.ui.geometry.Offset
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.CourseLessonResponse
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.domain.model.WritingTask
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

/** Two strokes across and one down. */
private const val STROKES = """"strokes":["M 200 600 L 800 600 Z","M 100 100 L 900 100 Z","M 500 700 L 500 0 Z"],
    "medians":[[[200,600],[500,600],[800,600]],[[100,100],[500,100],[900,100]],[[500,700],[500,350],[500,0]]]"""
private const val CHOICE =
    """{"type":"hanzi_choice","prompt":"?","title":"?","options":["你","好"],"correct_index":0,"explanation":"?"}"""

private fun drawnLesson(mode: String = "trace", cardNo: Int = 1, given: Int = 0, strokes: String = STROKES, checks: Boolean = true) = Json.parseToJsonElement(
    """
    {"source_lesson":1,"part_no":1,"part_count":1,"checkpoint":false,"title":"1","subtitle":"1",
     "sections":[
      {"section_no":1,"section_purpose":"practice","cards":[$CHOICE,$CHOICE,$CHOICE,$CHOICE,$CHOICE]}
      ${if (checks) """,{"section_no":2,"section_purpose":"learning_exit_check","cards":[$CHOICE]}""" else ""}
     ],
     "lesson_plan":{"version":1,"daily_minutes":10,"omit":[],"writing":{"version":1,"cards":[
       {"mode":"$mode","section_no":1,"card_no":$cardNo,"char":"土","zh":"土地","pinyin":"tǔdì",
        "meaning":{"uz":"yer; tuproq","ru":"земля","tj":"замин"},"given":$given,$strokes}]}}}
    """
).jsonObject

private class WritingLessonApi(private val cardNo: Int, private val checks: Boolean) : FakeLessonApi(previewCardLimit = 6) {
    override suspend fun lesson(authorization: String, lessonOrder: Int, accessRef: String): Response<CourseLessonResponse> =
        Response.success(checkNotNull(super.lesson(authorization, lessonOrder, accessRef).body())
            .copy(totalCards = if (checks) 6 else 5, previewCardLimit = 5, lesson = drawnLesson(cardNo = cardNo, checks = checks)))
}

@OptIn(ExperimentalCoroutinesApi::class)
class LessonWritingTest {

    private val dispatcher = StandardTestDispatcher()

    @Before
    fun setUp() = Dispatchers.setMain(dispatcher)

    @After
    fun tearDown() = Dispatchers.resetMain()

    private fun model(cardNo: Int = 1, shell: Boolean = true, checks: Boolean = true) = LessonViewModel(
        repository = CourseRepository(
            api = WritingLessonApi(cardNo, checks),
            accessToken = { ApiResult.Success("access-1") },
            dao = NoopDao(),
            json = Json { ignoreUnknownKeys = true },
            ioDispatcher = dispatcher,
        ),
        audioPlayer = FakeLessonAudioPlayer(),
        level = "hsk1",
        lessonOrder = 1,
        language = AppLanguage.UZBEK,
    ).also { it.beginAttempt("attempt-1", RhythmStart(half = false).takeIf { shell }) }

    private val task = WritingTask(
        recall = false, char = "土", hanzi = "土地", pinyin = "tǔdì", meaning = "yer", given = 0,
        outlines = listOf("M 0 0", "M 0 0", "M 0 0"),
        medians = listOf(
            listOf(200f to 600f, 500f to 600f, 800f to 600f),
            listOf(100f to 100f, 500f to 100f, 900f to 100f),
            listOf(500f to 700f, 500f to 350f, 500f to 0f),
        ),
    )
    private fun stroke(index: Int) = task.medians[index].map { Offset(it.first, it.second) }
    private val wrong = listOf(Offset(900f, -80f), Offset(940f, 60f))

    // ----------------------------------------------------------- the counting

    @Test
    fun `strokes in order finish the card`() {
        var state = LessonWritingState(task)
        repeat(3) { index -> state = state.judge(stroke(index)) }
        assertTrue(state.done && state.drawn && !state.acceptsStrokes)
        assertEquals(0, state.shown)
        assertSame(state, state.judge(stroke(0)))
    }

    @Test
    fun `the third wrong try is drawn by the card and the finger waits`() {
        var state = LessonWritingState(task).judge(stroke(0).reversed())
        assertTrue(state.backwards)
        state = state.judge(wrong)
        assertFalse(state.backwards || state.telling)
        state = state.judge(wrong)
        assertTrue(state.telling)
        assertSame(state, state.judge(stroke(0)))
        state = state.told()
        assertEquals(listOf(1, 0, 1, 3), listOf(state.index, state.misses, state.shown, state.refused))
        assertFalse(state.telling || state.drawn)
    }

    @Test
    fun `a touch without a line is not a try`() {
        val state = LessonWritingState(task)
        assertSame(state, state.judge(listOf(Offset(500f, 500f))))
        assertSame(state, state.judge(listOf(Offset(500f, 500f), Offset(510f, 505f))))
    }

    @Test
    fun `missing strokes start after the given ones`() {
        val state = LessonWritingState(task.copy(recall = true, given = 1))
        assertEquals(1, state.index)
        assertTrue(state.judge(stroke(1)).judge(stroke(2)).done)
    }

    @Test
    fun `the heading takes the first short sense`() {
        assertEquals("yer", LessonWritingState.shortMeaning("yer; tuproq"))
        assertEquals("yer", LessonWritingState.shortMeaning("yer (qattiq)"))
        assertEquals("", LessonWritingState.shortMeaning("juda ham uzun bir ma'no shu yerda"))
        assertEquals("", LessonWritingState.shortMeaning(""))
    }

    @Test
    fun `a skipped drawing comes back before the checks and never at once`() {
        assertEquals(4, writingReturn(index = 0, cards = 12, checksAt = 12))
        assertEquals(3, writingReturn(index = 1, cards = 12, checksAt = 3))
        assertEquals(5, writingReturn(index = 3, cards = 6, checksAt = 6))
        assertNull(writingReturn(index = 4, cards = 12, checksAt = 5))
        assertNull(writingReturn(index = 5, cards = 6, checksAt = 6))
    }

    // ------------------------------------------------------------- the lesson

    @Test
    fun `a drawing takes the place of its card and moves no score`() = runTest(dispatcher) {
        val model = model()
        advanceUntilIdle()
        val opened = model.state.value
        assertEquals("土", opened.writing?.task?.char)
        assertEquals("yer; tuproq", opened.writing?.task?.meaning)
        model.advance()
        assertEquals("the ordinary Continue does not pass it", 0, model.state.value.cardIndex)
        repeat(3) { model.drawStroke(stroke(it)) }
        assertTrue(model.state.value.writing?.done == true)
        model.continueWriting()
        advanceUntilIdle()
        val after = model.state.value
        assertEquals(1, after.cardIndex)
        assertNull(after.writing)
        assertEquals(listOf(0, 0, 0, LessonUiState.MAX_HEARTS), listOf(after.correctCount, after.gradedAnswered, after.answerStreak, after.hearts))
        assertEquals(6, after.totalCards)
    }

    @Test
    fun `the card draws a missed stroke by itself`() = runTest(dispatcher) {
        val model = model()
        advanceUntilIdle()
        repeat(3) { model.drawStroke(wrong) }
        assertTrue(model.state.value.writing?.telling == true)
        advanceTimeBy(LessonWritingState.REVEAL_MILLIS + 1)
        runCurrent()
        assertEquals(1, model.state.value.writing?.index)
        assertFalse(model.state.value.writing?.telling == true)
    }

    @Test
    fun `a skipped drawing returns once in front of a later card`() = runTest(dispatcher) {
        val model = model()
        advanceUntilIdle()
        model.skipWriting()
        advanceUntilIdle()
        val seen = mutableListOf<Int>()
        while (model.state.value.writing == null) {
            seen += model.state.value.cardIndex
            model.advance()
            advanceUntilIdle()
        }
        assertEquals(listOf(1, 2, 3), seen)
        assertEquals(4, model.state.value.cardIndex)
        assertTrue(model.state.value.writing?.again == true)
        model.skipWriting()
        advanceUntilIdle()
        assertNull(model.state.value.writing)
        assertEquals("the waiting card is next", 4, model.state.value.cardIndex)
        model.advance()
        advanceUntilIdle()
        assertEquals(5, model.state.value.cardIndex)
        assertNull(model.state.value.writing)
    }

    @Test
    fun `a drawing can be the last card of the lesson`() = runTest(dispatcher) {
        val model = model(cardNo = 5, checks = false)
        advanceUntilIdle()
        while (model.state.value.writing == null) {
            model.advance()
            advanceUntilIdle()
        }
        assertEquals(4, model.state.value.cardIndex)
        model.skipWriting()
        advanceUntilIdle()
        assertTrue("nothing is left to come back before", model.state.value.outcome is LessonOutcome.Completed)
    }

    @Test
    fun `without the shared look the ordinary card stays`() = runTest(dispatcher) {
        val model = model(shell = false)
        advanceUntilIdle()
        assertNull(model.state.value.writing)
        assertNotNull(model.state.value.currentCard)
    }
}
