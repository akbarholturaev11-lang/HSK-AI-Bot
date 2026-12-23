package com.pomp.hskai.core.design.components

import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NewLabelsTest {
    private val stored = mutableMapOf<String, Int>()
    private var day = "2026-12-23"

    /** What a freshly opened app keeps in memory is empty; the counts stay on the phone. */
    private fun open() = NewLabels(
        count = { stored[it] ?: 0 }, add = { stored[it] = (stored[it] ?: 0) + 1 }, today = { day },
    )

    @Test
    fun `a new entry speaks twice, once each time the app is opened, and never again`() = runTest {
        repeat(2) {
            val labels = open()
            assertTrue(labels.due("quests"))
            labels.seen("quests")
            assertFalse("not again before the app is closed", labels.due("quests"))
        }
        assertFalse(open().due("quests"))
        assertEquals(2, stored["quests"])
    }

    @Test
    fun `an app that stays open speaks again the next day`() = runTest {
        val labels = open()
        labels.seen("friends")
        day = "2026-12-24"
        assertTrue(labels.due("friends"))
        labels.seen("friends")
        day = "2026-12-25"
        assertFalse(labels.due("friends"))
    }

    @Test
    fun `every entry has its own count`() = runTest {
        val labels = open()
        labels.seen("quests")
        assertTrue(labels.due("friends"))
    }
}
