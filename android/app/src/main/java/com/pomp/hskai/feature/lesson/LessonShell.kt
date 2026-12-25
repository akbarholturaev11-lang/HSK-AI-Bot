package com.pomp.hskai.feature.lesson

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.res.vectorResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskBubbleTail
import com.pomp.hskai.core.design.components.HskCharacterMood
import com.pomp.hskai.core.design.components.HskSpeechBubble
import com.pomp.hskai.core.design.components.HskStageHeading
import com.pomp.hskai.core.design.components.PandaGesture
import com.pomp.hskai.core.design.components.PandaLessonStage
import com.pomp.hskai.core.design.components.PandaPaw
import com.pomp.hskai.core.design.components.PandaProp
import com.pomp.hskai.core.design.components.PandaScene
import com.pomp.hskai.core.design.components.PandaSceneArt
import com.pomp.hskai.core.design.components.ShellShort
import com.pomp.hskai.core.design.components.hskMotionOff
import com.pomp.hskai.core.design.components.pandaSceneArt
import com.pomp.hskai.core.design.components.shellHeight
import com.pomp.hskai.core.settings.PinyinVisibility
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.GrammarCard
import com.pomp.hskai.domain.model.LessonCard
import com.pomp.hskai.domain.model.NewWordCard
import com.pomp.hskai.domain.model.PronunciationCard
import com.pomp.hskai.domain.model.ReverseBuilderCard
import com.pomp.hskai.domain.model.SentenceBuilderCard

/*
 * One shell for every lesson card (owner, 2026-12-22), the native half of
 * `hsk-lesson-shell.js`: the instruction is the heading, the Panda asks the
 * question in its bubble, answers have no letters, and one button at the
 * bottom moves the lesson on.
 *
 * It is drawn only while `LocalCardShell` is true (the server's `card_shell`).
 * Grading, order, audio timing and resume stay in the existing cards and view
 * model; choices are still picked first and checked by the button.
 */

// ---------------------------------------------------------------- the question

/** What a question is about, without the instruction the heading already gives. */
internal data class CardFocus(val text: String, val hanzi: Boolean = false)

private val HanziRun = Regex("[\\u3400-\\u9FFF（）()…·，。！？、；：“”]+")
private val Quoted = Regex("^['‘’«“\"](.+)['’‘»”\"]", RegexOption.DOT_MATCHES_ALL)

/** `hanzi_choice` names the sound to find; one fixed question per language. */
private val AskedSound = listOf(
    Regex("^(.+?) qaysi ieroglif\\?$"),
    Regex("^Какой иероглиф читается (.+?)\\?$"),
    Regex("^(.+?) кадом иероглиф аст\\?$"),
)

internal fun String.hasHanziText(): Boolean = any { it.code in 0x3400..0x9FFF }

/**
 * The heading says what to do, so the bubble holds only what is asked about.
 * A prompt that does not match the course's known question form is shown whole:
 * nothing the learner needs may disappear.
 */
internal fun cardFocus(kind: ChoiceKind, prompt: String): CardFocus {
    val text = prompt.trim()
    val found = when (kind) {
        ChoiceKind.MEANING, ChoiceKind.PINYIN ->
            HanziRun.findAll(text).map { it.value }.filter { it.hasHanziText() }.maxByOrNull { it.length }
                ?.removeSurrounding("“", "”")
        ChoiceKind.TRANSLATION, ChoiceKind.QUICK_QUIZ -> Quoted.find(text)?.groupValues?.get(1)
        ChoiceKind.HANZI -> AskedSound.firstNotNullOfOrNull { it.find(text)?.groupValues?.get(1) }
        else -> null
    }?.trim().orEmpty()
    return if (found.isEmpty()) CardFocus(text, text.hasHanziText()) else CardFocus(found, found.hasHanziText())
}

