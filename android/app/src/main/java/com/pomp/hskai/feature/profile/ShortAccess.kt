package com.pomp.hskai.feature.profile

import com.pomp.hskai.core.time.AppClock
import com.pomp.hskai.core.time.serverInstant
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.mapLatest

private val SHORT_ACCESS = setOf("temporary_trial", "active")

/** Half an hour and a little: a longer access is not waited for. */
private const val LONGEST_WAIT_MILLIS = 1_805_000L

/**
 * Returns just after a short access period ends, so the caller asks the server once. A long, an ended or an
 * unknown one never returns.
 *
 * The profile may come before the first course map. Until that map the phone's own clock is all there is, and
 * twenty minutes of error would call the access ended already, so the wait starts again with the server's time.
 */
@OptIn(ExperimentalCoroutinesApi::class)
internal suspend fun awaitShortAccessEnd(
    status: String?, until: String?,
    known: StateFlow<Boolean> = AppClock.known, now: () -> Long = AppClock::now,
) {
    known.mapLatest {
        val end = if (status in SHORT_ACCESS) runCatching { serverInstant(until).toEpochMilli() }.getOrNull() else null
        val left = end?.minus(now()) ?: 0
        (left in 1..LONGEST_WAIT_MILLIS).also { short -> if (short) delay(left + 500) }
    }.first { it }
}
