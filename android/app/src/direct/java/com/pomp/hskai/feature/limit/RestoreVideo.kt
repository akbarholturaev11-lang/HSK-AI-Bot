package com.pomp.hskai.feature.limit

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.SystemClock
import android.view.ViewGroup
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.VolumeOff
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.FullScreenDialogInsets
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.network.MediaUrl
import com.pomp.hskai.core.network.apiCall
import com.pomp.hskai.data.api.ProOfferVideoDto
import kotlinx.coroutines.delay
import kotlinx.serialization.Serializable
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

/** One step at a time: the video that starts, or the viewing that ended. */
@Serializable
data class RestoreStep(val video: String? = null, val view_id: Int? = null)

@Serializable
data class RestoreReply(val ok: Boolean = false, val view_id: Int = 0)

/** Compiled only into Direct: `{"video"}` starts the server's clock, `{"view_id"}` asks for the lesson. */
interface LimitRestoreApi {
    @POST("api/v3/android/limits/restore")
    suspend fun restoreLesson(@Header("Authorization") auth: String, @Body body: RestoreStep): Response<RestoreReply>
}

class LimitRestoreRepository(
    private val api: LimitRestoreApi,
    private val token: suspend () -> ApiResult<String>,
    private val expired: suspend () -> Unit = {},
    private val pause: Long = 2_500,
) {
    /** The viewing the server opened, or null when it refused. */
    suspend fun begin(video: String): Int? = ask(RestoreStep(video = video))?.view_id?.takeIf { it > 0 }

    /** True once the lesson is back. The server refuses a viewing shorter than the video. */
    suspend fun finish(viewId: Int): Boolean = ask(RestoreStep(view_id = viewId)) != null

    /** No network, or a clock a moment behind, is asked again; every other refusal is final. */
    private suspend fun ask(body: RestoreStep): RestoreReply? {
        while (true) {
            val result = when (val auth = token()) {
                is ApiResult.Failure -> auth
                is ApiResult.Success -> apiCall { api.restoreLesson("Bearer ${auth.value}", body) }
            }
            if (result is ApiResult.Success) return result.value.takeIf { it.ok }
            val error = (result as ApiResult.Failure).error
            if (error is ApiError.SessionExpired) expired()
            val again = error is ApiError.Offline || error is ApiError.Timeout ||
                (error as? ApiError.Server)?.code == "restore_too_early"
            if (!again) return null
            delay(pause)
        }
    }
}

private val SHOP_FILE = Regex("https://[A-Za-z0-9.-]+/[^\\s?#]+")

internal data class Film(val id: String, val url: String, val seconds: Int, val link: String?, val linkText: String?)

/**
 * Null for anything this app may not play. An ad's file lies on our own host; a product's file lies
 * on the Shop's, and the server names it only from the catalogue the Shop signed.
 */
internal fun ProOfferVideoDto.film(origin: String = BuildConfig.API_ORIGIN): Film? {
    val url = (if (id.startsWith("ad:")) MediaUrl.resolve(mediaUrl, origin) else mediaUrl.takeIf(SHOP_FILE::matches))
        ?: return null
    if (id.isBlank() || durationSeconds <= 0) return null
    return Film(id, url, durationSeconds, linkUrl?.takeIf { it.startsWith("https://") }, buttonText?.takeIf(String::isNotBlank))
}

