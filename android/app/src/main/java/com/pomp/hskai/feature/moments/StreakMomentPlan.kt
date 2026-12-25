package com.pomp.hskai.feature.moments

import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.StreakEarnbackDto
import com.pomp.hskai.data.api.StreakJourneyDto
import com.pomp.hskai.data.api.StreakRepairDto
import com.pomp.hskai.data.api.StudyTimeOfferDto
import com.pomp.hskai.feature.profile.WeekMeta
import com.pomp.hskai.feature.profile.weekCalendarMeta
import com.pomp.hskai.feature.studytime.StudyTimes

/**
 * Which streak moment Android draws, decided the way
 * `app/static/course_v3_data/course-moments.js` decides it for the Telegram
 * Mini App and the iPhone PWA (ALR-15/16/16b/17/18).
 *
 * The server decides the ignition (`course_moments.pending_moment`); the
 * client only draws it, once. Every other day the streak grows uses the same
 * layout, already lit, and reports nothing. Every number comes from the
 * server's own snapshot: the day count, the week, the goal XP and the days a
 * freeze kept (ALR-05).
 */
internal data class StreakMoment(
    val kind: Kind,
    /** The server's once-only key (`ignite:YYYY-MM-DD`); null for a daily moment. */
    val key: String?,
    val trigger: String?,
    val askGoal: Boolean,
    /** The streak goal the learner already has, when it is one of [StreakMoments.GOALS]. */
    val goalCurrent: Int?,
    /** XP the server credits on reaching each goal (`course_moments.GOAL_XP`). */
    val goalXp: Map<Int, Int>,
    val from: Int,
    val to: Int,
    val week: WeekMeta,
    /** ALR-18: the goal XP credited today (`goal_reached` only). */
    val xp: Int = 0,
    /** The goals the goal step offers: all four, or only larger ones after a goal is reached. */
    val goalChoices: List<Int> = StreakMoments.GOALS,
    /** ALR-05: this week's ISO dates a freeze or a repair kept, drawn in ice. */
    val iceDays: Set<String> = emptySet(),
    /** ALR-05: the completion earned a freeze («+1 muzlatish»). */
    val freezeEarned: Boolean = false,
    /** ALR-31: the ignition may name tomorrow's study time and offer another one. */
    val studyTime: StudyTimeOfferDto? = null,
    /** The streak journey is open for this learner: a reached goal renews the flame with a swipe. */
    val journey: Boolean = false,
    /** ALR-33: the lost streak and how it is being won back (`EARNBACK` and `EARNBACK_DONE`). */
    val earnback: StreakEarnbackDto? = null,
    /** ALR-33: this week's missed days that the lessons gave back (`EARNBACK_DONE`). */
    val returned: Set<String> = emptySet(),
    /** What follows this screen: the way back comes after the day's own moment. */
    val after: StreakMoment? = null,
) {
    enum class Kind { IGNITE, DAILY, GOAL_REACHED, RECORD, FREEZE_USED, EARNBACK, EARNBACK_DONE }

    val isIgnite: Boolean get() = kind == Kind.IGNITE
}

/** The panda's line; each maps to one `moments_line_*` string. */
internal enum class MomentLine { FIRST, RESTART, COMEBACK, D2, D0, D1, D2B, D3, REACHED, RECORD, FREEZE }

/** Which `hsk_course_streak_display_*` form labels the count. */
internal enum class DayForm { ONE, FEW, MANY }

internal object StreakMoments {
    val GOALS = listOf(7, 14, 30, 50)

    /** The goals go on after 50 days for a learner with the streak journey (`course_moments.GOAL_LADDER`). */
    val LADDER = GOALS + listOf(75, 100, 150, 200, 250, 300, 365)

    /** The flame has the colour of the last goal behind the learner; null before the first one. */
    fun stage(streak: Int): Int? = LADDER.lastOrNull { it <= streak }

    /** Each step of the ladder before [stage]; null stands for the first, unnamed flame. */
    fun stageBefore(stage: Int?): Int? = LADDER.getOrNull(LADDER.indexOf(stage) - 1)

    /** How far a swipe must travel up before the flame lights (`SWIPE_PX`). */
    const val SWIPE_DP = 56

    /** Letter-by-letter typing speed of the panda's line (`TYPE_MS`). */
    const val TYPE_MS = 42L

    /** The room in dp the lit first day needs: words, week and buttons, the time line, and larger letters. */
    fun litHeight(fontScale: Float, timed: Boolean): Float =
        576f + (if (timed) 48f else 0f) + 170f * (fontScale - 1f).coerceIn(0f, 1f)

