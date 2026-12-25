package com.pomp.hskai.feature.lesson

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.min
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.HskDepthButton
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.PandaScene
import com.pomp.hskai.core.design.components.hskMotionOff
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.data.api.LearningLoopGoal
import com.pomp.hskai.data.api.LearningLoopMission
import com.pomp.hskai.domain.model.CourseLesson
import com.pomp.hskai.domain.model.CourseUnit
import com.pomp.hskai.domain.model.LessonStatus
import com.pomp.hskai.feature.moments.HybridLooks
import com.pomp.hskai.feature.moments.ResultRed
import com.pomp.hskai.feature.moments.StoryHero
import com.pomp.hskai.feature.moments.StoryLook
import com.pomp.hskai.feature.moments.StoryPal
import com.pomp.hskai.feature.rating.ratingLevelLabel
import kotlinx.coroutines.delay

/**
 * How far the learner is in the HSK lesson of this part (owner, 2026-12-25):
 * the parts finished with this one, and how many were finished before it.
 */
data class LessonWay(val title: String, val done: Int, val from: Int, val total: Int) {
    companion object {
        /** [units] are the map's from before the lesson; a repeated part moves nothing. */
        fun of(units: List<CourseUnit>, lesson: CourseLesson): LessonWay? {
            val unit = units.firstOrNull { unit -> unit.lessons.any { it.order == lesson.order } } ?: return null
            if (unit.lessons.size < 2) return null
            val from = unit.lessons.count { it.status == LessonStatus.DONE }
            val fresh = unit.lessons.first { it.order == lesson.order }.status != LessonStatus.DONE
            return LessonWay(unit.title, done = from + if (fresh) 1 else 0, from = from, total = unit.lessons.size)
        }
    }
}

/** The mission's sentence, unless the card under it already says the same. */
internal fun LearningLoopMission.sentence(): String =
    statement.takeUnless { translation.isNotBlank() && translation.trim() in it }.orEmpty()

/** The figures land first ([com.pomp.hskai.feature.moments.ResultPage]); then the line goes on. */
private const val WAY_STARTS_MS = 1950L

/** «7-dars · 你好 — 3 / 5»: the line goes on from where the learner was. */
@Composable
internal fun LessonWayLine(way: LessonWay, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val still = remember(context) { hskMotionOff(context) } || way.done == way.from
    val share = remember(way) { Animatable((if (still) way.done else way.from).toFloat() / way.total) }
    val cues = rememberHskCues()
    LaunchedEffect(way) {
        if (still) return@LaunchedEffect
        delay(WAY_STARTS_MS)
        cues.play(if (way.done == way.total) HskMoment.FULL else HskMoment.FILL)
        share.animateTo(way.done.toFloat() / way.total, tween(700, easing = CubicBezierEasing(.3f, .85f, .3f, 1f)))
    }
    StepBar(way.title, way.done, way.total, share.value, WayGreen, modifier.testTag("lesson-way"))
}

@Composable
private fun StepBar(label: String, value: Int, total: Int, share: Float, color: Color, modifier: Modifier = Modifier) {
    val figures = "$value / $total"
    Column(modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = "$label, $figures" }) {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(
                label, fontSize = 16.sp, lineHeight = 21.sp, fontWeight = FontWeight.ExtraBold, color = HybridLooks.InkSoft,
                maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f),
            )
            Text(figures, fontSize = 16.sp, lineHeight = 21.sp, fontWeight = FontWeight.ExtraBold, color = HybridLooks.Ink)
        }
        Box(Modifier.padding(top = 8.dp).fillMaxWidth().height(16.dp).clip(RoundedCornerShape(8.dp)).background(HybridLooks.Empty)) {
            Box(Modifier.fillMaxWidth(share.coerceIn(0f, 1f)).fillMaxHeight().background(color, RoundedCornerShape(8.dp)))
        }
    }
}

private val WayGreen = Color(0xFF58B368)

