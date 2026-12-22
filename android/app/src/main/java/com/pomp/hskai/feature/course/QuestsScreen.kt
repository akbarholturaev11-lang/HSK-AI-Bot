package com.pomp.hskai.feature.course

import android.animation.ValueAnimator
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentSize
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowCompat
import com.pomp.hskai.R
import com.pomp.hskai.core.auth.authActivity
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.domain.model.CourseQuests
import com.pomp.hskai.domain.model.QuestChest
import com.pomp.hskai.domain.model.TodayTask
import java.time.LocalDate
import java.time.ZoneId
import kotlinx.coroutines.delay

internal const val QUESTS_TILE_TAG = "quests-tile"
internal const val QUESTS_PAGE_TAG = "quests-page"
internal fun questRowTag(chest: String) = "quest-$chest"

/*
 * Quests, drawn as in the web module (`course-quests.js`). It has no tasks of
 * its own: it shows the plan of the day (`CourseToday`) with a chest for each
 * task and for the XP goal. The server decides every state.
 */

private val BandLight = Color(0xFFB5322B)
private val BandDark = Color(0xFF7A2A2C)
private val TileDepth = Color(0xFF8E2620)
private val BarInk = Color(0xFF211D17)

/** The way into Quests from the Course map. */
@Composable
internal fun QuestsTile(ready: Int, onOpen: () -> Unit, modifier: Modifier = Modifier) {
    val title = stringResource(R.string.hsk_course_quests_title)
    val label = if (ready > 0) "$title, ${stringResource(R.string.hsk_course_quests_open)}: $ready" else title
    Box(modifier.size(64.dp, 84.dp)) {
        Box(
            Modifier
                .fillMaxSize()
                .background(TileDepth, RoundedCornerShape(18.dp))
                .padding(bottom = 4.dp)
                .clip(RoundedCornerShape(18.dp))
                .background(Brush.verticalGradient(listOf(Color(0xFFFFF0CB), Color(0xFFF4B92E))))
                .clickable(role = Role.Button, onClick = onOpen)
                .semantics { contentDescription = label }
                .testTag(QUESTS_TILE_TAG),
        ) {
            ChestArt(RED_CHEST, opened = false, Modifier.padding(start = 7.dp, top = 7.dp).size(50.dp, 44.dp))
            Box(
                Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(24.dp).background(BandLight),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    stringResource(R.string.hsk_course_quests_tile),
                    color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.ExtraBold, maxLines = 1,
                    modifier = Modifier.clearAndSetSemantics {},
                )
            }
        }
        if (ready > 0) {
            Box(
                Modifier
                    .align(Alignment.TopEnd)
                    .offset(x = 6.dp, y = (-6).dp)
                    .size(22.dp)
                    .background(PompColors.Cinnabar, CircleShape)
                    .border(2.dp, PompColors.Paper, CircleShape)
                    .clearAndSetSemantics {},
                contentAlignment = Alignment.Center,
            ) {
                Text("$ready", color = PompColors.OnCinnabar, fontSize = 12.sp, fontWeight = FontWeight.ExtraBold, maxLines = 1)
            }
        }
    }
}

