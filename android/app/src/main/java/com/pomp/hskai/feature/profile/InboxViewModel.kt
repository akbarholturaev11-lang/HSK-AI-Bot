package com.pomp.hskai.feature.profile

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.time.serverInstant
import com.pomp.hskai.data.api.AndroidInboxResponse
import com.pomp.hskai.data.api.InboxNoticeDto
import com.pomp.hskai.data.api.InboxPaymentDto
import com.pomp.hskai.data.repository.FeatureRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class InboxRow(
    val id: String,
    val createdAt: String,
    val notice: InboxNoticeDto? = null,
    val payment: InboxPaymentDto? = null,
    val action: String = "",
)

/** Different source tables can have the same numeric id. No unread count is inferred. */
internal fun inboxRows(feed: AndroidInboxResponse, externalCheckout: Boolean): List<InboxRow> {
    val rows = feed.notifications.map {
        // The stored action is "rating", which versions without Friends open.
        val action = when {
            it.key == "friend_request" || it.key == "friend_accepted" -> "friends"
            it.key.startsWith("friend_quest_") || it.key.startsWith("friend_nudge") -> "quests"
            else -> it.action
        }
        InboxRow("course-${it.id}", it.createdAt, notice = it, action = action)
    } +
        feed.notices.map { InboxRow("account-${it.id}", it.createdAt, notice = it, action = it.action) }
    val payments = (feed.paymentReviews + listOfNotNull(feed.paymentAction)).distinctBy { it.paymentId }
        .filter { it.status == "approved" || it.status == "rejected" }
        .map {
            InboxRow("payment-${it.paymentId}", it.reviewedAt, payment = it, action = when {
                it.status == "approved" -> "course"
                externalCheckout && feed.paymentAction?.paymentId == it.paymentId ->
                    if (it.planType == "hsk30_unlock") "hsk30_subscription" else "subscription"
                else -> ""
            })
        }
    return (rows.filter { externalCheckout || it.action !in setOf("subscription", "hsk30_subscription") } + payments)
        .sortedByDescending { runCatching { serverInstant(it.createdAt).toEpochMilli() }.getOrDefault(0) }
}

data class InboxUiState(
    val loading: Boolean = false,
    val feed: AndroidInboxResponse? = null,
    val error: ApiError? = null,
)

/** Scoped to the authenticated session by MainActivity; never stored on disk. */
class InboxViewModel(private val repository: FeatureRepository) : ViewModel() {
    private val mutableState = MutableStateFlow(InboxUiState())
    val state = mutableState.asStateFlow()

    fun load() {
        if (state.value.loading) return
        mutableState.update { it.copy(loading = true, error = null) }
        viewModelScope.launch {
            val result = repository.notifications()
            mutableState.update {
                when (result) {
                    is ApiResult.Success -> if (result.value.ok) InboxUiState(feed = result.value)
                        else it.copy(loading = false, error = ApiError.Unknown)
                    is ApiResult.Failure -> it.copy(loading = false, error = result.error)
                }
            }
        }
    }

    class Factory(private val repository: FeatureRepository) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T = InboxViewModel(repository) as T
    }
}
