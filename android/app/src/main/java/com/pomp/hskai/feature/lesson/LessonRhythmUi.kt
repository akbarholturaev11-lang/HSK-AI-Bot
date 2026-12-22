package com.pomp.hskai.feature.lesson

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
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
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.min
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalSecondaryButton
import com.pomp.hskai.core.design.components.HskSceneBackground
import com.pomp.hskai.core.design.components.PandaReelStage
import com.pomp.hskai.core.design.components.hskMotionOff
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** The Panda without the room the big scenes jump in (the web's own `viewBox`). */
private val PANDA_ONLY = listOf(0f, 0f, 100f, 110f)
private val PANDA_AND_FLAG = listOf(-14f, -14f, 146f, 142f)

/** Large type on the paper: 3:1 and more in both themes. */
private val BeatInk get() = if (PompColors.Paper.luminance() < 0.3f) Color(0xFFFFC23C) else Color(0xFFC47600)
private val RecordInk get() = if (PompColors.Paper.luminance() < 0.3f) Color(0xFFFF9A4D) else Color(0xFFC24A00)

/**
 * «5 ketma-ket!» just above the feedback panel for 1.2 seconds. It takes no
 * room, catches no touch and never holds the button.
 */
@Composable
internal fun RhythmBeat(cue: RhythmCue) {
    val motionOff = hskMotionOff(LocalContext.current)
    var shown by remember(cue) { mutableStateOf(true) }
    val scale = remember(cue) { Animatable(if (motionOff) 1f else 0.7f) }
    val alpha = remember(cue) { Animatable(if (motionOff) 1f else 0f) }
    LaunchedEffect(cue) {
        if (!motionOff) {
            launch { alpha.animateTo(1f, tween(140)) }
            launch { scale.animateTo(1.06f, tween(190)); scale.animateTo(1f, tween(120)) }
        }
        delay(LessonRhythm.BEAT_MILLIS - 200)
        if (motionOff) delay(200) else alpha.animateTo(0f, tween(200))
        shown = false
    }
    if (!shown) return
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = Modifier
            .layout { measurable, constraints ->
                val placeable = measurable.measure(constraints.copy(minWidth = constraints.maxWidth, minHeight = 0))
                layout(constraints.maxWidth, 0) { placeable.place(0, -placeable.height) }
            }
            .graphicsLayer { this.alpha = alpha.value }
            // The answers behind it fade out instead of showing between the letters.
            .background(Brush.verticalGradient(0f to PompColors.Paper.copy(alpha = 0f), 0.4f to PompColors.Paper.copy(alpha = 0.9f), 1f to PompColors.Paper))
            .graphicsLayer { scaleX = scale.value; scaleY = scale.value }
            .padding(start = PompSpacing.Medium, end = PompSpacing.Medium, top = PompSpacing.Large, bottom = PompSpacing.Small)
            .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }
            .testTag("rhythm-beat"),
    ) {
        if (cue.record) OutlinedLine(stringResource(R.string.rhythm_record), 22.sp, RecordInk)
        OutlinedLine(stringResource(R.string.rhythm_beat, cue.beat), 40.sp, BeatInk)
    }
}

/** A line readable over the answers: the paper's colour around every letter. */
@Composable
private fun OutlinedLine(text: String, size: TextUnit, color: Color) {
    // Big already: it follows the system's type size only up to 1.3.
    val scale = LocalDensity.current.fontScale
    val fitted = if (scale > 1.3f) size * (1.3f / scale) else size
    val style = TextStyle(fontSize = fitted, lineHeight = fitted * 1.12f, fontWeight = FontWeight.Black, textAlign = TextAlign.Center)
    val around = with(LocalDensity.current) { 7.dp.toPx() }
    Box(contentAlignment = Alignment.Center) {
        Text(text, style = style.copy(color = PompColors.Paper, drawStyle = Stroke(around, join = StrokeJoin.Round)), modifier = Modifier.clearAndSetSemantics {})
        Text(text, style = style.copy(color = color))
    }
}

/** A new learner's first mistake: one calm line with the encouraging Panda. */
@Composable
internal fun RhythmCalmLine() {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        modifier = Modifier.padding(bottom = PompSpacing.Medium).testTag("rhythm-calm"),
    ) {
        PandaReelStage(
            name = "encourage",
            cue = "calm",
            motionOff = hskMotionOff(LocalContext.current),
            crop = PANDA_ONLY,
            modifier = Modifier.size(width = 62.dp, height = 68.dp),
        )
        Surface(
            color = PompColors.PaperRaised,
            shape = RoundedCornerShape(15.dp),
            border = BorderStroke(2.dp, PompColors.Flame.copy(alpha = 0.25f)),
        ) {
            Text(
                text = stringResource(R.string.rhythm_calm),
                fontSize = 16.sp,
                lineHeight = 21.sp,
                fontWeight = FontWeight.Bold,
                color = PompColors.Ink,
                modifier = Modifier.padding(horizontal = 13.dp, vertical = 9.dp),
            )
        }
    }
}

