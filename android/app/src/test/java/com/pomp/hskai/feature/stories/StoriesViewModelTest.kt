package com.pomp.hskai.feature.stories

import com.pomp.hskai.R
import com.pomp.hskai.core.diagnostics.DiagFailure
import com.pomp.hskai.core.diagnostics.DiagSite
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.SavedWordsDto
import com.pomp.hskai.data.api.StoriesFeedDto
import com.pomp.hskai.data.api.StoriesLimitDto
import com.pomp.hskai.data.api.StoriesSeenDto
import com.pomp.hskai.data.api.StoryAskDto
import com.pomp.hskai.data.api.StoryAskRequest
import com.pomp.hskai.data.api.StoryCardDto
import com.pomp.hskai.data.api.StoryCharDto
import com.pomp.hskai.data.api.StoryCheckDto
import com.pomp.hskai.data.api.StoryFinishDto
import com.pomp.hskai.data.api.StoryLineDto
import com.pomp.hskai.data.api.StoryPartDto
import com.pomp.hskai.data.api.StorySeenDto
import com.pomp.hskai.data.api.StoryStartDto
import com.pomp.hskai.data.api.StoryWordDto
import com.pomp.hskai.data.repository.StoriesSource
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** The rules of Lenta, the same ones `tests/e2e/test_stories_web.py` keeps on the web. */
@OptIn(ExperimentalCoroutinesApi::class)
class StoriesViewModelTest {
    private val dispatcher = StandardTestDispatcher()

    @Before fun setUp() = Dispatchers.setMain(dispatcher)
    @After fun tearDown() = Dispatchers.resetMain()

    /** A film that does only what the test says. */
    private class FakePlayer(val listener: StoryPlayer.Listener) : StoryPlayer {
        override var at = 0f
        override var loadedTo = 0f
        override var received = 0L
        var url: String? = null
        var playing = false
        var speed = 1f
        var released = false
        val opened = mutableListOf<Pair<String, Float>>()
        override fun open(url: String?, at: Float) { this.url = url; this.at = at; if (url != null) opened += url to at }
        override fun play() { playing = true }
        override fun pause() { playing = false }
        override fun seek(at: Float) { this.at = at }
        override fun speed(value: Float) { speed = value }
        override fun release() { released = true }
    }

    private class FakeStore : StoryStore {
        val here = mutableSetOf<String>()
        val brought = mutableListOf<String>()
        val begun = mutableListOf<Pair<String, Long>>()
        var speed: Long? = 1_000
        var takes = 0L
        override fun has(url: String) = url in here
        override suspend fun bring(url: String, bytes: Long?): Long? {
            if (bytes == null) brought += url else begun += url to bytes
            delay(takes)
            if (bytes != null) return speed
            if (speed != null) here += url
            return speed
        }
        override fun forget(url: String) { here -= url }
    }

    private inner class FakeSource : StoriesSource {
        val feeds = mutableListOf<Pair<String?, Int?>>()
        val starts = mutableListOf<Int>()
        val finishes = mutableListOf<Triple<Int, Int?, Map<String, Int>>>()
        val asked = mutableListOf<StoryAskRequest>()
        val stars = mutableListOf<Pair<String, Boolean>>()
        val told = mutableListOf<StorySeenDto>()
        var feed: (String?, Int?) -> ApiResult<StoriesFeedDto> = { series, part -> ApiResult.Success(feedOf(series, part)) }
        var start: (Int) -> ApiResult<StoryStartDto> = { ApiResult.Success(started()) }
        var waiting: CompletableDeferred<ApiResult<StoryStartDto>>? = null
        var finish: (Int?) -> ApiResult<StoryFinishDto> = { ApiResult.Success(StoryFinishDto(ok = true, correct = it == 1, right = 1, next = 2)) }
        var seen: ApiResult<StoriesSeenDto> = ApiResult.Success(StoriesSeenDto(ok = true))
        var save: ApiResult<SavedWordsDto> = ApiResult.Success(SavedWordsDto(ok = true))
        var answers = ArrayDeque<ApiResult<StoryAskDto>>()

        /** How long the server takes, in milliseconds. */
        var feedTakes = 0L
        var startTakes = 0L
        override suspend fun feed(language: String, series: String?, part: Int?): ApiResult<StoriesFeedDto> { feeds += series to part; return feed(series, part).also { delay(feedTakes) } }
        override suspend fun start(language: String, series: String, part: Int): ApiResult<StoryStartDto> { starts += part; return (waiting?.await() ?: start(part)).also { delay(startTakes) } }
        override suspend fun finish(series: String, part: Int, answer: Int?, lookups: Map<String, Int>): ApiResult<StoryFinishDto> {
            finishes += Triple(part, answer, lookups.toMap())
            return finish(answer)
        }
        override suspend fun seen(parts: List<StorySeenDto>): ApiResult<StoriesSeenDto> { told += parts; return seen }
        override suspend fun save(word: String, saved: Boolean): ApiResult<SavedWordsDto> { stars += word to saved; return save }
        override suspend fun ask(question: StoryAskRequest): ApiResult<StoryAskDto> { asked += question; return answers.removeFirst() }
    }

