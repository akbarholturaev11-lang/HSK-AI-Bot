package com.pomp.hskai.feature.lesson

import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.CourseLessonResponse
import com.pomp.hskai.data.repository.CourseRepository
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

private const val CHOICE =
    """{"type":"hanzi_choice","prompt":"?","title":"?","options":["你","好"],"correct_index":0,"explanation":"?"}"""
private const val LISTENING =
    """{"type":"listening_choice","prompt":"?","title":"?","audio_text":"没关系！","options":["好","没关系！"],"correct_index":1,"explanation":"Hech gap emas"}"""

/** Three practice cards: a word to type, a listening card with blocks, an ordinary one. */
private class StandInLessonApi : FakeLessonApi(previewCardLimit = 3) {
    override suspend fun lesson(authorization: String, lessonOrder: Int, accessRef: String): Response<CourseLessonResponse> =
        Response.success(checkNotNull(super.lesson(authorization, lessonOrder, accessRef).body()).copy(
            totalCards = 3, previewCardLimit = 3,
            lesson = Json.parseToJsonElement(
                """
                {"source_lesson":1,"part_no":1,"part_count":1,"checkpoint":false,"title":"1","subtitle":"1",
                 "sections":[{"section_no":1,"section_purpose":"practice","cards":[$CHOICE,$LISTENING,$CHOICE]}],
                 "lesson_plan":{"version":1,"daily_minutes":10,"omit":[],"writing":{"version":1,"cards":[
                   {"mode":"type","section_no":1,"card_no":1,"zh":"高兴","pinyin":"gāoxìng"},
                   {"mode":"blocks","section_no":1,"card_no":2,"zh":"没关系！","pinyin":"Méi guānxi!","answer":["没","关","系"],
                    "blocks":[{"zh":"系","pinyin":"xi"},{"zh":"没","pinyin":"méi"},{"zh":"不","pinyin":"bù"},{"zh":"关","pinyin":"guān"}]}]}}}
                """
            ).jsonObject,
        ))
}

/** ALR-42: a typed word is never graded, blocks are graded as their listening card. */
@OptIn(ExperimentalCoroutinesApi::class)
class LessonStandInTest {

    private val dispatcher = StandardTestDispatcher()
    private val api = StandInLessonApi()
    private val audio = FakeLessonAudioPlayer()

    @Before
    fun setUp() = Dispatchers.setMain(dispatcher)

    @After
    fun tearDown() = Dispatchers.resetMain()

    private fun model(start: RhythmStart? = RhythmStart(half = false)) = LessonViewModel(
        repository = CourseRepository(
            api = api,
            accessToken = { ApiResult.Success("access-1") },
            dao = NoopDao(),
            json = Json { ignoreUnknownKeys = true },
            ioDispatcher = dispatcher,
        ),
        audioPlayer = audio,
        level = "hsk1",
        lessonOrder = 1,
        language = AppLanguage.UZBEK,
    ).also { it.beginAttempt("attempt-1", start) }

    private fun LessonViewModel.numbers() = state.value.run { listOf(cardIndex, correctCount, gradedAnswered, answerStreak, hearts) }

    @Test
    fun `a typed word is compared without its marks and letters are no try`() {
        listOf("高兴", " 高 兴。", "高兴！").forEach { assertEquals(it, TypedWord.RIGHT, TypedWord.of(it, "高兴")) }
        listOf("兴高", "高", "高兴了", "高x").forEach { assertEquals(it, TypedWord.WRONG, TypedWord.of(it, "高兴")) }
        listOf("gaoxing", "gāo", "").forEach { assertEquals(it, TypedWord.LATIN, TypedWord.of(it, "高兴")) }
    }

    @Test
    fun `a typed word takes the place of its card and moves no score`() = runTest(dispatcher) {
        val model = model()
        advanceUntilIdle()
        assertEquals("高兴", model.state.value.typing?.hanzi)
        model.advance()
        assertEquals("the ordinary Continue does not pass it", 0, model.state.value.cardIndex)
        model.continueTyping()
        advanceUntilIdle()
        assertEquals(listOf(1, 0, 0, 0, LessonUiState.MAX_HEARTS), model.numbers())
        assertNull(model.state.value.typing)
        assertNotNull(model.state.value.blocks)
    }

    @Test
    fun `without a pinyin keyboard the ordinary card comes back`() = runTest(dispatcher) {
        val model = model()
        advanceUntilIdle()
        model.skipTyping()
        assertNull(model.state.value.typing)
        assertEquals(0, model.state.value.cardIndex)
        model.advance()
        advanceUntilIdle()
        assertEquals(1, model.state.value.cardIndex)

        val told = model(RhythmStart(half = false, noPinyinKeyboard = true))
        advanceUntilIdle()
        assertNull("a phone that has said so is not asked", told.state.value.typing)
        assertNotNull(told.state.value.currentCard)
    }

    @Test
    fun `blocks are graded and a wrong line is the listening card's mistake`() = runTest(dispatcher) {
        val model = model()
        advanceUntilIdle()
        model.continueTyping()
        advanceUntilIdle()
        model.answerBlocks(listOf("没", "系", "关"))
        assertEquals(listOf(1, 0, 1, 0, LessonUiState.MAX_HEARTS - 1), model.numbers())
        assertEquals("Hech gap emas", (model.state.value.answer as AnswerState.Checked).explanation)
        model.answerBlocks(listOf("没", "关", "系"))
        assertEquals("answered once", 1, model.state.value.gradedAnswered)
        repeat(2) { model.advance(); advanceUntilIdle() }
        assertTrue(model.state.value.outcome is LessonOutcome.Completed)
        val mistake = api.completions.single().mistakes.single()
        assertEquals("lesson:hsk1:1:section:1:card:2", mistake.materialRef)
        assertEquals(listOf("没", "系", "关"), mistake.selectedTokens)
        assertNull(mistake.selectedIndex)
    }

    @Test
    fun `the right line counts and the next card has no blocks`() = runTest(dispatcher) {
        val model = model()
        advanceUntilIdle()
        model.continueTyping()
        advanceUntilIdle()
        model.answerBlocks(listOf("没", "关", "系"))
        assertEquals(listOf(1, 1, 1, 1, LessonUiState.MAX_HEARTS), model.numbers())
        model.advance()
        advanceUntilIdle()
        assertNull(model.state.value.blocks)
        assertEquals(2, model.state.value.cardIndex)
    }

    @Test
    fun `not listening now passes the blocks too`() = runTest(dispatcher) {
        val model = model()
        advanceUntilIdle()
        model.continueTyping()
        advanceUntilIdle()
        model.skipListening()
        advanceUntilIdle()
        assertEquals(listOf(2, 0, 0, 0, LessonUiState.MAX_HEARTS), model.numbers())
        assertNull(model.state.value.blocks)
    }

    @Test
    fun `the slow button plays the same recording slower`() = runTest(dispatcher) {
        val model = model()
        advanceUntilIdle()
        model.playAudio("没关系！")
        advanceUntilIdle()
        model.playAudio("没关系！", slow = true)
        advanceUntilIdle()
        assertEquals(listOf(1f, 0.75f), audio.speeds)
    }

    @Test
    fun `without the shared look the ordinary cards stay`() = runTest(dispatcher) {
        val model = model(start = null)
        advanceUntilIdle()
        assertNull(model.state.value.typing)
        model.advance()
        advanceUntilIdle()
        assertNull(model.state.value.blocks)
        assertEquals(1, model.state.value.cardIndex)
    }
}
