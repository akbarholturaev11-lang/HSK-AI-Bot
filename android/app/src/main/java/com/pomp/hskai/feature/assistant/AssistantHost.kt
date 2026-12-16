package com.pomp.hskai.feature.assistant

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.BitmapFactory
import android.media.MediaPlayer
import android.util.Base64
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.MenuBook
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalDestructiveButton
import com.pomp.hskai.core.design.components.HskModalPrimaryButton
import com.pomp.hskai.core.design.components.HskModalTone
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.feature.feedback.BugReportDialog
import com.pomp.hskai.R
import com.pomp.hskai.core.auth.AuthState
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskBrandLoader
import com.pomp.hskai.core.design.components.HskGlassSurface
import com.pomp.hskai.core.navigation.DeepLinkRouter
import com.pomp.hskai.core.navigation.MainBottomBarHeight
import java.io.ByteArrayOutputStream
import java.io.File
import kotlinx.coroutines.*

data class VisibleScreen(
    val context: ScreenContext,
    val bottomBar: Boolean,
    val priority: Int,
    /** Room the screen's own bottom dock needs, on top of any tab bar. */
    val bottomInset: Dp = 0.dp,
    /** A full-screen overlay that must not have the button floating over it. */
    val hidesAssistant: Boolean = false,
    /**
     * False keeps the floating button off the screen while the chat itself
     * stays reachable: the lesson opens it from its own «Xatoyim nimada?»
     * questions and must not carry the button over its cards and celebration.
     */
    val showsButton: Boolean = true,
)

/** Explicit registration avoids scraping UI, secrets or hidden answer keys. */
class ScreenRegistry {
    private val entries = mutableStateMapOf<Any, VisibleScreen>()
    private val order = mutableListOf<Any>()
    var current by mutableStateOf<VisibleScreen?>(null)
        private set

    fun put(owner: Any, value: VisibleScreen) {
        if (owner !in entries) order.add(owner)
        entries[owner] = value
        refreshCurrent()
    }

    fun remove(owner: Any) {
        entries.remove(owner)
        order.remove(owner)
        refreshCurrent()
    }

    private fun refreshCurrent() {
        current = order.mapIndexedNotNull { index, key ->
            entries[key]?.let { index to it }
        }.maxWithOrNull(compareBy<Pair<Int, VisibleScreen>> { it.second.priority }.thenBy { it.first })?.second
    }
}
class AssistantBinding(
    val registry: ScreenRegistry,
    val controller: AssistantController,
    val open: () -> Unit,
    /**
     * Opens the chat and asks a question for the learner, with the screen's
     * own ready answer shown before it. The screen's registered context goes
     * with the question, exactly as if it had been typed.
     */
    val ask: (question: String, readyAnswer: String) -> Unit,
)
val LocalAssistant = staticCompositionLocalOf<AssistantBinding?> { null }

@Composable
fun AssistantScreen(
    context: ScreenContext,
    bottomBar: Boolean = false,
    priority: Int = 0,
    bottomInset: Dp = 0.dp,
    showButton: Boolean = true,
) {
    val host = LocalAssistant.current ?: return
    val owner = remember { Any() }
    SideEffect {
        host.registry.put(
            owner,
            VisibleScreen(
                context = context.copy(details = context.details.take(8000), title = context.title.take(160)),
                bottomBar = bottomBar,
                priority = priority,
                bottomInset = bottomInset,
                showsButton = showButton,
            ),
        )
    }
    DisposableEffect(host, owner) { onDispose { host.registry.remove(owner) } }
}

/** Keeps the assistant button and chat off a full-screen overlay while it is shown. */
@Composable
fun AssistantHidden() {
    val host = LocalAssistant.current ?: return
    val owner = remember { Any() }
    SideEffect { host.registry.put(owner, VisibleScreen(ScreenContext(), bottomBar = false, priority = Int.MAX_VALUE, hidesAssistant = true)) }
    DisposableEffect(host, owner) { onDispose { host.registry.remove(owner) } }
}

@Composable
fun AssistantHost(app: HskAiApplication, onNavigate: (String) -> Unit, content: @Composable () -> Unit) {
    val registry = remember { ScreenRegistry() }
    val auth by app.authRepository.state.collectAsStateWithLifecycle()
    var open by rememberSaveable { mutableStateOf(false) }
    var destination by remember { mutableStateOf<String?>(null) }
    val binding = remember {
        AssistantBinding(
            registry = registry,
            controller = app.assistant,
            open = { open = true; app.assistant.open() },
            ask = { question, readyAnswer ->
                open = true
                app.assistant.open()
                app.assistant.ask(question, registry.current?.context ?: ScreenContext(), readyAnswer)
            },
        )
    }
    val scope = rememberCoroutineScope()
    val visible = registry.current
    val availableOnScreen = auth is AuthState.Authenticated && visible != null && !visible.hidesAssistant
    LaunchedEffect(auth) {
        if (auth is AuthState.Authenticated) app.assistant.attach(app.widgetStore.read().epoch.toString())
        else open = false
    }
    CompositionLocalProvider(LocalAssistant provides binding) {
        BoxWithConstraints(Modifier.fillMaxSize()) {
            // The button floats and the learner can park it, so no screen has to
            // reserve a shelf for it: inner screens keep their own bottom action alone.
            Box(Modifier.fillMaxSize()) { content() }
            if (availableOnScreen && !open && visible?.showsButton == true) DraggableAssistantButton(
                onClick = binding.open,
                areaWidth = maxWidth,
                areaHeight = maxHeight,
                bottomBar = visible?.bottomBar == true,
                bottomInset = visible?.bottomInset ?: 0.dp,
            )
        }
        if (open && availableOnScreen) AssistantChat(app, visible!!.context, { open = false }) { action ->
            // Native allowlist is independent of model/server output. No external URLs.
            val uri = "${DeepLinkRouter.SCHEME}://${action.destination.replace(':', '/')}"
            if (DeepLinkRouter.resolve(uri) != null) {
                if (visible.context.attemptId.isNotBlank()) destination = uri
                else { open = false; onNavigate(uri) }
            }
        }
        destination?.let { uri ->
            HskCenteredModal(
                onDismissRequest = { destination = null },
                title = stringResource(R.string.assistant_leave_title),
                subtitle = stringResource(R.string.assistant_leave_body),
                icon = Icons.Filled.WarningAmber,
                tone = HskModalTone.WARNING,
                centeredHeader = true,
                footer = {
                    HskModalPrimaryButton(
                        text = stringResource(R.string.assistant_stay),
                        onClick = { destination = null },
                    )
                    HskModalDestructiveButton(
                        text = stringResource(R.string.assistant_continue),
                        onClick = {
                            scope.launch {
                                try {
                                    val current = registry.current?.context
                                    if (current?.screen in setOf("exam", "challenge")) app.assistant.repository.abandon(current!!.attemptId)
                                    destination = null; open = false; onNavigate(uri)
                                } catch (cancel: CancellationException) { throw cancel }
                                catch (_: Exception) { app.assistant.error("assistant_network"); destination = null }
                            }
                        },
                    )
                },
            )
        }
    }
}

