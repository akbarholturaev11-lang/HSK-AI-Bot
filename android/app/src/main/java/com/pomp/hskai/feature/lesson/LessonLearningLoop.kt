package com.pomp.hskai.feature.lesson

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import androidx.annotation.DrawableRes
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Chat
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.filled.TrackChanges
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.res.vectorResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompShapes
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskCharacter
import com.pomp.hskai.core.design.components.HskCharacterMood
import com.pomp.hskai.core.design.components.HskCharacterReaction
import com.pomp.hskai.core.design.components.HskCharacterStage
import com.pomp.hskai.core.design.components.HskSceneBackground
import com.pomp.hskai.core.design.components.hskMotionOff
import com.pomp.hskai.core.design.components.hskOptionState
import com.pomp.hskai.core.design.components.hskReactionFor
import com.pomp.hskai.data.api.LoopTurnDto
import kotlinx.coroutines.delay

/**
 * A Learning Loop scene or mission inside the lesson (task 3.4), the
 * Mini App's `loopRender` in the lesson's own frame.
 *
 * One idea on the screen: a calm place, the partner standing in it, a short
 * talk with the learner's turn left open, and one way to answer. Only the
 * partner's line speaks by itself; every line can be heard again. Nothing here
 * moves the lesson's score, hearts or streak.
 */
