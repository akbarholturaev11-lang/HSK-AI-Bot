package com.pomp.hskai.feature.limit

import com.pomp.hskai.data.api.ProOfferDto
import java.time.Instant
import java.time.ZoneId
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ProOfferTest {
    private val tashkent = ZoneId.of("Asia/Tashkent")
    private val evening = Instant.parse("2026-12-23T15:00:00Z") // 20:00 there

    @Test fun `tomorrow is read from the phone's own calendar`() {
        assertTrue(opensTomorrow("2026-12-23T19:00:00+00:00", evening, tashkent))
        assertFalse(opensTomorrow("2026-12-23T18:00:00+00:00", evening, tashkent))
        assertFalse(opensTomorrow(null, evening, tashkent))
    }

    @Test fun `the end date is said once with the phone's date`() {
        val months = "yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|oktabr|noyabr|dekabr"
        assertEquals("31-dekabrgacha sizniki",
            proUntil("{day}-{month}gacha sizniki", months, "2026-12-30T20:00:00+00:00", tashkent))
        assertNull(proUntil("{day}-{month}", months, null, tashkent))
    }

    @Test fun `a map kept from yesterday and an unknown answer offer nothing`() {
        val offer = ProOfferDto("lesson_limit", "price", "2026-12-23T19:00:00+00:00")
        assertTrue(offer.isCurrent(evening))
        assertFalse(offer.isCurrent(evening.plusSeconds(5 * 3600)))
        assertFalse(offer.copy(offer = "none").isCurrent(evening))
        assertFalse(offer.copy(opensAt = null).isCurrent(evening))
        // The crown opens it while lessons are left: no reset hour is needed.
        assertTrue(offer.copy(door = "lesson_icon", opensAt = null, left = 1).isCurrent(evening))
    }
}
