package com.pomp.hskai.widget

import com.pomp.hskai.core.notify.StreakCountdown
import com.pomp.hskai.core.time.LearnerNow
import com.pomp.hskai.core.time.PhoneLook
import com.pomp.hskai.core.time.ServerClock
import java.time.ZoneId
import java.time.ZonedDateTime
import org.junit.Assert.*
import org.junit.Test

/** The widgets' last hour: whose, from when, and how its two boundaries are met without an exact alarm. */
class LastHourWidgetTest {
    private val zone = ZoneId.of("Asia/Tashkent")
    private fun at(hour: Int, minute: Int = 0) = ZonedDateTime.of(2026, 12, 23, hour, minute, 0, 0, zone)

    private fun session(fetched: ZonedDateTime, change: WidgetSnapshot.() -> WidgetSnapshot = { this }) =
        WidgetSession(epoch = "e", linked = true, snapshot = WidgetSnapshot(fetched.toInstant().toEpochMilli(),
            fetched.toLocalDate().toString(), zone.id, "hsk1", 6, 500, 7, false, false, countdown = true).change())

    private fun frame(now: ZonedDateTime, fetched: ZonedDateTime = now, exact: Boolean = true,
                      change: WidgetSnapshot.() -> WidgetSnapshot = { this }): PresenceFrame =
        HomePresence.frame(session(fetched, change), LearnerNow(now, 0, exact), lessonInProgress = false)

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
        assertFalse("an hour that is only a guess shows no time", frame(now, exact = false).countdown)
        val old = frame(now, fetched = at(20))
        assertFalse("an answer of three hours ago starts no clock", old.countdown)
        assertEquals("but the number and the last look stay", "final" to 7, old.state to old.small.count)
    }

    @Test fun `a phone clock five or twenty minutes wrong shows the same last hour`() {
        for (error in listOf(-20L, -5L, -1L, 1L, 5L, 20L)) for (minute in listOf(0, 40, 59)) {
            val heard = at(22, 30).toInstant().toEpochMilli()
            val now = at(23, minute)
            fun look(at: ZonedDateTime) = PhoneLook(at.toInstant().toEpochMilli() + error * 60_000,
                5_000 + at.toInstant().toEpochMilli() - heard, 2, zone)
            val session = session(at(22, 30)).copy(clock = ServerClock.heard(heard, 5_000, look(at(22, 30))))
            val moment = session.now(look(now))
            assertEquals("$error", frame(now, fetched = at(22, 30)), HomePresence.frame(session, moment, false))
            assertTrue("$error", HomePresence.frame(session, moment, false).countdown)
            assertEquals("$error", 5_000 + 90 * 60_000L, StreakCountdown.midnightSinceBoot(moment))
        }
    }

    @Test fun `an alarm that works in sleep rings at eleven and at midnight`() {
        fun alarm(now: ZonedDateTime, evening: Boolean) = WidgetScheduler.nightAlarm(LearnerNow(now, 40_000, true), evening) - 40_000
        assertEquals(2 * 3_600_000L + WidgetScheduler.EXACT_SLACK_MILLIS, alarm(at(21), evening = true))
        assertEquals("nothing changes tonight", 3 * 3_600_000L + WidgetScheduler.EXACT_SLACK_MILLIS, alarm(at(21), evening = false))
        assertEquals(60 * 60_000L + WidgetScheduler.EXACT_SLACK_MILLIS, alarm(at(23), evening = true))
        assertEquals("a new day has its own eleven o'clock", 23 * 3_600_000L + WidgetScheduler.EXACT_SLACK_MILLIS, alarm(at(0), evening = true))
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
