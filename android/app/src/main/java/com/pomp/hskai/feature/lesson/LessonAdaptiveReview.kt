package com.pomp.hskai.feature.lesson

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.heightIn
import com.pomp.hskai.core.design.PompShapes
import com.pomp.hskai.core.design.PompTextStyles
import com.pomp.hskai.core.design.components.pandaSceneArt
import com.pomp.hskai.core.design.components.PandaScene
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.components.HskStageHeading
import com.pomp.hskai.core.design.components.HskBrandLoader
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.data.api.MistakeReviewQuestionDto
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.ui.graphics.Color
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
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskSceneBackground
import com.pomp.hskai.core.design.components.hskOptionState
import com.pomp.hskai.core.design.components.hskReactionFor
import com.pomp.hskai.feature.practice.mistakeCharacterFor
import com.pomp.hskai.feature.practice.practiceMoodFor
import kotlinx.coroutines.delay

/**
 * A personal review question inside an ordinary lesson (UIUX-007).
 *
 * It is the Xatolarim question in the lesson's own frame: the same top bar
 * (progress stays exactly where the base deck left it), a small
 * «Shaxsiy takror» line so the learner knows why it is here, and the server's
 * verdict. Nothing it shows or answers moves the lesson's score.
 */
@Composable
internal fun LessonAdaptiveReview(
    state: LessonUiState,
    review: AdaptiveReviewState,
    onAnswer: (selectedIndex: Int?, selectedTokens: List<String>?) -> Unit,
    onContinue: () -> Unit,
    onPlayAudio: (String) -> Unit,
    onOpenPinyinSettings: () -> Unit,
) {
    val question = review.item.question
    val feedback = review.feedback
    val locked = review.checking || feedback != null || review.savedOffline
    var picked by remember(review.item.id) { mutableStateOf<Int?>(null) }
    // Sentence building: indexes into question.tokens, in the order laid.
    var laid by remember(review.item.id) { mutableStateOf(listOf<Int>()) }
    val bottomInset = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()

    val play by rememberUpdatedState(onPlayAudio)
    LaunchedEffect(review.item.id) {
        if (question.autoplay && question.audioText.isNotBlank()) {
            delay(AUTOPLAY_DELAY_MILLIS)
            play(question.audioText)
        }
    }
    val haptics = LocalHapticFeedback.current
    LaunchedEffect(feedback) {
        val verdict = feedback ?: return@LaunchedEffect
        haptics.performHapticFeedback(
            if (verdict.correct) HapticFeedbackType.LongPress else HapticFeedbackType.TextHandleMove
        )
    }

    val shell = LocalCardShell.current
    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val feedbackMaxHeight = maxHeight * 0.55f
        HskSceneBackground(Modifier.fillMaxSize())
        Column(modifier = Modifier.fillMaxSize()) {
            LessonTopBar(
                progress = state.progress,
                onOpenPinyinSettings = onOpenPinyinSettings,
                counter = "${state.cardIndex + 1} / ${state.totalCards}",
            )
            if (shell) HskStageHeading(question.prompt)
            BoxWithConstraints(modifier = Modifier.weight(1f).fillMaxWidth()) {
                val viewport = maxHeight
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .verticalScroll(rememberScrollState())
                        .padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium),
                    verticalArrangement = Arrangement.spacedBy(if (shell) PompSpacing.Large else PompSpacing.XLarge),
                ) {
                    if (shell) {
                        AdaptiveLabel()
                        AdaptiveAsk(question, state.isAudioLoading, feedback?.correct) { onPlayAudio(question.audioText) }
                    } else LessonCoach(
                        character = mistakeCharacterFor(question.category),
                        mood = practiceMoodFor(feedback?.correct),
                        reaction = feedback?.let { hskReactionFor(correct = it.correct) },
                        reactionKey = review.item.id to feedback?.correct,
                    ) {
                        Text(question.prompt, style = MaterialTheme.typography.titleMedium, color = PompColors.Ink)
                    }
                    if (!shell) AdaptiveLabel()
                    if (!shell && (question.audioText.isNotBlank() || question.sentence.isNotBlank() || question.pinyin.isNotBlank())) {
                        LessonAdaptiveMaterial(
                            question = question,
                            isAudioLoading = state.isAudioLoading,
                            audioError = state.audioError,
                            onSpeak = { onPlayAudio(question.audioText) },
                        )
                    }
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                    ) {
                        if (question.isBuilder) {
                            LessonAdaptiveTokens(
                                tokens = question.tokens,
                                laid = laid,
                                enabled = !locked,
                                onLay = { laid = laid + it },
                                onLift = { position -> laid = laid.filterIndexed { index, _ -> index != position } },
                            )
                        }
                        val correctIndex = feedback?.correctIndex
                        question.options.forEachIndexed { index, option ->
                            LessonAnswerOption(
                                text = option,
                                state = if (correctIndex != null) {
                                    hskOptionState(index, correctIndex, review.selectedIndex, isAnswered = true)
                                } else {
                                    hskOptionState(index, -1, review.selectedIndex ?: picked, isAnswered = false)
                                },
                                enabled = !locked,
                                onClick = { picked = index },
                            )
                        }
                    }
                }
            }
            when {
                feedback != null -> FeedbackPanel(
                    answer = AnswerState.Checked(feedback.correct, buildList {
                        if (!feedback.correct && feedback.correctAnswer.isNotBlank()) {
                            add("${stringResource(R.string.hsk_course_right_ans)} ${feedback.correctAnswer}")
                        }
                        if (feedback.explanation.isNotBlank() && feedback.explanation != feedback.correctAnswer) add(feedback.explanation)
                    }.joinToString("\n")),
                    offerHelp = !feedback.correct,
                    submitting = false,
                    onAdvance = onContinue,
                    onAskAssistant = null,
                    maxHeight = feedbackMaxHeight,
                )
                review.savedOffline -> AdaptiveSavedPanel(onContinue = onContinue, bottomInset = bottomInset)
                else -> Box(Modifier.navigationBarsPadding().padding(PompSpacing.Large)) {
                    LessonActionButton(
                        text = stringResource(R.string.hsk_course_check),
                        enabled = if (question.isBuilder) laid.size == question.tokens.size else picked != null,
                        loading = review.checking,
                        onClick = {
                            if (question.isBuilder) onAnswer(null, laid.map { question.tokens[it] })
                            else picked?.let { onAnswer(it, null) }
                        },
                    )
                }
            }
        }
    }
}