@Composable
private fun AssistantButton(onClick: () -> Unit, modifier: Modifier = Modifier) {
    val label = stringResource(R.string.assistant_open)
    Surface(
        onClick = onClick,
        modifier = modifier.size(56.dp).semantics { contentDescription = label },
        shape = CircleShape,
        color = PompColors.Cinnabar.copy(alpha = 0.5f),
        border = BorderStroke(1.dp, Color.White.copy(alpha = 0.62f)),
        tonalElevation = 0.dp,
        shadowElevation = 8.dp,
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    Brush.verticalGradient(
                        0f to Color.White.copy(alpha = 0.34f),
                        0.38f to Color.White.copy(alpha = 0.08f),
                        1f to Color.Transparent,
                    ),
                ),
            contentAlignment = Alignment.Center,
        ) {
            Text("AI", style = MaterialTheme.typography.titleMedium, color = PompColors.Paper)
        }
    }
}

/** Remembered across launches so the learner only parks the button once. */
private object AssistantFabPosition {
    private const val PREFERENCES = "hsk-assistant-fab"
    private const val KEY_X = "x"
    private const val KEY_Y = "y"

    fun load(context: android.content.Context): Pair<Float, Float>? = runCatching {
        val prefs = context.getSharedPreferences(PREFERENCES, android.content.Context.MODE_PRIVATE)
        if (!prefs.contains(KEY_X) || !prefs.contains(KEY_Y)) return null
        prefs.getFloat(KEY_X, 1f) to prefs.getFloat(KEY_Y, .6f)
    }.getOrNull()

    fun save(context: android.content.Context, x: Float, y: Float) {
        runCatching {
            context.getSharedPreferences(PREFERENCES, android.content.Context.MODE_PRIVATE)
                .edit().putFloat(KEY_X, x).putFloat(KEY_Y, y).apply()
        }
    }
}

@Composable
private fun DraggableAssistantButton(onClick: () -> Unit, areaWidth: Dp, areaHeight: Dp, bottomBar: Boolean, bottomInset: Dp = 0.dp) {
    val context = LocalContext.current
    val density = LocalDensity.current
    val size = 56.dp
    val margin = 16.dp
    with(density) {
        val width = areaWidth.toPx()
        val height = areaHeight.toPx()
        if (width <= 0f || height <= 0f) return
        val button = size.toPx()
        val edge = margin.toPx()
        // Never let it rest on top of a bottom bar, a screen's own dock, the
        // gesture area or the status bar. The tab bar's height is taken from
        // the bar itself, so the two cannot drift apart.
        val floor = height - button - edge - (if (bottomBar) MainBottomBarHeight.toPx() else 0f) -
            bottomInset.toPx() - WindowInsets.navigationBars.getBottom(density).toFloat()
        val ceiling = edge + WindowInsets.statusBars.getTop(density).toFloat()
        val maxX = (width - button - edge).coerceAtLeast(edge)
        val maxY = floor.coerceAtLeast(ceiling)
        val start = remember(width, height, bottomBar, bottomInset) {
            val saved = AssistantFabPosition.load(context)
            if (saved == null) Offset(maxX, (height * .58f).coerceIn(ceiling, maxY))
            else Offset((saved.first * width).coerceIn(edge, maxX), (saved.second * height).coerceIn(ceiling, maxY))
        }
        var position by remember(start) { mutableStateOf(start) }
        var dragging by remember { mutableStateOf(false) }
        val glide = spring<Float>(dampingRatio = .72f, stiffness = 520f)
        val x by animateFloatAsState(position.x, if (dragging) snap() else glide, label = "assistant-fab-x")
        val y by animateFloatAsState(position.y, if (dragging) snap() else glide, label = "assistant-fab-y")
        AssistantButton(
            onClick = onClick,
            modifier = Modifier
                .offset { IntOffset(x.roundToInt(), y.roundToInt()) }
                .pointerInput(width, height, bottomBar, bottomInset) {
                    detectDragGestures(
                        onDragStart = { dragging = true },
                        onDrag = { change, drag ->
                            change.consume()
                            position = Offset(
                                (position.x + drag.x).coerceIn(edge, maxX),
                                (position.y + drag.y).coerceIn(ceiling, maxY),
                            )
                        },
                        onDragEnd = {
                            dragging = false
                            // Magnetic sides keep it off the middle of a lesson card.
                            val settled = Offset(if (position.x + button / 2f < width / 2f) edge else maxX, position.y)
                            position = settled
                            AssistantFabPosition.save(context, settled.x / width, settled.y / height)
                        },
                        onDragCancel = { dragging = false },
                    )
                },
        )
    }
}