    private val source = FakeSource()
    private val store = FakeStore()
    private val players = mutableListOf<FakePlayer>()
    private val player get() = players.last()
    private val reports = mutableListOf<Pair<DiagFailure, DiagSite>>()
    private val spoken = mutableListOf<List<String>>()
    private var connection = StoryConnection()
    private var look = StoryLook()

    private fun started(remaining: Int? = 2) = StoryStartDto(ok = true, video = film("a", 1), light = film("a", 1, "light"), remaining = remaining,
        check = StoryCheckDto("想", listOf("ichmoq", "xohlamoq", "kutmoq"), right = 1))

    private fun film(series: String, part: Int, copy: String = "full") = "https://media.hskai.app/$series/$part-$copy.mp4"

    private fun part(series: String, number: Int, closed: Boolean = false) = StoryPartDto(
        series = series, part = number, seconds = 30f, video = film(series, number).takeUnless { closed }, light = film(series, number, "light").takeUnless { closed },
        lines = listOf(
            StoryLineDto(0f, 4f, "我想喝。", "Men ichmoqchiman.", listOf("我", "想", "喝", "。"), listOf(listOf("Nega?", "Shuning uchun."))),
            StoryLineDto(4f, 8f, "好。", "Yaxshi.", listOf("好", "。")),
        ),
        words = listOf("我" to "men", "想" to "xohlamoq", "喝" to "ichmoq", "好" to "yaxshi")
            .associate { (zh, uz) -> zh to StoryWordDto(gloss = uz, meaning = uz, say = if (zh == "想") listOf("想", "要") else emptyList()) },
        chars = mapOf("想" to StoryCharDto(hint = "yurak")),
    )

    private fun card(series: String, next: Int? = 1, done: List<Int> = emptyList()) = StoryCardDto(series, series.uppercase(), next, listOf(1, 2, 3), done)

    private fun feedOf(series: String?, number: Int?, closed: Boolean = false, done: List<Int> = emptyList()): StoriesFeedDto {
        val first = series ?: "a"
        val from = number ?: 1
        return StoriesFeedDto(ok = true, limit = StoriesLimitDto(3), saved = listOf("我"), new = listOf("想"), due = listOf("喝"),
            series = listOf(card("a", done = done), card("b")), parts = listOf(part(first, from, closed), part(first, from + 1, closed)).filter { it.part <= 3 })
    }

    private fun model() = StoriesViewModel(source, StoryTools(
        player = { FakePlayer(it).also(players::add) }, store = store, connection = { connection },
        readLook = { look }, writeLook = { look = it }, say = { spoken += it }, stopSaying = {},
        report = { failure, site -> reports += failure to site }, now = { dispatcher.scheduler.currentTime },
    ), "uz")

    /** Runs the film to a second, as the player would tell it. */
    private fun TestScope.filmAt(to: Float, loaded: Float = 30f) {
        player.loadedTo = loaded
        if (!player.playing) return
        player.listener.onRolling()
        player.at = to
        advanceTimeBy(150)
        runCurrent()
    }

    private fun TestScope.entered(): StoriesViewModel = model().also { it.enter(); runCurrent() }

    private fun TestScope.ended(model: StoriesViewModel) {
        filmAt(29.9f)
        player.listener.onEnded()
        runCurrent()
        assertTrue(model.state.value.panel is StoryPanel.Check)
    }

    @Test
    fun `the first part plays at once and is counted only after five seconds`() = runTest(dispatcher) {
        val model = entered()
        assertEquals(listOf(film("a", 1) to 0f), player.opened)
        assertTrue(player.playing)
        filmAt(4.9f)
        assertTrue("passing by costs nothing", source.starts.isEmpty())
        filmAt(5.1f)
        filmAt(9f)
        assertEquals(listOf(1), source.starts)
        assertEquals(StoryMark.NEW, model.state.value.mark("想"))
        assertEquals(StoryMark.DUE, model.state.value.mark("喝"))
        assertEquals(setOf("我"), model.state.value.saved)
        model.leave()
    }

