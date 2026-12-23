package com.pomp.hskai.feature.lesson

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.vectorResource
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompShapes
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.PompTextStyles
import com.pomp.hskai.core.design.components.HskAnswerOption
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.components.HskBubbleText
import com.pomp.hskai.core.design.components.HskOptionState
import com.pomp.hskai.core.design.components.hskOptionState
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind

/*
 * A lesson question in the stage layout: the instruction is the screen's
 * heading, the coach says the material in its bubble, and the answers are
 * full-width, centred buttons. Picking one only selects it; the lesson's
 * Tekshirish button checks it.
 *
 * The course skip test still draws [ChoiceCardView], which answers on the
 * first tap. It is a separate screen and keeps its own behaviour until it is
 * moved over deliberately.
 */

/** What the coach says on a question card: the material the learner works on. */
@Composable
internal fun LessonChoiceMaterial(
    card: ChoiceCard,
    isAudioLoading: Boolean,
    onPlayAudio: (String) -> Unit = {},
) {
    val listening = card.kind == ChoiceKind.LISTENING
    val content: @Composable () -> Unit = {
        Column(
            modifier = Modifier.fillMaxWidth().padding(PompSpacing.Large),
            verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
        ) {
            when (card.kind) {
                // Never write the listening answer or its pinyin before grading.
                ChoiceKind.LISTENING -> ListeningPrompt(isAudioLoading)
                ChoiceKind.GAP_FILL -> {
                    if (card.prompt.isNotBlank() && card.prompt != LocalLessonCoachLine.current && card.prompt != card.sentence) {
                        Text(card.prompt, style = MaterialTheme.typography.bodyLarge, color = PompColors.InkSecondary)
                    }
                    card.sentence?.takeIf { it.isNotBlank() }?.let { LessonStimulus(it) }
                }
                ChoiceKind.DIALOG_CLOZE -> {
                    card.prompt.takeIf { it.isNotBlank() && it != LocalLessonCoachLine.current }?.let {
                        Text(it, style = MaterialTheme.typography.bodyLarge, color = PompColors.InkSecondary)
                    }
                    card.lines.forEach { line ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                        ) {
                            Text("${line.speaker}:", style = MaterialTheme.typography.bodyLarge, color = PompColors.InkSecondary)
                            Text(
                                if (line.isBlank) "＿＿＿" else line.text,
                                style = MaterialTheme.typography.titleLarge,
                                color = if (line.isBlank) PompColors.CinnabarInk else PompColors.Ink,
                                modifier = Modifier.weight(1f),
                            )
                        }
                    }
                }
                else -> LessonStimulus(card.prompt.ifBlank { card.title })
            }
        }
    }
    if (listening) {
        Surface(
            onClick = { onPlayAudio(card.audioText.orEmpty()) },
            enabled = !isAudioLoading,
            shape = PompShapes.Medium,
            color = PompColors.PaperRaised,
            border = BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp),
        ) {
            // A visible localized action also supplies the accessible name.
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                content()
                Text(
                    stringResource(if (isAudioLoading) R.string.lesson_audio_loading else R.string.lesson_play_audio),
                    style = MaterialTheme.typography.labelLarge,
                    color = PompColors.CinnabarInk,
                    modifier = Modifier.padding(bottom = PompSpacing.Large),
                )
            }
        }
    } else {
        Surface(
            shape = PompShapes.Medium,
            color = PompColors.PaperRaised,
            border = BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.fillMaxWidth(),
            content = content,
        )
    }
}

@Composable
internal fun LessonStimulus(text: String) {
    Text(
        text = text,
        style = if (text.any { it.code in 0x3400..0x9FFF }) {
            PompTextStyles.hanziMedium.copy(fontSize = 28.sp, lineHeight = 40.sp)
        } else MaterialTheme.typography.titleLarge,
        color = PompColors.Ink,
        textAlign = TextAlign.Center,
        modifier = Modifier.fillMaxWidth(),
    )
}

/** The speaker and a still waveform; the whole bubble around it plays the audio. */
@Composable
private fun ListeningPrompt(isAudioLoading: Boolean) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
    ) {
        Box(contentAlignment = Alignment.Center, modifier = Modifier.size(32.dp)) {
            if (isAudioLoading) {
                CircularProgressIndicator(
                    color = PompColors.Cinnabar,
                    strokeWidth = 2.dp,
                    modifier = Modifier.size(22.dp),
                )
            } else {
                Icon(
                    imageVector = ImageVector.vectorResource(R.drawable.ic_phosphor_speaker_high),
                    contentDescription = null,
                    tint = PompColors.Cinnabar,
                    modifier = Modifier.size(30.dp),
                )
            }
        }
        Waveform(Modifier.weight(1f).height(32.dp))
    }
}

