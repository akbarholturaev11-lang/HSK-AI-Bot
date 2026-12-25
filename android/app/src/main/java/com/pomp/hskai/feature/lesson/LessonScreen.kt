package com.pomp.hskai.feature.lesson

import com.pomp.hskai.core.network.ApiError

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.wrapContentWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.vectorResource
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.key
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import com.pomp.hskai.core.design.components.hskMotionOff
import com.pomp.hskai.core.design.components.rememberHskCues
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.annotation.StringRes
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import kotlinx.coroutines.delay
import kotlin.math.PI
import kotlin.math.sin
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompShapes
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskBrandLoader
import com.pomp.hskai.core.design.components.HskBubbleText
import com.pomp.hskai.core.design.components.HskDepthButton
import com.pomp.hskai.core.design.components.HskSceneBackground
import com.pomp.hskai.core.design.components.HskStageHeading
import com.pomp.hskai.core.design.components.HskStageProgress
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.components.rememberExitGuard
import com.pomp.hskai.core.settings.PinyinVisibility
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.GrammarCard
import com.pomp.hskai.domain.model.LessonCard
import com.pomp.hskai.domain.model.MatchPairsCard
import com.pomp.hskai.domain.model.NewWordCard
import com.pomp.hskai.domain.model.PictureReviewCard
import com.pomp.hskai.domain.model.PronunciationCard
import com.pomp.hskai.domain.model.ReverseBuilderCard
import com.pomp.hskai.domain.model.SentenceBuilderCard
import com.pomp.hskai.domain.model.UnsupportedCard
import com.pomp.hskai.feature.limit.LimitGate
import com.pomp.hskai.feature.limit.SectionLimitOverlay

@Composable
internal fun PrimaryAction(
    text: String,
    onClick: () -> Unit,
    enabled: Boolean = true,
) {
    LessonActionButton(
        text = text,
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth(),
    )
}

@Composable
internal fun SecondaryAction(text: String, onClick: () -> Unit) {
    LessonActionButton(
        text = text,
        onClick = onClick,
        color = PompColors.PaperRaised,
        contentColor = PompColors.Ink,
        modifier = Modifier.fillMaxWidth(),
    )
}

/**
 * [onAskAssistant] hands a question to the AI chat together with the ready
 * answer the lesson already showed. Null hides the questions — the chat is
 * switched off, or there is no chat on this screen.
 */
