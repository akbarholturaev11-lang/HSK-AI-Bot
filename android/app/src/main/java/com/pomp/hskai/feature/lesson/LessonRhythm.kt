package com.pomp.hskai.feature.lesson

import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.data.api.CourseRunReportDto
import com.pomp.hskai.domain.model.CourseLesson
import com.pomp.hskai.domain.model.CourseMap
import com.pomp.hskai.domain.model.LessonStatus
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import kotlin.math.ceil

/** What a lesson starts with, read from the course map; null without the shared card shell. */
data class RhythmStart(
    /** Today's run, left by the day's earlier lessons. */
    val run: Int = 0,
    /** The learner's longest run so far. */
    val best: Int = 0,
    /** A new learner's first lessons, and the first lesson after a long break. */
    val calm: Boolean = false,
    /** The lesson counts for the server's run: not a repeat of a finished one. */
    val saved: Boolean = false,
    /** The Panda card in the middle, switched off in the lesson settings. */
    val half: Boolean = true,
    /** The learner has said lately that this phone has no pinyin keyboard. */
    val noPinyinKeyboard: Boolean = false,
) {
    companion object {
        private const val FIRST_LESSONS = 3
        private const val LONG_BREAK_DAYS = 8

        fun of(map: CourseMap?, lesson: CourseLesson, today: LocalDate, half: Boolean, noPinyinKeyboard: Boolean = false): RhythmStart? {
            if (map == null || !map.cardShell) return null
            val progress = map.progress
            val done = lesson.status == LessonStatus.DONE
            val fresh = map.run != null && !done
            val local = progress.localDate.day()
            val last = progress.lastActivityDate.day()
            val idle = if (local != null && last != null) ChronoUnit.DAYS.between(last, local) - 1 else 0
            return RhythmStart(
                run = if (fresh && local == today) map.run?.n ?: 0 else 0,
                best = if (fresh) map.run?.best ?: 0 else 0,
                calm = !done && (progress.completedLessons < FIRST_LESSONS || idle >= LONG_BREAK_DAYS),
                saved = fresh,
                half = half,
                noPinyinKeyboard = noPinyinKeyboard,
            )
        }

        private fun String?.day(): LocalDate? = this?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
    }
}

/** What one answer shows: at most one beat or one extra line. */
data class RhythmCue(val beat: Int = 0, val record: Boolean = false, val lost: Int = 0, val calm: Boolean = false)

/**
 * The rhythm of a lesson in the shared card shell, the native twin of
 * `hsk-lesson-rhythm.js`: a line for every fifth correct answer in a row, a bar
 * that warms with the run, one quiet line when a long run breaks, one calm line
 * on a new learner's first mistake, one Panda card in the middle and the real
 * minutes left.
 *
 * It only counts. Grading, XP and progress stay where they are; the run and the
 * best run belong to the server, which checks what a finished lesson reports.
 */
data class LessonRhythm(
    val run: Int = 0,
    val best: Int = 0,
    val longest: Int = 0,
    val beaten: Boolean = false,
    val calm: Boolean = false,
    /** The first card of the second half, 0 when no middle card is due. */
    val half: Int = 0,
    /** "I can't listen now": this lesson shows no more listening cards. */
    val mute: Boolean = false,
    val saved: Boolean = false,
    val cue: RhythmCue? = null,
    val seconds: List<Float> = emptyList(),
) {
    val heat: Int get() = heat(run)

    fun answer(correct: Boolean): LessonRhythm {
        if (correct) {
            val now = run + 1
            val record = !beaten && best >= RECORD_FROM && now > best
            return copy(
                run = now,
                longest = maxOf(longest, now),
                beaten = beaten || record,
                cue = RhythmCue(beat = if (record || now % BEAT_EVERY == 0) now else 0, record = record),
            )
        }
        return copy(run = 0, calm = false, cue = RhythmCue(calm = calm, lost = if (!calm && run >= LONG_RUN) run else 0))
    }

    /** The sound of the answer just counted, the same as the web's. */
    internal fun sound(correct: Boolean): HskMoment = when {
        !correct -> HskMoment.NO
        cue?.record == true -> HskMoment.RECORD
        run > 0 && run % (2 * BEAT_EVERY) == 0 -> HskMoment.RUN10
        run > 0 && run % BEAT_EVERY == 0 -> HskMoment.RUN5
        else -> RIGHT[run.coerceIn(1, RIGHT.size) - 1]
    }

    fun halfDue(next: Int, total: Int): Boolean = half in 1..next && next < total

    /** How long the learner's own cards take; a phone left on the table does not count. */
    fun spent(cardSeconds: Float): LessonRhythm = copy(seconds = seconds + cardSeconds.coerceIn(1f, 120f))

    fun minutes(left: Int): Int {
        val sorted = seconds.sorted()
        val middle = sorted.size / 2
        val each = when {
            sorted.isEmpty() -> CARD_SECONDS
            sorted.size % 2 == 1 -> sorted[middle]
            else -> (sorted[middle - 1] + sorted[middle]) / 2f
        }
        return maxOf(1, ceil(left.coerceAtLeast(0) * each / 60f).toInt())
    }

    fun report(graded: Int): CourseRunReportDto? =
        if (saved) CourseRunReportDto(graded = graded, max = maxOf(longest, run), end = run) else null

    companion object {
        private const val BEAT_EVERY = 5
        private const val LONG_RUN = 5
        private const val RECORD_FROM = 10
        private const val MIN_CARDS = 8
        private const val CARD_SECONDS = 20f
        const val BEAT_MILLIS = 1200L

        /** The correct tone climbs one step with each answer of the run, five steps. */

        fun start(from: RhythmStart, cards: Int, index: Int, canFinish: Boolean): LessonRhythm {
            val counts = from.saved && canFinish
            val half = if (from.half && canFinish && cards >= MIN_CARDS) (cards + 1) / 2 else 0
            return LessonRhythm(
                run = if (counts) from.run else 0,
                best = if (counts) from.best else 0,
                calm = from.calm,
                half = if (index < half) half else 0,
                saved = counts,
            )
        }

        fun heat(run: Int): Int = when {
            run >= 10 -> 3
            run >= 5 -> 2
            run >= 3 -> 1
            else -> 0
        }

        /** Right answers in a row climb these five steps and stay on the last. */
        private val RIGHT = listOf(HskMoment.RIGHT1, HskMoment.RIGHT2, HskMoment.RIGHT3, HskMoment.RIGHT4, HskMoment.RIGHT5)
    }
}
