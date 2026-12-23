package com.pomp.hskai.feature.lesson

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.vectorResource
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.PompShapes
import com.pomp.hskai.core.design.PompTextStyles
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.core.settings.PinyinVisibility
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.GrammarCard
import com.pomp.hskai.domain.model.MatchPairsCard
import com.pomp.hskai.domain.model.NewWordCard
import com.pomp.hskai.domain.model.PronunciationCard
import com.pomp.hskai.domain.model.ReverseBuilderCard
import com.pomp.hskai.domain.model.SentenceBuilderCard
import com.pomp.hskai.domain.model.UnsupportedCard

@Composable
internal fun CardTitle(text: String) {
    if (text.isBlank()) return
    // The coach above the card is already saying this line; printing it here
    // too would put the same sentence on screen twice.
    if (text == LocalLessonCoachLine.current) return
    Text(text = text, style = MaterialTheme.typography.labelLarge, color = PompColors.CinnabarInk)
    Spacer(Modifier.height(PompSpacing.Small))
}

@Composable
internal fun CardPrompt(text: String) {
    if (text.isBlank()) return
    Text(text = text, style = MaterialTheme.typography.titleLarge, color = PompColors.Ink)
    Spacer(Modifier.height(PompSpacing.Large))
}

/**
 * A new word keeps the learning order: Hanzi, spoken example, then pinyin,
 * meaning and replay. The content sits on the lesson canvas without a second
 * decorative card or sparkle layer.
 */
@Composable
fun NewWordCardView(
    card: NewWordCard,
    pinyin: PinyinVisibility,
    isAudioLoading: Boolean = false,
    onPlayAudio: (String) -> Unit = {},
    onRevealed: () -> Unit = {},
) {
    val haptics = LocalHapticFeedback.current
    val play by rememberUpdatedState(onPlayAudio)
    val revealed = remember(card) { Animatable(0f) }
    var infoOn by remember(card) { mutableStateOf(false) }
    val reveal by rememberUpdatedState(onRevealed)

    LaunchedEffect(card) {
        haptics.performHapticFeedback(HapticFeedbackType.TextHandleMove)
        revealed.snapTo(0f)
        revealed.animateTo(1f, tween(durationMillis = 240, easing = FastOutSlowInEasing))
    }
    // 400ms: the word speaks. 900ms: the meaning opens and the CTA appears —
    // the learner hears it before being asked to move on.
    LaunchedEffect(card) {
        kotlinx.coroutines.delay(400)
        play(card.hanzi)
        kotlinx.coroutines.delay(500)
        infoOn = true
        reveal()
    }

    if (LocalCardShell.current) {
        ShellNewWord(card, pinyin, infoOn, isAudioLoading) { play(card.hanzi) }
        return
    }
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = Modifier.fillMaxWidth().padding(vertical = PompSpacing.Large),
    ) {
        if (LocalLessonCoachLine.current != stringResource(R.string.lesson_new_word)) {
            NewWordLabel(progress = revealed.value)
            Spacer(Modifier.height(PompSpacing.Small))
        }
        HanziPlate(hanzi = card.hanzi, progress = revealed.value)
        NewWordInfo(
            card = card,
            pinyin = pinyin,
            visible = infoOn,
            isAudioLoading = isAudioLoading,
            onPlayAudio = { play(card.hanzi) },
        )
    }
}

/** Large Hanzi is the first reading target; it is not wrapped in another card. */
@Composable
private fun HanziPlate(hanzi: String, progress: Float) {
    Text(
        text = hanzi,
        style = PompTextStyles.hanziLarge,
        color = PompColors.Ink,
        modifier = Modifier.graphicsLayer {
            val scale = 0.98f + 0.02f * progress
            scaleX = scale
            scaleY = scale
            alpha = progress
        },
    )
}

/** A quiet lesson label stays secondary to the Chinese word. */
@Composable
private fun NewWordLabel(progress: Float) {
    val own = ((progress - 0.5f) / 0.5f).coerceIn(0f, 1f)
    Text(
        text = stringResource(R.string.lesson_new_word),
        fontSize = 14.sp,
        fontWeight = FontWeight.SemiBold,
        letterSpacing = 0.2.sp,
        color = PompColors.InkSecondary,
        modifier = Modifier
            .alpha(own)
            .offset(y = (14 * (1f - own)).dp),
    )
}

