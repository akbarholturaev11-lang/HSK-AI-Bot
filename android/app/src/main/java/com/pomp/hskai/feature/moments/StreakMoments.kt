package com.pomp.hskai.feature.moments

import android.animation.ValueAnimator
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AcUnit
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.feature.onboarding.LiPanda
import com.pomp.hskai.feature.onboarding.LiPandaPose
import com.pomp.hskai.feature.studytime.LocalStudyTimeGate
import com.pomp.hskai.feature.studytime.StudyTimeGate
import com.pomp.hskai.feature.studytime.StudyTimeSheet
import com.pomp.hskai.feature.studytime.StudyTimes
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * What a moment needs from the app: the report call (the same
 * `/api/v3/android/preferences/study` request that saves the streak goal)
 * and the bot a shared moment links to.
 *
 * Reports run in [scope], which outlives the screen, so "shown" and "close"
 * still reach the server when the learner leaves at once.
 */
internal class StreakMomentEnvironment(
    private val scope: CoroutineScope,
    /** ALR-31: the study time on the same call; Settings uses it too. */
    val studyTime: StudyTimeGate = StudyTimeGate { null },
    private val reporter: suspend (key: String, action: String, streakTargetDays: Int?) -> Int?,
) {
    var botUsername by mutableStateOf<String?>(null)

    private var resting = false

    /** ALR-33: "later" on the way back; the course then opens without the next part's sheet. */
    fun rest() {
        resting = true
    }

    /** Whether the learner chose "later" at the end of the lesson that is being left; asked once. */
    fun takeRest(): Boolean = resting.also { resting = false }

    fun fire(key: String, action: String) {
        scope.launch {
            try {
                reporter(key, action, null)
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                // Best effort, as on the web: the server keeps the moment
                // pending and the next completion reports it again.
            }
        }
    }

    /** ALR-31: keeps the time the learner agreed to with the screen's own button. */
    fun keepTime(clock: String) {
        scope.launch {
            try {
                studyTime.send(StudyTimes.keep(clock))
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                // Best effort: an unsaved time stays unknown and is offered again.
            }
        }
    }

    /** True only when the server now holds exactly [days] as the streak goal. */
    suspend fun saveGoal(key: String, days: Int): Boolean = try {
        reporter(key, "goal", days) == days
    } catch (error: CancellationException) {
        throw error
    } catch (_: Exception) {
        false
    }
}

/**
 * The child marks its key on first frame. Re-reading that mark in its parent
 * on an unrelated recomposition would dismiss the open screen without a tap.
 * Check the ledger again only for a new offer or after leaving the idle home.
 */
@Composable
internal fun rememberHomeMomentHistory(key: String?, idle: Boolean): Set<String> =
    remember(key, idle) { MomentLedger.keys() }

internal val LocalStreakMoments = staticCompositionLocalOf<StreakMomentEnvironment?> { null }

@Composable
internal fun ProvideStreakMoments(environment: StreakMomentEnvironment, content: @Composable () -> Unit) {
    CompositionLocalProvider(
        LocalStreakMoments provides environment,
        LocalStudyTimeGate provides environment.studyTime,
        content = content,
    )
}

/* Duolingo's dark streak palette (owner 2026-12-15); only the bottom button
   keeps the brand cinnabar, through HskPrimaryButton. */
private val MomentBg = Color(0xFF131F24)
private val MomentStroke = Color(0xFF37464F)
private val MomentMuted = Color(0xFF52656D)
private val MomentInk = Color(0xFFF1F7FB)
private val MomentOrange = Color(0xFFFF9600)
private val MomentGold = Color(0xFFFFC800)
/** ALR-05: the ice of a day a freeze kept, as on the web (`.mo-dot.ice`). */
private val MomentIce = Color(0xFF1CB0F6)
private val MomentIceInk = Color(0xFF84D8FF)
/** ALR-33: a missed day that the lessons gave back (`.mo-dot.stk-back`). */
private val MomentReturned = Color(0xFFFFE3BD)
private val MomentReturnedInk = Color(0xFFC96F00)
private val MomentRed = Color(0xFFFF4B4B)
private val MomentHeat = Color(0xFFC8202F)
private val MomentPickBorder = Color(0xFF3F8EC0)
private val MomentPickFill = Color(0xFF1B2B33)
private val MomentPickInk = Color(0xFF49C0F8)
private val MomentSoft = Color(0xFFDCE6EC)
private val MomentGrey = Color(0xFFAFB8C1)
private val MomentError = Color(0xFFFF7A7A)

/** One rounded flame with a left tongue, the same path the web draws. */
private const val FLAME_BODY =
    "M50 108C27 108 12 92 12 70C12 55 19 43 26 33C28 30 32 31 33 34L36 42C39 29 46 18 55 9C57 7 60 7 62 9C76 24 88 44 88 70C88 92 73 108 50 108Z"
private const val FLAME_CORE =
    "M50 97C40 97 34 90 34 82C34 73 42 65 48 59C49 58 51 58 52 59C58 65 66 73 66 82C66 90 60 97 50 97Z"

internal data class FlameColors(val top: Color, val bottom: Color, val core: Color)