@Composable
internal fun LessonLearningLoop(
    state: LessonUiState,
    loop: LearningLoopCardState,
    showPinyin: Boolean,
    onAnswer: (selectedIndex: Int?, selectedTokens: List<String>?) -> Unit,
    onContinue: () -> Unit,
    onSpeak: (part: String, index: Int, automatic: Boolean) -> Unit,
    onOpenPinyinSettings: () -> Unit,
) {
    if (loop.isProbe) {
        LoopProbeCard(state, loop, showPinyin, onAnswer, onContinue, onOpenPinyinSettings)
        return
    }
    val question = loop.receipt.question
    val presentation = loop.receipt.presentation
    val tokens = question.tokens
    val partner = loopPartner(presentation?.partner)
    val motionOff = hskMotionOff(LocalContext.current)
    val speak by rememberUpdatedState(onSpeak)
    val haptics = LocalHapticFeedback.current
    // Sentence building: indexes into the tiles, in the order laid.
    var laid by remember(loop.receipt.id) { mutableStateOf(listOf<Int>()) }
    // The partner's last opening line types for a moment, then says itself.
    var typed by remember(loop.receipt.id) { mutableStateOf(false) }
    val lastPartner = loop.lastPartnerTurn
    LaunchedEffect(loop.receipt.id) {
        delay(if (motionOff) 120L else OPENING_TYPING_MILLIS)
        typed = true
        if (lastPartner >= 0) speak(LessonViewModel.LOOP_PART_TURN, lastPartner, true)
    }
    val firstReply = loop.continuation.indexOfFirst { it.speaker != loop.learnerSpeaker }
    var replyTyped by remember(loop.receipt.id, loop.continuation.size) { mutableStateOf(false) }
    LaunchedEffect(loop.receipt.id, loop.continuation.size) {
        if (firstReply < 0) return@LaunchedEffect
        delay(if (motionOff) 120L else REPLY_TYPING_MILLIS)
        replyTyped = true
        speak(LessonViewModel.LOOP_PART_CONTINUATION, firstReply, true)
    }
    LaunchedEffect(loop.correct) {
        val correct = loop.correct ?: return@LaunchedEffect
        haptics.performHapticFeedback(if (correct) HapticFeedbackType.LongPress else HapticFeedbackType.TextHandleMove)
    }
    val mood = when {
        loop.checking -> HskCharacterMood.Loading
        loop.correct == true -> HskCharacterMood.Correct
        loop.correct == false -> HskCharacterMood.Wrong
        else -> HskCharacterMood.Idle
    }

    // Once answered, keep the newest line (model, reply) in view above the
    // feedback panel. Only growth scrolls, so a learner who scrolls back up
    // is never pulled down again.
    val scroll = rememberScrollState()
    LaunchedEffect(loop.receipt.id, loop.answered || loop.checking) {
        if (!loop.answered && !loop.checking) return@LaunchedEffect
        var last = scroll.maxValue
        snapshotFlow { scroll.maxValue }.collect { max ->
            if (max > last) {
                if (motionOff) scroll.scrollTo(max) else scroll.animateScrollTo(max)
            }
            last = max
        }
    }

    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val feedbackMaxHeight = maxHeight * 0.4f
        HskSceneBackground(Modifier.fillMaxSize())
        Column(modifier = Modifier.fillMaxSize()) {
            LessonTopBar(
                progress = state.progress,
                onOpenPinyinSettings = onOpenPinyinSettings,
                counter = "${(state.cardIndex + 1).coerceAtMost(state.totalCards)} / ${state.totalCards}",
            )
            Column(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
                    .verticalScroll(scroll)
                    .padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Small),
                verticalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
            ) {
                LoopFamilyLabel(scene = loop.isScene)
                LoopStage(
                    setting = presentation?.setting,
                    label = presentation?.sceneLabel.orEmpty(),
                    partner = partner,
                    mood = mood,
                    reaction = loop.correct?.let { hskReactionFor(correct = it) },
                    reactionKey = loop.receipt.id to loop.correct,
                )
                loop.turns.forEachIndexed { index, turn ->
                    if (turn.speaker == loop.learnerSpeaker) {
                        LoopMine(turn, showPinyin, onSpeak = { onSpeak(LessonViewModel.LOOP_PART_TURN, index, false) })
                    } else {
                        LoopTheirs(
                            turn = turn,
                            typing = index == lastPartner && !typed,
                            showPinyin = showPinyin,
                            onSpeak = { onSpeak(LessonViewModel.LOOP_PART_TURN, index, false) },
                        )
                    }
                }
                if (!loop.isScene && question.prompt.isNotBlank()) LoopTask(question.prompt)
                val model = loop.model
                if (model != null) {
                    LoopMine(
                        turn = model,
                        showPinyin = showPinyin,
                        verdict = loop.correct,
                        tag = if (!loop.isScene || loop.correct == false) stringResource(R.string.hsk_course_learning_loop_model) else null,
                        onSpeak = { onSpeak(LessonViewModel.LOOP_PART_MODEL, 0, false) },
                    )
                } else {
                    LoopGap()
                }
                loop.continuation.forEachIndexed { index, turn ->
                    if (turn.speaker == loop.learnerSpeaker) {
                        LoopMine(turn, showPinyin, onSpeak = { onSpeak(LessonViewModel.LOOP_PART_CONTINUATION, index, false) })
                    } else {
                        LoopTheirs(
                            turn = turn,
                            typing = index == firstReply && !replyTyped,
                            showPinyin = showPinyin,
                            onSpeak = { onSpeak(LessonViewModel.LOOP_PART_CONTINUATION, index, false) },
                        )
                    }
                }
                if (loop.isScene && !loop.answered) {
                    Text(
                        text = stringResource(
                            if (tokens != null) R.string.hsk_course_learning_loop_scene_tiles
                            else R.string.hsk_course_learning_loop_scene_choice,
                        ),
                        style = MaterialTheme.typography.titleMedium,
                        color = PompColors.Ink,
                    )
                }
                if (!loop.answered || loop.correctIndex != null || tokens != null) {
                    if (tokens != null) {
                        LoopTiles(
                            tokens = tokens,
                            laid = laid,
                            enabled = !loop.locked,
                            verdict = loop.correct,
                            onLay = { index ->
                                laid = laid + index
                                if (laid.size == tokens.size) onAnswer(null, laid.map { tokens[it] })
                            },
                            onLift = { position -> laid = laid.filterIndexed { k, _ -> k != position } },
                        )
                    } else {
                        Column(verticalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
                            question.options.orEmpty().forEachIndexed { index, option ->
                                LessonAnswerOption(
                                    text = option,
                                    state = hskOptionState(
                                        index,
                                        loop.correctIndex ?: -1,
                                        loop.selectedIndex,
                                        isAnswered = loop.correctIndex != null,
                                    ),
                                    enabled = !loop.locked,
                                    onClick = { onAnswer(index, null) },
                                )
                            }
                        }
                    }
                }
                if (loop.checking) {
                    Text(
                        text = stringResource(R.string.hsk_course_learning_loop_checking),
                        style = MaterialTheme.typography.bodyMedium,
                        color = PompColors.InkSecondary,
                        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                    )
                }
                Spacer(Modifier.height(PompSpacing.Small))
            }
            when {
                loop.correct != null -> FeedbackPanel(
                    answer = AnswerState.Checked(loop.correct, ""),
                    offerHelp = false,
                    submitting = false,
                    onAdvance = onContinue,
                    onAskAssistant = null,
                    maxHeight = feedbackMaxHeight,
                )
                loop.unchecked -> LoopUncheckedPanel(onContinue)
            }
        }
    }
}

