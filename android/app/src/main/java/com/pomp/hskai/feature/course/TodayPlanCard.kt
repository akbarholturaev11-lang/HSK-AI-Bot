package com.pomp.hskai.feature.course

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentSize
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompTextStyles
import com.pomp.hskai.domain.model.CourseToday
import com.pomp.hskai.domain.model.QuestChest
import com.pomp.hskai.domain.model.TodayTask
import com.pomp.hskai.domain.model.TodayTaskAccess

private val NodeSize = 34.dp
private val NodeSwing = 9.dp
private val PathPadding = 9.dp
internal const val PLAN_CHEST_TAG = "plan-chest"
internal const val PLAN_CHEST_BUTTON_TAG = "plan-chest-button"

@Composable
private fun planSurface(): Color = if (PompColors.IsDark) PompColors.PaperRaised else PompColors.Ink

@Composable
private fun planPrimaryInk(): Color = if (PompColors.IsDark) PompColors.Ink else Color.White

@Composable
private fun planTrackIdle(): Color = if (PompColors.IsDark) PompColors.Divider.copy(alpha = 0.72f) else Color.White.copy(alpha = 0.16f)

@Composable
private fun planNodeIdleFill(): Color = if (PompColors.IsDark) Color(0xFF0E4D6B) else Color.White.copy(alpha = 0.09f)

@Composable
private fun planNodeIdleBorder(): Color = if (PompColors.IsDark) PompColors.Divider else Color.White.copy(alpha = 0.20f)

@Composable
private fun planNodeIdleInk(): Color = if (PompColors.IsDark) PompColors.InkSecondary else Color.White.copy(alpha = 0.60f)

@Composable
private fun planHeaderInk(): Color = if (PompColors.IsDark) PompColors.InkSecondary else Color.White.copy(alpha = 0.70f)

@Composable
private fun planLabelInk(): Color = if (PompColors.IsDark) PompColors.InkSecondary else Color.White.copy(alpha = 0.66f)

@Composable
private fun planLockedInk(): Color = if (PompColors.IsDark) PompColors.InkDisabled else Color.White.copy(alpha = 0.38f)

@Composable
internal fun TodayPlanCard(
    today: CourseToday,
    onTask: (TodayTask) -> Unit,
    modifier: Modifier = Modifier,
    /** The Quests chest that waits; while it does, opening it is the card's only main action. */
    chest: QuestChest? = null,
    onOpenChest: () -> Unit = {},
    seen: QuestsSeen? = null,
    /** ALR-39: the day's first lesson gives twice its XP, so its step says so. */
    doubleXp: Boolean = false,
) {
    val tasks = today.tasks
    if (tasks.isEmpty()) return
    val landing = remember { Animatable(1f) }
    LaunchedEffect(chest) {
        if (seen?.lands(chest?.let { it.day + it.kind }.orEmpty()) == true && questMotionOn()) {
            landing.snapTo(0f)
            landing.animateTo(1f, tween(550, easing = LinearEasing))
        }
    }
    val nextIndex = remember(tasks, chest) { if (chest != null) -1 else tasks.indexOfFirst { !it.done && it.available } }
    val chestIndex = remember(tasks, chest) { planChestIndex(tasks, chest) }
    val doubleIndex = remember(tasks, doubleXp) { if (doubleXp) tasks.indexOfFirst { it.type == "continue_lesson" && !it.done } else -1 }

    Surface(
        color = planSurface(),
        shape = RoundedCornerShape(18.dp),
        border = if (PompColors.IsDark) BorderStroke(1.dp, PompColors.Divider) else null,
        modifier = modifier
            .fillMaxWidth()
            .padding(start = 16.dp, end = 16.dp, bottom = 10.dp),
    ) {
        Box {
            Column(
                modifier = Modifier.padding(start = 14.dp, end = 14.dp, top = 12.dp, bottom = 14.dp),
            ) {
                PlanHeader(today)
                PlanPath(tasks = tasks, nextIndex = nextIndex, chestIndex = chestIndex, doubleIndex = doubleIndex, onTask = onTask, onOpenChest = onOpenChest) { landing.value }
                when {
                    chest != null -> PlanChestButton(yesterday = chest.yesterday, onClick = onOpenChest)
                    today.complete -> PlanDoneRow()
                    nextIndex >= 0 -> PlanGoButton(onClick = { onTask(tasks[nextIndex]) })
                }
            }
        }
    }
}

@Composable
private fun PlanHeader(today: CourseToday) {
    val primaryInk = planPrimaryInk()
    Row(verticalAlignment = Alignment.CenterVertically) {
        MiniAppNodeIcon(
            kind = if (today.complete) CourseNodeIconKind.CircleCheck else CourseNodeIconKind.TargetArrow,
            tint = if (today.complete) PompColors.PlanDone else PompColors.Gold,
            size = 13.dp,
        )
        Spacer(Modifier.width(5.dp))
        Text(
            text = buildAnnotatedString {
                append(stringResource(R.string.today_plan_label))
                append(' ')
                withStyle(SpanStyle(color = primaryInk, fontWeight = FontWeight.SemiBold)) {
                    append(today.doneXp.toString())
                }
                append("/${today.goalXp} XP")
            },
            style = MaterialTheme.typography.labelSmall.copy(fontSize = 11.5.sp),
            fontWeight = FontWeight.Medium,
            color = planHeaderInk(),
        )
    }
}

