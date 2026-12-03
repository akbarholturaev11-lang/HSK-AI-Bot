package com.pomp.hskai.core.navigation

import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * NXT-001 3.5: the activity's own first resume must not re-read course,
 * profile and trial that its ViewModels have just read; a return does.
 */
class ForegroundReturnsTest {
    private val owner = object : LifecycleOwner {
        override val lifecycle: Lifecycle get() = error("not used")
    }

    @Test fun onlyAReturnToTheForegroundCounts() {
        var returns = 0
        val observer = foregroundReturnObserver { returns++ }
        fun send(vararg events: Lifecycle.Event) = events.forEach { observer.onStateChanged(owner, it) }

        send(Lifecycle.Event.ON_CREATE, Lifecycle.Event.ON_START, Lifecycle.Event.ON_RESUME)
        assertEquals("the start is not a return", 0, returns)
        send(Lifecycle.Event.ON_PAUSE, Lifecycle.Event.ON_STOP, Lifecycle.Event.ON_START, Lifecycle.Event.ON_RESUME)
        assertEquals(1, returns)
        send(Lifecycle.Event.ON_PAUSE, Lifecycle.Event.ON_RESUME)
        assertEquals(2, returns)
    }

    @Test fun eachObserverHasItsOwnFirstResume() {
        var returns = 0
        val first = foregroundReturnObserver { returns++ }
        first.onStateChanged(owner, Lifecycle.Event.ON_RESUME)
        // A recomposed screen registers a new observer; the replayed resume is its start.
        val second = foregroundReturnObserver { returns++ }
        second.onStateChanged(owner, Lifecycle.Event.ON_RESUME)
        assertEquals(0, returns)
    }
}
