package com.pomp.hskai.feature.moments

import androidx.activity.compose.BackHandler
import androidx.annotation.StringRes
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.KeyboardDoubleArrowUp
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.min
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.core.design.components.PandaCompanion
import com.pomp.hskai.core.design.components.PandaScene
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.data.api.StreakEarnbackDto
import kotlinx.coroutines.delay
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/*
 * The steps of the streak journey on a lesson's last screens (ALR-33, ALR-34),
 * as `app/static/course_v3_data/course-streak.js` draws them: the lost streak
 * that a few lessons win back, the moment it is back, and the flame the finger
 * throws up when a goal is reached. The server counts; this only draws.
 */

/** `[one|few|many]` in a catalog line is a Russian word that changes with [n]. */
internal fun journeyForms(text: String, n: Int): String = FORMS.replace(text) { found ->
    val forms = found.groupValues[1].split('|')
    forms.getOrElse(StreakMoments.dayForm(n).ordinal) { forms.last() }
}

private val FORMS = Regex("""\[([^\]]*)]""")

/** A `streakJourney` line of the shared course catalog with its values in place. */
@Composable
internal fun journeyText(@StringRes id: Int, n: Int? = null, vararg values: Pair<String, Any>): String {
    val text = stringResource(id)
    val filled = if (n == null) text else journeyForms(text, n).replace("{n}", "$n")
    return values.fold(filled) { line, (name, value) -> line.replace("{$name}", "$value") }
}

/** «Yana 1 ta dars, atigi 2 kun qoldi». */
@Composable
internal fun earnbackLeft(offer: StreakEarnbackDto): String =
    journeyText(R.string.hsk_course_streak_journey_lessons_left, offer.need - offer.done) + ", " +
        if (offer.daysLeft > 1) journeyText(R.string.hsk_course_streak_journey_days_left, offer.daysLeft)
        else stringResource(R.string.hsk_course_streak_journey_last_day)

internal object JourneyLook {
    val LIT = FlameColors(Color(0xFFFFC21A), Color(0xFFFF7A1A), Color(0xFFFFE99A))
    val DEAD = FlameColors(Color(0xFFC3CDE4), Color(0xFF9FB0D4), Color(0xFFE4EAF6))
    val PALE = FlameColors(Color(0xFFF6DFB2), Color(0xFFF3D49B), Color(0xFFFFF3DA))
    val ON = FlameColors(Color.White, Color.White, Color(0xFFFF9600))
    val OFF = FlameColors(Color.White, Color.White, HybridLooks.Empty)

    private val NIGHT = StoryPal(Color(0xFF1B3A78), Color(0xFF6C8CC6), Color(0xFF10285A), Color(0xFF3E6BC4), Color(0xFF873800), Color(0xFFFFEFD6))
    private val DUSK = StoryPal(Color(0xFF5A3F8E), Color(0xFFD79AA6), Color(0xFF35255F), Color(0xFF8A72C4), Color(0xFF873800), Color(0xFFFFEFD6))
    val WARM = StoryPal(Color(0xFFFFB347), Color(0xFFFFE3BC), Color(0xFFC96F00), Color(0xFFFFAB33), Color(0xFF873800), Color(0xFFFFEFD6))
    private val YEAR = StoryPal(Color(0xFF1B3A78), Color(0xFF7D9AD2), Color(0xFF10285A), Color(0xFF3E6BC4), Color(0xFF1B3A78), Color(0xFFE8F2FA))

    fun lost(last: Boolean): StoryPal = if (last) DUSK else NIGHT

    /** Behind each new flame a colour that is not its own (`BEHIND` on the web). */
    fun behind(stage: Int?): StoryPal = when (stage) {
        7, 250, 300 -> StoryLook.ICE
        30, 75 -> StoryLook.GOLD
        100, 200 -> WARM
        365 -> YEAR
        else -> StoryLook.VIOLET
    }

    fun flame(stage: Int?): FlameColors = FlameByGoal[stage] ?: LIT
}