@Composable
internal fun QuestsScreen(
    state: CourseUiState,
    onTask: (TodayTask) -> Unit,
    onOpenChest: (String) -> Unit,
    onRewardConsumed: () -> Unit,
    onRefresh: () -> Unit,
    onBack: () -> Unit,
    now: () -> Long = System::currentTimeMillis,
) {
    val quests = state.map?.quests
    val today = state.map?.today
    val reward = state.chestRewardXp
    BackHandler { if (reward != null) onRewardConsumed() else onBack() }
    // Quests was closed for this learner while the page was open.
    val leave by rememberUpdatedState(onBack)
    LaunchedEffect(quests == null || today == null) { if (quests == null || today == null) leave() }
    if (quests == null || today == null) return

    LightStatusBarIcons()
    val endsAt = remember(quests.localDay) { quests.endsAtMillis() }
    val refresh by rememberUpdatedState(onRefresh)
    var clock by remember { mutableLongStateOf(now()) }
    LaunchedEffect(endsAt) {
        while (true) {
            clock = now()
            // After the learner's midnight the plan is a new one, so ask for it.
            if (endsAt != null && clock >= endsAt) refresh()
            delay(TICK_MILLIS)
        }
    }

    Box(Modifier.fillMaxSize().background(PompColors.Paper).testTag(QUESTS_PAGE_TAG)) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            QuestsBand(onBack)
            Column(
                Modifier
                    .align(Alignment.CenterHorizontally)
                    .widthIn(max = PAGE_WIDTH)
                    .fillMaxWidth()
                    .navigationBarsPadding()
                    .padding(bottom = 24.dp),
            ) {
                Row(
                    Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 24.dp, bottom = 8.dp),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        stringResource(R.string.hsk_course_quests_day).uppercase(),
                        fontSize = 13.5.sp, letterSpacing = 0.7.sp, fontWeight = FontWeight.Bold,
                        color = PompColors.InkSecondary, modifier = Modifier.weight(1f).semantics { heading() },
                    )
                    if (endsAt != null && endsAt > clock) TimeLeft(endsAt - clock)
                }
                if (state.isStale) StaleBanner()
                state.questError?.let { error ->
                    Text(
                        stringResource(error.messageRes),
                        style = MaterialTheme.typography.bodyMedium,
                        color = PompColors.CinnabarInk,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp).semantics { liveRegion = LiveRegionMode.Polite },
                    )
                }
                QuestRow(
                    index = 0,
                    chest = CourseQuests.GOAL,
                    state = quests.chests[CourseQuests.GOAL],
                    name = stringResource(R.string.hsk_course_quests_goal).replace("{n}", "${today.goalXp}"),
                    icon = if (today.doneXp >= today.goalXp) CourseNodeIconKind.Check else CourseNodeIconKind.TargetArrow,
                    done = today.doneXp,
                    goal = today.goalXp,
                    busy = state.isOpeningChest,
                    onOpenChest = onOpenChest,
                    onTask = null,
                )
                today.tasks.forEachIndexed { index, task ->
                    QuestRow(
                        index = index + 1,
                        chest = task.type,
                        state = quests.chests[task.type],
                        name = todayTaskLabel(task),
                        icon = todayTaskIcon(task),
                        done = if (task.done) 1 else 0,
                        goal = 1,
                        busy = state.isOpeningChest,
                        onOpenChest = onOpenChest,
                        onTask = { onTask(task) }.takeIf { !task.done && task.available },
                    )
                }
            }
        }
        if (reward != null) {
            RewardChestOverlay(rewardXp = reward, isFreeze = state.chestRewardIsFreeze, onContinue = onRewardConsumed)
        }
    }
}

@Composable
private fun QuestsBand(onBack: () -> Unit) {
    Box(
        Modifier.fillMaxWidth().background(if (PompColors.IsDark) BandDark else BandLight),
        contentAlignment = Alignment.TopCenter,
    ) {
        Box(Modifier.widthIn(max = PAGE_WIDTH).fillMaxWidth()) {
            Canvas(Modifier.align(Alignment.TopEnd).statusBarsPadding().padding(end = 16.dp).size(112.dp, 100.dp)) {
                lantern(x = 0f, grow = .86f, drop = 2f)
                lantern(x = 64f, grow = 1.08f, drop = 14f)
            }
            Row(
                Modifier.fillMaxWidth().statusBarsPadding().heightIn(min = 104.dp).padding(start = 4.dp, end = 132.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                IconButton(onClick = onBack, modifier = Modifier.size(48.dp)) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.hsk_common_action_back), tint = Color.White)
                }
                Text(
                    stringResource(R.string.hsk_course_quests_title),
                    color = Color.White, fontSize = 22.sp, lineHeight = 27.sp, fontWeight = FontWeight.Bold,
                    modifier = Modifier.semantics { heading() },
                )
            }
        }
    }
}