private val FlameLit = FlameColors(Color(0xFFFFD93B), Color(0xFFFFB800), Color(0xFFFFF0B3))
private val FlameDark = FlameColors(Color(0xFF2B3A42), Color(0xFF25333A), Color(0xFFFFC800))
private val FlameGhost = FlameColors(Color(0xFF5A3A2E), Color(0xFF3A2A25), Color(0xFF5A3A2E))
private val FlameLeft = FlameColors(Color(0xFFC45BFF), Color(0xFFFF9A3C), Color(0xFFF4C9A0))
private val FlameRight = FlameColors(Color(0xFFFF7A00), Color(0xFFFF9600), Color(0xFFFFC800))
internal val FlameByGoal = mapOf(
    7 to FlameColors(Color(0xFFFFC800), Color(0xFFFF9600), Color(0xFFFFE99A)),
    14 to FlameColors(Color(0xFFFF9F1A), Color(0xFFFF6B2C), Color(0xFFFFD19A)),
    30 to FlameColors(Color(0xFFFF4B5C), Color(0xFFFF8A00), Color(0xFFFFB27A)),
    50 to FlameColors(Color(0xFFE0408A), Color(0xFFFF4B4B), Color(0xFFFFB4C2)),
    // The streak journey: the same colours as `FLAMES` in course-moments.js.
    75 to FlameColors(Color(0xFF8E5BFF), Color(0xFFE0408A), Color(0xFFEBCBFF)),
    100 to FlameColors(Color(0xFF3E9BFF), Color(0xFF8E5BFF), Color(0xFFD3E6FF)),
    150 to FlameColors(Color(0xFF17C3B2), Color(0xFF3E9BFF), Color(0xFFCFF7F2)),
    200 to FlameColors(Color(0xFF63D471), Color(0xFF17B3A0), Color(0xFFE2FBE4)),
    250 to FlameColors(Color(0xFFFF5FA2), Color(0xFF8E5BFF), Color(0xFFFFD9EA)),
    300 to FlameColors(Color(0xFFFFB020), Color(0xFFE0408A), Color(0xFFFFEBC2)),
    365 to FlameColors(Color(0xFFFFE27A), Color(0xFFFF9A1F), Color(0xFFFFFFFF)),
)
private val HeatByGoal = mapOf(7 to 0.15f, 14 to 0.35f, 30 to 0.6f, 50 to 0.9f)
private val ScaleByGoal = mapOf(7 to 0.84f, 14 to 0.94f, 30 to 1.04f, 50 to 1.14f)

private fun lineRes(line: MomentLine): Int = when (line) {
    MomentLine.FIRST -> R.string.moments_line_first
    MomentLine.RESTART -> R.string.moments_line_restart
    MomentLine.COMEBACK -> R.string.moments_line_comeback
    MomentLine.D2 -> R.string.moments_line_d2
    MomentLine.D0 -> R.string.moments_line_d0
    MomentLine.D1 -> R.string.moments_line_d1
    MomentLine.D2B -> R.string.moments_line_d2b
    MomentLine.D3 -> R.string.moments_line_d3
    MomentLine.REACHED -> R.string.moments_line_reached
    MomentLine.RECORD -> R.string.moments_line_record
    MomentLine.FREEZE -> R.string.moments_line_freeze
}

internal fun dayLabelRes(n: Int): Int = when (StreakMoments.dayForm(n)) {
    DayForm.ONE -> R.string.hsk_course_streak_display_one
    DayForm.FEW -> R.string.hsk_course_streak_display_few
    DayForm.MANY -> R.string.hsk_course_streak_display_many
}

internal fun motionEnabled(): Boolean =
    Build.VERSION.SDK_INT < 26 || ValueAnimator.areAnimatorsEnabled()

/**
 * The full-screen streak moment, drawn in place of the ordinary flame screen:
 * the ignition (swipe up to light the flame, then the goal) on a streak's
 * first day, and the same layout, already lit, on every later day.
 */
@Composable
internal fun StreakMomentScreen(
    moment: StreakMoment,
    onDone: () -> Unit,
    modifier: Modifier = Modifier,
    /** ALR-33: "later" on the way back leaves without the next part's sheet; by default it is [onDone]. */
    onLater: () -> Unit = onDone,
) {
    // The way back follows the day's own moment in the same place.
    var current by remember(moment) { mutableStateOf(moment) }
    val next: () -> Unit = { current.after?.let { current = it } ?: onDone() }
    if (current.kind == StreakMoment.Kind.EARNBACK) EarnbackScene(current, onStudy = onDone, onLater = onLater, modifier = modifier)
    else OneMomentScreen(current, onDone = next, modifier = modifier)
}

@Composable
private fun OneMomentScreen(
    moment: StreakMoment,
    onDone: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val environment = LocalStreakMoments.current
    var goalStep by remember(moment) { mutableStateOf(false) }
    // ALR-31: tomorrow's time on the button, and whether the learner chose it.
    val asksTime = moment.studyTime != null && environment != null
    var clock by remember(moment) { mutableStateOf(moment.studyTime?.time) }
    var picked by remember(moment) { mutableStateOf(false) }
    var choosing by remember(moment) { mutableStateOf(false) }
    var kept by remember(moment) { mutableIntStateOf(0) }
    var heat by remember(moment) { mutableFloatStateOf(0f) }
    val heatShown by animateFloatAsState(heat, tween(500), label = "moment-heat")

    LaunchedEffect(moment.key) {
        val key = moment.key ?: return@LaunchedEffect
        MomentLedger.mark(key)
        environment?.fire(key, "shown")
    }

    // ALR-29: a lit moment (every later day, a freeze, a goal, a record) is
    // hybrid on white; the ignition and the goal step keep the dark layout.
    val hybrid = !moment.isIgnite && !goalStep
    Box(
        modifier = modifier
            .fillMaxSize()
            .background(if (hybrid) Color.White else MomentBg),
    ) {
        if (!hybrid) Box(
            modifier = Modifier
                .fillMaxSize()
                .alpha(heatShown)
                .background(Brush.verticalGradient(0f to MomentHeat, 0.46f to MomentHeat.copy(alpha = 0f))),
        )
        val finishLit = {
            clock?.takeIf { asksTime && !picked }?.let { environment?.keepTime(it) }
            when {
                moment.key == null -> onDone()
                moment.askGoal -> goalStep = true
                else -> {
                    environment?.fire(moment.key, "close")
                    onDone()
                }
            }
        }
        if (goalStep && moment.key != null) {
            GoalScene(
                moment = moment,
                momentKey = moment.key,
                onHeat = { heat = it },
                onDone = onDone,
            )
        } else if (moment.kind == StreakMoment.Kind.EARNBACK_DONE) {
            WonBackScene(moment = moment, onFinish = finishLit)
        } else if (moment.kind == StreakMoment.Kind.GOAL_REACHED && moment.journey) {
            RenewScene(moment = moment, onFinish = finishLit)
        } else if (hybrid) {
            HybridLitScene(moment = moment, onFinish = finishLit)
        } else {
            BoxWithConstraints(Modifier.fillMaxSize().systemBarsPadding()) {
                IgniteScene(
                    moment = moment,
                    asksTime = asksTime,
                    clock = clock.takeIf { asksTime },
                    kept = kept,
                    room = maxHeight,
                    onOtherTime = { choosing = true },
                    onFinish = finishLit,
                )
            }
        }
    }
    if (choosing) {
        StudyTimeSheet(
            place = StudyTimes.STREAK,
            selected = if (picked && clock != null) clock else StudyTimes.nearest(clock),
            onSaved = { state ->
                picked = true
                clock = if (state.mode == "fixed") StudyTimes.clock(state.time) else null
                choosing = false
                kept++
            },
            onDismiss = { choosing = false },
            dark = true,
        )
    }
}

