package com.pomp.hskai.data.learningloop

import com.pomp.hskai.data.api.LoopReceiptDto
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Design D4, the phone's half of the stop bound: the clock starts before the
 * issue request is sent, a receipt is shown only for that exact request and
 * only while it is under 45 s old, and any change of attempt, background or
 * network loss drops an item that has not started.
 */
class LearningLoopLeaseTest {

    private var now = 1_000L
    private var ids = 0
    private val lease = LearningLoopLease(clock = { now }, newRequestId = { "request-${++ids}" })

    private fun receipt(ticket: LearningLoopLease.Ticket, id: String = "receipt-1", started: Boolean = false) =
        LoopReceiptDto(id = id, requestId = ticket.requestId, purpose = "formative", started = started)

    @Test
    fun `a fresh receipt for the exact request may start once`() {
        lease.setContext("attempt-1|hsk1|3")
        val ticket = lease.begin()!!
        val bound = lease.bind(ticket, receipt(ticket))
        assertEquals("receipt-1", bound?.id)
        now += 44_999
        assertTrue(lease.start(ticket, "receipt-1"))
        // The permission is consumed either way.
        assertFalse(lease.start(ticket, "receipt-1"))
    }

    @Test
    fun `the clock counts from the request, not from the response`() {
        lease.setContext("attempt-1|hsk1|3")
        val ticket = lease.begin()!!
        now += 45_000
        assertNull("a response 45 s after sending is refused", lease.bind(ticket, receipt(ticket)))

        val second = lease.begin()!!
        assertNotNull(lease.bind(second, receipt(second, "receipt-2")))
        now += 45_000
        assertFalse("bound in time but shown too late", lease.start(second, "receipt-2"))
    }

    @Test
    fun `only the outstanding request and an unstarted receipt are accepted`() {
        lease.setContext("attempt-1|hsk1|3")
        val first = lease.begin()!!
        val second = lease.begin()!!
        assertNull("an older request was replaced", lease.bind(first, receipt(first)))

        val third = lease.begin()!!
        assertNull(lease.bind(third, LoopReceiptDto(id = "receipt-3", requestId = second.requestId)))
        val fourth = lease.begin()!!
        assertNull(lease.bind(fourth, receipt(fourth, started = true)))
        val fifth = lease.begin()!!
        assertNull(lease.bind(fifth, receipt(fifth, id = "")))
        val sixth = lease.begin()!!
        assertNotNull(lease.bind(sixth, receipt(sixth, id = "receipt-6")))
        assertFalse("another receipt id", lease.start(sixth, "receipt-x"))
    }

    @Test
    fun `an attempt change, the background or a lost network drops an unstarted item`() {
        lease.setContext("attempt-1|hsk1|3")
        val ticket = lease.begin()!!
        lease.bind(ticket, receipt(ticket))
        lease.setContext("attempt-2|hsk1|3")
        assertFalse(lease.start(ticket, "receipt-1"))

        val again = lease.begin()!!
        lease.bind(again, receipt(again, "receipt-2"))
        lease.invalidate()
        assertFalse(lease.start(again, "receipt-2"))
    }

    @Test
    fun `no attempt means no request, and a clock that runs backwards refuses`() {
        assertNull(LearningLoopLease(clock = { now }).begin())

        lease.setContext("attempt-1|hsk1|3")
        val ticket = lease.begin()!!
        lease.bind(ticket, receipt(ticket))
        now -= 1
        assertFalse(lease.start(ticket, "receipt-1"))
    }
}
