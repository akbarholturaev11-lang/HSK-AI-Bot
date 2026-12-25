package com.pomp.hskai.feature.profile

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidProfileResponse
import com.pomp.hskai.data.api.AndroidTrialDto
import com.pomp.hskai.data.api.LoopCollectionDto
import com.pomp.hskai.data.repository.FeatureRepository
import com.pomp.hskai.data.repository.LearningLoopRepository
import com.pomp.hskai.data.repository.LoopCollectionOutcome
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ProfileUiState(
    val isLoading: Boolean = true,
    val profile: AndroidProfileResponse? = null,
    /** Serverning javobi: bu odam 7 kunlik bepul Pro ola oladimi. */
    val trial: AndroidTrialDto? = null,
    val trialLoading: Boolean = true,
    val trialStatusError: ApiError? = null,
    /** Trial boshlanayotgan lahza — tugma ikki marta bosilmasin. */
    val trialStarting: Boolean = false,
    /** Server rad etsa sababi. Jimgina "hech narsa bo'lmadi" eng yomon variant. */
    val trialError: String = "",
    val profileSaving: Boolean = false,
    val profileRevision: Int = 0,
    val error: ApiError? = null,
    /**
     * Learning Loop «So'zlarim» (D5, read only). Null hides the block: the
     * control arm, the experiment switched off, or nothing read yet.
     */
    val words: LoopCollectionDto? = null,
    val wordsLoading: Boolean = false,
    /** A read answered (ready or off); until then the next Profile visit reads again. */
    val wordsRead: Boolean = false,
)

class ProfileViewModel(
    private val repository: FeatureRepository,
    private val learningLoopRepository: LearningLoopRepository? = null,
) : ViewModel() {

    private val _state = MutableStateFlow(ProfileUiState())
    val state: StateFlow<ProfileUiState> = _state.asStateFlow()
    private var loadGeneration = 0L
    private var trialGeneration = 0L
    private var trialJob: kotlinx.coroutines.Job? = null
    private var profileJob: kotlinx.coroutines.Job? = null
    private var wordsGeneration = 0L

    init {
        load()
    }

    fun load() {
        val generation = ++loadGeneration
        profileJob?.cancel()
        _state.update { it.copy(isLoading = true, error = null) }
        loadTrial()
        profileJob = viewModelScope.launch {
            val result = repository.profile()
            if (generation != loadGeneration) return@launch
            _state.update {
                it.copy(isLoading = false,
                    profile = (result as? ApiResult.Success)?.value ?: it.profile,
                    error = (result as? ApiResult.Failure)?.error)
            }
        }
    }

    fun loadTrial() {
        val generation = ++trialGeneration
        trialJob?.cancel()
        _state.update { it.copy(trialLoading = true, trialStatusError = null, trial = null) }
        trialJob = viewModelScope.launch {
            val result = repository.trialStatus()
            if (generation != trialGeneration) return@launch
            _state.update {
                it.copy(trialLoading = false,
                    trial = (result as? ApiResult.Success)?.value?.trial,
                    trialStatusError = (result as? ApiResult.Failure)?.error)
            }
        }
    }

    fun saveProfile(displayName: String, avatarKey: String) {
        if (_state.value.profileSaving) return
        val generation = loadGeneration
        _state.update { it.copy(profileSaving = true, error = null) }
        viewModelScope.launch {
            when (val result = repository.updateProfile(displayName, avatarKey)) {
                is ApiResult.Success -> {
                    // A read started before the save cannot undo the canonical
                    // profile returned by this completed mutation.
                    val refreshedDuringSave = generation != loadGeneration
                    loadGeneration++
                    _state.update {
                        it.copy(
                            isLoading = false,
                            // A newer course/access read may already be on
                            // screen. An older save response must not undo it.
                            profile = if (refreshedDuringSave) it.profile else result.value,
                            profileSaving = false,
                            profileRevision = it.profileRevision + 1,
                        )
                    }
                    if (refreshedDuringSave) load()
                }
                is ApiResult.Failure -> {
                    val refreshedDuringSave = generation != loadGeneration
                    // Only invalidate reads that preceded this save. A newer
                    // access refresh must still be allowed to finish.
                    if (!refreshedDuringSave) loadGeneration++
                    _state.update {
                        it.copy(
                            isLoading = if (refreshedDuringSave) it.isLoading else false,
                            profileSaving = false,
                            error = result.error,
                        )
                    }
                }
            }
        }
    }

    /**
     * 7 kunlik bepul Pro. Muvaffaqiyatda profil qayta yuklanadi, chunki obuna
     * holati ham, limitlar ham o'zgargan bo'ladi.
     */
    fun startTrial(door: String? = null) {
        if (_state.value.trialStarting) return
        _state.update { it.copy(trialStarting = true, trialError = "") }
        viewModelScope.launch {
            when (val result = repository.trialStart(door)) {
                is ApiResult.Success ->
                    if (result.value.ok) {
                        _state.update { it.copy(trialStarting = false) }
                        load()
                    } else {
                        _state.update {
                            it.copy(trialStarting = false, trialError = result.value.error)
                        }
                    }

                is ApiResult.Failure ->
                    _state.update {
                        it.copy(trialStarting = false, trialError = result.error.toString())
                    }
            }
        }
    }

    /**
     * Reads the words block once Profile is actually on screen, and again on
     * [force] (pull-to-refresh, its own refresh button). A failed read keeps
     * the numbers already shown.
     */
    fun loadWords(force: Boolean = false) {
        val repo = learningLoopRepository ?: return
        val current = _state.value
        if (current.wordsLoading || (!force && current.wordsRead)) return
        val generation = ++wordsGeneration
        _state.update { it.copy(wordsLoading = true) }
        viewModelScope.launch {
            val outcome = repo.collection()
            if (generation != wordsGeneration) return@launch
            _state.update {
                when (outcome) {
                    is LoopCollectionOutcome.Ready -> it.copy(wordsLoading = false, wordsRead = true, words = outcome.collection)
                    LoopCollectionOutcome.Off -> it.copy(wordsLoading = false, wordsRead = true, words = null)
                    LoopCollectionOutcome.Failed -> it.copy(wordsLoading = false)
                }
            }
        }
    }

    class Factory(
        private val repository: FeatureRepository,
        private val learningLoopRepository: LearningLoopRepository? = null,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T =
            ProfileViewModel(repository, learningLoopRepository) as T
    }
}