/**
 * The common probe (task 4.1): the lesson's own "what does it mean?" question,
 * with no scene, partner or hint, the same in both arms. The answer stays
 * neutral ("checking") until the server's verdict; no key is on the phone
 * before it.
 */
@Composable
private fun LoopProbeCard(
    state: LessonUiState,
    loop: LearningLoopCardState,
    showPinyin: Boolean,
    onAnswer: (selectedIndex: Int?, selectedTokens: List<String>?) -> Unit,
    onContinue: () -> Unit,
    onOpenPinyinSettings: () -> Unit,
) {
    val question = loop.receipt.question
    val haptics = LocalHapticFeedback.current
    LaunchedEffect(loop.correct) {
        val correct = loop.correct ?: return@LaunchedEffect
        haptics.performHapticFeedback(if (correct) HapticFeedbackType.LongPress else HapticFeedbackType.TextHandleMove)
    }
    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val feedbackMaxHeight = maxHeight * 0.4f
        HskSceneBackground(Modifier.fillMaxSize())
        Column(modifier = Modifier.fillMaxSize()) {
            LessonTopBar(
                progress = state.progress,
                onOpenPinyinSettings = onOpenPinyinSettings,
                counter = "${(state.cardIndex + 1).coerceAtMost(state.totalCards)} / ${state.totalCards}",
            )
            Column(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Small),
                verticalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
            ) {
                Text(
                    text = stringResource(R.string.hsk_course_lesson_flow_meaning_question),
                    style = MaterialTheme.typography.titleMedium,
                    color = PompColors.Ink,
                )
                Surface(
                    shape = PompShapes.Medium,
                    color = PompColors.PaperRaised,
                    border = BorderStroke(1.dp, PompColors.Divider),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Column(
                        modifier = Modifier.fillMaxWidth().padding(PompSpacing.Large),
                        verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                        horizontalAlignment = Alignment.CenterHorizontally,
                    ) {
                        LessonStimulus(question.prompt)
                        if (showPinyin && question.pinyin.isNotBlank()) {
                            Text(question.pinyin, fontSize = 15.sp, lineHeight = 20.sp, color = PompColors.CinnabarInk)
                        }
                    }
                }
                Column(verticalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
                    question.options.orEmpty().forEachIndexed { index, option ->
                        LessonAnswerOption(
                            text = option,
                            state = hskOptionState(
                                index,
                                loop.correctIndex ?: -1,
                                loop.selectedIndex,
                                isAnswered = loop.correctIndex != null,
                            ),
                            enabled = !loop.locked,
                            onClick = { onAnswer(index, null) },
                        )
                    }
                }
                if (loop.checking) {
                    Text(
                        text = stringResource(R.string.hsk_course_learning_loop_checking),
                        style = MaterialTheme.typography.bodyMedium,
                        color = PompColors.InkSecondary,
                        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                    )
                }
                Spacer(Modifier.height(PompSpacing.Small))
            }
            when {
                loop.correct != null -> FeedbackPanel(
                    answer = AnswerState.Checked(loop.correct, ""),
                    offerHelp = false,
                    submitting = false,
                    onAdvance = onContinue,
                    onAskAssistant = null,
                    maxHeight = feedbackMaxHeight,
                )
                loop.unchecked -> LoopUncheckedPanel(onContinue)
            }
        }
    }
}