    /** The start of a part and the feed of the next one leave together, and the feed was counted before the start. */
    @Test
    fun `the last new part of the day does not promise one more`() = runTest(dispatcher) {
        source.feed = { series, part -> ApiResult.Success(feedOf(series, part).let { it.copy(limit = StoriesLimitDto(1), parts = it.parts.take(1)) }) }
        source.start = { ApiResult.Success(started(remaining = 0)) }
        val model = entered()
        source.startTakes = 100
        source.feedTakes = 200
        filmAt(6f)
        advanceTimeBy(500)
        ended(model)
        assertTrue("the next part was asked for behind the start", ("a" to 1) in source.feeds)
        model.answer(1)
        advanceTimeBy(900)
        assertEquals(StoryPanel.More(next = 2, left = 0), model.state.value.panel)
    }

    @Test
    fun `at the end the sign plays the part once more`() = runTest(dispatcher) {
        val model = entered()
        filmAt(1f)
        model.playOrStop()
        assertFalse("a stop in the middle goes on from there", model.state.value.ended)
        model.playOrStop()
        ended(model)
        assertTrue(model.state.value.ended)
        model.playOrStop()
        assertFalse(model.state.value.ended)
        assertEquals(0f, player.at, 0.001f)
        assertTrue(player.playing)
        ended(model)
        model.answer(1)
        advanceTimeBy(5_000)
        model.next()
        runCurrent()
        assertFalse("the next part begins", model.state.value.ended)
        model.leave()
    }

    /** The owner, 2027-01-02: signs beside the stop, as on YouTube. */
    @Test
    fun `ten seconds back and on`() = runTest(dispatcher) {
        val model = entered()
        filmAt(1.5f)
        model.skip(10)
        assertEquals(11.5f, player.at, 0.001f)
        assertEquals(11.5f, model.at.value, 0.001f)
        assertTrue(player.playing && model.state.value.line > 0)
        player.listener.onStanding()
        player.listener.onRolling()
        assertTrue("the signs stay under the finger", model.state.value.buttons)
        advanceTimeBy(2_500)
        runCurrent()
        assertFalse("and leave on their own", model.state.value.buttons)
        repeat(3) { model.skip(-10) }
        assertEquals("not before the beginning", 0f, player.at, 0.001f)
        assertEquals(0, model.state.value.line)
        model.playOrStop()
        repeat(2) { model.skip(10) }
        advanceTimeBy(5_000)
        runCurrent()
        assertFalse("what stands stays", player.playing)
        assertTrue(model.state.value.buttons)
        assertEquals(20f, player.at, 0.001f)
        repeat(4) { model.skip(10) }
        assertEquals("the end comes only when it plays", 29.4f, player.at, 0.001f)
        assertFalse(model.state.value.ended)
        model.playOrStop()
        ended(model)
        model.skip(-10)
        assertTrue("beside «once more» there is nothing to skip", model.state.value.ended)
        assertEquals(29.9f, player.at, 0.001f)
        model.leave()
    }

    @Test
    fun `the text follows the film`() = runTest(dispatcher) {
        val model = entered()
        filmAt(1.5f)
        assertEquals(0 to 1, model.state.value.run { line to word })
        filmAt(5f)
        assertEquals(1 to 0, model.state.value.run { line to word })
        model.playFrom(0)
        assertEquals(0, model.state.value.line)
        assertEquals(0.02f, player.at, 0.001f)
        model.leave()
    }

    @Test
    fun `a word stops the film, is said in its pieces and gives the film back`() = runTest(dispatcher) {
        val model = entered()
        filmAt(1.5f)
        model.openWord("想", 0)
        runCurrent()
        assertFalse(player.playing)
        assertEquals(listOf(listOf("想", "要")), spoken)
        assertEquals(listOf(StoryReady.Remember, StoryReady.Explain), (model.state.value.sheet as StorySheet.Word).talk.ready)
        model.closeSheet()
        assertTrue(player.playing)
        filmAt(2f)
        model.openWord("想", 0)
        model.closeSheet()
        ended(model)
        model.answer(1)
        runCurrent()
        assertEquals(listOf(Triple(1, 1, mapOf("想" to 2))), source.finishes)
        model.leave()
    }

    @Test
    fun `an answer is judged at once and the next part is already here`() = runTest(dispatcher) {
        val model = entered()
        filmAt(5.1f)
        assertEquals("the next part is brought whole", listOf(film("a", 2)), store.brought)
        assertEquals("of the film that a swipe brings only the beginning", listOf(film("b", 1) to 600_000L), store.begun)
        ended(model)
        model.answer(0)
        assertEquals("before the server has heard of it", 0 to 1, (model.state.value.panel as StoryPanel.Check).run { chosen to right })
        assertEquals(emptyList<Any>(), source.finishes)
        runCurrent()
        assertEquals(1, source.finishes.size)
        advanceTimeBy(1_900)
        assertTrue("a mistake can be read", model.state.value.panel is StoryPanel.Check)
        advanceTimeBy(200)
        assertEquals(StoryPanel.More(next = 2, left = 2), model.state.value.panel)
        assertEquals(listOf(1), model.state.value.card?.done)
        model.next()
        runCurrent()
        assertEquals(2, model.state.value.part?.part)
        assertEquals("no second request for it", listOf(null to null, "b" to 1), source.feeds)
        assertEquals(film("a", 2) to 0f, player.opened.last())
        model.leave()
    }

