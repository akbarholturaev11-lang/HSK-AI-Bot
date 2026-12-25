package com.pomp.hskai.feature.moments

import android.content.Context
import androidx.annotation.StringRes
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.HskCue
import com.pomp.hskai.core.design.components.HskDepthButton
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskReveal
import com.pomp.hskai.core.design.components.PandaReelStage
import com.pomp.hskai.core.design.components.PandaScene
import com.pomp.hskai.core.design.components.hskMotionOff
import com.pomp.hskai.core.design.components.hskPlayCue
import com.pomp.hskai.core.design.components.rememberHskCues
import kotlinx.coroutines.delay
import kotlin.random.Random

/**
 * The end of a lesson, a drill, a test or a mistakes review in the shared card
 * shell (owner-approved mock-up A, 2026-12-22), the native twin of
 * `hsk-result.js`: a Panda scene that fits the outcome, one short headline, the
 * session's own numbers, one main button.
 *
 * It shows what it is given. XP is the server's figure or it is not shown, a
 * record is shown only when the server names one, and nothing here grades,
 * saves, unlocks or holds up a button.
 */
internal enum class ResultScene(
    val pal: StoryPal,
    @StringRes val title: Int,
    /** The same scene after a drill, where the headline says «lesson» otherwise. */
    @StringRes val drillTitle: Int = title,
) {
    TROPHY(StoryLook.GOLD, R.string.result_trophy, R.string.result_drill_trophy),
    KICK(StoryLook.INDIGO, R.string.result_kick),
    DANCE(StoryLook.JADE, R.string.result_dance),
    DRUM(StoryLook.JADE, R.string.result_drum, R.string.result_drill_drum),
    BAMBOO(StoryLook.JADE, R.string.result_bamboo, R.string.result_drill_bamboo),
    FLIGHT(StoryLook.BLUE, R.string.result_flight),
    SKATE(StoryLook.BLUE, R.string.result_skate),
    WEIGHTS(StoryLook.FLAME, R.string.result_weights),
    TEA(StoryLook.ICE, R.string.result_tea),
    RECORD(StoryLook.VIOLET, R.string.result_record),
    ENCOURAGE(StoryLook.ICE, R.string.exam_result_failed);

    val file: String get() = name.lowercase()
}

internal enum class ResultGroup(vararg val scenes: ResultScene) {
    RECORD(ResultScene.RECORD),
    PERFECT(ResultScene.TROPHY, ResultScene.KICK),
    HARD(ResultScene.WEIGHTS, ResultScene.TEA),
    FAST(ResultScene.FLIGHT, ResultScene.SKATE),
    GOOD(ResultScene.DANCE, ResultScene.DRUM, ResultScene.BAMBOO),
    /** A test that did not pass: encouragement, never a celebration. */
    CALM(ResultScene.ENCOURAGE),
}

internal object ResultRules {
    fun accuracy(correct: Int, graded: Int): Int =
        if (graded > 0) Math.round(correct.coerceIn(0, graded) * 100f / graded) else -1

    /** 100 / 90 and up / 70 and up / the rest. */
    fun accuracyBand(accuracy: Int): Int = when {
        accuracy >= 100 -> 0
        accuracy >= 90 -> 1
        accuracy >= 70 -> 2
        else -> 3
    }

    /** Up to 3, 6 and 10 minutes, then the rest. */
    fun timeBand(seconds: Int): Int = when {
        seconds <= 180 -> 0
        seconds <= 360 -> 1
        seconds <= 600 -> 2
        else -> 3
    }

    /** The first matching row wins. [seconds] is given for a lesson only. */
    fun group(correct: Int, graded: Int, seconds: Int = 0, record: Int = 0): ResultGroup {
        val accuracy = accuracy(correct, graded)
        return when {
            record > 0 -> ResultGroup.RECORD
            graded >= 5 && accuracy == 100 -> ResultGroup.PERFECT
            graded > 0 && accuracy < 70 -> ResultGroup.HARD
            seconds > 0 && timeBand(seconds) == 0 -> ResultGroup.FAST
            else -> ResultGroup.GOOD
        }
    }