/** Longer text gets smaller type; the bubble never becomes a wall. */
internal fun shellTextSize(text: String): TextUnit {
    val weight = text.sumOf { (if (it.code in 0x3400..0x9FFF) 2 else 1).toInt() }
    return when {
        weight > 96 -> 15.sp
        weight > 40 -> 17.sp
        weight > 22 -> 20.sp
        else -> 27.sp
    }
}

/**
 * `title_zh` often repeats the title in Uzbek («吗 — so'roq gapi»). Keep its
 * hanzi, and only when the learner's own title does not carry them already.
 */
internal fun grammarHeading(title: String, titleZh: String): String {
    val zh = HanziRun.find(titleZh.trim())?.takeIf { it.range.first == 0 && it.value.hasHanziText() }?.value.orEmpty()
    return when {
        title.isBlank() -> titleZh
        zh.isEmpty() || title.contains(zh) -> title
        else -> "$zh $title"
    }
}

internal data class GrammarParts(val lead: String, val structure: String, val negation: String, val notes: List<String>)

private val StructureWords = listOf("Tuzilma:", "Структура:", "Сохт:")
private val NegationWords = listOf("Inkor:", "Отрицание:", "Инкор:")
private val ExampleWords = listOf("Misol:", "Misollar:", "Пример:", "Примеры:", "Мисол:", "Мисолҳо:")

/** `parseRule` from `course-v3.html`: the same words, the same order. */
internal fun grammarParts(rule: String): GrammarParts {
    var lead = ""
    var structure = ""
    var negation = ""
    val notes = mutableListOf<String>()
    for (line in rule.lines().map { it.trim() }.filter { it.isNotEmpty() }) {
        if (ExampleWords.any(line::startsWith)) break
        val s = StructureWords.firstOrNull(line::startsWith)
        val n = NegationWords.firstOrNull(line::startsWith)
        when {
            s != null -> structure = line.removePrefix(s).trim()
            n != null -> negation = line.removePrefix(n).trim()
            lead.isEmpty() -> lead = line
            else -> notes += line
        }
    }
    return GrammarParts(lead, structure, negation, notes)
}

// ------------------------------------------------------------------- the Panda

/** Thinking and listening are the bare Panda: a prop there would only distract. */
internal val ShellThinks = PandaSceneArt(PandaGesture.Think)
internal val ShellListens = PandaSceneArt(PandaGesture.Listen)

/** The Panda's calm pose for a card; the same meaning as the web's scenes. */
internal fun shellPose(card: LessonCard): PandaSceneArt = when (card) {
    is GrammarCard, is NewWordCard -> pandaSceneArt(PandaScene.Point)
    is SentenceBuilderCard -> pandaSceneArt(PandaScene.Write)
    is ReverseBuilderCard, is PronunciationCard -> pandaSceneArt(PandaScene.Wave)
    is ChoiceCard -> if (card.kind == ChoiceKind.LISTENING) ShellListens else ShellThinks
    else -> pandaSceneArt(PandaScene.Course)
}

/** A calm pose, or the plain right/wrong reaction where a screen shows a verdict. */
@Composable
internal fun ShellPandaPose(art: PandaSceneArt, correct: Boolean?, key: Any?, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val motionOff = remember(context) { hskMotionOff(context) }
    PandaLessonStage(
        gesture = when {
            motionOff -> PandaGesture.Still
            correct == true -> PandaGesture.Hop
            correct == false -> PandaGesture.EncourageRight
            else -> art.gesture
        },
        mood = when (correct) {
            true -> HskCharacterMood.Correct
            false -> HskCharacterMood.Wrong
            null -> art.mood
        },
        reactionKey = key to correct,
        modifier = modifier,
        art = art.takeIf { correct == null && it.drawsMoreThanAPose() },
    )
}

private fun PandaSceneArt.drawsMoreThanAPose(): Boolean = scarf || prop != PandaProp.None || paw != PandaPaw.Rest