@Composable
private fun IgniteScene(
    moment: StreakMoment,
    asksTime: Boolean,
    clock: String?,
    /** Counts the choices kept in the sheet; each one lands on the button. */
    kept: Int,
    room: Dp,
    onOtherTime: () -> Unit,
    onFinish: () -> Unit,
) {
    val environment = LocalStreakMoments.current
    val context = LocalContext.current
    val haptics = LocalHapticFeedback.current
    val cues = rememberHskCues()
    val density = LocalDensity.current
    val motion = remember { motionEnabled() }
    val scope = rememberCoroutineScope()

    val momentLine = StreakMoments.line(moment)
    val line = if (momentLine == MomentLine.RECORD) {
        stringResource(R.string.moments_line_record, moment.to)
    } else {
        stringResource(lineRes(momentLine))
    }
    val label = stringResource(dayLabelRes(moment.to))
    val swipeText = stringResource(R.string.moments_swipe)
    val ctaText = stringResource(
        when {
            moment.kind == StreakMoment.Kind.GOAL_REACHED && moment.askGoal -> R.string.moments_next_goal
            StreakMoments.saysTomorrow(moment) -> R.string.moments_tomorrow
            else -> R.string.moments_back
        },
    )
    val landing = remember(moment) { Animatable(1f) }
    val turn = remember(moment) { Animatable(0f) }
    LaunchedEffect(kept) {
        if (kept == 0 || !motion) return@LaunchedEffect
        launch {
            turn.snapTo(0f)
            turn.animateTo(360f, tween(600))
        }
        landing.snapTo(.94f)
        landing.animateTo(1f, keyframes { durationMillis = 450; 1.05f at 200 })
    }
    val timeText = clock?.let { stringResource(R.string.hsk_course_study_time_cta).replace("{time}", it) }
    val shareText = if (moment.isIgnite) {
        stringResource(R.string.moments_share_text)
    } else {
        stringResource(R.string.moments_share_day, moment.to, label)
    }
    val weekLabels = stringArrayResource(R.array.profile_week_days)

    var lit by remember(moment) { mutableStateOf(!moment.isIgnite) }
    var firing by remember(moment) { mutableStateOf(false) }
    var rolled by remember(moment) { mutableStateOf(false) }
    var labelIn by remember(moment) { mutableStateOf(false) }
    var pandaIn by remember(moment) { mutableStateOf(false) }
    var bubbleIn by remember(moment) { mutableStateOf(false) }
    var typed by remember(moment) { mutableIntStateOf(0) }
    var weekIn by remember(moment) { mutableStateOf(false) }
    var todayOn by remember(moment) { mutableStateOf(false) }
    var ready by remember(moment) { mutableStateOf(false) }
    var drag by remember(moment) { mutableFloatStateOf(0f) }

    BackHandler {
        // Like any reward, the moment is left only through its own button.
        if (ready) onFinish()
    }

    val spark = remember(moment) { Animatable(0f) }
    fun ignite() {
        if (lit || firing) return
        firing = true
        cues.play(HskMoment.KINDLE)
        scope.launch {
            if (motion) spark.animateTo(1f, tween(380))
            lit = true
            firing = false
        }
    }

    LaunchedEffect(lit) {
        if (!lit) return@LaunchedEffect
        cues.play(HskMoment.BLAZE)
        if (!motion) {
            rolled = true; labelIn = true; pandaIn = true; bubbleIn = true
            typed = line.length; weekIn = true; todayOn = true; ready = true
            return@LaunchedEffect
        }
        delay(450); rolled = true
        delay(200); labelIn = true
        delay(300); pandaIn = true
        haptics.performHapticFeedback(HapticFeedbackType.TextHandleMove)
        delay(420); bubbleIn = true
        for (index in 1..line.length) {
            typed = index
            delay(StreakMoments.TYPE_MS)
        }
        delay(200); weekIn = true
        delay(300); todayOn = true
        cues.play(HskMoment.TODAY)
        delay(450); ready = true
    }

    val swipePx = with(density) { StreakMoments.SWIPE_DP.dp.toPx() }
    val heroRest = if (lit) 0.dp else 130.dp + with(density) { drag.coerceIn(-44.dp.toPx(), 0f).toDp() }
    val heroY by animateDpAsState(heroRest, spring(dampingRatio = 0.6f, stiffness = 260f), label = "moment-hero")

    // ALR-31: on a small phone, or with a large font, the lit flame gives its room to the words.
    val needed = StreakMoments.litHeight(density.fontScale, asksTime)
    val tight = lit && room.value < needed
    val heroScale = if (tight) StreakMoments.flameScale(room.value, needed) else 1f
    val scroll = rememberScrollState()
    LaunchedEffect(weekIn) {
        // What still does not fit scrolls instead of being squeezed: the week is what the learner came for.
        if (weekIn) if (motion) scroll.animateScrollTo(scroll.maxValue) else scroll.scrollTo(scroll.maxValue)
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .systemBarsPadding()
            .padding(horizontal = 20.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Column(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .then(if (lit) Modifier.verticalScroll(scroll) else Modifier)
                .pointerInput(lit) {
                    if (lit) return@pointerInput
                    var total = 0f
                    detectVerticalDragGestures(
                        onDragStart = { total = 0f },
                        onDragEnd = {
                            drag = 0f
                            if (total <= -swipePx) ignite()
                        },
                        onDragCancel = { drag = 0f },
                    ) { change, amount ->
                        change.consume()
                        total += amount
                        drag = total
                    }
                },
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Spacer(Modifier.height(if (tight) 8.dp else 18.dp))
            SpeechBubble(
                text = line.take(typed),
                visible = bubbleIn,
            )
            Box(
                modifier = Modifier
                    .padding(top = 14.dp)
                    .height(196.dp * heroScale)
                    .wrapContentHeight(Alignment.Top, unbounded = true)
                    .size(width = 210.dp, height = 196.dp)
                    .graphicsLayer {
                        translationY = heroY.toPx()
                        scaleX = heroScale
                        scaleY = heroScale
                        transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0.5f, 0f)
                    }
                    .then(
                        if (lit) Modifier else Modifier
                            .semantics { contentDescription = swipeText }
                            .clickable(role = Role.Button, onClickLabel = swipeText) { ignite() },
                    ),
            ) {
                HeroFlame(lit = lit, motion = motion)
                if (firing) {
                    Box(
                        modifier = Modifier
                            .align(Alignment.BottomCenter)
                            .size(width = 12.dp, height = 56.dp)
                            .graphicsLayer {
                                translationY = (140.dp.toPx()) - spark.value * 200.dp.toPx()
                                alpha = if (spark.value < 0.2f) spark.value * 5f else 1f - spark.value
                            }
                            .clip(RoundedCornerShape(8.dp))
                            .background(Brush.verticalGradient(listOf(Color(0xFFFFF3B0), MomentGold, MomentOrange.copy(alpha = 0f)))),
                    )
                }
                ArrivingPanda(
                    visible = pandaIn,
                    motion = motion,
                    modifier = Modifier
                        .align(Alignment.BottomEnd)
                        .offset(x = 8.dp, y = 4.dp)
                        .size(width = 112.dp, height = 118.dp),
                )
            }
            if (!lit) {
                // `.mo-hint`: 215 below the hero box, which waits 130 lower. A short
                // screen narrows the gap, so the words never leave it.
                Spacer(Modifier.weight(1f, fill = false).height(215.dp))
                Text(
                    text = swipeText,
                    color = MomentInk,
                    fontSize = 19.sp,
                    fontWeight = FontWeight.ExtraBold,
                    textAlign = TextAlign.Center,
                )
                Chevron(motion = motion)
            } else {
                RollingCount(from = moment.from, to = moment.to, rolled = rolled)
                Text(
                    text = label,
                    color = MomentOrange,
                    fontSize = 22.sp,
                    fontWeight = FontWeight.ExtraBold,
                    modifier = Modifier
                        .alpha(if (labelIn) 1f else 0f)
                        .semantics { liveRegion = LiveRegionMode.Polite },
                )
                if (moment.xp > 0) {
                    // ALR-18: the goal XP the server credited today.
                    Text(
                        text = "+${moment.xp} XP",
                        color = MomentGold,
                        fontSize = 34.sp,
                        fontWeight = FontWeight.Black,
                        modifier = Modifier
                            .alpha(if (labelIn) 1f else 0f)
                            .testTag("moment-goal-xp"),
                    )
                }
                if (moment.freezeEarned) {
                    // ALR-05: the freeze this completion earned (a 7-day run).
                    Text(
                        text = stringResource(R.string.moments_freeze_earned),
                        color = MomentIceInk,
                        fontSize = 24.sp,
                        fontWeight = FontWeight.Black,
                        modifier = Modifier
                            .alpha(if (labelIn) 1f else 0f)
                            .testTag("moment-freeze-earned"),
                    )
                }
                MomentWeek(
                    moment = moment,
                    labels = weekLabels.toList(),
                    visible = weekIn,
                    todayOn = todayOn,
                    modifier = Modifier.padding(top = if (tight) 12.dp else 26.dp),
                )
            }
        }
        if (lit && asksTime) {
            OtherTimeButton(enabled = ready, turn = { turn.value }, onClick = onOtherTime)
        }
        if (lit) Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(bottom = 16.dp)
                .alpha(if (ready) 1f else 0f),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            val shareUrl = StreakMoments.shareUrl(environment?.botUsername)
            Box(
                modifier = Modifier
                    .size(width = 56.dp, height = 52.dp)
                    .clip(RoundedCornerShape(16.dp))
                    .border(2.dp, MomentStroke, RoundedCornerShape(16.dp))
                    .clickable(enabled = ready, role = Role.Button) {
                        haptics.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                        shareMoment(context, shareText, shareUrl)
                    },
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = Icons.Filled.Share,
                    contentDescription = stringResource(R.string.moments_share),
                    tint = MomentGrey,
                )
            }
            Spacer(Modifier.width(12.dp))
            HskPrimaryButton(
                text = (timeText ?: ctaText).uppercase(),
                onClick = { if (ready) onFinish() },
                enabled = ready,
                modifier = Modifier.weight(1f).graphicsLayer {
                    scaleX = landing.value
                    scaleY = landing.value
                },
            )
        }
    }
}

