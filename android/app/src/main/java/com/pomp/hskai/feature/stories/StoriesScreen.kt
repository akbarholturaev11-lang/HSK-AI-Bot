package com.pomp.hskai.feature.stories

import android.view.LayoutInflater
import android.view.accessibility.AccessibilityManager
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.annotation.OptIn
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.interaction.DragInteraction
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.displayCutout
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.union
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBackIosNew
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Forward10
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Replay
import androidx.compose.material.icons.filled.Replay10
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.intl.LocaleList
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.ui.PlayerView
import coil.compose.AsyncImage
import coil.imageLoader
import coil.request.ImageRequest
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.DarkSystemBars
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.core.network.MediaUrl
import com.pomp.hskai.data.api.StoryLineDto
import com.pomp.hskai.data.api.StoryPartDto
import com.pomp.hskai.feature.assistant.AssistantHidden
import com.pomp.hskai.feature.limit.LimitGate
import com.pomp.hskai.feature.limit.SectionLimitOverlay
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow

/** Lenta's own night colours: the same in both themes, as on the web. */
internal object LentaColors {
    val Night = Color(0xFF101A24)
    val Frame = Color(0xFF1B2733)
    val Panel = Color(0xFF131C27)
    val Dusk = Color(0xFF24161D)
    val Go = Color(0xFF4FD69B)
    val New = Color(0xFFFF8A6B)
    val Due = Color(0xFFFFC94D)
    val Known = Color(0xFF7F8B94)
    val Red = Color(0xFFD93C33)
    val Right = Color(0xFF2FA06A)
    val RightInk = Color(0xFF06170E)
    val Wrong = Color(0xFF6B3F3A)
    val WrongInk = Color(0xFFFFE3DC)
    val Paper = Color.White
    val Ink = Color(0xFF211D17)

    fun of(mark: StoryMark) = when (mark) {
        StoryMark.NEW -> New
        StoryMark.DUE -> Due
        StoryMark.KNOWN -> Known
    }
}

/** One design pixel of a 390×800 screen, so every size follows the phone. */
@JvmInline
internal value class StoryScale(private val k: Float) {
    fun dp(value: Int): Dp = (value * k).dp
    fun sp(value: Int, atLeast: Float = 0f): TextUnit = maxOf(value * k, atLeast).sp

    companion object {
        fun of(width: Dp, height: Dp, wide: Boolean): StoryScale {
            val tall = height.value / 800f
            return StoryScale((if (wide) tall else minOf(width.value / 390f, tall)).coerceIn(0.78f, 1.12f))
        }
    }
}

internal val HanziStyle = TextStyle(fontWeight = FontWeight.SemiBold, localeList = LocaleList("zh-CN"))

