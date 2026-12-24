package com.pomp.hskai.feature.lesson

import androidx.annotation.StringRes
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import android.animation.ValueAnimator
import android.os.Build
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import com.pomp.hskai.R
import com.pomp.hskai.data.api.LessonAskDto
import com.pomp.hskai.feature.moments.LocalStreakMoments
import com.pomp.hskai.feature.moments.MomentLedger
import com.pomp.hskai.feature.moments.HybridLooks
import com.pomp.hskai.feature.moments.StoryHero
import com.pomp.hskai.feature.moments.StoryLook
import com.pomp.hskai.feature.moments.StoryPal
import com.pomp.hskai.feature.moments.StreakMomentScreen
import com.pomp.hskai.feature.moments.StreakMoments
import com.pomp.hskai.feature.optin.LessonEndAsk
import com.pomp.hskai.feature.optin.LessonClosing
import com.pomp.hskai.feature.optin.LessonEndOffer
import com.pomp.hskai.feature.optin.LocalReminderOptin
import com.pomp.hskai.feature.optin.NewScene
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskCelebrationStage
import com.pomp.hskai.core.design.components.HskCinematicEntrance
import com.pomp.hskai.core.design.components.HskCue
import com.pomp.hskai.core.design.components.HskEntrance
import com.pomp.hskai.core.design.components.HskFadeIn
import com.pomp.hskai.core.design.components.HskReveal
import com.pomp.hskai.core.design.components.HskStreakCelebration
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.components.hskPlayCue
import com.pomp.hskai.widget.WidgetPin
import com.pomp.hskai.feature.moments.ResultFigure
import com.pomp.hskai.feature.moments.ResultPage
import com.pomp.hskai.feature.moments.ResultRules
import com.pomp.hskai.feature.moments.ResultTone
import com.pomp.hskai.feature.moments.accuracyFigure
import com.pomp.hskai.feature.moments.rememberResultScene
import com.pomp.hskai.feature.moments.timeFigure
import com.pomp.hskai.feature.moments.xpFigure
import kotlinx.coroutines.delay

data class LessonRankUp(
    val before: Int,
    val after: Int,
)

/**
 * Native counterpart of the Mini App's lesson-complete celebration queue.
 * Rank is never inferred from XP: it is shown only when the server-provided
 * before/after weekly leaderboard positions prove a real improvement.
 *
 * Every scene opens the Mini App's way: a close-up of the character first —
 * it lands after a lesson, flies up through the sky for the streak, bursts
 * out of the distance for a rank-up — and only then the scene itself, line
 * by line, with its tones and the vibration that follows them.
 */