/** Sheets are separate windows; give them their own entry, using the same chat/controller. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AssistantModalBottomSheet(
    onDismissRequest: () -> Unit,
    modifier: Modifier = Modifier,
    sheetState: SheetState = rememberModalBottomSheetState(),
    containerColor: Color = PompColors.PaperRaised.copy(
        alpha = if (PompColors.IsDark) 0.92f else 0.86f,
    ),
    showAssistant: Boolean = true,
    content: @Composable ColumnScope.() -> Unit,
) {
    if (!showAssistant) AssistantHidden()
    ModalBottomSheet(
        onDismissRequest = onDismissRequest,
        modifier = modifier,
        sheetState = sheetState,
        containerColor = containerColor,
        scrimColor = PompColors.Overlay.copy(alpha = if (PompColors.IsDark) 0.42f else 0.28f),
        tonalElevation = 0.dp,
        shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
        dragHandle = { AssistantDragHandle() },
    ) {
        content()
        if (showAssistant) {
            val binding = LocalAssistant.current
            val state = binding?.controller?.state?.collectAsStateWithLifecycle()?.value
            if (state?.enabled == true) Row(Modifier.fillMaxWidth().padding(16.dp), horizontalArrangement = Arrangement.End) {
                AssistantButton(onClick = binding.open)
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun AssistantChat(app: HskAiApplication, screen: ScreenContext, onClose: () -> Unit, onAction: (AssistantAction) -> Unit) {
    val state by app.assistant.state.collectAsStateWithLifecycle()
    var includeContext by rememberSaveable { mutableStateOf(true) }
    var inspect by remember { mutableStateOf(false) }
    var reportTurn by remember { mutableStateOf<AssistantTurn?>(null) }
    val conversationsDrawerState = rememberDrawerState(initialValue = DrawerValue.Closed)
    val historyOpen = conversationsDrawerState.isOpen
    val drawerWidth = minOf(LocalConfiguration.current.screenWidthDp.dp * .72f, 360.dp)
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var recording by remember { mutableStateOf(false) }
    var preparing by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current
    var player by remember { mutableStateOf<MediaPlayer?>(null) }
    var previewFile by remember { mutableStateOf<File?>(null) }
    fun stopPreview() { player?.release(); player = null; previewFile?.delete(); previewFile = null }
    fun startRecording() {
        if (app.voiceRecorder.isRecording) { app.assistant.error("assistant_mic_busy"); return }
        try { app.voiceRecorder.start(); recording = true }
        catch (_: Exception) { app.assistant.error("assistant_microphone") }
    }
    fun finishRecording() {
        if (!recording || preparing) return
        preparing = true
        scope.launch {
            try { app.assistant.media(app.voiceRecorder.stop().dataUrl, "voice") }
            catch (cancel: CancellationException) { throw cancel }
            catch (_: Exception) { app.assistant.error("assistant_no_speech") }
            finally { recording = false; preparing = false }
        }
    }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { allowed ->
        if (allowed) startRecording() else app.assistant.error("assistant_microphone")
    }
    val photo = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) scope.launch {
            preparing = true
            try {
                val data = withContext(Dispatchers.IO) {
                    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                    context.contentResolver.openInputStream(uri)?.use {
                        BitmapFactory.decodeStream(it, null, bounds)
                    }
                    require(bounds.outWidth > 0 && bounds.outHeight > 0)
                    require(bounds.outWidth.toLong() * bounds.outHeight.toLong() <= 24_000_000L)
                    var sample = 1
                    while (maxOf(bounds.outWidth / sample, bounds.outHeight / sample) > PHOTO_LONG_EDGE) sample *= 2
                    val bitmap = context.contentResolver.openInputStream(uri)?.use {
                        BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = sample })
                    } ?: error("image_decode_failed")
                    var scaled = fitWithin(bitmap, PHOTO_LONG_EDGE)
                    if (scaled !== bitmap) bitmap.recycle()
                    // Shrink until the encoded photo clears the request budget on slow
                    // links. The server re-encodes to 2048px at quality 88 anyway, so
                    // anything heavier is bytes the phone spends and the server throws
                    // away — and on an uplink those bytes are the wait.
                    var quality = 82
                    var bytes = encode(scaled, quality)
                    while (bytes.size > MAX_PHOTO_BYTES && quality > 45) {
                        quality -= 12
                        bytes = encode(scaled, quality)
                    }
                    // A dense photo — a page of text, most often — can still be over
                    // budget at the lowest quality worth reading. Give up resolution
                    // rather than the send: a narrower photo the assistant can read
                    // beats "bad photo" on a photo that was fine.
                    if (bytes.size > MAX_PHOTO_BYTES) {
                        val narrower = fitWithin(scaled, PHOTO_FALLBACK_LONG_EDGE)
                        if (narrower !== scaled) { scaled.recycle(); scaled = narrower }
                        bytes = encode(scaled, quality)
                    }
                    scaled.recycle()
                    require(bytes.size <= MAX_PHOTO_BYTES)
                    "data:image/jpeg;base64," + Base64.encodeToString(bytes, Base64.NO_WRAP)
                }
                app.assistant.media(data, "image")
            } catch (cancel: CancellationException) { throw cancel }
            catch (_: Exception) { app.assistant.error("assistant_media_invalid") }
            finally { preparing = false }
        }
    }
    val latestRecording by rememberUpdatedState(recording)
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_STOP) {
                if (latestRecording) { app.voiceRecorder.cancel(); recording = false }
                stopPreview()
            }
        }
        lifecycle.lifecycle.addObserver(observer)
        onDispose {
            lifecycle.lifecycle.removeObserver(observer)
            if (latestRecording) app.voiceRecorder.cancel()
            stopPreview()
        }
    }
    LaunchedEffect(recording) { if (recording) { delay(60_000); finishRecording() } }
    val list = rememberLazyListState()
    LaunchedEffect(state.turns.lastOrNull(), state.busy, historyOpen) {
        if (!historyOpen && state.turns.isNotEmpty()) list.animateScrollToItem(maxOf(0, list.layoutInfo.totalItemsCount - 1))
    }
    val canSend = state.statusReady && state.enabled && !state.busy && !state.loading && !recording && !preparing && (state.draft.isNotBlank() || state.media.isNotBlank())
    ModalBottomSheet(
        onDismissRequest = onClose,
        sheetState = sheetState,
        containerColor = PompColors.PaperRaised,
        scrimColor = PompColors.Overlay.copy(alpha = if (PompColors.IsDark) 0.42f else 0.28f),
        tonalElevation = 0.dp,
        shape = RoundedCornerShape(0.dp),
        dragHandle = null,
    ) {
        Column(
            Modifier.fillMaxWidth()
                .fillMaxHeight(1f)
                .statusBarsPadding()
                .navigationBarsPadding()
                .imePadding(),
        ) {
            Box(Modifier.fillMaxWidth().weight(1f)) {
                ModalNavigationDrawer(
                    modifier = Modifier.fillMaxSize(),
                    drawerState = conversationsDrawerState,
                    scrimColor = PompColors.Overlay.copy(alpha = 0.22f),
                    drawerContent = {
                        ModalDrawerSheet(
                            modifier = Modifier.width(drawerWidth),
                            drawerShape = RoundedCornerShape(topEnd = 22.dp, bottomEnd = 22.dp),
                            drawerContainerColor = PompColors.Paper,
                            drawerContentColor = PompColors.Ink,
                            windowInsets = WindowInsets(0.dp),
                        ) {
                            AssistantConversations(
                                items = state.conversations,
                                currentId = state.conversationId,
                                enabled = !state.busy && !state.loading,
                                onSelect = { id ->
                                    app.assistant.selectConversation(id)
                                    scope.launch { conversationsDrawerState.close() }
                                },
                            )
                        }
                    },
                ) {
                    Column(Modifier.fillMaxSize()) {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                            IconButton(onClick = {
                                scope.launch {
                                    if (conversationsDrawerState.isOpen) conversationsDrawerState.close()
                                    else {
                                        inspect = false
                                        app.assistant.conversations()
                                        conversationsDrawerState.open()
                                    }
                                }
                            }) {
                                Icon(Icons.Default.ChatBubbleOutline, stringResource(R.string.assistant_history),
                                    tint = if (historyOpen) PompColors.Cinnabar else PompColors.InkSecondary)
                            }
                            Spacer(Modifier.weight(1f))
                            IconButton(onClick = onClose) {
                                Icon(Icons.Default.Close, stringResource(R.string.assistant_close), tint = PompColors.InkSecondary)
                            }
                        }
                        when {
                            state.statusLoading && !state.statusReady -> Row(
                                Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                CircularProgressIndicator(Modifier.size(16.dp), color = PompColors.Cinnabar, strokeWidth = 2.dp)
                                Text(stringResource(R.string.assistant_status_loading), style = MaterialTheme.typography.bodySmall, color = PompColors.InkSecondary)
                            }
                            state.statusError.isNotBlank() -> Surface(
                                color = PompColors.CinnabarSoft, shape = RoundedCornerShape(14.dp),
                                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                            ) {
                                Row(Modifier.padding(start = 12.dp, end = 4.dp, top = 4.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                        Text(assistantError(state.statusError), style = MaterialTheme.typography.bodySmall, color = PompColors.CinnabarDark)
                                        if (state.statusLimitText.isNotBlank()) Text(
                                            state.statusLimitText, style = MaterialTheme.typography.labelSmall, color = PompColors.CinnabarDark,
                                        )
                                        if (state.statusResetAt.isNotBlank()) Text(
                                            stringResource(R.string.assistant_reset_at, state.statusResetAt),
                                            style = MaterialTheme.typography.labelSmall, color = PompColors.InkSecondary,
                                        )
                                    }
                                    TextButton(onClick = { app.assistant.refreshStatus(force = true) }, enabled = !state.statusLoading) {
                                        Text(stringResource(R.string.assistant_retry_status), color = PompColors.Cinnabar)
                                    }
                                }
                            }
                            state.statusReady && !state.enabled -> Surface(
                                color = PompColors.CinnabarSoft, shape = RoundedCornerShape(14.dp),
                                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                            ) {
                                Text(stringResource(R.string.assistant_disabled), Modifier.padding(12.dp),
                                    style = MaterialTheme.typography.bodySmall, color = PompColors.CinnabarDark)
                            }
                        }
                        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                            AssistantChip(
                                text = if (includeContext) screen.title.ifBlank { stringResource(R.string.assistant_general) } else stringResource(R.string.assistant_general),
                                onClick = { includeContext = !includeContext },
                                selected = includeContext,
                                maxLines = 1,
                                modifier = Modifier.weight(1f, fill = false).semantics { contentDescription = context.getString(R.string.assistant_context) },
                                icon = {
                                    Icon(if (includeContext) Icons.Default.Check else Icons.Default.RemoveCircleOutline, null,
                                        Modifier.size(15.dp), tint = if (includeContext) PompColors.Cinnabar else PompColors.InkSecondary)
                                },
                            )
                            if (screen.details.isNotBlank()) IconButton(onClick = { inspect = !inspect }, modifier = Modifier.size(36.dp)) {
                                Icon(Icons.Default.Info, null, Modifier.size(17.dp),
                                    tint = if (inspect) PompColors.Cinnabar else PompColors.InkDisabled)
                            }
                        }
                        if (inspect) HskGlassSurface(
                            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                            shape = RoundedCornerShape(14.dp),
                            shadowElevation = 4.dp,
                        ) {
                            Text(screen.details.ifBlank { screen.title },
                                Modifier.heightIn(max = 132.dp).verticalScroll(rememberScrollState()).padding(12.dp),
                                style = MaterialTheme.typography.bodySmall, color = PompColors.InkSecondary)
                        }
                        if (state.loading) LinearProgressIndicator(Modifier.fillMaxWidth().padding(top = 4.dp), color = PompColors.Cinnabar, trackColor = PompColors.Divider)
                        Box(Modifier.weight(1f).fillMaxWidth()) {
                            LazyColumn(
                                Modifier.fillMaxSize(), state = list,
                                verticalArrangement = Arrangement.spacedBy(14.dp),
                                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 10.dp, bottom = 14.dp),
                            ) {
                                if (state.nextCursor.isNotBlank()) item {
                                    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                                        AssistantChip(stringResource(R.string.assistant_older), onClick = app.assistant::older)
                                    }
                                }
                                if (state.turns.isEmpty() && !state.loading && state.seed == null) item {
                                    Column(
                                        Modifier.fillMaxWidth().padding(top = 22.dp),
                                        horizontalAlignment = Alignment.CenterHorizontally,
                                        verticalArrangement = Arrangement.spacedBy(14.dp),
                                    ) {
                                        AssistantPanda(92.dp)
                                        Text(stringResource(R.string.assistant_intro), style = MaterialTheme.typography.titleMedium,
                                            color = PompColors.Ink, textAlign = TextAlign.Center)
                                    }
                                }
                                items(state.turns, key = { it.clientMessageId }) { turn ->
                                    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                        // The ready answer the question was asked about comes first.
                                        state.seed?.takeIf { it.beforeClientMessageId == turn.clientMessageId }?.let { seed ->
                                            AssistantSeedBubble(seed)
                                        }
                                        AssistantUserBubble(turn)
                                        when {
                                            turn.text.isNotBlank() -> Column {
                                                AssistantAnswerBubble(turn, onAction)
                                                AssistantAnswerActions(
                                                    turn = turn,
                                                    onReport = { reportTurn = turn },
                                                )
                                            }
                                            turn.status == "processing" -> AssistantAnswerFrame {
                                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                                    AssistantTypingDots()
                                                    Text(stringResource(when (turn.phase) {
                                                        "transcribing" -> R.string.assistant_transcribing
                                                        "analyzing" -> R.string.assistant_analyzing
                                                        else -> R.string.assistant_answering
                                                    }), style = MaterialTheme.typography.bodyMedium, color = PompColors.InkSecondary)
                                                }
                                            }
                                            turn.status == "failed" -> AssistantAnswerFrame {
                                                Text(assistantError(turn.error), style = MaterialTheme.typography.bodyMedium, color = PompColors.CinnabarDark)
                                            }
                                        }
                                    }
                                }
                                // Until the server confirms the question, the ready answer waits at the end.
                                state.seed?.takeIf { seed -> state.turns.none { it.clientMessageId == seed.beforeClientMessageId } }?.let { seed ->
                                    item(key = "assistant-seed") { AssistantSeedBubble(seed) }
                                }
                            }
                        }
                        if (state.error.isNotBlank()) Surface(
                            color = PompColors.CinnabarSoft, shape = RoundedCornerShape(14.dp),
                            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                        ) {
                            Row(Modifier.padding(start = 12.dp, end = 4.dp, top = 4.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                    Text(assistantError(state.error), style = MaterialTheme.typography.bodySmall, color = PompColors.CinnabarDark)
                                    if (state.errorLimitText.isNotBlank()) Text(
                                        state.errorLimitText, style = MaterialTheme.typography.labelSmall, color = PompColors.CinnabarDark,
                                    )
                                    if (state.errorResetAt.isNotBlank()) Text(
                                        stringResource(R.string.assistant_reset_at, state.errorResetAt),
                                        style = MaterialTheme.typography.labelSmall, color = PompColors.InkSecondary,
                                    )
                                }
                                // A queued question that never resolves must not lock the chat.
                                if (state.queued) TextButton(onClick = app.assistant::discard, enabled = !state.busy) {
                                    Text(stringResource(R.string.assistant_cancel), color = PompColors.InkSecondary)
                                }
                                TextButton(onClick = app.assistant::retry, enabled = !state.busy) {
                                    Text(stringResource(R.string.assistant_retry), color = PompColors.Cinnabar)
                                }
                            }
                        }
                        if (state.turns.isEmpty() && !state.loading && state.seed == null && state.draft.isBlank() && state.media.isBlank()) {
                            val suggestions = if (screen.screen in setOf("exam", "challenge")) listOf(R.string.assistant_how)
                                else listOf(R.string.assistant_simple, R.string.assistant_example, R.string.assistant_mistake)
                            Column(
                                Modifier.fillMaxWidth().padding(horizontal = 18.dp, vertical = 2.dp),
                                verticalArrangement = Arrangement.spacedBy(0.dp),
                            ) {
                                suggestions.forEach { label ->
                                    TextButton(
                                        onClick = { app.assistant.edit(context.getString(label)) },
                                        modifier = Modifier.fillMaxWidth(),
                                        contentPadding = PaddingValues(horizontal = 8.dp, vertical = 5.dp),
                                        colors = ButtonDefaults.textButtonColors(contentColor = PompColors.InkSecondary),
                                    ) {
                                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                            Box(Modifier.size(5.dp).clip(CircleShape).background(PompColors.Cinnabar.copy(alpha = .48f)))
                                            Spacer(Modifier.width(10.dp))
                                            Text(stringResource(label), style = MaterialTheme.typography.bodyMedium, color = PompColors.InkSecondary)
                                        }
                                    }
                                }
                            }
                        }
                        if (state.media.isNotBlank()) {
                            if (state.mediaKind == "image") {
                                val bitmap = remember(state.media) { runCatching {
                                    val bytes = Base64.decode(state.media.substringAfter(','), Base64.DEFAULT)
                                    BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                                }.getOrNull() }
                                Surface(
                                    modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                                    shape = RoundedCornerShape(18.dp),
                                    color = PompColors.Paper,
                                    border = BorderStroke(1.dp, PompColors.Divider),
                                ) {
                                    Row(
                                        Modifier.padding(8.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                                    ) {
                                        if (bitmap != null) Image(bitmap.asImageBitmap(), stringResource(R.string.assistant_photo_attached),
                                            Modifier.size(72.dp).clip(RoundedCornerShape(12.dp)), contentScale = ContentScale.Crop)
                                        else Box(
                                            Modifier.size(72.dp).clip(RoundedCornerShape(12.dp)).background(PompColors.PaperRaised),
                                            contentAlignment = Alignment.Center,
                                        ) { Icon(Icons.Default.Image, null, tint = PompColors.InkDisabled) }
                                        Text(stringResource(R.string.assistant_photo_attached), Modifier.weight(1f),
                                            style = MaterialTheme.typography.bodyMedium, color = PompColors.InkSecondary, maxLines = 2,
                                            overflow = TextOverflow.Ellipsis)
                                        IconButton(onClick = { stopPreview(); app.assistant.media("", "text") },
                                            enabled = !state.busy, modifier = Modifier.size(40.dp)) {
                                            Icon(Icons.Default.Close, stringResource(R.string.assistant_remove), Modifier.size(19.dp), tint = PompColors.InkSecondary)
                                        }
                                    }
                                }
                            } else Row(
                                Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                AssistantChip(stringResource(R.string.assistant_listen), onClick = {
                                    stopPreview()
                                    runCatching {
                                        val file = File.createTempFile("assistant-preview-", ".m4a", context.cacheDir)
                                        previewFile = file
                                        file.writeBytes(Base64.decode(state.media.substringAfter(','), Base64.DEFAULT))
                                        player = MediaPlayer().apply { setDataSource(file.path); prepare(); start(); setOnCompletionListener { stopPreview() } }
                                    }.onFailure { stopPreview(); app.assistant.error("assistant_no_speech") }
                                }, icon = { Icon(Icons.Default.PlayArrow, null, Modifier.size(16.dp), tint = PompColors.Cinnabar) })
                                Spacer(Modifier.weight(1f))
                                IconButton(onClick = { stopPreview(); app.assistant.media("", "text") }, enabled = !state.busy, modifier = Modifier.size(34.dp)) {
                                    Icon(Icons.Default.Close, stringResource(R.string.assistant_remove), Modifier.size(17.dp), tint = PompColors.InkSecondary)
                                }
                            }
                        }
                        if (recording) Row(
                            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            AssistantTypingDots()
                            Spacer(Modifier.width(10.dp))
                            Text(stringResource(R.string.assistant_recording), Modifier.weight(1f),
                                style = MaterialTheme.typography.bodySmall, color = PompColors.InkSecondary)
                            TextButton(onClick = { app.voiceRecorder.cancel(); recording = false }) {
                                Text(stringResource(R.string.assistant_cancel), color = PompColors.InkSecondary)
                            }
                            TextButton(onClick = ::finishRecording) { Text(stringResource(R.string.assistant_stop), color = PompColors.Cinnabar) }
                        }
                        Row(
                            Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 10.dp),
                            verticalAlignment = Alignment.Bottom,
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            HskGlassSurface(
                                modifier = Modifier.weight(1f),
                                shape = RoundedCornerShape(24.dp),
                                shadowElevation = 4.dp,
                            ) {
                                Row(Modifier.padding(horizontal = 4.dp), verticalAlignment = Alignment.Bottom) {
                                    IconButton(
                                        onClick = { photo.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) },
                                        enabled = !state.busy && !recording && !preparing, modifier = Modifier.size(44.dp),
                                    ) { Icon(Icons.Default.AddPhotoAlternate, stringResource(R.string.assistant_photo), Modifier.size(21.dp), tint = PompColors.InkSecondary) }
                                    Box(Modifier.weight(1f).padding(vertical = 12.dp), contentAlignment = Alignment.CenterStart) {
                                        if (state.draft.isEmpty()) Text(stringResource(R.string.assistant_hint),
                                            style = MaterialTheme.typography.bodyLarge, color = PompColors.InkDisabled,
                                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        BasicTextField(
                                            value = state.draft,
                                            onValueChange = app.assistant::edit,
                                            enabled = !state.busy && !recording,
                                            textStyle = MaterialTheme.typography.bodyLarge.copy(color = PompColors.Ink),
                                            cursorBrush = SolidColor(PompColors.Cinnabar),
                                            maxLines = 5,
                                            modifier = Modifier.fillMaxWidth(),
                                        )
                                    }
                                    IconButton(
                                        onClick = {
                                            if (ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) startRecording()
                                            else permission.launch(Manifest.permission.RECORD_AUDIO)
                                        },
                                        enabled = !state.busy && !recording && !preparing, modifier = Modifier.size(44.dp),
                                    ) { Icon(Icons.Default.Mic, stringResource(R.string.assistant_voice), Modifier.size(21.dp), tint = PompColors.InkSecondary) }
                                }
                            }
                            Surface(
                                onClick = { stopPreview(); app.assistant.send(if (includeContext) screen else ScreenContext()) },
                                enabled = canSend, shape = CircleShape,
                                color = if (canSend) PompColors.Cinnabar else PompColors.Divider,
                                modifier = Modifier.size(46.dp),
                            ) {
                                Box(contentAlignment = Alignment.Center) {
                                    if (state.busy || preparing) HskBrandLoader(compact = true)
                                    else Icon(Icons.AutoMirrored.Filled.Send, stringResource(R.string.assistant_send), Modifier.size(19.dp),
                                        tint = if (canSend) PompColors.Paper else PompColors.InkDisabled)
                                }
                            }
                        }
                    }
                }
                if (historyOpen) Surface(
                    onClick = {
                        if (!state.busy && !state.loading) {
                            app.assistant.selectConversation()
                            scope.launch { conversationsDrawerState.close() }
                        }
                    },
                    enabled = !state.busy && !state.loading,
                    shape = CircleShape,
                    color = if (!state.busy && !state.loading) PompColors.Cinnabar else PompColors.Divider,
                    contentColor = if (!state.busy && !state.loading) Color.White else PompColors.InkDisabled,
                    modifier = Modifier.align(Alignment.BottomEnd).padding(end = 12.dp, bottom = 14.dp).size(48.dp),
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(Icons.Default.Add, stringResource(R.string.assistant_new))
                    }
                }
            }
        }
    }
    reportTurn?.let { turn ->
        // Explicit user action: no automatic upload of model output or screen data.
        BugReportDialog(
            repository = app.featureRepository,
            screenshot = null,
            screen = "ai_assistant",
            initialDescription = context.getString(
                R.string.assistant_report_prefill,
                turn.clientMessageId.take(80),
                turn.text.take(350),
            ),
            onDismiss = { reportTurn = null },
        )
    }
}

/** The photo's longest side, matching what the server keeps. */
private const val PHOTO_LONG_EDGE = 2048

