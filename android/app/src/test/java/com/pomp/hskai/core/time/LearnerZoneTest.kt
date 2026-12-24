package com.pomp.hskai.core.time

import java.io.File
import java.time.Instant
import java.time.ZoneId
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** OpenSpec `learner-zone`: Moscow is chosen in the phone, its screen shows Tashkent. */
class LearnerZoneTest {
    private val moscow = ZoneId.of("Europe/Moscow")
    private val tashkent = ZoneId.of("Asia/Tashkent")

    @After fun forget() = LearnerZone.told(moscow, null)

    @Test fun `the server's word holds while the phone keeps the zone it was said for`() {
        assertEquals(moscow, LearnerZone.of(moscow))
        LearnerZone.told(moscow, "Etc/GMT-5")
        assertEquals("Etc/GMT-5", LearnerZone.of(moscow).id)
        // The learner has set the phone right: nothing has to be asked first.
        assertEquals(tashkent, LearnerZone.of(tashkent))
        // Or only the clock, and the next map no longer names a zone.
        LearnerZone.told(moscow, null)
        assertEquals(moscow, LearnerZone.of(moscow))
    }

    @Test fun `a zone this phone does not know changes nothing`() {
        for (name in listOf("Mars/Base", "", "+05:00")) {
            LearnerZone.told(moscow, name)
            assertEquals(name, moscow, LearnerZone.of(moscow))
        }
    }

    @Test fun `the same clock under another name is one zone`() {
        val now = Instant.parse("2026-12-24T19:30:00Z")
        for (name in listOf("Asia/Tashkent", "Asia/Dushanbe", "Etc/GMT-5")) assertTrue(name, sameClock(name, tashkent, now))
        for (name in listOf("Europe/Moscow", "Etc/GMT+5", null, "Mars/Base")) assertFalse(name, sameClock(name, tashkent, now))
    }

    /** One screen with the phone's own zone would show another midnight than the streak keeps. */
    @Test fun `no screen asks the phone for its zone past this one`() {
        val main = File("src/main/java")
        val asking = main.walkTopDown().filter { it.extension == "kt" && "ZoneId.systemDefault()" in it.readText() }
            .map { it.name }.toSet()
        assertEquals(setOf("LearnerZone.kt", "ServerClock.kt", "SmartPreferenceBridge.kt"), asking)
    }
}