    /**
     * Within a group: a scene never shown on this device, else the one shown
     * longest ago. [shown] is oldest first.
     */
    fun next(group: ResultGroup, shown: List<ResultScene>, random: Random = Random.Default): ResultScene {
        val fresh = group.scenes.filterNot { it in shown }
        return if (fresh.isNotEmpty()) fresh[random.nextInt(fresh.size)] else shown.first { it in group.scenes }
    }

    /** Picks and remembers. Only the names of drawings are kept. */
    fun pick(context: Context, group: ResultGroup): ResultScene {
        val store = context.getSharedPreferences(STORE, Context.MODE_PRIVATE)
        val shown = store.getString(KEY, "").orEmpty().split(',').mapNotNull { name -> ResultScene.entries.firstOrNull { it.name == name } }
        val scene = next(group, shown)
        store.edit().putString(KEY, (shown - scene + scene).joinToString(",") { it.name }).apply()
        return scene
    }

    private const val STORE = "hsk_result_scenes"
    private const val KEY = "shown"
}

/** The scene of one ending: chosen once, kept over a rotation. */
@Composable
internal fun rememberResultScene(cue: Any, group: ResultGroup): ResultScene {
    val context = LocalContext.current
    val name = rememberSaveable(cue) { ResultRules.pick(context, group).name }
    return ResultScene.valueOf(name)
}

internal enum class ResultTone(val edge: Color, val ink: Color, val label: Color = Color.White) {
    GOLD(Color(0xFFE9A916), Color(0xFFA56F00), Color(0xFF3D2A00)),
    JADE(Color(0xFF248557), Color(0xFF248557)),
    BLUE(Color(0xFF2A7AB0), Color(0xFF2A7AB0)),
    STONE(Color(0xFF6F6557), Color(0xFF6F6557)),
}

/** The web's own four glyphs (`ICONS` in hsk-result.js). */
private object ResultIcons {
    val Bolt = icon("Bolt", "M13.5 2L5 13.5h5.6L9.5 22 19 10h-6z", filled = true)
    val Target = icon("Target", "M12 3a9 9 0 1 0 .01 0zM12 7.6a4.4 4.4 0 1 0 .01 0zM12 11.4a.6 .6 0 1 0 .01 0z")
    val Clock = icon("Clock", "M12 4.6a8.4 8.4 0 1 0 .01 0zM12 8.6V13l3 2M9.5 2h5")
    val Check = icon("Check", "M4.5 12.8l4.8 4.7L19.5 7")

    private fun icon(name: String, path: String, filled: Boolean = false): ImageVector =
        ImageVector.Builder("Result$name", 24.dp, 24.dp, 24f, 24f).addPath(
            pathData = PathParser().parsePathString(path).toNodes(),
            fill = if (filled) SolidColor(Color.Black) else null,
            stroke = if (filled) null else SolidColor(Color.Black),
            strokeLineWidth = if (filled) 0f else 2.6f,
            strokeLineCap = StrokeCap.Round,
            strokeLineJoin = StrokeJoin.Round,
        ).build()
}

/** [name] says what the figure is to a screen reader; the one-word verdict would not. */
internal data class ResultFigure(val tone: ResultTone, val icon: ImageVector?, val value: String, val label: String, val name: String = "")

@Composable
internal fun xpFigure(xp: Int, sign: Boolean = false, doubled: Boolean = false) =
    ResultFigure(ResultTone.GOLD, ResultIcons.Bolt, if (sign) "+$xp" else "$xp", if (doubled) "2× XP" else "XP", stringResource(R.string.hsk_course_level_stats_xp))

@Composable
internal fun accuracyFigure(accuracy: Int, label: String? = null) = ResultFigure(
    if (accuracy < 70) ResultTone.STONE else ResultTone.JADE, ResultIcons.Target, "$accuracy%",
    label ?: stringResource(listOf(R.string.result_acc_0, R.string.result_acc_1, R.string.result_acc_2, R.string.result_acc_3)[ResultRules.accuracyBand(accuracy)]),
    stringResource(R.string.hsk_course_level_stats_acc),
)

