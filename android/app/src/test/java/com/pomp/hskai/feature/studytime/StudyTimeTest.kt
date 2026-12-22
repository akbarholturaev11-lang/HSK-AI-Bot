package com.pomp.hskai.feature.studytime

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidStudyPreferencesApi
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.StudyPreferencesRequestDto
import com.pomp.hskai.data.api.StudyPreferencesResponseDto
import com.pomp.hskai.data.api.StudyTimeChangeDto
import com.pomp.hskai.data.api.StudyTimeDto
import com.pomp.hskai.data.repository.StudyPreferencesRepository
import com.pomp.hskai.feature.moments.MomentLedger
import com.pomp.hskai.feature.moments.StreakMomentEnvironment
import com.pomp.hskai.feature.moments.StreakMoments
import java.time.ZoneId
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

/** ALR-31 on Android: the same offer, choices and saved answers as on the web. */
class StudyTimeTest {
    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }
    private val zone = ZoneId.systemDefault().id

    @Before
    fun setUp() = MomentLedger.clearForTest()

    @After
    fun tearDown() = MomentLedger.clearForTest()

    private fun offered(studyTime: String?) = StreakMoments.idle(
        moment = json.decodeFromString<CourseMomentDto>(
            """{"kind":"ignite","key":"ignite:2026-12-22","trigger":"first","ask_goal":false
               ${studyTime?.let { ""","study_time":$it""" }.orEmpty()}}""",
        ),
        weekStart = "2026-12-21",
        activityDates = listOf("2026-12-22"),
        localDate = "2026-12-22",
    )!!.studyTime

    private fun repository(sent: MutableList<StudyPreferencesRequestDto>, answer: StudyPreferencesResponseDto) =
        StudyPreferencesRepository(
            api = object : AndroidStudyPreferencesApi {
                override suspend fun setStudyPreferences(
                    authorization: String,
                    body: StudyPreferencesRequestDto,
                ): Response<StudyPreferencesResponseDto> {
                    sent += body
                    return Response.success(answer)
                }
            },
            accessToken = { ApiResult.Success("token") },
        )

    @Test
    fun theServerDecidesWhetherTheScreenAsks() {
        assertNull(offered(null))
        assertEquals("19:40", offered("""{"time":"19:40"}""")?.time)
        // After midnight the button names no time, but the choice is still offered.
        val night = offered("""{"time":null}""")
        assertTrue(night != null && night.time == null)
        // A malformed clock is never written on the button.
        assertNull(offered("""{"time":"24:99"}""")?.time)
    }

    @Test
    fun theNearestReadyTimeIsMarkedAcrossMidnightToo() {
        assertEquals("19:00", StudyTimes.nearest("19:40"))
        assertEquals("08:00", StudyTimes.nearest("05:10"))
        assertEquals("22:00", StudyTimes.nearest("23:50"))
        assertEquals("13:00", StudyTimes.nearest("15:50"))
        assertNull(StudyTimes.nearest(null))
        assertEquals("07:05", StudyTimes.clock(7, 5))
    }

    @Test
    fun settingsMarksOnlyATimeTheLearnerChoseOrKept() {
        assertEquals("08:00", StudyTimes.chosen(StudyTimeDto("fixed", "fixed", "08:00")))
        assertEquals("19:40", StudyTimes.chosen(StudyTimeDto("auto", "saved", "19:40")))
        assertNull(StudyTimes.chosen(StudyTimeDto("auto", "habit", "07:30")))
        assertNull(StudyTimes.chosen(StudyTimeDto("auto", "default", null)))
        assertNull(StudyTimes.chosen(null))
    }

    @Test
    fun onlyTheServersOwnAnswerCountsAsSaved() {
        val fixed = StudyTimes.fix("08:00", StudyTimes.SETTINGS)
        assertTrue(StudyTimes.saved(fixed, StudyTimeDto("fixed", "fixed", "08:00")))
        assertFalse(StudyTimes.saved(fixed, StudyTimeDto("fixed", "fixed", "09:00")))
        assertFalse(StudyTimes.saved(fixed, StudyTimeDto("auto", "saved", "08:00")))
        assertFalse(StudyTimes.saved(fixed, null))
        assertTrue(StudyTimes.saved(StudyTimes.auto(StudyTimes.STREAK), StudyTimeDto("auto", "habit", "07:30")))
    }

    @Test
    fun aTimeIsSentWithItsZoneAndAReadWithNeither() = runTest {
        val sent = mutableListOf<StudyPreferencesRequestDto>()
        val state = StudyTimeDto("fixed", "fixed", "08:00")
        val repository = repository(sent, StudyPreferencesResponseDto(ok = true, studyTime = state))

        assertEquals(ApiResult.Success(state), repository.studyTime(StudyTimes.fix("08:00", StudyTimes.STREAK)))
        repository.studyTime(StudyTimes.show())
        repository.studyTime(StudyTimes.auto(StudyTimes.SETTINGS))

        assertEquals(
            listOf(
                """{"study_time":{"mode":"fixed","place":"streak","time":"08:00","timezone":"$zone"}}""",
                """{"study_time":{"mode":"show","place":"settings"}}""",
                """{"study_time":{"mode":"auto","place":"settings"}}""",
            ),
            sent.map { json.encodeToString(it) },
        )
    }

    @Test
    fun anAnswerWithoutTheTimeIsAFailure() = runTest {
        val silent = repository(mutableListOf(), StudyPreferencesResponseDto(ok = true))
        assertTrue(silent.studyTime(StudyTimes.show()) is ApiResult.Failure)
        val refused = repository(mutableListOf(), StudyPreferencesResponseDto(ok = false))
        assertTrue(refused.studyTime(StudyTimes.auto(StudyTimes.SETTINGS)) is ApiResult.Failure)
    }

    @Test
    fun onlyASavedChangeMovesTheHomeCards() = runTest {
        var moved = 0
        fun gate(answer: StudyTimeDto?) = StudyTimeGate { answer }.telling { moved++ }
        val fixed = StudyTimeDto("fixed", "fixed", "08:00")

        assertEquals(fixed, gate(fixed).send(StudyTimes.fix("08:00", StudyTimes.SETTINGS)))
        assertEquals(1, moved)
        gate(StudyTimeDto("auto", "saved", "19:40")).send(StudyTimes.keep("19:40"))
        gate(StudyTimeDto("auto", "habit", "07:30")).send(StudyTimes.auto(StudyTimes.SETTINGS))
        assertEquals(3, moved)

        gate(fixed).send(StudyTimes.show())
        assertNull(gate(null).send(StudyTimes.fix("08:00", StudyTimes.SETTINGS)))
        gate(fixed).send(StudyTimes.fix("09:00", StudyTimes.SETTINGS))
        assertEquals(3, moved)
    }

    @OptIn(ExperimentalCoroutinesApi::class)
    @Test
    fun theStreakButtonKeepsTheTimeSoftlyAndALostRequestHarmsNothing() = runTest {
        val sent = mutableListOf<StudyTimeChangeDto>()
        val environment = StreakMomentEnvironment(this, studyTime = { sent += it; null }) { _, _, days -> days }
        environment.keepTime("19:40")
        advanceUntilIdle()
        assertEquals(listOf(StudyTimeChangeDto("keep", "streak", "19:40", zone)), sent)

        StreakMomentEnvironment(this, studyTime = { error("offline") }) { _, _, days -> days }.keepTime("19:40")
        advanceUntilIdle()
    }
}