/** Pinyin, meaning and replay appear together after the word has been heard. */
@Composable
private fun NewWordInfo(
    card: NewWordCard,
    pinyin: PinyinVisibility,
    visible: Boolean,
    isAudioLoading: Boolean,
    onPlayAudio: () -> Unit,
) {
    val show = remember(card) { Animatable(0f) }
    LaunchedEffect(visible) {
        if (visible) show.animateTo(1f, tween(durationMillis = 400)) else show.snapTo(0f)
    }
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = Modifier
            .padding(top = PompSpacing.Large)
            .widthIn(max = 360.dp)
            .alpha(show.value)
            .then(if (!visible) Modifier.clearAndSetSemantics {} else Modifier)
            .offset(y = (6 * (1f - show.value)).dp),
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth(),
        ) {
            if (pinyin != PinyinVisibility.OFF) {
                Text(
                    text = card.pinyin,
                    modifier = Modifier.weight(1f, fill = false),
                    fontSize = 24.sp,
                    lineHeight = 32.sp,
                    fontWeight = FontWeight.Medium,
                    color = PompColors.Ink,
                )
            }
            if (card.partOfSpeech.isNotBlank()) {
                Text(
                    text = card.partOfSpeech,
                    fontSize = 12.sp,
                    lineHeight = 16.sp,
                    color = PompColors.InkSecondary,
                )
            }
        }
        Text(
            text = card.meaning,
            fontSize = 16.sp,
            lineHeight = 25.sp,
            color = PompColors.Ink,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(top = PompSpacing.Small),
        )
        Surface(
            color = PompColors.CinnabarSoft,
            shape = PompShapes.Pill,
            onClick = onPlayAudio,
            enabled = !isAudioLoading,
            modifier = Modifier.padding(top = PompSpacing.Medium).heightIn(min = 48.dp),
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Small),
            ) {
                if (isAudioLoading) {
                    CircularProgressIndicator(
                        color = PompColors.CinnabarInk,
                        modifier = Modifier.size(16.dp),
                        strokeWidth = 2.dp,
                    )
                } else {
                    Icon(
                        ImageVector.vectorResource(R.drawable.ic_phosphor_speaker_high),
                        contentDescription = null,
                        tint = PompColors.CinnabarInk,
                        modifier = Modifier.size(16.dp),
                    )
                }
                Text(
                    text = stringResource(R.string.hsk_course_listen),
                    fontSize = 14.sp,
                    fontWeight = FontWeight.Medium,
                    color = PompColors.CinnabarInk,
                )
            }
        }
    }
}

@Composable
fun GrammarCardView(card: GrammarCard, pinyin: PinyinVisibility) {
    Column {
        if (card.titleZh.isNotBlank()) {
            Text(card.titleZh, style = PompTextStyles.hanziSmall, color = PompColors.CinnabarInk)
            Spacer(Modifier.height(PompSpacing.Small))
        }
        Text(text = card.title, style = MaterialTheme.typography.titleLarge, color = PompColors.Ink)
        Spacer(Modifier.height(PompSpacing.Medium))
        Text(text = card.rule, style = MaterialTheme.typography.bodyLarge, color = PompColors.InkSecondary)
        if (card.examples.isNotEmpty()) {
            Spacer(Modifier.height(PompSpacing.Large))
            Surface(
                color = PompColors.PaperRaised,
                shape = PompShapes.Medium,
                border = BorderStroke(1.dp, PompColors.Divider),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.XSmall)) {
                    card.examples.forEachIndexed { index, example ->
                        if (index > 0) {
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .height(1.dp)
                                    .background(PompColors.Divider),
                            )
                        }
                        Column(modifier = Modifier.padding(vertical = PompSpacing.Medium)) {
                            Text(text = example.hanzi, style = PompTextStyles.hanziMedium, color = PompColors.Ink)
                            if (pinyin == PinyinVisibility.ALL) {
                                Text(text = example.pinyin, style = PompTextStyles.pinyin, color = PompColors.InkSecondary)
                            }
                            Text(text = example.translation, style = MaterialTheme.typography.bodyLarge, color = PompColors.InkSecondary)
                        }
                    }
                }
            }
        }
    }
}

/**
 * Say-it-after-me, in the stage layout: the phrase in a bubble the learner can
 * tap to hear again, the coach under it, and one wide microphone button.
 *
 * [coach] is the lesson's character. It is static here — no idle loop runs
 * while the microphone may be open; only the one-shot reaction to a score does.
 */
@Composable
fun PronunciationCardView(
    card: PronunciationCard,
    pinyin: PinyinVisibility,
    isAudioLoading: Boolean,
    isRecording: Boolean,
    isScoring: Boolean,
    isAnswered: Boolean,
    onPlayAudio: (String) -> Unit,
    onSpeak: () -> Unit,
    onSkip: () -> Unit,
    coach: (@Composable () -> Unit)? = null,
    /** The last try was not heard clearly; no verdict was given. */
    isUnclear: Boolean = false,
    showControls: Boolean = true,
) {
    val canListen = !isRecording && !isScoring && !isAudioLoading
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
        CardTitle(stringResource(R.string.lesson_repeat_after_teacher))
        val replayLabel = stringResource(R.string.lesson_play_audio)
        Surface(
            onClick = { onPlayAudio(card.phrase) },
            enabled = canListen,
            shape = PompShapes.Medium,
            color = PompColors.PaperRaised,
            border = BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp).semantics { contentDescription = replayLabel },
        ) {
            Row(
                modifier = Modifier.padding(PompSpacing.Large),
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
                Column {
                    Text(text = card.phrase, style = PompTextStyles.hanziMedium, color = PompColors.Ink)
                    if (pinyin == PinyinVisibility.ALL) {
                        Text(
                            text = card.pinyin,
                            fontSize = 16.sp,
                            fontWeight = FontWeight.Medium,
                            color = PompColors.CinnabarInk,
                        )
                    }
                    Text(text = card.translation, style = MaterialTheme.typography.bodyLarge, color = PompColors.InkSecondary)
                }
            }
        }
        if (coach != null) {
            Spacer(Modifier.height(PompSpacing.Medium))
            coach()
        }
        if (showControls) {
            Spacer(Modifier.height(PompSpacing.Large))
            PronunciationControls(isRecording, isScoring, isAnswered, onSpeak, onSkip, isUnclear)
        }
    }
}