/** A step after the result, in the result's own light layout: the Panda, one thought, one button. */
@Composable
private fun StepPage(
    pal: StoryPal,
    scene: PandaScene,
    title: String,
    primary: String,
    onPrimary: () -> Unit,
    footnote: String = "",
    content: @Composable ColumnScope.() -> Unit,
) {
    val context = LocalContext.current
    val motionOff = remember(context) { hskMotionOff(context) }
    BoxWithConstraints(Modifier.fillMaxSize().background(Color.White).navigationBarsPadding().testTag("result-step")) {
        val short = maxHeight < 620.dp
        val hero = if (short) maxHeight * 0.24f else min(maxHeight * 0.38f, 320.dp)
        Column(Modifier.fillMaxSize()) {
            Column(
                modifier = Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                StoryHero(
                    pal = pal, scene = scene, cue = "step-$title", motionOff = motionOff, toWhite = true,
                    pandaBottom = 24.dp, modifier = Modifier.fillMaxWidth().height(hero),
                )
                Column(
                    modifier = Modifier.widthIn(max = 430.dp).fillMaxWidth().padding(horizontal = 20.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(if (short) 8.dp else 14.dp),
                ) {
                    if (title.isNotBlank()) Text(
                        title, fontSize = 28.sp, lineHeight = 32.sp, fontWeight = FontWeight.Black, color = pal.ink,
                        textAlign = TextAlign.Center, modifier = Modifier.padding(top = if (short) 4.dp else 10.dp).semantics { heading() },
                    )
                    content()
                    Spacer(Modifier.height(2.dp))
                }
            }
            Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                if (footnote.isNotBlank()) Soft(footnote, Modifier.padding(bottom = 10.dp))
                HskDepthButton(text = primary, color = ResultRed, contentColor = Color.White, onClick = onPrimary)
            }
        }
    }
}

@Composable
private fun Soft(text: String, modifier: Modifier = Modifier, strong: Boolean = false) = Text(
    text, fontSize = if (strong) 17.sp else 15.sp, lineHeight = if (strong) 23.sp else 20.sp, color = HybridLooks.InkSoft,
    fontWeight = if (strong) FontWeight.SemiBold else FontWeight.Normal, textAlign = TextAlign.Center, modifier = modifier,
)

/**
 * The result's second step: the mission when the Learning Loop sent one (it
 * takes the topic's place), then the review of a mistake if there was one.
 * "Endi qila olasiz" only after the server verified a first unaided answer in
 * this task's mode, and then with that mode named; nothing is overstated.
 */
@Composable
internal fun LearnedStep(outcome: LessonOutcome.Completed, showTodayPlanHint: Boolean, primary: String, onNext: () -> Unit) {
    val mission = outcome.learningLoop?.mission
    val result = outcome.learningResult
    val pal = StoryLook.VIOLET
    val next = outcome.learningLoop?.nextQuestion.orEmpty()
    StepPage(
        pal = pal,
        scene = PandaScene.Read,
        title = when {
            mission == null -> result?.title.orEmpty()
            mission.demonstrated -> stringResource(R.string.hsk_course_learning_loop_status_demonstrated)
            else -> stringResource(R.string.hsk_course_learning_loop_status_practised)
        },
        primary = primary,
        onPrimary = onNext,
        footnote = if (next.isBlank()) "" else "${stringResource(R.string.hsk_course_learning_loop_next_learn)}: $next",
    ) {
        if (mission != null) Mission(mission, outcome.learningLoop?.goal, pal)
        else if (result != null && result.subtitle.isNotBlank() && result.subtitle != result.title) Soft(result.subtitle, strong = true)
        val review = result?.review
        if (review != null) {
            HorizontalDivider(color = HybridLooks.Empty)
            Text(stringResource(R.string.hsk_course_learning_result_review), fontSize = 15.sp, fontWeight = FontWeight.Bold, color = pal.ink)
            Soft(review.prompt)
            Text(review.correction, fontSize = 20.sp, lineHeight = 27.sp, fontWeight = FontWeight.Bold, color = HybridLooks.Ink, textAlign = TextAlign.Center)
        }
        when {
            result == null -> Unit
            review != null -> Soft(stringResource(R.string.hsk_course_learning_result_review_hint))
            showTodayPlanHint -> Soft(stringResource(R.string.hsk_course_learning_result_next_hint))
        }
    }
}