/** Calm until the verdict, then the lesson's own Panda reaction. */
@Composable
internal fun ShellPanda(card: LessonCard, state: LessonUiState, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val motionOff = remember(context) { hskMotionOff(context) }
    val verdict = state.answer as? AnswerState.Checked
    val art = shellPose(card)
    PandaLessonStage(
        gesture = when {
            motionOff -> PandaGesture.Still
            verdict != null -> lessonPandaGesture(LessonCharacter.Panda, card, state, false) ?: PandaGesture.Still
            else -> art.gesture
        },
        mood = when (verdict?.isCorrect) {
            true -> HskCharacterMood.Correct
            false -> HskCharacterMood.Wrong
            null -> art.mood
        },
        reactionKey = state.cardIndex to verdict?.isCorrect,
        modifier = modifier,
        art = art.takeIf { verdict == null && it.drawsMoreThanAPose() },
    )
}

/** The Panda with what it asks; a line under both parts it from the answers. */
@Composable
internal fun ShellAsk(
    card: LessonCard,
    state: LessonUiState,
    showCharacter: Boolean,
    onSpeak: (() -> Unit)? = null,
    bubble: (@Composable ColumnScope.() -> Unit)? = null,
) = ShellAsk(
    panda = { stage -> if (showCharacter) ShellPanda(card, state, stage) else Spacer(stage) },
    isAudioLoading = state.isAudioLoading,
    onSpeak = onSpeak,
    bubble = bubble,
)

/** The same row for screens that have a question but no lesson card. */
@Composable
internal fun ShellAsk(
    panda: @Composable (Modifier) -> Unit,
    isAudioLoading: Boolean,
    onSpeak: (() -> Unit)? = null,
    bubble: (@Composable ColumnScope.() -> Unit)? = null,
) {
    Column(Modifier.fillMaxWidth()) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom) {
            // Large type needs the width more than the Panda does.
            panda(when {
                LocalDensity.current.fontScale > 1.3f -> Modifier.size(width = 72.dp, height = 79.dp)
                shellHeight() < ShellShort -> Modifier.size(width = 92.dp, height = 102.dp)
                else -> Modifier.size(width = 112.dp, height = 123.dp)
            })
            if (bubble != null || onSpeak != null) {
                HskSpeechBubble(
                    tail = HskBubbleTail.Start,
                    modifier = Modifier.weight(1f, fill = false).align(Alignment.CenterVertically).padding(start = 4.dp, bottom = 10.dp),
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(11.dp)) {
                        if (onSpeak != null) ShellSpeaker(isAudioLoading, onSpeak)
                        if (bubble != null) Column(Modifier.weight(1f, fill = false), content = bubble)
                    }
                }
            }
        }
        Box(Modifier.fillMaxWidth().height(2.dp).background(PompColors.Divider))
    }
}

/** The blue speaker: the one sound control of the shell. */
@Composable
internal fun ShellSpeaker(loading: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier, size: Dp = 48.dp) {
    val label = stringResource(if (loading) R.string.lesson_audio_loading else R.string.lesson_play_audio)
    val shape = RoundedCornerShape(if (size > 48.dp) 18.dp else 13.dp)
    Box(modifier.size(width = size, height = size + 3.dp)) {
        Box(Modifier.padding(top = 3.dp).size(size).clip(shape).background(ShellBlueEdge))
        Surface(
            onClick = onClick,
            enabled = !loading,
            shape = shape,
            color = PompColors.Blue,
            modifier = Modifier.size(size).semantics { contentDescription = label },
        ) {
            Box(contentAlignment = Alignment.Center) {
                if (loading) {
                    CircularProgressIndicator(color = Color.White, strokeWidth = 2.dp, modifier = Modifier.size(20.dp))
                } else {
                    Icon(ImageVector.vectorResource(R.drawable.ic_phosphor_speaker_high), null, tint = Color.White, modifier = Modifier.size(size / 2))
                }
            }
        }
    }
}

internal val ShellBlueEdge = Color(0xFF1F5F8E)