@Composable
fun LessonScreen(
    state: LessonUiState,
    limit: LimitGate? = null,
    pinyin: PinyinVisibility,
    showTodayPlanHint: Boolean = false,
    /** How far the learner is in this HSK lesson, for the result. */
    way: LessonWay? = null,
    onAnswerChoice: (ChoiceCard, Int) -> Unit,
    onAnswerBuilder: (LessonCard, List<String>) -> Unit,
    onAnswerPairs: (MatchPairsCard) -> Unit,
    onAcknowledge: () -> Unit,
    onAdvance: () -> Unit,
    onPlayAudio: (String) -> Unit,
    onSpeakPronunciation: () -> Unit,
    onSkipPronunciation: () -> Unit,
    onRetryCompletion: () -> Unit,
    onOpenPinyinSettings: () -> Unit,
    onOpenWriter: (WriterTarget) -> Unit,
    onShowWriterCharacter: (Int) -> Unit,
    onCloseWriter: () -> Unit,
    onExit: () -> Unit,
    onAskAssistant: ((question: String, readyAnswer: String) -> Unit)? = null,
    /** In-lesson personal review (UIUX-007): its answer and its own Continue. */
    onAnswerAdaptive: (selectedIndex: Int?, selectedTokens: List<String>?) -> Unit = { _, _ -> },
    onContinueAdaptive: () -> Unit = {},
    /** Learning Loop scene or mission (3.4): its answer, its own Continue and its line voices. */
    onAnswerLearningLoop: (selectedIndex: Int?, selectedTokens: List<String>?) -> Unit = { _, _ -> },
    onContinueLearningLoop: () -> Unit = {},
    onSpeakLearningLoop: (part: String, index: Int, automatic: Boolean) -> Unit = { _, _, _ -> },
    /** UIUX-008 picture deck: say the word, skip the card, move a revealed card on. */
    onSpeakPicture: () -> Unit = {},
    onSkipPicture: () -> Unit = {},
    onContinuePicture: () -> Unit = {},
    /** The rhythm of the shared card shell: "I can't listen now" and the middle card's Continue. */
    onSkipListening: () -> Unit = {},
    onContinueHalf: () -> Unit = {},
    /** The refused lesson opens again after a watched video gave one lesson back. */
    onReload: () -> Unit = {},
    /** A character drawn with the finger: one stroke, skip, its own Continue. */
    onDrawStroke: (List<Offset>) -> Unit = {},
    onSkipWriting: () -> Unit = {},
    onContinueWriting: () -> Unit = {},
    onNoPinyinKeyboard: () -> Unit = {},
    onContinueTyping: () -> Unit = {},
    onAnswerBlocks: (List<String>) -> Unit = {},
    onPlaySlowAudio: (String) -> Unit = onPlayAudio,
    /** Settings can leave through the same guard as Android Back. */
    settingsSheet: @Composable (onExit: () -> Unit) -> Unit = {},
    modifier: Modifier = Modifier,
) {
    // A switch changed on the server waits for the next lesson.
    val live = LocalCardShell.current
    val shell = remember(state.lesson?.let { it.level to it.order }) { live }
    // With the rhythm a lesson lifts its curtain once, not again after the card in the middle.
    val curtain = remember(state.lesson?.let { it.level to it.order }) { mutableStateOf(true) }
    val outcome = state.outcome
    // Mid-lesson, Settings → Exit and the phone's Back ask before leaving; Back
    // used to close the whole app from here. Loaders, errors, the limit block
    // and the celebration are not a lesson in progress and just leave.
    val requestExit = rememberExitGuard(
        running = !state.isLoading &&
            state.lesson != null &&
            outcome is LessonOutcome.InProgress &&
            state.error !is ApiError.LimitReached,
        title = R.string.lesson_exit_title,
        body = R.string.lesson_exit_body,
        onExit = onExit,
        prompt = state.rhythm?.takeIf { shell }?.let { rhythm ->
            val left = state.totalCards - state.cardIndex - if (state.isAnswered || state.halfCard) 1 else 0
            val question: @Composable (() -> Unit, () -> Unit) -> Unit = { stay, leave -> LessonQuitPrompt(rhythm.minutes(left), stay, leave) }
            question
        },
    )
    CompositionLocalProvider(LocalCardShell provides shell) {
    Box(modifier = modifier.fillMaxSize()) {
        Surface(modifier = Modifier.fillMaxSize(), color = PompColors.Paper) {
            when {
                state.isLoading -> LessonEntryOverlay(alpha = 1f, key = "lesson-loading")
                state.lesson == null -> Centered {
                    Text(
                        text = (state.error as? ApiError.LimitReached)?.limitText
                            ?: stringResource(state.error?.messageRes ?: R.string.error_unknown),
                        style = MaterialTheme.typography.bodyLarge,
                        color = PompColors.InkSecondary,
                        textAlign = TextAlign.Center,
                    )
                    Spacer(Modifier.height(PompSpacing.Large))
                    SecondaryAction(stringResource(R.string.hsk_common_action_close), onExit)
                }
                outcome is LessonOutcome.PreviewExhausted -> PreviewEndBlock(onExit)
                outcome is LessonOutcome.Completed ->
                    LessonCompletionCelebration(
                        outcome = outcome,
                        isCheckpoint = state.lesson?.isCheckpoint == true,
                        rankBoard = state.rankBoard,
                        showTodayPlanHint = showTodayPlanHint,
                        way = way,
                        onExit = onExit,
                    )
                outcome is LessonOutcome.Failed -> FailedBlock(outcome, onRetryCompletion, onExit)
                state.learningLoop != null -> LessonLearningLoop(
                    state = state,
                    loop = state.learningLoop,
                    showPinyin = pinyin == PinyinVisibility.ALL,
                    onAnswer = onAnswerLearningLoop,
                    onContinue = onContinueLearningLoop,
                    onSpeak = onSpeakLearningLoop,
                    onOpenPinyinSettings = onOpenPinyinSettings,
                )
                state.halfCard -> LessonHalfCard(state, onOpenPinyinSettings, onContinueHalf)
                state.adaptive != null -> LessonAdaptiveReview(
                    state = state,
                    review = state.adaptive,
                    onAnswer = onAnswerAdaptive,
                    onContinue = onContinueAdaptive,
                    onPlayAudio = onPlayAudio,
                    onOpenPinyinSettings = onOpenPinyinSettings,
                )
                state.writing != null && shell -> LessonWriting(
                    state = state,
                    writing = state.writing,
                    onStroke = onDrawStroke,
                    onSkip = onSkipWriting,
                    onContinue = onContinueWriting,
                    onPlayAudio = onPlayAudio,
                    onOpenPinyinSettings = onOpenPinyinSettings,
                )
                state.typing != null && shell -> LessonTyping(
                    state = state,
                    task = state.typing,
                    onNoKeyboard = onNoPinyinKeyboard,
                    onContinue = onContinueTyping,
                    onPlayAudio = onPlayAudio,
                    onOpenPinyinSettings = onOpenPinyinSettings,
                )
                else -> Box(modifier = Modifier.fillMaxSize()) {
                    // The faded ink landscape sits under the cards only; the
                    // loader, the errors and the celebration keep their own ground.
                    HskSceneBackground(Modifier.fillMaxSize())
                    LessonBody(
                        state = state,
                        pinyin = pinyin,
                        onAnswerChoice = onAnswerChoice,
                        onAnswerBuilder = onAnswerBuilder,
                        onAnswerBlocks = onAnswerBlocks,
                        onPlaySlowAudio = onPlaySlowAudio,
                        onAnswerPairs = onAnswerPairs,
                        onAcknowledge = onAcknowledge,
                        onAdvance = onAdvance,
                        onPlayAudio = onPlayAudio,
                        onSpeakPronunciation = onSpeakPronunciation,
                        onSkipPronunciation = onSkipPronunciation,
                        onSpeakPicture = onSpeakPicture,
                        onSkipPicture = onSkipPicture,
                        onContinuePicture = onContinuePicture,
                        onSkipListening = onSkipListening,
                        onOpenPinyinSettings = onOpenPinyinSettings,
                        onOpenWriter = onOpenWriter,
                        onShowWriterCharacter = onShowWriterCharacter,
                        onCloseWriter = onCloseWriter,
                        onAskAssistant = onAskAssistant,
                        curtain = curtain.value || state.rhythm == null,
                        onCurtainLifted = { curtain.value = false },
                    )
                }
            }
        }

        /* Chegara tugaganda dars ustida AMALIY blok chiqadi — quruq matn
           emas, `LimitGate` bergan trial/obuna tugmalari bilan. Kurs
           xaritasi, Mashq va AI Voice bir xil `SectionLimitOverlay` ni
           ko'rsatadi; dars ham shundan chetda qolmasin.

           Ilgari bu blok `LessonLimitCompat.kt` dagi bir xil nomli ikkinchi
           `LessonScreen` da edi. Ikkita bir xil nomli composable — tuzoq:
           chaqiruvga yangi parametr qo'shilishi bilan Kotlin ikkinchisini
           tanlab qo'ydi va blok jim yo'qoldi. Shuning uchun u shu yerda. */
        val spent = state.error as? ApiError.LimitReached
        if (spent != null && limit != null) {
            SectionLimitOverlay(
                sectionTitle = stringResource(R.string.hsk_common_navigation_course),
                sourceKey = "course_lesson_limit",
                limit = limit,
                reason = spent.limitText ?: stringResource(R.string.limit_lesson_reason),
                // Qachon ochilishini server aytadi, bu yerda hisoblanmaydi.
                resetAt = spent.resetAt,
                onClose = onExit,
                // Once Pro is on, the lesson host loads this lesson again by itself.
                offer = spent.offer,
                onRestored = onReload,
            )
        }
    }
    }
    settingsSheet(requestExit)
}

