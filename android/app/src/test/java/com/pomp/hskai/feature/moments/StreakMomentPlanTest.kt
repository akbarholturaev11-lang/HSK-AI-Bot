package com.pomp.hskai.feature.moments

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidStudyPreferencesApi
import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.MomentGoalDto
import com.pomp.hskai.data.api.StudyPreferencesRequestDto
import com.pomp.hskai.data.api.StudyPreferencesResponseDto
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.data.repository.StudyPreferencesRepository
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

/**
 * ALR-16/16b/17/18 on Android: the same decisions as
 * `app/static/course_v3_data/course-moments.js`, from the server's own payload.
 */
class StreakMomentPlanTest {
    private val json = Json { ignoreUnknownKeys = true }

    @Before
    fun setUp() = MomentLedger.clearForTest()

    @After
    fun tearDown() = MomentLedger.clearForTest()

    private fun ignite(key: String = "ignite:2026-12-17", trigger: String = "first") = CourseMomentDto(
        kind = "ignite",
        key = key,
        trigger = trigger,
        previousStreak = 0,
        askGoal = true,
        goal = MomentGoalDto(
            current = null,
            choices = listOf(7, 14, 30, 50),
            xp = mapOf("7" to 35, "14" to 140, "30" to 210, "50" to 350),
        ),
    )

    private fun snapshot(streak: Int, moment: CourseMomentDto? = null, updated: Boolean = true) =
        CourseGamificationDto(
            streak = streak,
            streakUpdated = updated,
            localDate = "2026-12-17",
            weekStart = "2026-12-14",
            weekActivityDates = listOf("2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"),
            moment = moment,
        )

    @Test
    fun serverSnapshotParsesTheMomentAndGoalXp() {
        val dto = json.decodeFromString<CourseGamificationDto>(
            """{"streak":1,"streak_updated":true,"goal_xp":140,"local_date":"2026-12-17",
               "moment":{"kind":"ignite","key":"ignite:2026-12-17","trigger":"restart",
               "previous_streak":4,"ask_goal":true,
               "goal":{"current":14,"choices":[7,14,30,50],"xp":{"7":35,"14":140,"30":210,"50":350}},
               "future_field":1}}""",
        )
        assertEquals(140, dto.goalXp)
        val moment = checkNotNull(dto.moment)
        assertEquals("ignite", moment.kind)
        assertEquals("restart", moment.trigger)
        assertEquals(4, moment.previousStreak)
        assertTrue(moment.askGoal)
        assertEquals(14, moment.goal?.current)
        assertEquals(350, moment.goal?.xp?.get("50"))
        // Older servers send none of it; every field keeps its default.
        val old = json.decodeFromString<CourseGamificationDto>("""{"streak":3}""")
        assertNull(old.moment)
        assertEquals(0, old.goalXp)
    }

    @Test
    fun mapCarriesTheIdleMomentAndTheBot() {
        val dto = json.decodeFromString<CourseMapDto>(
            """{"ok":true,"bot_username":"@darsi_chini_bot",
               "progress":{"streak":1,"local_date":"2026-12-17","week_start":"2026-12-14",
               "moment":{"kind":"ignite","key":"ignite:2026-12-17","trigger":"first","ask_goal":false}}}""",
        )
        val map = CourseMapper.toDomain(dto)
        assertEquals("darsi_chini_bot", map.botUsername)
        assertEquals("ignite:2026-12-17", map.progress.moment?.key)
        val idle = checkNotNull(
            StreakMoments.idle(
                moment = map.progress.moment,
                weekStart = map.progress.weekStart,
                activityDates = map.progress.weekActivityDates,
                localDate = map.progress.localDate,
            ),
        )
        assertTrue(idle.isIgnite)
        assertFalse(idle.askGoal)
        assertEquals(3, idle.week.todayIndex)
        assertEquals("https://t.me/darsi_chini_bot", StreakMoments.shareUrl(map.botUsername))
    }

    @Test
    fun theIgnitionTakesOverOnlyAtStreakOneWithAValidKey() {
        val moment = checkNotNull(StreakMoments.afterCompletion(snapshot(1, ignite()), duplicate = false))
        assertTrue(moment.isIgnite)
        assertEquals("ignite:2026-12-17", moment.key)
        assertEquals(0, moment.from)
        assertEquals(1, moment.to)
        assertEquals(mapOf(7 to 35, 14 to 140, 30 to 210, 50 to 350), moment.goalXp)
        assertEquals(MomentLine.FIRST, StreakMoments.line(moment))

        // A malformed key or another kind is never drawn as an ignition.
        assertFalse(StreakMoments.valid(ignite(key = "ignite:17-12-2026")))
        assertFalse(StreakMoments.valid(ignite().copy(kind = "goal")))
        val daily = checkNotNull(StreakMoments.afterCompletion(snapshot(1, ignite(key = "bad")), duplicate = false))
        assertFalse(daily.isIgnite)
        assertNull(daily.key)
    }

