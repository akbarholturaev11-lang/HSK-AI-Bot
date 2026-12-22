package com.pomp.hskai.core.notify

import com.pomp.hskai.widget.WidgetSession
import com.pomp.hskai.widget.WidgetSnapshot
import java.time.ZonedDateTime
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReminderDecisionTest {

    private fun studied(today: Boolean, linked: Boolean = true) = WidgetSession(epoch = "e", linked = linked,
        snapshot = WidgetSnapshot(NOW.toInstant().toEpochMilli(), NOW.toLocalDate().toString(), NOW.zone.id,
            "hsk1", 6, 500, 7, false, false, streakRecordedToday = today))

    @Test
    fun `a reminder is answered only by a fresh snapshot of a studied local day`() {
        assertTrue(ReminderDecision.answeredToday(studied(true), NOW))
        assertFalse(ReminderDecision.answeredToday(studied(false), NOW))
        assertFalse(ReminderDecision.answeredToday(studied(true, linked = false), NOW))
        // Yesterday's lesson never clears a reminder about today.
        assertFalse(ReminderDecision.answeredToday(studied(true), NOW.plusHours(1)))
        assertFalse(ReminderDecision.answeredToday(WidgetSession(epoch = "e", linked = true), NOW))
    }

    @Test
    fun `a handled push refreshes the cards once and can never fail the reminder`() = runTest {
        var refreshed = 0
        val done = StudyReminderCoordinator.Outcome.DONE
        assertEquals(done, afterSmartHint(SmartStudyBridge.Result.DONE, true) { refreshed++ })
        assertEquals(1, refreshed)
        // Nothing on the home screen, or a retry that will come back: no extra request.
        assertEquals(done, afterSmartHint(SmartStudyBridge.Result.DONE, false) { refreshed++ })
        assertEquals(StudyReminderCoordinator.Outcome.RETRY,
            afterSmartHint(SmartStudyBridge.Result.RETRY, true) { refreshed++ })
        assertEquals(1, refreshed)
        assertEquals(done, afterSmartHint(SmartStudyBridge.Result.DONE, true) { error("offline") })
    }

    private fun facts(
        notificationsEnabled: Boolean = true,
        dailyXp: Int = 0,
        dailyGoal: Int = 50,
        streak: Int = 0,
        localDate: String? = "2026-09-03",
        lastNotified: String? = null,
    ) = ReminderFacts(
        notificationsEnabled = notificationsEnabled,
        dailyXp = dailyXp,
        dailyGoal = dailyGoal,
        streak = streak,
        localDate = localDate,
        lastNotified = lastNotified,
    )

    @Test
    fun `a running streak with nothing done today is the urgent case`() {
        assertEquals(
            Reminder.STREAK_AT_RISK,
            ReminderDecision.decide(facts(streak = 7, dailyXp = 0)),
        )
    }

    @Test
    fun `a started day is no longer a streak risk`() {
        // The run is already safe; only the target is still short.
        assertEquals(
            Reminder.DAILY_GOAL,
            ReminderDecision.decide(facts(streak = 7, dailyXp = 10)),
        )
    }

    @Test
    fun `without a streak an unfinished target is the goal reminder`() {
        assertEquals(
            Reminder.DAILY_GOAL,
            ReminderDecision.decide(facts(streak = 0, dailyXp = 0)),
        )
    }

    @Test
    fun `a met goal is never interrupted`() {
        assertEquals(Reminder.NONE, ReminderDecision.decide(facts(dailyXp = 50, streak = 7)))
        assertEquals(Reminder.NONE, ReminderDecision.decide(facts(dailyXp = 90, streak = 7)))
    }

    @Test
    fun `the toggle being off silences everything`() {
        assertEquals(
            Reminder.NONE,
            ReminderDecision.decide(facts(notificationsEnabled = false, streak = 7)),
        )
    }

    @Test
    fun `only one reminder a day`() {
        assertEquals(
            Reminder.NONE,
            ReminderDecision.decide(
                facts(streak = 7, localDate = "2026-09-03", lastNotified = "2026-09-03"),
            ),
        )
        // A new day opens it again.
        assertEquals(
            Reminder.STREAK_AT_RISK,
            ReminderDecision.decide(
                facts(streak = 7, localDate = "2026-09-04", lastNotified = "2026-09-03"),
            ),
        )
    }

    /**
     * Without the server's date the client cannot tell today from yesterday,
     * so it must stay quiet rather than risk a daily reminder every run.
     */
    @Test
    fun `a missing server date sends nothing`() {
        assertEquals(Reminder.NONE, ReminderDecision.decide(facts(localDate = null, streak = 7)))
        assertEquals(Reminder.NONE, ReminderDecision.decide(facts(localDate = "", streak = 7)))
        assertEquals(Reminder.NONE, ReminderDecision.decide(facts(localDate = "   ", streak = 7)))
    }

    @Test
    fun `a nonsense goal cannot make the target unreachable`() {
        // A zero or negative goal would otherwise divide the ring by zero and
        // leave the learner permanently short of it.
        assertEquals(Reminder.NONE, ReminderDecision.decide(facts(dailyGoal = 0, dailyXp = 5)))
        assertEquals(Reminder.NONE, ReminderDecision.decide(facts(dailyGoal = -20, dailyXp = 5)))
    }

    @Test
    fun `a negative xp reading is treated as no work done`() {
        assertEquals(
            Reminder.STREAK_AT_RISK,
            ReminderDecision.decide(facts(dailyXp = -5, streak = 3)),
        )
    }

    @Test
    fun `the wording rotates by day and stays stable within one`() {
        val days = (1..14).map { "2026-09-%02d".format(it) }
        val picked = days.map { ReminderDecision.variant(it) }
        assertTrue(picked.all { it in 0 until 3 })
        // A single body every evening is the sentence people stop reading.
        assertTrue("The reminder body never rotates", picked.toSet().size > 1)
        // A retried worker on the same day must not change the text mid-evening.
        assertEquals(picked.first(), ReminderDecision.variant(days.first()))
        assertEquals(0, ReminderDecision.variant("2026-09-03", count = 1))
    }

    private companion object {
        val NOW: ZonedDateTime = ZonedDateTime.parse("2026-12-22T23:30:00+05:00[Asia/Tashkent]")
    }
}