/** Kept outside the scrolling material by LessonScreen. */
@Composable
internal fun PronunciationControls(
    isRecording: Boolean,
    isScoring: Boolean,
    isAnswered: Boolean,
    onSpeak: () -> Unit,
    onSkip: () -> Unit,
    isUnclear: Boolean,
) {
    var permissionDenied by remember { mutableStateOf(false) }
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
        LessonMicButton(
            enabled = !isRecording && !isScoring && !isAnswered,
            isRecording = isRecording,
            onSpeak = onSpeak,
            onPermissionResult = { denied -> permissionDenied = denied },
        )
        Spacer(Modifier.height(PompSpacing.Small))
        Text(
            text = when {
                isRecording -> stringResource(R.string.foundation_speak_listening)
                isScoring -> stringResource(R.string.foundation_speak_checking)
                isUnclear -> stringResource(R.string.hsk_course_pronunciation_bad)
                else -> stringResource(R.string.foundation_speak_check)
            },
            style = MaterialTheme.typography.bodyMedium,
            color = PompColors.InkSecondary,
            textAlign = TextAlign.Center,
        )
        if (permissionDenied) {
            Spacer(Modifier.height(PompSpacing.Small))
            Text(
                text = stringResource(R.string.lesson_microphone_permission_required),
                style = MaterialTheme.typography.bodySmall,
                color = PompColors.FlameInk,
                textAlign = TextAlign.Center,
            )
        }
        Spacer(Modifier.height(PompSpacing.Small))
        // A quiet way out, not a second button competing with the microphone.
        TextButton(onClick = onSkip, enabled = !isRecording && !isScoring, modifier = Modifier.heightIn(min = 48.dp)) {
            Text(
                text = stringResource(R.string.lesson_cannot_speak_now),
                fontSize = 14.sp,
                fontWeight = FontWeight.Medium,
                color = PompColors.InkSecondary,
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
fun ChoiceCardView(
    card: ChoiceCard,
    pinyin: PinyinVisibility,
    selectedIndex: Int?,
    isAnswered: Boolean,
    isAudioLoading: Boolean,
    onPlayAudio: (String) -> Unit,
    onSelect: (Int) -> Unit,
) {
    if (LocalCardShell.current) {
        ShellTapQuestion(card, selectedIndex, isAnswered, isAudioLoading, onPlayAudio, onSelect)
        return
    }
    Column {
        ChoiceCardMaterial(card, pinyin, isAudioLoading, onPlayAudio)
        ChoiceCardOptions(card, selectedIndex, isAnswered, onSelect)
    }
}

/**
 * What the question gives the learner to work on: the sentence, the dialogue,
 * or the speaker when it is a listening question.
 *
 * Kept apart from [ChoiceCardOptions] so the lesson can stand the coach next
 * to the question while the answers keep the full width below — they are the
 * widest thing on the screen and the first to suffer from a narrow column.
 */
@Composable
internal fun ChoiceCardMaterial(
    card: ChoiceCard,
    pinyin: PinyinVisibility,
    isAudioLoading: Boolean,
    onPlayAudio: (String) -> Unit,
) {
    Column {
        CardTitle(card.title)
        when (card.kind) {
            ChoiceKind.LISTENING -> {
                Text(text = stringResource(R.string.lesson_listen_and_choose), style = MaterialTheme.typography.titleLarge, color = PompColors.Ink)
                // The pinyin of what is being said used to sit here whenever the
                // learner had pinyin switched on — which is the answer, written out
                // above the options. The Mini App shows the audio button and nothing
                // else, and a listening question that can be read is not one.
                Spacer(Modifier.height(PompSpacing.Medium))
                AudioAction(isLoading = isAudioLoading, onClick = { onPlayAudio(card.audioText.orEmpty()) })
                Spacer(Modifier.height(PompSpacing.Large))
            }
            ChoiceKind.GAP_FILL -> {
                CardPrompt(card.prompt)
                card.sentence?.takeIf { it.isNotBlank() }?.let { sentence ->
                    Text(text = sentence, style = PompTextStyles.hanziMedium, color = PompColors.Ink)
                    Spacer(Modifier.height(PompSpacing.Large))
                }
            }
            ChoiceKind.DIALOG_CLOZE -> {
                CardPrompt(card.prompt.ifBlank { card.title })
                card.lines.forEach { line ->
                    Row(modifier = Modifier.fillMaxWidth().padding(vertical = PompSpacing.XSmall)) {
                        Text(text = "${line.speaker}: ", style = MaterialTheme.typography.bodyLarge, color = PompColors.InkSecondary)
                        Text(
                            text = if (line.isBlank) "＿＿＿" else line.text,
                            style = MaterialTheme.typography.bodyLarge,
                            color = if (line.isBlank) PompColors.CinnabarInk else PompColors.Ink,
                        )
                    }
                }
                Spacer(Modifier.height(PompSpacing.Large))
            }
            else -> CardPrompt(card.prompt)
        }
    }
}

/** The answers. */
@Composable
internal fun ChoiceCardOptions(
    card: ChoiceCard,
    selectedIndex: Int?,
    isAnswered: Boolean,
    onSelect: (Int) -> Unit,
) {
    Column {
        card.options.forEachIndexed { index, option ->
            OptionRow(
                text = option,
                state = optionState(index, card.rightIndex(selectedIndex), selectedIndex, isAnswered),
                enabled = !isAnswered,
                onClick = { onSelect(index) },
                key = "ABCD".getOrNull(index)?.toString().orEmpty(),
            )
        }
    }
}

@Composable
private fun AudioAction(
    isLoading: Boolean,
    enabled: Boolean = true,
    onClick: () -> Unit,
) {
    OutlinedButton(
        onClick = onClick,
        enabled = enabled && !isLoading,
        modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
        shape = RoundedCornerShape(14.dp),
    ) {
        if (isLoading) {
            CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = PompColors.Cinnabar)
            Spacer(Modifier.size(PompSpacing.Small))
        }
        Text(
            text = stringResource(if (isLoading) R.string.lesson_audio_loading else R.string.lesson_play_audio),
            style = MaterialTheme.typography.labelLarge,
            color = PompColors.CinnabarInk,
        )
    }
}

internal enum class OptionState { IDLE, SELECTED_WRONG, CORRECT }

private fun optionState(index: Int, correctIndex: Int, selectedIndex: Int?, isAnswered: Boolean): OptionState = when {
    !isAnswered -> OptionState.IDLE
    index == correctIndex -> OptionState.CORRECT
    index == selectedIndex -> OptionState.SELECTED_WRONG
    else -> OptionState.IDLE
}

/** NXT-022: how far an answer option sinks while held, and how quickly. */
private val OPTION_PRESS_DEPTH = 2.dp
private const val OPTION_PRESS_MS = 90

@Composable
private fun OptionRow(
    text: String,
    state: OptionState,
    enabled: Boolean,
    onClick: () -> Unit,
    key: String = "",
) {
    val border = when (state) {
        OptionState.IDLE -> PompColors.Divider
        OptionState.CORRECT -> PompColors.Jade
        OptionState.SELECTED_WRONG -> PompColors.Flame
    }
    val background = when (state) {
        OptionState.IDLE -> PompColors.PaperRaised
        OptionState.CORRECT -> PompColors.JadeSoft
        OptionState.SELECTED_WRONG -> PompColors.FlameSoft
    }
    val glyph = when (state) {
        OptionState.IDLE -> ""
        OptionState.CORRECT -> "\u2713"
        OptionState.SELECTED_WRONG -> "\u2715"
    }
    val description = when (state) {
        OptionState.IDLE -> text
        OptionState.CORRECT -> stringResource(R.string.cd_answer_correct, text)
        OptionState.SELECTED_WRONG -> stringResource(R.string.cd_answer_wrong, text)
    }
    val ink = when (state) {
        OptionState.IDLE -> PompColors.Ink
        OptionState.CORRECT -> PompColors.Jade
        OptionState.SELECTED_WRONG -> PompColors.Flame
    }

    // NXT-022: the option sinks onto its depth edge while held, as
    // `.opt:active{transform:translateY(2px)}` does on the web. Only the drawn
    // surface moves; the touch target and layout stay put, and the depth edge
    // under it does not move either. Compose skips the tween when the system
    // animator scale is 0.
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val sink by animateDpAsState(
        targetValue = if (pressed && enabled) OPTION_PRESS_DEPTH else 0.dp,
        animationSpec = tween(OPTION_PRESS_MS),
        label = "option-press-depth",
    )

    Box(modifier = Modifier.fillMaxWidth().padding(top = PompSpacing.XSmall, bottom = PompSpacing.Small)) {
        Box(
            modifier = Modifier.matchParentSize().offset(y = 4.dp).clip(RoundedCornerShape(13.dp)).background(PompColors.OptionDepth),
        )
        Surface(
            color = background,
            shape = RoundedCornerShape(13.dp),
            border = BorderStroke(2.dp, border),
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 54.dp)
                .graphicsLayer { translationY = sink.toPx() }
                .semantics { contentDescription = description },
            onClick = onClick,
            enabled = enabled,
            interactionSource = interaction,
        ) {
            Row(
                modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Large),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
            ) {
                if (key.isNotEmpty()) {
                    Surface(
                        shape = RoundedCornerShape(7.dp),
                        color = Color.Transparent,
                        border = BorderStroke(1.5.dp, PompColors.Divider),
                        modifier = Modifier.size(23.dp),
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Text(text = key, style = MaterialTheme.typography.labelSmall.copy(fontSize = 12.sp), color = PompColors.InkDisabled)
                        }
                    }
                }
                Text(text = text, style = MaterialTheme.typography.titleMedium.copy(fontSize = 15.sp), color = ink, modifier = Modifier.weight(1f))
                if (glyph.isNotEmpty()) {
                    Text(text = glyph, style = MaterialTheme.typography.titleMedium, color = border)
                }
            }
        }
    }
}