    @Test
    fun onlyTheFirstFinishedLessonEverHoldsBackTheWidgetOffer() {
        assertTrue(StreakMoments.isFirstStudy(snapshot(1, ignite())))
        // The day's next lesson, a resend, a new streak after a break, an older server.
        assertFalse(StreakMoments.isFirstStudy(snapshot(1, ignite(), updated = false)))
        assertFalse(StreakMoments.isFirstStudy(snapshot(1, ignite()).copy(duplicate = true)))
        assertFalse(StreakMoments.isFirstStudy(snapshot(1, ignite(trigger = "restart"))))
        assertFalse(StreakMoments.isFirstStudy(snapshot(1, ignite(trigger = "comeback"))))
        assertFalse(StreakMoments.isFirstStudy(snapshot(1)))
        assertFalse(StreakMoments.isFirstStudy(CourseGamificationDto()))
    }

    @Test
    fun aMomentAlreadyDrawnIsNotDrawnAgain() {
        MomentLedger.mark("ignite:2026-12-17")
        val moment = checkNotNull(StreakMoments.afterCompletion(snapshot(1, ignite()), duplicate = false))
        assertFalse(moment.isIgnite)
        assertNull(StreakMoments.idle(ignite(), null, emptyList(), null))
    }

    @Test
    fun everyLaterDayUsesTheDailyLayoutWithRealNumbers() {
        val moment = checkNotNull(StreakMoments.afterCompletion(snapshot(6), duplicate = false))
        assertEquals(StreakMoment.Kind.DAILY, moment.kind)
        assertEquals(5, moment.from)
        assertEquals(6, moment.to)
        assertFalse(StreakMoments.saysTomorrow(moment))
        assertTrue(moment.week.fromServer)
        assertEquals(3, moment.week.todayIndex)
        // No moment for a retry, or a completion that did not extend the streak.
        assertNull(StreakMoments.afterCompletion(snapshot(6), duplicate = true))
        assertNull(StreakMoments.afterCompletion(snapshot(6).copy(duplicate = true), duplicate = false))
        assertNull(StreakMoments.afterCompletion(snapshot(6, updated = false), duplicate = false))
        assertNull(StreakMoments.afterCompletion(snapshot(0), duplicate = false))
    }

    @Test
    fun linesMatchTheWebRotation() {
        assertEquals(MomentLine.FIRST, StreakMoments.dailyLine(1))
        assertEquals(MomentLine.D2, StreakMoments.dailyLine(2))
        assertEquals(MomentLine.D3, StreakMoments.dailyLine(3))
        assertEquals(MomentLine.D0, StreakMoments.dailyLine(4))
        assertEquals(MomentLine.D1, StreakMoments.dailyLine(5))
        assertEquals(MomentLine.D2B, StreakMoments.dailyLine(6))
        assertEquals(MomentLine.D3, StreakMoments.dailyLine(7))
        assertEquals(MomentLine.RESTART, StreakMoments.igniteLine("restart"))
        assertEquals(MomentLine.COMEBACK, StreakMoments.igniteLine("comeback"))
        assertEquals(MomentLine.FIRST, StreakMoments.igniteLine(null))
    }

    @Test
    fun dayLabelFollowsTheRussianPluralRule() {
        assertEquals(DayForm.ONE, StreakMoments.dayForm(1))
        assertEquals(DayForm.ONE, StreakMoments.dayForm(21))
        assertEquals(DayForm.FEW, StreakMoments.dayForm(2))
        assertEquals(DayForm.FEW, StreakMoments.dayForm(24))
        assertEquals(DayForm.MANY, StreakMoments.dayForm(5))
        assertEquals(DayForm.MANY, StreakMoments.dayForm(11))
        assertEquals(DayForm.MANY, StreakMoments.dayForm(12))
        assertEquals(DayForm.MANY, StreakMoments.dayForm(100))
    }

