package com.pomp.hskai.feature.lesson

import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.data.api.DailyGoalReachedDto
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class DailyGoalBeatTest {
    @Test
    fun theCrossingLessonShowsTheServerNumbers() {
        val g = CourseGamificationDto(dailyGoalReached = DailyGoalReachedDto(goal = 30, xp = 40))
        assertEquals("40 / 30 XP", DailyGoalBeat.figures(g, duplicate = false))
    }

    @Test
    fun nothingWithoutTheServerCrossing() {
        assertNull(DailyGoalBeat.figures(CourseGamificationDto(), duplicate = false))
        assertNull(DailyGoalBeat.figures(
            CourseGamificationDto(dailyGoalReached = DailyGoalReachedDto(goal = 0, xp = 10)), duplicate = false))
        assertNull(DailyGoalBeat.figures(
            CourseGamificationDto(dailyGoalReached = DailyGoalReachedDto(goal = 30, xp = 20)), duplicate = false))
    }

    @Test
    fun aDuplicateCompletionShowsNothing() {
        val g = CourseGamificationDto(dailyGoalReached = DailyGoalReachedDto(goal = 30, xp = 40))
        assertNull(DailyGoalBeat.figures(g, duplicate = true))
        assertNull(DailyGoalBeat.figures(g.copy(duplicate = true), duplicate = false))
    }
}