/** One instruction per card; the grammar card is named by its own title. */
@Composable
internal fun shellHeading(card: LessonCard, section: String): String = when (card) {
    is GrammarCard -> grammarHeading(card.title, card.titleZh)
    is ChoiceCard -> if (card.kind == ChoiceKind.GAP_FILL) card.prompt.ifBlank { card.title } else lessonHeading(card, section)
    else -> lessonHeading(card, section)
}.trim().trimEnd(':', '：')

/** The Panda's part of a card; the answers stay in the card's own view. */
@Composable
internal fun ShellQuestion(
    card: LessonCard,
    state: LessonUiState,
    pinyin: PinyinVisibility,
    showCharacter: Boolean,
    onPlayAudio: (String) -> Unit,
    /** A short phone: the Panda gives its height to the question. */
    compact: Boolean = false,
) {
    when (card) {
        is ChoiceCard -> ShellChoiceQuestion(card, state, showCharacter, onPlayAudio)
        is SentenceBuilderCard -> ShellAsk(card, state, showCharacter) { ShellPhrase(card.promptSentence) }
        is ReverseBuilderCard -> ShellAsk(card, state, showCharacter, onSpeak = { onPlayAudio(card.hanzi) }) {
            ShellPhrase(card.hanzi, if (pinyin == PinyinVisibility.ALL) card.pinyin else "")
        }
        is GrammarCard -> {
            val lead = remember(card) { grammarParts(card.rule).lead.ifBlank { card.title } }
            ShellAsk(card, state, showCharacter) {
                Text(lead, fontSize = 16.sp, lineHeight = 22.sp, fontWeight = FontWeight.SemiBold, color = PompColors.Ink)
            }
        }
        is PronunciationCard -> Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
            HskSpeechBubble(tail = HskBubbleTail.Bottom) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    ShellSpeaker(state.isAudioLoading, { if (!state.isPronunciationRecording) onPlayAudio(card.phrase) })
                    Column(Modifier.weight(1f, fill = false)) {
                        ShellPhrase(card.phrase, if (pinyin == PinyinVisibility.ALL) card.pinyin else "")
                        Text(card.translation, fontSize = 15.sp, lineHeight = 21.sp, fontWeight = FontWeight.SemiBold, color = PompColors.InkSecondary)
                    }
                }
            }
            Spacer(Modifier.height(10.dp))
            val stage = if (compact) Modifier.size(width = 108.dp, height = 119.dp) else Modifier.size(width = 170.dp, height = 187.dp)
            if (showCharacter) ShellPanda(card, state, stage) else Spacer(stage)
        }
        // A word, pairs and pictures carry their own object.
        else -> Unit
    }
}

/** The pencil beside the main button; above it when large type needs the whole width. */
@Composable
internal fun ShellFooterRow(modifier: Modifier, onOpenWriter: (() -> Unit)?, button: @Composable (Modifier) -> Unit) {
    when {
        onOpenWriter == null -> Box(modifier) { button(Modifier) }
        LocalDensity.current.fontScale > 1.3f -> Column(modifier, verticalArrangement = Arrangement.spacedBy(12.dp)) {
            ShellPencil(onOpenWriter)
            button(Modifier)
        }
        else -> Row(modifier, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            ShellPencil(onOpenWriter)
            button(Modifier.weight(1f))
        }
    }
}

/** Stroke practice, beside the main button of a new word. */
@Composable
internal fun ShellPencil(onClick: () -> Unit) {
    val label = stringResource(R.string.lesson_writer_replay)
    ShellRaised(Modifier.size(width = 62.dp, height = 56.dp), radius = 16.dp, edge = 4.dp) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier.height(52.dp).clickable(onClickLabel = label, role = Role.Button, onClick = onClick),
        ) {
            Icon(ImageVector.vectorResource(R.drawable.ic_phosphor_pencil_simple), label, tint = PompColors.GoldInk, modifier = Modifier.size(26.dp))
        }
    }
}