    @Test
    fun `an answer that did not arrive is sent behind and the next part waits for it`() = runTest(dispatcher) {
        val model = entered()
        filmAt(5.1f)
        ended(model)
        source.finish = { ApiResult.Failure(ApiError.Timeout) }
        model.answer(1)
        advanceTimeBy(900)
        assertEquals("the learner goes on", StoryPanel.More(next = 2, left = 2), model.state.value.panel)
        model.next()
        runCurrent()
        filmAt(5.1f)
        assertEquals("the end of the part before comes first", listOf(1), source.starts)
        assertEquals("told once", listOf(DiagFailure.SAVE_UNCONFIRMED to DiagSite.STORIES), reports)
        source.finish = { ApiResult.Success(StoryFinishDto(ok = true)) }
        model.online()
        advanceTimeBy(9_000)
        val sent = source.finishes.size
        assertTrue(source.finishes.all { it == Triple<Int, Int?, Map<String, Int>>(1, 1, emptyMap()) })
        ended(model)
        assertEquals(listOf(1, 2), source.starts)
        assertEquals("sent until it has arrived", sent, source.finishes.size)
        model.leave()
    }

    @Test
    fun `an answer the server refuses for good is not sent again`() = runTest(dispatcher) {
        val model = entered()
        ended(model)
        source.finish = { ApiResult.Failure(ApiError.fromCode("story_not_started")) }
        model.answer(1)
        advanceTimeBy(60_000)
        assertEquals(1, source.finishes.size)
        assertEquals(listOf(DiagFailure.SAVE_UNCONFIRMED to DiagSite.STORIES), reports)
        model.leave()
    }

    @Test
    fun `a film that stands goes on in its light copy from the same second`() = runTest(dispatcher) {
        val model = entered()
        filmAt(3f, loaded = 3f)
        player.listener.onStanding()
        advanceTimeBy(600)
        assertTrue(model.state.value.slow)
        assertEquals("the first wait has a little longer", 1, player.opened.size)
        advanceTimeBy(2_000)
        assertEquals(film("a", 1, "light"), player.opened.last().first)
        assertEquals(3f, player.opened.last().second, 0.001f)
        assertTrue("the next parts start with it", look.light)
        model.leave()
    }

    @Test
    fun `the line goes to the film that stands, not to the next one`() = runTest(dispatcher) {
        store.takes = 60_000
        val model = entered()
        filmAt(5.1f)
        assertEquals(1, store.begun.size)
        player.listener.onStanding()
        advanceTimeBy(600)
        filmAt(6f)
        assertEquals("asked for again when there is room", 2, store.begun.size)
        assertTrue("one after another", store.brought.isEmpty())
        model.leave()
    }

    @Test
    fun `ten seconds without a byte are said and reported`() = runTest(dispatcher) {
        look = StoryLook(light = true)
        val model = entered()
        advanceTimeBy(9_000)
        assertNull(model.state.value.panel)
        advanceTimeBy(5_000)
        val trouble = model.state.value.panel as StoryPanel.Trouble
        assertEquals(R.string.hsk_course_stories_video_failed, trouble.title)
        assertEquals(listOf(DiagFailure.LOAD_FAILED to DiagSite.STORIES_MEDIA), reports)
        model.again(trouble)
        assertTrue(player.playing)
        assertNull(model.state.value.panel)
        model.leave()
    }

    @Test
    fun `without a network nothing is reported and the film returns with it`() = runTest(dispatcher) {
        connection = StoryConnection(online = false)
        source.feed = { _, _ -> ApiResult.Failure(ApiError.Offline) }
        val model = entered()
        assertTrue((model.state.value.panel as StoryPanel.Trouble).offline)
        assertTrue(reports.isEmpty())
        connection = StoryConnection()
        source.feed = { series, part -> ApiResult.Success(feedOf(series, part)) }
        model.online()
        runCurrent()
        assertTrue(player.playing)
        model.leave()
    }

    @Test
    fun `data saver keeps the light copy and brings no film ahead`() = runTest(dispatcher) {
        connection = StoryConnection(saving = true)
        val model = entered()
        assertEquals(film("a", 1, "light"), player.url)
        filmAt(6f)
        assertTrue(store.brought.isEmpty() && store.begun.isEmpty())
        model.leave()
    }