@Composable
fun StoriesScreen(
    state: StoriesUiState,
    at: StateFlow<Float>,
    loadedTo: StateFlow<Float>,
    notices: SharedFlow<Int>,
    screen: Player?,
    actions: StoriesActions,
    limit: LimitGate,
    onBack: () -> Unit,
    onOpenTraining: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    AssistantHidden() // Its own questions are asked here.
    DarkSystemBars()
    LaunchedEffect(notices) { notices.collect { Toast.makeText(context, it, Toast.LENGTH_SHORT).show() } }
    val cues = rememberHskCues()
    val answered = (state.panel as? StoryPanel.Check)?.takeIf { it.chosen != null }
    LaunchedEffect(answered) {
        if (answered != null) cues.play(if (answered.right == answered.chosen) HskMoment.SET else HskMoment.NO)
    }
    BackHandler(onBack = onBack)
    BackHandler(enabled = state.sheet != null, onBack = actions::closeSheet)
    val back by rememberUpdatedState(onBack)
    val swipe = rememberStorySwipe(state, actions::other)
    LaunchedEffect(state.turns) { if (state.turns) swipe.goOn() }
    // The picture a swipe brings is on the phone before the finger moves.
    LaunchedEffect(state.picture, state.card?.series) {
        if (state.picture) MediaUrl.story(state.beside(1)?.poster)?.let {
            context.imageLoader.enqueue(ImageRequest.Builder(context).data(it).build())
        }
    }

    BoxWithConstraints(modifier.fillMaxSize().background(LentaColors.Night).testTag("stories")) {
        val across = maxWidth
        val tall = maxHeight
        val wide = across >= 640.dp && across > tall
        val scale = StoryScale.of(across, tall, wide)
        val bars = WindowInsets.statusBars.union(WindowInsets.displayCutout).asPaddingValues()
        val top = bars.calculateTopPadding()
        val bottom = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
        fun known(ratio: Float?) = ratio?.takeIf { it > 0f } ?: DEFAULT_RATIO
        val ratio = known(if (state.none) null else state.part?.ratio ?: state.card?.ratio)
        val page = remember(swipe) { swipe.fingers { back() } }.graphicsLayer { translationY = swipe.at }
        val turns = swipe.coming != 0
        val coming = if (turns) swipe.brings { state.beside(swipe.coming) } else null
        val behind = if (state.sheet == null) Modifier else Modifier.clearAndSetSemantics {}
        if (wide) {
            val picture = minOf(across * 0.56f, tall * DEFAULT_RATIO)
            val width = minOf(across, picture + 640.dp)
            // A tall film fills the height and loses its sides' excess, never its buttons.
            fun height(ratio: Float) = minOf(picture / ratio, tall)
            Row(Modifier.align(Alignment.Center).width(width).fillMaxHeight().then(behind).then(page)) {
                Box(Modifier.width(picture).fillMaxHeight(), contentAlignment = Alignment.Center) {
                    StoryPicture(state, scale, at, loadedTo, screen, actions, onBack, (top - (tall - height(ratio)) / 2).coerceAtLeast(0.dp),
                        Modifier.fillMaxWidth().height(height(ratio)))
                }
                Column(Modifier.weight(1f).fillMaxHeight()) {
                    StoryLow(state, scale, actions, swipe::go, top, bottom, Modifier.weight(1f))
                    if (state.panel == null && !state.none) AskBar(bottom) { if (!state.loading) actions.askLine() }
                }
            }
            if (turns) Row(Modifier.align(Alignment.Center).width(width).fillMaxHeight().beside(swipe)) {
                Box(Modifier.width(picture).fillMaxHeight(), contentAlignment = Alignment.Center) {
                    Coming(coming, state, scale, top, Modifier.fillMaxWidth().height(height(known(coming?.card?.ratio))))
                }
                Column(Modifier.weight(1f).fillMaxHeight()) {
                    Low(Modifier.weight(1f)) { if (coming != null) Bones(scale, top) }
                    if (coming != null) AskBar(bottom) {}
                }
            }
            StorySheets(state, scale, actions, tall, maxOf(20.dp, tall * 0.06f) + top, 0.94f,
                Modifier.align(Alignment.BottomCenter).width(width).padding(start = picture))
        } else {
            val width = minOf(across, maxOf(480.dp, tall * 0.56f))
            fun height(ratio: Float) = minOf(width / ratio, tall * 0.42f) + top
            if (turns) Column(Modifier.align(Alignment.Center).width(width).fillMaxHeight().beside(swipe)) {
                Coming(coming, state, scale, top, Modifier.fillMaxWidth().height(height(known(coming?.card?.ratio))))
                Low(Modifier.weight(1f)) { if (coming != null) Bones(scale, 0.dp) }
                if (coming != null) AskBar(bottom) {}
            }
            Column(Modifier.align(Alignment.Center).width(width).fillMaxHeight().then(behind).then(page)) {
                StoryPicture(state, scale, at, loadedTo, screen, actions, onBack, top, Modifier.fillMaxWidth().height(height(ratio)))
                StoryLow(state, scale, actions, swipe::go, 0.dp, bottom, Modifier.weight(1f))
                if (state.panel == null && !state.none) AskBar(bottom) { if (!state.loading) actions.askLine() }
            }
            StorySheets(state, scale, actions, tall, maxOf(56.dp, tall * 0.09f) + top,
                maxOf(0.72f, minOf(0.9f, 480.dp / tall)), Modifier.align(Alignment.BottomCenter).width(width))
        }
    }

    // The limit window of the app opens by itself, as at every other limit.
    val spent = (state.panel as? StoryPanel.Limit)?.takeIf { it.open }?.error
    if (spent != null) {
        SectionLimitOverlay(
            sectionTitle = stringResource(R.string.hsk_course_nav_stories),
            sourceKey = "story_limit",
            limit = limit,
            onClose = actions::closeLimit,
            reason = spent.limitText,
            resetAt = spent.resetAt,
            offer = spent.offer,
            onPractice = { actions.closeLimit(); onOpenTraining() },
            onOpened = actions::opened,
        )
    }
}

