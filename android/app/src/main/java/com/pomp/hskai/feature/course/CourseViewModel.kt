package com.pomp.hskai.feature.course

import androidx.annotation.StringRes
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.pomp.hskai.R
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.QuestChestResponse
import com.pomp.hskai.data.api.QuestFriendRequest
import com.pomp.hskai.data.api.QuestFriendResponse
import com.pomp.hskai.data.repository.CourseMapSnapshot
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.domain.model.CourseMap
import com.pomp.hskai.domain.model.QuestChestState
import com.pomp.hskai.domain.model.QuestInvite
import com.pomp.hskai.domain.model.QuestPerson
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

data class CourseTrackSwitchCompletion(val track: String, val level: String)

/** What an opened quest chest gave. */
sealed interface QuestReward {
    data class Xp(val value: Int) : QuestReward
    data object Freeze : QuestReward
}

data class QuestOpening(
    /** `null` until the server has answered: the chest is still closed. */
    val rewards: List<QuestReward>? = null,
    /** The month badge this chest completed (`2026-12`); it has a screen of its own after the reward. */
    val badge: String? = null,
    val showsBadge: Boolean = false,
    /** Whose week it was too: the chest of a shared week opens between the two. */
    val friend: QuestPerson? = null,
)

data class CourseUiState(
    val isLoading: Boolean = true,
    val isRefreshing: Boolean = false,
    val snapshot: CourseMapSnapshot? = null,
    val error: ApiError? = null,
    val isOpeningChest: Boolean = false,
    val chestRewardXp: Int? = null,
    /** ALR-10: the chest gave a freeze rather than XP (`reward_type == "freeze"`). */
    val chestRewardIsFreeze: Boolean = false,
    val chestError: ApiError? = null,
    /** The full-screen quest chest: closed while the server answers, then its reward. */
    val questOpening: QuestOpening? = null,
    /** Why the last quest chest did not open; the host says it once. */
    val questError: ApiError? = null,
    /** The week with a friend: what the page asks, a command under way, what it did, and a week that has just begun. */
    val questSheet: QuestSheet? = null,
    val questSending: Boolean = false,
    @StringRes val questNotice: Int? = null,
    val questBegan: QuestPerson? = null,
    val isSwitchingTrack: Boolean = false,
    val trackError: ApiError? = null,
    /** Published only after the fresh server map confirms the requested track. */
    val completedTrackSwitch: CourseTrackSwitchCompletion? = null,
    val isClaimingHsk30Promo: Boolean = false,
    val hsk30PromoVisible: Boolean = false,
    val hasAttemptedHsk30Promo: Boolean = false,
    /** Real server-map LOCKED -> non-LOCKED transition awaiting one reveal. */
    val unlockedLessonOrder: Int? = null,
) {
    val map get() = snapshot?.map
    val isStale get() = snapshot?.isStale == true

    /** A chest is opening or shows its reward. */
    val chestOnScreen get() = questOpening != null || isOpeningChest || chestRewardXp != null
}

