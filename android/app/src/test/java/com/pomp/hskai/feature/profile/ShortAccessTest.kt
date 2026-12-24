package com.pomp.hskai.feature.profile

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.currentTime
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runTest
import org.junit.Assert.*
import org.junit.Test

/** The profile reads itself again when a short access ends, whatever the clock on the phone says. */
@OptIn(ExperimentalCoroutinesApi::class)
class ShortAccessTest {
    private val start = java.time.Instant.parse("2026-12-23T16:00:00Z").toEpochMilli()
    private val minute = 60_000L

    /** Waits for an access that ends in [minutes]; the phone is wrong by [error] until the server's time is known. */
    private inner class Wait(scope: TestScope, minutes: Long, error: Long = 0, status: String = "temporary_trial", heard: Boolean = false) {
        val known = MutableStateFlow(heard)
        var ended = 0
        val job = scope.backgroundScope.launch {
            awaitShortAccessEnd(status, java.time.Instant.ofEpochMilli(start + minutes * minute).toString(), known) {
                start + scope.currentTime + if (known.value) 0 else error * minute
            }
            ended++
        }
    }

    @Test fun `a profile that came before the course map counts again with the server's time`() = runTest {
        // Ten minutes of access on phones twenty minutes ahead, which call it ended, and twenty behind or two days off.
        for (error in listOf(20L, -20L, -2_880L, 2_880L)) {
            val from = currentTime
            val wait = Wait(this, minutes = from / minute + 10, error = error)
            advanceTimeBy(100)
            wait.known.value = true
            advanceTimeBy(10 * minute - 100)
            runCurrent()
            assertEquals("$error: still open", 0, wait.ended)
            advanceTimeBy(501)
            assertEquals("$error: asked right after the end", 1, wait.ended)
            advanceTimeBy(minute - 501)
        }
    }

    @Test fun `with the server's time known the end is met at once`() = runTest {
        val wait = Wait(this, minutes = 10, heard = true)
        advanceTimeBy(10 * minute + 400)
        assertEquals(0, wait.ended)
        advanceTimeBy(200)
        assertEquals(1, wait.ended)
    }

    @Test fun `a long, an ended, an unknown and a paid-out access ask nothing`() = runTest {
        val waits = listOf(Wait(this, minutes = 40, heard = true), Wait(this, minutes = -1, heard = true),
            Wait(this, minutes = 10, status = "expired", heard = true))
        val nameless = backgroundScope.launch { awaitShortAccessEnd("active", null, MutableStateFlow(true)) { start } }
        advanceTimeBy(60 * minute)
        assertEquals(listOf(0, 0, 0), waits.map { it.ended })
        assertTrue(nameless.isActive)
    }
}
