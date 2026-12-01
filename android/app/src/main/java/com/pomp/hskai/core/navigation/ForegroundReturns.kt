package com.pomp.hskai.core.navigation

import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver

/**
 * Calls [onReturn] each time the owner resumes after its first resume.
 *
 * The first resume is the screen's own start, and the ViewModels created for
 * it have just read their data; treating it as "back in front" sent the same
 * course, profile and trial reads twice on every cold start (NXT-001 3.5).
 * A later resume is a real return from the background, where a payment, a
 * Pro expiry or a new day may have changed what the server says.
 */
fun foregroundReturnObserver(onReturn: () -> Unit): LifecycleEventObserver {
    var resumedBefore = false
    return LifecycleEventObserver { _, event ->
        if (event == Lifecycle.Event.ON_RESUME) {
            if (resumedBefore) onReturn()
            resumedBefore = true
        }
    }
}