/** The sky, the big flame, the Panda beside it and its words. */
@Composable
private fun JourneyHero(
    pal: StoryPal,
    scene: PandaScene,
    flame: FlameColors,
    words: String,
    cue: String,
    motion: Boolean,
    modifier: Modifier = Modifier,
    cold: Boolean = false,
    /** Where the flame is: up in dp, wide, tall. */
    flameAt: () -> Triple<Float, Float, Float> = { Triple(0f, 1f, 1f) },
) {
    // The Panda never stands behind its own words, however long they are.
    var wordsEnd by remember { mutableStateOf(0.dp) }
    val density = LocalDensity.current
    val jump = remember(scene, cue) { Animatable(if (motion) 0f else 1f) }
    LaunchedEffect(scene, cue) { if (motion) jump.animateTo(1f, tween(1140, delayMillis = 120, easing = LinearEasing)) }
    Box(modifier) {
        StoryHero(
            pal = pal, scene = null, cue = cue, motionOff = !motion, toWhite = true, pandaBottom = 0.dp,
            modifier = Modifier.fillMaxSize(),
            stage = {
                BoxWithConstraints(Modifier.fillMaxSize()) {
                    val ground = maxHeight * 0.06f
                    // The flame leaves the words their place even on a short phone.
                    val tall = min(min(222.dp, maxWidth * 0.57f) * 1.18f, maxHeight * 0.64f)
                    val room = (maxHeight - ground - 28.dp - wordsEnd).coerceAtLeast(64.dp)
                    val panda = min(min(158.dp, maxWidth * 0.41f), min(maxHeight * 0.44f, room / 1.1f))
                    MomentFlame(
                        colors = flame,
                        shadow = false,
                        edge = if (cold) null else Color.White,
                        modifier = Modifier
                            .align(Alignment.BottomCenter)
                            .offset(x = -(tall * 0.13f))
                            .padding(bottom = ground + 14.dp)
                            .size(tall / 1.18f, tall)
                            .graphicsLayer {
                                val (up, wide, high) = flameAt()
                                translationY = -up.dp.toPx()
                                scaleX = wide
                                scaleY = high
                                transformOrigin = TransformOrigin(0.5f, 0.92f)
                                alpha = if (cold) 0.5f else 1f
                            }
                            .testTag(if (cold) "journey-flame-cold" else "journey-flame"),
                    )
                    val p = pose(jump.value)
                    Box(
                        Modifier
                            .align(Alignment.BottomCenter)
                            .offset(x = tall * 0.15f)
                            .padding(bottom = ground + 24.dp)
                            .size(panda, panda * 1.1f)
                            .graphicsLayer {
                                transformOrigin = TransformOrigin(0.5f, 1f)
                                translationY = p.dy.dp.toPx() * 0.6f
                                scaleX = p.sx
                                scaleY = p.sy
                                alpha = p.alpha
                                rotationZ = p.rot
                            },
                    ) {
                        PandaCompanion(scene = scene, modifier = Modifier.fillMaxSize(), cue = cue, allowMotion = motion, startDelayMillis = 900)
                    }
                }
            },
        )
        Box(
            Modifier.align(Alignment.TopCenter).onSizeChanged { wordsEnd = with(density) { it.height.toDp() } }.statusBarsPadding()
                .padding(top = 8.dp, start = 32.dp, end = 32.dp, bottom = 8.dp),
        ) { JourneyBubble(words) }
    }
}

/** White words with a tail that points down to the Panda. */
@Composable
internal fun JourneyBubble(words: String, modifier: Modifier = Modifier) {
    val short = shortScreen()
    Box(modifier) {
        Box(Modifier.align(Alignment.BottomCenter).offset(x = 28.dp, y = 6.dp).size(16.dp).rotate(45f).background(Color.White, RoundedCornerShape(3.dp)))
        Text(
            text = words,
            color = HybridLooks.Ink,
            fontSize = if (short) 15.sp else 17.sp,
            lineHeight = if (short) 19.sp else 22.sp,
            fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center,
            style = androidx.compose.ui.text.TextStyle(lineBreak = LineBreak.Heading),
            modifier = Modifier
                .background(Color.White, RoundedCornerShape(17.dp))
                .padding(horizontal = if (short) 13.dp else 17.dp, vertical = if (short) 8.dp else 11.dp)
                .semantics { liveRegion = LiveRegionMode.Polite }
                .testTag("journey-words"),
        )
    }
}

