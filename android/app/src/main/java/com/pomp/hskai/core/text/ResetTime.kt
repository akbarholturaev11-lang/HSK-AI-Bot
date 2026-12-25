package com.pomp.hskai.core.text

import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.core.time.serverInstant
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

/**
 * When a daily limit reopens, on the learner's own clock.
 *
 * The server sends an instant, never a formatted hour: a learner in UTC+5 and
 * one in UTC+3 must each read their own time, and the reset hour is an admin
 * setting that can change. Nothing here is hard-coded.
 */
object ResetTime {

    // Locale.ROOT keeps the digits Latin whatever the device language is, so
    // uz/ru/tg all read the same clock.
    private val CLOCK: DateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm", Locale.ROOT)

    /**
     * Formats [iso] as local clock time, or returns null when there is nothing
     * trustworthy to show.
     *
     * Null is meaningful: it means the caller must NOT promise a reset. A
     * limit with no reset (nothing reopens tomorrow) and an unparsable value
     * are the same to the learner — better to say nothing than the wrong hour.
     */
    fun localClock(iso: String?, zone: ZoneId = LearnerZone.current()): String? =
        instant(iso)?.atZone(zone)?.format(CLOCK)

    /** The server's instant, or null when there is nothing trustworthy to read. */
    fun instant(iso: String?): Instant? {
        val text = iso?.trim().orEmpty()
        return if (text.isEmpty()) null else runCatching { serverInstant(text) }.getOrNull()
    }
}
