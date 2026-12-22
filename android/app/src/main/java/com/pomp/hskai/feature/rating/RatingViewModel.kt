package com.pomp.hskai.feature.rating

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.ChallengeDto
import com.pomp.hskai.data.api.RatingResponse
import com.pomp.hskai.data.api.ReferralOverviewResponse
import com.pomp.hskai.data.repository.FeatureRepository
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** The two lists the Mini App's Reyting tab switches between. */
enum class RatingTab { LEAGUE, FRIENDS }

/** The server distinguishes a delivered Telegram invite from an app-only duel. */
enum class ChallengeDelivery { TELEGRAM_SENT, APP_ONLY }

data class RatingUiState(
    val isLoading: Boolean = true,
    val tab: RatingTab = RatingTab.LEAGUE,
    /** Friends were opened from the league, so Back returns to it. */
    val friendsFromLeague: Boolean = false,
    val rating: RatingResponse? = null,
    val referral: ReferralOverviewResponse? = null,
    /** Duels this learner is part of: waiting on them, or on the other side. */
    val challenges: List<ChallengeDto> = emptyList(),
    val isChallengeBusy: Boolean = false,
    val challengesLoading: Boolean = false,
    val challengesError: ApiError? = null,
    val challengeDelivery: ChallengeDelivery? = null,
    val challengeError: ApiError? = null,
    val referralError: ApiError? = null,
    val error: ApiError? = null,
) {
    val pendingChallenges: List<ChallengeDto>
        get() = challenges.filter { it.status == "pending" && it.viewerRole == "opponent" }

    val activeChallenges: List<ChallengeDto>
        get() = challenges.filter { it.status == "accepted" && !it.viewerDone }
}

class RatingViewModel(
    private val repository: FeatureRepository,
) : ViewModel() {

    private val _state = MutableStateFlow(RatingUiState())
    val state: StateFlow<RatingUiState> = _state.asStateFlow()

    private var hasLoaded = false
    private var loadInFlight = false

    /**
     * Startup must not fetch the whole rating surface before the learner opens it.
     * MainActivity calls this on the first Rating-tab entry.
     */
    fun ensureLoaded() {
        if (!hasLoaded && !loadInFlight) load()
    }

    /** Keep background/profile changes from waking a tab that was never opened. */
    fun refreshIfLoaded() {
        if (hasLoaded) load()
    }

    fun selectTab(tab: RatingTab) {
        _state.update { it.copy(tab = tab, friendsFromLeague = false) }
    }

    fun openFriendsFromLeague() {
        _state.update { it.copy(tab = RatingTab.FRIENDS, friendsFromLeague = true) }
    }

    fun load() {
        if (loadInFlight) return
        loadInFlight = true
        loadChallenges()
        _state.update { it.copy(isLoading = true, referralError = null, error = null) }
        viewModelScope.launch {
            try {
            val rating = async { repository.rating() }
            val referral = async { repository.referral() }

            val ratingResult = rating.await()
            val referralResult = referral.await()

            _state.update {
                it.copy(
                    isLoading = false,
                    rating = (ratingResult as? ApiResult.Success)?.value ?: it.rating,
                    referral = (referralResult as? ApiResult.Success)?.value ?: it.referral,
                    referralError = (referralResult as? ApiResult.Failure)?.error,
                    error = (ratingResult as? ApiResult.Failure)?.error,
                )
            }
            hasLoaded = ratingResult is ApiResult.Success
            } finally {
                loadInFlight = false
            }
        }
    }

    /** Inbox entry must not wake leaderboard/referral reads. */
    fun loadChallenges() {
        if (_state.value.challengesLoading) return
        _state.update { it.copy(challengesLoading = true, challengesError = null) }
        viewModelScope.launch {
            val result = repository.challenges()
            _state.update {
                it.copy(
                    challengesLoading = false,
                    challenges = (result as? ApiResult.Success)?.value?.items ?: it.challenges,
                    challengesError = (result as? ApiResult.Failure)?.error,
                )
            }
        }
    }

    /** Challenges the learner behind an opaque server-approved reference. */
    fun challenge(opponentRef: String, level: String, language: String) {
        if (opponentRef.isBlank() || _state.value.isChallengeBusy) return
        _state.update {
            it.copy(
                isChallengeBusy = true,
                challengeDelivery = null,
                challengeError = null,
            )
        }
        viewModelScope.launch {
            val result = repository.createChallenge(opponentRef, level, language)
            _state.update {
                it.copy(
                    isChallengeBusy = false,
                    challengeDelivery = (result as? ApiResult.Success)?.let { success ->
                        if (success.value.notificationSent) {
                            ChallengeDelivery.TELEGRAM_SENT
                        } else {
                            ChallengeDelivery.APP_ONLY
                        }
                    },
                    challengeError = (result as? ApiResult.Failure)?.error,
                )
            }
            if (result is ApiResult.Success) load()
        }
    }

    fun clearChallengeFeedback() {
        _state.update { it.copy(challengeDelivery = null, challengeError = null) }
    }

    fun respond(challengeId: Int, accept: Boolean) {
        if (_state.value.isChallengeBusy) return
        _state.update { it.copy(isChallengeBusy = true, challengesError = null) }
        viewModelScope.launch {
            val result = repository.respondToChallenge(challengeId, accept)
            _state.update {
                it.copy(
                    isChallengeBusy = false,
                    challengesError = (result as? ApiResult.Failure)?.error,
                )
            }
            if (result is ApiResult.Success) loadChallenges()
        }
    }

    class Factory(
        private val repository: FeatureRepository,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T =
            RatingViewModel(repository) as T
    }
}
