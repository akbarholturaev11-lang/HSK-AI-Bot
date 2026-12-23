package com.pomp.hskai.feature.course

import org.junit.Assert.assertEquals
import org.junit.Test

/** The bars under the crown say how many free lessons are left today. */
class LimitBarsTest {
    private val green = 0xFF2FA06A
    private val grey = 0xFFE2D8C5
    private val red = 0xFFE04A40

    @Test fun `a short allowance has a bar for each lesson`() {
        assertEquals(listOf(Triple(9f, 21.5f, green), Triple(33.5f, 21.5f, green)), limitBars(2, 2))
        assertEquals(listOf(green, grey), limitBars(1, 2).map { it.third })
        assertEquals(listOf(red, red), limitBars(0, 2).map { it.third })
    }

    @Test fun `a long allowance is one bar that gets shorter`() {
        assertEquals(listOf(Triple(9f, 46f, grey), Triple(9f, 23f, green)), limitBars(5, 10))
        assertEquals(listOf(Triple(9f, 46f, red)), limitBars(0, 10))
        assertEquals(1, limitBars(0, 0).size)
    }
}
