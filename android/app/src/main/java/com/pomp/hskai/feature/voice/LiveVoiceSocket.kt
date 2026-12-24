package com.pomp.hskai.feature.voice

import android.util.Base64
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.core.diagnostics.DiagFailure
import com.pomp.hskai.core.diagnostics.DiagFeature
import com.pomp.hskai.core.diagnostics.DiagnosticReporter
import com.pomp.hskai.core.diagnostics.Diagnostics
import com.pomp.hskai.core.diagnostics.REPORTED_LIVE_REASONS
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.VoiceSuggestionDto
import java.io.IOException
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeout
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString
import org.json.JSONObject

data class LiveVoiceTurn(
    val transcription: String,
    val chineseReply: String,
    val pinyin: String,
    val translation: String,
    val correction: String?,
    val suggestions: List<VoiceSuggestionDto>,
    val remainingLimit: Int,
    val turnCount: Int,
    val maxDialogs: Int,
    val shouldEnd: Boolean,
    /** Which exchange of this connection the check belongs to. */
    val number: Int,
)

sealed interface LiveVoiceEvent {
    data class Audio(val pcm: ByteArray) : LiveVoiceEvent
    /** The learner's words so far, as they are heard. */
    data class UserText(val number: Int, val text: String) : LiveVoiceEvent
    /** The partner's words so far; [isFinal] means the reply has ended. */
    data class AiText(val number: Int, val text: String, val isFinal: Boolean) : LiveVoiceEvent
    /** Pinyin, translation and correction, some time after the words. */
    data class TurnComplete(val turn: LiveVoiceTurn) : LiveVoiceEvent
    data object Interrupted : LiveVoiceEvent
    data class Terminal(val reason: String) : LiveVoiceEvent
    data class Failed(val reason: String) : LiveVoiceEvent
}

interface LiveVoiceConnection {
    val events: kotlinx.coroutines.flow.SharedFlow<LiveVoiceEvent>
    val maxSeconds: Int
    fun sendAudio(pcm: ByteArray)
    fun sendText(text: String)
    fun setMuted(muted: Boolean)
    fun close()
}

interface LiveVoiceGateway {
    suspend fun connect(sessionId: String): LiveVoiceConnection
}

/** Native Android client for the authenticated backend WebSocket relay. */
class AndroidLiveVoiceGateway(
    private val client: OkHttpClient,
    private val accessToken: suspend () -> ApiResult<String>,
    private val onSessionExpired: suspend () -> Unit,
) : LiveVoiceGateway {
    override suspend fun connect(sessionId: String): LiveVoiceConnection {
        val token = when (val result = accessToken()) {
            is ApiResult.Success -> result.value
            is ApiResult.Failure -> {
                if (result.error is ApiError.SessionExpired) onSessionExpired()
                throw IOException("Android session is unavailable")
            }
        }
        val base = requireNotNull(BuildConfig.API_ORIGIN.toHttpUrlOrNull()) {
            "Invalid API origin"
        }
        require(base.scheme == "https") { "Live Voice requires HTTPS" }
        val httpUrl = base.newBuilder()
            .addPathSegments("api/v3/android/voice/live")
            .addQueryParameter("session_id", sessionId)
            .build()
        val url = httpUrl.toString().replaceFirst("https://", "wss://")
        val ready = CompletableDeferred<Unit>()
        val connection = AndroidLiveVoiceConnection(ready, Diagnostics.scope(token))
        val request = Request.Builder()
            .url(url)
            .header("Authorization", "Bearer $token")
            .build()
        connection.attach(client.newWebSocket(request, connection.listener()))
        return try {
            withTimeout(15_000) { ready.await() }
            connection
        } catch (error: Exception) {
            connection.close()
            throw error
        }
    }
}

