package com.pomp.hskai.feature.streak

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidStreakMonthApi
import com.pomp.hskai.data.api.AndroidStudyPreferencesApi
import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.MomentGoalDto
import com.pomp.hskai.data.api.StreakBoostDto
import com.pomp.hskai.data.api.StreakCoveredDto
import com.pomp.hskai.data.api.StreakEarnbackDto
import com.pomp.hskai.data.api.StreakJourneyDto
import com.pomp.hskai.data.api.StreakMonthDto
import com.pomp.hskai.data.api.StreakMonthResponseDto
import com.pomp.hskai.data.api.StudyPreferencesRequestDto
import com.pomp.hskai.data.api.StudyPreferencesResponseDto
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.data.repository.StreakMonthRepository
import com.pomp.hskai.data.repository.StudyPreferencesRepository
import com.pomp.hskai.feature.moments.MomentLedger
import com.pomp.hskai.feature.moments.StreakMoment
import com.pomp.hskai.feature.moments.StreakMomentEnvironment
import com.pomp.hskai.feature.moments.StreakMoments
import com.pomp.hskai.feature.moments.flameFlight
import com.pomp.hskai.feature.moments.journeyForms
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response
import java.time.LocalDate
import java.time.YearMonth

/** ALR-33 to ALR-35 on Android: the decisions of `course-streak.js`, from the server's own payload. */
class StreakJourneyTest {
    private val json = Json { ignoreUnknownKeys = true }

    @Before
    fun setUp() = MomentLedger.clearForTest()

    @After
    fun tearDown() = MomentLedger.clearForTest()

    private fun lost(done: Int, left: Int = 2) = StreakEarnbackDto(lost = 12, done = done, need = 3, until = "2026-12-26", daysLeft = left)

    private fun journey(earnback: StreakEarnbackDto? = null, counted: Boolean = false, boost: StreakBoostDto? = null) =
        StreakJourneyDto(version = 1, earnback = earnback, goal = MomentGoalDto(75, listOf(75, 100, 150)), boost = boost, counted = counted)

    private fun award(streak: Int, journey: StreakJourneyDto?, moment: CourseMomentDto? = null, updated: Boolean = true, previous: Int = 0) =
        CourseGamificationDto(
            streak = streak, previousStreak = previous, streakUpdated = updated, localDate = "2026-12-24", weekStart = "2026-12-21",
            weekActivityDates = listOf("2026-12-23", "2026-12-24"), moment = moment, streakJourney = journey,
        )

    private fun after(award: CourseGamificationDto, duplicate: Boolean = false) = StreakMoments.afterCompletion(award, duplicate, emptySet())

    @Test
    fun `the way back follows the ignition and replaces an ordinary day`() {
        val ignite = CourseMomentDto(kind = "ignite", key = "ignite:2026-12-24", trigger = "restart", goal = MomentGoalDto(null, listOf(7, 14, 30)))
        val first = checkNotNull(after(award(1, journey(lost(1, 3), counted = true), ignite)))
        assertEquals(StreakMoment.Kind.IGNITE, first.kind)
        assertEquals(listOf(7, 14, 30), first.goalChoices)
        assertEquals(StreakMoment.Kind.EARNBACK, first.after?.kind)
        assertEquals(12, first.after?.to)

        assertEquals(StreakMoment.Kind.EARNBACK, after(award(2, journey(lost(2), counted = true)))?.kind)
        // A second lesson of the same day: the flame of the day is behind, the way back is not.
        assertEquals(StreakMoment.Kind.EARNBACK, after(award(2, journey(lost(2), counted = true), updated = false))?.kind)
    }

    @Test
    fun `practice, a repeated lesson and a closed journey add nothing`() {
        assertEquals(StreakMoment.Kind.DAILY, after(award(2, journey(lost(1))))?.kind)
        assertNull(after(award(2, journey(lost(1)), updated = false)))
        assertNull(after(award(2, journey(lost(2), counted = true)), duplicate = true))
        assertEquals(StreakMoment.Kind.DAILY, after(award(2, null))?.kind)
        assertNull(after(award(2, null, updated = false)))
        // Nothing to draw without a lesson, or when all of them are done.
        listOf(lost(0), lost(3), lost(1, 0), lost(1).copy(lost = 0)).forEach { assertFalse("$it", StreakMoments.validEarnback(it)) }
    }