@Composable
private fun PlanPath(
    tasks: List<TodayTask>,
    nextIndex: Int,
    chestIndex: Int,
    doubleIndex: Int,
    onTask: (TodayTask) -> Unit,
    onOpenChest: () -> Unit,
    landing: () -> Float,
) {
    Box(modifier = Modifier.fillMaxWidth().padding(top = 6.dp).padding(vertical = PathPadding)) {
        PlanTrail(tasks)
        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top) {
            tasks.forEachIndexed { index, task ->
                PlanStep(
                    task = task,
                    index = index,
                    isNext = index == nextIndex,
                    hasChest = index == chestIndex,
                    doubled = index == doubleIndex,
                    landing = landing,
                    onTask = onTask,
                    onOpenChest = onOpenChest,
                    modifier = Modifier.weight(1f),
                )
            }
        }
    }
}

@Composable
private fun BoxScope.PlanTrail(tasks: List<TodayTask>) {
    if (tasks.size < 2) return
    val idle = planTrackIdle()
    Canvas(modifier = Modifier.matchParentSize()) {
        val cell = size.width / tasks.size
        val centreY = NodeSize.toPx() / 2f
        val swing = NodeSwing.toPx()
        fun cx(index: Int) = cell * (index + 0.5f)
        fun cy(index: Int) = centreY + if (index % 2 == 0) -swing else swing

        for (index in 1 until tasks.size) {
            val ax = cx(index - 1)
            val ay = cy(index - 1)
            val bx = cx(index)
            val by = cy(index)
            val mx = (ax + bx) / 2f
            val segment = Path().apply {
                moveTo(ax, ay)
                cubicTo(mx, ay, mx, by, bx, by)
            }
            drawPath(
                path = segment,
                color = if (tasks[index - 1].done) PompColors.Jade else idle,
                style = Stroke(width = 3.dp.toPx(), cap = StrokeCap.Round),
            )
        }
    }
}

@Composable
private fun RowScope.PlanStep(
    task: TodayTask,
    index: Int,
    isNext: Boolean,
    hasChest: Boolean,
    doubled: Boolean,
    onTask: (TodayTask) -> Unit,
    onOpenChest: () -> Unit,
    modifier: Modifier = Modifier,
    landing: () -> Float = { 1f },
) {
    val locked = !task.available && !task.done
    val label = todayTaskLabel(task)
    Column(
        modifier = modifier.widthIn(min = 56.dp).offset(y = if (index % 2 == 0) -NodeSwing else NodeSwing),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Top,
    ) {
        if (hasChest) PlanChestNode(landing, onOpenChest) else PlanNode(task, isNext, if (doubled) "$label, 2× XP" else label, doubled) { onTask(task) }
        Spacer(Modifier.height(4.dp))
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall.copy(fontSize = 10.5.sp, lineHeight = 13.sp),
            fontWeight = if (hasChest) FontWeight.Bold else FontWeight.Medium,
            color = if (hasChest) planPrimaryInk() else if (locked) planLockedInk() else planLabelInk(),
            textAlign = TextAlign.Center,
            modifier = Modifier.widthIn(max = 72.dp),
        )
    }
}

@Composable
private fun PlanNode(
    task: TodayTask,
    isNext: Boolean,
    label: String,
    doubled: Boolean,
    onClick: () -> Unit,
) {
    val fill = when {
        task.done -> PompColors.Jade
        isNext -> PompColors.Gold
        else -> planNodeIdleFill()
    }
    val border = when {
        task.done -> PompColors.Jade
        isNext -> PompColors.Gold
        else -> planNodeIdleBorder()
    }
    val ink = when {
        task.done -> planPrimaryInk()
        isNext -> PompColors.PlanOnGold
        else -> planNodeIdleInk()
    }
    val dimmed = !task.available && !task.done

    Box(modifier = Modifier.graphicsLayer { alpha = if (dimmed) 0.5f else 1f }) {
        Surface(
            onClick = onClick,
            enabled = !task.done && task.available,
            shape = CircleShape,
            color = fill,
            border = BorderStroke(1.5.dp, border),
            modifier = Modifier.size(NodeSize).semantics { contentDescription = label },
        ) {
            Box(contentAlignment = Alignment.Center) {
                MiniAppNodeIcon(kind = todayTaskIcon(task), tint = ink, size = 17.dp)
            }
        }
        if (doubled) DoubleXpMark(Modifier.align(Alignment.TopEnd).offset(x = 17.dp, y = (-2).dp))
    }
}