    @Test
    fun shareLinkAndTitleHighlight() {
        assertNull(StreakMoments.shareUrl(null))
        assertNull(StreakMoments.shareUrl("bad bot"))
        assertEquals("https://t.me/hsk_ai_bot", StreakMoments.shareUrl("@hsk_ai_bot"))
        val (before, highlight, after) = StreakMoments.splitHighlight("Ваш ударный режим вырастет [в 14 раз]!")
        assertEquals("Ваш ударный режим вырастет ", before)
        assertEquals("в 14 раз", highlight)
        assertEquals("!", after)
        assertEquals(Triple("plain", "", ""), StreakMoments.splitHighlight("plain"))
    }

    @Test
    fun theAcknowledgementGoesThroughTheStudyPreferencesCall() = runTest {
        val sent = mutableListOf<StudyPreferencesRequestDto>()
        val api = object : AndroidStudyPreferencesApi {
            override suspend fun setStudyPreferences(
                authorization: String,
                body: StudyPreferencesRequestDto,
            ): Response<StudyPreferencesResponseDto> {
                sent += body
                return Response.success(StudyPreferencesResponseDto(ok = true, streakTargetDays = body.streakTargetDays ?: 7))
            }
        }
        val repository = StudyPreferencesRepository(api = api, accessToken = { ApiResult.Success("token") })

        val goal = repository.reportMoment("ignite:2026-12-17", "goal", streakTargetDays = 14)
        assertEquals(ApiResult.Success(14), goal)
        repository.reportMoment("ignite:2026-12-17", "shown")

        assertEquals(2, sent.size)
        assertEquals(14, sent[0].streakTargetDays)
        assertEquals("goal", sent[0].moment?.action)
        assertNull(sent[1].streakTargetDays)
        assertNull(sent[1].goal)
        assertEquals("shown", sent[1].moment?.action)

        val body = Json.parseToJsonElement(Json.encodeToString(sent[0])).jsonObject
        assertEquals(14, body.getValue("streak_target_days").jsonPrimitive.int)
        assertEquals("ignite:2026-12-17", body.getValue("moment").jsonObject.getValue("key").jsonPrimitive.content)
    }

    @Test
    fun aRefusedSaveIsNotTakenAsTheGoal() = runTest {
        val api = object : AndroidStudyPreferencesApi {
            override suspend fun setStudyPreferences(
                authorization: String,
                body: StudyPreferencesRequestDto,
            ): Response<StudyPreferencesResponseDto> = Response.success(StudyPreferencesResponseDto(ok = false))
        }
        val repository = StudyPreferencesRepository(api = api, accessToken = { ApiResult.Success("token") })
        assertTrue(repository.reportMoment("ignite:2026-12-17", "goal", 30) is ApiResult.Failure)
        val environment = StreakMomentEnvironment(this) { key, action, days ->
            (repository.reportMoment(key, action, days) as? ApiResult.Success)?.value
        }
        assertFalse(environment.saveGoal("ignite:2026-12-17", 30))
    }

    private fun reached(key: String = "goal-reached:2026-12-11:7") = CourseMomentDto(
        kind = "goal_reached",
        key = key,
        streak = 7,
        xp = 35,
        nextChoices = listOf(14, 30, 50),
        goal = MomentGoalDto(
            current = 7,
            choices = listOf(14, 30, 50),
            xp = mapOf("14" to 140, "30" to 210, "50" to 350),
        ),
    )

    private fun record(key: String = "record:2026-12-17:8") = CourseMomentDto(
        kind = "record",
        key = key,
        streak = 8,
        previousLongest = 7,
    )

    @Test
    fun serverSnapshotParsesGoalReachedAndRecord() {
        val goal = json.decodeFromString<CourseMomentDto>(
            """{"kind":"goal_reached","key":"goal-reached:2026-12-11:7","streak":7,"xp":35,
               "next_choices":[14,30,50],"goal":{"current":7,"choices":[14,30,50],
               "xp":{"14":140,"30":210,"50":350}}}""",
        )
        assertTrue(StreakMoments.validMilestone(goal))
        assertEquals(35, goal.xp)
        assertEquals(listOf(14, 30, 50), goal.nextChoices)
        val rec = json.decodeFromString<CourseMomentDto>(
            """{"kind":"record","key":"record:2026-12-17:8","streak":8,"previous_longest":7}""",
        )
        assertTrue(StreakMoments.validMilestone(rec))
        assertEquals(7, rec.previousLongest)
        assertFalse(StreakMoments.validMilestone(rec.copy(key = "record:2026-12-17")))
        assertFalse(StreakMoments.validMilestone(rec.copy(kind = "ignite")))
        assertFalse(StreakMoments.validMilestone(rec.copy(streak = 0)))
    }