@Composable
internal fun LessonCompletionCelebration(
    outcome: LessonOutcome.Completed,
    isCheckpoint: Boolean = false,
    /** Named rows for the board; null while it loads, or when it never came. */
    rankBoard: LessonRankBoard? = null,
    rankUp: LessonRankUp? = null,
    showTodayPlanHint: Boolean = false,
    /** How far the learner is in this HSK lesson; null draws no line. */
    way: LessonWay? = null,
    onExit: () -> Unit,
) {
    val gamification = outcome.gamification
    val verifiedRankUp = rankUp ?: outcome.let {
        if (
            !it.duplicate &&
            !it.gamification.duplicate &&
            it.rankBefore > 0 &&
            it.rankAfter > 0 &&
            it.rankAfter < it.rankBefore
        ) {
            LessonRankUp(before = it.rankBefore, after = it.rankAfter)
        } else {
            null
        }
    }
    // ALR-16/16b: the streak scene is drawn as a full-screen moment — the
    // ignition the server decided, or the same layout on every later day.
    val streakMoment = remember(outcome) {
        StreakMoments.afterCompletion(gamification, duplicate = outcome.duplicate)
    }
    // The result comes first; show the streak scene only when the server
    // confirms this completion extended today's run.
    val scenes = remember(outcome, verifiedRankUp) {
        buildList {
            add(CelebrationScene.COMPLETE)
            // One idea per screen (owner, 2026-12-07): what was learned (the
            // mission, or the topic and its review) is a second step of its own.
            if (outcome.hasLearningDetail) add(CelebrationScene.DETAIL)
            if (
                !outcome.duplicate &&
                !gamification.duplicate &&
                gamification.streakUpdated &&
                gamification.streak > 0 ||
                streakMoment != null
            ) {
                add(CelebrationScene.STREAK)
            }
            // Rank data and the animation already exist. The scene must be
            // queued after the result (and optional streak) to be visible.
            if (verifiedRankUp != null) {
                add(CelebrationScene.RANK_UP)
            }
        }
    }
    var sceneIndex by remember(outcome) { mutableStateOf(0) }
    val scene = scenes[sceneIndex.coerceIn(0, scenes.lastIndex)]
    // The scene whose entrance is over. Until then only the character is on
    // stage — no rays, no text, no button (`.levelup.cine`).
    var revealedIndex by remember(outcome) { mutableStateOf(-1) }
    val revealed = revealedIndex == sceneIndex
    var rain by remember(outcome) { mutableStateOf(0) }
    val context = LocalContext.current
    val optin = LocalReminderOptin.current
    var reminderAsk by remember(outcome) { mutableStateOf<LessonAskDto?>(null) }
    var closing by remember(outcome) { mutableStateOf<LessonClosing?>(null) }
    val moments = LocalStreakMoments.current

    val shell = LocalCardShell.current

    // What each scene sounds like once it opens (`luRain()`, `beep()`, `haptic()`).
    LaunchedEffect(sceneIndex, revealed) {
        if (!revealed) return@LaunchedEffect
        when (scene) {
            CelebrationScene.COMPLETE -> {
                rain++
                // The card shell's own ending plays its sound with its figures.
                if (!shell) hskPlayCue(context, HskCue.LESSON_DONE)
            }
            CelebrationScene.STREAK -> {
                delay(350)
                hskPlayCue(context, HskCue.STREAK)
            }
            CelebrationScene.RANK_UP -> {
                delay(RANK_SLIDE_DELAY_MS)
                rain++
                hskPlayCue(context, HskCue.RANK_UP)
            }
            CelebrationScene.DETAIL -> Unit
        }
    }

    // The last word of a lesson: one widget screen. An offer is for a home screen
    // without our widget; a scene the lesson opened is shown with one too.
    val leave: () -> Unit = {
        val looks = gamification.widgetLooks?.takeIf {
            optin != null && outcome.optin != null && !outcome.duplicate && it.momentKey !in MomentLedger.keys()
        }
        val last = LessonClosing.of(optin?.offer(outcome.optin)?.takeIf { WidgetPin.fits(context) }, looks)
        if (last == null) onExit() else {
            // Whichever of them it is, the course home does not follow with the same scene.
            looks?.momentKey?.let(MomentLedger::mark)
            closing = last
        }
    }
    val advance: () -> Unit = {
        if (sceneIndex < scenes.lastIndex) {
            sceneIndex++
            // The detail step has no entrance of its own: it
            // simply replaces the result on the same stage.
            if (scenes[sceneIndex] == CelebrationScene.DETAIL) revealedIndex = sceneIndex
        } else {
            // One reminder ask at most, after everything the lesson earned.
            val due = optin?.ask(outcome.optin)
            if (due != null) reminderAsk = due else leave()
        }
    }

    when (val last = closing) {
        is LessonClosing.Offer -> {
            if (optin != null) LessonEndOffer(optin, last.due, onDone = onExit)
            return
        }
        is LessonClosing.NewScene -> {
            NewScene(
                looks = last.looks,
                days = gamification.streak,
                offer = last.offer,
                optin = optin,
                report = { action -> last.looks.momentKey?.let { moments?.fire(it, action) } },
                onDone = onExit,
            )
            return
        }
        null -> Unit
    }
    reminderAsk?.let { due ->
        if (optin != null) LessonEndAsk(optin, due, onDone = leave)
        return
    }

    // On the streak's day the moment replaces the flame screen rather than
    // following it (one moment at a time, ALR-15 rule 3).
    if (scene == CelebrationScene.STREAK && streakMoment != null) {
        StreakMomentScreen(
            moment = streakMoment,
            onDone = advance,
            onLater = {
                moments?.rest()
                advance()
            },
        )
        return
    }

    // ALR-29 (owner 2026-12-15): the result is hybrid, with no hanzi emblem,
    // no dragon and no cinematic entrance. The canonical Panda jumps onto its
    // pedestal under the rays, in the result's own colour and pose.
    if (scene == CelebrationScene.COMPLETE) {
        LaunchedEffect(sceneIndex) { revealedIndex = sceneIndex }
        if (shell) {
            ShellResult(outcome = outcome, way = way, isLast = sceneIndex >= scenes.lastIndex, onNext = advance)
            return
        }
        HybridResult(
            outcome = outcome,
            isCheckpoint = isCheckpoint,
            isLast = sceneIndex >= scenes.lastIndex,
            onNext = advance,
        )
        return
    }

    // The steps after it keep its light layout (owner, 2026-12-25); they had stayed on the old dark stage.
    if (scene == CelebrationScene.DETAIL || scene == CelebrationScene.RANK_UP) {
        LaunchedEffect(sceneIndex) { revealedIndex = sceneIndex }
        val primary = stringResource(nextActionLabel(outcome, sceneIndex >= scenes.lastIndex))
        if (scene == CelebrationScene.DETAIL) LearnedStep(outcome, showTodayPlanHint, primary, advance)
        else if (verifiedRankUp != null) RankUpStep(verifiedRankUp, rankBoard, RANK_SLIDE_DELAY_MS, primary, advance)
        return
    }

    HskCelebrationStage(
        raysVisible = revealed,
        rainKey = rain.takeIf { it > 0 },
    ) {
        AnimatedContent(
            targetState = sceneIndex to revealed,
            transitionSpec = { fadeIn(tween(300)) togetherWith fadeOut(tween(300)) },
            modifier = Modifier.fillMaxSize(),
            label = "lesson-celebration-scene",
        ) { (index, shown) ->
            val active = scenes[index.coerceIn(0, scenes.lastIndex)]
            if (!shown) {
                HskCinematicEntrance(
                    entrance = active.entrance,
                    character = LessonCharacter.Panda,
                    cape = active == CelebrationScene.STREAK,
                    onReveal = { if (sceneIndex == index) revealedIndex = index },
                )
            } else {
                StreakScene(outcome = outcome, isLast = index >= scenes.lastIndex, onNext = advance)
            }
        }
    }
}