@Composable
internal fun ShellPairCell(
    text: String,
    small: Boolean,
    enabled: Boolean,
    selected: Boolean,
    matched: Boolean,
    wrong: Boolean,
    stateLabel: String,
    onClick: () -> Unit,
) {
    val border = when {
        wrong -> PompColors.Flame
        selected -> PompColors.Blue
        else -> PompColors.Divider
    }
    ShellRaised(
        modifier = Modifier.fillMaxWidth().alpha(if (matched) .4f else 1f),
        border = border,
        color = if (selected) PompColors.BlueSoft else PompColors.PaperRaised,
        radius = 16.dp,
    ) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier.fillMaxWidth().heightIn(min = if (shellHeight() < ShellShort) 60.dp else 72.dp)
                .selectable(selected = selected, enabled = enabled, role = Role.Button, onClick = onClick)
                .semantics {
                    contentDescription = text
                    if (stateLabel.isNotBlank()) stateDescription = stateLabel
                }
                .padding(horizontal = 8.dp, vertical = 8.dp),
        ) {
            Text(
                text = text,
                style = TextStyle(
                    fontFamily = FontFamily.SansSerif,
                    fontWeight = FontWeight.SemiBold,
                    fontSize = if (!small) minOf(24f, shellTextSize(text).value).sp else if (text.length > 40) 13.sp else 16.sp,
                    lineHeight = if (small && text.length > 40) 17.sp else if (small) 21.sp else 31.sp,
                ),
                color = PompColors.Ink,
                textAlign = TextAlign.Center,
                modifier = Modifier.clearAndSetSemantics {},
            )
        }
    }
}

// ------------------------------------------------------------------- the text

@Composable
internal fun ShellPhrase(text: String, pinyin: String = "", maxSize: TextUnit = 27.sp) {
    if (pinyin.isNotBlank()) {
        Text(pinyin, fontSize = 14.sp, lineHeight = 19.sp, fontWeight = FontWeight.Medium, color = PompColors.InkSecondary)
    }
    val size = shellTextSize(text).let { if (it.value > maxSize.value) maxSize else it }
    Text(
        text = text,
        style = TextStyle(
            fontFamily = FontFamily.SansSerif,
            fontWeight = FontWeight.SemiBold,
            fontSize = if (text.hasHanziText()) size else minOf(size.value, 20f).sp,
            lineHeight = (if (text.hasHanziText()) size.value else minOf(size.value, 20f)).times(1.35f).sp,
        ),
        color = PompColors.Ink,
    )
}

/** The skip test's question: the same shell, answered on the first tap as before. */
@Composable
internal fun ShellTapQuestion(
    card: ChoiceCard,
    selectedIndex: Int?,
    isAnswered: Boolean,
    isAudioLoading: Boolean,
    onPlayAudio: (String) -> Unit,
    onSelect: (Int) -> Unit,
) {
    val focus = remember(card) { cardFocus(card.kind, card.prompt.ifBlank { card.title }) }
    val spoken = when {
        card.kind == ChoiceKind.LISTENING -> card.audioText.orEmpty()
        card.kind == ChoiceKind.MEANING && focus.hanzi -> focus.text
        else -> ""
    }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        HskStageHeading(shellHeading(card, card.title), inset = false)
        ShellAsk(
            panda = { ShellPandaPose(shellPose(card), if (isAnswered) selectedIndex == card.correctIndex else null, card.materialRef, it) },
            isAudioLoading = isAudioLoading,
            onSpeak = if (spoken.isBlank()) null else { { onPlayAudio(spoken) } },
            bubble = when (card.kind) {
                ChoiceKind.LISTENING -> null
                ChoiceKind.GAP_FILL -> { { ShellPhrase(shellGapText(card.sentence?.takeIf { it.isNotBlank() } ?: card.prompt)) } }
                ChoiceKind.DIALOG_CLOZE -> { {
                    card.lines.forEach { line -> ShellPhrase("${line.speaker}: ${if (line.isBlank) "＿＿" else line.text}", maxSize = 18.sp) }
                } }
                else -> { { ShellPhrase(focus.text) } }
            },
        )
        card.options.forEachIndexed { index, option ->
            LessonAnswerOption(
                text = option,
                state = lessonOptionState(index, card.correctIndex, selectedIndex, isAnswered),
                enabled = !isAnswered,
                onClick = { onSelect(index) },
            )
        }
    }
}

