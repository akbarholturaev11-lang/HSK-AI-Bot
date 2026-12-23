package com.pomp.hskai.core.notify

import com.pomp.hskai.core.notify.StreakCountdown.Step
import com.pomp.hskai.core.notify.StreakCountdown.Tonight
import com.pomp.hskai.data.api.SmartStudyMessage
import com.pomp.hskai.widget.COUNTDOWN_OPENED
import com.pomp.hskai.widget.COUNTDOWN_SHOWN
import com.pomp.hskai.widget.WidgetSession
import com.pomp.hskai.widget.WidgetSnapshot
import com.pomp.hskai.widget.countdownEventId
import java.time.ZoneId
import java.time.ZonedDateTime
import java.util.UUID
import org.junit.Assert.*
import org.junit.Test

/** One rule for the reminder card and the widgets' last hour, and what each moment does to a reminder in the shade. */
class StreakCountdownTest {
    private val zone = ZoneId.of("Asia/Dushanbe")
    private fun at(hour: Int, minute: Int = 0, second: Int = 0, day: Int = 23) =
        ZonedDateTime.of(2026, 12, day, hour, minute, second, 0, zone)

    private fun session(now: ZonedDateTime, change: WidgetSnapshot.() -> WidgetSnapshot = { this }) = WidgetSession(
        epoch = "e", linked = true, snapshot = WidgetSnapshot(now.toInstant().toEpochMilli(), now.toLocalDate().toString(),
            zone.id, "hsk1", 6, 500, 7, false, false, countdown = true, fetchedElapsedMillis = 1_000).change())

    private fun tonight(now: ZonedDateTime = at(21), elapsed: Long? = 1_000, change: WidgetSnapshot.() -> WidgetSnapshot = { this }) =
        StreakCountdown.tonight(session(now, change), now, elapsed)

    private fun shown(card: Boolean = true, stage: Int = 0, since: Long = 0, midnight: Long = 0, day: String = "2026-12-23") =
        ShownStreakReminder(day, 7, "event", card, stage, since, midnight)

    @Test fun `the clock runs only for a streak that midnight really breaks`() {
        assertEquals(Tonight.RUNS, tonight())
        assertEquals("the switch is closed", Tonight.NO_CLOCK, tonight { copy(countdown = false) })
        assertEquals("a freeze keeps the streak", Tonight.NO_CLOCK, tonight { copy(freezes = 1) })
        assertEquals("nothing to lose", Tonight.NO_CLOCK, tonight { copy(streak = 0) })
        assertEquals("today's lesson is done", Tonight.DONE, tonight { copy(streakRecordedToday = true) })
        assertEquals(Tonight.UNKNOWN, StreakCountdown.tonight(session(at(21)).copy(linked = false), at(21), 1_000))
        assertEquals("a two-hour-old answer decides nothing", Tonight.UNKNOWN,
            StreakCountdown.tonight(session(at(18)), at(21), 1_000 + 3 * 3_600_000L))
        assertEquals("yesterday's answer decides nothing", Tonight.UNKNOWN,
            StreakCountdown.tonight(session(at(23, 50, day = 22)), at(0, 5), 1_000 + 900_000L))
    }

    @Test fun `an answer from before the reminder cannot take its clock away`() {
        val fetched = session(at(20)) { copy(countdown = false) }
        val posted = at(21).toInstant().toEpochMilli()
        assertEquals(Tonight.UNKNOWN, StreakCountdown.tonight(fetched, at(21), 1_000 + 3_600_000L, since = posted))
        assertEquals("a newer one can", Tonight.NO_CLOCK,
            StreakCountdown.tonight(session(at(21, 5)) { copy(countdown = false) }, at(21, 6), 61_000, since = posted))
        assertEquals("a lesson is a lesson", Tonight.DONE,
            StreakCountdown.tonight(session(at(20)) { copy(streakRecordedToday = true) }, at(21), 1_000 + 3_600_000L, since = posted))
    }

    @Test fun `a phone clock that is wrong or was moved shows no time`() {
        val slack = StreakCountdown.CLOCK_TOLERANCE_MILLIS
        assertEquals(Tonight.RUNS, tonight { copy(clockSkewMillis = -slack) })
        assertEquals(Tonight.NO_CLOCK, tonight { copy(clockSkewMillis = slack + 1) })
        assertEquals(Tonight.NO_CLOCK, tonight { copy(clockSkewMillis = -slack - 1) })
        val session = session(at(21))
        // Half an hour really passed.
        assertEquals(Tonight.RUNS, StreakCountdown.tonight(session, at(21, 30), 1_000 + 30 * 60_000L))
        // The clock was moved half an hour by hand within a second.
        assertEquals(Tonight.NO_CLOCK, StreakCountdown.tonight(session, at(21, 30), 2_000))
        // After a reboot, and where only the wall clock is known, the server's word stands.
        assertEquals(Tonight.RUNS, StreakCountdown.tonight(session, at(21, 30), 10))
        assertEquals(Tonight.RUNS, StreakCountdown.tonight(session, at(21, 30), null))
    }

