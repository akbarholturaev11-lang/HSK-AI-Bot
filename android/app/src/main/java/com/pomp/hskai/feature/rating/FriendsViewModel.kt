package com.pomp.hskai.feature.rating

import androidx.annotation.StringRes
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.pomp.hskai.R
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.FriendActionRequest
import com.pomp.hskai.data.api.FriendPersonDto
import com.pomp.hskai.data.api.FriendState
import com.pomp.hskai.data.api.FriendsOverviewResponse
import com.pomp.hskai.data.repository.FeatureRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class FriendAction(val code: String) {
    ADD("add"), REMOVE("remove"), BLOCK("block"), UNBLOCK("unblock")
}

/** The one Friends sheet or question on screen. */
sealed interface FriendsSheet {
    data object Invite : FriendsSheet
    data object EnterCode : FriendsSheet
    data object Settings : FriendsSheet
    /** Asked once, before adding [person] from the rating or to see who asked from there. */
    data class BirthYear(val person: FriendPersonDto? = null) : FriendsSheet
    /** The learner behind a typed or scanned [code]. */
    data class Found(val person: FriendPersonDto, val code: String) : FriendsSheet
    data class More(val person: FriendPersonDto) : FriendsSheet
    /** Asked before [FriendAction.REMOVE] and [FriendAction.BLOCK]. */
    data class Confirm(val person: FriendPersonDto, val action: FriendAction) : FriendsSheet
}

/** One short message over the screen; a new friend is shown with their avatar. */
data class FriendsNotice(
    @StringRes val textRes: Int,
    val name: String = "",
    val avatarKey: String? = null,
)

data class FriendsUiState(
    /** The last good answer. A failed refresh keeps it on screen. */
    val data: FriendsOverviewResponse? = null,
    val failed: Boolean = false,
    /** The learner pulled the list; a quiet refresh shows nothing. */
    val refreshing: Boolean = false,
    /** A command is on its way; the buttons wait for its answer. */
    val sending: Boolean = false,
    val finding: Boolean = false,
    @StringRes val codeError: Int? = null,
    /** Grows with every code that led to nobody, so the same mistake is felt again. */
    val codeMisses: Int = 0,
    val sheet: FriendsSheet? = null,
    val notice: FriendsNotice? = null,
) {
    /** The server closed Friends after the course map was read. */
    val closed: Boolean get() = data?.enabled == false

    /** The learner's own switch, once known. */
    val on: Boolean get() = data?.let { it.enabled && it.friendsOn } == true

    /** Under the age rule a learner adds only by a code or an invitation. */
    fun canAdd(person: FriendPersonDto): Boolean = data?.ratingAdd != false || person.invite != null

    /** The age rule needs an answer first; an invitation or a visible request does not. */
    fun needsAge(person: FriendPersonDto): Boolean =
        data?.ageNeeded == true && person.invite == null && person.state != FriendState.ASKS_YOU

    /** Requests from the rating that show who asked once the age is known. */
    val waiting: Int get() = data?.takeIf { on && it.ageNeeded }?.waiting ?: 0

    val requestCount: Int get() = if (on) people(FriendState.ASKS_YOU).size + waiting else 0

    fun people(state: String): List<FriendPersonDto> = data?.people.orEmpty().filter { it.state == state }

    /** Invited by this learner, or the one who invited them, and not friends yet. */
    val invited: List<FriendPersonDto> get() = people(FriendState.NONE).filter { it.invite != null }

    fun person(ref: String): FriendPersonDto? = data?.people?.firstOrNull { it.personRef == ref }
}

/** What the Friends screens may ask for. */
interface FriendsActions {
    fun ensureLoaded()
    fun retry()
    fun refresh()
    fun act(action: FriendAction, person: FriendPersonDto)
    fun addFound(found: FriendsSheet.Found)
    fun setFriendsOn(on: Boolean)
    fun setQuestSwitch(questsOn: Boolean? = null, remindersOn: Boolean? = null)
    fun findCode(input: String)
    fun tellBirthYear(year: Int)
    /** The Friends screen is open: opens the question once if somebody waits for its answer. */
    fun askWhoWaits()
    fun show(sheet: FriendsSheet)
    fun closeSheet()
    fun noticeShown()
}

/**
 * Course friends. The server decides who is what; this keeps its last answer
 * and sends one command at a time.
 */
