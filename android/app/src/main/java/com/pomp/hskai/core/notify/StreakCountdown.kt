package com.pomp.hskai.core.notify

import com.pomp.hskai.data.api.SmartStudyMessage
import com.pomp.hskai.widget.WidgetAccess
import com.pomp.hskai.widget.WidgetPolicy
import com.pomp.hskai.widget.WidgetSession
import com.pomp.hskai.widget.WidgetSnapshot
import com.pomp.hskai.widget.WidgetStateResolver
import java.time.Duration
import java.time.ZonedDateTime
import kotlin.math.abs

/**
 * The running clock of a streak that midnight would break (OpenSpec
 * `streak-countdown`): the evening reminder card and the widgets' last hour.
 *
 * One rule for both, free of Android, so the two can never contradict each
 * other. The times are the learner's own: local midnight ends the day.
 */
object StreakCountdown {
    /** The card starts with the study reminder's own evening hour. */
    const val CARD_HOUR = WidgetPolicy.REMINDER_HOUR

    /** The face stays, only its light changes: at 0, 10 and 20 minutes. */
    const val STAGE_MILLIS = 10 * 60_000L
    const val LAST_STAGE = 2

    /** After the last light the card only asks whether the lesson was done elsewhere. */
    private const val CHECK_MINUTES = 30

    /** A phone clock this far from the server's, or moved this far since, is not counted from. */
    const val CLOCK_TOLERANCE_MILLIS = 2 * 60_000L

    enum class Tonight {
        /** A streak, no lesson today, no freeze in reserve: the clock may run. */
        RUNS,

        /** Today's lesson is done, here or elsewhere. */
        DONE,

        /** Nothing breaks tonight, or no honest time can be shown. */
        NO_CLOCK,

        /** The facts are old: neither start nor stop anything because of them. */
        UNKNOWN,
    }

    /**
     * [elapsed] is the time since boot; null where only the wall clock is known.
     * [since] is when a standing reminder was posted: the server's word came with
     * it, so an older answer in the widgets' store cannot take its clock away.
     */
    fun tonight(session: WidgetSession, now: ZonedDateTime, elapsed: Long?, since: Long = 0): Tonight {
        if (ReminderDecision.answeredToday(session, now)) return Tonight.DONE
        val access = WidgetStateResolver.resolve(session, now)
        if (access == WidgetAccess.STALE || access == WidgetAccess.UNLINKED) return Tonight.UNKNOWN
        val snapshot = session.snapshot ?: return Tonight.UNKNOWN
        val ends = access == WidgetAccess.ACTIVE && snapshot.countdown && snapshot.streak > 0 && snapshot.freezes <= 0
        return when {
            ends && clockHolds(snapshot, now, elapsed) -> Tonight.RUNS
            snapshot.fetchedAtMillis < since -> Tonight.UNKNOWN
            else -> Tonight.NO_CLOCK
        }
    }

    /**
     * Whether this phone's clock is the one the day is counted by: close to the
     * server's at the last answer and not moved by hand since. After a reboot
     * the second question has no answer, and the first one stands.
     */
    internal fun clockHolds(snapshot: WidgetSnapshot, now: ZonedDateTime, elapsed: Long?): Boolean {
        if (abs(snapshot.clockSkewMillis) > CLOCK_TOLERANCE_MILLIS) return false
        if (elapsed == null || snapshot.fetchedElapsedMillis <= 0 || elapsed < snapshot.fetchedElapsedMillis) return true
        val wall = now.toInstant().toEpochMilli() - snapshot.fetchedAtMillis
        return abs(wall - (elapsed - snapshot.fetchedElapsedMillis)) <= CLOCK_TOLERANCE_MILLIS
    }

    fun millisToMidnight(now: ZonedDateTime): Long =
        Duration.between(now, now.toLocalDate().plusDays(1).atStartOfDay(now.zone)).toMillis()

    /** Midnight of [now]'s own day in time since boot, however long ago [now] was read. */
    fun midnightSinceBoot(now: ZonedDateTime, wall: Long, elapsed: Long): Long =
        elapsed + now.toInstant().toEpochMilli() + millisToMidnight(now) - wall

    fun stage(since: Long, elapsed: Long): Int =
        ((elapsed - since).coerceAtLeast(0) / STAGE_MILLIS).toInt().coerceAtMost(LAST_STAGE)

    /**
     * Protection from "Clear all" for a streak of a week and more, on the phones
     * where one swipe still removes the card. Never an ongoing notification.
     */
    fun resistsClearAll(days: Int, sdk: Int, maker: String): Boolean {
        val name = maker.trim().lowercase()
        return days >= 7 && sdk >= 33 && name !in setOf("tecno", "infinix", "itel") && !(name == "samsung" && sdk > 34)
    }

    /** What to do with the reminder that stands in the shade. */
    sealed interface Step {
        /** Nothing to draw. */
        data object Keep : Step