/** A small phone: the scene and the words give their room to the button, as below 640 px on the web. */
@Composable
private fun shortScreen(): Boolean = LocalConfiguration.current.screenHeightDp in 1 until 640

@Composable
private fun JourneyPage(modifier: Modifier, hero: @Composable (Modifier) -> Unit, footer: @Composable () -> Unit, body: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier.fillMaxSize().background(Color.White).navigationBarsPadding(),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        hero(Modifier.fillMaxWidth().fillMaxHeight(if (shortScreen()) 0.42f else 0.44f))
        Column(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            content = body,
        )
        footer()
    }
}

@Composable
private fun BigCount(n: Int, color: Color, small: Boolean = false) = Text(
    text = "$n", color = color, fontSize = if (small) 54.sp else 70.sp, lineHeight = if (small) 58.sp else 74.sp, fontWeight = FontWeight.Black, modifier = Modifier.padding(top = 6.dp).testTag("journey-count"),
)

@Composable
private fun BigLabel(text: String, modifier: Modifier = Modifier, small: Boolean = false) = Text(
    text = text, color = HybridLooks.Ink, fontSize = if (small) 19.sp else 22.sp, lineHeight = if (small) 23.sp else 27.sp, fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center,
    style = androidx.compose.ui.text.TextStyle(lineBreak = LineBreak.Heading), modifier = modifier,
)