/** Where a photo too dense to fit at 2048 lands instead. */
private const val PHOTO_FALLBACK_LONG_EDGE = 1400

/** Re-encodes [bitmap] as JPEG at [quality]. */
private fun encode(bitmap: android.graphics.Bitmap, quality: Int): ByteArray =
    ByteArrayOutputStream()
        .also { bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, quality, it) }
        .toByteArray()

/**
 * [bitmap] scaled so its longest side is at most [edge], or [bitmap] itself
 * when it already fits. The caller owns both and recycles what it replaces.
 */
private fun fitWithin(bitmap: android.graphics.Bitmap, edge: Int): android.graphics.Bitmap {
    val longest = maxOf(bitmap.width, bitmap.height)
    if (longest <= edge) return bitmap
    val scale = edge.toFloat() / longest
    return android.graphics.Bitmap.createScaledBitmap(
        bitmap,
        (bitmap.width * scale).toInt().coerceAtLeast(1),
        (bitmap.height * scale).toInt().coerceAtLeast(1),
        true,
    )
}

/**
 * Keep the encoded photo comfortably inside the server request budget.
 *
 * The budget is the phone's uplink, not the server's limit, which is 5 MB:
 * a 3 MB photo is around 4 MB once base64 wraps it, and that took longer to
 * send than the request was willing to wait.
 */