    @Test
    fun `the day's limit comes from the server and Pro opens the same part`() = runTest(dispatcher) {
        val spent = ApiError.LimitReached("Ertaga ochiladi", "2099-01-01T00:00:00Z", R.string.hsk_course_stories_limit)
        source.feed = { series, part -> ApiResult.Success(feedOf(series, part, closed = true, done = listOf(1))) }
        source.start = { ApiResult.Failure(spent) }
        val model = entered()
        assertEquals(StoryPanel.Limit(spent, "a" to 1), model.state.value.panel)
        assertFalse(player.playing)
        source.feed = { series, part -> ApiResult.Success(feedOf(series, part)) }
        source.start = { ApiResult.Success(started(remaining = null)) }
        model.opened()
        runCurrent()
        assertNull(model.state.value.panel)
        assertTrue(player.playing)
        model.leave()
    }

    @Test
    fun `the refusal comes with the last free part and opens the limit window at once`() = runTest(dispatcher) {
        val refusal = StoriesLimitDto(0, allowed = false, limitText = "Ertaga ochiladi", resetAt = "2099-01-01T00:00:00Z")
        source.feed = { series, from -> ApiResult.Success(feedOf(series, from).let { feed -> feed.copy(parts = feed.parts.map { if (it.part == 1) it else part("a", it.part, closed = true) }) }) }
        source.start = { ApiResult.Success(started(remaining = 0).copy(limit = refusal)) }
        val model = entered()
        ended(model)
        model.answer(1)
        advanceTimeBy(900)
        runCurrent()
        // The server is silent now; when it answers, it says the same.
        val answer = CompletableDeferred<ApiResult<StoryStartDto>>()
        source.waiting = answer
        model.next()
        runCurrent()
        val panel = model.state.value.panel as StoryPanel.Limit
        assertEquals("Ertaga ochiladi", panel.error.limitText)
        assertTrue(panel.open)
        model.closeLimit()
        answer.complete(ApiResult.Failure(panel.error))
        runCurrent()
        assertEquals("the window opens once", panel.copy(open = false), model.state.value.panel)
        model.leave()
    }

    @Test
    fun `a start refused without a network is asked again at the end`() = runTest(dispatcher) {
        source.start = { ApiResult.Failure(ApiError.Offline) }
        val model = entered()
        filmAt(5.1f)
        source.start = { ApiResult.Success(started()) }
        ended(model)
        assertEquals(listOf(1, 1), source.starts)
        model.leave()
    }

    @Test
    fun `another order of the parts is read again`() = runTest(dispatcher) {
        source.start = { ApiResult.Failure(ApiError.Server("story_part_order", R.string.error_unknown)) }
        val model = entered()
        filmAt(5.1f)
        runCurrent()
        assertEquals(listOf(null to null, "a" to null), source.feeds)
        model.leave()
    }

    @Test
    fun `a closed switch and an empty feed are told to the app`() = runTest(dispatcher) {
        source.feed = { _, _ -> ApiResult.Failure(ApiError.Server("stories_closed", R.string.error_unknown)) }
        val model = entered()
        assertTrue(model.state.value.closed)
        assertTrue(reports.isEmpty())
        model.leave()
        source.feed = { _, _ -> ApiResult.Success(StoriesFeedDto(ok = true)) }
        model.enter()
        runCurrent()
        assertFalse("asked again on the next visit", model.state.value.closed)
        assertTrue(model.state.value.empty)
        model.leave()
    }

    @Test
    fun `the star shows at once and comes back when the list is full`() = runTest(dispatcher) {
        val model = entered()
        model.openWord("想", 0)
        model.keepWord()
        assertTrue("想" in model.state.value.saved)
        runCurrent()
        source.save = ApiResult.Failure(ApiError.Server("saved_words_full", R.string.hsk_course_stories_full))
        model.closeSheet()
        model.openWord("喝", 0)
        model.keepWord()
        runCurrent()
        assertEquals(setOf("我", "想"), model.state.value.saved)
        assertEquals(listOf("想" to true, "喝" to true), source.stars)
        model.leave()
    }

    @Test
    fun `ready questions are data and only a typed one goes to the AI`() = runTest(dispatcher) {
        val model = entered()
        model.askLine()
        model.askReady(StoryReady.Asked("Nega?", "Shuning uchun."))
        assertEquals(listOf(StorySaid.Mine("Nega?"), StorySaid.Answer("Shuning uchun.")), model.state.value.sheet?.talk?.said)
        assertTrue(source.asked.isEmpty())
        source.answers += ApiResult.Failure(ApiError.Server("assistant_busy", R.string.error_unknown))
        source.answers += ApiResult.Success(StoryAskDto(ok = true, status = "processing"))
        source.answers += ApiResult.Success(StoryAskDto(ok = true, status = "done", text = "Javob"))
        model.draft("  Yana misol?  ")
        model.ask()
        model.ask()
        runCurrent()
        assertEquals(StorySaid.Waiting, model.state.value.sheet?.talk?.said?.last())
        advanceTimeBy(3_100)
        runCurrent()
        assertEquals(StorySaid.Answer("Javob"), model.state.value.sheet?.talk?.said?.last())
        assertEquals("one question however often it is sent", 1, source.asked.map { it.id }.distinct().size)
        assertEquals("Yana misol?", source.asked.first().text)
        assertEquals("a part is started before a question about it", listOf(1), source.starts)
        model.leave()
    }