/** ALR-33: each lesson lights one flame; when all of them burn, the lost streak is back. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun EarnbackScene(moment: StreakMoment, onStudy: () -> Unit, onLater: () -> Unit, modifier: Modifier = Modifier) {
    val offer = moment.earnback ?: return
    val cues = rememberHskCues()
    val motion = remember { motionEnabled() }
    val last = offer.need - offer.done == 1
    var lit by remember(moment) { mutableStateOf(!motion) }
    BackHandler(onBack = onLater)
    LaunchedEffect(moment) {
        if (motion) delay(700)
        lit = true
        cues.play(HskMoment.STOKE)
    }
    JourneyPage(
        modifier = modifier.testTag("earnback-step"),
        hero = {
            JourneyHero(
                pal = JourneyLook.lost(last), scene = if (last) PandaScene.Cheer else PandaScene.Course, flame = JourneyLook.DEAD,
                words = stringResource(if (last) R.string.hsk_course_streak_journey_almost else R.string.hsk_course_streak_journey_dont),
                cue = "earnback-${offer.done}", motion = motion, cold = true, modifier = it,
            )
        },
        footer = {
            // The way on is there from the first frame.
            HskPrimaryButton(
                text = stringResource(R.string.hsk_course_streak_journey_start).uppercase(),
                onClick = onStudy,
                modifier = Modifier.fillMaxWidth().padding(start = 20.dp, end = 20.dp, bottom = 16.dp),
            )
        },
    ) {
        val short = shortScreen()
        BigCount(offer.lost, JourneyLook.WARM.ink, small = short)
        BigLabel(journeyText(R.string.hsk_course_streak_journey_lost, offer.lost), small = short)
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterHorizontally),
            verticalArrangement = Arrangement.spacedBy(10.dp),
            modifier = Modifier.padding(top = if (short) 9.dp else 18.dp),
        ) {
            repeat(offer.need) { index ->
                val burns = index < offer.done - 1 || index == offer.done - 1 && lit
                val pop by animateFloatAsState(
                    if (index == offer.done - 1 && !lit) 0.8f else 1f, spring(dampingRatio = 0.35f, stiffness = 420f), label = "earnback-$index",
                )
                Box(
                    Modifier
                        .size(if (short) 38.dp else 46.dp)
                        .graphicsLayer { scaleX = pop; scaleY = pop }
                        .background(if (burns) Color(0xFFFF9600) else HybridLooks.Empty, CircleShape)
                        .testTag(if (burns) "earnback-lit-$index" else "earnback-empty-$index"),
                    contentAlignment = Alignment.Center,
                ) { MomentFlame(if (burns) JourneyLook.ON else JourneyLook.OFF, Modifier.size(24.dp, 28.dp), shadow = false) }
            }
        }
        Text(
            text = earnbackLeft(offer), color = HybridLooks.InkSoft, fontSize = if (short) 15.sp else 17.sp, lineHeight = if (short) 19.sp else 23.sp,
            fontWeight = FontWeight.Bold, textAlign = TextAlign.Center, style = androidx.compose.ui.text.TextStyle(lineBreak = LineBreak.Heading),
            modifier = Modifier.padding(top = if (short) 7.dp else 13.dp).testTag("earnback-left"),
        )
        TextButton(onClick = onLater, modifier = Modifier.padding(top = if (short) 0.dp else 4.dp).testTag("earnback-later")) {
            Text(stringResource(R.string.moments_later), color = Color(0xFF7A7062), fontSize = 15.sp, fontWeight = FontWeight.Bold)
        }
    }
}

/** ALR-33: the flame gathers, catches at 420 ms, the count goes on from the lost days and the missed ones are ticked. */
@Composable
internal fun WonBackScene(moment: StreakMoment, onFinish: () -> Unit) {
    val cues = rememberHskCues()
    val motion = remember { motionEnabled() }
    val label = stringResource(dayLabelRes(moment.to))
    val weekLabels = stringArrayResource(R.array.profile_week_days).toList()
    val missed = remember(moment) { moment.week.dates.count { it in moment.returned } }
    var burning by remember(moment) { mutableStateOf(!motion) }
    var words by remember(moment) { mutableStateOf(!motion) }
    var ticked by remember(moment) { mutableIntStateOf(if (motion) 0 else missed) }
    var todayOn by remember(moment) { mutableStateOf(!motion) }
    var ready by remember(moment) { mutableStateOf(!motion) }
    val catch by animateFloatAsState(if (burning) 1f else 0.82f, spring(dampingRatio = 0.38f, stiffness = 380f), label = "won-back-flame")
    BackHandler { if (ready) onFinish() }
    LaunchedEffect(moment) {
        cues.play(HskMoment.REGAIN)
        if (!motion) return@LaunchedEffect
        delay(420); burning = true
        delay(200); words = true
        delay(160)
        repeat(missed) { ticked = it + 1; delay(if (it == 0) 162 else 92) }
        delay(600); todayOn = true
        cues.play(HskMoment.TODAY)
        delay(300); ready = true
    }
    JourneyPage(
        modifier = Modifier.testTag("earnback-done"),
        hero = {
            JourneyHero(
                pal = JourneyLook.WARM, scene = PandaScene.Celebration, flame = if (burning) JourneyLook.flame(StreakMoments.stage(moment.to)) else JourneyLook.DEAD,
                words = stringResource(R.string.hsk_course_streak_journey_back), cue = moment.key.orEmpty(), motion = motion,
                cold = !burning, flameAt = { Triple(0f, catch, catch) }, modifier = it,
            )
        },
        footer = { MomentFooter(ready, stringResource(R.string.moments_back), stringResource(R.string.moments_share_day, moment.to, label), onFinish) },
    ) {
        RollingCount(from = moment.from, to = moment.to, rolled = burning, color = JourneyLook.WARM.ink, muted = HybridLooks.Faded, rowHeight = 74)
        BigLabel(label, Modifier.alpha(if (words) 1f else 0f))
        if (moment.freezeEarned) FreezeEarned(words)
        MomentWeek(
            moment = moment, labels = weekLabels, visible = words, todayOn = todayOn, modifier = Modifier.padding(top = 18.dp),
            labelColor = HybridLooks.Muted, todayColor = JourneyLook.WARM.ink, emptyColor = HybridLooks.Empty, returnedOn = ticked,
        )
    }
}

@Composable
private fun FreezeEarned(visible: Boolean) = Text(
    text = stringResource(R.string.moments_freeze_earned), color = StoryLook.ICE.ink, fontSize = 22.sp, fontWeight = FontWeight.Black,
    modifier = Modifier.alpha(if (visible) 1f else 0f).testTag("moment-freeze-earned"),
)