/**
 * How much of the sentence the learner has to supply.
 *
 * Laying every tile of a seven-token sentence is mostly a memory drill: the
 * grammar point is one or two words, and the rest is typing practice with the
 * thumbs. The sentence is shown already built except for those one or two, so
 * the structure is there to read and the choice is the part being taught.
 *
 * The submitted answer is still the whole sentence, so grading
 * ([SentenceBuilderCard.isCorrect]) and the mistake record are untouched.
 */
private const val MAX_GAPS = 2
private const val MIN_TOKENS_FOR_TWO_GAPS = 5

internal data class GapPlan(val blanks: List<Int>, val bank: List<String>)

/**
 * Chooses the gaps and the tiles offered for them.
 *
 * The bank is the card's own tile list minus one instance of every answer token
 * that stays visible — so what is left is exactly the hidden tokens plus the
 * card's distractors, and a learner choosing between them is choosing between
 * the alternatives the lesson author wrote.
 *
 * Returns null when the card's tiles cannot account for its own answer. That is
 * broken data, and the old build-it-all flow is a safer thing to fall back to
 * than a sentence with a gap nothing can fill.
 */
internal fun planGaps(card: SentenceBuilderCard): GapPlan? {
    val answer = card.answerTokens
    if (answer.size < 2 || card.tokens.isEmpty()) return null
    val gaps = if (answer.size >= MIN_TOKENS_FOR_TWO_GAPS) MAX_GAPS else 1
    // Seeded from the card, so the gaps stay put across recomposition and
    // across a reopened lesson, but differ from card to card.
    val random = kotlin.random.Random(card.materialRef.hashCode())
    val blanks = answer.indices.shuffled(random).take(gaps).sorted()

    val bank = card.tokens.toMutableList()
    answer.forEachIndexed { index, token ->
        if (index !in blanks && !bank.remove(token)) return null
    }
    if (blanks.any { bank.count { tile -> tile == answer[it] } < 1 }) return null
    return GapPlan(blanks = blanks, bank = bank.shuffled(random))
}

