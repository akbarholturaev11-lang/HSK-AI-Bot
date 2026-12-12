package com.pomp.hskai.data.learningloop

import android.os.SystemClock
import com.pomp.hskai.data.api.LoopReceiptDto
import java.util.UUID

/**
 * The phone's half of the Learning Loop stop bound (design D4), the native
 * twin of `learning-loop-receipt-lease.js`.
 *
 * The clock starts immediately before the issue request is SENT, never when
 * the response arrives, and a receipt may be shown only while
 * `now - sent < 45 s` and only for that exact outstanding request. One item at
 * a time. Everything lives in memory: process death, an owner/attempt change,
 * going to the background or a lost network invalidates an unstarted item and
 * the next one needs a fresh authenticated request.
 */
class LearningLoopLease(
    private val clock: () -> Long = SystemClock::elapsedRealtime,
    private val newRequestId: () -> String = { UUID.randomUUID().toString() },
) {
    class Ticket internal constructor(val requestId: String, internal val sentAt: Long, internal val context: String)

    private var context: String? = null
    private var pending: Ticket? = null
    private var boundReceipt: String? = null
    private var lastClock: Long? = null

    /** A new owner or lesson attempt never inherits the previous one's permission. */
    @Synchronized
    fun setContext(attempt: String) {
        if (attempt != context) {
            invalidate()
            context = attempt.takeIf { it.isNotBlank() }
        }
    }

    /** Call right before sending the issue request. Null when there is no attempt. */
    @Synchronized
    fun begin(): Ticket? {
        val attempt = context ?: return null
        boundReceipt = null
        return Ticket(newRequestId(), now() ?: return null, attempt).also { pending = it }
    }

    /** Keeps the response only if it answers this exact, still-fresh request. */
    @Synchronized
    fun bind(ticket: Ticket, receipt: LoopReceiptDto?): LoopReceiptDto? {
        if (pending !== ticket || receipt == null || receipt.id.isBlank() || receipt.started ||
            receipt.requestId != ticket.requestId || !fresh(ticket)
        ) {
            invalidate()
            return null
        }
        boundReceipt = receipt.id
        return receipt
    }

    /** Checked immediately before the first display; consumes the permission either way. */
    @Synchronized
    fun start(ticket: Ticket, receiptId: String): Boolean {
        val allowed = pending === ticket && boundReceipt == receiptId && ticket.context == context && fresh(ticket)
        invalidate()
        return allowed
    }

    @Synchronized
    fun invalidate() {
        pending = null
        boundReceipt = null
    }

    private fun fresh(ticket: Ticket): Boolean {
        val now = now() ?: return false
        return now - ticket.sentAt in 0 until START_WINDOW_MILLIS
    }

    /** A clock that runs backwards (a reset) refuses every open permission. */
    private fun now(): Long? {
        val value = clock()
        val previous = lastClock
        lastClock = value
        if (previous != null && value < previous) {
            pending = null
            boundReceipt = null
            return null
        }
        return value
    }

    companion object {
        const val START_WINDOW_MILLIS = 45_000L
    }
}