private const val DEFAULT_RATIO = 1.184f

/** The page that comes with a swipe, right behind the one that leaves. */
private fun Modifier.beside(swipe: StorySwipe) = graphicsLayer { translationY = swipe.at + swipe.coming * swipe.page }.clearAndSetSemantics {}

@Composable
private fun Coming(stop: StoryStop?, state: StoriesUiState, scale: StoryScale, top: Dp, modifier: Modifier) {
    Box(modifier.background(LentaColors.Frame)) {
        if (stop == null) NothingNew(state, scale, top) {}
        else AsyncImage(model = MediaUrl.story(stop.poster), contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
    }
}

/** In the place of the film: nothing new is left, and under it the way to what is there. */
@Composable
private fun NothingNew(state: StoriesUiState, scale: StoryScale, top: Dp, onRound: (Boolean) -> Unit) {
    Column(
        Modifier.fillMaxSize().padding(start = 20.dp, end = 20.dp, top = top + 62.dp, bottom = 12.dp)
            .semantics { liveRegion = LiveRegionMode.Polite }.testTag("stories-none"),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(scale.dp(11), Alignment.CenterVertically),
    ) {
        EndTitle(stringResource(R.string.hsk_course_stories_nomore), scale)
        if (state.unfinished) EndButton(stringResource(R.string.hsk_course_stories_next), scale) { onRound(false) }
        if (state.watched) EndButton(stringResource(R.string.hsk_course_stories_again), scale, quiet = state.unfinished) { onRound(true) }
    }
}

// ---------- the picture ----------

@Composable
private fun StoryPicture(
    state: StoriesUiState,
    scale: StoryScale,
    at: StateFlow<Float>,
    loadedTo: StateFlow<Float>,
    screen: Player?,
    actions: StoriesActions,
    onBack: () -> Unit,
    top: Dp,
    modifier: Modifier,
) {
    val context = LocalContext.current
    val act by rememberUpdatedState(actions)
    // With a screen reader the buttons stay: it reaches only what is there.
    val reader = remember { context.getSystemService(AccessibilityManager::class.java)?.isTouchExplorationEnabled == true }
    val name = if (state.none) "" else listOfNotNull(state.card?.title, state.part?.part?.toString()).joinToString(" · ")
    val poster = if (state.none) null else MediaUrl.story(state.part?.poster ?: state.card?.poster)
    val play = stringResource(if (state.ended) R.string.hsk_course_repeat else R.string.hsk_course_stories_play)
    val another = stringResource(R.string.hsk_course_stories_other)
    Box(
        modifier
            .clipToBounds()
            .background(LentaColors.Frame)
            .pointerInput(Unit) { detectTapGestures { act.touchPicture() } }
            .testTag("stories-picture"),
    ) {
        // With nothing new left there is no film: it would keep its last picture behind the words.
        if (screen != null && !state.none) StoryFilm(screen, state.rolling, Modifier.fillMaxSize())
        if (!state.picture && poster != null) {
            AsyncImage(model = poster, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        }
        // The name is for a screen reader only: the picture itself stays clean.
        if (!state.none) Box(Modifier.matchParentSize().semantics {
            contentDescription = name
            onClick { act.playOrStop(); true }
            // A screen reader keeps swipes for itself.
            if (state.may(1)) customActions = listOf(CustomAccessibilityAction(another) { act.other(1); true })
        })
        if (state.loading && poster == null) Shine(Modifier.matchParentSize())
        if (state.slow) {
            CircularProgressIndicator(Modifier.align(Alignment.Center).size(44.dp), color = Color.White, strokeWidth = 4.dp)
        }
        AnimatedVisibility(state.buttons || state.none || reader, enter = fadeIn(tween(180)), exit = fadeOut(tween(180))) {
            Box(
                Modifier.fillMaxSize().background(
                    Brush.verticalGradient(0f to Color(0x77000000), 0.36f to Color.Transparent, 0.74f to Color.Transparent, 1f to Color(0x44000000)),
                ),
            ) {
                OverButton(Icons.Filled.ArrowBackIosNew, stringResource(R.string.hsk_common_action_back),
                    Modifier.align(Alignment.TopStart).padding(start = 8.dp, top = top + 8.dp), onBack)
                if (!state.none) OverButton(Icons.Filled.Settings, stringResource(R.string.hsk_course_voice_page_settings),
                    Modifier.align(Alignment.TopEnd).padding(end = 8.dp, top = top + 8.dp), actions::openSettings)
                if (!state.loading && state.part?.video != null) Row(
                    Modifier.align(Alignment.Center).padding(top = top),
                    horizontalArrangement = Arrangement.spacedBy(16.dp),
                ) {
                    val skips = !state.ended && state.panel == null
                    if (skips) FilmSign(Icons.Filled.Replay10, stringResource(R.string.hsk_course_stories_rewind), 36.dp, "stories-rewind") { actions.skip(-10) }
                    if (state.slow) Spacer(Modifier.size(64.dp))
                    else FilmSign(
                        when {
                            state.rolling -> Icons.Filled.Pause
                            state.ended -> Icons.Filled.Replay
                            else -> Icons.Filled.PlayArrow
                        },
                        play, 46.dp, "stories-play", actions::playOrStop,
                    )
                    if (skips) FilmSign(Icons.Filled.Forward10, stringResource(R.string.hsk_course_stories_forward), 36.dp, "stories-forward") { actions.skip(10) }
                }
            }
        }
        if (state.none) NothingNew(state, scale, top, actions::round)
        else StoryBar(at, loadedTo, state.part?.seconds ?: 0f, Modifier.align(Alignment.BottomStart))
    }
}

/** In the middle of the film. No card behind it: a soft shadow keeps it seen on a bright film. */
@Composable
private fun FilmSign(icon: ImageVector, label: String, size: Dp, tag: String, onClick: () -> Unit) {
    Box(
        Modifier.size(64.dp)
            .background(Brush.radialGradient(0f to Color(0x80000000), 0.45f to Color(0x4D000000), 1f to Color.Transparent))
            .clickable(remember { MutableInteractionSource() }, indication = null, role = Role.Button, onClick = onClick)
            .semantics { contentDescription = label }.testTag(tag),
        contentAlignment = Alignment.Center,
    ) { Icon(icon, null, tint = Color.White, modifier = Modifier.size(size)) }
}

/** Back and the settings: the only signs of Lenta with a card behind them (the owner, 2026-12-26). A finger has more place than the card. */
@Composable
private fun OverButton(icon: ImageVector, label: String, modifier: Modifier, onClick: () -> Unit) {
    Box(
        modifier.size(48.dp).clip(CircleShape).clickable(role = Role.Button, onClick = onClick)
            .semantics { contentDescription = label }.padding(4.dp).background(Color(0xB81B0F0C), CircleShape),
        contentAlignment = Alignment.Center,
    ) { Icon(icon, null, tint = Color.White, modifier = Modifier.size(20.dp)) }
}

/** What has been watched, over what is already on the phone. */
@Composable
private fun StoryBar(at: StateFlow<Float>, loadedTo: StateFlow<Float>, seconds: Float, modifier: Modifier) {
    val now = at.collectAsState()
    val here = loadedTo.collectAsState()
    Canvas(modifier.fillMaxWidth().height(4.dp)) {
        fun part(value: Float) = if (seconds > 0f) (value / seconds).coerceIn(0f, 1f) * size.width else 0f
        drawRect(Color(0x66000000))
        drawRect(Color(0x66FFFFFF), size = Size(part(here.value), size.height))
        drawRect(LentaColors.Go, size = Size(part(now.value), size.height))
    }
}

@OptIn(UnstableApi::class)
@Composable
private fun StoryFilm(screen: Player, awake: Boolean, modifier: Modifier) {
    AndroidView(
        modifier = modifier,
        factory = { LayoutInflater.from(it).inflate(R.layout.story_film, null) as PlayerView },
        update = {
            if (it.player !== screen) it.player = screen
            it.keepScreenOn = awake
        },
        onRelease = { it.player = null },
    )
}

// ---------- the text ----------

@Composable
private fun StoryLow(
    state: StoriesUiState,
    scale: StoryScale,
    actions: StoriesActions,
    onOther: (Int) -> Unit,
    top: Dp,
    bottom: Dp,
    modifier: Modifier,
) {
    Low(modifier) {
        val part = state.part
        // Under a panel there is nothing to read out.
        Box(Modifier.matchParentSize().then(if (state.panel == null) Modifier else Modifier.clearAndSetSemantics {})) {
            when {
                state.loading -> Bones(scale, top)
                part != null -> StoryText(part, state, scale, top, actions)
            }
        }
        state.panel?.let { StoryEnd(it, state, scale, actions, onOther, top, bottom) }
    }
}

/** The evening behind the text. */
@Composable
private fun Low(modifier: Modifier, content: @Composable BoxScope.() -> Unit) {
    Box(modifier.fillMaxWidth().clipToBounds()
        .background(Brush.verticalGradient(0f to Color(0xFF111D2A), 0.62f to Color(0xFF3B2430), 1f to LentaColors.Dusk))) {
        Hills(Modifier.matchParentSize())
        content()
    }
}

@Composable
private fun StoryText(part: StoryPartDto, state: StoriesUiState, scale: StoryScale, top: Dp, actions: StoriesActions) {
    val list = rememberLazyListState()
    var touched by remember { mutableLongStateOf(0L) }
    LaunchedEffect(list) {
        list.interactionSource.interactions.collect { if (it is DragInteraction) touched = System.nanoTime() }
    }
    LaunchedEffect(part.series, part.part) { touched = 0L; list.scrollToItem(state.line) }
    LaunchedEffect(state.line) {
        // The learner's own scrolling is left alone for a moment.
        if (System.nanoTime() - touched > LEFT_ALONE_NANOS) {
            if (state.rolling) list.animateScrollToItem(state.line) else list.scrollToItem(state.line)
        }
    }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        LazyColumn(
            state = list,
            contentPadding = PaddingValues(start = 10.dp, end = 10.dp, top = scale.dp(12) + top, bottom = maxHeight * 0.45f),
            verticalArrangement = Arrangement.spacedBy(4.dp),
            modifier = Modifier.fillMaxSize().testTag("stories-text"),
        ) {
            itemsIndexed(part.lines) { index, line ->
                StoryLine(part, line, state, scale, active = index == state.line, word = if (index == state.line) state.word else -1,
                    onWord = { actions.openWord(it, index) }, onPlay = { actions.playFrom(index) })
            }
        }
    }
}

@kotlin.OptIn(ExperimentalLayoutApi::class)
@Composable
private fun StoryLine(
    part: StoryPartDto,
    line: StoryLineDto,
    state: StoriesUiState,
    scale: StoryScale,
    active: Boolean,
    word: Int,
    onWord: (String) -> Unit,
    onPlay: () -> Unit,
) {
    val shape = RoundedCornerShape(20.dp)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(if (active) Color(0xE00B1420) else Color.Transparent)
            .border(2.dp, if (active) LentaColors.Go else Color.Transparent, shape)
            .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null, onClick = onPlay)
            .semantics { selected = active }
            .padding(start = 10.dp, end = 10.dp, top = scale.dp(10), bottom = scale.dp(12)),
    ) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(scale.dp(4)), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            line.words.forEachIndexed { index, one ->
                val row = part.words[one]
                if (row == null) {
                    Text(one, style = HanziStyle, fontSize = scale.sp(26, 22f), color = if (active) Color.White else Color(0xFFC9D2D8),
                        modifier = Modifier.padding(top = if (state.look.pinyin) 20.dp else 3.dp))
                } else {
                    StoryWord(one, row.pinyin.takeIf { state.look.pinyin }, row.gloss.takeIf { active && state.look.gloss },
                        LentaColors.of(state.mark(one)), scale, active, now = index == word) { onWord(one) }
                }
            }
        }
        if (state.look.translation) {
            Text(
                line.tr,
                fontSize = scale.sp(16, 14.5f),
                lineHeight = scale.sp(22, 20f),
                color = if (active) Color.White else Color(0xFFC9D2D8),
                fontWeight = if (active) FontWeight.SemiBold else FontWeight.Normal,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = if (active) 6.dp else 0.dp)
                    .then(if (active) Modifier.drawBehind { drawRect(Color(0x2BFFFFFF), size = Size(size.width, 1.dp.toPx())) } else Modifier)
                    .padding(start = 6.dp, end = 6.dp, top = if (active) 8.dp else 5.dp),
            )
        }
    }
}