@Composable
fun SentenceBuilderCardView(
    card: SentenceBuilderCard,
    isAnswered: Boolean,
    onDraftChanged: ((List<String>?) -> Unit)? = null,
    onSubmit: (List<String>) -> Unit,
) {
    val plan = remember(card) { planGaps(card) }
    if (plan == null) {
        TokenBuilder(
            title = stringResource(R.string.lesson_build_sentence),
            prompt = card.promptSentence,
            tokens = card.tokens,
            isAnswered = isAnswered,
            onDraftChanged = onDraftChanged,
            onSubmit = onSubmit,
        )
        return
    }
    GapBuilder(card = card, plan = plan, isAnswered = isAnswered, onDraftChanged = onDraftChanged, onSubmit = onSubmit)
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun GapBuilder(
    card: SentenceBuilderCard,
    plan: GapPlan,
    isAnswered: Boolean,
    onDraftChanged: ((List<String>?) -> Unit)?,
    onSubmit: (List<String>) -> Unit,
) {
    // Gap position -> index into the bank. Index, not text, so two identical
    // tiles stay distinguishable.
    var filled by remember(card) { mutableStateOf(mapOf<Int, Int>()) }
    val nextGap = plan.blanks.firstOrNull { it !in filled }
    val reportDraft by rememberUpdatedState(onDraftChanged)
    LaunchedEffect(card, filled) {
        reportDraft?.invoke(if (filled.size == plan.blanks.size) {
            card.answerTokens.toMutableList().also { built ->
                filled.forEach { (position, bankIndex) -> built[position] = plan.bank[bankIndex] }
            }
        } else null)
    }

    val shell = LocalCardShell.current
    Column {
        CardTitle(stringResource(R.string.lesson_fill_gaps))
        // In the shared shell the Panda is already saying this sentence.
        if (card.promptSentence.isNotBlank() && !shell) CardPrompt(card.promptSentence)

        Surface(
            color = if (shell) Color.Transparent else PompColors.PaperRaised,
            shape = RoundedCornerShape(12.dp),
            border = if (shell) null else BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp),
        ) {
            FlowRow(
                horizontalArrangement = if (shell) Arrangement.Center else Arrangement.Start,
                verticalArrangement = Arrangement.Center,
                modifier = Modifier.padding(PompSpacing.Medium),
            ) {
                card.answerTokens.forEachIndexed { index, token ->
                    if (index !in plan.blanks) {
                        // Already in place: part of the sentence, not a control.
                        Text(
                            text = token,
                            style = PompTextStyles.hanziMedium.copy(fontSize = if (shell) 26.sp else 22.sp, lineHeight = if (shell) 34.sp else 30.sp,
                                fontFamily = if (shell) FontFamily.SansSerif else PompTextStyles.hanziMedium.fontFamily),
                            color = PompColors.Ink,
                            modifier = Modifier.padding(horizontal = PompSpacing.XSmall, vertical = PompSpacing.Medium),
                        )
                    } else {
                        val bankIndex = filled[index]
                        GapSlot(
                            text = bankIndex?.let { plan.bank[it] },
                            isNext = index == nextGap,
                            enabled = !isAnswered && bankIndex != null,
                            onClick = { filled = filled - index },
                        )
                    }
                }
            }
        }

        Spacer(Modifier.height(PompSpacing.Large))
        FlowRow(horizontalArrangement = if (shell) Arrangement.Center else Arrangement.Start, modifier = Modifier.fillMaxWidth()) {
            plan.bank.indices.filterNot { !shell && it in filled.values }.forEach { index ->
                if (index in filled.values) ShellTile(plan.bank[index], enabled = false, ghost = true) {} else LessonTokenTile(
                    text = plan.bank[index],
                    enabled = !isAnswered && nextGap != null,
                    onClick = { nextGap?.let { filled = filled + (it to index) } },
                )
            }
        }

        if (onDraftChanged == null && !isAnswered) {
        Spacer(Modifier.height(PompSpacing.XLarge))
        PrimaryAction(
            text = stringResource(R.string.hsk_course_check),
            enabled = filled.size == plan.blanks.size,
            onClick = {
                val built = card.answerTokens.toMutableList()
                filled.forEach { (position, bankIndex) -> built[position] = plan.bank[bankIndex] }
                onSubmit(built)
            },
        )
        }
    }
}