/**
 * Same banner, same words the Kurs map shows when it is running on the phone's
 * own copy. A lesson opened offline can be read but not finished, so saying so
 * once at the top beats letting the completion button fail unexplained.
 */
@Composable
private fun StaleBanner() {
    Surface(
        color = PompColors.GoldSoft,
        shape = RoundedCornerShape(12.dp),
        modifier = Modifier.fillMaxWidth().padding(horizontal = PompSpacing.Large, vertical = PompSpacing.XSmall),
    ) {
        Text(
            stringResource(R.string.today_stale),
            style = MaterialTheme.typography.bodyMedium,
            color = PompColors.Ink,
            modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium),
        )
    }
}

@Composable
private fun Centered(content: @Composable () -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(PompSpacing.XLarge),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) { content() }
}

/** One instruction, stated once by the compact coach on every lesson step. */
@Composable
internal fun lessonHeading(card: LessonCard, section: String): String = when (card) {
    is ChoiceCard -> card.title.ifBlank {
        if (card.kind == ChoiceKind.LISTENING) stringResource(R.string.lesson_listen_and_choose) else section
    }
    is NewWordCard -> stringResource(R.string.lesson_new_word)
    is GrammarCard -> stringResource(R.string.hsk_course_grammar)
    is SentenceBuilderCard -> stringResource(if (planGaps(card) == null) R.string.lesson_build_sentence else R.string.lesson_fill_gaps)
    is ReverseBuilderCard -> stringResource(R.string.lesson_build_translation)
    is PronunciationCard -> stringResource(R.string.lesson_repeat_after_teacher)
    is PictureReviewCard -> stringResource(R.string.hsk_course_picture_review_title)
    is MatchPairsCard -> stringResource(R.string.hsk_course_match_pairs)
    is UnsupportedCard -> section
}

