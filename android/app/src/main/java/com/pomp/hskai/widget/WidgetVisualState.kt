package com.pomp.hskai.widget

import com.pomp.hskai.core.time.serverInstant
import java.time.ZonedDateTime
import java.time.Duration
import java.time.LocalTime
import java.time.temporal.ChronoUnit

/**
 * Operational projection: can the widget speak for this learner at all.
 *
 * It answers access and freshness only. What the panda feels is
 * [WidgetVisualState] and nothing here decides that, so an expired cache can
 * never be mistaken for a mood.
 */
enum class WidgetAccess { UNLINKED, STALE, FOUNDATION, ACTIVE }

/**
 * The canonical visual state. There is exactly one engine that produces it.
 *
 * [urgency] rises through an unfinished day, so a caller can compare two
 * states without re-reading the clock. [variants] is how many drawings the
 * state owns; the catalog in [WidgetArt] must match it exactly.
 */
enum class WidgetVisualState(val urgency: Int, val variants: Int) {
    MORNING(urgency = 0, variants = 3),
    DAY(urgency = 1, variants = 3),
    WAITING(urgency = 2, variants = 4),
    EVENING(urgency = 3, variants = 4),
    LATE(urgency = 4, variants = 4),
    CRITICAL(urgency = 5, variants = 5),
    COMPLETED(urgency = 0, variants = 5),
}

/**
 * Rare moments that outrank both a finished day and the clock.
 *
 * [MILESTONE] is a finished day whose server-owned streak has landed on a
 * round number. ALR-22: [NEW_USER], [COMEBACK] and [STREAK_BROKEN] come only
 * from the server's `widget_special` (the first streak day, a return after a
 * long break, a lost streak before today's lesson). [SEASONAL] has no
 * producer, because inventing one would put a lie on the home screen.
 */
enum class WidgetSpecialKind { MILESTONE, STREAK_BROKEN, COMEBACK, NEW_USER, SEASONAL }

/** [days] carries the milestone reached; it is zero for the other kinds. */
data class WidgetSpecialState(val kind: WidgetSpecialKind, val days: Int = 0)

/** What the widget draws: one state, one of its variants, and why. */
data class WidgetVisual(
    val state: WidgetVisualState,
    val variant: Int,
    val special: WidgetSpecialState? = null,
    val personalPhase: String? = null,
    val completionReason: String? = null,
    val streakTier: Int = 0,
    val streakSecured: Boolean = false,
    val streakAtRisk: Boolean = false,
    val returnBand: Int = 0,
    /** Today's lesson is done and the collection has an open scene: the widget draws it ([WidgetScenes]). */
    val scene: Int? = null,
)

/** Personal semantics come only from the authenticated shared projection of the same day. */
object WidgetVisualResolver {
    val MILESTONE_DAYS = listOf(7, 30, 50, 100, 365)

    /**
     * Inside "study time reached": the fractions of the span from the personal
     * study minute to midnight where WAITING becomes EVENING, LATE, CRITICAL.
     * Home presence (`app/services/home_presence.py`) schedules its redraws on
     * the same steps; tests/test_home_presence.py pins the two together.
     */
    val URGENCY_STEPS = listOf(0.33, 0.66, 0.85)

    /** The evening's own hours for a streak without today's lesson; the reference's `EVENING_STAGES`. */
    val EVENING_STAGES = listOf(16 * 60 to WidgetVisualState.WAITING, 20 * 60 to WidgetVisualState.EVENING,
        22 * 60 to WidgetVisualState.LATE, 23 * 60 to WidgetVisualState.CRITICAL)

    /** Phases in which the learner asked to be left alone, or nothing is known. */
    val RESTING = setOf("paused", "quiet", "unavailable")