@Composable
internal fun timeFigure(seconds: Int) = ResultFigure(
    ResultTone.BLUE, ResultIcons.Clock, "${seconds / 60}:${(seconds % 60).toString().padStart(2, '0')}",
    stringResource(listOf(R.string.result_time_0, R.string.result_time_1, R.string.result_time_2, R.string.result_time_3)[ResultRules.timeBand(seconds)]),
    stringResource(R.string.hsk_course_level_stats_time),
)

@Composable
internal fun scoreFigure(correct: Int, graded: Int) =
    ResultFigure(ResultTone.BLUE, ResultIcons.Check, "$correct/$graded", stringResource(R.string.result_score))

/**
 * Colour and rays above, white below in both themes, like every congratulation
 * screen. The button works from the first moment; only the drawing takes time.
 */
@Composable
internal fun ResultPage(
    scene: ResultScene,
    cue: Any,
    title: String,
    figures: List<ResultFigure>,
    primary: String,
    onPrimary: () -> Unit,
    modifier: Modifier = Modifier,
    text: String = "",
    secondary: String? = null,
    onSecondary: () -> Unit = {},
    /** Sound for an ending worth it; a hard round lands quietly. */
    sound: Boolean = true,
    bottomInset: Dp = 0.dp,
    /** Extra content needs the room, so the picture gives some of its own. */
    long: Boolean = false,
    frozenAt: Float? = null,
    extra: @Composable ColumnScope.() -> Unit = {},
) {
    val context = LocalContext.current
    val motionOff = remember(context) { hskMotionOff(context) }
    var sounded by rememberSaveable(cue) { mutableStateOf(false) }
    val cues = rememberHskCues()
    LaunchedEffect(cue) {
        if (sounded || !sound) return@LaunchedEffect
        sounded = true
        if (motionOff) hskPlayCue(context, HskCue.LESSON_DONE)
        else {
            cues.play(HskMoment.FINISH)
            // Each figure lands with its own knock.
            delay(TILES_LAND_MS)
            repeat(figures.size) { cues.play(HskMoment.TILE); delay(TILE_STEP_MS) }
        }
    }
    BoxWithConstraints(modifier.fillMaxSize().background(Color.White).testTag("result-page")) {
        val hero = if (long) minOf(maxHeight * 0.36f, 300.dp) else minOf(maxHeight * if (maxHeight < 640.dp) 0.42f else 0.5f, 430.dp)
        Column(Modifier.fillMaxSize()) {
            Column(
                modifier = Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                StoryHero(
                    pal = scene.pal,
                    scene = null,
                    cue = cue.toString(),
                    motionOff = motionOff || frozenAt != null,
                    toWhite = true,
                    pandaBottom = 0.dp,
                    modifier = Modifier.fillMaxWidth().height(hero),
                    rays = scene != ResultScene.ENCOURAGE,
                    pedestal = scene != ResultScene.FLIGHT,
                    stage = {
                        PandaReelStage(
                            name = scene.file,
                            cue = cue,
                            motionOff = motionOff,
                            frozenAt = frozenAt,
                            modifier = Modifier
                                .align(Alignment.BottomCenter)
                                .padding(bottom = hero * 0.06f + 6.dp)
                                .size(hero * 0.81f * (190f / 170f), hero * 0.81f)
                                .testTag("result-scene-${scene.file}"),
                            onMissing = {
                                StoryPanda(PandaScene.Celebration, cue.toString(), motionOff, hero * 0.6f, Modifier.align(Alignment.BottomCenter).padding(bottom = 28.dp))
                            },
                        )
                    },
                )
                ResultReveal(1050, frozenAt != null) {
                    Text(
                        text = title,
                        fontSize = 30.sp,
                        lineHeight = 34.sp,
                        fontWeight = FontWeight.Black,
                        color = scene.pal.ink,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.padding(start = 18.dp, end = 18.dp, top = 10.dp).semantics { heading() },
                    )
                }
                if (text.isNotBlank()) ResultReveal(1120, frozenAt != null) {
                    Text(
                        text = text,
                        fontSize = 16.sp,
                        lineHeight = 22.sp,
                        fontWeight = FontWeight.Medium,
                        color = HybridLooks.InkSoft,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.padding(start = 24.dp, end = 24.dp, top = 9.dp).widthIn(max = 340.dp),
                    )
                }
                ResultFigures(figures, frozenAt != null)
                Column(Modifier.widthIn(max = 430.dp).fillMaxWidth().padding(start = 20.dp, end = 20.dp, top = 18.dp)) { extra() }
                Spacer(Modifier.height(16.dp))
            }
            Column(
                modifier = Modifier.fillMaxWidth().padding(start = 20.dp, end = 20.dp, top = 10.dp, bottom = 16.dp + bottomInset),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                HskDepthButton(text = primary, color = ResultRed, contentColor = Color.White, onClick = onPrimary)
                if (secondary != null) Text(
                    text = secondary,
                    fontSize = 16.sp,
                    fontWeight = FontWeight.ExtraBold,
                    color = HybridLooks.InkSoft,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 6.dp).fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.Button, onClick = onSecondary).padding(vertical = 13.dp),
                )
            }
        }
    }
}