/** One server course map owns path, daily plan, XP, streak and reward state. */
class CourseViewModel(
    private val repository: CourseRepository,
    private val elapsedMillis: () -> Long = { System.nanoTime() / 1_000_000 },
) : ViewModel(), QuestFriendActions {
    /** Which Quests progress has already moved before the learner's eyes. */
    internal val questsSeen = QuestsSeen()


    private val _state = MutableStateFlow(CourseUiState())
    val state: StateFlow<CourseUiState> = _state.asStateFlow()
    private val courseMapRefreshMutex = Mutex()
    private data class TrackSwitchRequest(val track: String, val level: String?)
    private var lastTrackSwitchRequest: TrackSwitchRequest? = null
    private var pendingTrackConfirmation: TrackSwitchRequest? = null
    private var refreshQueued = false
    private var freshMapAtMillis: Long? = null

    init {
        load()
    }

    /**
     * The Course tab coming into view is not news from the server (NXT-001
     * 3.5). It joins a read already in flight and leaves alone a map that
     * landed a moment ago, so a cold start, the first map's level arriving or
     * a quick tab hop costs no second GET. A change the learner or the server
     * just made (payment, lesson, track switch, back online) still calls
     * [load], which queues one more read behind the one in flight.
     */
    fun refreshOnShow() {
        val current = _state.value
        if (current.isRefreshing || current.isSwitchingTrack) return
        val freshAt = freshMapAtMillis
        if (freshAt != null && elapsedMillis() - freshAt < SHOW_REFRESH_WINDOW_MILLIS) return
        load()
    }

    fun load() {
        if (_state.value.isRefreshing || _state.value.isSwitchingTrack) {
            // An approval can arrive after the in-flight request read access.
            // One later GET must observe it even when several callers refresh.
            refreshQueued = true
            return
        }
        refreshQueued = false
        val confirmation = pendingTrackConfirmation
        _state.update {
            it.copy(
                isLoading = it.snapshot == null,
                isRefreshing = true,
                error = null,
                isSwitchingTrack = confirmation != null,
                trackError = if (confirmation != null) null else it.trackError,
            )
        }
        viewModelScope.launch { refreshCourseMap(confirmation) }
    }

    private suspend fun refreshCourseMap(confirmTrackSwitch: TrackSwitchRequest? = null) {
        courseMapRefreshMutex.withLock {
            _state.update {
                it.copy(
                    isLoading = it.snapshot == null,
                    isRefreshing = true,
                    error = null,
                )
            }
            // Draw the previous map first when there is nothing on screen yet.
            // The refresh below replaces it a moment later; the point is that
            // the learner is looking at their course while it happens instead
            // of at an empty screen.
            if (_state.value.snapshot == null && confirmTrackSwitch == null) {
                repository.cachedCourseMap()?.let { cached ->
                    _state.update {
                        if (it.snapshot == null) it.copy(isLoading = false, snapshot = cached) else it
                    }
                }
            }
            when (val result = repository.courseMap()) {
                is ApiResult.Success -> {
                    val map = result.value.map
                    val mapTrack = map.hsk30?.activeTrack
                        ?: if (map.level.startsWith("nhsk", ignoreCase = true)) "hsk30" else "hsk20"
                    val levelTrack = if (map.level.startsWith("nhsk", ignoreCase = true)) "hsk30" else "hsk20"
                    val confirmationError = if (confirmTrackSwitch != null && (
                        result.value.isStale ||
                            mapTrack != confirmTrackSwitch.track ||
                            levelTrack != confirmTrackSwitch.track ||
                            (confirmTrackSwitch.level != null && map.level != confirmTrackSwitch.level)
                    )) {
                        result.value.refreshError ?: ApiError.Unknown
                    } else null
                    if (confirmTrackSwitch != null && confirmationError == null) {
                        pendingTrackConfirmation = null
                    }
                    freshMapAtMillis = if (!result.value.isStale && confirmationError == null) {
                        elapsedMillis()
                    } else null
                    _state.update { current ->
                        val previous = current.snapshot
                        val unlockedOrder = if (
                            confirmTrackSwitch == null &&
                            previous != null &&
                            !previous.isStale &&
                            !result.value.isStale
                        ) {
                            findNewlyUnlockedLesson(previous.map.lessons, result.value.map.lessons)
                        } else {
                            null
                        }
                        // A failed refresh answers with the saved map. The one on the screen is as
                        // new or newer (a chest was opened on it), so it stays and is only marked old.
                        val shown = previous?.takeIf {
                            result.value.isStale && confirmTrackSwitch == null && it.map.level == result.value.map.level
                        }
                        val next = if (shown == null) result.value else result.value.copy(map = shown.map)
                        current.copy(
                            isLoading = false,
                            isRefreshing = false,
                            // A committed switch makes the previous course unsafe
                            // to open. Keep ordinary offline fallback unchanged.
                            snapshot = if (confirmationError == null) next else null,
                            error = confirmationError,
                            isSwitchingTrack = if (confirmTrackSwitch != null) false else current.isSwitchingTrack,
                            trackError = if (confirmTrackSwitch != null) confirmationError else current.trackError,
                            completedTrackSwitch = if (confirmTrackSwitch != null && confirmationError == null) {
                                CourseTrackSwitchCompletion(confirmTrackSwitch.track, map.level)
                            } else current.completedTrackSwitch,
                            unlockedLessonOrder = unlockedOrder,
                        )
                    }
                }

                is ApiResult.Failure -> _state.update {
                    freshMapAtMillis = null
                    it.copy(
                        isLoading = false,
                        isRefreshing = false,
                        snapshot = if (confirmTrackSwitch != null) null else it.snapshot,
                        error = result.error,
                        isSwitchingTrack = if (confirmTrackSwitch != null) false else it.isSwitchingTrack,
                        trackError = if (confirmTrackSwitch != null) result.error else it.trackError,
                    )
                }
            }
        }
        drainQueuedRefresh()
    }

    private fun drainQueuedRefresh() {
        if (refreshQueued && !_state.value.isRefreshing && !_state.value.isSwitchingTrack) {
            load()
        }
    }

    fun switchCourseTrack(targetTrack: String, level: String? = null) {
        val normalized = targetTrack.trim().lowercase()
        if (
            normalized !in setOf("hsk20", "hsk30") ||
            _state.value.isSwitchingTrack
        ) return
        val request = TrackSwitchRequest(normalized, level?.trim()?.lowercase())
        lastTrackSwitchRequest = request
        pendingTrackConfirmation = null
        _state.update {
            it.copy(isSwitchingTrack = true, trackError = null, completedTrackSwitch = null)
        }
        viewModelScope.launch {
            when (val result = repository.switchCourseTrack(request.track, request.level)) {
                is ApiResult.Success -> {
                    if (result.value.ok) {
                        pendingTrackConfirmation = request
                        refreshCourseMap(confirmTrackSwitch = request)
                    } else {
                        _state.update { it.copy(isSwitchingTrack = false, trackError = ApiError.Unknown) }
                    }
                }
                is ApiResult.Failure -> _state.update {
                    it.copy(isSwitchingTrack = false, trackError = result.error)
                }
            }
            drainQueuedRefresh()
        }
    }

    /** Once the POST committed, retry only its confirmation, never reset progress again. */
    fun retryTrackSwitch() {
        if (_state.value.isRefreshing || _state.value.isSwitchingTrack) return
        if (pendingTrackConfirmation != null) {
            load()
        } else {
            lastTrackSwitchRequest?.let { switchCourseTrack(it.track, it.level) }
        }
    }

    fun consumeTrackError() {
        _state.update { it.copy(trackError = null) }
    }

    fun consumeTrackSwitchCompletion() {
        _state.update { it.copy(completedTrackSwitch = null) }
    }

    fun markHsk30PromoShown() {
        val current = _state.value
        val promo = current.map?.hsk30?.promo ?: return
        if (!promo.eligible || current.isStale || current.isRefreshing ||
            current.isClaimingHsk30Promo || current.hsk30PromoVisible ||
            current.hasAttemptedHsk30Promo
        ) return
        _state.update {
            it.copy(
                isClaimingHsk30Promo = true,
                hasAttemptedHsk30Promo = true,
            )
        }
        viewModelScope.launch {
            when (val result = repository.markHsk30PromoShown()) {
                is ApiResult.Success -> _state.update { state ->
                    val mark = result.value
                    val snapshot = state.snapshot
                    val hsk30 = snapshot?.map?.hsk30
                    state.copy(
                        isClaimingHsk30Promo = false,
                        hsk30PromoVisible = mark.ok && mark.recorded,
                        snapshot = if (mark.ok && snapshot != null && hsk30 != null) {
                            snapshot.copy(
                                map = snapshot.map.copy(
                                    hsk30 = hsk30.copy(
                                        promo = hsk30.promo.copy(
                                            eligible = mark.eligible,
                                            reason = mark.reason,
                                            recommendedLevel = mark.recommendedLevel,
                                            shownCount = mark.shownCount,
                                            maxShows = mark.maxShows,
                                        ),
                                    ),
                                ),
                            )
                        } else snapshot,
                    )
                }
                is ApiResult.Failure -> _state.update { it.copy(isClaimingHsk30Promo = false) }
            }
        }
    }

    fun dismissHsk30Promo() {
        _state.update { it.copy(hsk30PromoVisible = false) }
    }

    fun openRewardChest() {
        val chest = _state.value.map?.progress?.rewardChest ?: return
        if (!chest.ready || _state.value.isStale || _state.value.isOpeningChest) return
        _state.update { it.copy(isOpeningChest = true, chestError = null) }
        viewModelScope.launch {
            when (val result = repository.openRewardChest()) {
                is ApiResult.Success -> {
                    if (result.value.ok) {
                        _state.update {
                            it.copy(
                                isOpeningChest = false,
                                chestRewardXp = result.value.rewardValue.coerceAtLeast(0),
                                chestRewardIsFreeze = result.value.rewardType == "freeze",
                                chestError = null,
                            )
                        }
                        load()
                    } else {
                        _state.update {
                            it.copy(
                                isOpeningChest = false,
                                chestError = ApiError.Unknown,
                            )
                        }
                    }
                }

                is ApiResult.Failure -> _state.update {
                    it.copy(
                        isOpeningChest = false,
                        chestError = result.error,
                    )
                }
            }
        }
    }

    /** Opens the chest that waits in the plan card. */
    fun openQuestChest() {
        val chest = _state.value.map?.quests?.chest ?: return
        openQuest(chest.kind, chest.day)
    }

    /**
     * One earned chest after a lesson, without a tap (owner, 2026-12-25): the
     * plan's before the path's. One that is not on the map yet, or cannot open
     * now, stays where it waits.
     */
    fun openEarnedChest() {
        val map = _state.value.map?.takeIf { !_state.value.isStale } ?: return
        if (map.quests?.chest != null) openQuestChest() else openRewardChest()
    }

    /** Opens the chest of the week with the Panda. */
    fun openWeekChest() {
        val week = _state.value.map?.quests?.week?.takeIf { it.chest == QuestChestState.READY } ?: return
        openQuest(WEEK_CHEST, week.start, week.mate?.person)
    }

    /**
     * The answer carries the new XP and chests, so they change at once; [load]
     * then brings the rest of the map in step.
     */
    private fun openQuest(chest: String, day: String, friend: QuestPerson? = null) {
        if (_state.value.questOpening != null) return
        // A saved map cannot open anything: ask for the live one instead.
        if (_state.value.isStale) {
            load()
            return
        }
        _state.update { it.copy(questOpening = QuestOpening(friend = friend), questError = null) }
        viewModelScope.launch {
            val result = repository.openQuestChest(chest, day)
            if (result is ApiResult.Success && result.value.ok) {
                _state.update {
                    it.copy(
                        snapshot = it.snapshot?.let { old -> old.copy(map = old.map.withQuestChest(result.value)) },
                        questOpening = QuestOpening(
                            rewards = result.value.rewards.map { reward ->
                                if (reward.type == "freeze") QuestReward.Freeze else QuestReward.Xp(reward.value)
                            },
                            badge = result.value.badge,
                            friend = friend,
                        ),
                    )
                }
                load()
                return@launch
            }
            val error = (result as? ApiResult.Failure)?.error ?: ApiError.Unknown
            // The day or the plan changed meanwhile: the fresh map says what is true now.
            val outdated = error is ApiError.Server && error.code in QUEST_OUTDATED_CODES
            _state.update { it.copy(questOpening = null, questError = error.takeUnless { outdated }) }
            if (outdated) load()
        }
    }

    /** «Davom etish»: the reward, then the month badge if there is one, then where the learner was. */
    fun continueQuestOpening() {
        _state.update {
            val opening = it.questOpening
            when {
                opening?.rewards == null -> it
                opening.badge != null && !opening.showsBadge -> it.copy(questOpening = opening.copy(showsBadge = true))
                else -> it.copy(questOpening = null)
            }
        }
    }

    fun consumeQuestError() {
        _state.update { it.copy(questError = null) }
    }

    // ---------------------------------------------------- the week with a friend

    override fun choosePartner() {
        if (!friendQuest(QuestFriendRequest("partners")) { answer ->
                val people = answer.people.map(CourseMapper::questPerson)
                when {
                    questSheet !is QuestSheet.Partners -> this // closed meanwhile
                    people.isEmpty() -> copy(questSheet = null, questNotice = R.string.hsk_course_quests_friend_not_now)
                    else -> copy(questSheet = QuestSheet.Partners(people))
                }
            }
        ) return
        _state.update { it.copy(questSheet = QuestSheet.Partners()) }
    }

    override fun offer(person: QuestPerson) {
        friendQuest(QuestFriendRequest("offer", personRef = person.ref)) { answer ->
            // They had asked first, so the week has begun.
            if (answer.started != null) begun(answer) else copy(questSheet = null, questNotice = R.string.hsk_course_quests_friend_offered)
        }
    }

    override fun cancelOffer() {
        friendQuest(QuestFriendRequest("cancel")) { this }
    }

    override fun answer(invite: QuestInvite, accept: Boolean) {
        friendQuest(QuestFriendRequest(if (accept) "accept" else "decline", personRef = invite.person.ref)) { begun(it) }
    }

    override fun askReminder() = _state.update { it.copy(questSheet = QuestSheet.Reminder) }

    override fun remind(line: QuestLine) {
        friendQuest(QuestFriendRequest("nudge", line = line.code)) {
            copy(questSheet = null, questNotice = R.string.hsk_course_quests_nudge_sent)
        }
    }

    override fun closeQuestSheet() = _state.update { it.copy(questSheet = null) }

    override fun questNoticeShown() = _state.update { it.copy(questNotice = null) }

    override fun questBeganSeen() = _state.update { it.copy(questBegan = null) }

    private fun CourseUiState.begun(answer: QuestFriendResponse) =
        copy(questSheet = null, questBegan = answer.started?.let(CourseMapper::questPerson))

    /** One command at a time; [done] draws its answer. False when it was not sent. */
    private fun friendQuest(request: QuestFriendRequest, done: CourseUiState.(QuestFriendResponse) -> CourseUiState): Boolean {
        if (_state.value.questSending) return false
        // A saved map says nothing about today's friends: ask for the live one instead.
        if (_state.value.isStale) {
            load()
            return false
        }
        _state.update { it.copy(questSending = true, questError = null) }
        viewModelScope.launch {
            val result = repository.questFriend(request)
            if (result is ApiResult.Success && result.value.ok) {
                val quests = result.value.quests?.let(CourseMapper::quests)
                _state.update {
                    it.copy(
                        questSending = false,
                        snapshot = if (quests == null) it.snapshot else it.snapshot?.let { old -> old.copy(map = old.map.copy(quests = quests)) },
                    ).done(result.value)
                }
                // A map that was asked for before this command would bring the old state back.
                if (_state.value.isRefreshing) load()
                return@launch
            }
            val error = (result as? ApiResult.Failure)?.error ?: ApiError.Unknown
            // The friend is taken or the week is ending: the fresh map says what is true now.
            val changed = error is ApiError.Server && error.code in FRIEND_CHANGED_CODES
            _state.update {
                it.copy(
                    questSending = false, questSheet = null, questError = error.takeUnless { changed },
                    questNotice = if (changed) R.string.hsk_course_quests_friend_not_now else it.questNotice,
                )
            }
            if (changed) load()
        }
        return true
    }

    private fun CourseMap.withQuestChest(answer: QuestChestResponse) = copy(
        quests = CourseMapper.quests(answer.quests),
        today = today?.copy(doneXp = answer.dailyXp),
        progress = progress.copy(xp = answer.xp, dailyXp = answer.dailyXp, weeklyXp = answer.weeklyXp),
    )

    fun consumeChestReward() {
        _state.update { it.copy(chestRewardXp = null, chestRewardIsFreeze = false) }
    }

    fun consumeLessonUnlock() {
        _state.update { it.copy(unlockedLessonOrder = null) }
    }

    class Factory(
        private val repository: CourseRepository,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T =
            CourseViewModel(repository) as T
    }

    companion object {
        /** A map this young already is the server's answer to "show Course". */
        const val SHOW_REFRESH_WINDOW_MILLIS = 3_000L
        private val QUEST_OUTDATED_CODES = setOf("quest_chest_not_ready", "quests_closed")
        private val FRIEND_CHANGED_CODES =
            setOf("friend_quest_unavailable", "friend_nudge_unavailable", "friend_not_found", "friends_disabled", "quests_closed")
        private const val WEEK_CHEST = "week"
    }
}

internal fun findNewlyUnlockedLesson(
    previous: List<com.pomp.hskai.domain.model.CourseLesson>,
    current: List<com.pomp.hskai.domain.model.CourseLesson>,
): Int? {
    val oldByOrder = previous.associateBy { it.order }
    return current
        .asSequence()
        .filter { lesson ->
            oldByOrder[lesson.order]?.status == com.pomp.hskai.domain.model.LessonStatus.LOCKED &&
                lesson.status != com.pomp.hskai.domain.model.LessonStatus.LOCKED
        }
        .minByOrNull { it.order }
        ?.order
}
