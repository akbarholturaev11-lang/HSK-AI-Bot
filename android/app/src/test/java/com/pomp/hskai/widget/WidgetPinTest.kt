package com.pomp.hskai.widget

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The launcher says nothing back, so the outcome is read from what can be seen. */
@OptIn(ExperimentalCoroutinesApi::class)
class WidgetPinTest {
    private var widget = false
    private var requests = 0
    private var permissions = 0

    private fun TestScope.pin(phone: String = "Google", ask: suspend () -> Boolean = { true }) =
        WidgetPin(this, phone, { widget }, { requests++; ask() }, { permissions++ })

    @Test
    fun aWidgetThatLandsEndsTheRequest() = runTest {
        val pin = pin()
        pin.request(); runCurrent(); assertEquals(1, requests)
        pin.covered()
        widget = true
        pin.check()
        assertTrue(pin.installed)
        advanceTimeBy(5_000)
        assertFalse(pin.declined); assertFalse(pin.blocked); assertFalse(pin.startedInstalled)
        pin.request(); runCurrent(); assertEquals(1, requests)
    }

    @Test
    fun aClosedSheetIsAnAnswerAndTheButtonAsksAgain() = runTest {
        val pin = pin("Xiaomi")
        pin.request(); runCurrent()
        pin.covered()
        advanceTimeBy(9_000)
        // The learner is still reading the launcher's sheet.
        assertFalse(pin.declined)
        launch { pin.inFront() }
        runCurrent(); assertFalse(pin.declined)
        advanceTimeBy(1_000); assertTrue(pin.declined); assertFalse(pin.blocked)
        pin.request(); runCurrent(); assertFalse(pin.declined); assertEquals(2, requests)
        advanceTimeBy(9_000)
    }

    @Test
    fun aWidgetMayArriveJustAfterTheSheet() = runTest {
        val pin = pin()
        pin.request(); runCurrent(); pin.covered()
        launch { pin.inFront() }
        advanceTimeBy(300); widget = true
        advanceTimeBy(1_000)
        assertTrue(pin.installed); assertFalse(pin.declined)
        advanceTimeBy(9_000)
    }

    @Test
    fun aSilentLauncherLetsTheLearnerGoOn() = runTest {
        val pin = pin()
        pin.request(); advanceTimeBy(2_500)
        assertTrue(pin.declined); assertFalse(pin.blocked)
        // Coming to the front without a request means nothing.
        val other = pin(); other.covered(); other.inFront(); assertFalse(other.declined)
    }

    @Test
    fun xiaomiIsSentToItsOwnPermissionFirst() = runTest {
        val pin = pin("Xiaomi")
        pin.request(); advanceTimeBy(2_500)
        assertTrue(pin.blocked); assertFalse(pin.declined)
        pin.request(); runCurrent()
        assertEquals(1, permissions); assertEquals(1, requests)
        pin.covered(); pin.returned(); pin.inFront()
        assertFalse(pin.blocked); assertFalse(pin.declined)
        pin.request(); runCurrent(); assertEquals(2, requests)
        advanceTimeBy(9_000)
    }

    @Test
    fun aLauncherThatCannotPlaceIsSaidSo() = runTest {
        val refusing = pin { false }
        refusing.request(); advanceTimeBy(3_000)
        assertTrue(refusing.unsupported); assertFalse(refusing.requesting); assertFalse(refusing.declined)
        val failing = pin { error("launcher") }
        failing.request(); runCurrent(); assertTrue(failing.unsupported)
    }
}
