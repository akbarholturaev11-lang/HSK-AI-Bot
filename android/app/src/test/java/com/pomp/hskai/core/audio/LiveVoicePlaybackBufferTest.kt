package com.pomp.hskai.core.audio

import java.util.concurrent.atomic.AtomicInteger
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LiveVoicePlaybackBufferTest {
    @Test fun aFiveSecondReplyCanArriveInABurstWithoutDroppingItsEnding() {
        val buffer = LiveVoicePlaybackBuffer()
        repeat(250) { index ->
            assertTrue(buffer.offer(ByteArray(960) { index.toByte() }))
        }
        repeat(250) { index ->
            assertArrayEquals(ByteArray(960) { index.toByte() }, buffer.take().pcm)
        }
    }

    @Test fun interruptionDiscardsTheOldReplyAndRetainsTheNewOne() {
        val buffer = LiveVoicePlaybackBuffer()
        buffer.offer(byteArrayOf(1, 2))
        val inFlight = buffer.take()
        buffer.offer(byteArrayOf(3, 4))
        buffer.clear()
        assertFalse(buffer.isCurrent(inFlight))
        val newReply = byteArrayOf(5, 6)
        assertTrue(buffer.offer(newReply))
        newReply[0] = 9
        val current = buffer.take()
        assertTrue(buffer.isCurrent(current))
        assertArrayEquals(byteArrayOf(5, 6), current.pcm)
    }

    @Test fun playbackStartsWithAReserveSoUnevenArrivalIsNotHeard() {
        val buffer = LiveVoicePlaybackBuffer()
        val arrived = AtomicInteger()
        val atStart = AtomicInteger()
        val player = Thread { buffer.take(); atStart.set(arrived.get()) }
        player.start()
        // The player is already waiting when a reply begins.
        while (player.state != Thread.State.WAITING) Thread.sleep(1)
        repeat(20) { buffer.offer(ByteArray(960)); arrived.incrementAndGet(); Thread.sleep(5) }
        player.join()
        // 150 ms of speech is 7.5 chunks of 20 ms.
        assertTrue("playback began after $atStart chunks", atStart.get() >= 7)
    }

    @Test fun aReplyShorterThanTheReserveIsStillSpoken() {
        val buffer = LiveVoicePlaybackBuffer()
        buffer.offer(byteArrayOf(1, 2))
        val started = System.nanoTime()
        assertArrayEquals(byteArrayOf(1, 2), buffer.take().pcm)
        assertTrue((System.nanoTime() - started) / 1_000_000 < 1_000)
    }

    @Test fun anOversizedReplyCannotGrowTheQueueWithoutBound() {
        val buffer = LiveVoicePlaybackBuffer()
        assertFalse(buffer.offer(ByteArray(2_000_000)))
        assertTrue(buffer.offer(ByteArray(960)))
        assertTrue(buffer.isCurrent(buffer.take()))
    }
}