/** The sentence with its hole drawn as a blue line, not as underscores. */
internal fun shellGapText(sentence: String): String = sentence.replace("____", " ＿＿ ")

// ------------------------------------------------------------------- the cards

/** What the Panda asks on a choice card, and the button that says it. */
@Composable
internal fun ShellChoiceQuestion(
    card: ChoiceCard,
    state: LessonUiState,
    showCharacter: Boolean,
    onPlayAudio: (String) -> Unit,
) {
    when (card.kind) {
        // Never write the listening answer or its pinyin before grading.
        ChoiceKind.LISTENING -> ShellAsk(card, state, showCharacter, onSpeak = { onPlayAudio(card.audioText.orEmpty()) })
        ChoiceKind.DIALOG_CLOZE -> ShellDialog(card, state, showCharacter)
        ChoiceKind.GAP_FILL -> ShellAsk(card, state, showCharacter) {
            ShellPhrase(shellGapText(card.sentence?.takeIf { it.isNotBlank() } ?: card.prompt))
        }
        else -> {
            val focus = remember(card) { cardFocus(card.kind, card.prompt.ifBlank { card.title }) }
            // The sound of a word whose reading is asked would be the answer.
            val speak: (() -> Unit)? = if (card.kind == ChoiceKind.MEANING && focus.hanzi) {
                { onPlayAudio(focus.text) }
            } else {
                null
            }
            ShellAsk(card, state, showCharacter, onSpeak = speak) { ShellPhrase(focus.text) }
        }
    }
}

@Composable
private fun ShellDialog(card: ChoiceCard, state: LessonUiState, showCharacter: Boolean) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        card.lines.forEachIndexed { index, line ->
            val mine = index % 2 == 1
            Row(
                Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.Bottom,
                horizontalArrangement = Arrangement.spacedBy(10.dp, if (mine) Alignment.End else Alignment.Start),
            ) {
                if (!mine) ShellSpeakerFace(line.speaker, mine, showCharacter, line.isBlank, card, state)
                Surface(
                    shape = RoundedCornerShape(18.dp),
                    color = PompColors.PaperRaised,
                    border = BorderStroke(2.dp, PompColors.Divider),
                    modifier = Modifier.weight(1f, fill = false),
                ) {
                    Column(Modifier.padding(horizontal = 14.dp, vertical = 11.dp)) {
                        // The later question may ask «what does A say?»: who speaks stays readable.
                        if (line.speaker.length > 1) {
                            Text(line.speaker, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = PompColors.InkSecondary)
                        }
                        if (line.isBlank) {
                            Box(Modifier.padding(top = 22.dp).width96().height(4.dp).background(PompColors.Blue))
                        } else {
                            ShellPhrase(line.text, maxSize = 21.sp)
                        }
                    }
                }
                if (mine) ShellSpeakerFace(line.speaker, mine, showCharacter, line.isBlank, card, state)
            }
        }
    }
}

private fun Modifier.width96(): Modifier = this.then(Modifier.widthIn(min = 96.dp))

