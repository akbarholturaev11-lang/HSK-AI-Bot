package com.pomp.hskai.widget

import com.pomp.hskai.core.notify.StreakCountdown
import com.pomp.hskai.core.time.LearnerNow
import java.time.LocalDate

/**
 * Home presence v1: one learner state for the 2x1 and 4x2 streak widgets, the
 * launcher icon and the tap.
 *
 * This is the Android copy of the platform-neutral projection in
 * `app/services/home_presence.py` (contract:
 * `docs/smart-reminders/panda-widgets-icons/HOME_PRESENCE_CONTRACT.md`). It
 * does not decide how the day is going: [WidgetVisualResolver] stays the one
 * engine, and this only maps its result plus the server's streak facts onto
 * stable keys. The frame holds no resource id, intent or account identifier;
 * [HomePresenceResources] maps the keys to Android resources.
 * `HomePresenceGoldenTest` runs the shared cases against this file.
 */
data class PresenceFacts(
    val access: String,
    val state: String,
    val localDate: LocalDate,
    val minute: Int,
    val key: String,
    val streak: Int = 0,
    val xp: Int = 0,
    val secured: Boolean = false,
    val atRisk: Boolean = false,
    val returnBand: Int = 0,
    val special: String? = null,
    val specialDays: Int = 0,
    val freezes: Int = 0,
    val repairUntil: LocalDate? = null,
    val repairStreak: Int = 0,
    val recentDays: List<Pair<LocalDate, String>> = emptyList(),
    val lessonInProgress: Boolean = false,
    val studyMinute: Int? = null,
    val phase: String = "neutral",
    /** The server opens the running clock for this learner tonight, and the time is known exactly. */
    val countdown: Boolean = false,
    /** The ends of the learner's quiet time: only moments at which the look can change. */
    val quietMinutes: List<Int> = emptyList(),
)

data class PresenceText(val key: String, val quantity: Int? = null, val args: List<Int> = emptyList())

data class PresenceDay(val date: LocalDate, val weekday: Int, val kind: String, val today: Boolean)

data class PresenceCard(
    val key: String,
    val pose: String,
    val badge: String?,
    val background: String,
    val flame: String,
    val count: Int?,
    val headline: PresenceText?,
    val line: PresenceText?,
    val calendar: List<PresenceDay>,
)

data class PresenceFrame(
    val version: Int,
    val state: String,
    val small: PresenceCard,
    val medium: PresenceCard,
    val icon: String,
    val action: String,
    /** A clock that runs to local midnight stands in place of the line. */
    val countdown: Boolean,
    val recomputeMinute: Int?,
)

object HomePresence {
    const val VERSION = 1
    private const val DAY_MINUTES = 24 * 60
    /** The last hour before the learner's midnight, when the widgets count down. */
    const val LAST_HOUR_MINUTE = 23 * 60
    /** Yesterday's freeze is told until then; later today's own risk speaks. */
    private const val FREEZE_TOLD_UNTIL = 20 * 60

    /** One drawing of a state; [short] is the 2x1 line where the full one does not fit. */
    data class Look(val pose: String, val line: String, val short: String? = null)

    /** Same order as the reference: a stable hash picks the index. */
    val CATALOG: Map<String, List<Look>> = linkedMapOf(
        "signed_out" to listOf(Look("point", "widget_unlinked")),
        "offline" to listOf(Look("read", "widget_stale")),
        "foundation" to listOf(Look("write", "widget_foundation")),
        "first_lesson" to listOf(Look("wave", "widget_duo_ready")),
        "start" to listOf(Look("point", "widget_duo_lets_practice"), Look("wave", "widget_duo_three_minutes")),
        "streak_broken" to listOf(Look("sad", "widget_duo_streak_broken")),
        "inactive_1" to listOf(Look("wave", "presence_line_hanzi_waiting"),
            Look("sleep", "presence_line_wake_panda"),
            Look("tea", "presence_line_tea_ready")),
        "inactive_2" to listOf(Look("read", "presence_line_one_word"),
            Look("rain", "presence_line_waiting_in_rain"),
            Look("knock", "presence_line_knock")),
        "inactive_3" to listOf(Look("wave", "presence_line_fresh_start"),
            Look("spyglass", "presence_line_looking_for_you"),
            Look("peek", "presence_line_still_here")),
        "repairable" to listOf(Look("mend", "presence_line_repair")),
        "frozen" to listOf(Look("iced", "moments_line_freeze", "presence_line_frozen_short")),
        "lesson_paused" to listOf(Look("read", "presence_line_resume")),
        "calm" to listOf(Look("idle", "widget_duo_practice_time"), Look("read", "widget_duo_ready"),
            Look("think", "widget_duo_three_minutes")),
        "waiting" to listOf(Look("clock", "widget_duo_time_practice"), Look("wave", "widget_duo_lets_practice")),
        "evening" to listOf(Look("bored", "widget_duo_practice_now"), Look("keep", "widget_duo_save_streak")),
        "late" to listOf(Look("alarm", "widget_duo_getting_late"), Look("protect", "widget_duo_dont_break")),
        "final" to listOf(Look("hourglass", "widget_duo_last_chance"), Look("plead", "widget_duo_please_practice")),
        "last_hour" to listOf(Look("last_hour", "streak_countdown_line")),
        "secured" to listOf(Look("complete", "widget_duo_great_job"), Look("laugh", "widget_duo_done_today"),
            Look("cheer", "widget_duo_streak_safe"), Look("hug", "widget_duo_see_tomorrow")),
        "new_streak" to listOf(Look("cheer", "widget_duo_new_user", "presence_line_first_day_short")),
        "comeback" to listOf(Look("cheer", "widget_duo_comeback")),
        "milestone" to listOf(Look("trophy", "widget_duo_milestone")),
    )

