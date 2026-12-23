package com.pomp.hskai.core.navigation

import androidx.lifecycle.ViewModelStore
import androidx.lifecycle.ViewModelStoreOwner

/** One delivery of an allowlisted destination, including repeated identical URIs. */
internal data class DestinationRequest(
    val id: String,
    val destination: AppDestination,
    /** Came from a widget or a study reminder rather than a link or the assistant. */
    val callsBack: Boolean = false,
) {
    /**
     * Home presence: a widget tap or a study reminder brings the app forward.
     * It never replaces an open lesson, its result or its celebration with a
     * new attempt; the learner simply returns to what is on screen. A review
     * reminder names Practice, so it still opens Practice.
     */
    fun keepsOpenLesson(lessonOpen: Boolean): Boolean = callsBack && lessonOpen &&
        (destination == AppDestination.CurrentLesson || destination == AppDestination.Course)
}

/** Prevents an automatic refresh loop without suppressing a newly delivered link. */
internal class DeepLinkRefreshGate {
    private var attemptedRequestId: String? = null

    fun claim(requestId: String): Boolean {
        if (requestId == attemptedRequestId) return false
        attemptedRequestId = requestId
        return true
    }

    fun reset() {
        attemptedRequestId = null
    }
}

/**
 * Owns ViewModels for one auth branch only.
 *
 * Clearing this store stops link polling, course requests and lesson state as
 * soon as the user leaves that branch, so another account cannot reuse them.
 */
internal class SessionViewModelStoreOwner : ViewModelStoreOwner {
    override val viewModelStore = ViewModelStore()

    fun clear() {
        viewModelStore.clear()
    }
}