/** The advertiser's video over the whole window. Only the seconds that really play are counted. */
@androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
@Composable
internal fun RestoreVideo(
    film: Film,
    repository: LimitRestoreRepository,
    onLeave: () -> Unit,
    onBroken: () -> Unit,
    onRestored: () -> Unit,
) {
    val context = LocalContext.current
    val broken by rememberUpdatedState(onBroken)
    var playing by remember { mutableStateOf(false) }
    var played by remember { mutableLongStateOf(0L) }
    var view by remember { mutableStateOf<Int?>(null) }
    var restored by remember { mutableStateOf(false) }
    var still by remember { mutableStateOf(false) }
    // Seen to its end once, it is watched: a break in a second round takes nothing away.
    var whole by remember { mutableStateOf(false) }
    var stopped by remember { mutableStateOf(false) }
    val running = playing || stopped
    var muted by remember { mutableStateOf(false) }
    val watched = played >= film.seconds * 1000L
    val player = remember {
        ExoPlayer.Builder(context).build().apply {
            setAudioAttributes(AudioAttributes.Builder().setUsage(C.USAGE_MEDIA)
                .setContentType(C.AUDIO_CONTENT_TYPE_MOVIE).build(), true)
            repeatMode = Player.REPEAT_MODE_ONE
            addListener(object : Player.Listener {
                override fun onIsPlayingChanged(isPlaying: Boolean) { playing = isPlaying }
                override fun onMediaItemTransition(mediaItem: MediaItem?, reason: Int) {
                    if (reason == Player.MEDIA_ITEM_TRANSITION_REASON_REPEAT) whole = true
                }
                override fun onPlayerError(error: PlaybackException) {
                    if (whole) stopped = true else if (!restored) broken()
                }
            })
            setMediaItem(MediaItem.fromUri(film.url))
            playWhenReady = true
            prepare()
        }
    }
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, event -> if (event == Lifecycle.Event.ON_PAUSE) player.pause() }
        lifecycle.addObserver(observer)
        onDispose { lifecycle.removeObserver(observer); player.release() }
    }
    LaunchedEffect(running, watched) {
        var last = SystemClock.elapsedRealtime()
        while (running && !watched) {
            delay(200)
            val now = SystemClock.elapsedRealtime()
            played += (now - last).coerceAtMost(500)
            last = now
        }
    }
    // A video that stands still for a while must not hold the learner: the cross comes without the lesson.
    LaunchedEffect(running, watched) {
        still = false
        if (!running || watched) { delay(5_000); still = true }
    }
    LaunchedEffect(Unit) { view = repository.begin(film.id).also { if (it == null) broken() } }
    LaunchedEffect(view, watched) {
        val id = view
        if (id != null && watched && !restored) if (repository.finish(id)) {
            restored = true
            player.repeatMode = Player.REPEAT_MODE_OFF // it stops on its last picture
        } else broken()
    }
    val leave = { if (restored) onRestored() else onLeave() }
    val configuration = LocalConfiguration.current
    val density = LocalDensity.current
    Dialog(onDismissRequest = leave, properties = DialogProperties(usePlatformDefaultWidth = false,
        decorFitsSystemWindows = false, dismissOnClickOutside = false)) {
        CompositionLocalProvider(LocalContext provides context, LocalConfiguration provides configuration,
            LocalDensity provides density) {
            FullScreenDialogInsets()
            RestoreVideoScreen(
                part = (played / (film.seconds * 1000f)).coerceIn(0f, 1f), seconds = film.seconds,
                playing = running || restored, closable = restored || still, muted = muted,
                linkText = if (film.link == null) null else film.linkText ?: stringResource(R.string.hsk_course_pro_offer_watch_link),
                onSound = { muted = !muted; player.volume = if (muted) 0f else 1f },
                onToggle = { if (player.isPlaying) player.pause() else player.play() },
                onLink = {
                    player.pause()
                    try {
                        context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(film.link)))
                    } catch (_: ActivityNotFoundException) { }
                },
                onClose = leave,
            ) {
                AndroidView(modifier = Modifier.fillMaxSize(), factory = { viewContext ->
                    PlayerView(viewContext).apply {
                        useController = false
                        layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                            ViewGroup.LayoutParams.MATCH_PARENT)
                        setPlayer(player)
                    }
                })
            }
        }
    }
}

/** On the picture: a ring that fills with the video and then becomes the cross, the sound, the product. */
@Composable
internal fun RestoreVideoScreen(
    part: Float,
    seconds: Int,
    playing: Boolean,
    closable: Boolean,
    muted: Boolean,
    linkText: String?,
    onToggle: () -> Unit,
    onSound: () -> Unit,
    onLink: () -> Unit,
    onClose: () -> Unit,
    picture: @Composable BoxScope.() -> Unit,
) {
    val round = Modifier.size(48.dp).background(Color.Black.copy(alpha = .45f), CircleShape)
    Box(Modifier.fillMaxSize().background(Color.Black).testTag("restore-video")) {
        picture()
        Box(Modifier.fillMaxSize().clickable(remember { MutableInteractionSource() }, null, onClick = onToggle),
            contentAlignment = Alignment.Center) {
            if (!playing) Icon(Icons.Default.PlayArrow, stringResource(R.string.hsk_course_pro_offer_watch_play),
                tint = Color.White, modifier = Modifier.size(76.dp).background(Color.Black.copy(alpha = .6f), CircleShape)
                    .padding(14.dp).testTag("restore-play"))
        }
        Row(Modifier.align(Alignment.TopCenter).safeDrawingPadding().padding(horizontal = 14.dp, vertical = 8.dp).fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween) {
            val left = kotlin.math.ceil(seconds * (1f - part)).toInt()
            val label = if (closable) stringResource(R.string.hsk_course_pro_offer_watch_close)
                else stringResource(R.string.hsk_course_pro_offer_watch_left).replace("{n}", left.toString())
            IconButton(onClick = onClose, enabled = closable, modifier = round.semantics { contentDescription = label }
                .testTag("restore-ring")) {
                Canvas(Modifier.size(40.dp)) {
                    val line = 3.4.dp.toPx()
                    val box = Size(size.width - line, size.height - line)
                    drawArc(Color.White.copy(alpha = .35f), 0f, 360f, false, Offset(line / 2, line / 2), box, style = Stroke(line))
                    drawArc(Color.White, -90f, 360f * part, false, Offset(line / 2, line / 2), box,
                        style = Stroke(line, cap = StrokeCap.Round))
                }
                if (closable) Icon(Icons.Default.Close, null, tint = Color.White, modifier = Modifier.size(22.dp))
            }
            IconButton(onClick = onSound, modifier = round.testTag("restore-sound")) {
                Icon(if (muted) Icons.AutoMirrored.Filled.VolumeOff else Icons.AutoMirrored.Filled.VolumeUp,
                    stringResource(if (muted) R.string.hsk_course_beginner_intro_voice_off
                        else R.string.hsk_course_beginner_intro_voice_on), tint = Color.White)
            }
        }
        if (linkText != null) Button(onClick = onLink, shape = RoundedCornerShape(16.dp),
            modifier = Modifier.align(Alignment.BottomCenter).safeDrawingPadding().padding(16.dp).widthIn(max = 480.dp)
                .fillMaxWidth().heightIn(min = 50.dp).testTag("restore-link"),
            colors = ButtonDefaults.buttonColors(containerColor = Color.White, contentColor = Color(0xFF1D1A16))) {
            Text(linkText, fontSize = 16.sp, fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center)
        }
    }
}