/** The review question in the shared shell; a listening one never shows what is said. */
@Composable
private fun AdaptiveAsk(question: MistakeReviewQuestionDto, isAudioLoading: Boolean, correct: Boolean?, onSpeak: () -> Unit) {
    val listening = question.format in AdaptiveListening
    val sentence = question.sentence.takeIf { it.isNotBlank() && (!listening || it != question.audioText) }.orEmpty()
    val pinyin = if (listening) "" else question.pinyin
    val art = if (question.isBuilder) pandaSceneArt(PandaScene.Write) else if (question.audioText.isNotBlank()) ShellListens else ShellThinks
    ShellAsk(
        panda = { ShellPandaPose(art, correct, question.id, it) },
        isAudioLoading = isAudioLoading,
        onSpeak = onSpeak.takeIf { question.audioText.isNotBlank() },
        bubble = if (sentence.isBlank() && pinyin.isBlank()) null else {
            { if (sentence.isBlank()) ShellPhrase(pinyin) else ShellPhrase(shellGapText(sentence), pinyin) }
        },
    )
}

private val AdaptiveListening = setOf("listening_choice", "listening_pinyin", "sentence_listening", "listen_builder")

/** Why this question is here: one quiet line, not a badge. */
@Composable
private fun AdaptiveLabel() {
    Column(verticalArrangement = Arrangement.spacedBy(PompSpacing.XSmall)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
            Icon(ImageVector.vectorResource(R.drawable.ic_phosphor_clock_counter_clockwise), contentDescription = null, tint = PompColors.CinnabarInk, modifier = Modifier.size(16.dp))
            Text(stringResource(R.string.hsk_course_adaptive_label), style = MaterialTheme.typography.labelLarge, color = PompColors.CinnabarInk)
        }
        Text(stringResource(R.string.hsk_course_adaptive_hint), style = MaterialTheme.typography.bodyMedium, color = PompColors.InkSecondary)
    }
}