@Composable
private fun StoryWord(hanzi: String, pinyin: String?, gloss: String?, mark: Color, scale: StoryScale, active: Boolean, now: Boolean, onClick: () -> Unit) {
    val shape = RoundedCornerShape(12.dp)
    Column(
        Modifier
            .clip(shape)
            .background(if (now) Color(0x244FD69B) else Color.Transparent)
            .border(2.dp, if (now) LentaColors.Go else Color.Transparent, shape)
            .clickable(role = Role.Button, onClick = onClick)
            .defaultMinSize(minWidth = 36.dp, minHeight = 48.dp)
            .padding(horizontal = scale.dp(7), vertical = 4.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        if (pinyin != null) Text(pinyin, fontSize = scale.sp(14, 12.5f), lineHeight = scale.sp(18, 16f), color = if (active) Color(0xFFDBE4EA) else Color(0xFFAAB6BF))
        Text(hanzi, style = HanziStyle, fontSize = scale.sp(29, 24f), lineHeight = scale.sp(36, 30f), color = if (active) Color.White else Color(0xFFC9D2D8),
            modifier = Modifier.drawBehind { drawRect(mark, Offset(0f, size.height - 3.dp.toPx()), Size(size.width, 3.dp.toPx())) }.padding(bottom = 4.dp))
        if (gloss != null) Text(gloss, fontSize = scale.sp(13, 12f), lineHeight = scale.sp(17, 16f), color = Color(0xFF9FD0FF), textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 3.dp))
    }
}