@Composable
private fun TimeLeft(millis: Long) {
    val minutes = ((millis + MINUTE_MILLIS - 1) / MINUTE_MILLIS).coerceAtLeast(1)
    val text = if (minutes < 60) {
        stringResource(R.string.hsk_course_quests_minutes).replace("{n}", "$minutes")
    } else {
        stringResource(R.string.hsk_course_quests_hours).replace("{n}", "${minutes / 60}")
    }
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
        Icon(Icons.Filled.Schedule, contentDescription = null, tint = PompColors.InkSecondary, modifier = Modifier.size(17.dp))
        Text(text.uppercase(), fontSize = 13.5.sp, letterSpacing = 0.4.sp, fontWeight = FontWeight.Bold, color = PompColors.InkSecondary)
    }
}

/** A ready chest opens; an unfinished task that can be started opens its screen; the rest only informs. */
@Composable
private fun QuestRow(
    index: Int,
    chest: String,
    state: QuestChest?,
    name: String,
    icon: CourseNodeIconKind,
    done: Int,
    goal: Int,
    busy: Boolean,
    onOpenChest: (String) -> Unit,
    onTask: (() -> Unit)?,
) {
    val ready = state == QuestChest.READY
    val said = when (state) {
        QuestChest.READY -> stringResource(R.string.hsk_course_quests_open)
        QuestChest.OPENED -> stringResource(R.string.hsk_course_quests_opened)
        else -> null
    }
    val click = if (ready) ({ onOpenChest(chest) }) else onTask
    Column(
        Modifier
            .fillMaxWidth()
            .then(
                if (click == null) Modifier.semantics(mergeDescendants = true) {}
                else Modifier.clickable(enabled = !(ready && busy), role = Role.Button, onClick = click),
            )
            .testTag(questRowTag(chest))
            .padding(horizontal = 16.dp, vertical = 8.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            MiniAppNodeIcon(kind = icon, tint = PompColors.InkSecondary, size = 19.dp)
            Text(name, fontSize = 16.5.sp, lineHeight = 21.5.sp, fontWeight = FontWeight.Medium, color = PompColors.Ink)
        }
        Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
            QuestBar(done = done, goal = goal, modifier = Modifier.weight(1f).padding(top = 9.dp))
            Box(
                Modifier
                    .size(60.dp, 36.dp)
                    .semantics { if (said != null) contentDescription = said },
            ) {
                DayChest(DAY_CHESTS[index % DAY_CHESTS.size], state)
            }
        }
    }
}

/** The number is drawn twice so that it stays readable over the fill and over the empty part. */
@Composable
private fun QuestBar(done: Int, goal: Int, modifier: Modifier = Modifier) {
    val shown = done.coerceIn(0, goal.coerceAtLeast(0))
    val fraction by animateFloatAsState(
        targetValue = if (goal > 0) shown / goal.toFloat() else 0f,
        animationSpec = tween(if (animationsOn()) 500 else 0),
        label = "quest-bar",
    )
    val text = "$shown / $goal"
    Box(
        modifier.height(24.dp).clip(RoundedCornerShape(12.dp)).background(PompColors.Divider),
        contentAlignment = Alignment.Center,
    ) {
        Text(text, fontSize = 14.sp, lineHeight = 18.sp, fontWeight = FontWeight.Bold, color = PompColors.InkSecondary)
        Box(
            Modifier
                .fillMaxWidth()
                .fillMaxHeight()
                .clearAndSetSemantics {}
                .drawWithContent {
                    val end = CornerRadius(size.height / 2f)
                    val filled = Path().apply {
                        addRoundRect(RoundRect(0f, 0f, size.width * fraction, size.height, topRightCornerRadius = end, bottomRightCornerRadius = end))
                    }
                    clipPath(filled) { this@drawWithContent.drawContent() }
                }
                .background(PompColors.Gold),
            contentAlignment = Alignment.Center,
        ) {
            Text(text, fontSize = 14.sp, lineHeight = 18.sp, fontWeight = FontWeight.Bold, color = BarInk)
        }
    }
}

