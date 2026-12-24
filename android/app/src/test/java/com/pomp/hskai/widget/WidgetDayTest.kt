package com.pomp.hskai.widget

import com.pomp.hskai.core.notify.StreakCountdown
import com.pomp.hskai.core.time.LearnerNow
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime
import kotlinx.serialization.json.*
import org.junit.Assert.*
import org.junit.Test

/** The learner's day in the widgets: what stays without a network, and how the evening grows. */
class WidgetDayTest {
    private val zone = ZoneId.of("Asia/Tashkent")
    private fun at(hour: Int, minute: Int = 0, day: Int = 22): ZonedDateTime = ZonedDateTime.of(2026, 12, day, hour, minute, 0, 0, zone)

    /** The server's answer at [fetched], with the study time [due] and its access proof of fifteen minutes. */
    private fun session(fetched: ZonedDateTime, due: String? = null, rest: WidgetRest? = null, xp: Int = 0,
                        change: WidgetSnapshot.() -> WidgetSnapshot = { this }): WidgetSession {
        val phase = rest?.phase(fetched, due?.let(LocalTime::parse)) ?: when {
            due == null -> "neutral"
            fetched.toLocalTime() < LocalTime.parse(due) -> "before_study"
            else -> "study_time_reached"
        }
        val until = minOf(fetched.plusMinutes(15).toInstant(), fetched.toLocalDate().plusDays(1).atStartOfDay(zone).toInstant())
        val raw = JsonObject(PersonalFixtures.raw() + mapOf(
            "generated_at" to JsonPrimitive(fetched.toInstant().toString()), "valid_until" to JsonPrimitive(until.toString()),
            "timezone_name" to JsonPrimitive(zone.id), "local_day" to JsonPrimitive(fetched.toLocalDate().toString()),
            "time_local" to (due?.let(::JsonPrimitive) ?: JsonNull), "time_source" to JsonPrimitive(if (due == null) "unknown" else "saved"),
            "phase" to JsonPrimitive(phase), "verified_today_xp" to JsonPrimitive(xp)))
        assertNotNull(WidgetPersonalContext.parse(raw))
        return WidgetSession(epoch = PersonalFixtures.EPOCH, linked = true, contextBinding = PersonalFixtures.BINDING,
            snapshot = WidgetSnapshot(fetched.toInstant().toEpochMilli(), fetched.toLocalDate().toString(), zone.id,
                "hsk1", 6, 500, 7, false, false, personalContext = raw, rest = rest).change())
    }

    private fun frame(session: WidgetSession, now: ZonedDateTime) = HomePresence.frame(session, LearnerNow(now, 0, true), false)
    private fun engine(session: WidgetSession, now: ZonedDateTime) = WidgetVisualResolver.resolve(session.on(now), now)

    @Test fun `midnight without a network keeps the number the server would keep`() {
        val studied = session(at(22)) { copy(streakRecordedToday = true, streak = 8) }
        for (now in listOf(at(0, 1, day = 23), at(8, day = 23))) {
            val frame = frame(studied, now)
            assertEquals("$now", "calm" to 8, frame.state to frame.small.count)
            assertEquals("yesterday is studied, today is open", listOf("studied", "none"), frame.medium.calendar.map { it.kind }.takeLast(2))
        }
        val frozen = frame(session(at(22)) { copy(freezes = 1) }, at(0, 1, day = 23))
        assertEquals("frozen" to 7, frozen.state to frozen.small.count)
        assertEquals("freeze", frozen.medium.calendar[3].kind)
        val lost = frame(session(at(22)), at(0, 1, day = 23))
        assertEquals("start", lost.state)
        assertNull("no number and no word about a break", lost.small.count)
        assertNull(engine(session(at(22)), at(0, 1, day = 23)).special)
    }

