package com.pomp.hskai.feature.voice

import com.pomp.hskai.core.audio.LiveVoiceAudioEngine
import com.pomp.hskai.core.audio.VoiceRecorder
import com.pomp.hskai.core.audio.VoiceRecording
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidFeatureApi
import com.pomp.hskai.data.api.VoiceEndResponse
import com.pomp.hskai.data.api.VoiceMessageRequest
import com.pomp.hskai.data.api.VoiceMessageResponse
import com.pomp.hskai.data.api.VoiceStartRequest
import com.pomp.hskai.data.api.VoiceStartResponse
import com.pomp.hskai.data.api.VoiceStatusResponse
import com.pomp.hskai.data.repository.FeatureRepository
import androidx.lifecycle.ViewModelStore
import java.io.IOException
import java.lang.reflect.Proxy
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

@OptIn(ExperimentalCoroutinesApi::class)
class VoiceViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    @Before fun setUp() { Dispatchers.setMain(dispatcher) }
    @After fun tearDown() { Dispatchers.resetMain() }

    private class Connection : LiveVoiceConnection {
        override val events = MutableSharedFlow<LiveVoiceEvent>(extraBufferCapacity = 16)
        override val maxSeconds = 180
        var closes = 0
        var micOff = false
        val sentTexts = mutableListOf<String>()
        override fun sendAudio(pcm: ByteArray) = Unit
        override fun sendText(text: String) { sentTexts += text }
        override fun setMuted(muted: Boolean) { micOff = muted }
        override fun close() {
            closes++
            // Emulate the old socket reporting its deliberate close as loss.
            events.tryEmit(LiveVoiceEvent.Failed("live_connection_lost"))
        }
    }

    private class Audio : LiveVoiceAudioEngine {
        var starts = 0
        var playing = false
        override fun start(onPcmChunk: (ByteArray) -> Unit) { starts++; playing = true }
        override fun setMuted(muted: Boolean) = Unit
        override fun playPcm(pcm: ByteArray) = true
        override fun clearPlayback() = Unit
        override fun stop() { playing = false }
    }

    private class Recorder : VoiceRecorder {
        override val isRecording = false
        override fun start() = Unit
        override suspend fun stop() = VoiceRecording("", 0)
        override fun cancel() = Unit
    }

    private inner class Fixture {
        val first = Connection()
        val audio = Audio()
        var connections = 0
        var statusCalls = 0
        var starts = 0
        var ends = 0
        var startFails = false
        var startMode = "live"
        val startModes = mutableListOf<String?>()
        val typed = mutableListOf<String>()
        var connect: suspend (Int) -> LiveVoiceConnection = { first }
        // Only Voice methods may be called; unrelated API methods fail loudly.
        private val api = Proxy.newProxyInstance(
            AndroidFeatureApi::class.java.classLoader,
            arrayOf(AndroidFeatureApi::class.java),
        ) { _, method, args ->
            when (method.name) {
                "voiceStatus" -> {
                    statusCalls++
                    Response.success(VoiceStatusResponse(ok = true, liveAvailable = true, remainingVoiceLimit = 3))
                }
                "voiceStart" -> {
                    starts++
                    startModes += (args[1] as VoiceStartRequest).mode
                    check(!startFails) { "fixture unavailable" }
                    Response.success(VoiceStartResponse(ok = true, sessionId = "owned-session", mode = startMode))
                }
                "voiceMessage" -> {
                    val text = (args[1] as VoiceMessageRequest).text
                    typed += text
                    Response.success(VoiceMessageResponse(
                        ok = true, transcription = text, chineseReply = "好的", pinyin = "hǎo de",
                        translation = "Mayli", remainingLimit = 2, turnCount = typed.size,
                    ))
                }
                "voiceEnd" -> { ends++; Response.success(VoiceEndResponse(ok = true)) }
                else -> error("Unexpected API call: ${method.name}")
            }
        } as AndroidFeatureApi
        val vm = VoiceViewModel(
            FeatureRepository(api, accessToken = { ApiResult.Success("test-token") }), Recorder(),
            liveVoiceGateway = object : LiveVoiceGateway {
                override suspend fun connect(sessionId: String): LiveVoiceConnection {
                    assertEquals("owned-session", sessionId)
                    return connect(++connections)
                }
            },
            liveVoiceAudioEngine = audio, liveIoDispatcher = dispatcher,
        )
        // The reset() API starts a fresh status request, so it is not suitable
        // for test teardown. Clearing the owning store cancels viewModelScope.
        private val owner = ViewModelStore().apply { put("voice-test", vm) }
        fun dispose() { owner.clear() }
    }

    @Test fun deliberateCloseAndLateEventsProduceOnlyOneReconnect() = runTest(dispatcher) {
        val f = Fixture()
        val replacement = Connection()
        f.connect = { if (it == 1) f.first else replacement }
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            f.first.events.tryEmit(LiveVoiceEvent.Failed("live_connection_lost")); runCurrent()
            advanceTimeBy(1_300); runCurrent()
            f.first.events.tryEmit(LiveVoiceEvent.Failed("live_connection_lost")); runCurrent()
            assertEquals(2, f.connections)
            assertEquals(1, f.first.closes)
            assertTrue(f.vm.state.value.isLiveConnected)
            assertNull(f.vm.state.value.error)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun endingDuringReconnectDoesNotReopenTheMicrophone() = runTest(dispatcher) {
        val f = Fixture()
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            f.first.events.tryEmit(LiveVoiceEvent.Failed("live_connection_lost")); runCurrent()
            f.vm.endSession(); runCurrent()
            advanceTimeBy(5_000); runCurrent()
            assertEquals(1, f.connections)
            assertEquals(1, f.ends)
            assertFalse(f.audio.playing)
            assertNotNull(f.vm.state.value.result)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun endingDuringPendingConnectionCannotResurrectTheCall() = runTest(dispatcher) {
        val f = Fixture()
        val pending = CompletableDeferred<LiveVoiceConnection>()
        f.connect = { pending.await() }
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            f.vm.endSession(); runCurrent()
            pending.complete(Connection()); runCurrent()
            assertEquals(0, f.audio.starts)
            assertEquals(1, f.ends)
            assertNull(f.vm.state.value.sessionId)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun aFailedReconnectRetriesWithoutStartingANewConversation() = runTest(dispatcher) {
        val f = Fixture()
        val initial = Connection()
        f.connect = { when (it) { 1 -> initial; 2 -> throw IOException("live_connect_failed"); else -> Connection() } }
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            initial.events.tryEmit(LiveVoiceEvent.Failed("live_connection_lost")); runCurrent()
            advanceTimeBy(1_300); runCurrent()
            advanceTimeBy(2_500); runCurrent()
            assertEquals(3, f.connections)
            assertEquals(1, f.starts)
            assertTrue(f.vm.state.value.isLiveConnected)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun budgetLimitEndsTheCallWithoutRetryOrFallback() = runTest(dispatcher) {
        val f = Fixture()
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            f.first.events.tryEmit(LiveVoiceEvent.Terminal("budget_limit")); runCurrent()
            advanceTimeBy(5_000); runCurrent()
            assertEquals(1, f.connections)
            assertEquals(1, f.starts)
            assertEquals(1, f.ends)
            assertNotNull(f.vm.state.value.result)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun reconnectAfterACompletedTurnIsBoundedAndKeepsTheConversation() = runTest(dispatcher) {
        val f = Fixture()
        f.connect = { if (it == 1) f.first else throw IOException("live_connect_failed") }
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            f.first.events.tryEmit(LiveVoiceEvent.TurnComplete(LiveVoiceTurn(
                transcription = "你好", chineseReply = "你好！", pinyin = "nǐ hǎo", translation = "salom",
                correction = null, suggestions = emptyList(), remainingLimit = 3,
                turnCount = 8, maxDialogs = 0, shouldEnd = false, number = 1,
            ))); runCurrent()
            assertTrue(f.vm.state.value.hasSession)
            f.first.events.tryEmit(LiveVoiceEvent.Failed("live_connection_lost")); runCurrent()
            advanceTimeBy(10_000); runCurrent()
            assertEquals(4, f.connections)
            assertEquals(1, f.starts)
            assertEquals(0, f.ends)
            assertEquals(8, f.vm.state.value.turnCount)
            assertEquals("owned-session", f.vm.state.value.sessionId)
            assertFalse(f.vm.state.value.isLiveConnecting)
            assertTrue(f.vm.state.value.error is ApiError.Server)
            advanceTimeBy(10_000); runCurrent()
            assertEquals(4, f.connections)
        } finally { f.dispose(); runCurrent() }
    }

    private fun check(number: Int, said: String, reply: String, translation: String, correction: String? = null) =
        LiveVoiceEvent.TurnComplete(LiveVoiceTurn(
            transcription = said, chineseReply = reply, pinyin = "pīnyīn", translation = translation,
            correction = correction, suggestions = emptyList(), remainingLimit = 3,
            turnCount = number, maxDialogs = 0, shouldEnd = false, number = number,
        ))

    private fun Fixture.say(event: LiveVoiceEvent) { first.events.tryEmit(event) }

    private fun Fixture.words() = vm.state.value.lines.filter { it.liveTurn != null }
        .map { it.speaker to it.hanzi.ifBlank { it.text } }

    @Test fun wordsAppearAsTheyAreSaidAndALateCheckFillsItsOwnTurn() = runTest(dispatcher) {
        val f = Fixture()
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            f.say(LiveVoiceEvent.UserText(1, "我昨天")); runCurrent()
            assertEquals(listOf(VoiceSpeaker.USER to "我昨天"), f.words())
            f.say(LiveVoiceEvent.UserText(1, "我昨天去"))
            f.say(LiveVoiceEvent.AiText(1, "你去哪儿了？", isFinal = true))
            f.say(LiveVoiceEvent.UserText(2, "学校"))
            f.say(LiveVoiceEvent.Audio(ByteArray(960)))
            f.say(LiveVoiceEvent.AiText(2, "好！", isFinal = false)); runCurrent()
            val spoken = listOf(
                VoiceSpeaker.USER to "我昨天去", VoiceSpeaker.AI to "你去哪儿了？",
                VoiceSpeaker.USER to "学校", VoiceSpeaker.AI to "好！",
            )
            assertEquals(spoken, f.words())
            assertTrue(f.vm.state.value.isAiSpeaking)

            f.vm.toggleRecording(); runCurrent() // the learner mutes the microphone
            f.say(check(1, "我昨天去", "你去哪儿了？", "Qayerga bording?", "我昨天去了")); runCurrent()
            assertEquals(spoken, f.words())
            val reply = f.vm.state.value.lines.first { it.translation == "Qayerga bording?" }
            assertEquals("你去哪儿了？", reply.hanzi)
            assertEquals("我昨天去了", reply.correction)
            // The late check changes neither who is speaking nor the microphone.
            assertTrue(f.vm.state.value.isAiSpeaking)
            assertTrue(f.vm.state.value.isLiveMuted)
            assertTrue(f.first.micOff)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun aTypedLineIsShownOnceAndTheMicrophoneReturnsAfterItsAnswer() = runTest(dispatcher) {
        val f = Fixture()
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            f.vm.sendTypedMessage("我不忙"); runCurrent()
            assertEquals(listOf("我不忙"), f.first.sentTexts)
            assertTrue(f.first.micOff)
            f.say(LiveVoiceEvent.UserText(1, "我不忙"))
            f.say(LiveVoiceEvent.Audio(ByteArray(960))); runCurrent()
            assertEquals(1, f.vm.state.value.lines.count { it.speaker == VoiceSpeaker.USER })
            assertFalse(f.vm.state.value.isSending)
            assertTrue(f.first.micOff)
            f.say(LiveVoiceEvent.AiText(1, "太好了！", isFinal = true)); runCurrent()
            advanceTimeBy(100); runCurrent()
            assertFalse(f.first.micOff)
            assertFalse(f.vm.state.value.isLiveMuted)
            assertFalse(f.vm.state.value.isAiSpeaking)
            f.say(check(1, "我不忙", "太好了！", "Zo'r!", "我不忙。")); runCurrent()
            assertEquals(1, f.vm.state.value.lines.count { it.speaker == VoiceSpeaker.USER })
            assertEquals("我不忙。", voiceV8Messages(f.vm.state.value.lines).single { it.user }.correction)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun wordsRecognisedAfterTheReplyBeganStandAboveIt() = runTest(dispatcher) {
        val f = Fixture()
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            f.say(LiveVoiceEvent.AiText(1, "你好！", isFinal = false))
            f.say(LiveVoiceEvent.UserText(1, "你好")); runCurrent()
            assertEquals(listOf(VoiceSpeaker.USER to "你好", VoiceSpeaker.AI to "你好！"), f.words())
            // An explanation in the learner's language has no translation line.
            f.say(check(1, "你好", "Bu salomlashish.", "")); runCurrent()
            assertEquals("", voiceV8Messages(f.vm.state.value.lines).last().translation)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun aSessionExpiredDuringConnectEndsWithoutRetrying() = runTest(dispatcher) {
        val f = Fixture()
        f.connect = { throw IOException("live_session_expired") }
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            advanceTimeBy(10_000); runCurrent()
            assertEquals(1, f.connections)
            assertEquals(1, f.starts)
            assertEquals(1, f.ends)
            assertNotNull(f.vm.state.value.result)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun reopeningTheVoiceTabRefreshesAStaleError() = runTest(dispatcher) {
        val f = Fixture()
        f.startFails = true
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startSession("hsk1", "uz"); runCurrent()
            assertEquals(ApiError.Unknown, f.vm.state.value.error)
            assertEquals(1, f.statusCalls)
            f.vm.ensureStatusLoaded(); runCurrent()
            assertEquals(2, f.statusCalls)
            assertNull(f.vm.state.value.error)
            assertEquals(3, f.vm.state.value.remainingLimit)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun aTypedFirstMessageStartsATurnSessionAndShowsTheTextOnce() = runTest(dispatcher) {
        val f = Fixture()
        f.startMode = "turn"
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startWithText("hsk1", "uz", "  你好  "); runCurrent()
            // Text never asks for Live, even when Live is available.
            assertEquals(listOf<String?>(null), f.startModes)
            assertEquals(listOf("你好"), f.typed)
            val state = f.vm.state.value
            assertEquals(listOf("你好"), state.lines.filter { it.speaker == VoiceSpeaker.USER }.map { it.text })
            assertEquals("好的", state.lines.last().hanzi)
            assertFalse(state.isSending)
            assertEquals(1, state.turnCount)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun theMicrophoneStartsLiveWhenItIsAllowed() = runTest(dispatcher) {
        val f = Fixture()
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startFromMicrophone("hsk1", "uz", liveAllowed = true); runCurrent()
            assertEquals(listOf<String?>("live"), f.startModes)
            assertTrue(f.vm.state.value.isLiveConnected)
            assertEquals(1, f.audio.starts)
        } finally { f.dispose(); runCurrent() }
    }

    @Test fun changingTheTopicQuietlyClosesTheConversationAndKeepsTheNewPartner() = runTest(dispatcher) {
        val f = Fixture()
        f.startMode = "turn"
        try {
            f.vm.ensureStatusLoaded(); runCurrent()
            f.vm.startWithText("hsk1", "uz", "你好"); runCurrent()
            f.vm.changeTopic("seller"); runCurrent()
            val state = f.vm.state.value
            assertEquals(1, f.ends)
            assertNull(state.sessionId)
            assertNull(state.result)
            assertTrue(state.lines.isEmpty())
            assertEquals("seller", state.selectedRole)
        } finally { f.dispose(); runCurrent() }
    }
}