    @Test
    fun `a failed question returns to the input and a spent one says so`() = runTest(dispatcher) {
        val model = entered()
        model.openWord("想", 0)
        source.answers += ApiResult.Failure(ApiError.Timeout)
        model.draft("Savol")
        model.ask()
        runCurrent()
        assertEquals(StorySaid.Failed, model.state.value.sheet?.talk?.said?.last())
        assertEquals("Savol", model.state.value.sheet?.talk?.draft)
        source.answers += ApiResult.Failure(ApiError.Server("daily_limit_reached", R.string.error_unknown))
        model.ask()
        runCurrent()
        assertEquals(StorySaid.Limit, model.state.value.sheet?.talk?.said?.last())
        model.leave()
    }

    @Test
    fun `the small try marks the word's own meaning as right`() = runTest(dispatcher) {
        val model = entered()
        model.openWord("想", 0)
        model.askReady(StoryReady.Remember)
        val attempt = model.state.value.sheet?.talk?.said?.last() as StorySaid.Try
        assertEquals(2, attempt.options.size)
        assertTrue("xohlamoq" in attempt.options)
        model.tryOption(0)
        assertEquals(0, (model.state.value.sheet?.talk?.said?.last() as StorySaid.Try).chosen)
        model.leave()
    }

    @Test
    fun `leaving frees the player and coming back goes on from the same second`() = runTest(dispatcher) {
        val model = entered()
        filmAt(7f)
        model.leave()
        assertTrue(player.released)
        assertNull(model.playerOnScreen.value)
        val left = players.size
        model.enter()
        runCurrent()
        assertEquals(left + 1, players.size)
        assertEquals(film("a", 1) to 7f, player.opened.single())
        assertTrue(player.playing)
        assertNotNull(model.state.value.part)
        model.leave()
    }

    @Test
    fun `another course level forgets the old order of the series`() = runTest(dispatcher) {
        val model = model()
        model.onCourseChanged("hsk1")
        model.enter()
        runCurrent()
        model.leave()
        model.onCourseChanged("hsk1")
        assertNotNull(model.state.value.part)
        model.onCourseChanged("hsk2")
        assertNull(model.state.value.part)
    }

    @Test
    fun `another series comes with a swipe and slow speech with the settings`() = runTest(dispatcher) {
        val model = entered()
        model.other(-1)
        runCurrent()
        assertEquals("nothing was there before the first one", "a", model.state.value.part?.series)
        model.other(1)
        runCurrent()
        assertEquals("b", model.state.value.part?.series)
        model.changeLook { it.at(0.75f) }
        assertEquals(0.75f, player.speed)
        runCurrent()
        assertTrue(look.slow)
        model.changeLook { it.at(0.5f) }
        assertEquals("one step slower (the owner, 2027-01-02)", 0.5f, player.speed)
        runCurrent()
        assertEquals(listOf(false, true), listOf(look.slow, look.slowest))
        model.other(1)
        runCurrent()
        assertEquals("the next film goes on with it", 0.5f, player.speed)
        model.changeLook { it.at(1f) }
        assertEquals(1f, player.speed)
        model.leave()
    }

    @Test
    fun `the speed a phone kept before the slower step stays the same`() {
        assertEquals(listOf(0.75f, 1f, 0.5f), listOf("""{"slow":true}""", """{"slow":false}""", """{"slowest":true}""")
            .map { Json.decodeFromString<StoryLook>(it).speed })
    }

    /** A server that knows which parts of its films are watched, which film was swiped away and where Lenta was closed in one. */
    private fun films(vararg parts: Pair<String, Int>, watched: Set<Pair<String, Int>> = emptySet(), away: Set<String> = emptySet(), places: Map<Pair<String, Int>, Int> = emptyMap()) {
        source.feed = { series, number ->
            val all = parts.map { (id, count) ->
                val done = (1..count).filter { id to it in watched }
                StoryCardDto(id, id, (1..count).firstOrNull { it !in done }, (1..count).toList(), done, left = id in away)
            }.sortedBy { it.series != series && (it.next == null || it.left) }
            val first = all.firstOrNull { it.series == series } ?: all.first()
            val from = number ?: first.next ?: 1
            ApiResult.Success(StoriesFeedDto(ok = true, limit = StoriesLimitDto(null), series = listOf(first) + (all - first),
                parts = listOf(from, from + 1).filter { it <= first.parts.size }.map { part(first.series, it).copy(place = places[first.series to it]) }))
        }
    }

