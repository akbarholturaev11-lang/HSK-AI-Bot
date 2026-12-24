package com.pomp.hskai.feature.moments

import com.pomp.hskai.data.api.StreakBoostDto
import com.pomp.hskai.data.api.StreakCoveredDto
import com.pomp.hskai.data.api.StreakMonthDto
import com.pomp.hskai.domain.model.CourseProgress
import java.time.LocalDate
import java.time.YearMonth

internal enum class StreakDay { NONE, STUDIED, FROZEN, RETURNED }

/** One day of the calendar; [starts] and [ends] are the round edges of its band. */
internal data class StreakCell(
    val date: LocalDate,
    val kind: StreakDay,
    val starts: Boolean,
    val ends: Boolean,
    val today: Boolean,
    val future: Boolean,
) {
    val inRun: Boolean get() = kind != StreakDay.NONE
}

/** What the streak window draws, decided as `calendar()` in course-streak.js decides it. */
internal object StreakMonthPlan {
    fun today(progress: CourseProgress): LocalDate =
        runCatching { LocalDate.parse(progress.localDate) }.getOrNull() ?: LocalDate.now()

    fun studiedToday(progress: CourseProgress): Boolean = "${today(progress)}" in progress.weekActivityDates

    /** This week is on the map already, so the window never opens empty. */
    fun known(month: YearMonth, progress: CourseProgress) = StreakMonthDto(
        month = "$month", today = "${today(progress)}", firstMonth = "$month",
        studied = progress.weekActivityDates,
        covered = progress.streakFreezes?.days.orEmpty().map { StreakCoveredDto(it, "freeze") },
    )

    /** Monday first; null is the room before the first day. */
    fun cells(month: YearMonth, data: StreakMonthDto, today: LocalDate, studiedToday: Boolean): List<StreakCell?> {
        val kinds = HashMap<String, StreakDay>()
        data.covered.forEach { kinds[it.date] = if (it.kind == "freeze") StreakDay.FROZEN else StreakDay.RETURNED }
        data.studied.forEach { kinds[it] = StreakDay.STUDIED }
        if (studiedToday) kinds["$today"] = StreakDay.STUDIED
        val first = month.atDay(1)
        return List(first.dayOfWeek.value - 1) { null } + (1..month.lengthOfMonth()).map { day ->
            val date = month.atDay(day)
            val kind = kinds["$date"] ?: StreakDay.NONE
            val run = kind != StreakDay.NONE
            StreakCell(
                date = date,
                kind = kind,
                starts = run && (date.dayOfWeek.value == 1 || day == 1 || "${date.minusDays(1)}" !in kinds),
                ends = run && (date.dayOfWeek.value == 7 || day == month.lengthOfMonth() || "${date.plusDays(1)}" !in kinds),
                today = date == today,
                future = date > today,
            )
        }
    }

    /**
     * Whole seconds of the double XP that are left. A saved map keeps the
     * seconds of the day it was read, so the moment it ends decides.
     */
    fun boostLeft(boost: StreakBoostDto?, nowMillis: Long): Int {
        val whole = boost?.secondsLeft ?: return 0
        val until = boost.untilMs ?: return 0
        return ((until - nowMillis) / 1000).coerceIn(0, whole.toLong()).toInt()
    }
}