/** ALR-31: «Boshqa vaqt», a small text button above the screen's own one. */
@Composable
private fun OtherTimeButton(enabled: Boolean, turn: () -> Float, onClick: () -> Unit) {
    TextButton(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.alpha(if (enabled) 1f else 0f).testTag("moment-other-time"),
    ) {
        Icon(
            Icons.Filled.Schedule, contentDescription = null, tint = MomentGrey,
            modifier = Modifier.size(18.dp).graphicsLayer { rotationZ = turn() },
        )
        Spacer(Modifier.width(7.dp))
        Text(
            text = stringResource(R.string.hsk_course_study_time_other),
            color = MomentGrey,
            fontSize = 15.sp,
            fontWeight = FontWeight.Bold,
        )
    }
}

/**
 * ALR-29: a lit streak moment in the hybrid layout, the same sequence as the
 * web's `playLit`: the count rolls, the label, the Panda's short line, the
 * week and today's dot, then share and the button. Reduced motion shows it
 * at once. The canonical Panda jumps onto its pedestal with the rays.
 */
@Composable
private fun HybridLitScene(moment: StreakMoment, onFinish: () -> Unit) {
    val cues = rememberHskCues()
    val motion = remember { motionEnabled() }
    val look = HybridLooks.streak(moment.kind)

    val momentLine = StreakMoments.line(moment)
    val line = if (momentLine == MomentLine.RECORD) {
        stringResource(R.string.moments_line_record, moment.to)
    } else {
        stringResource(lineRes(momentLine))
    }
    val label = stringResource(dayLabelRes(moment.to))
    val ctaText = stringResource(
        when {
            moment.kind == StreakMoment.Kind.GOAL_REACHED && moment.askGoal -> R.string.moments_next_goal
            StreakMoments.saysTomorrow(moment) -> R.string.moments_tomorrow
            else -> R.string.moments_back
        },
    )
    val shareText = stringResource(R.string.moments_share_day, moment.to, label)
    val weekLabels = stringArrayResource(R.array.profile_week_days)

    var rolled by remember(moment) { mutableStateOf(false) }
    var labelIn by remember(moment) { mutableStateOf(false) }
    var lineIn by remember(moment) { mutableStateOf(false) }
    var weekIn by remember(moment) { mutableStateOf(false) }
    var todayOn by remember(moment) { mutableStateOf(false) }
    var ready by remember(moment) { mutableStateOf(false) }

    BackHandler {
        // Like any reward, the moment is left only through its own button.
        if (ready) onFinish()
    }

    LaunchedEffect(moment) {
        cues.play(HskMoment.BLAZE)
        if (!motion) {
            rolled = true; labelIn = true; lineIn = true; weekIn = true; todayOn = true; ready = true
            return@LaunchedEffect
        }
        delay(450); rolled = true
        delay(200); labelIn = true
        delay(170); lineIn = true
        delay(180); weekIn = true
        delay(300); todayOn = true
        cues.play(HskMoment.TODAY)
        delay(350); ready = true
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .navigationBarsPadding(),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        StoryHero(
            pal = look.pal,
            scene = look.scene,
            cue = moment.key ?: "streak-${moment.to}",
            motionOff = !motion,
            toWhite = true,
            pandaBottom = 28.dp,
            modifier = Modifier
                .fillMaxWidth()
                .fillMaxHeight(0.44f),
        )
        Column(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            RollingCount(
                from = moment.from,
                to = moment.to,
                rolled = rolled,
                color = look.pal.ink,
                muted = HybridLooks.Faded,
                rowHeight = 74,
            )
            Text(
                text = label,
                color = HybridLooks.Ink,
                fontSize = 22.sp,
                fontWeight = FontWeight.ExtraBold,
                modifier = Modifier
                    .alpha(if (labelIn) 1f else 0f)
                    .semantics { liveRegion = LiveRegionMode.Polite },
            )
            if (moment.xp > 0) {
                // ALR-18: the goal XP the server credited today.
                Text(
                    text = "+${moment.xp} XP",
                    color = look.pal.ink,
                    fontSize = 30.sp,
                    fontWeight = FontWeight.Black,
                    modifier = Modifier
                        .alpha(if (labelIn) 1f else 0f)
                        .testTag("moment-goal-xp"),
                )
            }
            if (moment.freezeEarned) {
                // ALR-05: the freeze this completion earned (a 7-day run).
                Text(
                    text = stringResource(R.string.moments_freeze_earned),
                    color = StoryLook.ICE.ink,
                    fontSize = 22.sp,
                    fontWeight = FontWeight.Black,
                    modifier = Modifier
                        .alpha(if (labelIn) 1f else 0f)
                        .testTag("moment-freeze-earned"),
                )
            }
            Text(
                text = line,
                color = HybridLooks.InkSoft,
                fontSize = 16.sp,
                fontWeight = FontWeight.Medium,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .padding(top = 6.dp)
                    .alpha(if (lineIn) 1f else 0f)
                    .testTag("moment-line"),
            )
            MomentWeek(
                moment = moment,
                labels = weekLabels.toList(),
                visible = weekIn,
                todayOn = todayOn,
                modifier = Modifier.padding(top = 18.dp),
                labelColor = HybridLooks.Muted,
                todayColor = look.pal.ink,
                emptyColor = HybridLooks.Empty,
            )
        }
        MomentFooter(ready, ctaText, shareText, onFinish)
    }
}

