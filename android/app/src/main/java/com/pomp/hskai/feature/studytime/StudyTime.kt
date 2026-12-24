package com.pomp.hskai.feature.studytime

import androidx.compose.runtime.staticCompositionLocalOf
import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.data.api.StudyTimeChangeDto
import com.pomp.hskai.data.api.StudyTimeDto
import kotlin.math.abs
import kotlin.math.min

/**
 * ALR-31: the learner's own study time. The server keeps it, says which time
 * is in use and decides when the first-day streak screen may ask; Android
 * draws the same choices as the Mini App and the iPhone PWA.
 */
internal object StudyTimes {
    const val STREAK = "streak"
    const val SETTINGS = "settings"

    /** The ready choices: morning, lunch, evening, before sleep. */
    val READY = listOf("08:00", "13:00", "19:00", "22:00")

    private val CLOCK = Regex("""^([01]\d|2[0-3]):[0-5]\d$""")

    fun clock(value: String?): String? = value?.takeIf(CLOCK::matches)

    fun clock(hour: Int, minute: Int): String =
        hour.toString().padStart(2, '0') + ":" + minute.toString().padStart(2, '0')

    private fun minutes(clock: String): Int = clock.take(2).toInt() * 60 + clock.takeLast(2).toInt()

    /** The ready time closest to the offered one, across midnight too. */
    fun nearest(value: String?): String? {
        val own = minutes(clock(value) ?: return null)
        return READY.minBy { ready -> abs(minutes(ready) - own).let { min(it, 24 * 60 - it) } }
    }

    /** Kept softly: a learned habit replaces it later. */
    fun keep(clock: String) = StudyTimeChangeDto("keep", STREAK, clock, LearnerZone.current().id)

    /** Fixed until the learner changes it. */
    fun fix(clock: String, place: String) = StudyTimeChangeDto("fixed", place, clock, LearnerZone.current().id)

    fun auto(place: String) = StudyTimeChangeDto("auto", place)

    fun show() = StudyTimeChangeDto("show", SETTINGS)

    /** A choice counts as saved only when the server's answer holds it. */
    fun saved(change: StudyTimeChangeDto, state: StudyTimeDto?): Boolean = when {
        state == null -> false
        change.mode == "fixed" -> state.source == "fixed" && state.time == change.time
        else -> state.mode == "auto"
    }

    /** What the sheet marks in Settings: only a time the learner chose or kept. */
    fun chosen(state: StudyTimeDto?): String? =
        state?.takeIf { it.source == "fixed" || it.source == "saved" }?.let { clock(it.time) }
}

/** Sends one `study_time` change; null when the server did not confirm it. */
internal fun interface StudyTimeGate {
    suspend fun send(change: StudyTimeChangeDto): StudyTimeDto?
}

/**
 * The home cards count the day from this time, so a saved change reaches them
 * at once, not with the next hourly refresh. A read, or a change the server did
 * not confirm, moves nothing.
 */
internal fun StudyTimeGate.telling(home: () -> Unit) = StudyTimeGate { change ->
    send(change).also { state ->
        if (change.mode != "show" && StudyTimes.saved(change, state)) home()
    }
}

internal val LocalStudyTimeGate = staticCompositionLocalOf<StudyTimeGate?> { null }