@Composable
private fun LessonBody(
    state: LessonUiState,
    pinyin: PinyinVisibility,
    onAnswerChoice: (ChoiceCard, Int) -> Unit,
    onAnswerBuilder: (LessonCard, List<String>) -> Unit,
    onAnswerBlocks: (List<String>) -> Unit,
    onPlaySlowAudio: (String) -> Unit,
    onAnswerPairs: (MatchPairsCard) -> Unit,
    onAcknowledge: () -> Unit,
    onAdvance: () -> Unit,
    onPlayAudio: (String) -> Unit,
    onSpeakPronunciation: () -> Unit,
    onSkipPronunciation: () -> Unit,
    onSpeakPicture: () -> Unit,
    onSkipPicture: () -> Unit,
    onContinuePicture: () -> Unit,
    onSkipListening: () -> Unit,
    onOpenPinyinSettings: () -> Unit,
    onOpenWriter: (WriterTarget) -> Unit,
    onShowWriterCharacter: (Int) -> Unit,
    onCloseWriter: () -> Unit,
    onAskAssistant: ((question: String, readyAnswer: String) -> Unit)?,
    curtain: Boolean,
    onCurtainLifted: () -> Unit,
) {
    val haptics = LocalHapticFeedback.current
    val cues = rememberHskCues()
    val card = state.currentCard ?: return
    // A question is answered in two steps: a tap only picks, Tekshirish checks.
    var selectedIndex by remember(card) { mutableStateOf<Int?>(null) }

    LaunchedEffect(state.answer, state.cardIndex) {
        val answer = state.answer
        if (answer is AnswerState.Checked) {
            val rhythm = state.rhythm
            if (rhythm != null) cues.play(rhythm.sound(answer.isCorrect))
            else haptics.performHapticFeedback(
                if (answer.isCorrect) HapticFeedbackType.LongPress else HapticFeedbackType.TextHandleMove
            )
        }
    }

    // The new-word card hides the CTA until it has opened, the way `cardWord`
    // keeps `#f-cta` hidden for its first 900ms. Reset per card.
    var newWordOpen by remember(card) { mutableStateOf(false) }

    var builderDraft by remember(card) { mutableStateOf<List<String>?>(null) }
    val writeTarget = state.writeTarget.takeUnless {
        card is ChoiceCard && card.kind == ChoiceKind.LISTENING && !state.isAnswered
    }

    val motionOff = hskMotionOff(LocalContext.current)
    val lessonEntryKey = state.lesson?.let { it.level to it.order }
    var entryVisible by remember(lessonEntryKey) { mutableStateOf(curtain) }
    val entryAlpha = remember(lessonEntryKey) { Animatable(1f) }
    LaunchedEffect(lessonEntryKey) {
        if (lessonEntryKey == null || !entryVisible) return@LaunchedEffect
        if (motionOff) {
            entryAlpha.snapTo(0f)
            entryVisible = false
            onCurtainLifted()
            return@LaunchedEffect
        }
        delay(720)
        entryAlpha.animateTo(0f, tween(durationMillis = 360))
        entryVisible = false
        onCurtainLifted()
    }

    // A voice card speaks as it arrives, the way the Mini App's `cardChoice`
    // (listening) and `cardPron` do: the teacher is heard first, without a tap.
    // It waits for the entry curtain, so the first card is not spoken unseen.
    val play by rememberUpdatedState(onPlayAudio)
    LaunchedEffect(state.cardIndex, entryVisible) {
        if (entryVisible || state.isAnswered) return@LaunchedEffect
        val spoken = when (card) {
            is ChoiceCard -> card.audioText.takeIf { card.kind == ChoiceKind.LISTENING }
            is PronunciationCard -> card.phrase
            else -> null
        }
        if (spoken.isNullOrBlank()) return@LaunchedEffect
        delay(VOICE_CARD_SPEAK_DELAY_MILLIS)
        play(spoken)
    }

    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val feedbackMaxHeight = maxHeight * 0.55f
        Column(modifier = Modifier.fillMaxSize()) {
            LessonTopBar(
                progress = state.progress,
                counter = state.studyCounter,
                heat = state.rhythm?.heat ?: 0,
                onOpenPinyinSettings = onOpenPinyinSettings,
                onOpenWriter = writeTarget?.let { { onOpenWriter(it) } },
            )
            if (state.isStale) StaleBanner()

            val checked = state.answer as? AnswerState.Checked
            val coachCharacter = if (
                checked != null &&
                !checked.isCorrect &&
                state.hearts == 1
            ) {
                LessonCharacter.Rabbit
            } else {
                lessonCharacterFor(card)
            }
            val pandaGesture = lessonPandaGesture(coachCharacter, card, state, motionOff)
            val coachReaction = checked?.takeIf { pandaGesture == null }?.let {
                lessonReactionFor(
                    correct = it.isCorrect,
                    hearts = state.hearts,
                    streak = state.answerStreak,
                )
            }
            val coachMood = when {
                checked == null -> LessonCharacterMood.Idle
                !checked.isCorrect && state.hearts == 1 -> LessonCharacterMood.OneHeart
                checked.isCorrect -> LessonCharacterMood.Correct
                else -> LessonCharacterMood.Wrong
            }
            val reactionKey = state.cardIndex to checked?.isCorrect
            val shell = LocalCardShell.current
            val blocks = state.blocks.takeIf { shell && card is ChoiceCard }
            val heading = if (blocks != null) stringResource(R.string.writing_card_blocks) else if (shell) shellHeading(card, state.currentSectionTitle) else lessonHeading(card, state.currentSectionTitle)
            val coachReady = !entryVisible

            // The question and its answers form one reading group. Never use
            // SpaceBetween here: it detached the material from its tile bank on
            // tall phones. Each card owns its scroll position and all text may grow.
            key(card) {
                BoxWithConstraints(modifier = Modifier.weight(1f).fillMaxWidth()) {
                    val viewport = maxHeight
                    CompositionLocalProvider(LocalLessonCoachLine provides heading) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .verticalScroll(rememberScrollState())
                                .padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(if (shell) PompSpacing.Large else PompSpacing.XLarge),
                        ) {
                            // Inside the scroll: large type must never push the answers out.
                            if (shell) HskStageHeading(heading, inset = false)
                            if (blocks != null) LessonBlocks(
                                task = blocks,
                                showPinyin = pinyin == PinyinVisibility.ALL,
                                isAnswered = state.isAnswered,
                                isAudioLoading = state.isAudioLoading,
                                onPlay = { onPlayAudio(blocks.hanzi) },
                                onPlaySlow = { onPlaySlowAudio(blocks.hanzi) },
                                onDraft = { builderDraft = it },
                            ) else if (shell) ShellQuestion(
                                compact = viewport < SHELL_COMPACT_VIEWPORT,
                                card = card,
                                state = state,
                                pinyin = pinyin,
                                showCharacter = coachReady,
                                onPlayAudio = onPlayAudio,
                            ) else LessonCoach(
                                character = coachCharacter,
                                pandaGesture = pandaGesture,
                                mood = coachMood,
                                reaction = coachReaction,
                                reactionKey = reactionKey,
                                showCharacter = coachReady,
                                showBubble = heading.isNotBlank(),
                                characterSize = 72.dp,
                            ) {
                                Text(heading, style = MaterialTheme.typography.titleMedium, color = PompColors.Ink)
                            }
                            when (card) {
                                is ChoiceCard -> {
                                    if (!shell) LessonChoiceMaterial(
                                        card = card,
                                        isAudioLoading = state.isAudioLoading,
                                        onPlayAudio = onPlayAudio,
                                    )
                                    if (blocks == null) LessonChoiceOptions(
                                        card = card,
                                        selectedIndex = selectedIndex,
                                        isAnswered = state.isAnswered,
                                        onSelect = { index -> selectedIndex = index },
                                    )
                                    LessonCardErrors(state)
                                }
                                is PronunciationCard -> {
                                    if (!shell) PronunciationCardView(
                                        card = card,
                                        pinyin = pinyin,
                                        isAudioLoading = state.isAudioLoading,
                                        isRecording = state.isPronunciationRecording,
                                        isScoring = state.isPronunciationScoring,
                                        isAnswered = state.isAnswered,
                                        onPlayAudio = onPlayAudio,
                                        onSpeak = onSpeakPronunciation,
                                        onSkip = onSkipPronunciation,
                                        isUnclear = state.pronunciationUnclear,
                                        showControls = false,
                                    )
                                }
                                is NewWordCard -> {
                                    NewWordCardView(
                                        card = card,
                                        pinyin = pinyin,
                                        isAudioLoading = state.isAudioLoading,
                                        onPlayAudio = onPlayAudio,
                                        onRevealed = { newWordOpen = true },
                                    )
                                    if (shell && coachReady && viewport >= SHELL_COMPACT_VIEWPORT) ShellPanda(card, state, Modifier.size(width = 150.dp, height = 165.dp))
                                    LessonCardErrors(state)
                                }
                                is GrammarCard -> {
                                    if (shell) ShellGrammarBody(card, pinyin, state.isAudioLoading, onPlayAudio) else GrammarCardView(card, pinyin)
                                    LessonCardErrors(state)
                                }
                                is SentenceBuilderCard -> {
                                    SentenceBuilderCardView(
                                        card = card,
                                        isAnswered = state.isAnswered,
                                        onDraftChanged = { builderDraft = it },
                                        onSubmit = { onAnswerBuilder(card, it) },
                                    )
                                    LessonCardErrors(state)
                                }
                                is ReverseBuilderCard -> {
                                    ReverseBuilderCardView(
                                        card = card,
                                        pinyin = pinyin,
                                        isAnswered = state.isAnswered,
                                        onDraftChanged = { builderDraft = it },
                                        onSubmit = { onAnswerBuilder(card, it) },
                                    )
                                    LessonCardErrors(state)
                                }
                                is MatchPairsCard -> {
                                    MatchPairsCardView(card, state.isAnswered) { onAnswerPairs(card) }
                                    LessonCardErrors(state)
                                }
                                is UnsupportedCard -> {
                                    UnsupportedCardView(card, onAcknowledge)
                                    LessonCardErrors(state)
                                }
                                is PictureReviewCard -> {
                                    val deck = state.pictureDeck
                                    if (deck != null) {
                                        PictureReviewDeckView(
                                            card = card,
                                            deck = deck,
                                            pinyin = pinyin,
                                            onSpeak = onSpeakPicture,
                                            onSkip = onSkipPicture,
                                            onContinue = onContinuePicture,
                                            minHeight = viewport - 128.dp,
                                            showControls = false,
                                        )
                                    }
                                }
                            }
                        }
                    }
                }

            }
            key(state.cardIndex, card) {
                FooterBar(
                    state = state,
                    card = card,
                    selectedChoice = if (blocks != null) builderDraft?.let { 0 } else selectedIndex,
                    acknowledgeReady = card !is NewWordCard || newWordOpen,
                    builderReady = builderDraft != null,
                    feedbackMaxHeight = feedbackMaxHeight,
                    onCheckBuilder = { builderDraft?.let { onAnswerBuilder(card, it) } },
                    onCheckChoice = {
                        val index = selectedIndex
                        if (blocks != null) builderDraft?.let(onAnswerBlocks)
                        else if (card is ChoiceCard && index != null) onAnswerChoice(card, index)
                    },
                    onAcknowledge = onAcknowledge,
                    onAdvance = onAdvance,
                    onAskAssistant = onAskAssistant,
                    onSpeakPronunciation = onSpeakPronunciation,
                    onSkipPronunciation = onSkipPronunciation,
                    onSpeakPicture = onSpeakPicture,
                    onSkipPicture = onSkipPicture,
                    onContinuePicture = onContinuePicture,
                    onSkipListening = onSkipListening.takeIf { state.rhythm != null && card.isListening },
                    onOpenWriter = writeTarget?.takeIf { shell && card is NewWordCard }?.let { { onOpenWriter(it) } },
                )
            }
        }

        if (entryVisible && lessonEntryKey != null) {
            LessonEntryOverlay(
                alpha = entryAlpha.value,
                key = lessonEntryKey,
            )
        }

    }

    state.writerChar?.let { target ->
        HanziWriterSheet(
            hanzi = target.hanzi,
            pinyin = target.pinyin,
            meaning = target.meaning,
            characters = target.characters,
            index = state.writerIndex,
            strokes = state.writerStrokes,
            isLoading = state.isWriterLoading,
            onShowCharacter = onShowWriterCharacter,
            onDismiss = onCloseWriter,
        )
    }
}