/**
 * Takes 60x36 dp of its row and stands above it, as on the web, so the row
 * stays low. The canvas has room for the lid of an opened chest.
 */
@Composable
private fun DayChest(colors: ChestColors, state: QuestChest?) {
    val ready = state == QuestChest.READY
    val opened = state == QuestChest.OPENED
    val swing = if (ready && animationsOn()) readySwing() else null
    Box(Modifier.size(60.dp, 36.dp)) {
        if (ready) {
            Canvas(Modifier.matchParentSize()) {
                val centre = Offset(size.width / 2f, size.height - 22.dp.toPx())
                val radius = 40.dp.toPx()
                drawCircle(Brush.radialGradient(listOf(ReadyGlow, Color.Transparent), centre, radius), radius, centre)
            }
        }
        Canvas(
            Modifier
                .matchParentSize()
                .wrapContentSize(Alignment.BottomCenter, unbounded = true)
                .offset(y = 3.dp)
                .size(68.dp, 70.dp)
                .graphicsLayer {
                    alpha = if (opened) 0.5f else 1f
                    rotationZ = swing?.value ?: 0f
                    transformOrigin = TransformOrigin(0.5f, 0.65f)
                },
        ) {
            val width = 60.dp.toPx()
            translate(left = 4.dp.toPx(), top = size.height - width * CHEST_HEIGHT / CHEST_WIDTH) {
                chest(colors, opened, width)
            }
        }
    }
}

@Composable
private fun readySwing() = rememberInfiniteTransition(label = "quest-ready").animateFloat(
    initialValue = 0f,
    targetValue = 0f,
    animationSpec = infiniteRepeatable(
        keyframes {
            durationMillis = 1_800
            0f at 990 using LinearEasing
            -7f at 1_116
            6f at 1_260
            -4f at 1_404
            2f at 1_548
        },
    ),
    label = "quest-ready-swing",
)

/* ---------- drawings (our own, the same as on the web) ---------- */

private class ChestColors(val body: Color, val lid: Color, val dark: Color)

private val RED_CHEST = ChestColors(Color(0xFFC23A32), Color(0xFFDB4C42), Color(0xFF8E2620))
private val DAY_CHESTS = listOf(
    ChestColors(Color(0xFF2A8F62), Color(0xFF38AD79), Color(0xFF1B6646)),
    ChestColors(Color(0xFF2C7FB8), Color(0xFF3E9AD6), Color(0xFF1D5A85)),
    ChestColors(Color(0xFF8A5A2B), Color(0xFFA66B33), Color(0xFF5C3A18)),
)
private const val CHEST_WIDTH = 160f
private const val CHEST_HEIGHT = 132f
private val ReadyGlow = Color(0x99E9A916)
private val Brass = Color(0xFFF4B92E)
private val BrassDark = Color(0xFFD9970F)
private val Rivet = Color(0xFFB47A08)
private val Keyhole = Color(0xFFFFE3A0)

private fun svg(data: String) = lazy(LazyThreadSafetyMode.NONE) { PathParser().parsePathString(data).toPath() }
private val BodyStraps by svg("M12 61a9 9 0 0 1 9 -9h15v72H21a9 9 0 0 1 -9 -9zM124 52h15a9 9 0 0 1 9 9v54a9 9 0 0 1 -9 9h-15z")
private val BodyFeet by svg("M12 112v3a9 9 0 0 0 9 9h15v-12zM124 112v12h15a9 9 0 0 0 9 -9v-3z")
private val LidShape by svg("M12 54V40a32 32 0 0 1 32 -32h72a32 32 0 0 1 32 32v14z")
private val LidStraps by svg("M12 54V40A32 32 0 0 1 36 9v45zM124 54V9a32 32 0 0 1 24 31v14z")
private val KeyholeStem by svg("M78 61h4l1.5 8h-7z")
private val LanternRibs by svg("M30 5c-15 8 -15 28 0 36M30 5c15 8 15 28 0 36M30 5v36")