/** One hole in the sentence: outlined while empty, a removable tile once filled. */
@Composable
private fun GapSlot(text: String?, isNext: Boolean, enabled: Boolean, onClick: () -> Unit) {
    if (LocalCardShell.current && text != null) {
        ShellTile(text, enabled, onClick = onClick)
        return
    }
    val shell = LocalCardShell.current
    Surface(
        color = if (text == null) PompColors.Paper else PompColors.CinnabarSoft,
        shape = RoundedCornerShape(10.dp),
        border = BorderStroke(
            width = if (isNext) 2.dp else 1.dp,
            color = if (text == null && !isNext) PompColors.Divider else if (shell) PompColors.Blue else PompColors.Cinnabar,
        ),
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.padding(horizontal = PompSpacing.XSmall, vertical = PompSpacing.Small).heightIn(min = 48.dp),
    ) {
        Text(
            text = text ?: "　",
            style = PompTextStyles.hanziMedium.copy(fontSize = 22.sp, lineHeight = 30.sp),
            color = if (text == null) PompColors.InkDisabled else PompColors.CinnabarInk,
            textAlign = TextAlign.Center,
            modifier = Modifier.widthIn(min = 52.dp).padding(horizontal = PompSpacing.Medium, vertical = PompSpacing.Small),
        )
    }
}