/** Share and the one button of a lit moment; both wait until the moment has been shown. */
@Composable
internal fun MomentFooter(ready: Boolean, ctaText: String, shareText: String, onFinish: () -> Unit) {
    val environment = LocalStreakMoments.current
    val context = LocalContext.current
    val haptics = LocalHapticFeedback.current
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(start = 20.dp, end = 20.dp, bottom = 16.dp)
            .alpha(if (ready) 1f else 0f),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val shareUrl = StreakMoments.shareUrl(environment?.botUsername)
        Box(
            modifier = Modifier
                .size(width = 56.dp, height = 52.dp)
                .clip(RoundedCornerShape(16.dp))
                .background(Color.White)
                .border(2.dp, HybridLooks.Stroke, RoundedCornerShape(16.dp))
                .clickable(enabled = ready, role = Role.Button) {
                    haptics.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                    shareMoment(context, shareText, shareUrl)
                },
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = Icons.Filled.Share,
                contentDescription = stringResource(R.string.moments_share),
                tint = HybridLooks.ShareInk,
            )
        }
        Spacer(Modifier.width(12.dp))
        HskPrimaryButton(
            text = ctaText.uppercase(),
            onClick = { if (ready) onFinish() },
            enabled = ready,
            modifier = Modifier.weight(1f),
        )
    }
}

/** The dark flame that waits for the swipe, then the lit one popping in. */
@Composable
private fun HeroFlame(lit: Boolean, motion: Boolean) {
    val pop by animateFloatAsState(
        targetValue = if (lit) 1f else 0.3f,
        animationSpec = if (motion) spring(dampingRatio = 0.45f, stiffness = 320f) else tween(0),
        label = "moment-flame-pop",
    )
    val pulse = if (!lit && motion) {
        rememberInfiniteTransition(label = "moment-ember").animateFloat(
            initialValue = 0.92f,
            targetValue = 1.06f,
            animationSpec = infiniteRepeatable(tween(800, easing = LinearEasing), RepeatMode.Reverse),
            label = "moment-ember-pulse",
        ).value
    } else {
        1f
    }
    Box(modifier = Modifier.fillMaxSize()) {
        if (!lit) {
            Box(
                modifier = Modifier
                    .align(Alignment.Center)
                    .offset(y = 20.dp)
                    .size(120.dp)
                    .graphicsLayer { scaleX = pulse; scaleY = pulse }
                    .background(
                        Brush.radialGradient(listOf(MomentGold.copy(alpha = 0.42f), MomentGold.copy(alpha = 0f))),
                        CircleShape,
                    ),
            )
            MomentFlame(
                colors = FlameDark,
                corePulse = pulse,
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .padding(bottom = 6.dp)
                    .size(width = 150.dp, height = 168.dp),
            )
        } else {
            MomentFlame(
                colors = FlameLit,
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .padding(bottom = 6.dp)
                    .size(width = 150.dp, height = 168.dp)
                    .graphicsLayer {
                        scaleX = pop
                        scaleY = pop
                        transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0.5f, 0.92f)
                    },
            )
        }
    }
}

