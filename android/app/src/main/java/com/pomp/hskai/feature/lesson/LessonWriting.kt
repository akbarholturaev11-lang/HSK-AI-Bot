package com.pomp.hskai.feature.lesson

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskSceneBackground
import com.pomp.hskai.core.design.components.HskStageHeading
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.core.hanzi.HanziGrid
import com.pomp.hskai.core.hanzi.StrokeMatcher
import com.pomp.hskai.core.hanzi.handwriting
import com.pomp.hskai.core.hanzi.parseStroke
import com.pomp.hskai.domain.model.WritingTask
import kotlin.math.atan2
import kotlinx.coroutines.delay

/**
 * A character drawn with the finger inside a lesson, the native twin of
 * `hsk-writing-card.js` (owner-approved mock-up A, sheet 2, 2026-12-22).
 *
 * After [TRIES] wrong tries at a stroke the card draws it and goes on: nothing
 * is lost and nothing is graded. The state only counts strokes; the lesson's
 * place, score, hearts and run never see it.
 */
data class LessonWritingState(
    val task: WritingTask,
    /** The stroke that comes next; everything before it is on the card. */
    val index: Int = task.given,
    /** Wrong tries at this stroke. */
    val misses: Int = 0,
    /** Strokes the card had to draw. */
    val shown: Int = 0,
    /** The card is drawing the current stroke; the finger waits. */
    val telling: Boolean = false,
    /** The last try was the right stroke from the wrong end. */
    val backwards: Boolean = false,
    /** Bumped on every accepted stroke and on every refused one. */
    val accepted: Int = 0,
    val refused: Int = 0,
    /** The second showing of a skipped card, in front of the card the lesson is on. */
    val again: Boolean = false,
) {
    val done: Boolean get() = index >= task.outlines.size
    val acceptsStrokes: Boolean get() = !done && !telling
    /** At least one stroke is the learner's own. */
    val drawn: Boolean get() = accepted > 0

    /** One stroke of the finger, in the character's own grid. */
    fun judge(points: List<Offset>): LessonWritingState {
        if (!acceptsStrokes || points.zipWithNext { a, b -> (b - a).getDistance() }.sum() < TAP) return this
        val result = StrokeMatcher.match(points, task.medians.map { line -> line.map { Offset(it.first, it.second) } }, index, outlineVisible = true)
        if (result.isMatch) return next().copy(accepted = accepted + 1)
        val tell = misses + 1 >= TRIES
        return copy(
            misses = misses + 1,
            refused = refused + 1,
            telling = tell,
            shown = shown + if (tell) 1 else 0,
            backwards = result.isBackwards && !tell,
        )
    }

    /** The card has drawn the stroke. */
    fun told(): LessonWritingState = if (telling) next() else this

    private fun next() = copy(index = index + 1, misses = 0, telling = false, backwards = false)

    companion object {
        const val TRIES = 3
        const val REVEAL_MILLIS = 620L
        const val SETTLE_MILLIS = 260L
        /** A longer meaning does not fit in one line above the card. */
        const val WORD_MAX = 18
        /** Shorter than this, in grid units, is a touch and not a try. */
        private const val TAP = 30f

        /** The first sense is enough to know which word it is; blank when it is too long. */
        fun shortMeaning(meaning: String): String =
            meaning.split(';', ',', '(').first().trim().takeIf { it.length <= WORD_MAX }.orEmpty()
    }
}

/** A skipped drawing waits for the card at [at]. */
internal data class WritingLater(val task: WritingTask, val at: Int)

/** Cards between a skipped drawing and its return. */
private const val WRITING_BACK = 3

/**
 * Where a drawing skipped on [index] comes back: three cards later, before the
 * final checks and before the last card. Null when no other card would stand
 * between.
 */
internal fun writingReturn(index: Int, cards: Int, checksAt: Int): Int? =
    minOf(index + 1 + WRITING_BACK, checksAt, cards - 1).takeIf { it > index + 1 }