@Composable
private fun ShellSpeakerFace(
    speaker: String,
    mine: Boolean,
    showCharacter: Boolean,
    asks: Boolean,
    card: LessonCard,
    state: LessonUiState,
) {
    Box(Modifier.sizeIn(minWidth = 58.dp, minHeight = 60.dp).semantics { contentDescription = speaker }) {
        Box(
            Modifier.size(54.dp).clip(RoundedCornerShape(50))
                .background(if (PompColors.IsDark) PompColors.OptionDepth else if (mine) Color(0xFFDCEBF7) else Color(0xFFF1E9D8)),
        ) {
            if (showCharacter) {
                PandaLessonStage(
                    gesture = PandaGesture.Still,
                    mood = if (asks) HskCharacterMood.Idle else HskCharacterMood.Correct,
                    reactionKey = state.cardIndex,
                    // The whole Panda is drawn; the circle shows its face.
                    modifier = Modifier.align(Alignment.TopCenter).requiredSize(width = 78.dp, height = 86.dp).offset(y = 17.dp),
                )
            }
        }
        if (speaker.length == 1) {
            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier.align(if (mine) Alignment.BottomStart else Alignment.BottomEnd).sizeIn(minWidth = 20.dp, minHeight = 20.dp)
                    .clip(RoundedCornerShape(50)).background(PompColors.Ink).clearAndSetSemantics {},
            ) {
                Text(speaker, fontSize = 11.sp, lineHeight = 14.sp, fontWeight = FontWeight.Bold, color = PompColors.Paper,
                    modifier = Modifier.padding(horizontal = 4.dp))
            }
        }
    }
}

/** A new word: pinyin, hanzi and meaning in one card; its timing stays in [NewWordCardView]. */
@Composable
internal fun ShellNewWord(
    card: NewWordCard,
    pinyin: PinyinVisibility,
    open: Boolean,
    isAudioLoading: Boolean,
    onPlayAudio: () -> Unit,
) {
    val shown = if (open) 1f else 0f
    ShellRaised(Modifier.fillMaxWidth()) {
        Box(Modifier.fillMaxWidth()) {
            Column(
                Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 20.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Text(
                    text = if (pinyin == PinyinVisibility.OFF) "" else listOf(card.pinyin, card.partOfSpeech).filter { it.isNotBlank() }.joinToString("  "),
                    fontSize = 22.sp,
                    lineHeight = 30.sp,
                    fontWeight = FontWeight.Medium,
                    color = PompColors.InkSecondary,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(horizontal = 48.dp).alpha(shown).hiddenUntil(open),
                )
                val size = when (card.hanzi.length) { 1, 2 -> 96.sp; 3, 4 -> 64.sp; in 5..7 -> 44.sp; else -> 32.sp }
                Text(
                    text = card.hanzi,
                    style = TextStyle(fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.SemiBold, fontSize = size, lineHeight = size * 1.2f),
                    color = PompColors.Ink,
                    textAlign = TextAlign.Center,
                )
                Text(
                    text = card.meaning,
                    fontSize = 21.sp,
                    lineHeight = 28.sp,
                    fontWeight = FontWeight.Bold,
                    color = PompColors.Ink,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 4.dp).alpha(shown).hiddenUntil(open),
                )
            }
            if (open) ShellSpeaker(isAudioLoading, onPlayAudio, Modifier.align(Alignment.TopEnd).padding(top = 12.dp, end = 12.dp))
        }
    }
}

private fun Modifier.hiddenUntil(open: Boolean): Modifier = if (open) this else this.clearAndSetSemantics {}

/** Grammar under the Panda's one-line explanation: the pattern, notes, examples. */
@Composable
internal fun ShellGrammarBody(
    card: GrammarCard,
    pinyin: PinyinVisibility,
    isAudioLoading: Boolean,
    onPlayAudio: (String) -> Unit,
) {
    val parts = remember(card) { grammarParts(card.rule) }
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        ShellPattern(stringResource(R.string.hsk_course_grammar_tutor_structure), parts.structure, PompColors.Blue)
        ShellPattern(stringResource(R.string.hsk_course_grammar_tutor_negation), parts.negation, PompColors.CinnabarInk)
        parts.notes.forEach { Text(it, style = MaterialTheme.typography.bodyLarge, color = PompColors.InkSecondary) }
        card.examples.forEach { example ->
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                ShellSpeaker(isAudioLoading, { onPlayAudio(example.hanzi) })
                Column(Modifier.weight(1f)) {
                    ShellPhrase(example.hanzi, if (pinyin == PinyinVisibility.ALL) example.pinyin else "", maxSize = 24.sp)
                    Text(example.translation, fontSize = 15.sp, lineHeight = 21.sp, color = PompColors.InkSecondary)
                }
            }
        }
    }
}