private enum class CelebrationScene(val entrance: HskEntrance) {
    COMPLETE(HskEntrance.LAND),
    DETAIL(HskEntrance.LAND),
    STREAK(HskEntrance.FLY),
    RANK_UP(HskEntrance.ZOOM),
}

/** `showRankUp()`: the rows swap and the confetti falls 420 ms after the scene opens. */
private const val RANK_SLIDE_DELAY_MS = 420L

/** The flame after its entrance, for a server that sends no streak moment. */
@Composable
private fun StreakScene(outcome: LessonOutcome.Completed, isLast: Boolean, onNext: () -> Unit) {
    // The scene and the button share the column rather than being stacked in a
    // Box: on a short phone the week row and the button would overlap.
    Column(modifier = Modifier.fillMaxSize().systemBarsPadding().padding(horizontal = 24.dp)) {
        BoxWithConstraints(modifier = Modifier.weight(1f).fillMaxWidth()) {
            // Centred while the scene fits and scrollable once it does not.
            val sceneMinHeight = maxHeight
            Column(modifier = Modifier.fillMaxWidth().verticalScroll(rememberScrollState())) {
                Column(
                    modifier = Modifier.fillMaxWidth().heightIn(min = sceneMinHeight).padding(vertical = 12.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.Center,
                ) { HskStreakCelebration(outcome.gamification) }
            }
        }
        HskFadeIn(durationMillis = 400) {
            PrimaryAction(text = stringResource(nextActionLabel(outcome, isLast)), onClick = onNext)
        }
        Spacer(Modifier.height(20.dp))
    }
}

/** The result's button: continue to the next step, or leave with the right words. */
@StringRes
private fun nextActionLabel(outcome: LessonOutcome.Completed, isLast: Boolean): Int = when {
    !isLast -> R.string.hsk_common_action_continue
    outcome.learningResult != null -> R.string.hsk_course_learning_result_continue
    else -> R.string.lesson_back_to_course
}

/** A mission (Learning Loop) or a topic with its review: the result's second step. */
private val LessonOutcome.Completed.hasLearningDetail: Boolean
    get() = learningResult != null || learningLoop?.mission != null

/**
 * The result in the shared card shell: a Panda scene that fits this lesson and
 * three real numbers. The chain after it (detail, streak, rank) is unchanged.
 */
@Composable
private fun ShellResult(outcome: LessonOutcome.Completed, way: LessonWay?, isLast: Boolean, onNext: () -> Unit) {
    val xp = if (outcome.duplicate) 0 else outcome.gamification.awardedXp.coerceAtLeast(0)
    val accuracy = ResultRules.accuracy(outcome.correct, outcome.graded)
    val newWords = outcome.learningLoop?.newWords
    val record = if (outcome.duplicate) 0 else outcome.gamification.run?.record ?: 0
    val cue = "lesson-${outcome.seed()}"
    val scene = rememberResultScene(cue, ResultRules.group(outcome.correct, outcome.graded, outcome.elapsedSeconds, record))
    val words = newWords?.let { ResultFigure(ResultTone.BLUE, null, "+$it", stringResource(R.string.hsk_course_learning_loop_tile_words)) }
    ResultPage(
        scene = scene,
        cue = cue,
        title = stringResource(scene.title, record),
        figures = listOfNotNull(
            if (xp > 0) xpFigure(xp, doubled = outcome.doubled) else null,
            if (accuracy >= 0) accuracyFigure(accuracy) else null,
            words ?: if (outcome.elapsedSeconds > 0) timeFigure(outcome.elapsedSeconds) else null,
        ),
        primary = stringResource(if (xp > 0) R.string.result_claim else nextActionLabel(outcome, isLast)),
        onPrimary = onNext,
        modifier = Modifier.background(Color.White).navigationBarsPadding(),
        // On a short phone the picture gives the line its room.
        long = way != null && LocalConfiguration.current.screenHeightDp < 640,
    ) {
        if (way != null) LessonWayLine(way, Modifier.padding(bottom = 12.dp))
        DailyGoalBeat.figures(outcome.gamification, outcome.duplicate)?.let { figures ->
            Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) { HskReveal(delayMillis = 1610) { GoalBeatRow(figures) } }
        }
        if (outcome.doublesTomorrow) {
            Box(Modifier.fillMaxWidth().padding(top = 12.dp), contentAlignment = Alignment.Center) { HskReveal(delayMillis = 1750) { TomorrowRow() } }
        }
    }
}