/** A long run just broke: one quiet line under the correction. */
@Composable
internal fun RhythmLostLine(run: Int) {
    Text(
        text = stringResource(R.string.rhythm_lost, run),
        fontSize = 16.sp,
        lineHeight = 22.sp,
        fontWeight = FontWeight.SemiBold,
        color = PompColors.InkSecondary,
        modifier = Modifier.padding(top = PompSpacing.Small).testTag("rhythm-lost"),
    )
}

/** The Panda card in the middle of a lesson: one line, one button. */
@Composable
internal fun LessonHalfCard(state: LessonUiState, onOpenPinyinSettings: () -> Unit, onContinue: () -> Unit) {
    Box(Modifier.fillMaxSize()) {
        HskSceneBackground(Modifier.fillMaxSize())
        Column(Modifier.fillMaxSize()) {
            LessonTopBar(progress = state.progress, heat = state.rhythm?.heat ?: 0, onOpenPinyinSettings = onOpenPinyinSettings)
            BoxWithConstraints(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                val size = min(270.dp, min(maxWidth * 0.68f, maxHeight * 0.6f))
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    modifier = Modifier.verticalScroll(rememberScrollState()).padding(PompSpacing.Large),
                ) {
                    Surface(color = PompColors.PaperRaised, shape = RoundedCornerShape(20.dp), border = BorderStroke(2.dp, PompColors.Divider)) {
                        Text(
                            text = stringResource(R.string.rhythm_half),
                            fontSize = 22.sp,
                            lineHeight = 29.sp,
                            fontWeight = FontWeight.Bold,
                            color = PompColors.Ink,
                            textAlign = TextAlign.Center,
                            modifier = Modifier
                                .padding(horizontal = 22.dp, vertical = 15.dp)
                                .semantics { heading(); liveRegion = LiveRegionMode.Polite },
                        )
                    }
                    Spacer(Modifier.height(PompSpacing.Large))
                    PandaReelStage(
                        name = "half",
                        cue = "half",
                        motionOff = hskMotionOff(LocalContext.current),
                        crop = PANDA_AND_FLAG,
                        modifier = Modifier.size(width = size, height = size * 0.97f).testTag("rhythm-half"),
                    )
                }
            }
            Box(Modifier.navigationBarsPadding().padding(PompSpacing.Large)) {
                LessonActionButton(text = stringResource(R.string.hsk_common_action_continue), onClick = onContinue)
            }
        }
    }
}

/** Leaving before the end: the Panda, the real minutes left, staying first. */
@Composable
internal fun LessonQuitPrompt(minutes: Int, onStay: () -> Unit, onLeave: () -> Unit) {
    HskCenteredModal(
        onDismissRequest = onStay,
        body = {
            Column(Modifier.fillMaxWidth().testTag("rhythm-quit"), horizontalAlignment = Alignment.CenterHorizontally) {
                PandaReelStage(
                    name = "stay",
                    cue = "stay",
                    motionOff = hskMotionOff(LocalContext.current),
                    crop = PANDA_ONLY,
                    modifier = Modifier.size(width = 150.dp, height = 165.dp),
                )
                Spacer(Modifier.height(PompSpacing.Large))
                Text(
                    text = stringResource(R.string.rhythm_left, minutes),
                    fontSize = 24.sp,
                    lineHeight = 30.sp,
                    fontWeight = FontWeight.Bold,
                    color = PompColors.Ink,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.semantics { heading() },
                )
            }
        },
        footer = {
            LessonActionButton(text = stringResource(R.string.hsk_common_action_continue), onClick = onStay)
            HskModalSecondaryButton(text = stringResource(R.string.hsk_common_action_exit), onClick = onLeave)
        },
    )
}

/** "I can't listen now", above the check button of a listening card. */
@Composable
internal fun RhythmMuteButton(onClick: () -> Unit) {
    TextButton(onClick = onClick, modifier = Modifier.heightIn(min = 48.dp).testTag("rhythm-mute")) {
        Text(
            text = stringResource(R.string.rhythm_mute),
            fontSize = 15.sp,
            lineHeight = 20.sp,
            fontWeight = FontWeight.Bold,
            color = PompColors.InkSecondary,
            textAlign = TextAlign.Center,
        )
    }
}

/** The lesson settings' switch for the middle card. */
@Composable
internal fun RhythmHalfSwitch(on: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
        modifier = Modifier
            .fillMaxWidth()
            .padding(top = PompSpacing.Small)
            .toggleable(value = on, role = Role.Switch, onValueChange = onChange)
            .heightIn(min = 52.dp)
            .padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Small)
            .testTag("rhythm-half-switch"),
    ) {
        Text(stringResource(R.string.rhythm_setting), style = MaterialTheme.typography.bodyLarge, color = PompColors.Ink, modifier = Modifier.weight(1f))
        Switch(checked = on, onCheckedChange = null, colors = SwitchDefaults.colors(checkedTrackColor = PompColors.Cinnabar, checkedThumbColor = PompColors.OnCinnabar))
    }
}
