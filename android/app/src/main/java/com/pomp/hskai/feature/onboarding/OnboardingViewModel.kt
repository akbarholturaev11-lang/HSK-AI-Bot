package com.pomp.hskai.feature.onboarding

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidOnboardingCompleteDto
import com.pomp.hskai.data.api.AndroidOnboardingStatusDto
import java.io.IOException
import com.pomp.hskai.data.repository.OnboardingRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.Job

data class OnboardingFlowState(
    val loading: Boolean = true,
    val completed: Boolean = false,
    val ui: OnboardingUiState = OnboardingUiState(),
    val error: ApiError? = null,
    val launch: AndroidOnboardingCompleteDto? = null,
)

/** Legacy Mini App form or the live PWA Li scene order, behind the existing native flag. */
internal class OnboardingViewModel(
    private val repository: OnboardingRepository,
    private val language: String,
    private val guestPreview: AndroidOnboardingStatusDto? = null,
    initialDraft: GuestLiDraft? = null,
    private val onGuestReady: (suspend (GuestLiDraft) -> Unit)? = null,
    private val claimGuestDraft: (suspend () -> GuestLiDraft?)? = null,
) : ViewModel() {

    private val _state = MutableStateFlow(OnboardingFlowState())
    val state: StateFlow<OnboardingFlowState> = _state.asStateFlow()
    private var statusGeneration = 0L
    private var liRead: Job? = null
    private var liMetadataChecked = false

    /** An ask that was answered does not return in this run, whatever the answer was. */
    private val answeredAsks = mutableSetOf<LiOnboardingScene>()

    private var checkedGuestDraft = false
    private var claimingGuestDraft = false

    init {
        if (guestPreview == null) loadStatus()
        else _state.update { initial ->
            val state = initial.withStatus(guestPreview)
            val preview = state.ui.copy(selectedTrack = "hsk20", selectedLevel = "")
            val restored = initialDraft?.takeIf {
                it.track != "hsk30" || (preview.hsk30Enabled && it.level in preview.hsk30LiveLevels)
            }
            state.copy(ui = restored?.applyTo(preview)?.copy(step = LiOnboardingScene.Profile.ordinal) ?: preview)
        }
    }

    /** Refresh behind the current screen after connectivity changes. */
    fun loadStatus(showSplash: Boolean = true) {
        if (guestPreview != null || _state.value.ui.submitting || claimingGuestDraft || liRead?.isActive == true) return
        val generation = ++statusGeneration
        val claim = if (checkedGuestDraft) null else claimGuestDraft
        claimingGuestDraft = claim != null
        if (showSplash) _state.update { it.copy(loading = true, error = null) }
        viewModelScope.launch {
            val (result, verified) = try {
                repository.statusWithDraft(claim)
            } finally {
                claimingGuestDraft = false
            }
            if (generation != statusGeneration) return@launch
            when (result) {
                is ApiResult.Success -> {
                    val status = result.value
                    checkedGuestDraft = status.ok
                    _state.update { it.withStatus(status) }
                    if (verified != null && status.ok && status.liEnabled && !status.completed) {
                        val draft = verified.draft
                        val trackAllowed = draft.track != "hsk30" ||
                            (status.hsk30.allowed && status.hsk30.enabled && draft.level in status.hsk30.liveLevels)
                        _state.update { state ->
                            val restored = draft.applyTo(state.ui)
                            state.copy(ui = if (trackAllowed) restored.copy(step = LiOnboardingScene.Profile.ordinal)
                                else restored.copy(step = LiOnboardingScene.Version.ordinal, selectedTrack = "hsk20", selectedLevel = ""))
                        }
                        if (trackAllowed) submit(verified.token)
                    }
                }
                is ApiResult.Failure -> _state.update {
                    it.copy(loading = false, error = result.error)
                }
            }
        }
    }

    private fun OnboardingFlowState.withStatus(status: AndroidOnboardingStatusDto): OnboardingFlowState {
        val liveHsk30Levels = status.hsk30.liveLevels.filter { it in HSK30_LEVELS }
        val hasLiveHsk30 = status.hsk30.enabled && liveHsk30Levels.isNotEmpty()
        val serverLevel = normalizeLevel(status.level)
        val selectedTrack = when {
            hasLiveHsk30 && serverLevel in HSK30_LEVELS && (status.completed || status.hsk30.allowed) -> "hsk30"
            !status.completed && hasLiveHsk30 && status.hsk30.allowed -> "hsk30"
            else -> "hsk20"
        }
        val selectedLevel = when {
            selectedTrack == "hsk30" && serverLevel in liveHsk30Levels -> serverLevel
            selectedTrack == "hsk30" -> liveHsk30Levels.first()
            serverLevel in HSK20_LEVELS -> serverLevel
            else -> "beginner"
        }
        // Unsaved server defaults are not answers to the five Li questions.
        // Refresh only metadata after first entry; Back/retry must retain real choices.
        val choices = when {
            status.liEnabled && !status.completed && ui.liEnabled -> ui
            status.liEnabled && !status.completed -> ui.copy(
                selectedTrack = "hsk20", selectedLevel = "", selectedGoal = "",
                selectedGoals = emptyList(), dailyMinutes = 0, preferredFocus = "", streakTargetDays = 0,
            )
            else -> ui.copy(
                selectedTrack = selectedTrack, selectedLevel = selectedLevel,
                selectedGoals = status.profile.goals.filter(::validGoal).ifEmpty { listOf(status.profile.goal.takeIf(::validGoal) ?: "hsk_exam") },
                dailyMinutes = status.profile.dailyMinutes.takeIf { it in setOf(5, 10, 15, 20, 30) } ?: 10,
                preferredFocus = status.profile.preferredFocus ?: "none",
                streakTargetDays = status.profile.streakTargetDays ?: 7,
                selectedGoal = status.profile.goal.takeIf(::validGoal) ?: "hsk_exam",
            )
        }
        return copy(
            loading = false,
            completed = status.ok && status.completed,
            ui = choices.copy(
                liEnabled = status.liEnabled,
                step = if (status.liEnabled) ui.step else ui.step.coerceAtMost(3),
                hsk30Enabled = hasLiveHsk30,
                hsk30Allowed = status.hsk30.allowed,
                hsk30LiveLevels = liveHsk30Levels.ifEmpty { listOf("nhsk1") },
                hsk30IsNew = status.hsk30.newBadge.isNew,
                hsk30PaymentEnabled = status.hsk30.paymentEnabled,
                hsk30PriceTjs = status.hsk30.priceTjs.coerceAtLeast(0),
                hsk30PriceDisplay = status.hsk30.priceDisplay,
                // Once the questions are saved the server has nothing left to open here.
                optin = status.optin || status.completed && ui.optin,
            ),
            error = if (status.ok) null else ApiError.Unknown,
        )
    }

    fun selectTrack(track: String) {
        val current = _state.value.ui
        if (current.submitting || track !in TRACKS) return
        if (track == current.selectedTrack) return
        if (track == "hsk30" && !current.hsk30Enabled) return
        val levels = if (track == "hsk30") current.hsk30LiveLevels else HSK20_LEVELS.toList()
        val selected = current.selectedLevel.takeIf { it in levels }
            ?: if (track == "hsk30") levels.firstOrNull().orEmpty().ifBlank { "nhsk1" }
            else "beginner"
        _state.update {
            it.copy(ui = it.ui.copy(
                selectedTrack = track,
                selectedLevel = if (current.liEnabled) "" else selected,
                error = false,
            ))
        }
    }

    fun selectLevel(level: String) {
        val current = _state.value.ui
        val allowed = if (current.selectedTrack == "hsk30") current.hsk30LiveLevels else HSK20_LEVELS
        if (current.submitting || level !in allowed) return
        _state.update { it.copy(ui = it.ui.copy(selectedLevel = level, error = false)) }
    }

    fun selectGoal(goal: String) {
        if (_state.value.ui.submitting || !validGoal(goal)) return
        _state.update {
            val goals = if (!it.ui.liEnabled) listOf(goal) else when {
                goal !in it.ui.selectedGoals -> it.ui.selectedGoals + goal
                else -> it.ui.selectedGoals - goal
            }
            it.copy(ui = it.ui.copy(selectedGoal = goals.firstOrNull().orEmpty(), selectedGoals = goals, error = false))
        }
    }

    fun back() {
        if (_state.value.ui.submitting || _state.value.launch != null) return
        ++statusGeneration
        liRead?.cancel()
        _state.update {
            val previous = when (it.ui.liScene.takeIf { _ -> it.ui.liEnabled }) {
                // The way back is a question, never an ask.
                LiOnboardingScene.Focus, in LI_ASKS -> LiOnboardingScene.Time.ordinal
                else -> (it.ui.step - 1).coerceAtLeast(0)
            }
            it.copy(error = null, ui = it.ui.copy(step = previous, error = false))
        }
    }

    /** [asks] tells which asks fit this phone now; it is read only where they could stand. */
    fun next(asks: () -> Set<LiOnboardingScene> = { emptySet() }) {
        val current = _state.value
        if (current.completed || current.ui.submitting || current.launch != null) return
        if (current.ui.liEnabled) {
            if (!current.ui.liCanContinue) return
            when (current.ui.liScene) {
                LiOnboardingScene.Intro -> {
                    _state.update { it.copy(ui = it.ui.copy(step = LiOnboardingScene.Version.ordinal, error = false)) }
                    refreshLiTracks()
                }
                LiOnboardingScene.Time, LiOnboardingScene.Remind, LiOnboardingScene.Widget -> {
                    val scene = current.ui.liScene
                    if (scene in LI_ASKS) answeredAsks += scene
                    val fitting = if (current.ui.optin) asks() else emptySet()
                    val following = LI_ASKS.firstOrNull { it > scene && it in fitting && it !in answeredAsks }
                        ?: LiOnboardingScene.Focus
                    _state.update { it.copy(ui = it.ui.copy(step = following.ordinal, error = false)) }
                }
                LiOnboardingScene.Profile -> submit()
                LiOnboardingScene.Streak -> {
                    _state.update { it.copy(ui = it.ui.copy(step = LiOnboardingScene.Profile.ordinal)) }
                    if (guestPreview != null) submit()
                }
                else -> _state.update { it.copy(ui = it.ui.copy(step = it.ui.step + 1, error = false)) }
            }
            return
        }
        if (current.ui.step < 3) {
            _state.update { it.copy(ui = it.ui.copy(step = it.ui.step + 1, error = false)) }
            return
        }
        submit()
    }

    /** The entry already supplied metadata. Revalidate once without blocking local choices. */
    private fun refreshLiTracks() {
        if (liMetadataChecked || liRead?.isActive == true) return
        val generation = ++statusGeneration
        liRead = viewModelScope.launch {
            val result = if (guestPreview != null) {
                repository.guestPreview(requireEnabled = false)?.let { ApiResult.Success(it) } ?: ApiResult.Failure(ApiError.Offline)
            } else repository.status()
            if (generation != statusGeneration) return@launch
            when (result) {
                is ApiResult.Success -> {
                    if (!result.value.ok) return@launch
                    liMetadataChecked = true
                    _state.update {
                        val fresh = it.withStatus(result.value)
                        if (!fresh.ui.liEnabled) fresh
                        else if (fresh.ui.selectedTrack == "hsk30" &&
                            (!fresh.ui.hsk30Enabled || (fresh.ui.selectedLevel.isNotBlank() && fresh.ui.selectedLevel !in fresh.ui.hsk30LiveLevels))) {
                            fresh.copy(ui = fresh.ui.copy(step = LiOnboardingScene.Version.ordinal,
                                selectedTrack = "hsk20", selectedLevel = ""))
                        } else fresh
                    }
                }
                // Existing entry metadata still renders the form. Saving rechecks real access/rollout.
                is ApiResult.Failure -> Unit
            }
        }
    }

    fun selectDailyMinutes(value: Int) {
        if (!_state.value.ui.submitting && value in setOf(5, 10, 15, 20, 30))
            _state.update { it.copy(ui = it.ui.copy(dailyMinutes = value)) }
    }

    fun selectFocus(value: String) {
        if (!_state.value.ui.submitting && value in setOf("speaking", "listening", "vocabulary", "grammar", "none"))
            _state.update { it.copy(ui = it.ui.copy(preferredFocus = value)) }
    }

    fun selectStreak(value: Int) {
        if (!_state.value.ui.submitting && value in setOf(7, 14, 30, 50))
            _state.update { it.copy(ui = it.ui.copy(streakTargetDays = value)) }
    }

    fun finishIntro() {
        if (_state.value.launch?.ok == true) _state.update { it.copy(completed = true) }
    }

    private fun submit(guestResumeToken: String? = null) {
        if (_state.value.ui.liEnabled && !_state.value.ui.liChoicesComplete) return
        statusGeneration++
        val current = _state.value.ui
        _state.update { it.copy(error = null, ui = current.copy(submitting = true, error = false)) }
        viewModelScope.launch {
            if (guestPreview != null) {
                try {
                    onGuestReady?.invoke(GuestLiDraft.from(current))
                    _state.update { it.copy(ui = it.ui.copy(submitting = false)) }
                } catch (_: IOException) {
                    _state.update { it.copy(ui = it.ui.copy(submitting = false, error = true)) }
                }
                return@launch
            }
            when (
                val result = repository.complete(
                    level = current.selectedLevel,
                    goal = current.selectedGoal,
                    language = language,
                    dailyMinutes = current.dailyMinutes,
                    goals = current.selectedGoals.takeIf { current.liEnabled },
                    streakTargetDays = current.streakTargetDays.takeIf { current.liEnabled },
                    preferredFocus = current.preferredFocus.takeIf { current.liEnabled },
                    guestResumeToken = guestResumeToken,
                )
            ) {
                is ApiResult.Success -> {
                    val launch = result.value
                    if (launch.ok) {
                        _state.update {
                            it.copy(
                                completed = !current.liEnabled,
                                launch = launch,
                                error = null,
                                ui = it.ui.copy(submitting = false, error = false, step = if (current.liEnabled) LiOnboardingScene.ProIntro.ordinal else it.ui.step),
                            )
                        }
                    } else {
                        _state.update {
                            it.copy(
                                error = ApiError.Unknown,
                                ui = it.ui.copy(submitting = false, error = true),
                            )
                        }
                    }
                }
                is ApiResult.Failure -> {
                    _state.update {
                        it.copy(error = result.error, ui = it.ui.copy(submitting = false, error = true))
                    }
                    when ((result.error as? ApiError.Server)?.code) {
                        "android_li_onboarding_disabled" -> loadStatus(showSplash = false)
                        "android_li_guest_not_fresh" -> {
                            _state.update { it.copy(ui = it.ui.copy(step = 0, error = false)) }
                            loadStatus(showSplash = false)
                        }
                        "android_li_guest_track_locked" -> _state.update {
                            it.copy(ui = it.ui.copy(step = LiOnboardingScene.Version.ordinal, selectedTrack = "hsk20", selectedLevel = ""))
                        }
                    }
                }
            }
        }
    }

    private fun normalizeLevel(level: String): String {
        val normalized = level.lowercase()
        return if (normalized in LEVELS) normalized else "beginner"
    }

    private fun validGoal(goal: String) = goal in GOALS

    class Factory(
        private val repository: OnboardingRepository,
        private val language: String,
        private val guestPreview: AndroidOnboardingStatusDto? = null,
        private val initialDraft: GuestLiDraft? = null,
        private val onGuestReady: (suspend (GuestLiDraft) -> Unit)? = null,
        private val claimGuestDraft: (suspend () -> GuestLiDraft?)? = null,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T =
            OnboardingViewModel(repository, language, guestPreview, initialDraft, onGuestReady, claimGuestDraft) as T
    }

    private companion object {
        val TRACKS = setOf("hsk20", "hsk30")
        val HSK20_LEVELS = setOf("beginner", "hsk1", "hsk2", "hsk3", "hsk4")
        val HSK30_LEVELS = setOf("nhsk1", "nhsk2", "nhsk3")
        val LEVELS = HSK20_LEVELS + HSK30_LEVELS
        val GOALS = setOf("hsk_exam", "study_china", "work_china", "daily_communication", "travel")
    }
}