internal class AndroidLiveVoiceConnection(
    private val ready: CompletableDeferred<Unit>,
    private val diagnosticScope: DiagnosticReporter.Scope? = Diagnostics.scope(),
) : LiveVoiceConnection {
    private val mutableEvents = MutableSharedFlow<LiveVoiceEvent>(replay = 1, extraBufferCapacity = 256)
    private val eventScope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val closed = AtomicBoolean(false)
    private val failed = AtomicBoolean(false)
    private val terminal = AtomicBoolean(false)
    override val events = mutableEvents.asSharedFlow()
    @Volatile private var socket: WebSocket? = null
    @Volatile private var muted = false
    @Volatile override var maxSeconds: Int = 180
        private set

    fun attach(value: WebSocket) {
        socket = value
    }

    fun listener() = object : WebSocketListener() {
        override fun onMessage(webSocket: WebSocket, text: String) {
            if (closed.get() || failed.get() || terminal.get()) return
            if (text.length > 256_000) {
                fail("live_message_too_large")
                webSocket.cancel()
                return
            }
            runCatching { JSONObject(text) }
                .onSuccess(::handleMessage)
                .onFailure {
                    fail("live_message_invalid")
                    webSocket.cancel()
                }
        }

        override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
            val reason = if (!ready.isCompleted) "live_connect_failed" else "live_connection_lost"
            if (!ready.isCompleted) ready.completeExceptionally(IOException(reason, t))
            fail(reason)
        }

        override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
            if (!ready.isCompleted) {
                ready.completeExceptionally(IOException("Live Voice closed"))
            } else {
                fail("live_connection_lost")
            }
        }
    }

    override fun sendAudio(pcm: ByteArray) {
        if (closed.get() || failed.get() || terminal.get() || muted || pcm.isEmpty()) return
        val current = socket ?: return
        if (current.queueSize() > MAX_QUEUED_AUDIO_BYTES) {
            fail("live_network_backpressure")
            current.cancel()
            return
        }
        if (!current.send(ByteString.of(*pcm))) fail("live_send_failed")
    }

    override fun sendText(text: String) {
        if (closed.get() || failed.get() || terminal.get()) return
        val value = text.trim().take(200)
        if (value.isEmpty()) return
        val payload = JSONObject().put("type", "text").put("text", value).toString()
        if (socket?.send(payload) != true) fail("live_send_failed")
    }

    override fun setMuted(muted: Boolean) {
        this.muted = muted
    }

    override fun close() {
        if (!closed.compareAndSet(false, true)) return
        if (!ready.isCompleted) ready.completeExceptionally(IOException("live_client_closed"))
        socket?.send(JSONObject().put("type", "stop").toString())
        socket?.close(1000, "client stop")
        socket = null
        eventScope.cancel()
    }

    private fun handleMessage(message: JSONObject) {
        when (val type = message.optString("type")) {
            "ready" -> {
                maxSeconds = message.optInt("max_seconds", 180).coerceIn(1, 180)
                ready.complete(Unit)
            }
            "audio" -> {
                val encoded = message.optString("data")
                val pcm = runCatching { Base64.decode(encoded, Base64.DEFAULT) }.getOrDefault(byteArrayOf())
                if (pcm.isNotEmpty() && !mutableEvents.tryEmit(LiveVoiceEvent.Audio(pcm))) {
                    fail("live_audio_backpressure")
                    socket?.cancel()
                }
            }
            "interrupted" -> emitControl(LiveVoiceEvent.Interrupted)
            "user_text" -> emitControl(
                LiveVoiceEvent.UserText(message.optInt("turn"), message.optString("text")),
            )
            "ai_text" -> emitControl(
                LiveVoiceEvent.AiText(
                    message.optInt("turn"), message.optString("text"), message.optBoolean("final"),
                ),
            )
            "turn_complete" -> emitControl(LiveVoiceEvent.TurnComplete(message.toTurn()))
            "budget_limit", "time_limit", "session_limit" -> {
                terminal.set(true)
                emitControl(LiveVoiceEvent.Terminal(type))
            }
            "error" -> {
                val code = message.optString("code").ifBlank { "live_voice_unavailable" }
                if (!ready.isCompleted) ready.completeExceptionally(IOException(code))
                fail(code, reportDiagnostic = false)
            }
            "pong" -> Unit
        }
    }

    private fun JSONObject.toTurn(): LiveVoiceTurn {
        val rawSuggestions = optJSONArray("suggestions")
        val suggestions = buildList {
            if (rawSuggestions != null) {
                for (index in 0 until rawSuggestions.length()) {
                    val item = rawSuggestions.optJSONObject(index) ?: continue
                    add(
                        VoiceSuggestionDto(
                            hanzi = item.optString("zh"),
                            pinyin = item.optString("pinyin"),
                            translation = item.optString("translation"),
                        ),
                    )
                }
            }
        }
        return LiveVoiceTurn(
            transcription = optString("transcription"),
            chineseReply = optString("chinese_reply"),
            pinyin = optString("pinyin"),
            translation = optString("translation"),
            correction = optString("correction").takeIf { it.isNotBlank() && it != "null" },
            suggestions = suggestions,
            remainingLimit = optInt("remaining_limit"),
            turnCount = optInt("turn_count"),
            maxDialogs = optInt("max_dialogs", 0),
            shouldEnd = optBoolean("session_should_end"),
            number = optInt("turn"),
        )
    }

    private fun fail(reason: String, reportDiagnostic: Boolean = true) {
        if (closed.get() || terminal.get() || !failed.compareAndSet(false, true)) return
        // Client-side reasons only; the reason becomes a fixed site code.
        if (reportDiagnostic) REPORTED_LIVE_REASONS[reason]?.let {
            Diagnostics.report(diagnosticScope, DiagFeature.VOICE_PRACTICE, DiagFailure.LIVE_SESSION_FAILED, it)
        }
        emitControl(LiveVoiceEvent.Failed(reason))
    }

    private fun emitControl(event: LiveVoiceEvent) {
        if (!mutableEvents.tryEmit(event)) {
            // A full PCM buffer must never swallow a limit/disconnect signal.
            eventScope.launch(start = CoroutineStart.UNDISPATCHED) { mutableEvents.emit(event) }
        }
    }

    private companion object {
        const val MAX_QUEUED_AUDIO_BYTES = 64_000L
    }
}