    @Test fun `the time ends at the learner's own midnight`() {
        assertEquals(2 * 3_600_000L + 2 * 60_000 + 21_000, StreakCountdown.millisToMidnight(at(21, 57, 39)))
        assertEquals(1_000, StreakCountdown.millisToMidnight(at(23, 59, 59)))
        // A day of 25 hours is counted whole.
        val long = ZonedDateTime.of(2026, 10, 25, 0, 0, 0, 0, ZoneId.of("Europe/Berlin"))
        assertEquals(25 * 3_600_000L, StreakCountdown.millisToMidnight(long))
        // The end does not depend on how long ago the time was read.
        val read = at(23)
        val wall = read.toInstant().toEpochMilli()
        assertEquals(5_000 + 3_600_000L, StreakCountdown.midnightSinceBoot(read, wall, 5_000))
        assertEquals(5_000 + 3_600_000L, StreakCountdown.midnightSinceBoot(read, wall + 40_000, 45_000))
    }

    @Test fun `the server's word starts a card in the evening and marks an earlier reminder`() {
        val message = SmartStudyMessage(situation = "streak", title = "t", body = "b", countdown = true, streak = 7)
        assertEquals(StreakReminder("2026-12-23", 7, card = true), StreakReminder.from(message, "2026-12-23", at(20)))
        assertEquals(StreakReminder("2026-12-23", 7, card = false), StreakReminder.from(message, "2026-12-23", at(19, 59)))
        for (other in listOf(null, message.copy(countdown = false), message.copy(situation = "goal"), message.copy(streak = 0)))
            assertNull(StreakReminder.from(other, "2026-12-23", at(21)))
        assertNull("the server's day is not this phone's day", StreakReminder.from(message, "2026-12-24", at(21)))
    }

    @Test fun `the phone's own reminder becomes a card only by the same rule`() {
        fun plan(reminder: Reminder, now: ZonedDateTime, change: WidgetSnapshot.() -> WidgetSnapshot = { this }) =
            StreakReminder.from(reminder, session(now, change), now, null)
        assertEquals(StreakReminder("2026-12-23", 7, card = true), plan(Reminder.STREAK_AT_RISK, at(20)))
        assertEquals(StreakReminder("2026-12-23", 7, card = false), plan(Reminder.STREAK_AT_RISK, at(18)))
        assertNull(plan(Reminder.DAILY_GOAL, at(21)))
        assertNull("the switch is closed: today's reminder stays as it is",
            plan(Reminder.STREAK_AT_RISK, at(21)) { copy(countdown = false) })
        assertNull(plan(Reminder.STREAK_AT_RISK, at(21)) { copy(freezes = 2) })
    }

    @Test fun `an earlier reminder turns into the card at eight and never before`() {
        val waiting = shown(card = false)
        assertEquals(Step.Keep, StreakCountdown.step(waiting, Tonight.RUNS, at(19, 59), 0))
        assertEquals(Step.Card(0), StreakCountdown.step(waiting, Tonight.RUNS, at(20), 0))
        assertEquals("old facts start nothing", Step.Keep, StreakCountdown.step(waiting, Tonight.UNKNOWN, at(21), 0))
        assertEquals(Step.Keep, StreakCountdown.step(waiting, Tonight.NO_CLOCK, at(21), 0))
        assertEquals(Step.Remove, StreakCountdown.step(waiting, Tonight.DONE, at(21), 0))
        val card = StreakCountdown.after(waiting, Step.Card(0), at(20), 50_000)
        assertEquals(waiting.copy(card = true, stage = 0, since = 50_000, midnight = 50_000 + 4 * 3_600_000L), card)
    }

    @Test fun `the light changes at ten and twenty minutes and the digits never jump`() {
        val start = 100_000L
        val card = StreakCountdown.after(shown(card = false), Step.Card(0), at(21), start)
        fun step(minutes: Int, seconds: Int = 0, from: ShownStreakReminder = card) = StreakCountdown.step(from, Tonight.RUNS,
            at(21, minutes, seconds), start + (minutes * 60 + seconds) * 1_000L)
        assertEquals(Step.Keep, step(9, 59))
        assertEquals(Step.Card(1), step(10))
        assertEquals(Step.Card(2), step(20))
        assertEquals("a late job goes straight to its light", Step.Card(2), step(55))
        val later = StreakCountdown.after(card, Step.Card(1), at(21, 10), start + 10 * 60_000L + 900)
        assertEquals("the same end, whatever the redraw's own delay", card.midnight, later.midnight)
        assertEquals(card.since, later.since)
        assertEquals(1, later.stage)
        assertEquals("without news the card keeps its light", Step.Card(1),
            StreakCountdown.step(card, Tonight.UNKNOWN, at(21, 10), start + 10 * 60_000L))
        // The clock was moved ten minutes: the end moves with it.
        assertEquals(Step.Card(0), StreakCountdown.step(card, Tonight.RUNS, at(21, 11), start + 60_000L))
    }