@Composable
internal fun LessonWriting(
    state: LessonUiState,
    writing: LessonWritingState,
    onStroke: (List<Offset>) -> Unit,
    onSkip: () -> Unit,
    onContinue: () -> Unit,
    onPlayAudio: (String) -> Unit,
    onOpenPinyinSettings: () -> Unit,
) {
    val task = writing.task
    val cues = rememberHskCues()
    val play by rememberUpdatedState(onPlayAudio)
    LaunchedEffect(task, writing.again) {
        delay(SPEAK_DELAY_MILLIS)
        play(task.hanzi)
    }
    LaunchedEffect(writing.accepted) {
        if (writing.accepted > 0) cues.play(if (writing.done) HskMoment.RIGHT1 else HskMoment.TILE)
    }
    // The finished character is seen for a moment before the panel comes up.
    var settled by remember(task, writing.again) { mutableStateOf(false) }
    LaunchedEffect(writing.done) {
        if (writing.done) {
            delay(LessonWritingState.SETTLE_MILLIS)
            settled = true
        }
    }
    val word = LessonWritingState.shortMeaning(task.meaning)
    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val panelMax = maxHeight * 0.55f
        // On a short screen the way around moves up beside the word: the square
        // has to stay large enough for a finger.
        val compact = maxHeight < COMPACT_HEIGHT
        HskSceneBackground(Modifier.fillMaxSize())
        Column(modifier = Modifier.fillMaxSize()) {
            LessonTopBar(
                progress = state.progress,
                onOpenPinyinSettings = onOpenPinyinSettings,
                counter = state.studyCounter,
                heat = state.rhythm?.heat ?: 0,
            )
            HskStageHeading(
                when {
                    task.recall -> stringResource(R.string.writing_card_recall)
                    word.isEmpty() -> stringResource(R.string.writing_card_trace_short)
                    else -> stringResource(R.string.writing_card_trace, word)
                },
            )
            Row(
                modifier = Modifier.fillMaxWidth().padding(horizontal = PompSpacing.Large, vertical = if (compact) PompSpacing.XSmall else PompSpacing.Medium),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
            ) {
                ShellSpeaker(loading = state.isAudioLoading, onClick = { onPlayAudio(task.hanzi) })
                Column(Modifier.weight(1f)) {
                    if (task.pinyin.isNotBlank()) {
                        Text(task.pinyin, fontSize = 14.sp, lineHeight = 19.sp, fontWeight = FontWeight.Medium, color = PompColors.InkSecondary)
                    }
                    Text(
                        text = writingWord(task, hidden = task.recall && !writing.done),
                        fontFamily = FontFamily.SansSerif,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 27.sp,
                        lineHeight = 36.sp,
                        color = PompColors.Ink,
                    )
                }
                if (compact) WritingSkip(!writing.done, onSkip)
            }
            BoxWithConstraints(
                modifier = Modifier.weight(1f).fillMaxWidth().padding(horizontal = PompSpacing.Large),
                contentAlignment = Alignment.TopCenter,
            ) {
                val side = minOf(maxWidth, maxHeight, 340.dp)
                Surface(
                    color = PompColors.PaperRaised,
                    shape = RoundedCornerShape(24.dp),
                    border = BorderStroke(2.dp, PompColors.Divider),
                    modifier = Modifier.size(side),
                ) {
                    WritingSquare(writing, onStroke, Modifier.fillMaxSize())
                    // Over the square's own margin, so it takes no room from it.
                    Box(contentAlignment = Alignment.BottomCenter) {
                        Text(
                            text = if (writing.backwards) stringResource(R.string.writing_miss_backwards) else "",
                            fontSize = 14.sp,
                            lineHeight = 18.sp,
                            fontWeight = FontWeight.Bold,
                            textAlign = TextAlign.Center,
                            color = PompColors.CinnabarInk,
                            modifier = Modifier
                                .padding(horizontal = PompSpacing.Medium, vertical = PompSpacing.XSmall)
                                .semantics { liveRegion = LiveRegionMode.Polite },
                        )
                    }
                }
            }
            if (writing.done && settled) {
                FeedbackPanel(
                    answer = AnswerState.Checked(true, ""),
                    offerHelp = false,
                    // A drawing can be the lesson's last card.
                    submitting = state.isSubmitting,
                    onAdvance = onContinue,
                    onAskAssistant = null,
                    maxHeight = panelMax,
                    title = if (writing.drawn) null else stringResource(R.string.hsk_common_action_done),
                )
            } else {
                Column(
                    modifier = Modifier.navigationBarsPadding().padding(PompSpacing.Large),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    if (!compact) WritingSkip(!writing.done, onSkip)
                    LessonActionButton(text = stringResource(R.string.hsk_course_check), enabled = false, onClick = {})
                }
            }
        }
    }
}

@Composable
private fun WritingSkip(enabled: Boolean, onSkip: () -> Unit) {
    TextButton(onClick = onSkip, enabled = enabled, modifier = Modifier.heightIn(min = 48.dp).testTag(WRITING_SKIP_TAG)) {
        Text(
            text = stringResource(R.string.hsk_course_pronunciation_skip),
            fontSize = 15.sp,
            lineHeight = 20.sp,
            fontWeight = FontWeight.Bold,
            color = PompColors.InkSecondary,
        )
    }
}

/** The word with its drawn character in blue, or a blank in its place. */
private fun writingWord(task: WritingTask, hidden: Boolean): AnnotatedString = buildAnnotatedString {
    task.hanzi.forEach { char ->
        if (char.toString() != task.char) {
            append(char)
        } else {
            pushStyle(SpanStyle(color = PompColors.Blue))
            append(if (hidden) '＿' else char)
            pop()
        }
    }
}