    val BACKGROUND: Map<String, String> = linkedMapOf(
        "signed_out" to "ready", "offline" to "ready", "foundation" to "early", "first_lesson" to "ready",
        "start" to "early", "streak_broken" to "away", "inactive_1" to "sleep", "inactive_2" to "away",
        "inactive_3" to "desert", "repairable" to "away", "frozen" to "sleep", "lesson_paused" to "waiting",
        "calm" to "early", "waiting" to "waiting", "evening" to "evening", "late" to "late", "final" to "critical",
        "last_hour" to "last_hour", "secured" to "complete", "new_streak" to "complete", "comeback" to "complete", "milestone" to "complete",
    )

    private val SECURED = setOf("secured", "new_streak", "comeback", "milestone")
    private val COUNTLESS = setOf("signed_out", "offline", "foundation", "first_lesson")
    private val CLOCK = setOf("calm", "waiting", "evening", "late", "final", "lesson_paused", "frozen")
    private val URGENCY = mapOf("MORNING" to "calm", "DAY" to "calm", "WAITING" to "waiting",
        "EVENING" to "evening", "LATE" to "late", "CRITICAL" to "final", "COMPLETED" to "calm")
    private val URGENCY_ICON = mapOf("calm" to "default", "waiting" to "waiting", "evening" to "evening",
        "late" to "at_risk", "final" to "at_risk", "last_hour" to "at_risk")

    /** The urgency states one unfinished day passes through, in clock order (no look repeats along it). */
    val DAY_PATH = listOf("calm", "waiting", "evening", "late", "final")

    /** A living streak that has no lesson today, and a learner who did not ask to be left alone. */
    private fun streakOpen(facts: PresenceFacts): Boolean = facts.access == "active" && facts.streak > 0 &&
        !facts.secured && facts.phase !in WidgetVisualResolver.RESTING

    /**
     * A streak that midnight breaks, and a clock that may run for it: the same
     * condition as the reminder card. A rest or quiet time is never interrupted.
     */
    fun endsTonight(facts: PresenceFacts): Boolean = streakOpen(facts) && facts.countdown && facts.freezes <= 0

    fun state(facts: PresenceFacts): String = when {
        facts.access == "unlinked" -> "signed_out"
        facts.access == "stale" -> "offline"
        facts.access == "foundation" -> "foundation"
        facts.xp <= 0 && facts.streak <= 0 && !facts.secured -> "first_lesson"
        facts.secured -> when (facts.special) {
            "milestone" -> "milestone"
            "comeback" -> "comeback"
            "new_user" -> "new_streak"
            else -> "secured"
        }
        endsTonight(facts) && facts.minute >= LAST_HOUR_MINUTE -> "last_hour"
        facts.repairUntil != null && !facts.repairUntil.isBefore(facts.localDate) -> "repairable"
        facts.lessonInProgress && facts.returnBand <= 0 -> "lesson_paused"
        facts.streak > 0 && yesterday(facts) == "freeze" &&
            (facts.minute < FREEZE_TOLD_UNTIL || urgency(facts) == "calm") -> "frozen"
        facts.streak <= 0 -> when {
            facts.returnBand >= 1 -> "inactive_${minOf(3, facts.returnBand)}"
            facts.special == "streak_broken" -> "streak_broken"
            else -> "start"
        }
        else -> urgency(facts)
    }

