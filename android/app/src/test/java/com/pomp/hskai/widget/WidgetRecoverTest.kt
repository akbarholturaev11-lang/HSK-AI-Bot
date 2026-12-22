package com.pomp.hskai.widget

import org.junit.Assert.assertEquals
import org.junit.Test

/** A stale card asks for one refresh once there is a network; midnight is spread out. */
class WidgetRecoverTest {
    @Test fun `only the first hour of a day is spread`() {
        assertEquals(0L, WidgetScheduler.recoverDelayMillis(0, 0.0))
        assertEquals(WidgetScheduler.RECOVER_SPREAD_MILLIS / 2, WidgetScheduler.recoverDelayMillis(0, 0.5))
        assertEquals(WidgetScheduler.RECOVER_SPREAD_MILLIS, WidgetScheduler.recoverDelayMillis(0, 7.0))
        for (hour in 1..23) assertEquals(0L, WidgetScheduler.recoverDelayMillis(hour, 0.9))
    }
}