/** Where the flame is while it flies up (880 ms) and lands (720 ms): up in dp, wide, tall. */
internal fun flameFlight(soar: Float, land: Float, drag: Float): Triple<Float, Float, Float> {
    fun mix(a: Float, b: Float, t: Float) = a + (b - a) * t.coerceIn(0f, 1f)
    if (soar <= 0f) return Triple(drag, 1f, 1f)
    if (soar < 1f) {
        if (soar < 0.14f) return Triple(mix(drag, 12f, soar / 0.14f), mix(1f, 1.06f, soar / 0.14f), mix(1f, 0.9f, soar / 0.14f))
        val t = (soar - 0.14f) / 0.86f
        return Triple(mix(12f, 190f, t * t), mix(1.06f, 1.18f, t), mix(0.9f, 1.18f, t))
    }
    return when {
        land >= 1f -> Triple(0f, 1f, 1f)
        land < 0.48f -> Triple(mix(190f, -6f, land / 0.48f), mix(1.18f, 1.16f, land / 0.48f), mix(1.18f, 0.86f, land / 0.48f))
        land < 0.72f -> Triple(mix(-6f, 8f, (land - 0.48f) / 0.24f), mix(1.16f, 0.97f, (land - 0.48f) / 0.24f), mix(0.86f, 1.05f, (land - 0.48f) / 0.24f))
        else -> Triple(mix(8f, 0f, (land - 0.72f) / 0.28f), mix(0.97f, 1f, (land - 0.72f) / 0.28f), mix(1.05f, 1f, (land - 0.72f) / 0.28f))
    }
}

/** ALR-34: a goal is behind the learner; the finger throws the flame up and it lands in its new colour. */
@Composable
internal fun RenewScene(moment: StreakMoment, onFinish: () -> Unit) {
    val cues = rememberHskCues()
    val motion = remember { motionEnabled() }
    val label = stringResource(dayLabelRes(moment.to))
    val stage = StreakMoments.stage(moment.to)
    val next = moment.goalChoices.firstOrNull()
    val year = stage == StreakMoments.LADDER.last() && next == null
    var thrown by remember(moment) { mutableStateOf(false) }
    var landed by remember(moment) { mutableStateOf(false) }
    var ready by remember(moment) { mutableStateOf(false) }
    var drag by remember(moment) { mutableFloatStateOf(0f) }
    val soar = remember(moment) { Animatable(0f) }
    val land = remember(moment) { Animatable(0f) }
    val burst = remember(moment) { Animatable(0f) }
    val throwUp by rememberUpdatedState { thrown = true }

    // Like any reward, the moment is left only through its own button.
    BackHandler { if (ready) onFinish() }
    LaunchedEffect(thrown) {
        if (!thrown) return@LaunchedEffect
        if (motion) {
            cues.play(HskMoment.SOAR)
            soar.animateTo(1f, tween(880, easing = LinearEasing))
        } else soar.snapTo(1f)
        landed = true
        cues.play(HskMoment.EVOLVE)
        if (motion) land.animateTo(1f, tween(720, easing = LinearEasing)) else land.snapTo(1f)
        if (motion) delay(280)
        ready = true
    }
    LaunchedEffect(landed) { if (landed && motion) burst.animateTo(1f, tween(1350, easing = LinearEasing)) }

    val pal = if (landed) JourneyLook.behind(stage) else JourneyLook.WARM
    val words = when {
        !landed || (next == null && !year) -> stringResource(R.string.moments_line_reached)
        year -> stringResource(R.string.hsk_course_streak_journey_year)
        else -> journeyText(R.string.hsk_course_streak_journey_evolved, next)
    }
    val swipe = stringResource(R.string.hsk_course_streak_journey_swipe)
    Box(
        Modifier
            .fillMaxSize()
            .testTag("renew-flame")
            // The finger is followed wherever it starts, also over the page's own scroll.
            .pointerInput(moment) {
                awaitEachGesture {
                    val down = awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
                    var held = true
                    while (held) {
                        val change = awaitPointerEvent(PointerEventPass.Initial).changes.firstOrNull { it.id == down.id }
                        held = change?.pressed == true
                        if (change != null && !thrown) drag = (down.position.y - change.position.y).toDp().value.coerceIn(0f, 60f)
                    }
                    if (drag >= 48f) throwUp() else drag = 0f
                }
            },
    ) {
        JourneyPage(
            modifier = Modifier,
            hero = {
                Box(it) {
                    JourneyHero(
                        pal = pal, scene = if (!landed) PandaScene.Attention else if (year) PandaScene.Gift else PandaScene.Celebration,
                        flame = JourneyLook.flame(if (landed) stage else StreakMoments.stageBefore(stage)), words = words,
                        cue = "${moment.key}-$landed", motion = motion, modifier = Modifier.fillMaxSize(),
                        flameAt = { flameFlight(soar.value, land.value, drag) },
                    )
                    if (landed && burst.value < 1f) Burst { burst.value }
                }
            },
            footer = {
                Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                    MomentFooter(
                        ready, stringResource(if (moment.askGoal) R.string.moments_next_goal else R.string.moments_back),
                        stringResource(R.string.moments_share_day, moment.to, label), onFinish,
                    )
                    if (!thrown) SwipeHint(swipe, motion, throwUp)
                }
            },
        ) {
            BigCount(moment.to, pal.ink)
            BigLabel(label)
            if (moment.xp > 0) Text(
                text = "+${moment.xp} XP", color = pal.ink, fontSize = 30.sp, fontWeight = FontWeight.Black, modifier = Modifier.testTag("moment-goal-xp"),
            )
            if (moment.freezeEarned) FreezeEarned(true)
        }
    }
}