    @Test
    fun `the streak that came back is drawn once with its missed days`() {
        val won = CourseMomentDto(kind = "earnback_done", key = "earnback-done:2026-12-24", streak = 14, lost = 12, returned = listOf("2026-12-21", "2026-12-22", "x"))
        val moment = checkNotNull(after(award(14, journey(counted = true), won, updated = false, previous = 1)))
        assertEquals(StreakMoment.Kind.EARNBACK_DONE, moment.kind)
        assertEquals(1 to 14, moment.from to moment.to)
        assertEquals(setOf("2026-12-21", "2026-12-22"), moment.returned)
        assertNull(StreakMoments.afterCompletion(award(14, journey(counted = true), won, updated = false), false, setOf(won.key)))
        // Closed, the same moment stays unknown, as in an older app.
        assertNull(StreakMoments.idle(won, "2026-12-21", emptyList(), "2026-12-24", emptySet()))
        assertEquals(12.let { 14 - it }, StreakMoments.idle(won, "2026-12-21", emptyList(), "2026-12-24", emptySet(), journey = journey())?.from)
        assertFalse(StreakMoments.validWon(won.copy(key = "earnback-done:2026-12")))
    }

    @Test
    fun `a goal renews the flame and the goals go on after fifty days`() {
        val reached = CourseMomentDto(
            kind = "goal_reached", key = "goal-reached:2026-12-24:50", streak = 50, xp = 350, nextChoices = listOf(75, 100, 150),
            goal = MomentGoalDto(50, listOf(75, 100, 150), mapOf("75" to 525, "100" to 700, "150" to 1050)),
        )
        val open = checkNotNull(after(award(50, journey(), reached)))
        assertTrue(open.journey && open.askGoal)
        assertEquals(listOf(75, 100, 150), open.goalChoices)
        assertEquals(700, open.goalXp[100])
        val closed = checkNotNull(after(award(50, null, reached)))
        assertFalse(closed.journey || closed.askGoal)

        assertEquals(listOf(null, null, 7, 7, 14, 50, 50, 365, 365), listOf(0, 6, 7, 13, 14, 50, 74, 365, 900).map(StreakMoments::stage))
        assertEquals(listOf(null, 7, 300), listOf(7, 14, 365).map(StreakMoments::stageBefore))
    }

    @Test
    fun `the greeting is for the first lesson of a return only`() {
        val hello = CourseMomentDto(kind = "comeback", key = "comeback:2026-12-24")
        assertTrue(StreakMoments.validComeback(hello, journey(boost = StreakBoostDto())))
        assertFalse(StreakMoments.validComeback(hello, journey(boost = StreakBoostDto(secondsLeft = 500))))
        assertFalse(StreakMoments.validComeback(hello, journey()))
        assertFalse(StreakMoments.validComeback(hello, null))
        assertFalse(StreakMoments.validComeback(hello.copy(key = "comeback:x"), journey(boost = StreakBoostDto())))
    }

    @Test
    fun `the ten minutes end by the server's moment, also on a saved map`() {
        val boost = StreakBoostDto(secondsLeft = 504, untilMs = 1_000_000)
        assertEquals(504, StreakMonthPlan.boostLeft(boost, 1_000_000 - 504_000))
        assertEquals(4, StreakMonthPlan.boostLeft(boost, 1_000_000 - 4_500))
        // A phone whose clock is behind never shows more than the server gave.
        assertEquals(504, StreakMonthPlan.boostLeft(boost, 0))
        assertEquals(0, StreakMonthPlan.boostLeft(boost, 5_000_000))
        assertEquals(0, StreakMonthPlan.boostLeft(StreakBoostDto(), 0))
        assertEquals(0, StreakMonthPlan.boostLeft(null, 0))
    }

