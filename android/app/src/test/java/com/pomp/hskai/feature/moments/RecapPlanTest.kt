package com.pomp.hskai.feature.moments

import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.CourseProgressDto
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
 * ALR-20/30 on Android: the same month recap cards as `storyCards` in
 * `app/static/course_v3_data/course-moments.js`, from the moment and the badge
 * the server puts on the course home (`course_recap.offer`).
 */
class RecapPlanTest {
    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }

    @Before
    fun setUp() = MomentLedger.clearForTest()

    @After
    fun tearDown() = MomentLedger.clearForTest()

    private val month = CourseMomentDto(
        kind = "recap", key = "month:2026-11", period = "month", start = "2026-11-01", end = "2026-11-25",
        days = 5, lessons = 3, xp = 210, words = 12, longestStreak = 4,
    )

    @Test
    fun theServersMomentAndBadgeDecodeWithTheirFacts() {
        val progress = json.decodeFromString<CourseProgressDto>(
            """{"recap_badge":{"kind":"recap","key":"month:2026-11","period":"month","start":"2026-11-01",
               "end":"2026-11-25","days":21,"lessons":22,"xp":1500,"words":31,"longest_streak":11}}""",
        )
        val badge = progress.recapBadge!!
        assertTrue(RecapPlan.valid(badge))
        assertEquals(badge, RecapPlan.badge(badge))
        assertEquals(listOf(21, 22, 1500, 31, 11), RecapPlan.cards(badge).drop(1).dropLast(1).map { it.number })
        assertEquals(10, RecapPlan.month(badge))
        assertEquals(2026, RecapPlan.year(badge))
    }

    @Test
    fun everyCardFollowsTheWebsOrder() {
        val cards = RecapPlan.cards(month)
        assertEquals(listOf("intro", "days", "lessons", "xp", "words", "streak", "share"), cards.map { it.card.wire })
        // The streak is a card of its own, never a tile.
        assertEquals(listOf(YearCard.DAYS, YearCard.LESSONS, YearCard.XP, YearCard.WORDS), RecapPlan.tiles(month).map { it.card })
    }

    @Test
    fun aZeroAndAOneDayStreakAreLeftOut() {
        val cards = RecapPlan.cards(month.copy(lessons = 0, words = 0, longestStreak = 1))
        assertEquals(listOf("intro", "days", "xp", "share"), cards.map { it.card.wire })
    }

    @Test
    fun aWeekOrAMalformedMomentShowsNothing() {
        listOf(
            month.copy(key = "week:2026-12-07", period = "week"), month.copy(key = "month:2026-11-01"),
            month.copy(period = "week"), month.copy(start = "1 Nov"), month.copy(kind = "year"), month.copy(end = null),
        ).forEach {
            assertFalse(RecapPlan.valid(it))
            assertTrue(RecapPlan.cards(it).isEmpty())
        }
    }

    @Test
    fun theRecapOpensByItselfOnceAndTheBadgeStays() {
        assertEquals("month:2026-11", RecapPlan.offered(month)?.key)
        MomentLedger.mark("month:2026-11")
        assertNull(RecapPlan.offered(month))
        assertEquals("month:2026-11", RecapPlan.badge(month)?.key)
        assertNull(RecapPlan.offered(null))
    }

    @Test
    fun theBadgeIsTheYearInReviewOrTheMonthsRecap() {
        val year = CourseMomentDto(kind = "year", key = "year:2026", year = 2026)
        assertEquals("year:2026", RecapPlan.badge(year)?.key)
        assertEquals(2026, RecapPlan.year(year))
        assertNull(RecapPlan.badge(year.copy(key = "year:26")))
        assertNull(RecapPlan.badge(CourseMomentDto(kind = "ignite", key = "ignite:2026-11-26")))
        assertNull(RecapPlan.badge(null))
    }
}