    @Test fun `the card leaves with its reason`() {
        val card = shown(midnight = 3 * 3_600_000L)
        assertEquals("a lesson, here or elsewhere", Step.Remove, StreakCountdown.step(card, Tonight.DONE, at(21), 0))
        assertEquals("a freeze was bought or the switch was closed", Step.Plain,
            StreakCountdown.step(card, Tonight.NO_CLOCK, at(21), 0))
        assertEquals(shown(card = false), StreakCountdown.after(card, Step.Plain, at(21), 0))
        assertEquals("a new day", Step.Remove, StreakCountdown.step(card, Tonight.UNKNOWN, at(0, 1, day = 24), 0))
        assertEquals("yesterday's plain reminder is left to the learner", Step.Keep,
            StreakCountdown.step(shown(card = false), Tonight.UNKNOWN, at(0, 1, day = 24), 0))
    }

    @Test fun `each later look has one reason and none passes midnight`() {
        fun look(shown: ShownStreakReminder, now: ZonedDateTime, elapsed: Long = 0, tonight: Tonight = Tonight.RUNS) =
            StreakCountdown.nextLook(shown, tonight, now, elapsed)
        assertEquals(StreakCountdown.Look("open", 2 * 3_600_000L + 1_000), look(shown(card = false), at(18)))
        assertEquals(StreakCountdown.Look("light-1", 600_500), look(shown(), at(21)))
        assertEquals(StreakCountdown.Look("light-2", 300_500), look(shown(stage = 1), at(21, 15), 15 * 60_000L))
        assertEquals("check-43", look(shown(stage = 2), at(21, 20), 20 * 60_000L)!!.name)
        assertEquals("another half hour is another look", "check-44", look(shown(stage = 2), at(21, 50))!!.name)
        assertNull(look(shown(stage = 2), at(23, 40)))
        assertNull(look(shown(), at(23, 55)))
        assertNull(look(shown(), at(21), tonight = Tonight.DONE))
        assertNull("the switch is closed", look(shown(card = false), at(18), tonight = Tonight.NO_CLOCK))
        assertNull(look(shown(day = "2026-12-22"), at(21)))
    }

    @Test fun `clear all is resisted only for a week's streak on phones where one swipe still works`() {
        assertTrue(StreakCountdown.resistsClearAll(7, 33, "Google"))
        assertFalse(StreakCountdown.resistsClearAll(6, 36, "Google"))
        assertFalse(StreakCountdown.resistsClearAll(30, 32, "Google"))
        assertTrue(StreakCountdown.resistsClearAll(30, 34, "samsung"))
        assertFalse(StreakCountdown.resistsClearAll(30, 35, "Samsung"))
        for (maker in listOf("TECNO", "INFINIX", "itel")) assertFalse(maker, StreakCountdown.resistsClearAll(30, 34, maker))
    }

    @Test fun `the open card's text grows with the font and never into the Panda`() {
        assertEquals(25f to 17f, StreakCardViews.textSizes(1f, 411, framed = true))
        assertEquals(32.5f, StreakCardViews.textSizes(1.3f, 411, framed = true).first, 0.01f)
        assertEquals("a larger font stops here", StreakCardViews.textSizes(1.3f, 411, true), StreakCardViews.textSizes(2f, 411, true))
        val narrow = StreakCardViews.textSizes(1.3f, 320, framed = true)
        assertEquals("the time keeps to its 111 dp", 30f, narrow.first, 0.01f)
        assertTrue(narrow.second < 22.1f)
        assertTrue("the older frame is wider", StreakCardViews.textSizes(1.3f, 320, framed = false).first > narrow.first)
    }

    @Test fun `one reminder has one id for each of its two facts`() {
        val event = UUID.randomUUID().toString()
        val drawn = countdownEventId(COUNTDOWN_SHOWN, event)
        assertEquals(drawn, countdownEventId(COUNTDOWN_SHOWN, event))
        assertNotEquals(drawn, countdownEventId(COUNTDOWN_OPENED, event))
        assertNotEquals(event, drawn)
        assertTrue(drawn, Regex("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}").matches(drawn))
    }
}