@Composable
internal fun MomentFlame(
    colors: FlameColors,
    modifier: Modifier = Modifier,
    corePulse: Float = 1f,
    /** The flame stands on the ground; a flame in a row of a list does not. */
    shadow: Boolean = true,
    /** A white edge keeps the flame apart from a sky of its own colour. */
    edge: Color? = null,
) {
    val body = remember { PathParser().parsePathString(FLAME_BODY).toPath() }
    val core = remember { PathParser().parsePathString(FLAME_CORE).toPath() }
    Canvas(modifier = modifier) {
        val sx = size.width / 100f
        val sy = size.height / 118f
        withTransform({
            scale(scaleX = sx, scaleY = sy, pivot = Offset.Zero)
            translate(left = 0f, top = 4f)
        }) {
            if (shadow) drawOval(
                color = Color.Black.copy(alpha = 0.28f),
                topLeft = Offset(20f, 103f),
                size = Size(60f, 12f),
            )
            if (edge != null) drawPath(body, edge, style = Stroke(width = 5f, join = StrokeJoin.Round))
            drawPath(body, Brush.verticalGradient(listOf(colors.top, colors.bottom), startY = 7f, endY = 108f))
            scale(scale = corePulse, pivot = Offset(50f, 94f)) {
                drawPath(core, colors.core)
            }
        }
    }
}

/** The panda arrives with a spring and a small poof, then speaks. */
@Composable
private fun ArrivingPanda(visible: Boolean, motion: Boolean, modifier: Modifier = Modifier) {
    val progress = remember { Animatable(0f) }
    val poof = remember { Animatable(0f) }
    LaunchedEffect(visible) {
        if (!visible) return@LaunchedEffect
        if (!motion) {
            progress.snapTo(1f)
            return@LaunchedEffect
        }
        launch { poof.animateTo(1f, tween(600)) }
        progress.animateTo(1f, spring(dampingRatio = 0.5f, stiffness = 220f))
    }
    Box(modifier = modifier) {
        if (visible && motion && poof.value < 1f) {
            Canvas(modifier = Modifier.fillMaxSize()) {
                val alpha = (0.95f * (1f - poof.value)).coerceIn(0f, 1f)
                val grow = 0.2f + 1.4f * poof.value
                listOf(
                    Triple(30f, 40f, 44f), Triple(58f, 22f, 38f), Triple(64f, 58f, 34f),
                    Triple(18f, 64f, 30f), Triple(44f, 70f, 40f),
                ).forEach { (x, y, d) ->
                    drawCircle(
                        color = Color.White.copy(alpha = alpha),
                        radius = d.dp.toPx() / 2f * grow,
                        center = Offset((x + d / 2f).dp.toPx(), (y + d / 2f).dp.toPx()),
                    )
                }
            }
        }
        LiPanda(
            pose = LiPandaPose.Cheer,
            reactionKey = if (visible) "moment" else null,
            modifier = Modifier
                .fillMaxSize()
                .graphicsLayer {
                    val p = progress.value
                    alpha = p.coerceIn(0f, 1f)
                    val s = 0.45f + 0.55f * p
                    scaleX = s
                    scaleY = s
                    translationX = (1f - p) * 46.dp.toPx()
                    translationY = (1f - p) * 40.dp.toPx()
                    rotationZ = (1f - p) * -10f
                },
        )
    }
}

@Composable
private fun SpeechBubble(text: String, visible: Boolean) {
    val shown by animateFloatAsState(if (visible) 1f else 0f, spring(dampingRatio = 0.55f), label = "moment-bubble")
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .widthIn(max = 350.dp)
            .heightIn(min = 64.dp)
            .graphicsLayer {
                alpha = shown.coerceIn(0f, 1f)
                val s = 0.85f + 0.15f * shown
                scaleX = s
                scaleY = s
                transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0.5f, 1f)
            },
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
                .background(MomentBg, RoundedCornerShape(16.dp))
                .border(2.dp, MomentStroke, RoundedCornerShape(16.dp))
                .padding(horizontal = 16.dp, vertical = 12.dp)
                .semantics { liveRegion = LiveRegionMode.Polite },
        ) {
            Text(text = text, color = MomentInk, fontSize = 16.sp, lineHeight = 22.sp)
        }
        // The tail, pointing down at the panda (`.mo-bubble::after`).
        Canvas(
            modifier = Modifier
                .align(Alignment.BottomStart)
                .fillMaxWidth()
                .height(10.dp)
                .offset(y = 8.dp),
        ) {
            val x = size.width * 0.62f
            val w = 9.dp.toPx()
            val h = 9.dp.toPx()
            val tail = Path().apply {
                moveTo(x - w, -2.dp.toPx())
                lineTo(x, h)
                lineTo(x + w, -2.dp.toPx())
                close()
            }
            drawPath(tail, MomentBg)
            val edge = Path().apply {
                moveTo(x - w, 0f)
                lineTo(x, h)
                lineTo(x + w, 0f)
            }
            drawPath(edge, MomentStroke, style = Stroke(width = 2.dp.toPx()))
        }
    }
}

@Composable
private fun Chevron(motion: Boolean) {
    val shift = if (motion) {
        rememberInfiniteTransition(label = "moment-chevron").animateFloat(
            initialValue = 5f,
            targetValue = -5f,
            animationSpec = infiniteRepeatable(tween(650), RepeatMode.Reverse),
            label = "moment-chevron-shift",
        ).value
    } else {
        0f
    }
    Icon(
        imageVector = Icons.Filled.KeyboardArrowUp,
        contentDescription = null,
        tint = MomentGold,
        modifier = Modifier
            .padding(top = 10.dp)
            .size(30.dp)
            .graphicsLayer { translationY = shift.dp.toPx() },
    )
}

