package com.pomp.hskai.feature.moments

import androidx.compose.ui.graphics.Color
import com.pomp.hskai.core.design.components.PandaScene
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

/** ALR-29: the hybrid congratulation screens' colours and poses match the web's `HY` table. */
class HybridLooksTest {
    @Test fun lessonResultColourFollowsTheResult() {
        assertEquals(HybridLook(StoryLook.BLUE, PandaScene.Wave), HybridLooks.lesson(accuracy = 100, checkpoint = true))
        assertEquals(HybridLook(StoryLook.GOLD, PandaScene.Cheer), HybridLooks.lesson(accuracy = 100, checkpoint = false))
        assertEquals(HybridLook(StoryLook.JADE, PandaScene.Celebration), HybridLooks.lesson(accuracy = 80, checkpoint = false))
        // An ungraded lesson (-1) is an ordinary lesson, never "flawless".
        assertEquals(StoryLook.JADE, HybridLooks.lesson(accuracy = -1, checkpoint = false).pal)
    }

    @Test fun streakMomentsHaveTheirOwnColourAndPose() {
        assertEquals(StoryLook.FLAME, HybridLooks.streak(StreakMoment.Kind.DAILY).pal)
        assertEquals(StoryLook.ICE, HybridLooks.streak(StreakMoment.Kind.FREEZE_USED).pal)
        assertEquals(StoryLook.GOLD, HybridLooks.streak(StreakMoment.Kind.GOAL_REACHED).pal)
        assertEquals(StoryLook.VIOLET, HybridLooks.streak(StreakMoment.Kind.RECORD).pal)
        val lit = listOf(StreakMoment.Kind.DAILY, StreakMoment.Kind.FREEZE_USED, StreakMoment.Kind.GOAL_REACHED, StreakMoment.Kind.RECORD)
        assertEquals(lit.size, lit.map { HybridLooks.streak(it).scene }.toSet().size)
    }

    @Test fun noScreenUsesARedBackground() {
        // Red reads as danger and is the brand button's own colour (owner 2026-12-15).
        val looks = listOf(true, false).flatMap { cp -> listOf(-1, 60, 100).map { HybridLooks.lesson(it, cp) } } +
            StreakMoment.Kind.values().map { HybridLooks.streak(it) }
        looks.forEach { assertNotEquals(Color(0xFFE04A40), it.pal.top) }
    }
}