    /** The flame's size on a screen with [room] dp where [needed] are wanted. */
    fun flameScale(room: Float, needed: Float): Float = ((220f - (needed - room)) / 196f).coerceIn(0.4f, 1f)

    private val KEY = Regex("""^ignite:\d{4}-\d{2}-\d{2}$""")
    private val MILESTONE_KEY = Regex("""^(goal-reached|record):\d{4}-\d{2}-\d{2}:\d{1,4}$""")
    private val FREEZE_KEY = Regex("""^freeze-used:\d{4}-\d{2}-\d{2}$""")
    private val WON_KEY = Regex("""^earnback-done:\d{4}-\d{2}-\d{2}$""")
    private val COMEBACK_KEY = Regex("""^comeback:\d{4}-\d{2}-\d{2}$""")
    private val ISO_DAY = Regex("""^\d{4}-\d{2}-\d{2}$""")

    /** The web module's `valid()`: only an ignition with a well-formed key is drawn. */
    fun valid(moment: CourseMomentDto?): Boolean =
        moment != null && moment.kind == "ignite" && KEY.matches(moment.key)

    /** The web module's `validMilestone()`: ALR-18 goal reached or a new record. */
    fun validMilestone(moment: CourseMomentDto?): Boolean =
        moment != null && (moment.kind == "goal_reached" || moment.kind == "record") &&
            MILESTONE_KEY.matches(moment.key) && moment.streak > 0

    /** The web module's `validFreeze()`: ALR-05, a freeze kept the streak. */
    fun validFreeze(moment: CourseMomentDto?): Boolean =
        moment != null && moment.kind == "freeze_used" && FREEZE_KEY.matches(moment.key) && moment.streak > 0

    /** The web module's `validWon()`: ALR-33, a lost streak was won back. */
    fun validWon(moment: CourseMomentDto?): Boolean =
        moment != null && moment.kind == "earnback_done" && WON_KEY.matches(moment.key) && moment.streak > 0

    /** ALR-35: the greeting of the course home on the day of a return, before its first lesson. */
    fun validComeback(moment: CourseMomentDto?, journey: StreakJourneyDto?): Boolean =
        moment != null && moment.kind == "comeback" && COMEBACK_KEY.matches(moment.key) &&
            journey?.boost != null && journey.boost.secondsLeft == null

    /** The way back is open and at least one lesson counted. */
    fun validEarnback(offer: StreakEarnbackDto?): Boolean =
        offer != null && offer.lost > 0 && offer.done in 1 until offer.need && offer.daysLeft > 0

    /** The web module's `validRepair()`: a Pro repair the server offers, with its last day. */
    fun validRepair(offer: StreakRepairDto?): Boolean =
        offer != null && offer.streak > 0 && ISO_DAY.matches(offer.until.orEmpty())

    /** The web module's `iceDays()`: only well-formed dates the server sent. */
    fun iceDays(days: List<String>?): Set<String> = days.orEmpty().filter { ISO_DAY.matches(it) }.toSet()

    /**
     * After a lesson or practice round: the ignition when the server has one
     * pending and the streak is at 1 (`takeOver`), otherwise the daily moment
     * on a day the completion extended the streak (`daily`), otherwise none.
     */
    fun afterCompletion(
        gamification: CourseGamificationDto,
        duplicate: Boolean,
        handled: Set<String> = MomentLedger.keys(),
    ): StreakMoment? {
        val week = weekCalendarMeta(
            weekStart = gamification.weekStart,
            activityDates = gamification.weekActivityDates.takeIf { it.isNotEmpty() },
            localDate = gamification.localDate,
        )
        val ice = iceDays(gamification.streakFreezes?.days)
        val journey = gamification.streakJourney
        // ALR-33: after a lesson that counted, how much is left until the lost streak is back.
        val earned = gamification.freezeEarned == 1
        val way = journey?.earnback?.takeIf { journey.counted && !duplicate && !gamification.duplicate && validEarnback(it) }
            ?.let { earnback(it, gamification.streak, week, ice) }
        if (gamification.streak == 1) {
            ignite(gamification.moment, week, handled)
                ?.let { return it.copy(iceDays = ice, freezeEarned = earned && !duplicate, after = way) }
        }
        if (duplicate || gamification.duplicate || gamification.streak <= 0) return null
        val n = gamification.streak
        // The lesson that won the streak back, on a new day or later on the same one.
        if (journey != null) won(gamification.moment, week, handled, gamification.previousStreak)?.takeIf { it.to == n }
            ?.let { return it.copy(iceDays = ice, freezeEarned = earned) }
        if (!gamification.streakUpdated) return way
        // ALR-18: the day the goal is reached or a record is set replaces the day's line.
        milestone(gamification.moment, week, handled, journey != null)?.takeIf { it.to == n }
            ?.let { return it.copy(iceDays = ice, freezeEarned = earned, after = way) }
        // ALR-05: the day a freeze kept the streak replaces the day's line.
        freeze(gamification.moment, week, handled)?.takeIf { it.to == n }
            ?.let { return it.copy(iceDays = ice, freezeEarned = earned, after = way) }
        if (way != null) return way
        return StreakMoment(
            kind = StreakMoment.Kind.DAILY,
            key = null,
            trigger = null,
            askGoal = false,
            goalCurrent = null,
            goalXp = emptyMap(),
            from = (n - 1).coerceAtLeast(0),
            to = n,
            week = week,
            iceDays = ice,
            freezeEarned = earned,
        )
    }

