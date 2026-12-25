package com.pomp.hskai.core.audio

import java.util.concurrent.ArrayBlockingQueue

/** PCM may arrive faster than it can be spoken; keep a bounded reply queue. */
internal class LiveVoicePlaybackBuffer {
    data class Chunk(val pcm: ByteArray, val generation: Long)

    private val queue = ArrayBlockingQueue<Chunk>(600)
    private val lock = Any()
    @Volatile private var queuedBytes = 0
    @Volatile private var generation = 0L

    fun offer(pcm: ByteArray): Boolean = synchronized(lock) {
        if (queuedBytes + pcm.size > MAX_BYTES) return false
        if (!queue.offer(Chunk(pcm.copyOf(), generation))) return false
        queuedBytes += pcm.size
        true
    }

    /**
     * The next chunk to play. After silence (a new reply, or a late network)
     * it first lets a small reserve gather, so that uneven arrival is not
     * heard as breaks; a reply shorter than the reserve waits no longer.
     */
    fun take(): Chunk {
        val chunk = queue.poll() ?: queue.take().also(::gatherReserve)
        synchronized(lock) {
            if (isCurrent(chunk)) queuedBytes -= chunk.pcm.size
        }
        return chunk
    }

    private fun gatherReserve(first: Chunk) {
        val deadline = System.nanoTime() + RESERVE_MS * 1_000_000
        while (isCurrent(first) && queuedBytes < RESERVE_MS * BYTES_PER_MS && System.nanoTime() < deadline) {
            Thread.sleep(5)
        }
    }

    fun isCurrent(chunk: Chunk): Boolean = chunk.generation == generation

    fun clear() = synchronized(lock) {
        generation++
        queue.clear()
        queuedBytes = 0
    }

    private companion object {
        const val BYTES_PER_MS = 48 // 24 kHz PCM16 mono
        const val RESERVE_MS = 150L
        // 12 seconds, under 600 KB: capacity, not a delay.
        const val MAX_BYTES = BYTES_PER_MS * 1_000 * 12
    }
}
