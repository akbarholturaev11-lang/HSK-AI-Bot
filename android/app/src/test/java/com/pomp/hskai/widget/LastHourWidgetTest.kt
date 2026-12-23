package com.pomp.hskai.widget

import java.time.ZoneId
import java.time.ZonedDateTime
import org.junit.Assert.*
import org.junit.Test

/** The widgets' last hour: whose, from when, and how its two boundaries are met without an exact alarm. */
class LastHourWidgetTest {
    private val zone = ZoneId.of("Asia/Tashkent")
    private fun at(hour: Int, minute: Int = 0) = ZonedDateTime.of(2026, 12, 23, hour, minute, 0, 0, zone)

    private fun frame(now: ZonedDateTime, fetched: ZonedDateTime = now, change: WidgetSnapshot.() -> WidgetSnapshot = { this }): PresenceFrame {
        val session = WidgetSession(epoch = "e", linked = true, snapshot = WidgetSnapshot(fetched.toInstant().toEpochMilli(),
            now.toLocalDate().toString(), zone.id, "hsk1", 6, 500, 7, false, false, countdown = true).change())
        return HomePresence.project(HomePresence.facts(session, WidgetStateResolver.resolve(session, now),
            WidgetVisualResolver.resolve(session, now), now, lessonInProgress = false))
    }

    @Test fun `the time stands in place of the line from eleven and the streak stays`() {
        val before = frame(at(22, 59))
        assertFalse(before.countdown)
        assertEquals(HomePresence.LAST_HOUR_MINUTE, before.recomputeMinute)
        val last = frame(at(23), fetched = at(21, 30))
        assertEquals("last_hour", last.state)
        assertTrue("an answer of the last two hours is enough", last.countdown)
        assertEquals(7, last.small.count)
        assertEquals("risk", last.small.flame)
        assertEquals(5, last.medium.calendar.size)
        assertEquals("open_lesson", last.action)
        assertNull("midnight is next", last.recomputeMinute)
    }

    @Test fun `without the server's switch the day looks as it did`() {
        val now = at(23, 10)
        assertFalse(frame(now) { copy(countdown = false) }.countdown)
        assertFalse(frame(now) { copy(freezes = 1) }.countdown)
        assertFalse("today's lesson is done", frame(now) { copy(streakRecordedToday = true) }.countdown)
        assertFalse("a wrong phone clock shows no time", frame(now) { copy(clockSkewMillis = 10 * 60_000L) }.countdown)
        assertEquals("offline", frame(now, fetched = at(20)).state)
    }

    @Test fun `steps to an exact boundary never overshoot, even at Android's latest`() {
        for (start in listOf(60 * 60_000L, 5 * 3_600_000L, 4 * 60_000L, WidgetScheduler.HOLD_MILLIS + 1)) {
            var left = start
            var steps = 0
            while (true) {
                val delay = WidgetScheduler.approachMillis(left)
                if (delay == 0L) break
                assertTrue(delay > 0)
                left -= delay * 7 / 4
                assertTrue("overshoots from $start", left >= 0)
                assertTrue("too many steps from $start", ++steps <= 12)
            }
            assertTrue(left <= WidgetScheduler.HOLD_MILLIS)
        }
        // On a phone in use the steps are few.
        assertEquals(60 * 60_000L * 4 / 7, WidgetScheduler.approachMillis(60 * 60_000L))
        assertEquals(0L, WidgetScheduler.approachMillis(WidgetScheduler.HOLD_MILLIS))
    }
}
