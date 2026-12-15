package com.pomp.hskai.feature.moments

import com.pomp.hskai.data.api.CourseMomentDto
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.json.Json
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * ALR-20 on Android: the same recap cards as `recapCards` in
 * `app/static/course_v3_data/course-moments.js`, from the moment the server
 * puts on the course home (`course_recap.home_moment`).
 */
class RecapPlanTest {
    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }

    @Before
    fun setUp() = MomentLedger.clearForTest()

    @After
    fun tearDown() = MomentLedger.clearForTest()

    private val week = CourseMomentDto(
        kind = "recap", key = "week:2026-12-07", period = "week", start = "2026-12-07", end = "2026-12-13",
        days = 5, lessons = 3, xp = 210, words = 12, longestStreak = 4,
    )

    @Test
    fun theServersMomentDecodesWithItsFacts() {
        val moment = json.decodeFromString<CourseMomentDto>(
            """{"kind":"recap","key":"month:2026-11","period":"month","start":"2026-11-01","end":"2026-11-30",
               "days":21,"lessons":22,"xp":1500,"words":31,"longest_streak":11}""",
        )
        assertTrue(RecapPlan.valid(moment))
        assertEquals(listOf(21, 22, 1500, 31, 11), RecapPlan.cards(moment).drop(1).dropLast(1).map { it.number })
        assertEquals("11.2026", RecapPlan.label(moment))
    }

    @Test
    fun everyCardFollowsTheWebsOrder() {
        val cards = RecapPlan.cards(week)
        assertEquals(listOf("intro", "days", "lessons", "xp", "words", "streak", "share"), cards.map { it.card.wire })
        assertEquals("07.12–13.12", cards.first().text)
        assertEquals(listOf(YearCard.DAYS, YearCard.LESSONS, YearCard.XP, YearCard.WORDS), RecapPlan.tiles(week).map { it.card })
    }

    @Test
    fun aZeroAndAOneDayStreakAreLeftOut() {
        val cards = RecapPlan.cards(week.copy(lessons = 0, words = 0, longestStreak = 1))
        assertEquals(listOf("intro", "days", "xp", "share"), cards.map { it.card.wire })
    }

    @Test
    fun aMalformedMomentShowsNothing() {
        listOf(
            week.copy(key = "week:2026-12"), week.copy(period = "month"), week.copy(start = "7 Dec"),
            week.copy(kind = "year"), week.copy(end = null),
        ).forEach {
            assertFalse(RecapPlan.valid(it))
            assertTrue(RecapPlan.cards(it).isEmpty())
        }
    }

    @Test
    fun theCourseHomeOffersTheRecapOnce() {
        assertEquals("week:2026-12-07", RecapPlan.offered(week)?.key)
        MomentLedger.mark("week:2026-12-07")
        assertNull(RecapPlan.offered(week))
        assertNull(RecapPlan.offered(null))
    }
}