/** The text before it comes: lines of the same shape, on the same evening. */
@Composable
private fun Bones(scale: StoryScale, top: Dp) {
    val label = stringResource(R.string.hsk_common_state_loading)
    val light by rememberInfiniteTransition(label = "stories-wait").animateFloat(1f, 0.45f, infiniteRepeatable(tween(1200), RepeatMode.Reverse), label = "stories-wait")
    Column(Modifier.fillMaxSize().padding(start = 10.dp, end = 10.dp, top = scale.dp(12) + top).graphicsLayer { alpha = light }
        .semantics { contentDescription = label; liveRegion = LiveRegionMode.Polite }.testTag("stories-bones"), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        BONES.forEachIndexed { line, words ->
            val shape = RoundedCornerShape(20.dp)
            Column(Modifier.fillMaxWidth().then(if (line == 0) Modifier.background(Color(0x800B1420), shape).border(2.dp, Color(0x24FFFFFF), shape) else Modifier)
                .padding(start = 14.dp, end = 14.dp, top = scale.dp(12), bottom = scale.dp(16)), verticalArrangement = Arrangement.spacedBy(scale.dp(10))) {
                Row(horizontalArrangement = Arrangement.spacedBy(scale.dp(10))) {
                    words.forEach { Box(Modifier.size(scale.dp(it), scale.dp(56)).background(Color(0x1FFFFFFF), RoundedCornerShape(11.dp))) }
                }
                Box(Modifier.fillMaxWidth(0.72f).height(scale.dp(15)).background(Color(0x1AFFFFFF), RoundedCornerShape(8.dp)))
            }
        }
    }
}

