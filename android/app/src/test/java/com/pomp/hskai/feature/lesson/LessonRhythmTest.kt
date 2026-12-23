package com.pomp.hskai.feature.lesson

import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.CourseCompleteRequest
import com.pomp.hskai.data.api.CourseLessonResponse
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseRunReportDto
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.CourseLesson
import com.pomp.hskai.domain.model.CourseMap
import com.pomp.hskai.domain.model.LessonAccess
import com.pomp.hskai.domain.model.LessonStatus
import java.time.LocalDate
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

private const val HAN = """{"type":"hanzi_choice","prompt":"?","title":"?","options":["你","好"],"correct_index":0,"explanation":"?"}"""
private const val HEAR = """{"type":"listening_choice","prompt":"?","title":"?","options":["你","好"],"correct_index":0,"audio_text":"你","pinyin":"nǐ","explanation":"?"}"""

private class DeckApi(private val cards: List<String>, preview: Boolean = false) : FakeLessonApi(preview, cards.size) {
    override suspend fun lesson(authorization: String, lessonOrder: Int, accessRef: String): Response<CourseLessonResponse> {
        val payload = Json.parseToJsonElement(
            """{"source_lesson":1,"part_no":1,"part_count":1,"checkpoint":false,"title":"1","subtitle":"1",
            "sections":[{"section_no":1,"section_purpose":"practice","cards":[${cards.joinToString(",")}]}]}""",
        ).jsonObject
        val base = checkNotNull(super.lesson(authorization, lessonOrder, accessRef).body())
        return Response.success(base.copy(totalCards = cards.size, lesson = payload))
    }
}

/** The same rules as `hsk-lesson-rhythm.js`; tests/test_lesson_rhythm_contract.py compares the two. */
@OptIn(ExperimentalCoroutinesApi::class)
class LessonRhythmTest {
    private val dispatcher = StandardTestDispatcher()
    private val today: LocalDate = LocalDate.of(2026, 12, 22)

    @Before
    fun setUp() = Dispatchers.setMain(dispatcher)

    @After
    fun tearDown() = Dispatchers.resetMain()

    private fun LessonRhythm.right(times: Int): List<LessonRhythm> = generateSequence(answer(true)) { it.answer(true) }.take(times).toList()

    @Test
    fun `every fifth answer gets a beat and the bar warms`() {
        val run = LessonRhythm().right(25)
        assertEquals(listOf(5, 10, 15, 20, 25), run.filter { it.cue!!.beat > 0 }.map { it.run })
        assertEquals(listOf(0, 0, 1, 1, 2, 2, 2, 2, 2, 3), run.take(10).map { it.heat })
        assertEquals(0, run.last().answer(false).heat)
    }

    @Test
    fun `a long run that breaks is named once and quietly`() {
        assertEquals(0, LessonRhythm(run = 4).answer(false).cue!!.lost)
        val broken = LessonRhythm(run = 7).answer(false)
        assertEquals(RhythmCue(lost = 7), broken.cue)
        assertEquals(RhythmCue(), broken.answer(false).cue)
    }

    @Test
    fun `a new learner's first mistake is calm once and says only that`() {
        val first = LessonRhythm(run = 7, calm = true).answer(false)
        assertEquals(RhythmCue(calm = true), first.cue)
        assertEquals(RhythmCue(), first.answer(false).cue)
    }

    @Test
    fun `a record needs a long best and comes once a lesson`() {
        val run = LessonRhythm(run = 11, best = 12).right(5)
        assertEquals(listOf(13), run.filter { it.cue!!.record }.map { it.cue!!.beat })
        assertEquals(listOf(13, 15), run.filter { it.cue!!.beat > 0 }.map { it.run })
        assertTrue(LessonRhythm(best = 9).right(12).none { it.cue!!.record })
    }

    @Test
    fun `the time left comes from the learner's own cards`() {
        assertEquals(2, LessonRhythm().minutes(6))
        assertEquals(1, LessonRhythm().minutes(0))
        assertEquals(6, LessonRhythm().spent(60f).spent(5f).spent(4000f).minutes(6))
        assertEquals(1, LessonRhythm().spent(0f).minutes(6))
    }

