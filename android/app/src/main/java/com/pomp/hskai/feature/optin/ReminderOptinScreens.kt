package com.pomp.hskai.feature.optin

import android.animation.ValueAnimator
import androidx.activity.compose.BackHandler
import androidx.annotation.StringRes
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.draggable
import androidx.compose.foundation.gestures.rememberDraggableState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.dismiss
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowCompat
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.data.api.LessonAskDto
import com.pomp.hskai.feature.assistant.AssistantModalBottomSheet
import kotlinx.coroutines.delay

/** Why a lesson's end asks; the friend's reason comes with the friends' streak. */
internal enum class OptinReason(
    val wire: String,
    @StringRes val title: Int,
    @StringRes val head: Int,
    @StringRes val text: Int,
) {
    STREAK("streak", R.string.hsk_course_optin_streak_title, R.string.hsk_course_optin_streak_head, R.string.hsk_course_optin_streak_text),
    FREEZE("freeze", R.string.hsk_course_optin_freeze_title, R.string.hsk_course_optin_freeze_head, R.string.hsk_course_optin_freeze_text),
    LEAGUE("league", R.string.hsk_course_optin_league_title, R.string.hsk_course_optin_league_head, R.string.hsk_course_optin_league_text),
    ;

    companion object {
        fun of(wire: String): OptinReason? = entries.firstOrNull { it.wire == wire }
    }
}

/** The band is the top of the screen, in one colour with the status bar, in both themes. */
private val BandBlue = Color(0xFF2F6F9E)
private val BandInk = Color(0xFF235779)
private val BellGold = Color(0xFFFFC83D)
private val SWIPE_AWAY: Dp = 28.dp

/** E7: the banner on the course home. */
@Composable
internal fun OptinBanner(
    animate: Boolean,
    onEnable: () -> Unit,
    onClose: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val motion = remember { animate && ValueAnimator.areAnimatorsEnabled() }
    val drop = remember { Animatable(if (motion) 1f else 0f) }
    val ring = remember { Animatable(0f) }
    LaunchedEffect(Unit) {
        if (!motion) return@LaunchedEffect
        drop.animateTo(0f, tween(400, delayMillis = 150, easing = FastOutSlowInEasing))
        delay(350)
        repeat(3) {
            ring.animateTo(0f, keyframes {
                durationMillis = 1400
                16f at 140
                -14f at 280
                16f at 420
                -14f at 560
                0f at 840
            })
        }
    }
    LightStatusBarIcons()

    val swipe = with(LocalDensity.current) { SWIPE_AWAY.toPx() }
    var pulled by remember { mutableFloatStateOf(0f) }
    BoxWithConstraints(
        modifier
            .fillMaxWidth()
            .graphicsLayer { translationY = -drop.value * size.height }
            .background(BandBlue)
            .draggable(
                orientation = Orientation.Vertical,
                state = rememberDraggableState { pulled += it },
                onDragStarted = { pulled = 0f },
                onDragStopped = { if (pulled < -swipe) onClose() },
            )
            // The swipe has a word for the screen reader too.
            .semantics { dismiss { onClose(); true } }
            .testTag("optin-banner"),
    ) {
        val narrow = maxWidth < 360.dp
        // With a large font the button goes under the words instead of squeezing them.
        val stacked = LocalDensity.current.fontScale > 1.3f && maxWidth < 480.dp
        val end = if (narrow) 12.dp else 16.dp
        Column(Modifier.fillMaxWidth().statusBarsPadding(), horizontalAlignment = Alignment.End) {
            Row(
                Modifier.fillMaxWidth().heightIn(min = 72.dp).padding(start = 10.dp, end = end),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(if (narrow) 8.dp else 10.dp),
            ) {
                BandPanda(ring = { ring.value }, Modifier.align(Alignment.Bottom))
                Text(
                    stringResource(R.string.hsk_course_optin_banner),
                    color = Color.White,
                    fontSize = if (narrow) 14.sp else 15.sp,
                    lineHeight = if (narrow) 18.sp else 19.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f).padding(vertical = 8.dp),
                )
                if (!stacked) BandButton(onEnable)
            }
            if (stacked) BandButton(onEnable, Modifier.padding(end = end, bottom = 10.dp))
        }
    }
}

