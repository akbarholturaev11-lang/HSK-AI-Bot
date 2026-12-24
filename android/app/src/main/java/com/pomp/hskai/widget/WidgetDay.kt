package com.pomp.hskai.widget

import com.pomp.hskai.core.time.LearnerNow
import com.pomp.hskai.data.api.HomePresenceRestDto
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZonedDateTime
import java.time.temporal.ChronoUnit
import kotlinx.serialization.Serializable

/**
 * When the learner asked to be left alone, as the server keeps it: a rest until
 * a moment and quiet hours of every day. True until they change it, so the
 * widgets stay calm without asking again.
 */
@Serializable
data class WidgetRest(val pausedUntilMillis: Long = 0, val quietStart: String? = null, val quietEnd: String? = null) {
    private fun time(value: String?): LocalTime? = value?.let { runCatching { LocalTime.parse(it) }.getOrNull() }

    /** The server's own rule: equal ends are a whole quiet day. */
    fun quiet(clock: LocalTime): Boolean {
        val start = time(quietStart) ?: return false
        val end = time(quietEnd) ?: return false
        return when {
            start == end -> true
            start < end -> clock >= start && clock < end
            else -> clock >= start || clock < end
        }
    }

    /** The phase of a learner who rests at [now], or null. [study]: a study time inside quiet hours keeps the day quiet. */
    fun phase(now: ZonedDateTime, study: LocalTime? = null): String? = when {
        now.toInstant().isBefore(Instant.ofEpochMilli(pausedUntilMillis)) -> "paused"
        quiet(now.toLocalTime()) || study != null && quiet(study) -> "quiet"
        else -> null
    }

    /** The minutes of a day at which quiet time starts and ends. */
    val minutes: List<Int> get() = listOfNotNull(time(quietStart), time(quietEnd)).map { it.hour * 60 + it.minute }

    companion object {
        fun of(told: HomePresenceRestDto?): WidgetRest? =
            told?.let { WidgetRest(it.pauseUntilMs ?: 0, it.quietStart, it.quietEnd) }
    }
}

/** An answer older than this says nothing about today. */
const val ROLL_DAYS = 7L

/**
 * The last answer as it stands on the learner's day [now], without a network:
 * the Android copy of `home_presence.roll`, tied to it by the shared `rolls`.
 *
 * The missed days are the ones after the last lesson, and the reserve of
 * freezes covers all of them or none. Only a view: it is never stored and never
 * sent, and the next answer replaces it. A streak the reserve does not cover
 * becomes zero without a word about a break, because a lesson on another device
 * is not known here. An answer for another time zone, from the future or older
 * than a week stays as it is, and [WidgetStateResolver] calls it stale.
 */
internal fun WidgetSession.on(now: ZonedDateTime): WidgetSession {
    val told = snapshot ?: return this
    val day = runCatching { LocalDate.parse(told.localDay) }.getOrNull() ?: return this
    val today = now.toLocalDate()
    val days = ChronoUnit.DAYS.between(day, today)
    if (told.zoneId != now.zone.id || days !in 1..ROLL_DAYS) return this
    val context = WidgetPersonalContext.known(this)
    val studied = told.studied(context)
    val missed = (if (studied) days - 1 else days).toInt()
    val kept = told.streak > 0 && missed <= told.freezes
    val known = told.recentDays.filter { it.date < told.localDay }.associate { it.date to it.kind }.toMutableMap()
    known[told.localDay] = if (studied) "studied" else "none"
    if (kept) for (back in 1..missed) known[today.minusDays(back.toLong()).toString()] = "freeze"
    // A Pro repair that is already open keeps its own date; a new one is the server's to offer.
    val offer = if (told.streak > 0) studied && days == 1L else !studied
    return copy(snapshot = told.copy(
        localDay = today.toString(),
        streak = if (kept) told.streak else 0,
        freezes = if (kept) told.freezes - missed else told.freezes,
        streakRecordedToday = false, dayComplete = false, dailyXp = 0, special = null, specialStreak = 0,
        countdown = false, personalContext = null,
        repairUntil = told.repairUntil.takeIf { offer }, repairStreak = if (offer) told.repairStreak else 0,
        recentDays = (4L downTo 0L).map { today.minusDays(it).toString() }.map { WidgetRecentDay(it, known[it] ?: "none") },
        awaySince = context?.takeIf { told.streak <= 0 && !studied && it.phase in STUDY_PHASES }?.lastObservedStudyAt,
    ))
}

/** The server spoke of this very day not long ago; without it the day is drawn from memory and asks for an answer. */
internal fun WidgetSession.answered(now: LearnerNow): Boolean = snapshot != null &&
    snapshot.localDay == now.at.toLocalDate().toString() && snapshot.zoneId == now.at.zone.id &&
    now.millis - snapshot.fetchedAtMillis < WidgetPolicy.STALE_AFTER_MILLIS

/** Today's lesson is done: the server's streak calendar alone says so, and so do its verified points or a finished goal. */
internal fun WidgetSnapshot.studied(context: WidgetPersonalContext?): Boolean = streakRecordedToday ||
    context != null && ((context.verifiedTodayXp ?: 0) > 0 ||
        context.phase == "completed" && context.reason != "course_completed")

/** The phases that know the learner's own study minute. */
internal val STUDY_PHASES = setOf("before_study", "study_time_reached")