/** Unknown or missing partner ids fall back to the practice monkey, as on the web. */
internal fun loopPartner(id: String?): HskCharacter = when (id) {
    "panda" -> HskCharacter.Panda
    "dragon" -> HskCharacter.Dragon
    "crane" -> HskCharacter.Crane
    "rabbit" -> HskCharacter.Rabbit
    else -> HskCharacter.Monkey
}

/** The reviewed places; anything else gets the plain ground, never another place. */
@DrawableRes
internal fun loopSettingBack(setting: String?): Int? = when (setting) {
    "classroom" -> R.drawable.hsk_scene_classroom_back
    "cafe" -> R.drawable.hsk_scene_cafe_back
    "restaurant" -> R.drawable.hsk_scene_restaurant_back
    "library" -> R.drawable.hsk_scene_library_back
    "home" -> R.drawable.hsk_scene_home_back
    "street" -> R.drawable.hsk_scene_street_back
    "shop" -> R.drawable.hsk_scene_shop_back
    "office" -> R.drawable.hsk_scene_office_back
    "park" -> R.drawable.hsk_scene_park_back
    "sport" -> R.drawable.hsk_scene_sport_back
    "travel" -> R.drawable.hsk_scene_travel_back
    else -> null
}

@DrawableRes
internal fun loopSettingFront(setting: String?): Int? = when (setting) {
    "classroom" -> R.drawable.hsk_scene_classroom_front
    "cafe" -> R.drawable.hsk_scene_cafe_front
    "restaurant" -> R.drawable.hsk_scene_restaurant_front
    "library" -> R.drawable.hsk_scene_library_front
    "home" -> R.drawable.hsk_scene_home_front
    "street" -> R.drawable.hsk_scene_street_front
    "shop" -> R.drawable.hsk_scene_shop_front
    "office" -> R.drawable.hsk_scene_office_front
    "park" -> R.drawable.hsk_scene_park_front
    "sport" -> R.drawable.hsk_scene_sport_front
    "travel" -> R.drawable.hsk_scene_travel_front
    else -> null
}

@Composable
private fun LoopFamilyLabel(scene: Boolean) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
        Icon(
            imageVector = if (scene) Icons.AutoMirrored.Outlined.Chat else Icons.Filled.TrackChanges,
            contentDescription = null,
            tint = PompColors.CinnabarInk,
            modifier = Modifier.size(16.dp),
        )
        Text(
            text = stringResource(if (scene) R.string.hsk_course_learning_loop_scene else R.string.hsk_course_learning_loop_mission),
            style = MaterialTheme.typography.labelLarge,
            color = PompColors.CinnabarInk,
        )
    }
}

/** The place (back layer), the partner standing in it, then the front layer at its feet. */
@Composable
private fun LoopStage(
    setting: String?,
    label: String,
    partner: HskCharacter,
    mood: HskCharacterMood,
    reaction: HskCharacterReaction?,
    reactionKey: Any?,
) {
    val back = loopSettingBack(setting)
    val front = loopSettingFront(setting)
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .aspectRatio(STAGE_ASPECT)
            .clip(RoundedCornerShape(20.dp))
            .background(PompColors.CardSurface)
            .semantics { contentDescription = label },
    ) {
        if (back != null) {
            Image(painterResource(back), null, contentScale = ContentScale.Crop, alignment = Alignment.BottomCenter, modifier = Modifier.fillMaxSize())
        }
        HskCharacterStage(
            character = partner,
            mood = mood,
            reaction = reaction,
            reactionKey = reactionKey,
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .padding(bottom = PompSpacing.Small)
                .size(width = 120.dp, height = 140.dp),
        )
        if (front != null) {
            Image(painterResource(front), null, contentScale = ContentScale.Crop, alignment = Alignment.BottomCenter, modifier = Modifier.fillMaxSize())
        }
        if (label.isNotBlank()) {
            Surface(
                shape = CircleShape,
                color = PompColors.PaperRaised.copy(alpha = 0.92f),
                modifier = Modifier.align(Alignment.TopStart).padding(PompSpacing.Small),
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Icon(Icons.Filled.Place, null, tint = PompColors.CinnabarInk, modifier = Modifier.size(14.dp))
                    Text(label, style = MaterialTheme.typography.labelMedium, color = PompColors.Ink, maxLines = 1)
                }
            }
        }
    }
}

