package com.pomp.hskai.core.time

import java.time.ZoneId
import java.time.ZonedDateTime
import kotlinx.serialization.json.Json
import org.junit.Assert.*
import org.junit.Test

/** The learner's time is the server's, whatever the clock on this phone says. */
class ServerClockTest {
    private val zone = ZoneId.of("Asia/Tashkent")
    private val real = ZonedDateTime.of(2026, 12, 23, 21, 0, 0, 0, zone).toInstant().toEpochMilli()
    private val minute = 60_000L

    /** A phone whose clock is wrong by [error], [after] milliseconds later, in time since start [boot]. */
    private fun look(after: Long = 0, error: Long = 0, elapsed: Long = 1_000_000 + after, boot: Int = 4) =
        PhoneLook(real + after + error, elapsed, boot, zone)

    @Test fun `a clock wrong by any amount tells the right time and may run a countdown`() {
        for (error in listOf(-1_440L, -20L, -5L, -1L, 0L, 1L, 5L, 20L, 1_440L)) {
            val clock = ServerClock.heard(real, from = 1_000_000, look = look(error = error * minute))
            assertEquals(-error * minute, clock.ahead)
            for (after in listOf(0L, minute, 3 * 60 * minute, 30 * 60 * minute)) {
                val now = ServerClock.now(clock, look(after, error * minute))
                assertEquals("$error minutes, $after ms later", real + after, now.millis)
                assertTrue(now.exact)
            }
        }
    }

    @Test fun `half of the wait is the most the answer can be off by`() {
        val clock = ServerClock.heard(real, from = 1_000_000, look = look(after = 4_000))
        assertEquals(real + 2_000, clock.millis(look(after = 4_000)))
        assertEquals("a wait that ran backwards is no wait", real, ServerClock.heard(real, 1_000_000, look(elapsed = 5)).millis(look(elapsed = 5)))
    }

    @Test fun `moving the phone's clock changes nothing while the phone stays on`() {
        val clock = ServerClock.heard(real, 1_000_000, look())
        val moved = look(after = minute, error = -45 * minute)
        assertEquals(real + minute, clock.millis(moved))
        assertTrue(clock.exact(moved))
        val seen = clock.seen(moved, moved = true)
        assertEquals("the new error is kept for the next start", 45 * minute, seen.ahead)
        assertEquals(real + minute, seen.millis(moved))
        assertTrue(seen.exact(moved))
        assertSame("a second is not worth writing", clock, clock.seen(look(after = minute, error = 900)))
    }

    @Test fun `after a restart the phone's clock goes on without its last known error`() {
        val clock = ServerClock.heard(real, 1_000_000, look(error = 20 * minute))
        val started = look(after = 10 * minute, error = 20 * minute, elapsed = 30_000, boot = 5)
        val now = ServerClock.now(clock, started)
        assertEquals(real + 10 * minute, now.millis)
        assertTrue(now.exact)
        val carried = clock.seen(started)
        assertTrue(carried.restarted)
        // From here the count since the start leads again, and the clock on the screen plays no part.
        val later = look(after = 40 * minute, error = 20 * minute, elapsed = 30_000 + 30 * minute, boot = 5)
        assertEquals(real + 40 * minute, carried.millis(later))
        assertTrue(carried.exact(later))
    }

    @Test fun `a clock moved around a restart keeps the hour but not the countdown`() {
        val clock = ServerClock.heard(real, 1_000_000, look())
        val started = look(after = 10 * minute, elapsed = 30_000, boot = 5)
        val told = clock.seen(started, moved = true)
        assertFalse("the phone said that its clock was changed", told.exact(started))
        // The change is found by the count since the start too.
        val carried = clock.seen(started)
        val moved = look(after = 20 * minute, error = 15 * minute, elapsed = 30_000 + 10 * minute, boot = 5)
        assertFalse(carried.exact(moved))
        assertFalse("and it stays unsure", carried.seen(moved).exact(moved.copy(elapsed = moved.elapsed + minute, wall = moved.wall + minute)))
        assertEquals("the hour is still told", real + 20 * minute, carried.millis(moved))
        // The next answer of the server ends the doubt.
        assertTrue(ServerClock.heard(real, moved.elapsed, moved).exact(moved))
    }

    @Test fun `a phone that woke in the past waits at the last moment the server reached`() {
        val clock = ServerClock.heard(real, 1_000_000, look())
        val dead = PhoneLook(wall = 0, elapsed = 20_000, boot = 5, zone = zone)
        assertEquals(real, clock.millis(dead))
        assertFalse(clock.exact(dead))
        assertSame("the lost clock teaches nothing", clock, clock.seen(dead))
        // The network then tells the phone the time.
        val found = look(after = 5 * minute, elapsed = 60_000, boot = 5)
        assertEquals(real + 5 * minute, clock.seen(found).millis(found))
    }

    @Test fun `before the first answer there is only the phone's clock and no countdown`() {
        val now = ServerClock.now(null, look(error = 5 * minute))
        assertEquals(real + 5 * minute, now.millis)
        assertFalse(now.exact)
        assertEquals("a moment that has surely passed", real, ServerClock.now(null, look(error = -9 * minute), floor = real).millis)
    }

    @Test fun `the day is the zone's own, and the clock survives in the store`() {
        val clock = ServerClock.heard(real, 1_000_000, look(error = 7 * minute))
        assertEquals("2026-12-23", ServerClock.now(clock, look()).at.toLocalDate().toString())
        assertEquals("2026-12-24", ServerClock.now(clock, look().copy(zone = ZoneId.of("Asia/Vladivostok"))).at.toLocalDate().toString())
        assertEquals(clock, Json.decodeFromString(ServerClock.serializer(), Json.encodeToString(ServerClock.serializer(), clock)))
    }

    @Test fun `a screen counts down by the server's time once a map has come`() {
        try {
            val wall = 5_000_000L + 20 * 60_000
            assertEquals("nothing better is known yet", wall, AppClock.now({ wall }, { 700 }))
            AppClock.heard(null)
            assertEquals(wall, AppClock.now({ wall }, { 700 }))
            assertFalse(AppClock.known.value)
            AppClock.heard(ServerClock(server = 5_000_000, elapsed = 700, boot = 1))
            assertTrue("whoever counted before it counts again", AppClock.known.value)
            // Neither twenty minutes of error nor a hand on the clock changes it.
            assertEquals(5_000_000L, AppClock.now({ wall }, { 700 }))
            assertEquals(5_009_000L, AppClock.now({ 0 }, { 9_700 }))
        } finally {
            AppClock.forget()
        }
    }
}