/** Audio and microphone failures, said under the card they happened on. */
@Composable
private fun LessonCardErrors(state: LessonUiState) {
    val messages = listOfNotNull(state.audioError?.messageRes, state.pronunciationError?.messageRes).distinct()
    if (messages.isEmpty()) return
    Column(
        modifier = Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite },
        verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
    ) {
        messages.forEach { message ->
            Text(
                text = stringResource(message),
                style = MaterialTheme.typography.bodyLarge,
                color = PompColors.FlameInk,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}

/** Below this the Panda under a word or a phrase would be cut by the footer. */
private val SHELL_COMPACT_VIEWPORT = 400.dp

/** Between the Mini App's 250 ms (listening) and 350 ms (say-after-me). */
private const val VOICE_CARD_SPEAK_DELAY_MILLIS = 300L

/** Native 48 dp utilities, true deck progress and one counter; no life display. */
@Composable
internal fun LessonTopBar(
    progress: Float,
    onOpenPinyinSettings: () -> Unit,
    counter: String? = null,
    onOpenWriter: (() -> Unit)? = null,
    /** 0–3, the run's warmth in the shared card shell. */
    heat: Int = 0,
) {
    val shell = LocalCardShell.current
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .statusBarsPadding()
            .padding(horizontal = PompSpacing.Small, vertical = PompSpacing.Small),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
    ) {
        IconButton(onClick = onOpenPinyinSettings, modifier = Modifier.size(48.dp)) {
            Icon(ImageVector.vectorResource(R.drawable.ic_phosphor_gear), stringResource(R.string.hsk_course_lesson_settings_title), tint = PompColors.InkSecondary)
        }
        if (shell) HskStageProgress(progress, Modifier.weight(1f).padding(end = PompSpacing.Medium), heat) else LinearProgressIndicator(
            progress = { progress.coerceIn(0f, 1f) },
            color = PompColors.Cinnabar,
            trackColor = PompColors.Divider,
            modifier = Modifier.weight(1f).height(8.dp).clip(RoundedCornerShape(4.dp)),
            gapSize = 0.dp,
            drawStopIndicator = {},
        )
        if (counter != null && !shell) {
            Text(counter, style = MaterialTheme.typography.labelLarge, color = PompColors.InkSecondary, maxLines = 1, softWrap = false, modifier = Modifier.wrapContentWidth(unbounded = true))
        }
        if (shell) {
            Unit // The pencil stands beside the main button there.
        } else if (onOpenWriter != null) {
            IconButton(onClick = onOpenWriter, modifier = Modifier.size(48.dp)) {
                Icon(ImageVector.vectorResource(R.drawable.ic_phosphor_pencil_simple), stringResource(R.string.lesson_writer_replay), tint = PompColors.InkSecondary)
            }
        } else {
            Spacer(Modifier.size(PompSpacing.Small))
        }
    }
}

/** The one next action, with native pressed/focus semantics and scalable copy. */
@Composable
internal fun LessonActionButton(
    text: String,
    onClick: () -> Unit,
    enabled: Boolean = true,
    loading: Boolean = false,
    color: Color = PompColors.Cinnabar,
    contentColor: Color = PompColors.OnCinnabar,
    modifier: Modifier = Modifier,
) {
    if (LocalCardShell.current) {
        HskDepthButton(
            text = text,
            color = color,
            onClick = onClick,
            modifier = modifier,
            enabled = enabled,
            loading = loading,
            contentColor = contentColor,
        )
        return
    }
    Surface(
        onClick = onClick,
        enabled = enabled && !loading,
        shape = PompShapes.Medium,
        color = if (enabled || loading) color else PompColors.Divider,
        contentColor = if (enabled || loading) contentColor else PompColors.Ink,
        modifier = modifier.fillMaxWidth().heightIn(min = 52.dp),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium),
            horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (loading) HskBrandLoader(compact = true)
            Text(text, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
        }
    }
}