@Composable
private fun SwipeHint(text: String, motion: Boolean, onThrow: () -> Unit) {
    val nod = if (!motion) null else rememberInfiniteTransition(label = "renew-hint").animateFloat(
        0f, 1f, infiniteRepeatable(tween(650), RepeatMode.Reverse), label = "renew-hint-nod",
    )
    Column(
        Modifier
            .widthIn(max = 320.dp)
            .heightIn(min = 48.dp)
            .clickable(remember { MutableInteractionSource() }, indication = null, role = Role.Button, onClick = onThrow)
            .padding(bottom = 16.dp)
            .testTag("renew-hint"),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            text, color = HybridLooks.Ink, fontSize = 18.sp, lineHeight = 23.sp, fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center,
            style = androidx.compose.ui.text.TextStyle(lineBreak = LineBreak.Heading),
        )
        Icon(
            Icons.Filled.KeyboardDoubleArrowUp, contentDescription = null, tint = Color(0xFFFF9600),
            modifier = Modifier.padding(top = 6.dp).size(36.dp).graphicsLayer { translationY = (4f - 8f * (nod?.value ?: 0.5f)).dp.toPx() },
        )
    }
}

/** The white flash of the landing (520 ms) and twelve sparks around the flame (from 300 ms). */
@Composable
private fun Burst(at: () -> Float) = Canvas(Modifier.fillMaxSize()) {
    val ms = at() * 1350f
    val flash = 1f - ms / 520f
    if (flash > 0f) drawRect(Color.White, alpha = flash)
    val t = (ms - 300f) / 1050f
    if (t <= 0f || t >= 1f) return@Canvas
    val center = Offset(size.width / 2f - 30.dp.toPx(), size.height * 0.6f)
    val far = (40f + 132f * (1f - (1f - t) * (1f - t))).dp.toPx()
    repeat(12) { index ->
        val angle = index * PI / 6
        drawCircle(
            color = when (index % 3) { 0 -> Color(0xFFFF9600); 1 -> Color(0xFFFFE27A); else -> Color.White },
            radius = (if (index % 3 == 2) 4f else 6f).dp.toPx() * (1f - 0.6f * t),
            center = center + Offset((sin(angle) * far).toFloat(), (-cos(angle) * far).toFloat()),
            alpha = if (t < 0.7f) 1f else (1f - t) / 0.3f,
        )
    }
}
