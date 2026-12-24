package com.pomp.hskai.core.notify

import android.Manifest
import android.app.Notification
import android.app.NotificationManager
import android.content.Context
import android.os.Build
import android.os.SystemClock
import android.widget.Chronometer
import android.widget.FrameLayout
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.time.LearnerNow
import com.pomp.hskai.data.api.SmartStudyMessage
import com.pomp.hskai.widget.HomePresence
import com.pomp.hskai.widget.LastHour
import com.pomp.hskai.widget.LastHourViews
import com.pomp.hskai.widget.PresenceFacts
import java.time.Duration
import java.time.ZonedDateTime
import org.junit.After
import org.junit.Assert.*
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/**
 * The countdown card in a real shade: drawn, relit, handed back and never brought back (OpenSpec `streak-countdown`).
 *
 * For a person's eyes, on a real phone: `showTheCardToAPerson` alone with `-e showCard true` (and
 * `-e light 0|1|2`, `-e days 7`) leaves the card in the shade with this phone's own time to midnight.
 */
@RunWith(AndroidJUnit4::class)
class StreakCardTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val manager = context.getSystemService(NotificationManager::class.java)
    // The evening of the emulator's own day, so the test does not depend on its hour.
    private val now = ZonedDateTime.now().withHour(21).withMinute(30).withSecond(0).withNano(0)
    private val message = SmartStudyMessage(situation = "streak", title = "Seriya", body = "Dars", countdown = true, streak = 9)

    @Before fun allow() {
        if (Build.VERSION.SDK_INT >= 33) InstrumentationRegistry.getInstrumentation().uiAutomation
            .grantRuntimePermission(context.packageName, Manifest.permission.POST_NOTIFICATIONS)
        StudyNotifications.cancelReminder(context)
        await("the shade is empty") { standing() == null }
    }

    private val asked = InstrumentationRegistry.getArguments()
    private val showing = asked.getString("showCard") == "true"

    @After fun clean() { if (!showing) StudyNotifications.cancelReminder(context) }

    @Test fun showTheCardToAPerson() {
        assumeTrue("only when asked for", showing)
        val today = ZonedDateTime.now()
        // The card belongs to the evening; at another hour it is drawn all the same, with this phone's own midnight.
        fun evening(at: ZonedDateTime) = LearnerNow(if (at.hour >= StreakCountdown.CARD_HOUR) at else at.withHour(20).withMinute(0),
            SystemClock.elapsedRealtime(), exact = true)
        val days = asked.getString("days")?.toIntOrNull() ?: 7
        StudyNotifications.postReminderOutcome(context, Reminder.STREAK_AT_RISK,
            streak = StreakReminder(today.toLocalDate().toString(), days, evening(today)))
        await("the card stands") { StudyNotifications.shownStreakReminder(context)?.card == true }
        val light = asked.getString("light")?.toIntOrNull() ?: 0
        if (light > 0) StudyNotifications.followStreakReminder(context, StreakCountdown.Tonight.UNKNOWN,
            // The light is brought forward, the time stays true.
            today.plusMinutes(10L * light),
            StudyNotifications.shownStreakReminder(context)!!.since + light * StreakCountdown.STAGE_MILLIS)
    }

    private fun standing(): Notification? = manager.activeNotifications.firstOrNull { it.id == 4201 }?.notification

    private fun await(what: String, done: () -> Boolean) {
        val end = SystemClock.elapsedRealtime() + 10_000
        while (!done()) { assertTrue(what, SystemClock.elapsedRealtime() < end); SystemClock.sleep(50) }
    }

    private fun post(at: ZonedDateTime = now) {
        val plan = StreakReminder.from(message, at.toLocalDate().toString(), LearnerNow(at, SystemClock.elapsedRealtime(), exact = true))
        assertEquals(StudyPostOutcome.POSTED_UNVERIFIED,
            StudyNotifications.postReminderOutcome(context, Reminder.DAILY_GOAL, message = message, streak = plan))
        await("the reminder stands") { standing() != null }
    }

    @Test fun theCardIsDrawnRelitAndRemovedInSilence() {
        post()
        val first = standing()!!
        val shown = StudyNotifications.shownStreakReminder(context)!!
        assertTrue("the ordinary reminder was posted: the card could not be drawn here", shown.card)
        assertEquals("Seriya", first.extras.getCharSequence(Notification.EXTRA_TITLE).toString())
        assertTrue(first.timeoutAfter > 0)
        assertNotNull(first.deleteIntent)
        for (views in listOf(first.contentView, first.bigContentView)) {
            var clock: Chronometer? = null
            InstrumentationRegistry.getInstrumentation().runOnMainSync {
                clock = views.apply(context, FrameLayout(context)).findViewById(R.id.streak_card_time)
            }
            assertTrue(clock!!.isCountDown)
            assertEquals(shown.midnight, clock!!.base)
        }

        // Ten minutes later: another light, the same end, no second alert.
        val lit = StudyNotifications.followStreakReminder(context, StreakCountdown.Tonight.UNKNOWN,
            ZonedDateTime.now(), shown.since + StreakCountdown.STAGE_MILLIS)!!
        assertEquals(1, lit.stage)
        await("the light changed") { StudyNotifications.shownStreakReminder(context)?.stage == 1 }
        val second = standing()!!
        assertTrue(second.flags and Notification.FLAG_ONLY_ALERT_ONCE != 0)
        assertEquals(first.`when`, second.`when`)
        assertEquals(first.contentIntent, second.contentIntent)
        assertEquals("it is never an ongoing notification", 0, second.flags and Notification.FLAG_ONGOING_EVENT)

        // Today's lesson is done: it leaves, and nothing brings it back.
        assertNull(StudyNotifications.followStreakReminder(context, StreakCountdown.Tonight.DONE,
            ZonedDateTime.now(), SystemClock.elapsedRealtime()))
        await("the card left") { standing() == null }
        assertNull(StudyNotifications.followStreakReminder(context, StreakCountdown.Tonight.RUNS,
            ZonedDateTime.now(), SystemClock.elapsedRealtime()))
        assertNull(standing())
    }

    @Test fun anEarlierReminderBecomesTheCardAndCanGoBack() {
        post(now.withHour(18))
        assertFalse(StudyNotifications.shownStreakReminder(context)!!.card)
        val elapsed = SystemClock.elapsedRealtime()
        assertFalse(StudyNotifications.followStreakReminder(context, StreakCountdown.Tonight.RUNS, now.withHour(19), elapsed)!!.card)
        assertTrue(StudyNotifications.followStreakReminder(context, StreakCountdown.Tonight.RUNS, now, elapsed)!!.card)
        await("the card stands") { StudyNotifications.shownStreakReminder(context)?.card == true }
        assertFalse(StudyNotifications.followStreakReminder(context, StreakCountdown.Tonight.NO_CLOCK, now, elapsed)!!.card)
        await("the ordinary reminder stands") { StudyNotifications.shownStreakReminder(context)?.card == false }
        val plain = standing()!!
        assertEquals("Dars", plain.extras.getCharSequence(Notification.EXTRA_TEXT).toString())
        assertEquals(0, plain.flags and Notification.FLAG_NO_CLEAR)
        // No end of its own tonight; Android 16 gives every notification three days.
        assertTrue("${plain.timeoutAfter}", plain.timeoutAfter == 0L || plain.timeoutAfter > Duration.ofDays(1).toMillis())
    }

    @Test fun theLastHourIsDrawnInEverySize() {
        val frame = HomePresence.project(PresenceFacts(access = "active", state = "LATE", localDate = now.toLocalDate(),
            minute = HomePresence.LAST_HOUR_MINUTE, key = "device-test", streak = 12, xp = 900, countdown = true))
        assertTrue(frame.countdown)
        val midnight = SystemClock.elapsedRealtime() + 3_600_000
        InstrumentationRegistry.getInstrumentation().runOnMainSync {
            for (size in LastHourViews.Size.entries) {
                val host = FrameLayout(context)
                val views = LastHourViews.build(context, LastHour(frame, midnight), size, null)
                val card = views.apply(context, host)
                // A launcher redraws over the same view; the days must not pile up.
                views.reapply(context, card)
                val clock = card.findViewById<Chronometer>(R.id.presence_time)
                assertEquals(size.name, midnight, clock.base)
                assertTrue(size.name, clock.isCountDown)
                card.findViewById<android.view.ViewGroup>(R.id.presence_calendar)?.let { assertEquals(5, it.childCount) }
            }
        }
    }
}