    @Test fun `a counted day never outranks the server, the account or the zone`() {
        val studied = session(at(22)) { copy(streakRecordedToday = true) }
        val morning = at(8, day = 23)
        assertEquals("a newer answer is drawn as it is", "streak_broken", frame(session(at(7, day = 23)) {
            copy(streak = 0, special = "streak_broken", specialStreak = 7) }, morning).state)
        assertEquals("signed_out", frame(studied.copy(linked = false), morning).state)
        assertEquals("another zone", "offline", frame(studied, morning.withZoneSameInstant(ZoneId.of("Europe/Moscow"))).state)
        assertEquals("an answer from the future", "offline", frame(session(at(8, day = 24)), morning).state)
        assertEquals("a week is the most", "frozen", frame(session(at(22)) { copy(streakRecordedToday = true, freezes = 6) }, at(8, day = 29)).state)
        assertEquals("offline", frame(session(at(22)) { copy(streakRecordedToday = true, freezes = 9) }, at(8, day = 30)).state)
        assertSame("only a view: the stored answer is untouched", studied, studied.on(at(23)))
    }

    @Test fun `three hours without the internet change nothing by day`() {
        val session = session(at(12), due = "19:00")
        assertEquals("calm" to 7, frame(session, at(12)).let { it.state to it.small.count })
        for (hour in 13..15) assertEquals("$hour", frame(session, at(12)).small, frame(session, at(hour)).small)
        // The study time comes offline too.
        assertEquals("before_study", engine(session, at(15)).personalPhase)
        assertEquals("study_time_reached", engine(session, at(19)).personalPhase)
    }

    @Test fun `twenty minutes in the lesson do not take the finished day away`() {
        // The access proof ends after fifteen minutes; the lesson does not.
        val done = session(at(18), due = "14:00", xp = 60) { copy(streakRecordedToday = true) }
        for (now in listOf(at(18), at(18, 20), at(21), at(23, 59))) {
            assertTrue("$now", engine(done, now).streakSecured)
            assertEquals("$now", "secured", frame(done, now).state)
        }
        assertEquals("the daily Panda stays", frame(done, at(18)).medium, frame(done, at(18, 20)).medium)
    }

    @Test fun `the server's streak calendar alone says that the lesson is done`() {
        for (due in listOf(null, "14:00", "21:00")) {
            val done = session(at(18), due = due) { copy(streakRecordedToday = true) }
            assertTrue("$due", engine(done, at(18)).streakSecured)
            assertEquals("$due", "secured", frame(done, at(22, 30)).state)
            assertFalse("$due", engine(done, at(22, 30)).streakAtRisk)
        }
        val resting = session(at(18), rest = WidgetRest(quietStart = "17:00", quietEnd = "08:00")) { copy(streakRecordedToday = true) }
        assertEquals("a quiet evening too", "secured", frame(resting, at(19)).state)
    }

    /** The owner's table: study time, then the starts of waiting, evening, late and the last hour. */
    private val table = mapOf("09:00" to listOf("09:00", "13:57", "18:54", "21:45"), "14:00" to listOf("14:00", "17:18", "20:36", "22:30"),
        "18:00" to listOf("16:00", "19:59", "21:58", "23:00"), "21:00" to listOf("16:00", "20:00", "22:00", "23:00"),
        null to listOf("16:00", "20:00", "22:00", "23:00"))

    @Test fun `the evening grows by the stronger of the learner's time and the clock`() {
        val states = listOf("waiting", "evening", "late", "final")
        for ((due, starts) in table) for ((index, start) in starts.withIndex()) {
            val time = LocalTime.parse(start)
            // An answer of the morning, so every step comes without a network.
            val session = session(at(8), due = due)
            assertEquals("$due $start", states[index], frame(session, at(time.hour, time.minute)).state)
            val before = at(time.hour, time.minute).minusMinutes(1)
            assertEquals("$due a minute before $start", if (index == 0) "calm" else states[index - 1], frame(session, before).state)
        }
    }

    @Test fun `each step has its redraw`() {
        for ((due, starts) in table) {
            val session = session(at(8), due = due)
            val marks = starts.map { LocalTime.parse(it).let { t -> t.hour * 60 + t.minute } }
            for (mark in marks) {
                var now = at(8)
                // Follow the jobs one after another; one of them must come exactly at the step.
                val seen = mutableSetOf<Int>()
                while (true) { val next = frame(session, now).recomputeMinute ?: break; seen += next; now = at(next / 60, next % 60) }
                assertTrue("$due $mark in $seen", mark in seen)
            }
        }
    }