/** The chest stands where the tick of the last finished step was; yesterday's has no step in today's plan. */
internal fun planChestIndex(tasks: List<TodayTask>, chest: QuestChest?): Int =
    if (chest == null || chest.yesterday) -1 else tasks.indexOfLast { it.done }

@Composable
private fun PlanChestNode(landing: () -> Float, onClick: () -> Unit) {
    val label = stringResource(R.string.hsk_course_quests_open)
    Box(
        Modifier
            .size(NodeSize)
            .clip(CircleShape)
            .clickable(role = Role.Button, onClick = onClick)
            .semantics { contentDescription = label }
            .testTag(PLAN_CHEST_TAG),
    )
    // Larger than its step, as on the web, without moving the path or the label.
    QuestChestArt(
        Modifier.height(0.dp).wrapContentSize(Alignment.BottomCenter, unbounded = true).offset(y = 2.dp).size(46.dp, 38.dp)
            .questLanding(landing),
        ready = true, glow = 9.dp,
    )
}

@Composable
private fun PlanChestButton(yesterday: Boolean, onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(12.dp),
        color = PompColors.Gold,
        modifier = Modifier.fillMaxWidth().padding(top = 10.dp).testTag(PLAN_CHEST_BUTTON_TAG),
    ) {
        Row(
            modifier = Modifier.heightIn(min = 44.dp).padding(horizontal = 14.dp, vertical = 9.dp),
            horizontalArrangement = Arrangement.spacedBy(7.dp, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            QuestChestArt(Modifier.size(30.dp, 25.dp))
            Text(
                text = stringResource(if (yesterday) R.string.hsk_course_quests_yesterday else R.string.hsk_course_quests_open),
                style = MaterialTheme.typography.labelLarge.copy(fontSize = 14.sp),
                fontWeight = FontWeight.Bold,
                color = PompColors.PlanOnGold,
            )
        }
    }
}

@Composable
private fun PlanGoButton(onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(12.dp),
        color = PompColors.Gold,
        modifier = Modifier.fillMaxWidth().padding(top = 10.dp),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = stringResource(R.string.today_plan_go),
                style = MaterialTheme.typography.labelLarge.copy(fontSize = 13.5.sp),
                fontWeight = FontWeight.SemiBold,
                color = PompColors.PlanOnGold,
            )
            Spacer(Modifier.width(6.dp))
            MiniAppNodeIcon(kind = CourseNodeIconKind.ArrowRight, tint = PompColors.PlanOnGold, size = 16.dp)
        }
    }
}

@Composable
private fun PlanDoneRow() {
    val dashed = PompColors.PlanDone.copy(alpha = 0.55f)
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(top = 10.dp)
            .drawBehind {
                drawRoundRect(
                    color = dashed,
                    cornerRadius = CornerRadius(12.dp.toPx(), 12.dp.toPx()),
                    style = Stroke(width = 1.5.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(6.dp.toPx(), 5.dp.toPx()))),
                )
            }
            .padding(horizontal = 14.dp, vertical = 11.dp),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        MiniAppNodeIcon(kind = CourseNodeIconKind.CircleCheck, tint = PompColors.PlanDone, size = 16.dp)
        Spacer(Modifier.width(6.dp))
        Text(
            text = stringResource(R.string.today_plan_done),
            style = MaterialTheme.typography.labelLarge.copy(fontSize = 13.5.sp),
            fontWeight = FontWeight.SemiBold,
            color = PompColors.PlanDone,
        )
    }
}

private fun todayTaskIcon(task: TodayTask): CourseNodeIconKind = when {
    task.done -> CourseNodeIconKind.Check
    !task.available -> CourseNodeIconKind.Lock
    task.access == TodayTaskAccess.AD -> CourseNodeIconKind.PlayerPlay
    task.type == "continue_lesson" -> CourseNodeIconKind.Book2
    task.type == "mistake_review" -> CourseNodeIconKind.AlertTriangle
    task.type == "mock_exam" -> CourseNodeIconKind.Certificate
    task.type == "voice_dialog" -> CourseNodeIconKind.Microphone
    task.type == "skill_drill" -> CourseNodeIconKind.Cards
    else -> CourseNodeIconKind.Circle
}

@Composable
private fun todayTaskLabel(task: TodayTask): String = when (task.type) {
    "continue_lesson" -> {
        val part = task.ref.orEmpty().split(":").getOrNull(1).orEmpty()
        if (part.isBlank()) stringResource(R.string.today_task_part)
        else stringResource(R.string.today_task_part_n, part)
    }
    "mistake_review" -> stringResource(R.string.today_task_mistakes)
    "mock_exam" -> stringResource(R.string.today_task_test)
    "voice_dialog" -> stringResource(R.string.today_task_talk)
    "skill_drill" -> if (task.skill == "pronunciation") {
        stringResource(R.string.today_task_pron)
    } else {
        stringResource(R.string.today_task_chars)
    }
    else -> ""
}
