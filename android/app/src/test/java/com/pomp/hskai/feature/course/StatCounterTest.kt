package com.pomp.hskai.feature.course

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** NXT-022: the course XP/Streak chips count only when the server value rose. */
class StatCounterTest {

    @Test
    fun `a rise counts up for longer with more steps`() {
        assertEquals(248, statCounterMillis(from = 120f, to = 121))
        assertEquals(320, statCounterMillis(from = 120f, to = 130))
    }

    @Test
    fun `a large rise stays short`() {
        assertEquals(700, statCounterMillis(from = 0f, to = 5000))
    }

    @Test
    fun `an unchanged or lower value is shown at once`() {
        assertNull(statCounterMillis(from = 130f, to = 130))
        assertNull(statCounterMillis(from = 130f, to = 90))
    }

    @Test
    fun `a counter caught mid-count only counts the remaining part`() {
        assertEquals(256, statCounterMillis(from = 128f, to = 130))
    }
}