@Composable
private fun ChestArt(colors: ChestColors, opened: Boolean, modifier: Modifier) {
    Canvas(modifier) { chest(colors, opened, width = size.width) }
}

private fun DrawScope.chest(colors: ChestColors, opened: Boolean, width: Float) {
    scale(width / CHEST_WIDTH, pivot = Offset.Zero) {
        fun block(color: Color, x: Float, y: Float, w: Float, h: Float, r: Float = 0f) =
            drawRoundRect(color, Offset(x, y), Size(w, h), CornerRadius(r))
        block(colors.body, 12f, 52f, 136f, 72f, 9f)
        for (y in listOf(78f, 101f)) drawLine(colors.dark, Offset(12f, y), Offset(148f, y), 4f)
        drawPath(BodyStraps, Brass)
        drawPath(BodyFeet, BrassDark)
        for (x in listOf(24f, 136f)) for (y in listOf(72f, 100f)) drawCircle(Rivet, 4f, Offset(x, y))
        withTransform({
            if (opened) {
                rotate(-24f, Offset(19.5f, 55f))
                translate(0f, -8f)
            }
        }) {
            drawPath(LidShape, colors.lid)
            drawPath(LidStraps, Brass)
            drawLine(Color.White.copy(alpha = .35f), Offset(42f, 20f), Offset(118f, 20f), 5f, StrokeCap.Round)
            block(Brass, 8f, 48f, 144f, 9f)
            block(BrassDark, 8f, 54f, 144f, 3f)
        }
        block(Brass, 62f, 46f, 36f, 34f, 13f)
        block(colors.dark, 68f, 52f, 24f, 22f, 8f)
        drawCircle(Keyhole, 4f, Offset(80f, 60f))
        drawPath(KeyholeStem, Keyhole)
    }
}

/** The web's `.qs-lamps` picture is 132 units wide on 112 dp. */
private fun DrawScope.lantern(x: Float, grow: Float, drop: Float) {
    val unit = size.width / 132f
    withTransform({
        scale(unit, unit, Offset.Zero)
        translate(x, 0f)
        scale(grow, grow, Offset.Zero)
    }) {
        drawLine(Brass, Offset(30f, 0f), Offset(30f, drop), 2.5f)
        translate(top = drop) {
            drawRect(BrassDark, Offset(20f, 0f), Size(20f, 6f))
            drawRect(BrassDark, Offset(20f, 40f), Size(20f, 6f))
            drawRoundRect(Color(0xFFF7C64A), Offset(4f, 5f), Size(52f, 36f), CornerRadius(18f))
            drawPath(LanternRibs, BrassDark, style = Stroke(2.5f))
            for ((from, to) in listOf(26f to 60f, 30f to 64f, 34f to 60f)) {
                drawLine(Brass, Offset(from, 46f), Offset(from, to), 2.5f, StrokeCap.Round)
            }
        }
    }
}

/* ---------- small helpers ---------- */

/** The day ends at the learner's midnight; counted here, because a saved map has an old remainder. */
internal fun CourseQuests.endsAtMillis(zone: ZoneId = ZoneId.systemDefault()): Long? = runCatching {
    LocalDate.parse(localDay).plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli()
}.getOrNull()

private fun animationsOn() = ValueAnimator.areAnimatorsEnabled()

/** White clock and battery over the red band; restored on leave. */
@Composable
private fun LightStatusBarIcons() {
    val view = LocalView.current
    DisposableEffect(view) {
        val window = view.context.authActivity()?.window
        val bars = window?.let { WindowCompat.getInsetsController(it, view) }
        val before = bars?.isAppearanceLightStatusBars
        bars?.isAppearanceLightStatusBars = false
        onDispose { before?.let { bars.isAppearanceLightStatusBars = it } }
    }
}

private val PAGE_WIDTH = 520.dp
private const val MINUTE_MILLIS = 60_000L
private const val TICK_MILLIS = 30_000L