    @Test
    fun `bands of the month begin and end where the study does`() {
        val today = LocalDate.parse("2026-12-24")
        val data = StreakMonthDto(
            month = "2026-12", studied = (9..20).map { "2026-12-%02d".format(it) } + "2026-12-23",
            covered = listOf(StreakCoveredDto("2026-12-21", "earnback"), StreakCoveredDto("2026-12-22", "freeze")),
        )
        val cells = StreakMonthPlan.cells(YearMonth.of(2026, 12), data, today, studiedToday = true)
        assertNull(cells.first()) // 1 December 2026 is a Tuesday
        val days = cells.filterNotNull()
        assertEquals(31, days.size)
        assertEquals(listOf(9, 14, 21), days.filter { it.starts }.map { it.date.dayOfMonth })
        assertEquals(listOf(13, 20, 24), days.filter { it.ends }.map { it.date.dayOfMonth })
        assertEquals(StreakDay.RETURNED, days[20].kind)
        assertEquals(StreakDay.FROZEN, days[21].kind)
        assertTrue(days[23].today && days[23].kind == StreakDay.STUDIED && days[24].future)
        assertEquals(StreakDay.NONE, StreakMonthPlan.cells(YearMonth.of(2026, 12), data, today, false).filterNotNull()[23].kind)
    }

    @Test
    fun `russian words follow the number and other languages stay as they are`() {
        assertEquals(
            listOf("день", "дня", "дней", "дней", "день", "дней"), listOf(1, 3, 5, 11, 21, 111).map { journeyForms("[день|дня|дней]", it) },
        )
        assertEquals("kun", journeyForms("kun", 5))
    }

    @Test
    fun `the thrown flame goes on from the finger and comes to rest`() {
        assertEquals(Triple(30f, 1f, 1f), flameFlight(0f, 0f, 30f))
        assertEquals(190f, flameFlight(0.9999f, 0f, 60f).first, 0.5f)
        assertEquals(190f, flameFlight(1f, 0f, 60f).first, 0.01f)
        assertEquals(Triple(0f, 1f, 1f), flameFlight(1f, 1f, 60f))
    }

    @Test
    fun `the payload reaches the course map and an old server leaves it out`() {
        val body = """{"progress":{"streak":2,"streak_journey":{"version":1,
            "earnback":{"lost":12,"done":2,"need":3,"until":"2026-12-26","days_left":2},
            "goal":{"current":null,"choices":[7,14,30],"xp":{"7":35}},
            "boost":{"factor":2,"minutes":10,"seconds_left":504,"until_ms":1798106400000}}}}"""
        val journey = CourseMapper.toDomain(json.decodeFromString<CourseMapDto>(body)).progress.streakJourney
        assertEquals(StreakEarnbackDto(12, 2, 3, "2026-12-26", 2), journey?.earnback)
        assertEquals(504, journey?.boost?.secondsLeft)
        assertNull(CourseMapper.toDomain(json.decodeFromString<CourseMapDto>("""{"progress":{"streak":2}}""")).progress.streakJourney)
    }

    @Test
    fun `the month and the goal go through the learner's own session`() = runTest {
        var asked: Pair<String, String>? = null
        val months = StreakMonthRepository(
            api = object : AndroidStreakMonthApi {
                override suspend fun streakMonth(authorization: String, month: String): Response<StreakMonthResponseDto> {
                    asked = authorization to month
                    return Response.success(StreakMonthResponseDto(ok = month == "2026-12", month = StreakMonthDto(month = month)))
                }
            },
            accessToken = { ApiResult.Success("t") },
        )
        assertEquals("2026-12", (months.load("2026-12") as ApiResult.Success).value.month)
        assertEquals("Bearer t" to "2026-12", asked)
        assertTrue(months.load("2026-11") is ApiResult.Failure)

        val sent = mutableListOf<StudyPreferencesRequestDto>()
        val preferences = StudyPreferencesRepository(
            api = object : AndroidStudyPreferencesApi {
                override suspend fun setStudyPreferences(authorization: String, body: StudyPreferencesRequestDto): Response<StudyPreferencesResponseDto> {
                    sent += body
                    return Response.success(StudyPreferencesResponseDto(ok = true, streakTargetDays = 75))
                }
            },
            accessToken = { ApiResult.Success("t") },
        )
        assertTrue(preferences.setStreakGoal(75))
        assertFalse("the server kept another goal", preferences.setStreakGoal(100))
        assertEquals(listOf(75, 100), sent.map { it.streakTargetDays })
    }

    @Test
    fun `later is asked once`() {
        val environment = StreakMomentEnvironment(TestScope()) { _, _, _ -> null }
        assertFalse(environment.takeRest())
        environment.rest()
        assertTrue(environment.takeRest())
        assertFalse(environment.takeRest())
    }
}
