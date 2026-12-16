package com.pomp.hskai.feature.practice

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskCelebrationStage
import com.pomp.hskai.core.design.components.HskCharacter
import com.pomp.hskai.core.design.components.HskCharacterStage
import com.pomp.hskai.core.design.components.HskCinematicEntrance
import com.pomp.hskai.core.design.components.HskCue
import com.pomp.hskai.core.design.components.HskEntrance
import com.pomp.hskai.core.design.components.HskFadeIn
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.core.design.components.HskStreakCelebration
import com.pomp.hskai.core.design.components.hskPlayCue
import com.pomp.hskai.feature.moments.StreakMomentScreen
import com.pomp.hskai.feature.moments.StreakMoments
import kotlinx.coroutines.delay

/**
 * The flame screen after a practice round, on the same stage a lesson uses.
 *
 * Practice completions carry the very same gamification snapshot as a lesson,
 * so the streak is celebrated the same way. What they do not carry is a
 * leaderboard move — `rank_before` / `rank_after` exist only on lesson
 * completion — so there is no rank scene here rather than one guessed from XP.
 */
@Composable
internal fun PracticeStreakStep(
    outcome: PracticeCompletionOutcome,
    onDone: () -> Unit,
) {
    // ALR-16/16b: the same full-screen moment a lesson draws, in place of
    // the flame screen: the server's ignition, or the daily layout.
    val moment = remember(outcome) {
        StreakMoments.afterCompletion(outcome.gamification, duplicate = outcome.isDuplicate)
    }
    if (moment != null) {
        StreakMomentScreen(moment = moment, onDone = onDone)
        return
    }
    // The same close-up a lesson's streak opens with: the caped panda flies
    // up through the sky and lands, then the flame screen comes in.
    var revealed by remember(outcome) { mutableStateOf(false) }
    val context = LocalContext.current
    LaunchedEffect(outcome, revealed) {
        if (!revealed) return@LaunchedEffect
        delay(350)
        hskPlayCue(context, HskCue.STREAK)
    }
    HskCelebrationStage(raysVisible = revealed) {
        AnimatedContent(
            targetState = revealed,
            transitionSpec = { fadeIn(tween(300)) togetherWith fadeOut(tween(300)) },
            modifier = Modifier.fillMaxSize(),
            label = "practice-streak-scene",
        ) { shown ->
            if (!shown) {
                HskCinematicEntrance(
                    entrance = HskEntrance.FLY,
                    character = HskCharacter.Panda,
                    cape = true,
                    onReveal = { revealed = true },
                )
            } else {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .systemBarsPadding()
                        .padding(horizontal = 24.dp),
                ) {
                    BoxWithConstraints(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxWidth(),
                    ) {
                        val minHeight = maxHeight
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .verticalScroll(rememberScrollState()),
                        ) {
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .heightIn(min = minHeight)
                                    .padding(vertical = 12.dp),
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.Center,
                            ) {
                                HskStreakCelebration(outcome.gamification)
                            }
                        }
                    }
                    HskFadeIn(durationMillis = 400) {
                        HskPrimaryButton(
                            text = stringResource(R.string.hsk_common_action_continue),
                            onClick = onDone,
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    Spacer(Modifier.height(20.dp))
                }
            }
        }
    }
}

/**
 * Shared visual header for every Practice completion surface.
 *
 * It deliberately does not replace activity-specific result details. Exam
 * sections, wrong answers, placement recommendations and remaining mistakes
 * stay below this hero; only the celebratory layer is normalized here.
 */
@Composable
internal fun PracticeCompletionHero(
    outcome: PracticeCompletionOutcome,
    modifier: Modifier = Modifier,
) {
    // The vibration and the confetti come from the closing clip
    // (`PracticeCompletionClip`) that every result opens with.
    Box(modifier = modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 8.dp, vertical = 8.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            CompletionCharacter(
                reaction = outcome.reaction,
                pulseKey = outcome.score * 101 + outcome.total,
            )
            Spacer(Modifier.height(10.dp))
            Text(
                text = completionTitle(outcome),
                style = MaterialTheme.typography.headlineMedium,
                color = when {
                    outcome.passed == false -> PompColors.Ink
                    outcome.reaction == PracticeCompletionReaction.CELEBRATE ||
                        outcome.reaction == PracticeCompletionReaction.CHEER -> PompColors.Jade
                    else -> PompColors.Ink
                },
                fontWeight = FontWeight.Bold,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(6.dp))
            Text(
                text = "${outcome.score} / ${outcome.total} · ${outcome.percent}%",
                style = MaterialTheme.typography.titleMedium,
                color = PompColors.InkSecondary,
                textAlign = TextAlign.Center,
            )

            if (outcome.awardedXp > 0 || outcome.hasStreakEvent) {
                Spacer(Modifier.height(12.dp))
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    if (outcome.awardedXp > 0) {
                        CompletionPill("+${outcome.awardedXp} XP")
                    }
                    if (outcome.hasStreakEvent) {
                        CompletionPill("🔥 ${outcome.gamification.streak}")
                    }
                }
            }
        }
    }
}

@Composable
private fun completionTitle(outcome: PracticeCompletionOutcome): String = when {
    outcome.kind == PracticeCompletionKind.HSK_EXAM && outcome.passed == true ->
        stringResource(R.string.hsk_course_test_exam_passed)
    outcome.kind == PracticeCompletionKind.HSK_EXAM && outcome.passed == false ->
        stringResource(R.string.exam_result_failed)
    else -> stringResource(R.string.practice_result_title)
}

/**
 * The face that closes a session.
 *
 * This used to be one of four flat `widget_panda_*` drawables — the widget's
 * artwork, borrowed. The lesson now ends on the live cast, and a session that
 * ended with a drawn panda while the lesson ended with a moving one read as
 * two different apps. Same renderer, same timings, one character system.
 */
@Composable
private fun CompletionCharacter(reaction: PracticeCompletionReaction, pulseKey: Int) {
    HskCharacterStage(
        character = completionCharacterFor(reaction),
        mood = completionMoodFor(reaction),
        reaction = completionReactionFor(reaction),
        reactionKey = reaction to pulseKey,
        modifier = Modifier.size(176.dp),
    )
}

@Composable
private fun CompletionPill(text: String) {
    Surface(
        shape = RoundedCornerShape(999.dp),
        color = PompColors.Gold.copy(alpha = 0.18f),
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.titleSmall,
            color = PompColors.Ink,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 7.dp),
        )
    }
}