        /** The running card in this light, without sound. */
        data class Card(val stage: Int) : Step

        /** Back to the ordinary reminder: midnight no longer breaks the streak. */
        data object Plain : Step

        data object Remove : Step
    }

    fun step(shown: ShownStreakReminder, tonight: Tonight, now: ZonedDateTime, elapsed: Long): Step {
        val today = shown.day == now.toLocalDate().toString()
        val left = millisToMidnight(now)
        return when {
            tonight == Tonight.DONE && today -> Step.Remove
            // The day moved on under a running clock (a changed zone or clock).
            shown.card && !today -> Step.Remove
            !today -> Step.Keep
            tonight == Tonight.NO_CLOCK -> if (shown.card) Step.Plain else Step.Keep
            !shown.card -> if (tonight == Tonight.RUNS && now.hour >= CARD_HOUR) Step.Card(0) else Step.Keep
            stage(shown.since, elapsed) != shown.stage || abs(elapsed + left - shown.midnight) > REDRAW_DRIFT_MILLIS ->
                Step.Card(stage(shown.since, elapsed))
            else -> Step.Keep
        }
    }

    /** The reminder after [step]: a new card starts its light now, a redrawn one keeps its own time. */
    fun after(shown: ShownStreakReminder, step: Step, now: ZonedDateTime, elapsed: Long): ShownStreakReminder = when (step) {
        is Step.Card -> {
            val midnight = elapsed + millisToMidnight(now)
            shown.copy(card = true, stage = step.stage, since = if (shown.card) shown.since else elapsed,
                midnight = if (shown.card && abs(midnight - shown.midnight) <= REDRAW_DRIFT_MILLIS) shown.midnight else midnight)
        }
        Step.Plain -> shown.copy(card = false, stage = 0, since = 0, midnight = 0)
        else -> shown
    }

    /** A redraw keeps the end it had, so the digits never jump; only a real change of the clock moves it. */
    private const val REDRAW_DRIFT_MILLIS = 1_500L

    /** One later look at the reminder, named by its reason, so a repeated request is the same job. */
    data class Look(val name: String, val delayMillis: Long)

    fun nextLook(shown: ShownStreakReminder, tonight: Tonight, now: ZonedDateTime, elapsed: Long): Look? {
        if (shown.day != now.toLocalDate().toString() || tonight == Tonight.DONE) return null
        if (!shown.card && tonight == Tonight.NO_CLOCK) return null
        val look = when {
            !shown.card && now.hour < CARD_HOUR -> Look("open",
                Duration.between(now, now.toLocalDate().atTime(CARD_HOUR, 0).atZone(now.zone)).toMillis() + 1_000)
            shown.card && shown.stage < LAST_STAGE -> Look("light-${shown.stage + 1}",
                (shown.since + (shown.stage + 1) * STAGE_MILLIS - elapsed).coerceAtLeast(0) + 500)
            else -> Look("check-${(now.hour * 60 + now.minute) / CHECK_MINUTES + 1}", CHECK_MINUTES * 60_000L)
        }
        return look.takeIf { it.delayMillis < millisToMidnight(now) }
    }
}

/**
 * The day's study reminder of a learner whose streak ends tonight. [card] is
 * how it is drawn now: the running clock, or before the evening hour the
 * ordinary text that may still become it.
 */
data class StreakReminder(val day: String, val days: Int, val card: Boolean) {
    companion object {
        /** The server's own word, given together with the right to post. */
        fun from(message: SmartStudyMessage?, day: String, now: ZonedDateTime): StreakReminder? =
            message?.takeIf { it.situation == "streak" && it.countdown && it.streak > 0 && day == now.toLocalDate().toString() }
                ?.let { StreakReminder(day, it.streak, now.hour >= StreakCountdown.CARD_HOUR) }

        /** The phone's own reminder, decided on a course map fetched a moment ago. */
        fun from(reminder: Reminder, session: WidgetSession, now: ZonedDateTime, elapsed: Long?): StreakReminder? =
            session.snapshot?.takeIf {
                reminder == Reminder.STREAK_AT_RISK && StreakCountdown.tonight(session, now, elapsed) == StreakCountdown.Tonight.RUNS
            }?.let { StreakReminder(it.localDay, it.streak, now.hour >= StreakCountdown.CARD_HOUR) }
    }
}

/**
 * What the shade holds, read back from the reminder itself. A dismissed one is
 * gone with all of this, so nothing can bring it back.
 *
 * [since] and [midnight] are times since boot: when the card appeared and when
 * its clock reaches zero. [posted] is the wall time of the reminder itself.
 */
data class ShownStreakReminder(
    val day: String,
    val days: Int,
    val event: String,
    val card: Boolean,
    val stage: Int = 0,
    val since: Long = 0,
    val midnight: Long = 0,
    val posted: Long = 0,
)