@Composable
private fun ShellPattern(label: String, text: String, ink: Color) {
    if (text.isBlank()) return
    Surface(color = PompColors.BlueSoft, shape = RoundedCornerShape(18.dp), modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(label, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = ink)
            Text(
                text,
                style = TextStyle(fontFamily = FontFamily.SansSerif, fontSize = 21.sp, lineHeight = 29.sp, fontWeight = FontWeight.Bold),
                color = if (PompColors.IsDark) PompColors.Ink else ink,
                textAlign = TextAlign.Center,
            )
        }
    }
}

// --------------------------------------------------------------- shared shapes

/** A white card on a flat edge, the shape of every answer, tile and pair. */
@Composable
internal fun ShellRaised(
    modifier: Modifier = Modifier,
    border: Color = PompColors.Divider,
    color: Color = PompColors.PaperRaised,
    radius: Dp = 18.dp,
    edge: Dp = 3.dp,
    content: @Composable () -> Unit,
) {
    val shape = RoundedCornerShape(radius)
    Box(modifier.padding(bottom = edge)) {
        Box(Modifier.matchParentSize().offset(y = edge).clip(shape).background(border))
        Surface(shape = shape, color = color, border = BorderStroke(2.dp, border), modifier = Modifier.fillMaxWidth(), content = content)
    }
}

/** One word tile. [ghost] keeps a used tile's place, so the bank never jumps. */
@Composable
internal fun ShellTile(text: String, enabled: Boolean, ghost: Boolean = false, onClick: () -> Unit) {
    val short = shellHeight() < ShellShort
    val shape = RoundedCornerShape(15.dp)
    val edge = if (ghost) Color.Transparent else PompColors.Divider
    Box(Modifier.padding(4.dp).padding(bottom = 2.dp)) {
        Box(Modifier.matchParentSize().offset(y = 2.dp).clip(shape).background(edge))
        Surface(
            onClick = onClick,
            enabled = enabled && !ghost,
            shape = shape,
            color = if (ghost) PompColors.Divider else PompColors.PaperRaised,
            border = BorderStroke(2.dp, edge),
            modifier = Modifier.heightIn(min = if (short) 48.dp else 52.dp).widthIn(min = 52.dp).alpha(if (enabled || ghost) 1f else .45f)
                .then(if (ghost) Modifier.clearAndSetSemantics {} else Modifier),
        ) {
            Text(
                text,
                style = TextStyle(
                    fontFamily = FontFamily.SansSerif,
                    fontWeight = FontWeight.SemiBold,
                    fontSize = if (text.hasHanziText()) 23.sp else 18.sp,
                    lineHeight = 30.sp,
                ),
                color = if (ghost) Color.Transparent else PompColors.Ink,
                modifier = Modifier.padding(horizontal = 14.dp, vertical = if (short) 7.dp else 9.dp),
            )
        }
    }
}

/** Ruled lines the sentence is laid on, instead of a box: one to start with on a short phone, so the tiles stay in sight. */
@Composable
internal fun Modifier.shellLines(): Modifier {
    val line = PompColors.Divider
    val short = shellHeight() < ShellShort
    return this.heightIn(min = if (short) 64.dp else 134.dp).drawBehind {
        val step = (if (short) 62.dp else 66.dp).toPx()
        var y = step
        while (y <= size.height + 1f) {
            drawLine(line, Offset(0f, y), Offset(size.width, y), strokeWidth = 2.dp.toPx())
            y += step
        }
    }
}