@Composable
private fun LoopTheirs(turn: LoopTurnDto, typing: Boolean, showPinyin: Boolean, onSpeak: () -> Unit) {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Start) {
        Surface(
            color = PompColors.PaperRaised,
            border = BorderStroke(1.dp, PompColors.Divider),
            shape = RoundedCornerShape(topStart = 4.dp, topEnd = 16.dp, bottomEnd = 16.dp, bottomStart = 16.dp),
            modifier = Modifier.widthIn(max = 300.dp),
        ) {
            if (typing) TypingDots(Modifier.padding(horizontal = 16.dp, vertical = 14.dp))
            else LoopLine(turn, showPinyin, onSpeak)
        }
    }
}

@Composable
private fun LoopMine(
    turn: LoopTurnDto,
    showPinyin: Boolean,
    verdict: Boolean? = null,
    tag: String? = null,
    onSpeak: () -> Unit,
) {
    val (fill, edge) = when (verdict) {
        true -> PompColors.JadeSoft to PompColors.Jade
        false -> PompColors.FlameSoft to PompColors.Flame
        null -> PompColors.CinnabarSoft to PompColors.Divider
    }
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
        Surface(
            color = fill,
            border = BorderStroke(1.dp, edge),
            shape = RoundedCornerShape(topStart = 16.dp, topEnd = 4.dp, bottomEnd = 16.dp, bottomStart = 16.dp),
            modifier = Modifier.widthIn(max = 300.dp),
        ) {
            Column {
                if (tag != null) {
                    Text(
                        text = tag,
                        style = MaterialTheme.typography.labelSmall,
                        color = PompColors.InkSecondary,
                        modifier = Modifier.padding(start = 14.dp, top = 8.dp),
                    )
                }
                LoopLine(turn, showPinyin, onSpeak)
            }
        }
    }
}

/** Hanzi, pinyin (when the learner keeps it on) and translation, with its own replay. */
@Composable
private fun LoopLine(turn: LoopTurnDto, showPinyin: Boolean, onSpeak: () -> Unit) {
    Row(
        modifier = Modifier.padding(start = 4.dp, end = 14.dp, top = 6.dp, bottom = 10.dp),
        verticalAlignment = Alignment.Top,
    ) {
        IconButton(onClick = onSpeak, modifier = Modifier.size(40.dp)) {
            Icon(
                ImageVector.vectorResource(R.drawable.ic_phosphor_speaker_high),
                contentDescription = stringResource(R.string.hsk_course_listen),
                tint = PompColors.CinnabarInk,
                modifier = Modifier.size(20.dp),
            )
        }
        Column(Modifier.padding(top = 6.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(turn.zh, fontSize = 20.sp, lineHeight = 28.sp, fontWeight = FontWeight.SemiBold, color = PompColors.Ink)
            if (showPinyin && turn.pinyin.isNotBlank()) {
                Text(turn.pinyin, fontSize = 13.sp, lineHeight = 18.sp, color = PompColors.CinnabarInk)
            }
            if (turn.translation.isNotBlank()) {
                Text(turn.translation, fontSize = 13.sp, lineHeight = 18.sp, color = PompColors.InkSecondary)
            }
        }
    }
}

/** The learner's open turn: a quiet dashed-looking slot until the model fills it. */
@Composable
private fun LoopGap() {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
        Surface(
            color = PompColors.Paper,
            border = BorderStroke(1.5.dp, PompColors.Cinnabar.copy(alpha = 0.45f)),
            shape = RoundedCornerShape(topStart = 16.dp, topEnd = 4.dp, bottomEnd = 16.dp, bottomStart = 16.dp),
        ) {
            Row(
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
            ) {
                TypingDots()
                Text(
                    text = stringResource(R.string.hsk_course_learning_loop_your_turn),
                    style = MaterialTheme.typography.labelLarge,
                    color = PompColors.CinnabarInk,
                )
            }
        }
    }
}