/** `.mo-count`: the old count rolls up and the new one takes its place. */
@Composable
internal fun RollingCount(
    from: Int,
    to: Int,
    rolled: Boolean,
    color: Color = MomentOrange,
    muted: Color = MomentMuted,
    rowHeight: Int = 84,
) {
    val shift by animateDpAsState(
        targetValue = if (rolled) (-rowHeight).dp else 0.dp,
        animationSpec = spring(dampingRatio = 0.55f, stiffness = 300f),
        label = "moment-count",
    )
    Box(
        modifier = Modifier
            .padding(top = 6.dp)
            .height(rowHeight.dp)
            .clipToBounds(),
    ) {
        // Both rows keep their full height inside the clipped box: bounded to
        // the box, the second row (today's count) measured to zero height and
        // the roll showed nothing.
        Column(modifier = Modifier.wrapContentHeight(Alignment.Top, unbounded = true).offset(y = shift)) {
            listOf(from to muted, to to color).forEach { (value, tint) ->
                Box(modifier = Modifier.height(rowHeight.dp), contentAlignment = Alignment.Center) {
                    Text(
                        text = "$value",
                        color = tint,
                        fontSize = (rowHeight - 4).sp,
                        lineHeight = rowHeight.sp,
                        fontWeight = FontWeight.Black,
                    )
                }
            }
        }
    }
}

/** The check-circle week: real dates from the server, today ticked last. */
@Composable
internal fun MomentWeek(
    moment: StreakMoment,
    labels: List<String>,
    visible: Boolean,
    todayOn: Boolean,
    modifier: Modifier = Modifier,
    labelColor: Color = MomentMuted,
    todayColor: Color = MomentOrange,
    emptyColor: Color = MomentStroke,
    /** ALR-33: how many of the returned days are ticked already. */
    returnedOn: Int = 0,
) {
    val week = moment.week
    val returned = week.dates.filter { it in moment.returned }
    // Seven 34 dp circles 8 dp apart; a 320 dp phone narrows the gaps, not the last circle.
    Row(
        modifier = modifier.widthIn(max = 286.dp).fillMaxWidth().alpha(if (visible) 1f else 0f),
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        for (index in 0 until 7) {
            val today = index == week.todayIndex
            val studied = week.fromServer && !today && week.activeDates.contains(week.dates.getOrNull(index))
            val on = studied || (today && todayOn)
            // ALR-05: a past day a freeze or a repair kept, from the server's dates only.
            val back = returned.indexOf(week.dates.getOrNull(index)).takeIf { it >= 0 && !studied && !today }
            val frozen = week.fromServer && !today && !studied && back == null &&
                week.dates.getOrNull(index) in moment.iceDays
            val pop by animateFloatAsState(
                targetValue = if (today && todayOn) 1f else if (today) 0.4f else 1f,
                animationSpec = spring(dampingRatio = 0.4f, stiffness = 400f),
                label = "moment-day-$index",
            )
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Text(
                    text = labels.getOrNull(index).orEmpty(),
                    color = if (today) todayColor else labelColor,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Bold,
                )
                Box(
                    modifier = Modifier
                        .size(34.dp)
                        .graphicsLayer {
                            val s = if (today && todayOn) pop else 1f
                            scaleX = s
                            scaleY = s
                        }
                        .background(
                            when {
                                on -> MomentOrange
                                back != null && back < returnedOn -> MomentReturned
                                frozen -> MomentIce
                                else -> emptyColor
                            },
                            CircleShape,
                        )
                        .then(
                            if (back != null && back < returnedOn) Modifier.border(2.5.dp, MomentOrange, CircleShape) else Modifier,
                        )
                        .testTag(if (frozen) "moment-day-ice-$index" else if (back != null) "moment-day-back-$index" else "moment-day-$index"),
                    contentAlignment = Alignment.Center,
                ) {
                    if (on) {
                        Icon(
                            imageVector = Icons.Filled.Check,
                            contentDescription = null,
                            tint = Color.White,
                            modifier = Modifier.size(18.dp),
                        )
                    } else if (back != null && back < returnedOn) {
                        Icon(Icons.Filled.Check, contentDescription = null, tint = MomentReturnedInk, modifier = Modifier.size(18.dp))
                    } else if (frozen) {
                        Icon(
                            imageVector = Icons.Filled.AcUnit,
                            contentDescription = null,
                            tint = Color.White,
                            modifier = Modifier.size(18.dp),
                        )
                    }
                }
            }
        }
    }
}

/**
 * The streak goal: three flames that grow and redden with the choice, four
 * cards with the server's XP for each goal, and a button that stays off until
 * a choice is made. "Later" appears only after a save fails.
 */