@Composable
private fun BandButton(onClick: () -> Unit, modifier: Modifier = Modifier) {
    Surface(
        onClick = onClick,
        color = Color.White,
        shape = RoundedCornerShape(12.dp),
        shadowElevation = 2.dp,
        modifier = modifier.testTag("optin-banner-on"),
    ) {
        Text(
            stringResource(R.string.hsk_course_optin_on),
            color = BandInk,
            fontSize = 14.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp),
        )
    }
}

/** The canonical Panda looks out of the band; its bell rings three times. */
@Composable
private fun BandPanda(ring: () -> Float, modifier: Modifier) {
    Box(modifier.size(64.dp, 72.dp).clipToBounds()) {
        Image(
            painterResource(R.drawable.panda_pose_wave),
            contentDescription = null,
            modifier = Modifier
                .wrapContentHeight(Alignment.Top, unbounded = true)
                .offset(x = (-6).dp, y = 4.dp)
                .requiredSize(78.dp, 88.dp),
        )
        Icon(
            Icons.Filled.Notifications,
            contentDescription = null,
            tint = BellGold,
            modifier = Modifier
                .align(Alignment.BottomEnd)
                .padding(bottom = 7.dp)
                .size(23.dp)
                .graphicsLayer {
                    rotationZ = ring()
                    transformOrigin = TransformOrigin(0.5f, 0f)
                },
        )
    }
}

/** White status-bar icons while the blue band is behind them. */
@Composable
private fun LightStatusBarIcons() {
    val view = LocalView.current
    if (view.isInEditMode) return
    DisposableEffect(view) {
        val controller = view.context.activity()?.window?.let { WindowCompat.getInsetsController(it, view) }
        val before = controller?.isAppearanceLightStatusBars
        controller?.isAppearanceLightStatusBars = false
        onDispose { before?.let { controller.isAppearanceLightStatusBars = it } }
    }
}