private val BONES = listOf(listOf(52, 30, 34, 60), listOf(34, 62, 38), listOf(60, 34, 52))

/** A light passes over the place of the picture until its own one comes. */
@Composable
private fun Shine(modifier: Modifier) {
    val at by rememberInfiniteTransition(label = "stories-shine").animateFloat(-1f, 1f, infiniteRepeatable(tween(1400, easing = LinearEasing)), label = "stories-shine")
    Box(modifier.graphicsLayer { translationX = at * size.width }.background(
        Brush.horizontalGradient(0.3f to Color.Transparent, 0.5f to Color(0x14FFFFFF), 0.7f to Color.Transparent)))
}

@Composable
private fun AskBar(bottom: Dp, onAsk: () -> Unit) {
    Box(Modifier.fillMaxWidth().background(LentaColors.Dusk).padding(start = 14.dp, end = 14.dp, top = 8.dp, bottom = 14.dp + bottom)) {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 50.dp).clip(RoundedCornerShape(25.dp)).background(Color(0x1FFFFFFF))
                .clickable(role = Role.Button, onClick = onAsk).padding(start = 9.dp, end = 16.dp).testTag("stories-ask"),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            StoryOrb(Modifier.size(32.dp))
            Text(stringResource(R.string.hsk_course_stories_ask), fontSize = 16.sp, color = Color(0xFFE9E2DE), modifier = Modifier.weight(1f).padding(horizontal = 10.dp))
            Icon(Icons.Filled.AutoAwesome, null, tint = Color(0xFFE9E2DE), modifier = Modifier.size(22.dp))
        }
    }
}