    private fun StoriesViewModel.shows() = state.value.let { if (it.none) null else it.part?.series to it.part?.part }

    private fun TestScope.swipe(model: StoriesViewModel, step: Int) {
        model.other(step)
        runCurrent()
    }

    /** The question is answered, and the screen turns the page when the film asks for it. */
    private fun TestScope.goesOn(model: StoriesViewModel, option: Int = 1, after: Long = 800) {
        model.answer(option)
        advanceTimeBy(after - 50)
        assertFalse("first the answer can be read", model.state.value.turns)
        advanceTimeBy(100)
        assertTrue(model.state.value.turns)
        swipe(model, 1)
        assertFalse(model.state.value.turns)
    }

    /** The owner, 2027-01-02: after the question of a film without a next part, like a swipe. */
    @Test
    fun `after the question of a last part the next film comes by itself`() = runTest(dispatcher) {
        films("a" to 1, "b" to 2)
        val model = entered()
        ended(model)
        goesOn(model, option = 0, after = 2_000)
        assertEquals("b" to 1, model.shows())
        assertTrue(player.playing)
        ended(model)
        model.answer(1)
        advanceTimeBy(5_000)
        assertFalse(model.state.value.turns)
        assertEquals("a film with a next part offers it, as before", StoryPanel.More(next = 2, left = 2), model.state.value.panel)
        model.leave()
    }

    @Test
    fun `it does not turn to a watched one by itself`() = runTest(dispatcher) {
        films("a" to 1, "b" to 1, "c" to 1)
        val model = entered()
        swipe(model, 1)
        ended(model)
        swipe(model, -1)
        assertEquals("back to the first one, with the second watched behind it", "a" to 1, model.shows())
        ended(model)
        goesOn(model)
        assertEquals("c" to 1, model.shows())
        model.leave()
    }

    @Test
    fun `it does not run into the limit by itself`() = runTest(dispatcher) {
        films("a" to 1, "b" to 2)
        source.start = { ApiResult.Success(started(remaining = 0)) }
        val model = entered()
        ended(model)
        model.answer(1)
        advanceTimeBy(5_000)
        assertFalse(model.state.value.turns)
        assertEquals(StoryPanel.More(next = null, left = 0), model.state.value.panel)
        model.leave()
        // A film begun before takes nothing of the day, and it goes on from its second.
        films("a" to 1, "b" to 2, places = mapOf(("b" to 1) to 12))
        val other = entered()
        ended(other)
        goesOn(other)
        assertEquals(film("b", 1) to 12f, player.opened.last())
        other.leave()
    }

    /** The owner, 2027-01-02: a watched film never comes back. */
    @Test
    fun `a film that was swiped away does not come by itself`() = runTest(dispatcher) {
        films("a" to 2, "b" to 1)
        source.seen = ApiResult.Failure(ApiError.Offline)
        val model = entered()
        listOf(1f, 2f, 5.5f).forEach { filmAt(it) }
        swipe(model, 1)
        assertEquals("b" to 1, model.shows())
        assertTrue("told a little later, with the next ones", source.told.isEmpty())
        advanceTimeBy(1_600)
        val one = source.told.single()
        assertEquals(listOf("a", 1, null), listOf(one.series, one.part, one.place))
        assertTrue(one.seconds in 3..5)
        source.seen = ApiResult.Success(StoriesSeenDto(ok = true))
        model.online()
        runCurrent()
        assertEquals("without a connection it was kept", listOf(one, one), source.told)
        swipe(model, 1)
        assertNull("the first one is not new any more", model.shows())
        model.round(again = false)
        runCurrent()
        assertEquals("b" to 1, model.shows())
        swipe(model, 1)
        assertEquals("«go on watching» brings it", "a" to 1, model.shows())
        model.leave()
        // The server remembers it on the next visit.
        films("a" to 2, "b" to 1, away = setOf("a"))
        val next = entered()
        assertEquals("b" to 1, next.shows())
        swipe(next, 1)
        assertNull(next.shows())
        next.leave()
    }

    @Test
    fun `Lenta closed in the middle goes on from there once`() = runTest(dispatcher) {
        val model = entered()
        listOf(1f, 7f).forEach { filmAt(it) }
        model.leave()
        runCurrent()
        assertEquals(listOf("a", 1, 7), source.told.single().let { listOf(it.series, it.part, it.place) })
        films("a" to 1, "b" to 1, places = mapOf(("a" to 1) to 12))
        val again = entered()
        assertEquals(film("a", 1) to 12f, player.opened.single())
        listOf(13f, 14f).forEach { filmAt(it) }
        again.leave()
        runCurrent()
        assertNull("opened once more and closed at once: it is not wanted", source.told.last().place)
    }