/** Bar heights out of 32, the shape of a short spoken phrase. */
private val WaveBars = floatArrayOf(6f, 10f, 16f, 24f, 18f, 28f, 12f, 20f, 26f, 14f, 22f, 10f, 16f, 8f)

@Composable
private fun Waveform(modifier: Modifier) {
    val color = PompColors.Cinnabar.copy(alpha = 0.7f)
    Canvas(modifier) {
        val bar = size.width / (WaveBars.size * 2 - 1)
        WaveBars.forEachIndexed { index, value ->
            val height = size.height * value / 32f
            drawRoundRect(
                color = color,
                topLeft = Offset(index * bar * 2f, (size.height - height) / 2f),
                size = Size(bar, height),
                cornerRadius = CornerRadius(bar / 2f),
            )
        }
    }
}

/** The lesson's name for the shared answer state; kept so the lesson reads as before. */
internal typealias LessonOptionState = HskOptionState

internal fun lessonOptionState(
    index: Int,
    correctIndex: Int,
    selectedIndex: Int?,
    isAnswered: Boolean,
): LessonOptionState = hskOptionState(index, correctIndex, selectedIndex, isAnswered)

@Composable
internal fun LessonChoiceOptions(
    card: ChoiceCard,
    selectedIndex: Int?,
    isAnswered: Boolean,
    onSelect: (Int) -> Unit,
) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
    ) {
        card.options.forEachIndexed { index, option ->
            LessonAnswerOption(
                text = option,
                state = lessonOptionState(index, card.rightIndex(selectedIndex), selectedIndex, isAnswered),
                enabled = !isAnswered,
                onClick = { onSelect(index) },
            )
        }
    }
}

/** Neutral, full-width selections; shape and semantics supplement state color. */
@Composable
internal fun LessonAnswerOption(
    text: String,
    state: LessonOptionState,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    if (LocalCardShell.current) {
        HskAnswerOption(
            text = text,
            state = state,
            enabled = enabled,
            onClick = onClick,
            hanziSize = shellTextSize(text).let { if (it.value > 24f) 24.sp else it },
        )
        return
    }
    val selected = state == LessonOptionState.SELECTED
    val border = when (state) {
        LessonOptionState.IDLE -> PompColors.InkSecondary
        LessonOptionState.SELECTED -> PompColors.Cinnabar
        LessonOptionState.CORRECT -> PompColors.JadeInk
        LessonOptionState.WRONG -> PompColors.FlameInk
    }
    val background = when (state) {
        LessonOptionState.IDLE -> PompColors.PaperRaised
        LessonOptionState.SELECTED -> PompColors.CinnabarSoft
        LessonOptionState.CORRECT -> PompColors.JadeSoft
        LessonOptionState.WRONG -> PompColors.FlameSoft
    }
    val description = when (state) {
        LessonOptionState.CORRECT -> stringResource(R.string.cd_answer_correct, text)
        LessonOptionState.WRONG -> stringResource(R.string.cd_answer_wrong, text)
        else -> text
    }
    Surface(
        onClick = onClick,
        enabled = enabled,
        shape = PompShapes.Medium,
        color = background,
        border = BorderStroke(if (state == LessonOptionState.IDLE) 1.dp else 2.dp, border),
        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).semantics {
            this.selected = selected
            contentDescription = description
        },
    ) {
        Row(
            modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
        ) {
            when (state) {
                LessonOptionState.CORRECT, LessonOptionState.WRONG -> Icon(
                    if (state == LessonOptionState.CORRECT) ImageVector.vectorResource(R.drawable.ic_phosphor_check_circle) else ImageVector.vectorResource(R.drawable.ic_phosphor_x_circle),
                    contentDescription = null,
                    tint = border,
                    modifier = Modifier.size(24.dp),
                )
                else -> RadioButton(
                    selected = selected,
                    onClick = null,
                    colors = RadioButtonDefaults.colors(selectedColor = PompColors.Cinnabar, unselectedColor = PompColors.InkSecondary),
                    modifier = Modifier.size(24.dp),
                )
            }
            Text(
                text,
                style = if (text.any { it.code in 0x3400..0x9FFF }) {
                    PompTextStyles.hanziMedium.copy(fontSize = 24.sp, lineHeight = 32.sp)
                } else MaterialTheme.typography.bodyLarge,
                color = PompColors.Ink,
                modifier = Modifier.weight(1f),
            )
        }
    }
}