/** ALR-39: the first lesson after a day with a lesson gave twice its XP. */
private val LessonOutcome.Completed.doubled: Boolean get() = !duplicate && (gamification.doubleXp?.xp ?: 0) > 0

/** ALR-39: the day's first lesson, so the first one of tomorrow doubles. */
private val LessonOutcome.Completed.doublesTomorrow: Boolean get() = !duplicate && gamification.doubleXp?.tomorrow == true

@Composable
private fun TomorrowRow() {
    Text(
        text = stringResource(R.string.hsk_course_quests_double_tomorrow),
        style = MaterialTheme.typography.bodyMedium,
        color = Color(0xFF3A2C08),
        fontWeight = FontWeight.Bold,
        textAlign = TextAlign.Center,
        modifier = Modifier.background(Color(0xFFF4C95D), RoundedCornerShape(14.dp)).padding(horizontal = 16.dp, vertical = 9.dp).testTag("double-xp-tomorrow"),
    )
}

/** ALR-21: today's goal reached by this lesson (the Mini App's goal beat). */
@Composable
private fun GoalBeatRow(figures: String) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        modifier = Modifier
            .background(StoryLook.GOLD.soft, RoundedCornerShape(16.dp))
            .padding(horizontal = 16.dp, vertical = 10.dp)
            .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }
            .testTag("daily-goal-beat"),
    ) {
        Text(
            text = stringResource(R.string.moments_goal_beat),
            style = MaterialTheme.typography.bodyMedium,
            color = HybridLooks.Ink,
            fontWeight = FontWeight.Bold,
        )
        Text(
            text = figures,
            style = MaterialTheme.typography.bodySmall,
            color = StoryLook.GOLD.ink,
            fontWeight = FontWeight.Bold,
        )
    }
}