@Composable
fun ReverseBuilderCardView(
    card: ReverseBuilderCard,
    pinyin: PinyinVisibility,
    isAnswered: Boolean,
    onDraftChanged: ((List<String>?) -> Unit)? = null,
    onSubmit: (List<String>) -> Unit,
) {
    Column {
        if (!LocalCardShell.current) {
            Text(text = card.hanzi, style = PompTextStyles.hanziMedium, color = PompColors.Ink)
            if (pinyin == PinyinVisibility.ALL && card.pinyin.isNotBlank()) {
                Text(text = card.pinyin, style = PompTextStyles.pinyin, color = PompColors.InkSecondary)
            }
            Spacer(Modifier.height(PompSpacing.Medium))
        }
        TokenBuilder(
            title = stringResource(R.string.lesson_build_translation),
            prompt = "",
            tokens = card.tokens,
            isAnswered = isAnswered,
            onDraftChanged = onDraftChanged,
            onSubmit = onSubmit,
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TokenBuilder(
    title: String,
    prompt: String,
    tokens: List<String>,
    isAnswered: Boolean,
    onDraftChanged: ((List<String>?) -> Unit)? = null,
    onSubmit: (List<String>) -> Unit,
) {
    var chosen by remember(tokens) { mutableStateOf(listOf<Int>()) }
    val reportDraft by rememberUpdatedState(onDraftChanged)
    LaunchedEffect(tokens, chosen) {
        reportDraft?.invoke(chosen.takeIf { it.isNotEmpty() }?.map { tokens[it] })
    }
    val shell = LocalCardShell.current
    Column {
        CardTitle(title)
        if (prompt.isNotBlank() && !shell) CardPrompt(prompt)
        Surface(
            color = if (shell) Color.Transparent else PompColors.PaperRaised,
            shape = RoundedCornerShape(12.dp),
            border = if (shell) null else BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.fillMaxWidth().then(if (shell) Modifier.shellLines() else Modifier.heightIn(min = 64.dp)),
        ) {
            FlowRow(modifier = Modifier.padding(PompSpacing.Medium)) {
                chosen.forEach { index ->
                    LessonTokenTile(text = tokens[index], enabled = !isAnswered, onClick = { chosen = chosen - index })
                }
            }
        }
        Spacer(Modifier.height(PompSpacing.Large))
        FlowRow(horizontalArrangement = if (shell) Arrangement.Center else Arrangement.Start, modifier = Modifier.fillMaxWidth()) {
            tokens.indices.filterNot { !shell && it in chosen }.forEach { index ->
                if (index in chosen) ShellTile(tokens[index], enabled = false, ghost = true) {} else LessonTokenTile(text = tokens[index], enabled = !isAnswered, onClick = { chosen = chosen + index })
            }
        }
        if (onDraftChanged == null && !isAnswered) {
        Spacer(Modifier.height(PompSpacing.XLarge))
        PrimaryAction(
            text = stringResource(R.string.hsk_course_check),
            enabled = chosen.isNotEmpty(),
            onClick = { onSubmit(chosen.map { tokens[it] }) },
        )
        }
    }
}

@Composable
internal fun LessonTokenTile(text: String, enabled: Boolean, onClick: () -> Unit) {
    if (LocalCardShell.current) {
        ShellTile(text, enabled, onClick = onClick)
        return
    }
    Surface(
        color = if (PompColors.IsDark) PompColors.OptionDepth else PompColors.Paper,
        shape = RoundedCornerShape(10.dp),
        border = BorderStroke(1.dp, PompColors.InkSecondary),
        // A tile that cannot be tapped must not keep looking tappable. With
        // both gaps full the bank is inert until a slot is freed, and without
        // this the learner taps a live-looking tile and nothing happens.
        modifier = Modifier
            .padding(PompSpacing.XSmall)
            .heightIn(min = 48.dp)
            .widthIn(min = 48.dp)
            .alpha(if (enabled) 1f else 0.4f),
        onClick = onClick,
        enabled = enabled,
    ) {
        Text(text = text, style = MaterialTheme.typography.titleMedium, color = PompColors.Ink, modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium))
    }
}

/**
 * What a pair cell is doing right now, mirroring `.pcell` / `.sel` / `.ok`.
 * [WRONG] is the moment after a mismatched pick: the two cells edge red and
 * settle back, so the learner sees the pick missed instead of only feeling it.
 */
private enum class PairState { IDLE, SELECTED, MATCHED, WRONG }

/**
 * `.pcell` from `course-v3.html`.
 *
 * The Android tile never showed a selection at all: tapping a hanzi left the
 * cell exactly as it was, so there was no way to tell what the second tap would
 * be matched against. Idle is a neutral edge, the picked cell turns cinnabar,
 * a missed pick edges red for a moment, and a solved pair goes jade and fades
 * back.
 */
@Composable
private fun PairCell(
    text: String,
    state: PairState,
    small: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    val border = when (state) {
        PairState.IDLE -> PompColors.Divider
        PairState.SELECTED -> PompColors.Cinnabar
        PairState.MATCHED -> PompColors.JadeInk
        PairState.WRONG -> PompColors.Flame
    }
    val background = when (state) {
        PairState.IDLE, PairState.WRONG -> PompColors.PaperRaised
        PairState.SELECTED -> PompColors.CinnabarSoft
        PairState.MATCHED -> PompColors.JadeSoft
    }
    val ink = when (state) {
        PairState.IDLE, PairState.WRONG -> PompColors.Ink
        PairState.SELECTED -> PompColors.CinnabarInk
        PairState.MATCHED -> PompColors.JadeInk
    }
    val shape = PompShapes.Medium
    val stateLabel = when (state) {
        PairState.IDLE -> ""
        PairState.SELECTED -> stringResource(R.string.lesson_pair_selected)
        PairState.MATCHED -> stringResource(R.string.lesson_pair_matched)
        PairState.WRONG -> stringResource(R.string.lesson_pair_mismatch)
    }
    if (LocalCardShell.current) {
        ShellPairCell(
            text = text,
            small = small,
            enabled = enabled,
            selected = state == PairState.SELECTED,
            matched = state == PairState.MATCHED,
            wrong = state == PairState.WRONG,
            stateLabel = stateLabel,
            onClick = onClick,
        )
        return
    }
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(bottom = PompSpacing.XSmall),
    ) {
        Surface(
            color = background,
            shape = shape,
            border = BorderStroke(2.dp, border),
            onClick = onClick,
            enabled = enabled,
            modifier = Modifier.fillMaxWidth().semantics {
                selected = state == PairState.SELECTED
                contentDescription = text
                if (stateLabel.isNotBlank()) stateDescription = stateLabel
            },
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                modifier = Modifier.heightIn(min = 76.dp).padding(horizontal = PompSpacing.Medium),
            ) {
                Text(
                    text = when (state) {
                        PairState.SELECTED -> "●"
                        PairState.MATCHED -> "✓"
                        PairState.WRONG -> "×"
                        else -> ""
                    },
                    color = ink,
                    modifier = Modifier.widthIn(min = 16.dp).clearAndSetSemantics {},
                )
                Text(
                    text = text,
                    style = if (small) {
                        MaterialTheme.typography.bodyLarge
                    } else {
                        PompTextStyles.hanziMedium.copy(fontSize = 24.sp, lineHeight = 30.sp)
                    },
                    color = ink,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.weight(1f).padding(vertical = PompSpacing.Medium),
                )
            }
        }
    }
}