@Composable
private fun WritingSquare(writing: LessonWritingState, onStroke: (List<Offset>) -> Unit, modifier: Modifier) {
    val task = writing.task
    val outlines = remember(task) { task.outlines.map { parseStroke(it) ?: Path() } }
    var line by remember(task) { mutableStateOf<List<Offset>>(emptyList()) }
    var lastLine by remember(task) { mutableStateOf<List<Offset>>(emptyList()) }
    var rejected by remember(task) { mutableStateOf<List<Offset>>(emptyList()) }
    val fade = remember(task) { Animatable(0f) }
    LaunchedEffect(writing.refused) {
        if (writing.refused == 0) return@LaunchedEffect
        rejected = lastLine
        fade.snapTo(1f)
        fade.animateTo(0f, tween(REJECT_FADE_MILLIS))
        rejected = emptyList()
    }
    val char = task.char
    Canvas(
        modifier = modifier
            .semantics { contentDescription = char }
            .testTag(WRITING_SQUARE_TAG)
            .handwriting(
                enabled = writing.acceptsStrokes,
                onLine = { line = it },
                onStroke = { points, side ->
                    lastLine = points
                    val room = side * MARGIN
                    onStroke(points.map { HanziGrid.toGrid(Offset(it.x - room, it.y - room), side - 2 * room) })
                },
            ),
    ) {
        val room = size.minDimension * MARGIN
        val side = size.minDimension - 2 * room
        val unit = side / HanziGrid.SIZE
        fun at(x: Float, y: Float) = HanziGrid.toCanvas(Offset(x, y), side).let { Offset(it.x + room, it.y + room) }
        val dash = PathEffect.dashPathEffect(floatArrayOf(20 * unit, 20 * unit))
        val half = size.minDimension / 2
        drawLine(PompColors.Divider, Offset(half, room), Offset(half, room + side), 5 * unit, pathEffect = dash)
        drawLine(PompColors.Divider, Offset(room, half), Offset(room + side, half), 5 * unit, pathEffect = dash)
        val matrix = HanziGrid.matrix(side)
        val leads = !task.recall || writing.telling
        outlines.forEachIndexed { index, source ->
            val color = when {
                index < writing.index -> PompColors.Ink
                index == writing.index && leads -> PompColors.Blue
                else -> PompColors.Divider
            }
            drawPath(Path().apply { addPath(source); transform(matrix); translate(Offset(room, room)) }, color)
        }
        if (!writing.done && leads) {
            val median = task.medians[writing.index].map { at(it.first, it.second) }
            drawPath(
                median.asPath(),
                Color.White,
                style = Stroke(20 * unit, cap = StrokeCap.Round, join = StrokeJoin.Round, pathEffect = PathEffect.dashPathEffect(floatArrayOf(2 * unit, 38 * unit))),
            )
            if (!writing.telling) startMark(median, unit)
        }
        if (rejected.size > 1) drawPath(rejected.asPath(), PompColors.Cinnabar.copy(alpha = fade.value), style = pen(unit))
        if (line.size > 1) drawPath(line.asPath(), PompColors.Ink.copy(alpha = PEN_ALPHA), style = pen(unit))
    }
}

private fun pen(unit: Float) = Stroke(44 * unit, cap = StrokeCap.Round, join = StrokeJoin.Round)

private fun List<Offset>.asPath(): Path = Path().also { path ->
    path.moveTo(first().x, first().y)
    drop(1).forEach { path.lineTo(it.x, it.y) }
}

/** Where the stroke starts and which way it goes, past its first small bend. */
private fun DrawScope.startMark(median: List<Offset>, unit: Float) {
    val from = median.first()
    val to = median.drop(1).firstOrNull { (it - from).getDistance() >= 70 * unit } ?: median.last()
    val turn = Math.toDegrees(atan2((to.y - from.y).toDouble(), (to.x - from.x).toDouble())).toFloat()
    drawCircle(PompColors.PaperRaised, 53 * unit, from)
    drawCircle(PompColors.Blue, 42 * unit, from)
    rotate(turn, from) {
        val arrow = Path().apply {
            moveTo(from.x - 22 * unit, from.y); lineTo(from.x + 22 * unit, from.y)
            moveTo(from.x + 4 * unit, from.y - 18 * unit); lineTo(from.x + 22 * unit, from.y); lineTo(from.x + 4 * unit, from.y + 18 * unit)
        }
        drawPath(arrow, Color.White, style = Stroke(11 * unit, cap = StrokeCap.Round))
    }
}

/** The square the learner draws in, and the way around it. */
internal const val WRITING_SQUARE_TAG = "lesson-writing-square"
internal const val WRITING_SKIP_TAG = "lesson-writing-skip"

/** The web's view box: 60 of 1144 units on every side. */
internal const val MARGIN = 60f / 1144f
private val COMPACT_HEIGHT = 640.dp
private const val PEN_ALPHA = 0.85f
private const val REJECT_FADE_MILLIS = 420
private const val SPEAK_DELAY_MILLIS = 350L