    @Test
    fun `the correct tone climbs five steps and stays there`() {
        val steps = listOf(HskMoment.RIGHT1, HskMoment.RIGHT2, HskMoment.RIGHT3, HskMoment.RIGHT4)
        assertEquals(steps, (1..4).map { LessonRhythm(run = it).sound(true) })
        assertEquals(HskMoment.RIGHT5, LessonRhythm(run = 6).sound(true))
        assertEquals(HskMoment.RIGHT5, LessonRhythm(run = 41).sound(true))
    }

    @Test
    fun `a fifth, a tenth, a record and a mistake have their own sound`() {
        assertEquals(HskMoment.RUN5, LessonRhythm(run = 5).sound(true))
        assertEquals(HskMoment.RUN5, LessonRhythm(run = 15).sound(true))
        assertEquals(HskMoment.RUN10, LessonRhythm(run = 20).sound(true))
        assertEquals(HskMoment.RECORD, LessonRhythm(run = 11, best = 11).answer(true).sound(true))
        assertEquals(HskMoment.RIGHT5, LessonRhythm(run = 11, best = 11).answer(true).answer(true).sound(true))
        assertEquals(HskMoment.NO, LessonRhythm(run = 7).answer(false).sound(false))
    }

    private fun map(extra: String, progress: String = "") = CourseMapper.toDomain(
        Json { ignoreUnknownKeys = true }.decodeFromString<CourseMapDto>(
            """{"ok":true,"level":"hsk1",$extra"progress":{"completed":9,"local_date":"2026-12-22","last_activity_date":"2026-12-22"$progress}}""",
        ),
    )

    private fun part(status: LessonStatus = LessonStatus.CURRENT) =
        CourseLesson(1, 1, 1, 3, false, status, LessonAccess.Open, "", "", "")

    private fun start(map: CourseMap, status: LessonStatus = LessonStatus.CURRENT, day: LocalDate = today) = RhythmStart.of(map, part(status), day, half = true)

    @Test
    fun `the run goes on only today and only in a lesson that counts`() {
        val live = map(""""card_shell":2,"run":{"n":8,"best":12},""")
        assertEquals(RhythmStart(run = 8, best = 12, saved = true), start(live))
        assertEquals(RhythmStart(run = 0, best = 12, saved = true), start(live, day = today.plusDays(1)))
        assertEquals(RhythmStart(), start(live, status = LessonStatus.DONE))
        // An older server sends no run: nothing is carried and nothing reported.
        assertEquals(RhythmStart(), start(map(""""card_shell":2,""")))
        assertNull(start(map(""""run":{"n":8,"best":12},""")))
        assertNull(RhythmStart.of(null, part(), today, half = true))
    }