/** The call's orb, still. */
@Composable
internal fun StoryOrb(modifier: Modifier) {
    Canvas(modifier) {
        val r = size.minDimension / 2
        fun blob(color: Color, x: Float, y: Float, reach: Float) = drawCircle(Brush.radialGradient(
            0f to color, 1f to color.copy(alpha = 0f), center = Offset(size.width * x, size.height * y), radius = size.width * reach), r)
        drawCircle(Brush.linearGradient(0f to Color(0xFFB63738), 0.29f to Color(0xFFDB554C), 0.62f to Color(0xFFF18E72), 1f to Color(0xFFFFF5DF),
            start = Offset(size.width * 0.35f, 0f), end = Offset(size.width * 0.65f, size.height)), r)
        blob(Color(0x9E790D1C), 0.30f, 0.26f, 0.45f)
        blob(Color(0x8CCD2B2E), 0.78f, 0.46f, 0.45f)
        blob(Color(0xD1FFFBEA), 0.38f, 0.82f, 0.42f)
    }
}

private val HILLS = listOf(
    0xFF3A2A3C to "M0 220Q40 120 78 190Q112 96 150 200Q190 150 226 214Q270 128 312 206Q350 150 390 210V340H0Z",
    0xFF241A28 to "M0 262Q70 196 140 250Q220 206 290 256Q340 226 390 250V340H0Z",
    0xFF1A121C to "M300 262h44v78h-44zM290 262l32-22 32 22zM296 236l26-18 26 18zM304 236h36v10h-36zM302 212l20-15 20 15zM308 212h28v8h-28zM320 186h4v14h-4zM0 300Q90 262 190 292T390 286V340H0Z",
)

@Composable
private fun Hills(modifier: Modifier) {
    val paths = remember { HILLS.map { (color, path) -> Color(color) to PathParser().parsePathString(path).toPath() } }
    Canvas(modifier) {
        val fit = maxOf(size.width / 390f, size.height / 340f)
        withTransform({
            translate((size.width - 390f * fit) / 2, size.height - 340f * fit)
            scale(fit, fit, Offset.Zero)
        }) {
            drawCircle(Color(0xFFD8593F), 42f, Offset(286f, 150f))
            paths.forEach { (color, path) -> drawPath(path, color) }
            listOf(Offset(312f, 280f), Offset(332f, 280f), Offset(322f, 252f)).forEach { drawCircle(Color(0xFFFFB45E), 2.5f, it) }
        }
    }
}

// ---------- the end of a part, the limit, trouble ----------