    @Test fun `a day never steps back`() {
        val order = HomePresence.DAY_PATH
        for (due in listOf(null) + (0..23).map { "%02d:00".format(it) } + listOf("15:59", "19:31", "22:59", "23:30"))
            for (countdown in listOf(false, true)) {
                val session = session(at(0), due = due) { copy(countdown = countdown) }
                var last = -1
                for (minute in 0 until 1440) {
                    val step = order.indexOf(frame(session, at(minute / 60, minute % 60)).state)
                    assertTrue("$due at $minute", step >= last && step >= 0)
                    last = step
                }
                assertEquals("$due", order.indexOf("final"), last)
            }
    }

    @Test fun `quiet time, a rest and a day without a streak stay calm`() {
        val quiet = session(at(8), due = "14:00", rest = WidgetRest(quietStart = "22:00", quietEnd = "07:00"))
        assertEquals("late", frame(quiet, at(21, 59)).state)
        assertEquals("calm", frame(quiet, at(22)).state)
        assertEquals("calm", frame(quiet, at(23, 30)).state)
        val rest = session(at(8), due = "14:00", rest = WidgetRest(pausedUntilMillis = at(8, day = 25).toInstant().toEpochMilli()))
        for (hour in listOf(8, 16, 20, 22, 23)) assertEquals("$hour", "calm", frame(rest, at(hour)).state)
        val none = session(at(8)) { copy(streak = 0, xp = 90) }
        for (hour in listOf(8, 16, 20, 22, 23)) assertEquals("$hour", "start", frame(none, at(hour)).state)
    }

    @Test fun `yesterday's freeze is told until eight in the evening`() {
        val session = session(at(8), due = "14:00") { copy(recentDays = listOf(WidgetRecentDay("2026-12-21", "freeze"))) }
        for (now in listOf(at(8), at(16), at(19, 59))) assertEquals("$now", "frozen", frame(session, now).state)
        assertEquals("the icon goes with the widget", "evening" to "evening", frame(session, at(20)).let { it.state to it.icon })
    }

    @Test fun `putting the reminder away does not calm the widget`() {
        // The learner swipes the card at 22:10, and the widgets are drawn again from the answer of 21:30.
        val session = session(at(21, 30), due = "21:00") { copy(countdown = true) }
        assertEquals("evening", frame(session, at(21, 50)).state)
        for (now in listOf(at(22, 10), at(22, 40), at(23, 5))) {
            val frame = frame(session, now)
            assertEquals("$now", if (now.hour == 22) "late" else "last_hour", frame.state)
            assertEquals("$now", 7, frame.small.count)
        }
        assertEquals("only a lesson ends it", StreakCountdown.Tonight.RUNS,
            StreakCountdown.tonight(session, LearnerNow(at(22, 10), 0, true)))
    }

    @Test fun `the server's rest rule`() {
        assertTrue(WidgetRest(quietStart = "22:00", quietEnd = "07:00").quiet(LocalTime.of(23, 0)))
        assertTrue(WidgetRest(quietStart = "22:00", quietEnd = "07:00").quiet(LocalTime.of(6, 59)))
        assertFalse(WidgetRest(quietStart = "22:00", quietEnd = "07:00").quiet(LocalTime.of(7, 0)))
        assertFalse(WidgetRest(quietStart = "13:00", quietEnd = "15:00").quiet(LocalTime.of(15, 0)))
        assertTrue("equal ends are a whole day", WidgetRest(quietStart = "10:00", quietEnd = "10:00").quiet(LocalTime.of(3, 0)))
        assertFalse(WidgetRest().quiet(LocalTime.of(3, 0)))
        assertFalse("half a rest is none", WidgetRest(quietStart = "10:00").quiet(LocalTime.of(11, 0)))
        assertNull(WidgetRest(quietStart = "bad", quietEnd = "07:00").phase(at(3)))
        assertEquals(listOf(1320, 420), WidgetRest(quietStart = "22:00", quietEnd = "07:00").minutes)
    }
}