@Composable
internal fun LessonEntryOverlay(
    alpha: Float,
    key: Any,
    @StringRes titleRes: Int = R.string.lesson_entry_title,
    @StringRes subtitleRes: Int = R.string.lesson_entry_subtitle,
) {
    val phase = if (hskMotionOff(LocalContext.current)) 0f else {
        val animated by rememberInfiniteTransition(label = "lesson-entry-dots").animateFloat(
            initialValue = 0f,
            targetValue = 1f,
            animationSpec = infiniteRepeatable(animation = tween(900), repeatMode = RepeatMode.Restart),
            label = "lesson-entry-dot-phase",
        )
        animated
    }
    Surface(
        color = PompColors.Paper,
        modifier = Modifier
            .fillMaxSize()
            .graphicsLayer {
                this.alpha = alpha
                scaleX = 1f + (1f - alpha) * .012f
                scaleY = 1f + (1f - alpha) * .012f
            },
    ) {
        Box(Modifier.fillMaxSize()) {
            HskSceneBackground(Modifier.fillMaxSize())
            Column(
                modifier = Modifier.fillMaxSize().padding(PompSpacing.XLarge),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            LessonCharacterStage(
                character = LessonCharacter.Panda,
                mood = LessonCharacterMood.Loading,
                reaction = LessonCharacterReaction.Pop,
                reactionKey = key,
                modifier = Modifier.size(width = 148.dp, height = 164.dp),
            )
            Spacer(Modifier.height(PompSpacing.Small))
            Text(
                text = stringResource(titleRes),
                style = MaterialTheme.typography.labelLarge.copy(fontSize = 14.sp),
                fontWeight = FontWeight.Bold,
                color = PompColors.Ink,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(PompSpacing.XSmall))
            Text(
                text = stringResource(subtitleRes),
                style = MaterialTheme.typography.bodySmall.copy(fontSize = 12.sp),
                color = PompColors.InkSecondary,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(PompSpacing.Medium))
            Canvas(Modifier.size(width = 42.dp, height = 12.dp)) {
                repeat(3) { index ->
                    val local = ((phase + index * .22f) % 1f)
                    val wave = ((sin(local * 2f * PI).toFloat() + 1f) / 2f)
                    drawCircle(
                        color = PompColors.Cinnabar.copy(alpha = .35f + wave * .65f),
                        radius = 2.5.dp.toPx(),
                        center = Offset(
                            x = 7.dp.toPx() + index * 14.dp.toPx(),
                            y = size.height / 2f - wave * 2.dp.toPx(),
                        ),
                    )
                }
            }
            }
        }
    }
}

