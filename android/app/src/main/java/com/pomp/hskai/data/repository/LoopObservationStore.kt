package com.pomp.hskai.data.repository

import android.content.SharedPreferences

/**
 * One passive Learning Loop observation waiting to be sent (task 4.2):
 * exit, audio or fallback, named by a closed reason. No text, answer or URL.
 * [at] is when it happened on the phone; the server keeps only how long it
 * waited and stamps the fact when it accepts it.
 */
data class PendingLoopObservation(
    val receiptId: String,
    val purpose: String,
    val kind: String,
    val reason: String,
    val at: Long,
) {
    fun sameAs(other: PendingLoopObservation): Boolean =
        receiptId == other.receiptId && kind == other.kind && reason == other.reason
}

/** Where observations wait until the server has them. */
interface LoopObservationStore {
    fun read(): List<PendingLoopObservation>
    fun write(items: List<PendingLoopObservation>)
}

/** For tests and for builds without storage: lost with the process. */
class MemoryLoopObservationStore : LoopObservationStore {
    private var items: List<PendingLoopObservation> = emptyList()
    override fun read(): List<PendingLoopObservation> = items
    override fun write(items: List<PendingLoopObservation>) {
        this.items = items.toList()
    }
}

/**
 * Kept in the app's private preferences, so an observation written just
 * before the process dies is sent on the next lesson. Plain tab-separated
 * lines: nothing here needs a serializer that a release build could strip.
 */
class PrefsLoopObservationStore(private val prefs: SharedPreferences) : LoopObservationStore {
    override fun read(): List<PendingLoopObservation> =
        prefs.getString(KEY, null).orEmpty().lineSequence().mapNotNull(::decode).toList()

    override fun write(items: List<PendingLoopObservation>) {
        val text = items.joinToString("\n") { listOf(it.receiptId, it.purpose, it.kind, it.reason, it.at).joinToString("\t") }
        prefs.edit().apply { if (items.isEmpty()) remove(KEY) else putString(KEY, text) }.apply()
    }

    private fun decode(line: String): PendingLoopObservation? {
        val parts = line.split('\t')
        if (parts.size != 5) return null
        val at = parts[4].toLongOrNull() ?: return null
        if (!RECEIPT.matches(parts[0]) || parts.subList(1, 4).any { !WORD.matches(it) }) return null
        return PendingLoopObservation(parts[0], parts[1], parts[2], parts[3], at)
    }

    companion object {
        const val PREFERENCES = "learning_loop_observations"
        private const val KEY = "pending"
        private val RECEIPT = Regex("^[0-9a-fA-F-]{36}$")
        private val WORD = Regex("^[a-z_]{1,40}$")
    }
}