    @Test
    fun goalReachedReplacesTheDailyLineAndOffersOnlyLargerGoals() {
        val moment = checkNotNull(StreakMoments.afterCompletion(snapshot(7, reached()), duplicate = false))
        assertEquals(StreakMoment.Kind.GOAL_REACHED, moment.kind)
        assertEquals("goal-reached:2026-12-11:7", moment.key)
        assertEquals(35, moment.xp)
        assertTrue(moment.askGoal)
        assertEquals(listOf(14, 30, 50), moment.goalChoices)
        assertEquals(mapOf(14 to 140, 30 to 210, 50 to 350), moment.goalXp)
        assertNull(moment.goalCurrent)
        assertEquals(6, moment.from)
        assertEquals(7, moment.to)
        assertEquals(MomentLine.REACHED, StreakMoments.line(moment))
    }

    @Test
    fun goalReachedAtTheLargestGoalOffersNoNextGoal() {
        val top = reached("goal-reached:2026-11-28:50").copy(streak = 50, xp = 350, nextChoices = emptyList(), goal = null)
        val moment = checkNotNull(StreakMoments.afterCompletion(snapshot(50, top), duplicate = false))
        assertFalse(moment.askGoal)
        assertTrue(moment.goalChoices.isEmpty())
    }

    @Test
    fun recordShowsOnceWithItsOwnLineAndNoXp() {
        val moment = checkNotNull(StreakMoments.afterCompletion(snapshot(8, record()), duplicate = false))
        assertEquals(StreakMoment.Kind.RECORD, moment.kind)
        assertEquals(MomentLine.RECORD, StreakMoments.line(moment))
        assertEquals(0, moment.xp)
        assertFalse(moment.askGoal)
        val handled = setOf("record:2026-12-17:8")
        val daily = checkNotNull(StreakMoments.afterCompletion(snapshot(8, record()), duplicate = false, handled = handled))
        assertEquals(StreakMoment.Kind.DAILY, daily.kind)
    }

    @Test
    fun aMilestoneForAnotherStreakIsNotShownAfterALesson() {
        val moment = checkNotNull(StreakMoments.afterCompletion(snapshot(9, record()), duplicate = false))
        assertEquals(StreakMoment.Kind.DAILY, moment.kind)
    }

    @Test
    fun aMilestoneEarnedElsewhereShowsOnTheCourseHome() {
        val moment = checkNotNull(
            StreakMoments.idle(reached(), "2026-12-14", listOf("2026-12-14", "2026-12-17"), "2026-12-17"),
        )
        assertEquals(StreakMoment.Kind.GOAL_REACHED, moment.kind)
        assertNull(
            StreakMoments.idle(
                reached(), "2026-12-14", emptyList(), "2026-12-17",
                handled = setOf("goal-reached:2026-12-11:7"),
            ),
        )
    }

    // ALR-05: the streak freeze, from the server's own payload.
    private fun frozen(streak: Int = 6, key: String = "freeze-used:2026-12-17") = CourseMomentDto(
        kind = "freeze_used",
        key = key,
        streak = streak,
        days = 1,
        remaining = 0,
    )

    @Test
    fun aFreezeMomentReplacesTheDaysLineAndDrawsTheKeptDayInIce() {
        val gamification = snapshot(6, frozen()).copy(
            streakFreezes = com.pomp.hskai.data.api.StreakFreezesDto(count = 0, max = 2, days = listOf("2026-12-16", "bad")),
            freezeUsed = 1,
        )
        val moment = checkNotNull(StreakMoments.afterCompletion(gamification, duplicate = false))
        assertEquals(StreakMoment.Kind.FREEZE_USED, moment.kind)
        assertEquals(MomentLine.FREEZE, StreakMoments.line(moment))
        assertEquals("freeze-used:2026-12-17", moment.key)
        assertEquals(setOf("2026-12-16"), moment.iceDays)
        assertFalse(moment.freezeEarned)
    }

    @Test
    fun onlyAWellFormedFreezeMomentIsDrawn() {
        assertTrue(StreakMoments.validFreeze(frozen()))
        assertFalse(StreakMoments.validFreeze(frozen(streak = 0)))
        assertFalse(StreakMoments.validFreeze(frozen(key = "freeze-used:2026-12-17x")))
        assertFalse(StreakMoments.validFreeze(frozen().copy(kind = "record")))
        val daily = checkNotNull(
            StreakMoments.afterCompletion(snapshot(6, frozen()), duplicate = false, handled = setOf("freeze-used:2026-12-17")),
        )
        assertEquals(StreakMoment.Kind.DAILY, daily.kind)
    }

