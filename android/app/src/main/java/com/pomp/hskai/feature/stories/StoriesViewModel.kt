package com.pomp.hskai.feature.stories

import androidx.annotation.StringRes
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.pomp.hskai.R
import com.pomp.hskai.core.diagnostics.DiagFailure
import com.pomp.hskai.core.diagnostics.DiagSite
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.network.MediaUrl
import com.pomp.hskai.core.time.AppClock
import com.pomp.hskai.core.text.ResetTime
import com.pomp.hskai.data.api.StoriesFeedDto
import com.pomp.hskai.data.api.StoriesLimitDto
import com.pomp.hskai.data.api.StoryAskRequest
import com.pomp.hskai.data.api.StoryCardDto
import com.pomp.hskai.data.api.StoryCheckDto
import com.pomp.hskai.data.api.StoryLineDto
import com.pomp.hskai.data.api.StoryPartDto
import com.pomp.hskai.data.api.StorySeenDto
import com.pomp.hskai.data.repository.StoriesSource
import java.util.UUID
import kotlin.math.min
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.channels.BufferOverflow
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** What Lenta needs from the phone. */
class StoryTools(
    val player: (StoryPlayer.Listener) -> StoryPlayer,
    val store: StoryStore,
    val connection: () -> StoryConnection,
    val readLook: suspend () -> StoryLook,
    val writeLook: suspend (StoryLook) -> Unit,
    /** Says the words one after another. */
    val say: suspend (List<String>) -> Unit,
    val stopSaying: () -> Unit,
    val report: (DiagFailure, DiagSite) -> Unit,
    val now: () -> Long = { android.os.SystemClock.elapsedRealtime() },
)

/**
 * Lenta: a serial film with its text, the native twin of `course-stories.js`.
 *
 * The server decides what comes next, what is open today and whether an answer
 * is right. This plays one part, explains its words from data that came with
 * it, and sends the end of the part once.
 */