class FriendsViewModel(
    private val repository: FeatureRepository,
    private val now: () -> Long = System::currentTimeMillis,
) : ViewModel(), FriendsActions {

    private val _state = MutableStateFlow(FriendsUiState())
    val state: StateFlow<FriendsUiState> = _state.asStateFlow()

    private var loading = false
    private var loadedAt = 0L
    private var answered = 0
    private var ageAsked = false

    /** Called whenever a screen that shows friends or their count opens. */
    override fun ensureLoaded() {
        if (_state.value.data == null || now() - loadedAt >= FRESH_MS) load()
    }

    override fun retry() {
        _state.update { it.copy(failed = false) }
        load()
    }

    override fun refresh() {
        _state.update { it.copy(refreshing = true) }
        load()
    }

    private fun load() {
        if (loading) return
        loading = true
        val before = answered
        viewModelScope.launch {
            val result = repository.friends()
            loading = false
            if (before != answered) {
                // A command was answered meanwhile, so this list may be older than it.
                load()
                return@launch
            }
            if (result is ApiResult.Success) loadedAt = now()
            _state.update {
                it.copy(
                    data = (result as? ApiResult.Success)?.value ?: it.data,
                    failed = result is ApiResult.Failure,
                    refreshing = false,
                )
            }
        }
    }

    override fun act(action: FriendAction, person: FriendPersonDto) {
        if (action == FriendAction.ADD && _state.value.needsAge(person)) {
            show(FriendsSheet.BirthYear(person))
        } else {
            send(action, FriendActionRequest(action.code, personRef = person.personRef))
        }
    }

    /** By the code, so the server knows this friendship began with a link. */
    override fun addFound(found: FriendsSheet.Found) =
        send(FriendAction.ADD, FriendActionRequest(FriendAction.ADD.code, code = found.code))

    private fun send(action: FriendAction, request: FriendActionRequest) {
        if (_state.value.sending) return
        _state.update { it.copy(sending = true, sheet = it.sheet.takeIf { open -> open == FriendsSheet.Settings }) }
        viewModelScope.launch {
            when (val result = repository.friendAction(request)) {
                is ApiResult.Success -> {
                    val person = result.value.person
                    answered++
                    _state.update {
                        it.copy(
                            data = it.data?.copy(people = it.data.people.with(person)),
                            notice = if (action == FriendAction.ADD) addedNotice(person) else it.notice,
                        )
                    }
                    if (_state.value.data == null) load()
                }
                is ApiResult.Failure -> {
                    val code = result.error.friendCode()
                    _state.update {
                        it.copy(notice = FriendsNotice(
                            if (code in EXPLAINED) result.error.messageRes else R.string.hsk_course_friends_action_error,
                        ))
                    }
                    // The other side changed something meanwhile.
                    if (code.startsWith("friend") && code !in EXPLAINED) load()
                }
            }
            _state.update { it.copy(sending = false) }
        }
    }

    override fun setFriendsOn(on: Boolean) {
        if (_state.value.sending) return
        _state.update { it.copy(sending = true) }
        viewModelScope.launch {
            val result = repository.setFriendsOn(on)
            if (result is ApiResult.Success) {
                answered++
                // People of a switched-off list are not sent, so switching on asks again.
                _state.update { it.copy(data = it.data?.copy(friendsOn = result.value.friendsOn)) }
                load()
            } else {
                _state.update { it.copy(notice = FriendsNotice(R.string.hsk_course_friends_action_error)) }
            }
            _state.update { it.copy(sending = false) }
        }
    }

    override fun setQuestSwitch(questsOn: Boolean?, remindersOn: Boolean?) {
        if (_state.value.sending) return
        _state.update { it.copy(sending = true) }
        viewModelScope.launch {
            val saved = repository.setQuestSwitch(questsOn, remindersOn) is ApiResult.Success
            if (saved) answered++
            _state.update {
                it.copy(
                    sending = false,
                    data = if (!saved) it.data else it.data?.copy(
                        questsOn = questsOn ?: it.data.questsOn, remindersOn = remindersOn ?: it.data.remindersOn),
                    notice = if (saved) it.notice else FriendsNotice(R.string.hsk_course_friends_action_error),
                )
            }
        }
    }

    override fun askWhoWaits() {
        if (ageAsked || _state.value.waiting == 0 || _state.value.sheet != null) return
        show(FriendsSheet.BirthYear())
    }

    /** After the answer the tapped person is added, if the age rule allows that. */
    override fun tellBirthYear(year: Int) {
        val sheet = _state.value.sheet as? FriendsSheet.BirthYear ?: return
        if (_state.value.sending) return
        _state.update { it.copy(sending = true, codeError = null) }
        viewModelScope.launch {
            val result = repository.tellBirthYear(year)
            if (result is ApiResult.Success) {
                answered++
                val mayAdd = result.value.ratingAdd
                _state.update {
                    it.copy(
                        data = it.data?.copy(ageNeeded = false, ratingAdd = mayAdd),
                        sheet = null,
                        sending = false,
                        notice = if (mayAdd) it.notice else FriendsNotice(R.string.hsk_course_friends_link_only),
                    )
                }
                load()
                if (mayAdd && sheet.person != null) act(FriendAction.ADD, sheet.person)
            } else {
                _state.update { it.copy(sending = false, codeError = R.string.hsk_course_friends_action_error) }
            }
        }
    }

    /** A typed code, or a pasted link that ends with it. */
    override fun findCode(input: String) {
        val code = CODE_AT_END.find(input)?.groupValues?.get(1)?.lowercase()
        if (code == null) {
            _state.update { it.copy(codeError = R.string.hsk_course_friends_code_unknown, codeMisses = it.codeMisses + 1) }
            return
        }
        lookUp(code) { problem ->
            _state.update { it.copy(codeError = problem, codeMisses = it.codeMisses + if (problem == null) 0 else 1) }
        }
    }

    /** A scanned QR or an opened link. */
    fun openCode(code: String) = lookUp(code) { problem ->
        if (problem != null) _state.update { it.copy(notice = FriendsNotice(problem)) }
    }

    private fun lookUp(code: String, onProblem: (Int?) -> Unit) {
        if (_state.value.finding) return
        _state.update { it.copy(finding = true, codeError = null) }
        viewModelScope.launch {
            when (val result = repository.friendByCode(code)) {
                is ApiResult.Success ->
                    if (result.value.person.state == FriendState.SELF) {
                        onProblem(R.string.hsk_course_friends_code_own)
                    } else {
                        _state.update { it.copy(sheet = FriendsSheet.Found(result.value.person, code)) }
                    }
                is ApiResult.Failure -> when (result.error.friendCode()) {
                    // Closed for this learner: the app looks as if there were no friends.
                    "friends_disabled" -> onProblem(null)
                    "friend_not_found" -> onProblem(result.error.messageRes)
                    "friends_off" -> {
                        onProblem(result.error.messageRes)
                        load()
                    }
                    else -> onProblem(R.string.hsk_course_friends_action_error)
                }
            }
            _state.update { it.copy(finding = false) }
        }
    }

    override fun show(sheet: FriendsSheet) {
        if (sheet is FriendsSheet.BirthYear) ageAsked = true
        _state.update { it.copy(sheet = sheet, codeError = null) }
    }

    override fun closeSheet() = _state.update { it.copy(sheet = null, codeError = null) }

    override fun noticeShown() = _state.update { it.copy(notice = null) }

    private fun addedNotice(person: FriendPersonDto) =
        if (person.state == FriendState.FRIEND) {
            FriendsNotice(R.string.hsk_course_friends_now_friends, name = person.name, avatarKey = person.avatarKey)
        } else {
            FriendsNotice(R.string.hsk_course_friends_asked)
        }

    class Factory(private val repository: FeatureRepository) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T = FriendsViewModel(repository) as T
    }

    private companion object {
        const val FRESH_MS = 60_000L
        val CODE_AT_END = Regex("([0-9a-f]{8})/?\\s*$", RegexOption.IGNORE_CASE)

        /** Refusals with words of their own; every other one says "try again". */
        val EXPLAINED = setOf("friend_limit", "friend_request_limit", "friend_self", "friend_link_only")
    }
}

private fun ApiError.friendCode(): String = (this as? ApiError.Server)?.code.orEmpty()

/** The list after a command: the person's new card, friends still by weekly XP. */
internal fun List<FriendPersonDto>.with(person: FriendPersonDto): List<FriendPersonDto> {
    // The answer to a command does not repeat how two people are connected by an invitation.
    val card = person.copy(invite = person.invite ?: firstOrNull { it.personRef == person.personRef }?.invite)
    val others = filter { it.personRef != person.personRef }
    val shown = if (card.state == FriendState.NONE && card.invite == null) others else others + card
    return shown.sortedByDescending { if (it.state == FriendState.FRIEND) it.weeklyXp else -1 }
}