    /** The stronger of the engine's personal step and the evening's own hours. */
    private fun urgency(facts: PresenceFacts): String {
        val own = URGENCY[facts.state] ?: "calm"
        if (!streakOpen(facts)) return own
        val hours = WidgetVisualResolver.EVENING_STAGES.lastOrNull { facts.minute >= it.first } ?: return own
        return maxOf(own, URGENCY.getValue(hours.second.name), compareBy(DAY_PATH::indexOf))
    }

    private fun yesterday(facts: PresenceFacts): String? =
        facts.recentDays.firstOrNull { it.first == facts.localDate.minusDays(1) }?.second

    fun icon(state: String, facts: PresenceFacts): String = when {
        state == "frozen" -> "frozen"
        state == "repairable" -> "repair"
        state.startsWith("inactive_") -> state
        state == "lesson_paused" -> if (facts.streak > 0)
            URGENCY_ICON[urgency(facts)] ?: "default" else "default"
        else -> URGENCY_ICON[state] ?: "default"
    }

    fun action(state: String, facts: PresenceFacts): String = when (state) {
        "signed_out" -> "sign_in"
        "last_hour" -> if (facts.lessonInProgress) "resume_lesson" else "open_lesson"
        "foundation" -> "start_foundation"
        "lesson_paused" -> "resume_lesson"
        in SECURED, "offline", "repairable" -> "open_course"
        else -> "open_lesson"
    }

    private fun flame(state: String, facts: PresenceFacts): String = when {
        state in COUNTLESS -> "none"
        state in SECURED -> "lit"
        state == "frozen" -> "frozen"
        state == "last_hour" || facts.streak > 0 &&
            (facts.atRisk || streakOpen(facts) && urgency(facts) != "calm") -> "risk"
        else -> "calm"
    }

    fun calendar(facts: PresenceFacts): List<PresenceDay> {
        val known = facts.recentDays.filter { it.second in setOf("studied", "freeze", "repair", "none") }.toMap()
        return (4 downTo 0).map { back ->
            val day = facts.localDate.minusDays(back.toLong())
            var kind = known[day] ?: "none"
            if (back == 0) kind = if (facts.secured) "studied" else if (kind == "studied") "none" else kind
            PresenceDay(day, day.dayOfWeek.value, kind, back == 0)
        }
    }

    fun recomputeMinute(state: String, facts: PresenceFacts): Int? {
        val due = facts.studyMinute?.takeIf { state in CLOCK && facts.access == "active" && it in 0 until DAY_MINUTES }
        val marks = (if (streakOpen(facts)) WidgetVisualResolver.EVENING_STAGES.map { it.first } else emptyList()) +
            (if (facts.access == "active" && facts.streak > 0 && !facts.secured) facts.quietMinutes else emptyList()) +
            (due?.let { listOf(it) + WidgetVisualResolver.URGENCY_STEPS.map { step -> it + ceil((DAY_MINUTES - it) * step) } }.orEmpty())
        return marks.filter { facts.minute < it && it < DAY_MINUTES }.minOrNull()
    }

    private fun ceil(value: Double): Int {
        val whole = value.toInt()
        return if (whole >= value) whole else whole + 1
    }

    fun project(facts: PresenceFacts): PresenceFrame {
        val state = state(facts)
        val looks = CATALOG.getValue(state)
        val index = pick(facts.key, facts.localDate, state)
        val look = looks[index]
        val showsCount = state !in COUNTLESS && (facts.streak > 0 || facts.secured)
        val count = if (showsCount) facts.streak.coerceAtLeast(0) else null
        val badge = if (state == "frozen") "snow" else null
        val said = PresenceText(look.line, args = if (state == "repairable") listOf(facts.repairStreak.coerceAtLeast(0))
            else emptyList())
        val smallSaid = look.short?.let { said.copy(key = it) } ?: said
        val headline = if (count != null) PresenceText("presence_streak_days", quantity = count) else said
        val line = if (count != null) said else null
        val flame = if (count != null) flame(state, facts) else "none"
        val background = BACKGROUND.getValue(state)
        return PresenceFrame(
            version = VERSION,
            state = state,
            small = PresenceCard("small.$state.$index", look.pose, badge, background, flame, count,
                headline = null, line = smallSaid, calendar = emptyList()),
            medium = PresenceCard("medium.$state.$index", look.pose, badge, background, flame, count,
                headline = headline, line = line, calendar = if (count != null) calendar(facts) else emptyList()),
            icon = icon(state, facts),
            action = action(state, facts),
            countdown = state == "last_hour",
            recomputeMinute = recomputeMinute(state, facts),
        )
    }