@Composable
private fun GoalScene(
    moment: StreakMoment,
    momentKey: String,
    onHeat: (Float) -> Unit,
    onDone: () -> Unit,
) {
    val environment = LocalStreakMoments.current
    val haptics = LocalHapticFeedback.current
    val cues = rememberHskCues()
    val motion = remember { motionEnabled() }
    val scope = rememberCoroutineScope()
    var selected by remember(moment) { mutableIntStateOf(moment.goalCurrent ?: 0) }
    var saving by remember(moment) { mutableStateOf(false) }
    var failed by remember(moment) { mutableStateOf(false) }
    var burst by remember(moment) { mutableStateOf(false) }

    LaunchedEffect(selected) { onHeat(if (selected > 50) 0.9f else HeatByGoal[selected] ?: 0f) }
    // ALR-18: a next goal is a choice the learner opened, so it can always wait.
    val canWait = failed || moment.kind == StreakMoment.Kind.GOAL_REACHED
    BackHandler {
        // The goal is asked once; Back never skips it silently.
        if (canWait && !saving) {
            environment?.fire(momentKey, "close")
            onDone()
        }
    }

    // With the streak journey the next goal is asked in its own words.
    val journeyNext = moment.journey && moment.kind == StreakMoment.Kind.GOAL_REACHED
    val pick = stringResource(if (journeyNext) R.string.hsk_course_streak_journey_pick else R.string.moments_goal_pick)
    // After a goal is reached the streak is longer than one day, so «n times»
    // would not be true; the next goal keeps the plain headline.
    val multiplier = moment.kind != StreakMoment.Kind.GOAL_REACHED
    val goalIs = if (selected != 0 && multiplier) stringResource(R.string.moments_goal_is, selected) else ""
    val title = remember(selected, pick, goalIs) {
        if (selected == 0 || goalIs.isEmpty()) {
            buildAnnotatedString { append(pick) }
        } else {
            val (before, highlight, after) = StreakMoments.splitHighlight(goalIs)
            buildAnnotatedString {
                append(before)
                withStyle(SpanStyle(color = MomentRed)) { append(highlight) }
                append(after)
            }
        }
    }
    val errorText = stringResource(R.string.moments_error)

    val scale by animateFloatAsState(
        targetValue = (if (selected > 50) 1.14f else ScaleByGoal[selected] ?: 0.84f) * (if (burst) 1.25f else 1f),
        animationSpec = if (motion) spring(dampingRatio = 0.45f, stiffness = 300f) else tween(0),
        label = "moment-goal-flame",
    )

    fun confirm() {
        val days = selected
        if (saving || days == 0) return
        saving = true
        failed = false
        scope.launch {
            val ok = environment?.saveGoal(momentKey, days) == true
            if (ok) {
                burst = true
                cues.play(HskMoment.BLAZE)
                if (motion) delay(350)
                burst = false
                if (motion) delay(400)
                onDone()
            } else {
                saving = false
                failed = true
            }
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .systemBarsPadding()
            .padding(horizontal = 20.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Column(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(
                modifier = Modifier
                    .padding(top = 10.dp)
                    .widthIn(max = 350.dp)
                    .heightIn(min = 96.dp)
                    .semantics { liveRegion = LiveRegionMode.Polite },
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = title,
                    color = MomentInk,
                    fontSize = 26.sp,
                    lineHeight = 32.sp,
                    fontWeight = FontWeight.ExtraBold,
                    textAlign = TextAlign.Center,
                )
            }
            if (journeyNext) {
                Text(
                    text = stringResource(R.string.hsk_course_streak_journey_why),
                    color = MomentSoft,
                    fontSize = 16.sp,
                    fontWeight = FontWeight.SemiBold,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.widthIn(max = 320.dp),
                )
            }
            Box(
                modifier = Modifier
                    .padding(top = 8.dp, bottom = 18.dp)
                    .size(width = 300.dp, height = 220.dp),
            ) {
                MomentFlame(
                    colors = FlameGhost,
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .size(width = 236.dp, height = 212.dp)
                        .alpha(0.22f),
                )
                MomentFlame(
                    colors = FlameLeft,
                    modifier = Modifier
                        .align(Alignment.BottomStart)
                        .padding(start = 10.dp, bottom = 14.dp)
                        .size(width = 70.dp, height = 80.dp),
                )
                MomentFlame(
                    colors = FlameRight,
                    modifier = Modifier
                        .align(Alignment.BottomEnd)
                        .padding(end = 10.dp, bottom = 14.dp)
                        .size(width = 70.dp, height = 80.dp),
                )
                MomentFlame(
                    colors = FlameByGoal[selected] ?: FlameByGoal.getValue(7),
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .size(width = 150.dp, height = 170.dp)
                        .graphicsLayer {
                            scaleX = scale
                            scaleY = scale
                            transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0.5f, 1f)
                        },
                )
            }
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .widthIn(max = 360.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                moment.goalChoices.forEach { days ->
                    GoalCard(
                        days = days,
                        xp = moment.goalXp[days] ?: 0,
                        selected = selected == days,
                        enabled = !saving,
                        onClick = {
                            selected = days
                            failed = false
                            haptics.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                        },
                    )
                }
            }
            Text(
                text = if (failed) errorText else "",
                color = MomentError,
                fontSize = 14.sp,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .padding(top = 10.dp)
                    .heightIn(min = 20.dp)
                    .semantics { liveRegion = LiveRegionMode.Polite },
            )
            if (canWait) {
                TextButton(
                    onClick = {
                        if (!saving) {
                            environment?.fire(momentKey, "close")
                            onDone()
                        }
                    },
                ) {
                    Text(
                        text = stringResource(R.string.moments_later),
                        color = MomentGrey,
                        fontSize = 15.sp,
                        fontWeight = FontWeight.Bold,
                    )
                }
            }
        }
        HskPrimaryButton(
            text = stringResource(R.string.moments_goal_cta).uppercase(),
            onClick = { confirm() },
            enabled = selected != 0 && !saving,
            loading = saving,
            modifier = Modifier
                .fillMaxWidth()
                .padding(bottom = 16.dp),
        )
    }
}

/** A 3D card (`.mo-opt`): a thicker bottom edge, blue when chosen. */
@Composable
private fun GoalCard(days: Int, xp: Int, selected: Boolean, enabled: Boolean, onClick: () -> Unit) {
    val edge = if (selected) MomentPickBorder else MomentStroke
    val ink = if (selected) MomentPickInk else MomentInk
    val shape = RoundedCornerShape(16.dp)
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(edge, shape)
            .padding(bottom = 2.dp)
            .selectable(selected = selected, enabled = enabled, role = Role.RadioButton, onClick = onClick),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(if (selected) MomentPickFill else MomentBg, shape)
                .border(2.dp, edge, shape)
                .padding(horizontal = 20.dp, vertical = 17.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = stringResource(R.string.moments_goal_days, days),
                color = ink,
                fontSize = 18.sp,
                fontWeight = FontWeight.ExtraBold,
            )
            if (xp > 0) {
                Text(
                    text = stringResource(R.string.moments_goal_xp, xp),
                    color = if (selected) MomentPickInk else MomentSoft,
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Medium,
                )
            }
        }
    }
}

/** An Android share sheet with the same words and link the web shares. */
internal fun shareMoment(context: Context, text: String, url: String?) {
    val body = if (url == null) text else "$text\n$url"
    runCatching {
        val send = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_TEXT, body)
        }
        context.startActivity(
            Intent.createChooser(send, null).apply { addFlags(Intent.FLAG_ACTIVITY_NEW_TASK) },
        )
    }
}