/**
 * The bottom of the lesson: Tekshirish on a question until it is checked,
 * Davom etish on a teaching card, and after a check the result panel.
 */
@Composable
private fun FooterBar(
    state: LessonUiState,
    card: LessonCard,
    selectedChoice: Int?,
    acknowledgeReady: Boolean,
    builderReady: Boolean,
    feedbackMaxHeight: Dp,
    onCheckBuilder: () -> Unit,
    onCheckChoice: () -> Unit,
    onAcknowledge: () -> Unit,
    onAdvance: () -> Unit,
    onAskAssistant: ((question: String, readyAnswer: String) -> Unit)?,
    onSpeakPronunciation: () -> Unit,
    onSkipPronunciation: () -> Unit,
    onSpeakPicture: () -> Unit,
    onSkipPicture: () -> Unit,
    onContinuePicture: () -> Unit,
    /** Shared card shell: no listening cards for the rest of this lesson. */
    onSkipListening: (() -> Unit)? = null,
    /** Shared card shell: stroke practice, beside the button of a new word. */
    onOpenWriter: (() -> Unit)? = null,
) {
    val answer = state.answer
    if (answer is AnswerState.Checked) {
        val cue = state.rhythm?.cue
        Box {
            FeedbackPanel(
                answer = answer,
                offerHelp = !answer.isCorrect && card !is PronunciationCard,
                submitting = state.isSubmitting,
                onAdvance = onAdvance,
                onAskAssistant = onAskAssistant,
                maxHeight = feedbackMaxHeight,
                cue = cue,
            )
            if (cue != null && cue.beat > 0) RhythmBeat(cue)
        }
        return
    }

    val footer = Modifier.navigationBarsPadding().padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Large)
    when {
        card is PronunciationCard -> Column(modifier = footer.fillMaxWidth().testTag("lesson-speaking-controls")) {
            PronunciationControls(state.isPronunciationRecording, state.isPronunciationScoring, state.isAnswered,
                onSpeakPronunciation, onSkipPronunciation, state.pronunciationUnclear)
            LessonCardErrors(state)
        }
        card is PictureReviewCard -> state.pictureDeck?.let { deck ->
            Column(modifier = footer.fillMaxWidth().testTag("lesson-speaking-controls")) {
                PictureReviewControls(deck, onSpeakPicture, onSkipPicture, onContinuePicture)
            }
        }
        card is ChoiceCard -> Column(modifier = footer, horizontalAlignment = Alignment.CenterHorizontally) {
            if (onSkipListening != null) RhythmMuteButton(onSkipListening)
            LessonActionButton(
                text = stringResource(R.string.hsk_course_check),
                color = PompColors.Cinnabar,
                onClick = onCheckChoice,
                enabled = selectedChoice != null,
            )
        }
        card is SentenceBuilderCard || card is ReverseBuilderCard -> Box(modifier = footer) {
            LessonActionButton(
                text = stringResource(R.string.hsk_course_check),
                onClick = onCheckBuilder,
                enabled = builderReady,
            )
        }
        card is NewWordCard || card is GrammarCard -> ShellFooterRow(footer, onOpenWriter) { beside ->
            LessonActionButton(
                text = stringResource(R.string.hsk_common_action_continue),
                color = PompColors.Cinnabar,
                onClick = onAcknowledge,
                enabled = acknowledgeReady,
                modifier = beside,
            )
        }
    }
}

