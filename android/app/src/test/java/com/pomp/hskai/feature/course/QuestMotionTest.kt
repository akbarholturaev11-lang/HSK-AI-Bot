package com.pomp.hskai.feature.course

import com.pomp.hskai.core.design.components.HskMoment
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class QuestMotionTest {
    @Test
    fun `the number climbs with the coins and ends on the prize`() {
        assertEquals(5, QuestMotion.coins(5))
        assertEquals(9, QuestMotion.coins(20))
        assertEquals(0, QuestMotion.coins(0))
        assertEquals(HskMoment.COINS, QuestMotion.coinSound(5))
        assertEquals(HskMoment.TREASURE, QuestMotion.coinSound(10))
        assertEquals(0, QuestMotion.counted(5, 319f))
        assertEquals(1, QuestMotion.counted(5, 320f))
        assertEquals(2, QuestMotion.counted(5, 390f))
        for (xp in listOf(5, 10, 20)) {
            val steps = (0..QuestMotion.LENGTH_MILLIS).map { QuestMotion.counted(xp, it.toFloat()) }
            assertEquals("never back", steps.sorted(), steps)
            assertEquals(xp, steps.last())
        }
    }

    @Test
    fun `everything has come to rest when the clock ends`() {
        val end = QuestMotion.LENGTH_MILLIS.toFloat()
        for (value in listOf(QuestMotion.lidX(end), QuestMotion.lidY(end), QuestMotion.stamp(end), QuestMotion.stampShown(end), QuestMotion.word(end), QuestMotion.wordShown(end))) {
            assertEquals(1f, value, 0f)
        }
        assertEquals(0f, QuestMotion.joyY(end), 0f)
        assertEquals("the word waits for the first coin", 0f, QuestMotion.wordShown(299f), 0f)
    }

    @Test
    fun `a bar moves from where it was last seen and only once`() {
        val seen = QuestsSeen()
        assertEquals(0f, seen.from("month", "2026-12", .6f), 0f)
        assertEquals(.6f, seen.from("month", "2026-12", .65f), 0f)
        assertEquals("a new month starts from nothing", 0f, seen.from("month", "2027-01", .05f), 0f)
        assertFalse(QuestGrowth(.6f, .6f, 0).moves)
        val growth = QuestGrowth(.2f, .8f, 560)
        assertEquals(.2f, growth.fraction(560f), 0f)
        assertEquals(.8f, growth.fraction(1_010f), 1e-4f)
        assertEquals("it knocks only after it has stopped", 1f, growth.knock(980f), 0f)
        assertTrue(growth.knock(1_130f) > 1.1f)
        assertEquals(1f, growth.knock(1_600f), 0f)
    }

    @Test
    fun `only a chest that came meanwhile lands on its step`() {
        val seen = QuestsSeen()
        assertFalse("it was there when the app opened", seen.lands("2026-12-22first"))
        assertFalse(seen.lands(""))
        assertTrue(seen.lands("2026-12-22all"))
        assertFalse(seen.lands("2026-12-22all"))
    }
}