@Composable
private fun BoxScope.StoryEnd(
    panel: StoryPanel,
    state: StoriesUiState,
    scale: StoryScale,
    actions: StoriesActions,
    onOther: (Int) -> Unit,
    top: Dp,
    bottom: Dp,
) {
    Column(
        Modifier.matchParentSize().background(LentaColors.Panel).pointerInput(Unit) { detectTapGestures {} }
            .verticalScroll(rememberScrollState()).padding(start = 20.dp, end = 20.dp, top = 12.dp + top, bottom = 12.dp + bottom)
            .semantics { liveRegion = LiveRegionMode.Polite }.testTag("stories-end"),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(scale.dp(11), Alignment.CenterVertically),
    ) {
        val other: @Composable () -> Unit = {
            EndButton(stringResource(R.string.hsk_course_stories_other), scale, quiet = true) { onOther(1) }
        }
        when (panel) {
            StoryPanel.Wait -> CircularProgressIndicator(Modifier.size(44.dp), color = Color.White, strokeWidth = 4.dp)
            is StoryPanel.Trouble -> {
                EndTitle(stringResource(panel.title), scale)
                if (panel.offline) EndText(stringResource(R.string.hsk_course_voice_v8_status_offline), scale)
                EndButton(stringResource(R.string.hsk_course_course_load_error_btn), scale) { actions.again(panel) }
                if (panel.other) other()
            }
            is StoryPanel.Check -> StoryCheck(panel, scale, actions::answer)
            is StoryPanel.More -> {
                val next = panel.next
                EndTitle(
                    when {
                        next != null -> state.part?.end.orEmpty()
                        (state.card?.parts?.size ?: 0) > 1 -> stringResource(R.string.hsk_course_stories_finished)
                        else -> state.card?.title.orEmpty()
                    },
                    scale,
                )
                if (next != null) EndButton(stringResource(R.string.hsk_course_stories_next), scale, onClick = actions::next)
                if (state.another) other()
                val left = panel.left ?: 0
                if (left > 0) {
                    EndText(stringResource(R.string.hsk_course_stories_left).replace("{n}", left.toString()), scale)
                }
            }
            is StoryPanel.Limit -> {
                EndTitle(stringResource(R.string.hsk_course_stories_limit), scale)
                if (panel.error.resetAt != null) EndText(stringResource(R.string.hsk_course_stories_tomorrow), scale)
                if (panel.watched != null) EndButton(stringResource(R.string.hsk_course_stories_again), scale, quiet = true, onClick = actions::watchAgain)
            }
        }
    }
}

@Composable
private fun ColumnScope.StoryCheck(check: StoryPanel.Check, scale: StoryScale, onAnswer: (Int) -> Unit) {
    Text(check.word, style = HanziStyle, fontSize = scale.sp(50), color = Color.White, modifier = Modifier.semantics { heading() })
    EndText(stringResource(R.string.hsk_course_stories_which), scale)
    Options(check.options, check.right.takeIf { check.chosen != null }, check.chosen, scale, onAnswer)
}

/** White answers one under another, as in a lesson; the right one turns green, a wrong choice brown. */
@Composable
internal fun Options(options: List<String>, right: Int?, chosen: Int?, scale: StoryScale, onAnswer: (Int) -> Unit,
    paper: Color = LentaColors.Paper, ink: Color = LentaColors.Ink) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        options.forEachIndexed { index, option ->
            val (back, front) = when {
                right != null && index == right -> LentaColors.Right to LentaColors.RightInk
                right != null && index == chosen -> LentaColors.Wrong to LentaColors.WrongInk
                else -> paper to ink
            }
            Box(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(back)
                    .clickable(enabled = chosen == null, role = Role.Button) { onAnswer(index) }
                    .heightIn(min = maxOf(48.dp, scale.dp(52))).padding(horizontal = 16.dp, vertical = 5.dp),
                contentAlignment = Alignment.Center,
            ) { Text(option, color = front, fontSize = 16.sp, lineHeight = 19.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center) }
        }
    }
}

@Composable
private fun EndTitle(text: String, scale: StoryScale) = Text(text, color = Color.White, fontSize = scale.sp(22), lineHeight = scale.sp(27),
    fontWeight = FontWeight.Bold, textAlign = TextAlign.Center, modifier = Modifier.semantics { heading() })

@Composable
private fun EndText(text: String, scale: StoryScale) =
    Text(text, color = Color(0xFFD5DDE2), fontSize = scale.sp(15, 14f), lineHeight = scale.sp(20, 19f), textAlign = TextAlign.Center)

@Composable
private fun EndButton(text: String, scale: StoryScale, quiet: Boolean = false, onClick: () -> Unit) {
    Box(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(17.dp)).background(if (quiet) Color(0x22FFFFFF) else LentaColors.Red)
            .clickable(role = Role.Button, onClick = onClick).heightIn(min = maxOf(48.dp, scale.dp(52))).padding(horizontal = 12.dp, vertical = 5.dp),
        contentAlignment = Alignment.Center,
    ) { Text(text, color = Color.White, fontSize = 16.sp, lineHeight = 19.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center) }
}

private const val LEFT_ALONE_NANOS = 3_500_000_000L