/**
 * The result of a check. A wrong answer on a graded card also gets the ready
 * answer — the card's own explanation, said by the AI tutor's avatar — and two
 * questions the learner can take to the AI chat. The ready answer asks no
 * model; only a question the learner taps does, so a lesson full of mistakes
 * does not spend AI on its own.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun FeedbackPanel(
    answer: AnswerState.Checked,
    offerHelp: Boolean,
    submitting: Boolean,
    onAdvance: () -> Unit,
    onAskAssistant: ((question: String, readyAnswer: String) -> Unit)?,
    maxHeight: Dp,
    /** The run's extra line, only in the shared card shell. */
    cue: RhythmCue? = null,
    /** Said instead of «right» or «wrong». */
    title: String? = null,
) {
    val accent = if (answer.isCorrect) PompColors.Jade else PompColors.Flame
    val statusInk = if (answer.isCorrect) PompColors.JadeInk else PompColors.FlameInk
    val actionInk = if (answer.isCorrect) PompColors.OnJade else PompColors.OnFlame
    val shell = LocalCardShell.current
    // A pronunciation score is not an answer the chat can explain.
    Surface(
        color = if (answer.isCorrect) PompColors.JadeSoft else PompColors.FlameSoft,
        modifier = Modifier.fillMaxWidth().heightIn(max = maxHeight).semantics { liveRegion = LiveRegionMode.Polite },
    ) {
        Column(
            modifier = Modifier.navigationBarsPadding().padding(PompSpacing.Large),
        ) {
            if (cue?.calm == true) RhythmCalmLine()
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
            ) {
                Icon(
                    imageVector = if (answer.isCorrect) ImageVector.vectorResource(R.drawable.ic_phosphor_check_circle) else ImageVector.vectorResource(R.drawable.ic_phosphor_x_circle),
                    contentDescription = null,
                    tint = statusInk,
                    modifier = Modifier.size(30.dp),
                )
                Text(
                    text = title ?: stringResource(if (answer.isCorrect) R.string.hsk_course_test_exam_tf_true else R.string.hsk_course_test_exam_tf_false),
                    fontSize = 22.sp,
                    lineHeight = 28.sp,
                    fontWeight = FontWeight.Bold,
                    color = statusInk,
                )
            }
            Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState())) {
            if (offerHelp) {
                if (answer.explanation.isNotBlank()) {
                    ReadyAnswer(text = answer.explanation, modifier = Modifier.padding(top = PompSpacing.Medium))
                }
                if (onAskAssistant != null) {
                    val mistake = stringResource(R.string.assistant_mistake)
                    val example = stringResource(R.string.assistant_example)
                    FlowRow(
                        modifier = Modifier.padding(start = PompSpacing.XXLarge, top = PompSpacing.Medium),
                        horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                        verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                    ) {
                        AskChip(text = mistake, onClick = { onAskAssistant(mistake, answer.explanation) })
                        AskChip(text = example, onClick = { onAskAssistant(example, answer.explanation) })
                    }
                }
            } else if (answer.explanation.isNotBlank()) {
                Text(
                    text = answer.explanation,
                    fontSize = if (shell) 16.sp else 14.sp,
                    lineHeight = if (shell) 22.sp else 20.sp,
                    fontWeight = if (shell) FontWeight.SemiBold else null,
                    color = if (shell) statusInk else PompColors.InkSecondary,
                    modifier = Modifier.padding(top = PompSpacing.Small),
                )
            }
            if (cue != null && cue.lost > 0) RhythmLostLine(cue.lost)
            }
            Spacer(Modifier.height(PompSpacing.Large))
            LessonActionButton(
                text = stringResource(if (shell && !answer.isCorrect) R.string.hsk_course_grammar_tutor_done else R.string.hsk_common_action_continue),
                color = accent,
                onClick = onAdvance,
                enabled = !submitting,
                loading = submitting,
                contentColor = actionInk,
            )
        }
    }
}

@Composable
private fun PreviewEndBlock(onExit: () -> Unit) {
    Centered {
        Text(
            text = stringResource(R.string.lesson_preview_over_title),
            style = MaterialTheme.typography.headlineMedium,
            color = PompColors.Ink,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(PompSpacing.Medium))
        Text(
            text = stringResource(R.string.lesson_preview_over_body),
            style = MaterialTheme.typography.bodyLarge,
            color = PompColors.InkSecondary,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(PompSpacing.XLarge))
        SecondaryAction(stringResource(R.string.hsk_common_action_close), onExit)
    }
}

@Composable
private fun FailedBlock(
    outcome: LessonOutcome.Failed,
    onRetry: () -> Unit,
    onExit: () -> Unit,
) {
    Centered {
        Text(
            text = stringResource(R.string.lesson_save_failed),
            style = MaterialTheme.typography.titleMedium,
            color = PompColors.FlameInk,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(PompSpacing.Small))
        Text(
            text = (outcome.error as? ApiError.LimitReached)?.limitText ?: stringResource(outcome.error.messageRes),
            style = MaterialTheme.typography.bodyMedium,
            color = PompColors.InkSecondary,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(PompSpacing.XLarge))
        PrimaryAction(stringResource(R.string.hsk_course_lesson_flow_retry), onClick = onRetry)
        Spacer(Modifier.height(PompSpacing.Small))
        SecondaryAction(stringResource(R.string.hsk_common_action_close), onExit)
    }
}