private const val MAX_PHOTO_BYTES = 3 * 512 * 1024

@Composable
private fun AssistantDragHandle() {
    Box(Modifier.fillMaxWidth().padding(top = 12.dp, bottom = 6.dp), contentAlignment = Alignment.Center) {
        Box(Modifier.size(width = 38.dp, height = 4.dp).clip(CircleShape).background(PompColors.Divider))
    }
}

@Composable
private fun AssistantPanda(size: Dp) {
    val shape = if (size < 40.dp) CircleShape else RoundedCornerShape(20.dp)
    Image(
        // ALR-28: the one canonical Panda, framed on the waist up like the old portrait.
        painter = painterResource(R.drawable.panda_pose_wave),
        contentDescription = null,
        modifier = Modifier.size(size).clip(shape).background(PompColors.GoldSoft),
        contentScale = ContentScale.Crop,
        alignment = Alignment.TopCenter,
    )
}

@Composable
private fun AssistantChip(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    selected: Boolean = false,
    enabled: Boolean = true,
    maxLines: Int = 2,
    icon: (@Composable () -> Unit)? = null,
) {
    Surface(
        onClick = onClick,
        enabled = enabled,
        shape = RoundedCornerShape(999.dp),
        color = if (selected) PompColors.CinnabarSoft else PompColors.PaperRaised,
        contentColor = if (selected) PompColors.CinnabarDark else PompColors.Ink,
        border = BorderStroke(1.dp, if (selected) PompColors.Cinnabar.copy(alpha = .4f) else PompColors.Divider),
        modifier = modifier,
    ) {
        Row(
            Modifier.padding(horizontal = 13.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            icon?.invoke()
            Text(text, style = MaterialTheme.typography.labelLarge, maxLines = maxLines, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
private fun bubbleMaxWidth(): Dp = (LocalConfiguration.current.screenWidthDp * .8f).dp

@Composable
private fun AssistantUserBubble(turn: AssistantTurn) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
        Surface(
            color = PompColors.CinnabarSoft,
            contentColor = PompColors.Ink,
            shape = RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp, bottomEnd = 6.dp, bottomStart = 20.dp),
            modifier = Modifier.widthIn(max = bubbleMaxWidth()),
        ) {
            Column(Modifier.padding(horizontal = 14.dp, vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                if (turn.context.title.isNotBlank()) Text(turn.context.title,
                    style = MaterialTheme.typography.labelSmall, color = PompColors.InkSecondary,
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(turn.userText.ifBlank {
                    if (turn.kind == "voice") stringResource(R.string.assistant_voice) else stringResource(R.string.assistant_photo)
                }, style = MaterialTheme.typography.bodyLarge)
                if (turn.transcript.isNotBlank()) Text(turn.transcript,
                    style = MaterialTheme.typography.bodySmall, color = PompColors.InkSecondary)
            }
        }
    }
}

/** Left-aligned answer slot: avatar plus a card, shared by text, typing and error states. */
@Composable
private fun AssistantAnswerFrame(content: @Composable ColumnScope.() -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top) {
        AssistantPanda(28.dp)
        Spacer(Modifier.width(8.dp))
        HskGlassSurface(
            modifier = Modifier.widthIn(max = bubbleMaxWidth()),
            shape = RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp, bottomEnd = 20.dp, bottomStart = 6.dp),
            shadowElevation = 4.dp,
        ) {
            Column(Modifier.padding(horizontal = 14.dp, vertical = 11.dp), verticalArrangement = Arrangement.spacedBy(10.dp), content = content)
        }
    }
}

/**
 * Chat-style actions for a specific completed assistant reply.
 * Only working actions are exposed: feedback votes are deliberately omitted
 * until a server-owned voting endpoint exists.
 */
@Composable
private fun AssistantAnswerActions(turn: AssistantTurn, onReport: () -> Unit) {
    val clipboard = LocalClipboardManager.current
    val context = LocalContext.current
    var menuExpanded by remember(turn.clientMessageId) { mutableStateOf(false) }

    Row(
        modifier = Modifier.fillMaxWidth().padding(start = 36.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Start,
    ) {
        IconButton(
            onClick = { clipboard.setText(AnnotatedString(turn.text)) },
            modifier = Modifier.size(48.dp),
        ) {
            Icon(
                Icons.Default.ContentCopy,
                contentDescription = stringResource(R.string.ready_phrases_copy),
                modifier = Modifier.size(19.dp),
                tint = PompColors.InkSecondary,
            )
        }
        IconButton(
            onClick = {
                val send = Intent(Intent.ACTION_SEND).apply {
                    type = "text/plain"
                    putExtra(Intent.EXTRA_TEXT, turn.text)
                }
                context.startActivity(
                    Intent.createChooser(send, context.getString(R.string.profile_referral_share))
                )
            },
            modifier = Modifier.size(48.dp),
        ) {
            Icon(
                Icons.Default.Share,
                contentDescription = stringResource(R.string.profile_referral_share),
                modifier = Modifier.size(19.dp),
                tint = PompColors.InkSecondary,
            )
        }
        Box {
            IconButton(
                onClick = { menuExpanded = true },
                modifier = Modifier.size(48.dp),
            ) {
                Icon(
                    Icons.Default.MoreHoriz,
                    contentDescription = stringResource(R.string.assistant_more_actions),
                    modifier = Modifier.size(22.dp),
                    tint = PompColors.InkSecondary,
                )
            }
            DropdownMenu(
                expanded = menuExpanded,
                onDismissRequest = { menuExpanded = false },
            ) {
                DropdownMenuItem(
                    text = { Text(stringResource(R.string.assistant_report_answer)) },
                    leadingIcon = { Icon(Icons.Default.Flag, contentDescription = null) },
                    onClick = {
                        menuExpanded = false
                        onReport()
                    },
                )
            }
        }
    }
}

@Composable
private fun AssistantAnswerBubble(turn: AssistantTurn, onAction: (AssistantAction) -> Unit) {
    AssistantAnswerFrame {
        Text(turn.text, style = MaterialTheme.typography.bodyLarge, color = PompColors.Ink)
        turn.sources.forEach { source ->
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                Icon(Icons.AutoMirrored.Filled.MenuBook, null, Modifier.size(13.dp), tint = PompColors.InkDisabled)
                Text(source.label, style = MaterialTheme.typography.labelSmall, color = PompColors.InkSecondary)
            }
        }
        turn.actions.forEach { action ->
            AssistantChip(action.label, onClick = { onAction(action) }, selected = true,
                icon = { Icon(Icons.AutoMirrored.Filled.Send, null, Modifier.size(14.dp), tint = PompColors.Cinnabar) })
        }
        if (turn.status == "failed" && turn.error.isNotBlank()) Text(assistantError(turn.error),
            style = MaterialTheme.typography.bodySmall, color = PompColors.CinnabarDark)
    }
}

/** A ready answer the app already had: no model wrote it and the server never sees it. */
@Composable
private fun AssistantSeedBubble(seed: AssistantSeed) {
    AssistantAnswerFrame {
        Text(seed.text, style = MaterialTheme.typography.bodyLarge, color = PompColors.Ink)
    }
}

@Composable
private fun AssistantTypingDots() {
    val transition = rememberInfiniteTransition(label = "assistant-typing")
    Row(horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
        repeat(3) { index ->
            val alpha by transition.animateFloat(
                initialValue = .22f,
                targetValue = 1f,
                animationSpec = infiniteRepeatable(tween(560, delayMillis = index * 150), RepeatMode.Reverse),
                label = "assistant-dot-$index",
            )
            Box(Modifier.size(7.dp).clip(CircleShape).background(PompColors.Cinnabar.copy(alpha = alpha)))
        }
    }
}

/** Saved chats, the way learners already expect them from other assistants. */
@Composable
private fun AssistantConversations(
    items: List<AssistantConversation>,
    currentId: String,
    enabled: Boolean,
    onSelect: (String) -> Unit,
) {
    var query by rememberSaveable { mutableStateOf("") }
    val visibleItems = remember(items, query) {
        val normalizedQuery = query.trim()
        if (normalizedQuery.isEmpty()) items
        else items.filter { it.title.contains(normalizedQuery, ignoreCase = true) }
    }
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
        Row(
            Modifier.fillMaxWidth()
                .padding(top = 12.dp, bottom = 8.dp)
                .clip(RoundedCornerShape(14.dp))
                .background(PompColors.PaperRaised)
                .padding(horizontal = 12.dp, vertical = 11.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Icon(Icons.Default.Search, null, Modifier.size(20.dp), tint = PompColors.InkSecondary)
            Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
                if (query.isEmpty()) Text(
                    stringResource(R.string.assistant_search),
                    style = MaterialTheme.typography.bodyMedium,
                    color = PompColors.InkDisabled,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                BasicTextField(
                    value = query,
                    onValueChange = { query = it },
                    enabled = enabled,
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    textStyle = MaterialTheme.typography.bodyMedium.copy(color = PompColors.Ink),
                    cursorBrush = SolidColor(PompColors.Cinnabar),
                )
            }
        }
        HorizontalDivider(color = PompColors.Divider)
        LazyColumn(
            Modifier.fillMaxWidth().weight(1f),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            contentPadding = PaddingValues(top = 12.dp, bottom = 82.dp),
        ) {
            if (visibleItems.isEmpty()) item {
                val emptyText = if (items.isEmpty() && query.isBlank()) {
                    R.string.assistant_no_conversations
                } else {
                    R.string.assistant_no_search_results
                }
                Text(
                    stringResource(emptyText),
                    Modifier.fillMaxWidth().padding(top = 24.dp),
                    style = MaterialTheme.typography.bodyMedium,
                    color = PompColors.InkSecondary,
                    textAlign = TextAlign.Center,
                )
            }
            items(visibleItems, key = { it.id }) { conversation ->
                val active = conversation.id == currentId
                Surface(
                    onClick = { onSelect(conversation.id) },
                    enabled = enabled,
                    shape = RoundedCornerShape(16.dp),
                    color = PompColors.PaperRaised,
                    contentColor = PompColors.Ink,
                    border = BorderStroke(if (active) 2.dp else 1.dp, if (active) PompColors.Cinnabar else PompColors.Divider),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        Icon(Icons.Default.ChatBubbleOutline, null, Modifier.size(17.dp),
                            tint = if (active) PompColors.Cinnabar else PompColors.InkDisabled)
                        Text(conversation.title, Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge,
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
            }
        }
    }
}

@Composable private fun assistantError(code: String): String = stringResource(when (code) {
    "assistant_microphone" -> R.string.assistant_mic_denied
    "assistant_mic_busy" -> R.string.assistant_mic_busy
    "assistant_no_speech" -> R.string.assistant_no_speech
    "assistant_media_invalid" -> R.string.assistant_bad_photo
    "assistant_timeout" -> R.string.assistant_timeout
    "assistant_disabled" -> R.string.assistant_disabled
    "access_blocked" -> R.string.assistant_access_blocked
    "access_payment_pending_review" -> R.string.assistant_payment_pending
    "session_expired" -> R.string.assistant_session_expired
    "assistant_unavailable" -> R.string.assistant_network
    "free_feature_limit_reached", "daily_limit_reached", "subscription_required" -> R.string.assistant_limit
    "ai_budget_exhausted", "ai_budget_depleted" -> R.string.assistant_budget_depleted
    "ai_cooldown", "ai_budget_cooldown" -> R.string.assistant_cooldown
    "course_access_blocked" -> R.string.assistant_access_blocked
    else -> R.string.assistant_network
})