/** E8-E10: one reason at a lesson's end, with the notification it would send. */
@Composable
internal fun OptinReasonScreen(
    reason: OptinReason,
    time: String?,
    onEnable: () -> Unit,
    onLater: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val motion = remember { ValueAnimator.areAnimatorsEnabled() }
    val arrive = remember { Animatable(if (motion) 0f else 1f) }
    LaunchedEffect(Unit) {
        if (!motion) return@LaunchedEffect
        delay(450)
        arrive.animateTo(1f, spring(dampingRatio = 0.62f, stiffness = Spring.StiffnessMediumLow))
    }
    BackHandler(onBack = onLater)

    BoxWithConstraints(modifier.fillMaxSize().background(PompColors.Paper).testTag("optin-reason")) {
        val tight = maxWidth < 360.dp || maxHeight < 620.dp
        val foot = if (tight) 16.dp else 24.dp
        Column(
            Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding(),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(
                Modifier
                    .fillMaxWidth()
                    .heightIn(min = if (tight) 78.dp else 126.dp)
                    .padding(start = if (tight) 18.dp else 26.dp, end = if (tight) 18.dp else 26.dp, top = if (tight) 24.dp else 58.dp),
                contentAlignment = Alignment.TopCenter,
            ) {
                Text(
                    stringResource(reason.title),
                    color = PompColors.Ink,
                    textAlign = TextAlign.Center,
                    style = TextStyle(
                        fontSize = if (tight) 20.sp else 23.sp,
                        lineHeight = if (tight) 26.sp else 30.sp,
                        fontWeight = FontWeight.Bold,
                        lineBreak = LineBreak.Heading,
                    ),
                    modifier = Modifier.semantics { heading() },
                )
            }
            SamplePhone(
                reason = reason,
                time = time,
                arrived = { arrive.value },
                tight = tight,
                modifier = Modifier
                    .weight(1f)
                    .padding(start = if (tight) 14.dp else 16.dp, end = if (tight) 14.dp else 16.dp, top = if (tight) 22.dp else 52.dp),
            )
            Column(
                Modifier.fillMaxWidth().widthIn(max = 480.dp).padding(start = foot, end = foot, top = 6.dp, bottom = if (tight) 12.dp else 18.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                HskPrimaryButton(
                    text = stringResource(R.string.hsk_course_optin_enable).uppercase(),
                    onClick = onEnable,
                    modifier = Modifier.fillMaxWidth().testTag("optin-enable"),
                )
                QuietButton(stringResource(R.string.hsk_course_optin_not_now).uppercase(), onLater, "optin-later")
            }
        }
    }
}

/** A drawn phone: decoration for the eye, silent for the screen reader. */
@Composable
private fun SamplePhone(
    reason: OptinReason,
    time: String?,
    arrived: () -> Float,
    tight: Boolean,
    modifier: Modifier,
) {
    val dark = PompColors.IsDark
    val rim = if (dark) PompColors.Divider else Color(0xFFF6C6BD)
    val tile = if (dark) PompColors.CinnabarSoft else Color(0xFFFBDAD3)
    val wall = if (dark) listOf(PompColors.PaperRaised, PompColors.Paper) else listOf(Color(0xFFFFEDE8), Color(0xFFFFF6F0), PompColors.Paper)
    val edge = if (tight) 7.dp else 9.dp
    val shape = RoundedCornerShape(topStart = if (tight) 38.dp else 46.dp, topEnd = if (tight) 38.dp else 46.dp)
    val fall = with(LocalDensity.current) { 70.dp.toPx() }
    Box(
        modifier
            .widthIn(max = 400.dp)
            .fillMaxSize()
            .clearAndSetSemantics { }
            .graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }
            .drawWithContent {
                drawContent()
                // The phone fades out before the buttons begin.
                val end = size.height.coerceAtMost(400.dp.toPx())
                drawRect(
                    Brush.verticalGradient(0.72f to Color.Black, 0.97f to Color.Transparent, endY = end),
                    blendMode = BlendMode.DstIn,
                )
            }
            .heightIn(max = 400.dp),
        contentAlignment = Alignment.TopCenter,
    ) {
        Box(
            Modifier
                .fillMaxWidth()
                .height(400.dp)
                .clip(shape)
                .background(Brush.verticalGradient(wall))
                .border(edge, rim, shape)
                .padding(start = edge, end = edge, top = edge),
        ) {
            Column(
                Modifier
                    .wrapContentHeight(Alignment.Top, unbounded = true)
                    .padding(horizontal = if (tight) 10.dp else 14.dp)
                    .padding(top = if (tight) 14.dp else 18.dp),
            ) {
                Row(
                    Modifier
                        .fillMaxWidth()
                        .graphicsLayer {
                            alpha = arrived().coerceIn(0f, 1f)
                            translationY = (arrived() - 1f) * fall
                        }
                        .shadow(10.dp, RoundedCornerShape(20.dp), ambientColor = Color(0x40211D17), spotColor = Color(0x40211D17))
                        .background(if (dark) PompColors.Divider else Color.White, RoundedCornerShape(20.dp))
                        .padding(horizontal = 14.dp, vertical = 13.dp),
                    horizontalArrangement = Arrangement.spacedBy(11.dp),
                ) {
                    Box(Modifier.size(38.dp).clip(RoundedCornerShape(10.dp)).background(Color(0xFFE04A40))) {
                        Image(
                            painterResource(R.drawable.ic_launcher_foreground),
                            contentDescription = null,
                            modifier = Modifier.requiredSize(57.dp).align(Alignment.Center),
                        )
                    }
                    Column(Modifier.weight(1f)) {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text("HSK AI", color = PompColors.InkSecondary, fontSize = 12.sp, lineHeight = 16.sp)
                            Text(
                                time ?: stringResource(R.string.hsk_course_optin_now),
                                color = PompColors.InkSecondary, fontSize = 12.sp, lineHeight = 16.sp,
                            )
                        }
                        Text(
                            stringResource(reason.head),
                            color = PompColors.Ink, fontSize = 15.sp, lineHeight = 20.sp, fontWeight = FontWeight.Bold,
                        )
                        Text(
                            stringResource(reason.text),
                            color = PompColors.Ink, fontSize = 14.5.sp, lineHeight = 20.sp,
                        )
                    }
                }
                val gap = if (tight) 12.dp else 16.dp
                Column(
                    Modifier.padding(start = 10.dp, end = 10.dp, top = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(gap),
                ) {
                    repeat(4) {
                        Row(horizontalArrangement = Arrangement.spacedBy(gap)) {
                            repeat(3) {
                                Spacer(Modifier.weight(1f).aspectRatio(1f).background(tile, RoundedCornerShape(24)))
                            }
                        }
                    }
                }
            }
        }
    }
}