@Composable
private fun ColumnScope.Mission(mission: LearningLoopMission, goal: LearningLoopGoal?, pal: StoryPal) {
    mission.sentence().takeIf(String::isNotBlank)?.let { Soft(it, strong = true) }
    Column(
        modifier = Modifier.fillMaxWidth().background(pal.soft, RoundedCornerShape(20.dp)).padding(horizontal = 14.dp, vertical = 12.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Text(mission.zh, fontSize = 38.sp, lineHeight = 46.sp, fontWeight = FontWeight.SemiBold, color = pal.ink, textAlign = TextAlign.Center)
        if (mission.pinyin.isNotBlank()) Text(mission.pinyin, fontSize = 18.sp, fontWeight = FontWeight.SemiBold, color = pal.ink, textAlign = TextAlign.Center)
        if (mission.translation.isNotBlank()) Text(mission.translation, fontSize = 17.sp, lineHeight = 23.sp, color = HybridLooks.Ink, textAlign = TextAlign.Center)
    }
    if (mission.demonstrated) Soft(
        stringResource(if (mission.tiles) R.string.hsk_course_learning_loop_mode_tiles else R.string.hsk_course_learning_loop_mode_choice),
    )
    when (goal) {
        is LearningLoopGoal.Exam -> StepBar(
            label = stringResource(R.string.hsk_course_learning_loop_goal_exam).replace("{level}", ratingLevelLabel(goal.level)),
            value = goal.seen, total = goal.total, share = goal.seen.toFloat() / goal.total, color = pal.top,
            modifier = Modifier.testTag("level-words"),
        )
        is LearningLoopGoal.Tasks -> Soft(stringResource(R.string.hsk_course_learning_loop_goal_tasks).replace("{count}", "${goal.count}"))
        null -> Unit
    }
}

/** `transition: transform .7s cubic-bezier(.3,.85,.3,1)` on `.ru-row`. */
private val RankSlideEase = CubicBezierEasing(.3f, .85f, .3f, 1f)

/** One row plus the gap under it — how far a swap moves a row. */
private val RANK_ROW_PITCH = 60.dp

/**
 * The Mini App's rank board: who is above, you, and the learner this lesson
 * overtook. Without names it stays the plain before/after line rather than
 * inventing a board nobody can read.
 *
 * When the board is there, you and the learner you passed start in each
 * other's places and swap (`.ru-row` with `data-from`), so the overtaking is
 * seen rather than only read.
 */
@Composable
internal fun RankUpStep(rankUp: LessonRankUp, board: LessonRankBoard?, slideAfter: Long, primary: String, onNext: () -> Unit) {
    val pal = StoryLook.INDIGO
    StepPage(pal, PandaScene.Celebration, stringResource(R.string.lesson_rank_title), primary, onNext) {
        Soft(
            if (board != null) stringResource(R.string.lesson_rank_sub, board.passedName) else "#${rankUp.before} → #${rankUp.after}",
            strong = true,
        )
        if (board == null) return@StepPage
        val slide = remember { Animatable(0f) }
        LaunchedEffect(Unit) {
            delay(slideAfter)
            slide.animateTo(1f, tween(durationMillis = 700, easing = RankSlideEase))
        }
        val me = board.rows.indexOfFirst { it.isMe }
        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            board.rows.forEachIndexed { index, row ->
                // You come up from the passed learner's row; they drop from yours.
                val from = when {
                    row.isMe -> 1f
                    me >= 0 && index == me + 1 -> -1f
                    else -> 0f
                }
                RankRow(row, pal, Modifier.zIndex(if (row.isMe) 1f else 0f).graphicsLayer {
                    translationY = from * (1f - slide.value) * RANK_ROW_PITCH.toPx()
                })
            }
        }
    }
}

@Composable
private fun RankRow(row: LessonRankRow, pal: StoryPal, modifier: Modifier = Modifier) {
    val ink = if (row.isMe) Color.White else HybridLooks.Ink
    val soft = if (row.isMe) Color.White else HybridLooks.InkSoft
    Row(
        modifier = modifier.fillMaxWidth().background(if (row.isMe) PompColors.LightCinnabar else pal.soft, RoundedCornerShape(14.dp))
            .padding(horizontal = 13.dp, vertical = 11.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("${row.rank}", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = soft)
        Box(Modifier.size(32.dp).background(Color.White, RoundedCornerShape(9.dp)), contentAlignment = Alignment.Center) {
            Text(row.avatar, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = if (row.isMe) PompColors.LightCinnabarDark else pal.ink)
        }
        Text(
            row.name, fontSize = 16.sp, fontWeight = if (row.isMe) FontWeight.Bold else FontWeight.Normal, color = ink,
            maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f),
        )
        Text("${row.xp}", fontSize = 15.sp, fontWeight = FontWeight.SemiBold, color = soft)
    }
}