class StoriesViewModel(
    private val source: StoriesSource,
    private val tools: StoryTools,
    private val language: String,
) : ViewModel(), StoriesActions, StoryPlayer.Listener {

    /** The part on the screen and what has happened to it. */
    private class Playing(val part: StoryPartDto, var at: Float, var light: Boolean, val known: Boolean) {
        val key = key(part.series, part.part)
        val lookups = mutableMapOf<String, Int>()

        /** The seconds that were played; one that is repeated counts once. */
        val played = mutableSetOf<Int>()

        /** The server has opened it. */
        var started = false

        /** It was swiped away. */
        var turned = false
        var video = part.video
        var lightVideo = part.light
        var begun: Deferred<ApiResult<StoryCheckDto>>? = null
        var tried = false
        var ahead = false
        var stood = 0
        var ended = false
        var opensAt = 0L

        /** Watched to the end, and the server has not heard of it yet. */
        var owed = false

        /** The address the player has now. */
        var url: String? = null
    }

    private val _state = MutableStateFlow(StoriesUiState())
    val state: StateFlow<StoriesUiState> = _state.asStateFlow()

    /** Seconds; apart from [state], since it changes ten times a second. */
    private val _at = MutableStateFlow(0f)
    val at: StateFlow<Float> = _at.asStateFlow()
    private val _loadedTo = MutableStateFlow(0f)
    val loadedTo: StateFlow<Float> = _loadedTo.asStateFlow()

    /** Short messages, said once. */
    private val _notices = MutableSharedFlow<Int>(extraBufferCapacity = 4, onBufferOverflow = BufferOverflow.DROP_OLDEST)
    val notices: SharedFlow<Int> = _notices.asSharedFlow()

    private val _player = MutableStateFlow<StoryPlayer?>(null)
    val playerOnScreen: StateFlow<StoryPlayer?> = _player.asStateFlow()
    private var player by _player::value

    private val scope: CoroutineScope get() = viewModelScope
    private val parts = mutableMapOf<String, StoryPartDto>()
    private val places = mutableMapOf<String, Float>()

    /** What was watched to its end here, also before the server has heard of it. */
    private val behind = mutableSetOf<String>()

    /** What was started here and swiped away before its end: it does not come by itself any more. */
    private val gone = mutableSetOf<String>()

    /** What became of the films that are not over, on its way to the server. */
    private val news = linkedMapOf<String, StorySeenDto>()
    private var telling: Job? = null
    private var left: Int? = null

    /** The refusal of the next new part, which came with the last free one, and when. */
    private var gate: Pair<ApiError.LimitReached, Long>? = null
    private var cur: Playing? = null

    /** Grows with every change of the part; an older answer is dropped. */
    private var turn = 0
    private var here = false

    /** The picture is moving now, not only wanted to. */
    private var moving = false
    private var level: String? = null

    /** It played when a sheet was opened, and goes on when the sheet is closed. */
    private var resume = false

    /** Grows with every sheet; an answer to an older one is dropped. */
    private var talkTurn = 0
    private var ticking: Job? = null
    private var waiting: Job? = null
    private var hiding: Job? = null
    private var bringing: Job? = null
    private var speaking: Job? = null

    /** Answers on their way to the server. */
    private val unsent = ArrayDeque<Answer>()
    private val delivering = Mutex()
    private var sending: Job? = null

    // ---------- in and out of the tab ----------

    fun enter() {
        if (here) return
        here = true
        player = tools.player(this)
        val part = cur
        when {
            part == null -> scope.launch {
                val look = tools.readLook()
                _state.update { it.copy(look = look, empty = false, closed = false) }
                // With nothing new left it is asked again: perhaps there is something by now.
                if (here && cur == null) open(_state.value.card?.series.takeUnless { _state.value.none }, null)
            }
            part.video == null && (_state.value.panel == null || AppClock.now() > part.opensAt) -> { show(part); spent() }
            else -> {
                if (part.ended) part.at = 0f
                show(part)
                if (_state.value.panel == null) play()
            }
        }
    }

    /** Another level has another order of the series. */
    fun onCourseChanged(level: String) {
        val before = this.level
        this.level = level
        if (before == null || before == level || here) return
        turn += 1
        cur = null
        parts.clear()
        places.clear()
        behind.clear()
        gone.clear()
        _state.update { StoriesUiState(look = it.look) }
    }

    fun leave() {
        if (!here) return
        here = false
        closeSheet(silent = true)
        keepPlace()
        quiet()
        yieldLine()
        hiding?.cancel()
        _state.update { it.copy(buttons = true, picture = false) }
        player?.release()
        player = null
    }

    /** The app is hidden: the part waits with its buttons. */
    fun hide() {
        if (!here) return
        settle()
        tell()
        resume = false
        quiet()
        buttons(true)
    }

    fun online() {
        if (unsent.isNotEmpty()) sendAnswers()
        scope.launch { passOn() }
        val panel = _state.value.panel
        if (here && panel is StoryPanel.Trouble) again(panel)
    }

    override fun onCleared() {
        leave()
        tools.stopSaying()
    }

    // ---------- the feed ----------

    /** What is asked for [ahead] crosses the count of the part on the screen, so it does not say how many are left. */
    private fun learn(answer: StoriesFeedDto, ahead: Boolean = false) {
        answer.parts.forEach { parts[key(it.series, it.part)] = it }
        if (!ahead) {
            left = answer.limit.remaining
            shut(answer.limit)
        }
        _state.update { state ->
            val fresh = answer.series.associateBy { it.series }
            state.copy(
                series = state.series.map { fresh[it.series] ?: it } + answer.series.filter { new -> state.series.none { it.series == new.series } },
                card = state.card?.let { fresh[it.series] ?: it },
                posters = state.posters + answer.parts.filter { it.poster.isNotEmpty() }.associate { (it.series to it.part) to it.poster },
                saved = state.saved + answer.saved,
                marks = state.marks + answer.new.associateWith { StoryMark.NEW } + answer.due.associateWith { StoryMark.DUE },
            ).reckoned()
        }
    }

    /** What is watched, which part comes next and whether it was left, with what the server has not heard yet. */
    private fun StoriesUiState.reckoned(): StoriesUiState {
        fun StoryCardDto.now(): StoryCardDto {
            val watched = parts.filter { it in done || key(series, it) in behind }
            val to = parts.firstOrNull { it !in watched }
            return copy(done = watched, next = to, left = to != null && (left && to == next || key(series, to) in gone))
        }
        return copy(series = series.map { it.now() }, card = card?.now())
    }

    /** Opens a part: at once when it is already here, otherwise behind its picture and an empty text. */
    private fun open(series: String?, part: Int?) {
        val card = card(series)
        val ready = card?.let { parts[key(it.series, part ?: it.next ?: it.parts.first())] }
        if (ready != null) {
            put(ready)
            play()
            return
        }
        val mine = clear(card)
        scope.launch {
            val result = source.feed(language, series, part)
            if (mine != turn) return@launch
            when (result) {
                is ApiResult.Success -> {
                    if (series == null) _state.update { it.copy(series = emptyList(), seen = emptySet(), again = false, rest = false) }
                    learn(result.value)
                    val first = result.value.parts.firstOrNull()
                    val to = _state.value.pick(-1)
                    when {
                        first == null -> _state.update { it.copy(loading = false, empty = true) }
                        series == null && to == null -> {
                            _state.update { it.copy(card = card(first.series)) }
                            none()
                        }
                        series == null && to != null && (to.card.series != first.series || to.part != first.part) -> open(to.card.series, to.part)
                        else -> {
                            put(first)
                            play()
                        }
                    }
                }
                is ApiResult.Failure -> {
                    if (result.error.isCode("stories_closed")) {
                        _state.update { it.copy(closed = true) }
                        return@launch
                    }
                    report(DiagFailure.LOAD_FAILED, result.error)
                    trouble(R.string.hsk_course_stories_failed) { open(series, part) }
                }
            }
        }
    }

    private fun clear(card: StoryCardDto?): Int {
        keepPlace()
        cur = null
        turn += 1
        closeSheet(silent = true)
        quiet()
        yieldLine()
        player?.open(null, 0f)
        _at.value = 0f
        _loadedTo.value = 0f
        _state.update { it.copy(card = card ?: it.card, part = null, loading = true, none = false, picture = false, ended = false, panel = null, buttons = true, turns = false) }
        return turn
    }

    /** Nothing new is left: the place of the film says so, with the way to what is there (the owner, 2026-12-27). */
    private fun none() {
        clear(null)
        _state.update { it.copy(loading = false, none = true, spot = it.trail.size) }
    }

    /** Goes on with the series that was there; the watched ones begin with the next one, so the last film is not the first again. */
    override fun round(again: Boolean) {
        _state.update { it.copy(seen = emptySet(), again = again, rest = !again) }
        val to = _state.value.let { it.pick(if (again) it.at else it.at - 1) } ?: return
        open(to.card.series, to.part)
    }

    // ---------- one part ----------

    private fun put(part: StoryPartDto) {
        keepPlace()
        turn += 1
        closeSheet(silent = true)
        quiet()
        // Here it stood when it was left, or on an earlier visit.
        val place = places[key(part.series, part.part)] ?: part.place?.toFloat() ?: 0f
        val playing = Playing(part, place, thin(), known = part.part in card(part.series)?.done.orEmpty())
        cur = playing
        _state.update {
            it.shown(part.series to part.part).copy(card = card(part.series), part = part, loading = false, none = false, picture = false, ended = false, panel = null, line = 0, word = -1, empty = false, turns = false)
        }
        show(playing)
        buttons(true)
        if (playing.video == null && here) spent()
    }

    /** Gives the player the copy that fits the connection; what is on the device already is played from there. */
    private fun show(part: Playing) {
        val player = player ?: return
        val full = MediaUrl.story(part.video)
        val light = MediaUrl.story(part.lightVideo)
        val url = when {
            full != null && tools.store.has(full) -> full
            light != null && tools.store.has(light) -> light
            else -> light.takeIf { part.light } ?: full
        }
        if (bringing != null && url != null) yieldLine()
        part.url = url
        part.ended = false
        moving = false
        _state.update { it.copy(picture = false) }
        player.speed(_state.value.look.speed)
        player.open(url, part.at)
        follow(part.at)
        loaded()
    }

    private fun keepPlace() {
        val part = cur ?: return
        settle()
        tell()
        if (player != null) places[part.key] = if (part.ended) 0f else part.at
    }

    private fun play() {
        val part = cur ?: return
        val player = player ?: return
        if (!here || _state.value.sheet != null || part.url == null) return
        _state.update { it.copy(panel = null, ended = false) }
        if (part.ended) {
            part.ended = false
            part.at = 0f
            player.seek(0f)
        }
        player.play()
        if (!moving) waitForPicture()
    }

    /** Everything stops. */
    private fun quiet() {
        waiting?.cancel()
        ticking?.cancel()
        moving = false
        _state.update { it.copy(rolling = false, slow = false) }
        player?.pause()
    }

    private fun waitForPicture() {
        waiting?.cancel()
        waiting = scope.launch {
            val part = cur ?: return@launch
            var seen = player?.received ?: 0L
            var since = tools.now()
            delay(SLOW_MILLIS)
            _state.update { it.copy(slow = true) }
            yieldLine()
            part.stood += 1
            // The second wait of a part is enough; the first one has a little longer.
            if (part.stood > 1 && lighter()) return@launch
            delay(STANDS_MILLIS - SLOW_MILLIS)
            if (lighter()) return@launch
            while (true) {
                val received = player?.received ?: return@launch
                if (received != seen) {
                    seen = received
                    since = tools.now()
                } else if (tools.now() - since >= NO_DATA_MILLIS) {
                    broken()
                    return@launch
                }
                delay(SLOW_MILLIS)
            }
        }
    }

    /** The film stands still: its light copy goes on from the same second, and the next parts start with it. */
    private fun lighter(): Boolean {
        val part = cur ?: return false
        val light = MediaUrl.story(part.lightVideo) ?: return false
        if (part.light || part.url == light || part.url?.let(tools.store::has) == true || !here || _state.value.sheet != null) return false
        part.light = true
        look { it.copy(light = true) }
        show(part)
        play()
        return true
    }

    /** Whether the line is free for the next part. */
    private fun loaded(): Boolean {
        val part = cur ?: return false
        val url = part.url
        val to = when {
            url == null -> 0f
            tools.store.has(url) -> part.part.seconds
            else -> player?.loadedTo ?: 0f
        }
        _loadedTo.value = to
        return to >= part.part.seconds - 0.5f || to - part.at > ENOUGH_AHEAD
    }

    private fun tick() {
        val part = cur ?: return
        val now = player?.at ?: return
        part.at = now
        part.played += now.toInt()
        follow(now)
        val free = loaded()
        if (now < COUNTED_AFTER) return
        if (!part.tried) {
            part.tried = true
            begin(part)
        }
        if (!part.ahead && free) ahead(part)
    }

    private fun broken() {
        val part = cur ?: return
        val url = part.url ?: return
        if (!here) return
        quiet()
        if (tools.store.has(url)) {
            // The copy on the device does not play: from the host then.
            tools.store.forget(url)
            show(part)
            play()
            return
        }
        if (tools.connection().online) tools.report(DiagFailure.LOAD_FAILED, DiagSite.STORIES_MEDIA)
        trouble(R.string.hsk_course_stories_video_failed) { show(part); play() }
    }

    /**
     * This part is here, so the line is free for the two that can come next: the text and the beginning of the film that a
     * swipe brings, then the text and the whole film of the next part of the series. With data saver only the texts.
     */
    private fun ahead(part: Playing) {
        part.ahead = true
        val state = _state.value
        val card = state.card ?: return
        val swiped = state.beside(1)?.takeIf { it.card.series != card.series }
        val next = following(part)
        // Asked for with the part on the screen, the server counts that one first.
        val from = if (next == card.parts.getOrNull(card.parts.indexOf(part.part.part) + 1)) part.part.part else next
        bringing = scope.launch {
            if (swiped != null) coming(swiped.card.series, swiped.part, swiped.part)?.let { tools.store.bring(it, BEGINNING) }
            val url = next?.let { coming(card.series, it, from ?: it) } ?: return@launch
            val speed = tools.store.bring(url) ?: return@launch
            if (_state.value.look.light && speed >= FAST) look { it.copy(light = false) }
        }
    }

    /** The film of a part that can come next. Its text is asked for with the part [from] when it is not here yet. */
    private suspend fun coming(series: String, number: Int, from: Int): String? {
        val mine = turn
        if (parts[key(series, number)]?.video == null) {
            val answer = source.feed(language, series, from) as? ApiResult.Success ?: return null
            if (mine != turn) return null
            learn(answer.value, ahead = true)
        }
        val part = parts[key(series, number)]?.takeIf { it.video != null && !tools.connection().saving } ?: return null
        return MediaUrl.story(if (thin()) part.light ?: part.video else part.video)
    }

    /** What is still on its way ahead gives the line back, and is asked for again later. */
    private fun yieldLine() {
        if (bringing?.isActive == true) cur?.ahead = false
        bringing?.cancel()
        bringing = null
    }

    /** Tells the server that the part has started, once. Its answer brings the question of the end. */
    private fun begin(part: Playing): Deferred<ApiResult<StoryCheckDto>> = part.begun ?: scope.async(start = CoroutineStart.LAZY) {
        // The end of the part before comes first.
        when (val result = deliver()?.let { ApiResult.Failure(it) } ?: source.start(language, part.part.series, part.part.part)) {
            is ApiResult.Success -> {
                val answer = result.value
                part.started = true
                if (part.video == null) {
                    part.video = answer.video
                    part.lightVideo = answer.light
                    parts[part.key] = part.part.copy(video = answer.video, light = answer.light)
                }
                answer.remaining?.let { left = it }
                answer.limit?.let(::shut)
                ApiResult.Success(answer.check)
            }
            is ApiResult.Failure -> {
                part.begun = null // Asked again at the end of the part, or on the next visit.
                if (part === cur) refused(part, result.error)
                result
            }
        }
    }.also {
        part.begun = it // Before it runs: a refusal may come at once, and clears it.
        it.start()
    }

    private fun refused(part: Playing, error: ApiError) {
        if (error is ApiError.LimitReached) limit(part, error)
        else if (error.isCode("story_part_order")) {
            parts.clear()
            behind.clear()
            open(part.part.series, null)
        }
    }

    private fun shut(limit: StoriesLimitDto) {
        gate = if (limit.allowed) null else
            ApiError.LimitReached(limit.limitText, limit.resetAt, R.string.hsk_course_stories_limit, limit.offer) to tools.now()
    }

    /**
     * Today's new parts are watched. The server has said so with the last of them, so the limit window opens at once; it is
     * asked all the same, because Pro may have come on another device.
     */
    private fun spent() {
        val part = cur ?: return
        val known = gate?.takeIf { (error, at) ->
            tools.now() - at < GATE_MILLIS && AppClock.now() < (ResetTime.instant(error.resetAt)?.toEpochMilli() ?: 0L)
        }?.first
        if (known != null) limit(part, known) else _state.update { it.copy(panel = StoryPanel.Wait) }
        scope.launch {
            val result = begin(part).await()
            if (part !== cur) return@launch
            if (result is ApiResult.Success) {
                put(parts.getValue(part.key))
                play()
            } else if (known == null && (result as ApiResult.Failure).error.isTrouble()) {
                trouble(R.string.hsk_course_stories_failed, ::spent)
            }
        }
    }

    // ---------- what the player tells ----------

    override fun onPicture() = _state.update { it.copy(picture = true) }

    override fun onRolling() {
        if (!here || cur == null || _state.value.sheet != null || _state.value.panel != null) {
            quiet()
            return
        }
        waiting?.cancel()
        moving = true
        _state.update { it.copy(rolling = true, slow = false) }
        // After a jump the film starts again: the signs stay under a finger that goes on skipping.
        if (hiding?.isActive != true) buttons(false)
        ticking?.cancel()
        ticking = scope.launch {
            while (true) {
                tick()
                delay(TICK_MILLIS)
            }
        }
    }

    override fun onStanding() {
        if (!moving) return
        moving = false
        ticking?.cancel()
        waitForPicture()
    }

    override fun onStopped() {
        if (!moving) return
        quiet()
        buttons(true)
    }

    override fun onEnded() {
        val part = cur ?: return
        if (!here || part.ended) return
        part.at = part.part.seconds
        part.ended = true
        _at.value = part.at
        finished(part)
    }

    override fun onFailed() = broken()

    // ---------- the text ----------

    private fun follow(at: Float) {
        val part = cur?.part ?: return
        _at.value = at
        val line = part.lines.indexOfLast { at >= it.at - 0.1f }.coerceAtLeast(0)
        val word = part.lines.getOrNull(line)?.wordAt(at, part.words.keys) ?: -1
        _state.update { if (it.line == line && it.word == word) it else it.copy(line = line, word = word) }
    }

    private fun seek(line: Int) {
        seek((cur?.part?.lines?.getOrNull(line) ?: return).at + 0.02f)
    }

    private fun seek(at: Float) {
        val part = cur ?: return
        part.at = at
        part.ended = false
        player?.seek(part.at)
        follow(part.at)
    }

    /** A tap on a line, beside its words. */
    override fun playFrom(line: Int) {
        if (cur?.url == null || _state.value.panel != null) return
        seek(line)
        play()
    }

    // ---------- the end of a part, the limit and trouble ----------

    private fun trouble(@StringRes title: Int, again: () -> Unit) {
        quiet()
        buttons(true)
        _state.update {
            it.copy(loading = false, panel = StoryPanel.Trouble(title, !tools.connection().online, it.another && it.part != null, again))
        }
    }

    override fun again(panel: StoryPanel.Trouble) {
        if (_state.value.panel !== panel) return
        _state.update { it.copy(panel = null) }
        panel.again()
    }

    private fun finished(part: Playing) {
        quiet()
        buttons(true)
        _state.update { it.copy(ended = true, panel = StoryPanel.Wait) }
        scope.launch {
            val result = begin(part).await()
            if (part !== cur) return@launch
            when (result) {
                is ApiResult.Success -> {
                    part.owed = part.owed || !over(part)
                    behind += part.key
                    _state.update { it.reckoned().copy(panel = StoryPanel.Check(result.value.word, result.value.options, result.value.right)) }
                }
                is ApiResult.Failure -> if (result.error.isTrouble()) {
                    trouble(R.string.hsk_course_subscription_page_network_error) { finished(part) }
                }
            }
        }
    }

    override fun answer(option: Int) {
        val part = cur ?: return
        val check = _state.value.panel as? StoryPanel.Check ?: return
        if (check.chosen != null) return
        // Judged here at once; the server hears of it behind, and the learner goes on.
        part.owed = false
        unsent += Answer(part.part.series, part.part.part, option, part.lookups.toMap())
        _state.update { it.copy(panel = check.copy(chosen = option)) }
        sendAnswers()
        scope.launch {
            // The right answer stays long enough to be read after a mistake.
            delay(if (check.right == option) RIGHT_MILLIS else WRONG_MILLIS)
            if (part !== cur) return@launch
            val next = following(part)
            val spot = if (next == null) turnsFrom() else null
            _state.update { if (spot != null) it.copy(turns = true, spot = spot) else it.copy(panel = StoryPanel.More(next, left)) }
        }
    }

    /**
     * A film that is over goes on by itself with the next one (the owner, 2027-01-02), or to the page that nothing new is left.
     * Never into the limit: its window is for those who ask for one more. What was there after this part already can be
     * watched or left by now: it is passed over. The place in the trail it turns from, or null when it stays.
     */
    private fun turnsFrom(): Int? {
        val state = _state.value
        if (!here || state.sheet != null) return null
        fun old(one: Pair<String, Int>) = card(one.first).let { it == null || it.next != one.second || it.left && !state.rest }
        var spot = state.spot
        while (!state.again && state.trail.getOrNull(spot + 1)?.let(::old) == true) spot += 1
        val to = state.copy(spot = spot).beside(1)
        return spot.takeIf { to == null || left != 0 || state.again || parts[key(to.card.series, to.part)]?.place != null }
    }

    private fun over(part: Playing) = part.part.part in card(part.part.series)?.done.orEmpty()

    /** The part after this one: the next that is not watched, or simply the next when this one is watched again. */
    private fun following(part: Playing): Int? = card(part.part.series)?.run {
        parts.drop(parts.indexOf(part.part.part) + 1).firstOrNull { part.known || it !in done }
    }

    /** A part watched to its end is watched, also when its question is left without an answer or its last seconds are missing. */
    private fun settle() {
        val part = cur ?: return
        if (part.started && !over(part) && part.played.size >= part.part.seconds * WATCHED) {
            behind += part.key
            _state.update { it.reckoned() }
            part.owed = true
        }
        if (!part.owed) return
        part.owed = false
        unsent += Answer(part.part.series, part.part.part, null, part.lookups.toMap())
        sendAnswers()
    }

    /**
     * Tells the server of a film that is not over: how many of its seconds were played, and where it stands. Swiped away,
     * or opened once more and closed at once, it has no place to go on from. Nobody waits for this.
     */
    private fun tell() {
        val part = cur ?: return
        if (part.played.size < 2 || over(part)) return
        val left = part.turned || part.part.place != null && part.played.size < COUNTED_AFTER
        news[part.key] = StorySeenDto(part.part.series, part.part.part, part.played.size, part.at.toInt().takeUnless { left })
        if (left && part.started) {
            gone += part.key
            _state.update { it.reckoned() }
        }
        telling?.cancel()
        telling = scope.launch {
            if (part.turned) delay(TELL_MILLIS) // the next ones go with it
            scope.launch { passOn() }
        }
    }

    private suspend fun passOn() {
        val mine = news.entries.toList().takeLast(MAX_NEWS).associate { it.key to it.value }
        if (mine.isEmpty()) return
        news.clear()
        val error = (source.seen(mine.values.toList()) as? ApiResult.Failure)?.error
        // Without a connection it goes with the next one.
        if (error is ApiError.Offline || error is ApiError.Timeout) mine.forEach { (key, one) -> news.putIfAbsent(key, one) }
    }

    private class Answer(val series: String, val part: Int, val option: Int?, val lookups: Map<String, Int>) {
        var told = false
    }

    /** Sends the answers one after another; the error that stopped it, or null when the server has them all. */
    private suspend fun deliver(): ApiError? = delivering.withLock {
        while (true) {
            val one = unsent.firstOrNull() ?: break
            val error = (source.finish(one.series, one.part, one.option, one.lookups) as? ApiResult.Failure)?.error
            if (error != null) {
                if (!one.told) report(DiagFailure.SAVE_UNCONFIRMED, error)
                one.told = true
                if (REFUSED.none { error.isCode(it) }) return error
            }
            unsent.remove(one)
        }
        null
    }

    /** Without a connection the answers wait here and are sent again. */
    private fun sendAnswers() {
        if (sending?.isActive == true) return
        sending = scope.launch {
            repeat(RESENDS) {
                if (deliver() == null) return@launch
                delay(RESEND_MILLIS)
            }
        }
    }

    /** The big button at the end of a part. */
    override fun next() {
        val next = (_state.value.panel as? StoryPanel.More)?.next ?: return
        open(cur?.part?.series, next)
    }

    override fun other(step: Int) {
        val state = _state.value
        if (!state.may(step)) return
        val to = state.beside(step)
        closeSheet(silent = true)
        if (step > 0) cur?.turned = true
        if (state.trail.getOrNull(state.spot + step) != null) _state.update { it.copy(spot = it.spot + step) }
        if (to != null) open(to.card.series, to.part) else none()
    }

    private fun limit(part: Playing, error: ApiError.LimitReached) {
        if (_state.value.panel is StoryPanel.Limit) return // it is open already, the server has only said so too
        closeSheet(silent = true)
        quiet()
        buttons(true)
        part.opensAt = ResetTime.instant(error.resetAt)?.toEpochMilli() ?: 0L
        val state = _state.value
        val watched = (listOfNotNull(state.card) + state.series).firstOrNull { it.done.isNotEmpty() }?.let { it.series to it.done.last() }
        _state.update { it.copy(panel = StoryPanel.Limit(error, watched)) }
    }

    /** The watched parts stay free. */
    override fun watchAgain() {
        val (series, part) = (_state.value.panel as? StoryPanel.Limit)?.watched ?: return
        places[key(series, part)] = 0f
        open(series, part)
    }

    override fun closeLimit() = _state.update { state ->
        state.copy(panel = (state.panel as? StoryPanel.Limit)?.copy(open = false) ?: state.panel)
    }

    /** Pro came on at the limit: the part it stopped at goes on. */
    override fun opened() {
        gate = null
        val part = cur?.part ?: return
        parts.clear()
        open(part.series, part.part)
    }

    // ---------- the buttons over the picture ----------

    private fun buttons(shown: Boolean) {
        hiding?.cancel()
        _state.update { it.copy(buttons = shown) }
        if (shown && _state.value.rolling) hiding = scope.launch {
            delay(BUTTONS_MILLIS)
            _state.update { it.copy(buttons = false) }
        }
    }

    override fun touchPicture() = buttons(!_state.value.buttons)

    override fun playOrStop() {
        if (_state.value.rolling) {
            quiet()
            buttons(true)
        } else {
            play()
        }
    }

    override fun skip(seconds: Int) {
        val part = cur ?: return
        if (part.url == null || part.ended || _state.value.panel != null) return
        seek((part.at + seconds).coerceIn(0f, (part.part.seconds - LAST_MOMENT).coerceAtLeast(0f)))
        buttons(true)
    }

    // ---------- sheets ----------

    private fun lay(sheet: StorySheet) {
        resume = resume || _state.value.rolling
        quiet()
        hiding?.cancel()
        talkTurn += 1
        _state.update { it.copy(sheet = sheet, buttons = false) }
    }

    override fun closeSheet() = closeSheet(silent = false)

    private fun closeSheet(silent: Boolean) {
        val going = resume
        resume = false
        if (_state.value.sheet == null) return
        talkTurn += 1
        speaking?.cancel()
        tools.stopSaying()
        _state.update { it.copy(sheet = null) }
        if (!silent) if (going) play() else buttons(true)
    }

    /** The line that is said now. */
    override fun askLine() {
        val state = _state.value
        val line = state.part?.lines?.getOrNull(state.line) ?: return
        lay(StorySheet.Line(state.line, StoryTalk(ready = line.ask.filter { it.size == 2 }.map { StoryReady.Asked(it[0], it[1]) })))
    }

    override fun openWord(word: String, line: Int) {
        val part = cur ?: return
        val row = part.part.words[word] ?: return
        if (_state.value.panel != null) return
        if (line != _state.value.line) {
            val going = _state.value.rolling
            quiet()
            seek(line)
            resume = going
        }
        part.lookups[word] = min(MAX_LOOKUPS, (part.lookups[word] ?: 0) + 1)
        val notes = word.any { it.toString() in part.part.chars }
        lay(StorySheet.Word(word, StoryTalk(ready = buildList {
            if (notes || row.example.size == 3) add(StoryReady.Remember)
            if (notes) add(StoryReady.Explain)
        })))
        say()
    }

    /** A word without a recording of its own is said by its dictionary words, one after another. */
    override fun say() {
        val word = (_state.value.sheet as? StorySheet.Word)?.word ?: return
        val spoken = cur?.part?.words?.get(word)?.say?.ifEmpty { null } ?: listOf(word)
        speaking?.cancel()
        speaking = scope.launch { tools.say(spoken) }
    }

    override fun keepWord() {
        val word = (_state.value.sheet as? StorySheet.Word)?.word ?: return
        val wanted = word !in _state.value.saved
        saved(word, wanted)
        scope.launch {
            when (val result = source.save(word, wanted)) {
                is ApiResult.Success ->
                    _notices.tryEmit(if (wanted) R.string.hsk_course_stories_saved else R.string.hsk_course_stories_removed)
                is ApiResult.Failure -> {
                    saved(word, !wanted)
                    val full = result.error.isCode("saved_words_full")
                    if (!full) report(DiagFailure.SAVE_UNCONFIRMED, result.error)
                    _notices.tryEmit(if (full) R.string.hsk_course_stories_full else R.string.hsk_course_stories_save_failed)
                }
            }
        }
    }

    private fun saved(word: String, kept: Boolean) =
        _state.update { it.copy(saved = if (kept) it.saved + word else it.saved - word) }

    override fun openSettings() {
        if (_state.value.card != null) lay(StorySheet.Settings)
    }

    override fun changeLook(change: (StoryLook) -> StoryLook) {
        look(change)
        player?.speed(_state.value.look.speed)
    }

    private fun look(change: (StoryLook) -> StoryLook) {
        _state.update { it.copy(look = change(it.look)) }
        scope.launch { runCatching { tools.writeLook(_state.value.look) } }
    }

    override fun choosePart(part: Int) {
        val series = _state.value.card?.series ?: return
        closeSheet(silent = true)
        keepPlace()
        places[key(series, part)] = 0f
        cur = null
        open(series, part)
    }

    // ---------- questions: the ready ones are data, a typed one goes to the AI ----------

    private fun talk(change: (StoryTalk) -> StoryTalk) = _state.update { state ->
        state.copy(sheet = when (val sheet = state.sheet) {
            is StorySheet.Word -> sheet.copy(talk = change(sheet.talk))
            is StorySheet.Line -> sheet.copy(talk = change(sheet.talk))
            else -> sheet
        })
    }

    override fun draft(text: String) = talk { it.copy(draft = text.take(MAX_QUESTION)) }

    override fun askReady(ready: StoryReady) {
        val word = (_state.value.sheet as? StorySheet.Word)?.word
        talk { talk ->
            if (ready !in talk.ready) return@talk talk
            talk.copy(
                ready = talk.ready - ready,
                said = talk.said + when (ready) {
                    is StoryReady.Asked -> listOf(StorySaid.Mine(ready.question), StorySaid.Answer(ready.answer))
                    StoryReady.Explain -> listOf(StorySaid.MineReady(ready), StorySaid.Characters)
                    StoryReady.Remember -> listOf(StorySaid.MineReady(ready), StorySaid.Try(tryOptions(word.orEmpty())))
                },
            )
        }
    }

    private fun tryOptions(word: String): List<String> {
        val words = cur?.part?.words.orEmpty()
        val right = words[word]?.gloss ?: return emptyList()
        val others = words.values.map { it.gloss }.filter { it != right }
        if (others.isEmpty()) return emptyList()
        val pair = listOf(right, others[word.first().code % others.size])
        return if (word.first().code % 2 == 0) pair else pair.reversed()
    }

    override fun tryOption(option: Int) = talk { talk ->
        talk.copy(said = talk.said.map { if (it is StorySaid.Try) it.copy(chosen = option) else it })
    }

    override fun ask() {
        val part = cur ?: return
        val sheet = _state.value.sheet ?: return
        val talk = sheet.talk ?: return
        val text = talk.draft.trim()
        if (text.isEmpty() || talk.busy) return
        val mine = talkTurn
        val question = StoryAskRequest(
            language = language, series = part.part.series, part = part.part.part, id = UUID.randomUUID().toString(),
            line = _state.value.line, word = (sheet as? StorySheet.Word)?.word, text = text,
        )
        talk { it.copy(draft = "", busy = true, said = it.said + StorySaid.Mine(text) + StorySaid.Waiting) }
        scope.launch {
            // A part is started before a question about it. Refused, the limit has already said so.
            val answer = if (begin(part).await() is ApiResult.Success) answered(question) { mine == talkTurn } else StorySaid.Failed
            if (mine != talkTurn || answer == null) return@launch
            talk {
                it.copy(
                    busy = false,
                    said = it.said.map { one -> if (one == StorySaid.Waiting) answer else one },
                    draft = if (answer == StorySaid.Failed && it.draft.isEmpty()) text else it.draft,
                )
            }
        }
    }

    /** The same question is sent again until there is an answer; it is counted once. */
    private suspend fun answered(question: StoryAskRequest, wanted: () -> Boolean): StorySaid? {
        repeat(ASK_TRIES) {
            if (!wanted()) return null
            when (val result = source.ask(question)) {
                is ApiResult.Success -> if (result.value.status != "processing") {
                    return result.value.text?.takeIf { it.isNotBlank() }?.let(StorySaid::Answer) ?: StorySaid.Failed
                }
                is ApiResult.Failure -> {
                    if (result.error is ApiError.LimitReached || (result.error as? ApiError.Server)?.code in AI_LIMITS) return StorySaid.Limit
                    // The question before this one is still being answered.
                    if (!result.error.isCode("assistant_busy")) {
                        report(DiagFailure.LOAD_FAILED, result.error)
                        return StorySaid.Failed
                    }
                }
            }
            delay(ASK_EVERY_MILLIS)
        }
        return StorySaid.Failed
    }

    // ---------- small helpers ----------

    private fun card(series: String?) = _state.value.series.firstOrNull { it.series == series }

    private fun thin() = _state.value.look.light || tools.connection().run { saving || weak }

    /** A server's own failure is reported with its request; a phone without a network is not a failure. */
    private fun report(failure: DiagFailure, error: ApiError) {
        if (!tools.connection().online || error is ApiError.SessionExpired) return
        if (failure == DiagFailure.SAVE_UNCONFIRMED || error != ApiError.Unknown) tools.report(failure, DiagSite.STORIES)
    }

    /** Neither the limit nor the order of the parts, which have their own way. */
    private fun ApiError.isTrouble() = this !is ApiError.LimitReached && !isCode("story_part_order")

    private fun ApiError.isCode(code: String) = this is ApiError.Server && this.code == code

    class Factory(private val source: StoriesSource, private val tools: StoryTools, private val language: String) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T = StoriesViewModel(source, tools, language) as T
    }

    private companion object {
        /** So long the refusal that came ahead is as good as a new one. */
        const val GATE_MILLIS = 300_000L

        /** A part is counted by the day's limit only after this many seconds: passing by costs nothing. */
        const val COUNTED_AFTER = 5f

        /** The next part is brought when this many seconds are ready ahead. */
        const val ENOUGH_AHEAD = 12f

        /** What a swipe brings starts from these bytes of its film: some seven seconds, with the index before them. */
        const val BEGINNING = 600_000L

        /** Bytes a millisecond at which the full copies come back. */
        const val FAST = 150L
        const val TICK_MILLIS = 100L
        const val SLOW_MILLIS = 500L
        const val STANDS_MILLIS = 2_500L
        const val NO_DATA_MILLIS = 10_000L
        const val BUTTONS_MILLIS = 2_400L

        /** A jump on ends here, so the end of a part is always played. */
        const val LAST_MOMENT = 0.6f
        const val RIGHT_MILLIS = 800L

        /** With this share of its seconds played a film is watched. */
        const val WATCHED = 0.9f

        /** What became of the other films is told together, after this time. */
        const val TELL_MILLIS = 1_500L
        const val MAX_NEWS = 20
        const val RESEND_MILLIS = 8_000L
        const val RESENDS = 40

        /** What the server will never take, however often it is sent. */
        val REFUSED = listOf("story_not_started", "story_not_found", "stories_closed")
        const val WRONG_MILLIS = 2_000L
        const val ASK_EVERY_MILLIS = 1_500L
        const val ASK_TRIES = 60
        const val MAX_LOOKUPS = 99
        const val MAX_QUESTION = 500
        val AI_LIMITS = setOf("daily_limit_reached", "subscription_required", "ai_budget_exhausted", "ai_budget_depleted",
            "ai_budget_cooldown", "ai_cooldown")

        fun key(series: String, part: Int) = "$series:$part"
    }
}

/** The word of a line that is said at this second: a longer word takes longer, a sign takes nothing. */
internal fun StoryLineDto.wordAt(at: Float, known: Set<String>): Int {
    val whole = words.filter { it in known }.sumOf { it.length }
    if (whole == 0 || at < this.at || at >= to) return -1
    val said = (at - this.at) / (to - this.at) * whole
    var passed = 0
    words.forEachIndexed { index, word ->
        if (word in known) passed += word.length
        if (word in known && said < passed) return index
    }
    return -1
}