    /**
     * The look index of one state for one learner and day. A stable hash picks
     * where to start; along [DAY_PATH] a look whose pose or line an earlier
     * state of the same day showed is skipped. No memory is needed: the earlier
     * choices are the same pure function of key, day and state.
     */
    fun pick(key: String, localDate: LocalDate, state: String): Int {
        fun hashed(name: String) = (fnv1a("$key|$localDate|$name") % CATALOG.getValue(name).size).toInt()
        if (state !in DAY_PATH) return hashed(state)
        val shown = mutableSetOf<String>()
        for (name in DAY_PATH) {
            val pool = CATALOG.getValue(name)
            val start = hashed(name)
            val index = pool.indices.map { (start + it) % pool.size }
                .firstOrNull { pool[it].pose !in shown && pool[it].line !in shown } ?: start
            if (name == state) return index
            shown += pool[index].pose
            shown += pool[index].line
        }
        error(state)
    }

    /** The engine's stable hash, over UTF-8 (matches the reference). */
    fun fnv1a(value: String): Long {
        var hash = 2_166_136_261L
        for (byte in value.encodeToByteArray()) {
            hash = hash xor (byte.toLong() and 0xFF)
            hash = (hash * 16_777_619L) and 0xFFFFFFFFL
        }
        return hash
    }

    /** The whole chain for one moment: the last answer as it stands [now], the engine, the frame. */
    fun frame(session: WidgetSession, now: LearnerNow, lessonInProgress: Boolean): PresenceFrame {
        val today = session.on(now.at)
        return project(facts(today, WidgetStateResolver.resolve(today, now.at), WidgetVisualResolver.resolve(today, now.at),
            now, lessonInProgress))
    }

    /**
     * Platform adapter: the fenced session and the one engine's result, as facts.
     *
     * [lessonInProgress] is the lesson resume point of the current lesson,
     * which this install already keeps; nothing here reads an account id.
     */
    fun facts(
        session: WidgetSession,
        access: WidgetAccess,
        visual: WidgetVisual,
        moment: LearnerNow,
        lessonInProgress: Boolean,
    ): PresenceFacts {
        val now = moment.at
        val snapshot = session.snapshot
        val active = access == WidgetAccess.ACTIVE
        val personal = if (active) WidgetPersonalContext.today(session, now) else null
        val studyMinute = personal?.takeIf { it.phaseAt(now, snapshot?.rest) in STUDY_PHASES }
            ?.timeLocal?.let { runCatching { java.time.LocalTime.parse(it) }.getOrNull() }
            ?.let { it.hour * 60 + it.minute }
        return PresenceFacts(
            access = when (access) {
                WidgetAccess.UNLINKED -> "unlinked"
                WidgetAccess.STALE -> "stale"
                WidgetAccess.FOUNDATION -> "foundation"
                WidgetAccess.ACTIVE -> "active"
            },
            state = visual.state.name,
            localDate = now.toLocalDate(),
            minute = now.hour * 60 + now.minute,
            key = session.epoch,
            streak = if (active) snapshot?.streak?.coerceAtLeast(0) ?: 0 else 0,
            xp = if (active) snapshot?.xp?.coerceAtLeast(0) ?: 0 else 0,
            secured = active && visual.streakSecured,
            atRisk = active && visual.streakAtRisk,
            returnBand = if (active) visual.returnBand else 0,
            special = if (active) when (visual.special?.kind) {
                WidgetSpecialKind.MILESTONE -> "milestone"
                WidgetSpecialKind.STREAK_BROKEN -> "streak_broken"
                WidgetSpecialKind.COMEBACK -> "comeback"
                WidgetSpecialKind.NEW_USER -> "new_user"
                else -> null
            } else null,
            specialDays = if (active) visual.special?.days ?: 0 else 0,
            freezes = if (active) snapshot?.freezes ?: 0 else 0,
            repairUntil = if (active) snapshot?.repairUntil?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
                else null,
            repairStreak = if (active) snapshot?.repairStreak ?: 0 else 0,
            recentDays = if (active) snapshot?.recentDays.orEmpty().mapNotNull { day ->
                runCatching { LocalDate.parse(day.date) to day.kind }.getOrNull()
            } else emptyList(),
            lessonInProgress = active && lessonInProgress,
            studyMinute = studyMinute,
            phase = visual.personalPhase ?: "neutral",
            countdown = active && StreakCountdown.tonight(session, moment) == StreakCountdown.Tonight.RUNS,
            quietMinutes = if (active) snapshot?.rest?.minutes.orEmpty() else emptyList(),
        )
    }
}