    @Test
    fun `the calm line is for the first three lessons and after eight idle days`() {
        fun calm(completed: Int, last: String) = start(
            map(""""card_shell":2,"run":{"n":0,"best":0},""", ""","completed":$completed,"last_activity_date":"$last""""),
        )!!.calm
        assertTrue(calm(2, "2026-12-22"))
        assertFalse(calm(3, "2026-12-22"))
        assertFalse(calm(40, "2026-12-14"))
        assertTrue(calm(40, "2026-12-13"))
        assertFalse(calm(40, "not a day"))
    }

    private fun model(api: FakeLessonApi, start: RhythmStart?) = LessonViewModel(
        repository = CourseRepository(
            api = api,
            accessToken = { ApiResult.Success("access-1") },
            dao = NoopDao(),
            json = Json { ignoreUnknownKeys = true },
            ioDispatcher = dispatcher,
        ),
        audioPlayer = FakeLessonAudioPlayer(),
        level = "hsk1",
        lessonOrder = 1,
        language = AppLanguage.UZBEK,
        eventIdFactory = { "android:0d1f2e3a4b5c6d7e8f90a1b2c3d4e5f6" },
    ).also { it.beginAttempt("attempt-1", start) }

    private fun LessonViewModel.answer(correct: Boolean = true) {
        val card = state.value.currentCard as ChoiceCard
        answerChoice(card, if (correct) card.correctIndex else 1 - card.correctIndex)
    }

    @Test
    fun `the middle card comes once, before the second half, and the lesson reports its run`() = runTest(dispatcher) {
        val api = DeckApi(List(10) { HAN })
        val model = model(api, RhythmStart(run = 2, best = 11, saved = true))
        advanceUntilIdle()
        assertEquals(2, model.state.value.answerStreak)
        repeat(5) { model.answer(); model.advance() }
        assertTrue(model.state.value.halfCard)
        assertEquals(4, model.state.value.cardIndex)
        // Nothing moves behind it.
        model.advance()
        assertEquals(4, model.state.value.cardIndex)
        model.continueHalf()
        assertEquals(5, model.state.value.cardIndex)
        assertFalse(model.state.value.halfCard)
        assertNull(model.state.value.rhythm!!.cue)
        model.answer(); model.advance()
        model.answer(correct = false)
        assertEquals(RhythmCue(lost = 8), model.state.value.rhythm!!.cue)
        repeat(3) { model.advance(); model.answer() }
        model.advance()
        advanceUntilIdle()
        assertEquals(CourseRunReportDto(graded = 10, max = 8, end = 3), api.completions.single().run)
    }

    @Test
    fun `switched off, short or half shown, the lesson has no middle card`() = runTest(dispatcher) {
        for ((cards, start) in listOf(7 to RhythmStart(), 10 to RhythmStart(half = false))) {
            val model = model(DeckApi(List(cards) { HAN }), start)
            advanceUntilIdle()
            repeat(cards - 1) { model.answer(); model.advance(); assertFalse(model.state.value.halfCard) }
        }
        val model = model(DeckApi(List(10) { HAN }), RhythmStart())
        advanceUntilIdle()
        model.setHalfCard(false)
        repeat(6) { model.answer(); model.advance(); assertFalse(model.state.value.halfCard) }
        // A free preview cannot be finished: no middle card, no carried run, no report.
        val preview = model(DeckApi(List(10) { HAN }, preview = true), RhythmStart(run = 5, best = 12, saved = true))
        advanceUntilIdle()
        assertEquals(LessonRhythm(), preview.state.value.rhythm)
    }

    @Test
    fun `listening is put off for this lesson without a mistake`() = runTest(dispatcher) {
        val api = DeckApi(listOf(HAN, HEAR, HEAR, HAN, HEAR))
        val model = model(api, RhythmStart(saved = true))
        advanceUntilIdle()
        model.skipListening()
        assertEquals("only a listening card has the way out", 0, model.state.value.cardIndex)
        model.answer(); model.advance()
        model.skipListening()
        assertEquals(3, model.state.value.cardIndex)
        assertEquals(1, model.state.value.gradedAnswered)
        assertEquals(1, model.state.value.answerStreak)
        model.answer(); model.advance()
        advanceUntilIdle()
        assertTrue(model.state.value.outcome is LessonOutcome.Completed)
        assertEquals(CourseRunReportDto(graded = 2, max = 2, end = 2), api.completions.single().run)
        assertTrue(api.completions.single().mistakes.isEmpty())
    }

    @Test
    fun `the last cards can all be listening ones after the middle card`() = runTest(dispatcher) {
        val api = DeckApi(List(5) { HAN } + List(5) { HEAR })
        val model = model(api, RhythmStart(saved = true))
        advanceUntilIdle()
        repeat(5) { model.answer(); model.advance() }
        assertTrue(model.state.value.halfCard)
        model.continueHalf()
        model.skipListening()
        advanceUntilIdle()
        assertFalse(model.state.value.halfCard)
        assertTrue(model.state.value.outcome is LessonOutcome.Completed)
        assertEquals(CourseRunReportDto(graded = 5, max = 5, end = 5), api.completions.single().run)
    }

    @Test
    fun `without the shell nothing is counted, shown or sent`() = runTest(dispatcher) {
        val api = DeckApi(List(10) { HAN })
        val model = model(api, null)
        advanceUntilIdle()
        repeat(10) {
            model.answer()
            assertNull(model.state.value.rhythm)
            model.advance()
            assertFalse(model.state.value.halfCard)
        }
        advanceUntilIdle()
        assertNull(api.completions.single().run)
        // An older server refuses unknown fields, so the key itself is absent.
        val json = Json { explicitNulls = false }
        assertFalse("\"run\"" in json.encodeToString(api.completions.single()))
        assertNotNull(json.encodeToString(CourseCompleteRequest(1, "e", "hsk1", run = CourseRunReportDto(3, 2, 1))).takeIf { "\"run\":{\"graded\":3,\"max\":2,\"end\":1}" in it })
    }
}