    fun resolve(session: WidgetSession, now: ZonedDateTime): WidgetVisual {
        val access = WidgetStateResolver.resolve(session, now)
        val snapshot = session.snapshot
        val personal = WidgetPersonalContext.today(session, now)
            ?.takeIf { access == WidgetAccess.ACTIVE || it.phase in setOf("neutral","quiet","paused","unavailable") }
        val told = personal?.phaseAt(now, snapshot?.rest) ?: "neutral"
        // Reminders switched off, or a study time nobody knows, do not end a quiet time.
        val phase = if (told == "neutral") snapshot?.rest?.phase(now) ?: told else told
        val active = access == WidgetAccess.ACTIVE
        val streak = snapshot?.streak?.coerceAtLeast(0) ?: 0
        val secured = active && snapshot!!.studied(personal)
        val own = when (phase) {
            "completed" -> WidgetVisualState.COMPLETED
            "before_study" -> WidgetVisualState.DAY
            "study_time_reached" -> {
                // Server validated this personal minute and local day. Quiet,
                // unknown, stale and ambiguous-clock contexts never enter here.
                val due = now.toLocalDate().atTime(LocalTime.parse(personal!!.timeLocal)).atZone(now.zone)
                val end = now.toLocalDate().plusDays(1).atStartOfDay(now.zone)
                val span = Duration.between(due, end).toMillis().coerceAtLeast(1)
                val elapsed = Duration.between(due, now).toMillis().coerceAtLeast(0).toDouble() / span
                when {
                    secured || streak == 0 -> WidgetVisualState.WAITING
                    elapsed >= URGENCY_STEPS[2] -> WidgetVisualState.CRITICAL
                    elapsed >= URGENCY_STEPS[1] -> WidgetVisualState.LATE
                    elapsed >= URGENCY_STEPS[0] -> WidgetVisualState.EVENING
                    else -> WidgetVisualState.WAITING
                }
            }
            else -> WidgetVisualState.DAY
        }
        // The stronger of the learner's own time and the evening's hours (owner decision 2026-12-24).
        val open = active && streak > 0 && !secured && phase !in RESTING
        val minute = now.hour * 60 + now.minute
        val hours = if (open) EVENING_STAGES.lastOrNull { minute >= it.first }?.second else null
        val raised = hours != null && hours.urgency > own.urgency
        val state = if (raised) hours!! else own
        val age = (personal?.lastObservedStudyAt ?: snapshot?.awaySince)?.let {
            ChronoUnit.DAYS.between(serverInstant(it).atZone(now.zone).toLocalDate(), now.toLocalDate())
        }
        val returning = active && !secured && streak == 0 && (phase in STUDY_PHASES || snapshot?.awaySince != null)
        val returnBand = when {
            !returning || age == null -> 0
            age >= 90 -> 3
            age >= 30 -> 2
            age >= 7 -> 1
            else -> 0
        }
        val special = if (phase == "completed" &&
            (personal?.goalState == "met" || personal?.planCompleted == true) && streak in MILESTONE_DAYS)
            WidgetSpecialState(WidgetSpecialKind.MILESTONE, streak)
            else if (active) serverSpecial(snapshot, secured) else null
        val tier = when { !active || streak == 0 -> 0; streak <= 2 -> 1; streak < 30 -> 2; else -> 3 }
        return WidgetVisual(state, variantFor(state, session.epoch, now.toLocalDate().toString()), special,
            // The evening's hour speaks as a study time that has come.
            if (raised) "study_time_reached" else phase, personal?.reason, tier, secured,
            open && state.urgency >= WidgetVisualState.WAITING.urgency, returnBand,
            scene = if (secured) WidgetScenes.of(now.toLocalDate(), snapshot) else null)
    }

    /**
     * ALR-22: the server's special state. A lost streak is only drawn while
     * today is not yet secured; the first day and a comeback only once it is.
     */
    private fun serverSpecial(snapshot: WidgetSnapshot?, secured: Boolean): WidgetSpecialState? {
        val facts = snapshot ?: return null
        val kind = when (facts.special) {
            "new_user" -> WidgetSpecialKind.NEW_USER
            "comeback" -> WidgetSpecialKind.COMEBACK
            "streak_broken" -> WidgetSpecialKind.STREAK_BROKEN
            else -> return null
        }
        if ((kind == WidgetSpecialKind.STREAK_BROKEN) == secured) return null
        return WidgetSpecialState(kind, facts.specialStreak.coerceAtLeast(0))
    }

    /** Legacy caches lack a confirmed binding and can only render neutral art. */
    fun resolve(snapshot: WidgetSnapshot?, key: String, now: ZonedDateTime): WidgetVisual =
        resolve(WidgetSession(epoch = key, linked = true, snapshot = snapshot), now)

    /**
     * Which drawing of the state to show today.
     *
     * The widget re-renders on every refresh, every clock tick and every
     * launcher restart, so a random pick would make the panda flicker between
     * faces. This hashes instead: one local date plus one state plus one
     * install always lands on the same variant, and the drawing only moves
     * when the state or the day does.
     *
     * [key] is [WidgetSession.epoch] — a UUID this install made for itself on
     * link. No account id ever enters the widget store, and this does not add
     * one.
     */
    fun variantFor(state: WidgetVisualState, key: String, localDate: String): Int =
        (fnv1a("$key|$localDate|${state.name}") % state.variants).toInt()

    /**
     * FNV-1a, 32 bits, written out rather than borrowed.
     *
     * `String.hashCode` is stable on today's JVM but is not promised to be,
     * and a variant that moved after a process restart would look like a bug
     * on someone's home screen.
     */
    private fun fnv1a(value: String): Long {
        var hash = 2_166_136_261L
        for (byte in value.encodeToByteArray()) {
            hash = hash xor (byte.toLong() and 0xFF)
            hash = (hash * 16_777_619L) and 0xFFFFFFFFL
        }
        return hash
    }
}