    @Test
    fun theFirstDayShowsTheFreezeEveryLearnerStartsWith() {
        val ignite = CourseMomentDto(kind = "ignite", key = "ignite:2026-12-17", trigger = "first")
        val first = snapshot(1, ignite).copy(freezeEarned = 1)
        val moment = checkNotNull(StreakMoments.afterCompletion(first, duplicate = false, handled = emptySet()))
        assertEquals(StreakMoment.Kind.IGNITE, moment.kind)
        assertTrue(moment.freezeEarned)
        assertFalse(checkNotNull(StreakMoments.afterCompletion(snapshot(1, ignite), duplicate = false, handled = emptySet())).freezeEarned)
        assertFalse(checkNotNull(StreakMoments.afterCompletion(first, duplicate = true, handled = emptySet())).freezeEarned)
    }

    @Test
    fun theSeventhDayShowsTheEarnedFreeze() {
        val moment = checkNotNull(StreakMoments.afterCompletion(snapshot(7).copy(freezeEarned = 1), duplicate = false))
        assertEquals(StreakMoment.Kind.DAILY, moment.kind)
        assertTrue(moment.freezeEarned)
        val plain = checkNotNull(StreakMoments.afterCompletion(snapshot(8), duplicate = false))
        assertFalse(plain.freezeEarned)
    }

    @Test
    fun aFreezeUsedElsewhereShowsOnTheCourseHomeWithItsIce() {
        val moment = checkNotNull(
            StreakMoments.idle(frozen(), "2026-12-14", listOf("2026-12-17"), "2026-12-17", keptDays = listOf("2026-12-16")),
        )
        assertEquals(StreakMoment.Kind.FREEZE_USED, moment.kind)
        assertEquals(setOf("2026-12-16"), moment.iceDays)
    }

    @Test
    fun theRepairOfferNeedsAStreakAndALastDay() {
        assertTrue(StreakMoments.validRepair(com.pomp.hskai.data.api.StreakRepairDto(streak = 12, until = "2026-12-20")))
        assertFalse(StreakMoments.validRepair(com.pomp.hskai.data.api.StreakRepairDto(streak = 0, until = "2026-12-20")))
        assertFalse(StreakMoments.validRepair(com.pomp.hskai.data.api.StreakRepairDto(streak = 12, until = null)))
        assertFalse(StreakMoments.validRepair(null))
    }

    @Test
    fun theServerFreezeFieldsDecode() {
        val decoded = json.decodeFromString<CourseGamificationDto>(
            """{"streak":6,"freeze_used":1,"freeze_earned":0,
               "streak_freezes":{"count":1,"max":2,"days":["2026-12-16"]},
               "streak_repair":{"streak":12,"until":"2026-12-20"},
               "moment":{"kind":"freeze_used","key":"freeze-used:2026-12-17","streak":6,"days":1,"remaining":1}}""",
        )
        assertEquals(1, decoded.freezeUsed)
        assertEquals(listOf("2026-12-16"), decoded.streakFreezes?.days)
        assertEquals(12, decoded.streakRepair?.streak)
        assertEquals(1, decoded.moment?.remaining)
    }

    @Test
    fun theRepairRequestSendsOnlyTheRepair() {
        val encoded = Json { explicitNulls = false }.encodeToString(StudyPreferencesRequestDto(streakRepair = true))
        assertEquals("""{"streak_repair":true}""", encoded)
    }

    /** The words and the week keep their size; the flame gives way on a small phone or with a large font. */
    @Test
    fun theFlameGivesItsRoomToTheWords() {
        val phone = StreakMoments.litHeight(1f, timed = true)
        assertEquals(624f, phone, 0f)
        assertEquals(576f, StreakMoments.litHeight(1f, timed = false), 0f)
        assertEquals(1f, StreakMoments.flameScale(800f, phone), 0f)
        val small = StreakMoments.flameScale(520f, phone)
        val smallLargeFont = StreakMoments.flameScale(520f, StreakMoments.litHeight(1.3f, timed = true))
        assertTrue("$small", small < 1f)
        assertTrue("$smallLargeFont < $small", smallLargeFont < small)
        assertEquals(0.4f, StreakMoments.flameScale(520f, StreakMoments.litHeight(2f, timed = true)), 0f)
        assertEquals(StreakMoments.litHeight(1f, timed = true), StreakMoments.litHeight(0.85f, timed = true), 0f)
    }
}