/**
 * `cardMatch` from `course-v3.html`: the card is done, and right, once every
 * pair is matched. A mismatched pick is a nudge, not a grade — in the Mini App
 * it beeps and clears the selection, costs no heart and is never reported, so
 * [onFinished] carries nothing about it. It used to carry every miss, and one
 * stray tap turned a fully matched grid into «Noto'g'ri».
 */
@Composable
fun MatchPairsCardView(card: MatchPairsCard, isAnswered: Boolean, onFinished: () -> Unit) {
    val rightOrder = remember(card) { card.pairs.indices.shuffled() }
    var selectedLeft by remember(card) { mutableStateOf<Int?>(null) }
    // Left and right cells apart: two words with one meaning may be matched crosswise.
    var matched by remember(card) { mutableStateOf(mapOf<Int, Int>()) }
    // Left and right index of the pick that just missed, lit red for a moment.
    var missed by remember(card) { mutableStateOf<Pair<Int, Int>?>(null) }
    val haptics = LocalHapticFeedback.current
    val cues = rememberHskCues()
    val shell = LocalCardShell.current

    LaunchedEffect(missed) {
        if (missed == null) return@LaunchedEffect
        kotlinx.coroutines.delay(PAIR_MISS_FLASH_MILLIS)
        missed = null
    }

    fun cellState(index: Int, isLeft: Boolean) = when {
        index in (if (isLeft) matched.keys else matched.values) -> PairState.MATCHED
        missed?.let { (left, right) -> index == (if (isLeft) left else right) } == true -> PairState.WRONG
        isLeft && selectedLeft == index -> PairState.SELECTED
        else -> PairState.IDLE
    }

    // The instruction («Juftlarni moslang») is the lesson's heading now.
    Column(modifier = Modifier.fillMaxWidth()) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                verticalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
                modifier = Modifier.weight(1f),
            ) {
                card.pairs.forEachIndexed { index, pair ->
                    PairCell(
                        text = pair.first,
                        state = cellState(index, isLeft = true),
                        small = false,
                        enabled = !isAnswered && index !in matched.keys,
                        onClick = {
                            missed = null
                            selectedLeft = index
                        },
                    )
                }
            }
            Column(
                verticalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
                modifier = Modifier.weight(1f),
            ) {
                rightOrder.forEach { index ->
                    PairCell(
                        text = card.pairs[index].second,
                        state = cellState(index, isLeft = false),
                        small = true,
                        enabled = !isAnswered && index !in matched.values,
                        onClick = {
                            // A right cell does nothing until a hanzi is picked,
                            // exactly as `window._mR` bails on `selL === null`.
                            val left = selectedLeft ?: return@PairCell
                            if (card.isPair(left, index)) {
                                matched = matched + (left to index)
                                // The last pair is the card's own answer and sounds like one.
                                val last = matched.size == card.pairs.size
                                if (!shell) haptics.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                else if (!last) cues.play(HskMoment.TILE)
                                if (last) onFinished()
                            } else {
                                missed = left to index
                                if (shell) cues.play(HskMoment.NO) else haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                            }
                            selectedLeft = null
                        },
                    )
                }
            }
        }
    }
}

/** How long a missed pick stays red — about the Mini App's error beep. */
private const val PAIR_MISS_FLASH_MILLIS = 400L

@Composable
fun UnsupportedCardView(card: UnsupportedCard, onSkip: () -> Unit) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(text = stringResource(R.string.lesson_card_unsupported), style = MaterialTheme.typography.titleMedium, color = PompColors.Ink, textAlign = TextAlign.Center)
        Spacer(Modifier.height(PompSpacing.Small))
        Text(text = stringResource(R.string.lesson_card_unsupported_hint), style = MaterialTheme.typography.bodyMedium, color = PompColors.InkSecondary, textAlign = TextAlign.Center)
        Spacer(Modifier.height(PompSpacing.XLarge))
        SecondaryAction(text = stringResource(R.string.hsk_course_pronunciation_skip), onClick = onSkip)
    }
}