/**
 * ALR-29: the result on white under the hybrid hero. The title, the
 * motivation line, the tiles in the result's own soft colour, today's goal
 * beat and the league line; the button stays at the bottom.
 */
@Composable
private fun HybridResult(
    outcome: LessonOutcome.Completed,
    isCheckpoint: Boolean,
    isLast: Boolean,
    onNext: () -> Unit,
) {
    val graded = outcome.graded
    val accuracy = if (graded > 0) outcome.correct * 100 / graded else -1
    val look = HybridLooks.lesson(accuracy, isCheckpoint)
    val motionOff = remember { Build.VERSION.SDK_INT >= 26 && !ValueAnimator.areAnimatorsEnabled() }
    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color.White)
            .navigationBarsPadding(),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        StoryHero(
            pal = look.pal,
            scene = look.scene,
            cue = "lesson-${outcome.seed()}",
            motionOff = motionOff,
            toWhite = true,
            pandaBottom = 28.dp,
            modifier = Modifier
                .fillMaxWidth()
                .fillMaxHeight(0.44f),
        )
        Column(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            CompletionScene(outcome, look.pal)
        }
        Box(Modifier.padding(horizontal = 24.dp)) {
            PrimaryAction(
                text = stringResource(nextActionLabel(outcome, isLast)),
                onClick = onNext,
            )
        }
        Spacer(Modifier.height(20.dp))
    }
}

@Composable
private fun CompletionScene(
    outcome: LessonOutcome.Completed,
    pal: StoryPal,
) {
    val gamification = outcome.gamification
    val graded = outcome.graded
    val accuracy = if (graded > 0) outcome.correct * 100 / graded else -1
    val learningResult = outcome.learningResult
    val newWords = outcome.learningLoop?.newWords
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        HskReveal(delayMillis = 90) {
            Text(
                text = if (learningResult != null) stringResource(R.string.lesson_done_title)
                    else completionTitle(accuracy, outcome.seed()),
                style = MaterialTheme.typography.headlineMedium,
                color = HybridLooks.Ink,
                textAlign = TextAlign.Center,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(top = PompSpacing.Large),
            )
        }
        // With a second step the motivation line gives way to it.
        if (!outcome.hasLearningDetail) completionSubtitle(accuracy)?.let { subtitle ->
            HskReveal(delayMillis = 170) {
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodyMedium,
                    color = HybridLooks.InkSoft,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 8.dp),
                )
            }
        }
        HskReveal(delayMillis = 250) {
            val metrics = buildList {
                add(Triple(if (outcome.doubled) "2× XP" else stringResource(R.string.hsk_course_level_stats_xp), if (outcome.duplicate) "0" else "${gamification.awardedXp}", PompColors.Gold))
                if (accuracy >= 0) add(Triple(stringResource(R.string.hsk_course_level_stats_acc), "$accuracy%", PompColors.Jade))
                // Learning Loop: the words newly met in this part take the
                // time tile's place, only when the server could compare.
                if (newWords != null) {
                    add(Triple(stringResource(R.string.hsk_course_learning_loop_tile_words), "+$newWords", PompColors.Blue))
                } else {
                    add(Triple(stringResource(R.string.hsk_course_level_stats_time), formatElapsed(outcome.elapsedSeconds), PompColors.Blue))
                }
            }
            val metricsModifier = Modifier.fillMaxWidth().padding(top = PompSpacing.Large)
            if (LocalDensity.current.fontScale >= 1.5f) {
                Column(metricsModifier, verticalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
                    metrics.forEach { (label, value, accent) ->
                        HybridTile(label, value, pal, Modifier.fillMaxWidth())
                    }
                }
            } else {
                Row(metricsModifier, horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
                    metrics.forEach { (label, value, accent) ->
                        HybridTile(label, value, pal, Modifier.weight(1f))
                    }
                }
            }
        }
        // ALR-21: today's goal reached by this lesson (the Mini App's goal beat).
        DailyGoalBeat.figures(gamification, outcome.duplicate)?.let { figures ->
            HskReveal(delayMillis = 300) {
                Box(Modifier.padding(top = 12.dp)) { GoalBeatRow(figures) }
            }
        }
        if (outcome.doublesTomorrow) {
            HskReveal(delayMillis = 310) { Box(Modifier.padding(top = 12.dp)) { TomorrowRow() } }
        }
        if (gamification.league.isNotBlank()) {
            HskReveal(delayMillis = 320) {
                Text(
                    text = "${gamification.league} · ${gamification.weeklyXp} XP",
                    style = MaterialTheme.typography.bodyMedium,
                    color = HybridLooks.InkSoft,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 12.dp),
                )
            }
        }
    }
}