    /**
     * Course home, idle only (`home()`): a streak started elsewhere — in the
     * bot, by voice or on another device — is still marked once.
     */
    fun idle(
        moment: CourseMomentDto?,
        weekStart: String?,
        activityDates: List<String>,
        localDate: String?,
        handled: Set<String> = MomentLedger.keys(),
        keptDays: List<String> = emptyList(),
        journey: StreakJourneyDto? = null,
    ): StreakMoment? {
        val week = weekCalendarMeta(weekStart, activityDates.takeIf { it.isNotEmpty() }, localDate)
        val ice = iceDays(keptDays)
        return (
            ignite(moment, week, handled) ?: milestone(moment, week, handled, journey != null)
                ?: freeze(moment, week, handled)
                ?: if (journey != null) won(moment, week, handled, 0) else null
            )?.copy(iceDays = ice)
    }

    private fun earnback(offer: StreakEarnbackDto, streak: Int, week: WeekMeta, ice: Set<String>) = StreakMoment(
        kind = StreakMoment.Kind.EARNBACK,
        key = null,
        trigger = null,
        askGoal = false,
        goalCurrent = null,
        goalXp = emptyMap(),
        from = streak,
        to = offer.lost,
        week = week,
        iceDays = ice,
        journey = true,
        earnback = offer,
    )

    private fun won(moment: CourseMomentDto?, week: WeekMeta, handled: Set<String>, previous: Int): StreakMoment? {
        if (moment == null || !validWon(moment) || moment.key in handled) return null
        val n = moment.streak
        return StreakMoment(
            kind = StreakMoment.Kind.EARNBACK_DONE,
            key = moment.key,
            trigger = null,
            askGoal = false,
            goalCurrent = null,
            goalXp = emptyMap(),
            from = previous.takeIf { it in 1 until n } ?: (n - moment.lost).coerceIn(0, n),
            to = n,
            week = week,
            journey = true,
            returned = iceDays(moment.returned),
        )
    }

    private fun freeze(moment: CourseMomentDto?, week: WeekMeta, handled: Set<String>): StreakMoment? {
        if (moment == null || !validFreeze(moment) || moment.key in handled) return null
        val n = moment.streak
        return StreakMoment(
            kind = StreakMoment.Kind.FREEZE_USED,
            key = moment.key,
            trigger = null,
            askGoal = false,
            goalCurrent = null,
            goalXp = emptyMap(),
            from = (n - 1).coerceAtLeast(0),
            to = n,
            week = week,
        )
    }

    private fun milestone(moment: CourseMomentDto?, week: WeekMeta, handled: Set<String>, journey: Boolean): StreakMoment? {
        if (moment == null || !validMilestone(moment) || moment.key in handled) return null
        val reached = moment.kind == "goal_reached"
        val ladder = if (journey) LADDER else GOALS
        val choices = if (reached) ladder.filter { it in moment.nextChoices } else emptyList()
        val n = moment.streak
        return StreakMoment(
            kind = if (reached) StreakMoment.Kind.GOAL_REACHED else StreakMoment.Kind.RECORD,
            key = moment.key,
            trigger = null,
            askGoal = choices.isNotEmpty(),
            goalCurrent = moment.goal?.current?.takeIf { it in choices },
            goalXp = moment.goal?.xp.orEmpty()
                .mapNotNull { (days, xp) -> days.toIntOrNull()?.takeIf { it in choices && xp > 0 }?.let { it to xp } }
                .toMap(),
            from = (n - 1).coerceAtLeast(0),
            to = n,
            week = week,
            xp = if (reached) moment.xp.coerceAtLeast(0) else 0,
            goalChoices = choices,
            journey = journey && stage(n) != null,
        )
    }