@Composable
private fun LessonAdaptiveMaterial(
    question: MistakeReviewQuestionDto,
    isAudioLoading: Boolean,
    audioError: ApiError?,
    onSpeak: () -> Unit,
) {
    val listening = question.format in AdaptiveListening
    Column(verticalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
        if (question.audioText.isNotBlank()) {
            Surface(
                onClick = onSpeak,
                enabled = !isAudioLoading,
                shape = PompShapes.Medium,
                color = PompColors.CinnabarSoft,
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
            ) {
                Row(
                    modifier = Modifier.padding(PompSpacing.Medium),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                ) {
                    if (isAudioLoading) HskBrandLoader(compact = true) else Icon(
                        ImageVector.vectorResource(R.drawable.ic_phosphor_speaker_high), contentDescription = null, tint = PompColors.CinnabarInk,
                    )
                    Text(stringResource(if (isAudioLoading) R.string.lesson_audio_loading else R.string.lesson_play_audio),
                        style = MaterialTheme.typography.labelLarge, color = PompColors.CinnabarInk)
                }
            }
        }
        if (question.sentence.isNotBlank() && (!listening || question.sentence != question.audioText)) {
            LessonStimulus(question.sentence)
        }
        if (!listening && question.pinyin.isNotBlank()) {
            Text(question.pinyin, style = PompTextStyles.pinyin, color = PompColors.CinnabarInk)
        }
        audioError?.let { Text(stringResource(it.messageRes), style = MaterialTheme.typography.bodyLarge, color = PompColors.FlameInk) }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun LessonAdaptiveTokens(
    tokens: List<String>, laid: List<Int>, enabled: Boolean,
    onLay: (Int) -> Unit, onLift: (Int) -> Unit,
) {
    val shell = LocalCardShell.current
    Column(verticalArrangement = Arrangement.spacedBy(PompSpacing.Large)) {
        Surface(
            shape = PompShapes.Medium, color = if (shell) Color.Transparent else PompColors.PaperRaised,
            border = if (shell) null else BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.fillMaxWidth().then(if (shell) Modifier.shellLines() else Modifier.heightIn(min = 64.dp)),
        ) {
            FlowRow(modifier = Modifier.padding(PompSpacing.Small)) {
                laid.forEachIndexed { position, index ->
                    LessonTokenTile(tokens[index], enabled) { onLift(position) }
                }
            }
        }
        FlowRow(horizontalArrangement = if (shell) Arrangement.Center else Arrangement.Start, modifier = Modifier.fillMaxWidth()) {
            tokens.indices.filterNot { !shell && it in laid }.forEach { index ->
                if (index in laid) ShellTile(tokens[index], enabled = false, ghost = true) {}
                else LessonTokenTile(tokens[index], enabled) { onLay(index) }
            }
        }
    }
}

/** No connection: the answer waits on the phone and the lesson goes on. */
@Composable
private fun AdaptiveSavedPanel(onContinue: () -> Unit, bottomInset: Dp) {
    Surface(color = PompColors.GoldSoft, modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(start = PompSpacing.Large, end = PompSpacing.Large, top = PompSpacing.Large, bottom = PompSpacing.Large + bottomInset)) {
            Text(
                text = stringResource(R.string.hsk_course_adaptive_saved_offline),
                fontSize = 15.sp,
                lineHeight = 21.sp,
                color = PompColors.Ink,
            )
            Spacer(Modifier.height(PompSpacing.Large))
            LessonActionButton(
                text = stringResource(R.string.hsk_common_action_continue),
                color = PompColors.Cinnabar,
                onClick = onContinue,
            )
        }
    }
}

private const val AUTOPLAY_DELAY_MILLIS = 250L