/** When the first figure has come up, and the step to the next one ([ResultReveal]). */
private const val TILES_LAND_MS = 1300L
private const val TILE_STEP_MS = 140L

/** The brand button's own red, the same on the white page in both themes. */
internal val ResultRed = Color(0xFFE04A40)

@Composable
private fun ResultReveal(delayMillis: Int, still: Boolean, content: @Composable () -> Unit) {
    if (still) content() else HskReveal(delayMillis = delayMillis, content = content)
}

@Composable
private fun ResultFigures(figures: List<ResultFigure>, still: Boolean) {
    if (figures.isEmpty()) return
    val box = Modifier.widthIn(max = 430.dp).fillMaxWidth().padding(start = 20.dp, end = 20.dp, top = 20.dp)
    // Large type gets a row of its own per figure.
    if (LocalDensity.current.fontScale >= 1.5f) Column(box, verticalArrangement = Arrangement.spacedBy(10.dp)) {
        figures.forEachIndexed { i, figure -> ResultReveal(1190 + i * 140, still) { ResultCard(figure, Modifier.fillMaxWidth()) } }
    } else Row(box, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        figures.forEachIndexed { i, figure -> Box(Modifier.weight(1f)) { ResultReveal(1190 + i * 140, still) { ResultCard(figure, Modifier.fillMaxWidth()) } } }
    }
}

@Composable
private fun ResultCard(figure: ResultFigure, modifier: Modifier) {
    val said = (if (figure.name.isBlank()) "" else figure.name + ": ") + figure.value + if (figure.label == figure.name) "" else ", " + figure.label
    Column(
        modifier = modifier
            .background(figure.tone.edge, RoundedCornerShape(18.dp))
            .padding(start = 3.dp, end = 3.dp, bottom = 3.dp)
            .clearAndSetSemantics { contentDescription = said },
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            text = figure.label,
            fontSize = 14.sp,
            lineHeight = 17.sp,
            fontWeight = FontWeight.ExtraBold,
            color = figure.tone.label,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.padding(start = 2.dp, end = 2.dp, top = 7.dp, bottom = 6.dp),
        )
        Column(
            modifier = Modifier.fillMaxWidth().background(Color.White, RoundedCornerShape(15.dp)).heightIn(min = 80.dp).padding(vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp, Alignment.CenterVertically),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            figure.icon?.let { Icon(it, contentDescription = null, tint = figure.tone.ink, modifier = Modifier.size(27.dp)) }
            Text(figure.value, fontSize = 24.sp, lineHeight = 28.sp, fontWeight = FontWeight.ExtraBold, color = figure.tone.ink, maxLines = 1)
        }
    }
}
