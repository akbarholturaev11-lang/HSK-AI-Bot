package com.pomp.hskai.widget

import com.pomp.hskai.R
import com.pomp.hskai.core.network.ApiError
import java.time.ZonedDateTime
import org.junit.Assert.*
import org.junit.Test

/** Access and freshness only. How the day is going is [WidgetVisualStateTest]. */
class WidgetStateTest {
    private val now = ZonedDateTime.parse("2026-09-11T18:00:00+05:00[Asia/Tashkent]")
    private fun snapshot() = WidgetSnapshot(now.toInstant().toEpochMilli(), "2026-09-11", now.zone.id, "hsk1", 2, 80, 3, false, false)

    @Test fun `unlinked outranks everything`() {
        assertEquals(WidgetAccess.UNLINKED, WidgetStateResolver.resolve(false, snapshot().copy(dayComplete = true), now))
    }
    @Test fun `an answer of the same day speaks for all of it`() {
        for (hours in listOf(0L, 2L, 17L)) assertEquals(WidgetAccess.ACTIVE, WidgetStateResolver.resolve(true,
            snapshot().copy(fetchedAtMillis = now.minusHours(hours).toInstant().toEpochMilli()), now))
    }
    @Test fun `a missing answer, another day and another zone do not leak progress`() {
        listOf(null, snapshot().copy(localDay = "2026-09-10"), snapshot().copy(zoneId = "Europe/London")
        ).forEach { assertEquals(WidgetAccess.STALE, WidgetStateResolver.resolve(true, it, now)) }
    }
    @Test fun `foundation outranks a finished day`() {
        assertEquals(WidgetAccess.FOUNDATION, WidgetStateResolver.resolve(true, snapshot().copy(foundationRequired = true, dayComplete = true), now))
    }
    @Test fun `a linked fresh snapshot is simply active`() {
        assertEquals(WidgetAccess.ACTIVE, WidgetStateResolver.resolve(true, snapshot(), now))
        assertEquals(WidgetAccess.ACTIVE, WidgetStateResolver.resolve(true, snapshot().copy(dayComplete = true), now))
        assertEquals(WidgetAccess.ACTIVE, WidgetStateResolver.resolve(true, snapshot().copy(streak = 0), now))
    }
    @Test fun `midnight invalidates yesterday even under the freshness limit`() {
        val midnight = now.plusDays(1).withHour(0)
        assertEquals(WidgetAccess.STALE, WidgetStateResolver.resolve(true, snapshot().copy(fetchedAtMillis = midnight.minusMinutes(1).toInstant().toEpochMilli()), midnight))
    }
    @Test fun `policy supports the WorkManager minimum and the hourly visual boundaries`() {
        assertTrue(WidgetPolicy.REFRESH_MINUTES >= 15)
        assertTrue(WidgetPolicy.REFRESH_MINUTES <= 60)
        assertTrue(WidgetPolicy.SCHEDULE_VERSION > 0)
        assertTrue(WidgetPolicy.REMINDER_VARIANTS > 0)
    }

    @Test fun `only a server rejection of the event body drops it from the queue`() {
        // NXT-013: a body the server refuses would fail on every retry and hold
        // back every valid event queued behind it.
        assertTrue(WidgetPolicy.isPermanentEventRejection(ApiError.fromCode("desktop_request_invalid")))
        assertTrue(WidgetPolicy.isPermanentEventRejection(ApiError.fromCode("desktop_request_too_large")))
        // Transient, auth and rate-limit failures keep the event for the next retry.
        listOf(
            ApiError.Offline,
            ApiError.Timeout,
            ApiError.Unknown,
            ApiError.SessionExpired,
            ApiError.fromCode("desktop_access_invalid"),
            ApiError.fromCode("desktop_link_rate_limited"),
            ApiError.fromCode("android_events_unavailable"),
            ApiError.fromCode("android_device_required"),
            ApiError.Server("course_event_not_allowed", R.string.error_unknown),
        ).forEach { assertFalse(it.toString(), WidgetPolicy.isPermanentEventRejection(it)) }
    }
}
