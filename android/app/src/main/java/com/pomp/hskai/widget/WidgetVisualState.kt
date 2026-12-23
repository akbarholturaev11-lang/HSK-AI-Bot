package com.pomp.hskai.widget

import java.time.ZonedDateTime
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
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
    /** Set only from a fresh, bound server projection; legacy visual callers keep atlas poses. */
    val looksUnlocked: Int? = null,
)

/** Personal semantics come only from the current authenticated shared projection. */
object WidgetVisualResolver {
    val MILESTONE_DAYS = listOf(7, 30, 50, 100, 365)

    /**
     * Inside "study time reached": the fractions of the span from the personal
     * study minute to midnight where WAITING becomes EVENING, LATE, CRITICAL.
     * Home presence (`app/services/home_presence.py`) schedules its redraws on
     * the same steps; tests/test_home_presence.py pins the two together.
     */
    val URGENCY_STEPS = listOf(0.33, 0.66, 0.85)

    fun resolve(session: WidgetSession, now: ZonedDateTime = ZonedDateTime.now()): WidgetVisual {
        val access = WidgetStateResolver.resolve(session, now)
        val personal = WidgetPersonalContext.current(session, now)
            ?.takeIf { access == WidgetAccess.ACTIVE || it.phase in setOf("neutral","quiet","paused","unavailable") }
        val phase = personal?.phase ?: "neutral"
        val active = access == WidgetAccess.ACTIVE && personal != null
        val streak = session.snapshot?.streak?.coerceAtLeast(0) ?: 0
        val secured = active && (session.snapshot?.streakRecordedToday == true ||
            personal!!.verifiedTodayXp?.let { it > 0 } == true ||
            phase == "completed" && personal.reason != "course_completed")
        val state = when (phase) {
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
        val age = personal?.lastObservedStudyAt?.let {
            ChronoUnit.DAYS.between(Instant.parse(it).atZone(now.zone).toLocalDate(), now.toLocalDate())
        }
        val returning = active && !secured && streak == 0 && phase in setOf("before_study", "study_time_reached")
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
            else if (active) serverSpecial(session.snapshot, secured) else null
        val tier = when { !active || streak == 0 -> 0; streak <= 2 -> 1; streak < 30 -> 2; else -> 3 }
        return WidgetVisual(state, lookFor(state, session.epoch, now.toLocalDate(), session.snapshot), special,
            phase, personal?.reason, tier, secured,
            active && streak > 0 && !secured && phase == "study_time_reached", returnBand,
            looksUnlocked = session.snapshot?.looksUnlocked?.takeIf { active })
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

    /**
     * ALR-22: which drawing of [state] to show. Only looks the server counts
     * as unlocked are in play; the newest one is featured on the day it was
     * unlocked and the next whenever the widget is in its state. Without the
     * server's count every drawing stays in play, exactly as [variantFor].
     */
    fun lookFor(state: WidgetVisualState, key: String, day: LocalDate, snapshot: WidgetSnapshot?): Int {
        val unlocked = snapshot?.looksUnlocked
        val newest = WidgetArt.newestLook(unlocked)
        val newestDay = snapshot?.newestLookDay?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
        if (newest != null && newest.first == state && newestDay != null &&
            (newestDay == day || newestDay == day.minusDays(1))) return newest.second
        val pool = WidgetArt.unlockedVariants(state, unlocked)
        return pool[(fnv1a("$key|$day|${state.name}") % pool.size).toInt()]
    }

    /** Legacy caches lack a confirmed binding and can only render neutral art. */
    fun resolve(snapshot: WidgetSnapshot?, key: String, now: ZonedDateTime = ZonedDateTime.now()): WidgetVisual =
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
