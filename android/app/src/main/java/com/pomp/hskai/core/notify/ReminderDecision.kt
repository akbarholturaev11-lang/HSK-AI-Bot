package com.pomp.hskai.core.notify

import com.pomp.hskai.widget.WidgetAccess
import com.pomp.hskai.widget.WidgetSession
import com.pomp.hskai.widget.WidgetStateResolver
import com.pomp.hskai.widget.WidgetVisualResolver
import java.time.ZonedDateTime

/**
 * What, if anything, today's reminder should say.
 *
 * The decision is deliberately free of Android and of the network so it can be
 * unit tested on its own. The worker only gathers the inputs and delivers the
 * result; it never decides here.
 */
enum class Reminder {
    /** The learner has a run going and has not studied today yet. */
    STREAK_AT_RISK,

    /** No streak to lose, but today's XP target is still short. */
    DAILY_GOAL,

    /** Say nothing. */
    NONE,
}

/**
 * The facts a reminder is allowed to be based on.
 *
 * [localDate] and [dailyXp] come from the server's course map, so "today" means
 * the same day the backend counts, not the device's idea of it. [lastNotified]
 * is the last date this device actually posted a reminder.
 */
data class ReminderFacts(
    val notificationsEnabled: Boolean,
    val dailyXp: Int,
    val dailyGoal: Int,
    val streak: Int,
    val localDate: String?,
    val lastNotified: String?,
)

object ReminderDecision {

    /**
     * Today's lesson is already done, on this phone or elsewhere, so a reminder
     * still in the shade asks for something finished while the widget says it
     * is done. Only a fresh snapshot of the current local day can say so.
     */
    fun answeredToday(session: WidgetSession, now: ZonedDateTime = ZonedDateTime.now()): Boolean =
        WidgetVisualResolver.resolve(session, now).streakSecured ||
            WidgetStateResolver.resolve(session, now) == WidgetAccess.ACTIVE &&
            session.snapshot?.streakRecordedToday == true

    /**
     * Which wording today's reminder uses.
     *
     * The same sentence every evening stops being read, so the bodies rotate.
     * The choice is derived from the day itself: stable within a day — a
     * retried worker cannot change the text mid-evening — and testable without
     * a clock or a random source.
     */
    fun variant(day: String, count: Int = com.pomp.hskai.widget.WidgetPolicy.REMINDER_VARIANTS): Int {
        if (count <= 1) return 0
        val hash = day.fold(0) { acc, character -> acc * 31 + character.code }
        return ((hash % count) + count) % count
    }

    /**
     * At most one reminder a day, and never after the learner has already done
     * the work — a notification that arrives once the goal is met reads as
     * nagging and is the fastest way to get reminders turned off for good.
     */
    fun decide(facts: ReminderFacts): Reminder {
        if (!facts.notificationsEnabled) return Reminder.NONE

        // Without the server's date there is no honest way to tell today from
        // yesterday, so nothing is sent rather than guessing.
        val today = facts.localDate?.trim()?.takeIf { it.isNotEmpty() } ?: return Reminder.NONE
        if (facts.lastNotified?.trim() == today) return Reminder.NONE

        val goal = facts.dailyGoal.coerceAtLeast(1)
        val earned = facts.dailyXp.coerceAtLeast(0)
        if (earned >= goal) return Reminder.NONE

        // A run that is about to break is the more urgent of the two, and it
        // is only at risk while nothing at all has been done today.
        if (facts.streak > 0 && earned == 0) return Reminder.STREAK_AT_RISK

        return Reminder.DAILY_GOAL
    }
}