/** E12: the sheet on the course home. Outside or back is only "later"; the words are for good. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun OptinSheet(onEnable: () -> Unit, onNever: () -> Unit, onClose: () -> Unit) {
    AssistantModalBottomSheet(
        onDismissRequest = onClose,
        modifier = Modifier.testTag("optin-sheet"),
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = PompColors.Paper,
        showAssistant = false,
    ) {
        OptinSheetContent(onEnable, onNever)
    }
}

@Composable
internal fun OptinSheetContent(onEnable: () -> Unit, onNever: () -> Unit) {
    Column(
        Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).navigationBarsPadding()
            .padding(start = 24.dp, end = 24.dp, bottom = 14.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Image(
            painterResource(R.drawable.panda_pose_wave),
            contentDescription = null,
            modifier = Modifier.size(112.dp, 126.dp),
        )
        Text(
            stringResource(R.string.hsk_course_optin_sheet_title),
            color = PompColors.Ink,
            fontSize = 22.sp,
            lineHeight = 28.sp,
            fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 10.dp, bottom = 8.dp).semantics { heading() },
        )
        Text(
            stringResource(R.string.hsk_course_optin_sheet_text),
            color = PompColors.InkSecondary,
            fontSize = 16.sp,
            lineHeight = 22.sp,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(bottom = 18.dp),
        )
        HskPrimaryButton(
            text = stringResource(R.string.hsk_course_optin_enable),
            onClick = onEnable,
            modifier = Modifier.fillMaxWidth().testTag("optin-enable"),
        )
        QuietButton(stringResource(R.string.hsk_course_optin_sheet_never), onNever, "optin-never")
    }
}

@Composable
private fun QuietButton(text: String, onClick: () -> Unit, tag: String) {
    TextButton(onClick, Modifier.fillMaxWidth().heightIn(min = 48.dp).testTag(tag)) {
        Text(text, color = PompColors.CinnabarInk, fontSize = 15.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
    }
}

/** The banner of the course home while it is due; null when there is none. */
internal fun ReminderOptin.band(): (@Composable () -> Unit)? = banner?.let { due ->
    {
        key(due) {
            OptinBanner(animate = !seen(due), onEnable = { accept(due) }, onClose = { closeBanner(due) })
        }
    }
}

/** The ask that follows a lesson's last scene; [onDone] leaves the lesson. */
@Composable
internal fun LessonEndAsk(optin: ReminderOptin, ask: LessonAskDto, onDone: () -> Unit) {
    LaunchedEffect(ask.key) { optin.shown(ask.key) }
    LaunchedEffect(optin.finished) {
        if (optin.finished == ask.key) {
            optin.closed()
            onDone()
        }
    }
    OptinReasonScreen(
        reason = OptinReason.of(ask.reason) ?: return,
        time = ask.time,
        onEnable = { optin.accept(ask.key) },
        onLater = {
            optin.answer(ask.key, "later")
            onDone()
        },
    )
}

/**
 * The course home's part: the banner counts once it can be seen, the sheet
 * opens once nothing else is on the screen ([quiet]).
 */
@Composable
internal fun CourseHomeAsks(optin: ReminderOptin, quiet: Boolean) {
    val banner = optin.banner
    LaunchedEffect(banner, quiet) { if (banner != null && quiet) optin.shown(banner) }
    val due = optin.sheet
    LaunchedEffect(due, quiet) {
        if (due == null || !quiet) return@LaunchedEffect
        // The home itself is seen first.
        delay(SHEET_AFTER_MS)
        optin.openSheet(due)
    }
    val key = optin.openSheet ?: return
    OptinSheet(
        onEnable = { optin.accept(key) },
        onNever = { optin.answerSheet(key, "never") },
        onClose = { optin.answerSheet(key, "close") },
    )
}

private const val SHEET_AFTER_MS = 900L