/** Stable per completion, so the headline does not reshuffle on recomposition. */
private fun LessonOutcome.Completed.seed(): Int =
    correct * 31 + graded * 7 + gamification.awardedXp

@Composable
private fun completionTitle(accuracy: Int, seed: Int): String {
    val variants = when {
        accuracy < 0 -> return stringResource(R.string.lesson_done_title)
        accuracy >= 100 -> listOf(
            R.string.lesson_done_perfect_1,
            R.string.lesson_done_perfect_2,
            R.string.lesson_done_perfect_3,
        )
        accuracy >= 80 -> listOf(
            R.string.lesson_done_high_1,
            R.string.lesson_done_high_2,
            R.string.lesson_done_high_3,
        )
        accuracy >= 50 -> listOf(
            R.string.lesson_done_mid_1,
            R.string.lesson_done_mid_2,
            R.string.lesson_done_mid_3,
        )
        else -> listOf(
            R.string.lesson_done_low_1,
            R.string.lesson_done_low_2,
            R.string.lesson_done_low_3,
        )
    }
    return stringResource(variants[seed.mod(variants.size)])
}

@Composable
private fun completionSubtitle(accuracy: Int): String? = when {
    accuracy < 0 -> null
    accuracy >= 100 -> stringResource(R.string.lesson_done_perfect_sub)
    accuracy >= 80 -> stringResource(R.string.lesson_done_high_sub)
    accuracy >= 50 -> stringResource(R.string.lesson_done_mid_sub)
    else -> stringResource(R.string.lesson_done_low_sub)
}

private fun formatElapsed(seconds: Int): String {
    val safe = seconds.coerceAtLeast(0)
    return "${safe / 60}:${(safe % 60).toString().padStart(2, '0')}"
}

/** One result tile in the hybrid layout: the result's soft colour, its ink, no border. */
@Composable
private fun HybridTile(label: String, value: String, pal: StoryPal, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .background(pal.soft, RoundedCornerShape(14.dp))
            .padding(horizontal = PompSpacing.Small, vertical = 11.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            text = value,
            style = MaterialTheme.typography.titleMedium,
            color = pal.ink,
            fontWeight = FontWeight.ExtraBold,
        )
        Text(
            text = label.uppercase(),
            style = MaterialTheme.typography.labelSmall,
            color = pal.ink.copy(alpha = 0.72f),
            fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center,
        )
    }
}