    private fun ignite(moment: CourseMomentDto?, week: WeekMeta, handled: Set<String>): StreakMoment? {
        if (moment == null || !valid(moment) || moment.key in handled) return null
        val goal = moment.goal
        return StreakMoment(
            kind = StreakMoment.Kind.IGNITE,
            key = moment.key,
            trigger = moment.trigger,
            askGoal = moment.askGoal,
            goalCurrent = goal?.current?.takeIf { it in GOALS },
            // With the streak journey the server asks a new streak for three goals, not four.
            goalChoices = GOALS.filter { it in goal?.choices.orEmpty() }.ifEmpty { GOALS },
            goalXp = goal?.xp.orEmpty()
                .mapNotNull { (days, xp) -> days.toIntOrNull()?.takeIf { it in GOALS && xp > 0 }?.let { it to xp } }
                .toMap(),
            from = 0,
            to = 1,
            week = week,
            studyTime = moment.studyTime?.let { StudyTimeOfferDto(StudyTimes.clock(it.time)) },
        )
    }

    /**
     * The very first finished lesson of a learner, by the server's own word.
     * It ends with the day-1 streak alone: no widget offer until the next one.
     */
    fun isFirstStudy(gamification: CourseGamificationDto): Boolean =
        gamification.streakUpdated && !gamification.duplicate &&
            valid(gamification.moment) && gamification.moment?.trigger == "first"

    /** The ignition's line: what started this streak. */
    fun igniteLine(trigger: String?): MomentLine = when (trigger) {
        "restart" -> MomentLine.RESTART
        "comeback" -> MomentLine.COMEBACK
        else -> MomentLine.FIRST
    }

    /** `dailyLine()`: day 1, day 2, then four lines in rotation. */
    fun dailyLine(n: Int): MomentLine = when {
        n <= 1 -> MomentLine.FIRST
        n == 2 -> MomentLine.D2
        else -> listOf(MomentLine.D0, MomentLine.D1, MomentLine.D2B, MomentLine.D3)[n % 4]
    }

    fun line(moment: StreakMoment): MomentLine = when (moment.kind) {
        StreakMoment.Kind.IGNITE -> igniteLine(moment.trigger)
        StreakMoment.Kind.GOAL_REACHED -> MomentLine.REACHED
        StreakMoment.Kind.RECORD -> MomentLine.RECORD
        StreakMoment.Kind.FREEZE_USED -> MomentLine.FREEZE
        StreakMoment.Kind.DAILY -> dailyLine(moment.to)
        // These two speak in the Panda's bubble (StreakJourneyScenes).
        StreakMoment.Kind.EARNBACK, StreakMoment.Kind.EARNBACK_DONE -> MomentLine.COMEBACK
    }

    /**
     * `dayLabel()`: the Russian plural rule. Uzbek and Tajik give the same
     * word for every form, so the rule is safe to apply in every language.
     */
    fun dayForm(n: Int): DayForm = when {
        n % 10 == 1 && n % 100 != 11 -> DayForm.ONE
        n % 10 in 2..4 && (n % 100 < 10 || n % 100 >= 20) -> DayForm.FEW
        else -> DayForm.MANY
    }

    /** The bottom button reads "See you tomorrow" on day 1 and "I'll be back" after it. */
    fun saysTomorrow(moment: StreakMoment): Boolean = moment.to <= 1

    /** `https://t.me/<bot>` when the server named a valid bot, else nothing. */
    fun shareUrl(botUsername: String?): String? =
        botUsername?.trim()?.removePrefix("@")
            ?.takeIf { Regex("^[A-Za-z0-9_]{5,32}$").matches(it) }
            ?.let { "https://t.me/$it" }

    /** The title template marks its highlighted part with [brackets]. */
    fun splitHighlight(text: String): Triple<String, String, String> {
        val open = text.indexOf('[')
        val close = text.indexOf(']', startIndex = open + 1)
        if (open < 0 || close < 0) return Triple(text, "", "")
        return Triple(text.substring(0, open), text.substring(open + 1, close), text.substring(close + 1))
    }
}

/**
 * Keys this process has already drawn, like the page's session storage: the
 * server forgets a moment once it hears "shown", and this keeps a slow report
 * or a recomposition from drawing it twice in the meantime.
 */
internal object MomentLedger {
    private val handled = LinkedHashSet<String>()

    @Synchronized
    fun keys(): Set<String> = handled.toSet()

    @Synchronized
    fun mark(key: String) {
        handled.remove(key)
        handled.add(key)
        while (handled.size > 10) handled.remove(handled.first())
    }

    @Synchronized
    fun clearSession() = handled.clear()

    internal fun clearForTest() = clearSession()
}