@Composable
private fun LoopTask(prompt: String) {
    Surface(shape = PompShapes.Medium, color = PompColors.GoldSoft, modifier = Modifier.fillMaxWidth()) {
        Row(
            modifier = Modifier.padding(PompSpacing.Medium),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
        ) {
            Icon(Icons.Filled.TrackChanges, null, tint = PompColors.GoldInk, modifier = Modifier.size(20.dp))
            Text(prompt, style = MaterialTheme.typography.titleMedium, color = PompColors.Ink)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun LoopTiles(
    tokens: List<String>,
    laid: List<Int>,
    enabled: Boolean,
    verdict: Boolean?,
    onLay: (Int) -> Unit,
    onLift: (Int) -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(PompSpacing.Large)) {
        Surface(
            shape = PompShapes.Medium,
            color = PompColors.PaperRaised,
            border = BorderStroke(
                1.dp,
                when (verdict) { true -> PompColors.Jade; false -> PompColors.Flame; null -> PompColors.Divider },
            ),
            modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp),
        ) {
            FlowRow(modifier = Modifier.padding(PompSpacing.Small)) {
                laid.forEachIndexed { position, index -> LessonTokenTile(tokens[index], enabled) { onLift(position) } }
            }
        }
        if (enabled) {
            FlowRow {
                tokens.indices.filterNot { it in laid }.forEach { index -> LessonTokenTile(tokens[index], true) { onLay(index) } }
            }
        }
    }
}

@Composable
private fun TypingDots(modifier: Modifier = Modifier) {
    val still = hskMotionOff(LocalContext.current)
    val phase = if (still) 0f else {
        val value by rememberInfiniteTransition(label = "loop-dots").animateFloat(
            initialValue = 0f,
            targetValue = 3f,
            animationSpec = infiniteRepeatable(tween(900), RepeatMode.Restart),
            label = "loop-dots-phase",
        )
        value
    }
    Row(modifier = modifier, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        repeat(3) { k ->
            val lit = !still && phase.toInt() == k
            Box(
                Modifier
                    .size(6.dp)
                    .alpha(if (lit) 1f else 0.4f)
                    .clip(CircleShape)
                    .background(PompColors.InkSecondary),
            )
        }
    }
}

/** No verdict this time: one calm line and the way on. */
@Composable
private fun LoopUncheckedPanel(onContinue: () -> Unit) {
    Surface(color = PompColors.CardSurface, modifier = Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite }) {
        Column(modifier = Modifier.navigationBarsPadding().padding(PompSpacing.Large)) {
            Text(
                text = stringResource(R.string.hsk_course_learning_loop_unchecked),
                fontSize = 15.sp,
                lineHeight = 21.sp,
                color = PompColors.Ink,
            )
            Spacer(Modifier.height(PompSpacing.Large))
            LessonActionButton(text = stringResource(R.string.hsk_course_next), onClick = onContinue)
        }
    }
}

/**
 * Drops an item that has not started yet when the lesson goes to the
 * background or the phone loses its network (design D4): the next one needs a
 * fresh authenticated request. An item already on screen is not touched.
 */
@Composable
internal fun LearningLoopLeaseGuard(onInterrupt: () -> Unit) {
    val interrupt by rememberUpdatedState(onInterrupt)
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val context = LocalContext.current.applicationContext
    DisposableEffect(lifecycle, context) {
        val observer = LifecycleEventObserver { _, event -> if (event == Lifecycle.Event.ON_STOP) interrupt() }
        lifecycle.addObserver(observer)
        val manager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onLost(network: Network) {
                // This is the default-network callback. A synchronous snapshot here can race
                // its loss event (or already describe a replacement), so trust the event itself.
                interrupt()
            }
        }
        val registered = manager != null && runCatching { manager.registerDefaultNetworkCallback(callback) }.isSuccess
        onDispose {
            lifecycle.removeObserver(observer)
            if (registered) runCatching { manager?.unregisterNetworkCallback(callback) }
        }
    }
}

private const val STAGE_ASPECT = 390f / 236f
private const val OPENING_TYPING_MILLIS = 650L
private const val REPLY_TYPING_MILLIS = 1_300L