    @Test
    fun `a film without its last seconds is watched`() = runTest(dispatcher) {
        films("a" to 2, "b" to 1)
        val model = entered()
        (0..27).forEach { filmAt(it + 0.5f) }
        swipe(model, 1)
        advanceTimeBy(1_600)
        assertEquals(listOf(Triple<Int, Int?, Map<String, Int>>(1, null, emptyMap())), source.finishes)
        assertTrue(source.told.none { it.series == "a" })
        swipe(model, 1)
        assertEquals("a" to 2, model.shows())
        model.leave()
    }

    @Test
    fun `a swipe brings the next part of another series and never a watched one`() = runTest(dispatcher) {
        films("a" to 3, "b" to 2, "c" to 1, watched = setOf("b" to 1, "c" to 1))
        val model = entered()
        ended(model)
        model.answer(1)
        advanceTimeBy(900)
        swipe(model, 1)
        assertEquals("its own next part", "b" to 2, model.shows())
        swipe(model, 1)
        assertEquals("nothing of the watched one; the first goes on", "a" to 2, model.shows())
        ended(model)
        swipe(model, 1)
        assertEquals("watched to its end, also without an answer", listOf(1 to 1, 2 to null), source.finishes.map { it.first to it.second })
        assertEquals("a" to 3, model.shows())
        swipe(model, -1)
        assertEquals("back the way the learner came", "a" to 2, model.shows())
        swipe(model, -1)
        assertEquals("b" to 2, model.shows())
        swipe(model, 1)
        swipe(model, 1)
        assertEquals("a" to 3, model.shows())
        model.leave()
    }

    @Test
    fun `the place of the film says that nothing new is left`() = runTest(dispatcher) {
        films("a" to 2, "b" to 1, watched = setOf("a" to 1, "a" to 2))
        val model = entered()
        assertEquals("b" to 1, model.shows())
        swipe(model, 1)
        assertNull(model.shows())
        assertNull("nothing plays behind it", player.url)
        assertTrue(model.state.value.unfinished && model.state.value.watched)
        assertFalse("there is nothing after it", model.state.value.may(1))
        swipe(model, -1)
        assertEquals("b" to 1, model.shows())
        swipe(model, 1)
        model.round(again = false)
        runCurrent()
        assertEquals("b" to 1, model.shows())
        ended(model)
        goesOn(model)
        assertNull("after the last question of the last film", model.shows())
        assertFalse(model.state.value.unfinished)
        model.round(again = true)
        runCurrent()
        assertEquals("from the beginning", "a" to 1, model.shows())
        ended(model)
        model.answer(1)
        advanceTimeBy(900)
        model.next()
        runCurrent()
        assertEquals("a watched film goes on in its order too", "a" to 2, model.shows())
        swipe(model, 1)
        assertEquals("b" to 1, model.shows())
        swipe(model, 1)
        assertNull(model.shows())
        model.leave()
    }

    @Test
    fun `with everything watched it says so at once and asks again on the next visit`() = runTest(dispatcher) {
        films("a" to 1, watched = setOf("a" to 1))
        val model = entered()
        assertNull(model.shows())
        assertTrue(player.opened.isEmpty())
        model.leave()
        films("a" to 1, "new" to 2, watched = setOf("a" to 1))
        model.enter()
        runCurrent()
        assertEquals("new" to 1, model.shows())
        assertTrue(player.playing)
        model.leave()
    }

    @Test
    fun `a longer word takes longer and a sign takes nothing`() {
        val line = StoryLineDto(at = 10f, to = 14f, words = listOf("你好", ",", "我", "来"))
        val known = setOf("你好", "我", "来")
        assertEquals(listOf(-1, 0, 0, 2, 3, -1), listOf(9.9f, 10f, 11.9f, 12.1f, 13.5f, 14f).map { line.wordAt(it, known) })
    }

    @Test
    fun `only MP3 pieces are joined into one word`() {
        assertEquals(listOf<Byte>(1, 2, 3), joined(listOf(byteArrayOf(1, 2), byteArrayOf(3))).toList())
        assertTrue(isWav("RIFF1234WAVE".toByteArray()))
        assertFalse(isWav("ID3".toByteArray()))
    }

    @Test
    fun `bold words of an AI answer lose their stars`() {
        val text = marked("Bu **想** so'zi")
        assertEquals("Bu 想 so'zi", text.text)
        assertEquals(3 to 4, text.spanStyles.single { it.item.fontWeight != null }.run { start to end })
    }
}
