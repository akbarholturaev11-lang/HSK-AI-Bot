package com.pomp.hskai.core.design.components

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The launch keeps the Mini App's Golden Logo timeline and plays it in one second. */
class HskLaunchTimelineTest {
    @Test
    fun wholeTimelinePlaysInOneSecond() {
        assertEquals(1_000, LAUNCH_PLAY_MS)
        assertEquals(1_000L, launchRealMillis(LAUNCH_TIMELINE_MS))
        assertEquals(0L, launchRealMillis(0f))
    }

    @Test
    fun hapticsLandOnTheirMomentsOfTheShortenedReveal() {
        // Crossings at 570 ms and gold shimmer at 1910 ms of the 2,920 ms timeline.
        assertEquals(195L, launchRealMillis(570f))
        assertEquals(654L, launchRealMillis(1910f))
        assertTrue(launchRealMillis(1910f) < LAUNCH_PLAY_MS)
    }
}
