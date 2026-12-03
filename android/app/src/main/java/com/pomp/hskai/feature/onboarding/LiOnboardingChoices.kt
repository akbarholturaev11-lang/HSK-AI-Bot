package com.pomp.hskai.feature.onboarding

import android.animation.ValueAnimator
import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.keyframes
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskContentSkeleton
import com.pomp.hskai.core.design.components.HskSceneSurface
import com.pomp.hskai.feature.profile.ProfileUiState

/** Native presentation of the live PWA Li journey; no demo lesson or local grants. */
@Composable
fun LiOnboardingChoices(
    state: OnboardingUiState,
    profile: ProfileUiState,
    onGoal: (String) -> Unit,
    onMinutes: (Int) -> Unit,
    onFocus: (String) -> Unit,
    onStreak: (Int) -> Unit,
    onBack: () -> Unit,
    onNext: () -> Unit,
    onFinish: () -> Unit,
    onTrial: () -> Unit,
    onRetryTrial: () -> Unit,
    modifier: Modifier = Modifier,
    guestEntry: Boolean = false,
    onTrack: (String) -> Unit = {},
    onLevel: (String) -> Unit = {},
) {
    if (state.liScene == LiOnboardingScene.ProIntro) {
        LiTrialIntroduction(state, profile, onFinish, onTrial, onRetryTrial, modifier)
        return
    }
    BackHandler(enabled = guestEntry || state.step > 0) { if (!state.submitting) onBack() }
    val motion = Build.VERSION.SDK_INT < 26 || ValueAnimator.areAnimatorsEnabled()
    HskSceneSurface(modifier.fillMaxSize()) {
        BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding(), contentAlignment = Alignment.TopCenter) {
            val layout = liLayout(maxWidth.value.toInt(), maxHeight.value.toInt())
            val short = maxHeight <= 700.dp
            Column(Modifier.widthIn(max = 520.dp).fillMaxSize()) {
                OnboardingTopBar(
                    state.liScene.question, stringResource(R.string.li_copy_back), onBack,
                    state.submitting, motion, layout, totalSteps = 5, showStepCount = false,
                    showProgress = state.liScene.question > 0, nativeLi = true,
                )
                Box(Modifier.weight(1f).fillMaxWidth()) {
                    key(state.step) {
                        when (state.liScene) {
                            LiOnboardingScene.Hello, LiOnboardingScene.Intro, LiOnboardingScene.Ready,
                            LiOnboardingScene.Habit, LiOnboardingScene.Profile -> LiCenterScene(
                                text = stringResource(when (state.liScene) {
                                    LiOnboardingScene.Hello -> R.string.li_copy_hello
                                    LiOnboardingScene.Intro -> R.string.li_copy_intro
                                    LiOnboardingScene.Ready -> R.string.li_copy_ready
                                    LiOnboardingScene.Habit -> R.string.li_copy_habit
                                    else -> R.string.li_copy_profile
                                }),
                                pose = when (state.liScene) {
                                    LiOnboardingScene.Hello -> LiPandaPose.Wave
                                    LiOnboardingScene.Intro, LiOnboardingScene.Habit -> LiPandaPose.Point
                                    LiOnboardingScene.Ready -> LiPandaPose.Cheer
                                    else -> LiPandaPose.Hug
                                }, short = short,
                                halo = when (state.liScene) {
                                    LiOnboardingScene.Ready -> PompColors.JadeSoft
                                    LiOnboardingScene.Hello -> PompColors.CinnabarSoft
                                    else -> PompColors.GoldSoft
                                },
                            )
                            LiOnboardingScene.CourseLoading, LiOnboardingScene.LessonLoading -> {
                                val tracks = state.liScene == LiOnboardingScene.CourseLoading
                                Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
                                    LiGuide(stringResource(if (tracks) R.string.li_copy_loadcourse else R.string.li_copy_loadlesson),
                                        LiPandaPose.Read, layout)
                                    Column(Modifier.padding(horizontal = layout.horizontalPadding.dp)) {
                                        LiHelper(stringResource(if (tracks) R.string.li_copy_loadcoursetext else R.string.li_copy_loadlessontext))
                                        if (tracks) LiCourseBooks(state)
                                        HskContentSkeleton(rows = if (tracks) 2 else 3)
                                    }
                                }
                            }
                            LiOnboardingScene.Streak -> LiStreakChoices(state, onStreak, layout, short, motion)
                            else -> Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
                                LiGuide(stringResource(liQuestion(state)),
                                    if (liHasAnswer(state)) LiPandaPose.Write else if (state.liScene == LiOnboardingScene.Version) LiPandaPose.Point else LiPandaPose.Think,
                                    layout, reactionKey = liAnswerKey(state))
                                Column(Modifier.fillMaxWidth().padding(horizontal = layout.horizontalPadding.dp, vertical = PompSpacing.Small),
                                    verticalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
                                    when (state.liScene) {
                                        LiOnboardingScene.Version -> {
                                            LiCourseBooks(state)
                                            Row(Modifier.fillMaxWidth().background(PompColors.Divider, RoundedCornerShape(12.dp))
                                                .padding(PompSpacing.XSmall), horizontalArrangement = Arrangement.spacedBy(PompSpacing.XSmall)) {
                                                (listOf("hsk20") + if (state.hsk30Enabled) listOf("hsk30") else emptyList()).forEach { track ->
                                                    val selected = state.selectedTrack == track
                                                    Surface(color = if (selected) PompColors.PaperRaised else Color.Transparent,
                                                        shape = RoundedCornerShape(8.dp), modifier = Modifier.weight(1f)
                                                            .selectable(selected, enabled = !state.submitting, role = Role.RadioButton, onClick = { onTrack(track) })) {
                                                        Box(Modifier.heightIn(min = 48.dp).padding(PompSpacing.Small), contentAlignment = Alignment.Center) {
                                                            Text(if (track == "hsk30") "HSK 3.0" else "HSK 2.0",
                                                                style = MaterialTheme.typography.labelLarge,
                                                                color = if (selected) PompColors.CinnabarInk else PompColors.InkSecondary)
                                                        }
                                                    }
                                                }
                                            }
                                            LiHelper(stringResource(R.string.li_copy_versionhint), centered = true)
                                        }
                                        LiOnboardingScene.Level -> {
                                            LiHelper(stringResource(R.string.li_copy_levelhint))
                                            liLevels(state).forEachIndexed { index, level ->
                                                val title = level.title?.let { stringResource(it) } ?: "HSK ${level.key.last()}"
                                                ChoiceCard(selected = state.selectedLevel == level.key, enabled = !state.submitting,
                                                    motionEnabled = motion, layoutSpec = layout, title = title,
                                                    subtitle = stringResource(level.subtitle), nativeLi = true,
                                                    leading = { LevelBars(index + if (state.selectedTrack == "hsk30") 1 else 0) },
                                                    onClick = { onLevel(level.key) })
                                            }
                                        }
                                        LiOnboardingScene.Goal -> {
                                            LiHelper(stringResource(R.string.li_copy_goalhint) + " " + stringResource(R.string.li_copy_multihint))
                                            liGoals.forEach { goal ->
                                                ChoiceCard(selected = goal.key in state.selectedGoals, enabled = !state.submitting,
                                                    motionEnabled = motion, layoutSpec = layout, title = stringResource(goal.title),
                                                    subtitle = stringResource(goal.subtitle), nativeLi = true, multiple = true,
                                                    leading = { MiniAppOnboardingIcon(goalIconKind(goal.key),
                                                        if (goal.key in state.selectedGoals) PompColors.CinnabarInk else PompColors.InkSecondary) },
                                                    onClick = { onGoal(goal.key) })
                                            }
                                        }
                                        LiOnboardingScene.Time -> {
                                            LiHelper(stringResource(R.string.li_copy_timesub))
                                            listOf(5, 10, 15, 20, 30).forEach { value ->
                                                LiChoice("$value ${stringResource(R.string.li_copy_min)}", value == state.dailyMinutes,
                                                    state, layout, motion, OnboardingIconKind.Clock) { onMinutes(value) }
                                            }
                                        }
                                        LiOnboardingScene.Focus -> {
                                            LiHelper(stringResource(R.string.li_copy_focussub))
                                            liFocus.forEach { item ->
                                                LiChoice(stringResource(item.title), item.key == state.preferredFocus, state,
                                                    layout, motion, item.icon) { onFocus(item.key) }
                                            }
                                        }
                                        else -> Unit
                                    }
                                }
                            }
                        }
                    }
                }
                val loading = state.liScene in setOf(LiOnboardingScene.CourseLoading, LiOnboardingScene.LessonLoading)
                if (!loading || state.error) {
                    LiFooter(label = stringResource(when {
                        state.submitting -> R.string.hsk_course_onboarding_saving
                        state.error -> R.string.hsk_course_onboarding_retry
                        state.liScene == LiOnboardingScene.Streak -> R.string.li_copy_streakcta
                        else -> R.string.li_copy_cont
                    }), enabled = state.liCanContinue, onClick = onNext, layout = layout,
                        arrow = state.liScene.question > 0,
                        error = if (state.error) stringResource(R.string.hsk_course_android_onboarding_save_error) else null)
                }
            }
        }
    }
}

internal fun liLayout(width: Int, height: Int): OnboardingLayoutSpec = OnboardingLayoutSpec.resolve(width, height).copy(
    topHorizontalPadding = if (width <= 360) 12 else 20, topGap = 12,
    horizontalPadding = if (width <= 360) 16 else 24,
    guideHorizontalPadding = if (width <= 360) 16 else 24,
    guideTopPadding = 16, guideBottomPadding = 16, guideGap = if (width <= 360) 12 else 16,
    guidePandaWidth = if (width <= 360) 68 else 84, guidePandaHeight = if (width <= 360) 78 else 94,
    cardPadding = 12, cardGap = 12, footerHorizontalPadding = if (width <= 360) 16 else 24,
    footerTopPadding = 16, footerBottomPadding = 16,
)

internal enum class LiPandaPose(val resource: Int) {
    Think(R.drawable.li_panda_think), Wave(R.drawable.li_panda_wave), Point(R.drawable.li_panda_point),
    Read(R.drawable.li_panda_read), Write(R.drawable.li_panda_write), Cheer(R.drawable.li_panda_cheer), Hug(R.drawable.li_panda_hug),
}

@Composable
internal fun LiPanda(pose: LiPandaPose, modifier: Modifier = Modifier, reactionKey: String? = null) {
    val motion = Build.VERSION.SDK_INT < 26 || ValueAnimator.areAnimatorsEnabled()
    val nod = remember { Animatable(0f) }
    var previous by remember { mutableStateOf(reactionKey) }
    LaunchedEffect(reactionKey) {
        val changed = previous != reactionKey
        previous = reactionKey
        if (changed && motion && !reactionKey.isNullOrBlank()) nod.animateTo(0f, keyframes {
            durationMillis = 550; 0f at 0; -3f at 193; 1f at 358; 0f at 550
        })
    }
    Image(painterResource(pose.resource), null, contentScale = ContentScale.Fit,
        modifier = modifier.graphicsLayer { translationY = nod.value.dp.toPx() })
}

@Composable
internal fun LiCenterScene(text: String, pose: LiPandaPose, short: Boolean, halo: Color = PompColors.GoldSoft,
    question: Boolean = false) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(PompSpacing.XLarge),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
        Box(Modifier.widthIn(max = 340.dp)) { SpeechBubble(text, centeredTail = true, large = question) }
        Spacer(Modifier.height(PompSpacing.XLarge))
        Box(Modifier.size(if (short) 160.dp else 200.dp)
            .background(Brush.radialGradient(listOf(halo, Color.Transparent))), contentAlignment = Alignment.Center) {
            LiPanda(pose, Modifier.size(if (short) 120.dp else 150.dp, if (short) 132.dp else 164.dp))
        }
    }
}

@Composable
private fun LiGuide(text: String, pose: LiPandaPose, layout: OnboardingLayoutSpec, reactionKey: String? = null) {
    Row(Modifier.fillMaxWidth().padding(horizontal = layout.guideHorizontalPadding.dp, vertical = PompSpacing.Large),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(layout.guideGap.dp)) {
        LiPanda(pose, Modifier.size(layout.guidePandaWidth.dp, layout.guidePandaHeight.dp), reactionKey)
        Box(Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite }) {
            SpeechBubble(text, centeredTail = false, large = true, liGuide = true)
        }
    }
}

@Composable
private fun LiHelper(text: String, centered: Boolean = false) {
    Text(text, style = MaterialTheme.typography.bodyMedium, color = PompColors.InkSecondary,
        textAlign = if (centered) TextAlign.Center else TextAlign.Start,
        modifier = Modifier.fillMaxWidth().padding(bottom = PompSpacing.XSmall))
}

@Composable
private fun LiCourseBooks(state: OnboardingUiState) {
    val fresh = state.selectedTrack == "hsk30"
    Image(painterResource(if (fresh) R.drawable.hsk30_course_books else R.drawable.hsk20_course_books),
        stringResource(if (fresh) R.string.li_copy_hsk30note else R.string.li_copy_hsk20note),
        contentScale = ContentScale.Fit,
        // Same light-paper blend as the PWA's book image; retain readable
        // original artwork in the native dark theme instead of tinting it blue.
        colorFilter = if (PompColors.IsDark) null else ColorFilter.tint(PompColors.Paper, BlendMode.Multiply),
        modifier = Modifier.fillMaxWidth().heightIn(max = 260.dp).aspectRatio(4f / 3f))
}

@Composable
private fun LiChoice(label: String, selected: Boolean, state: OnboardingUiState, layout: OnboardingLayoutSpec,
    motion: Boolean, icon: OnboardingIconKind, onClick: () -> Unit) {
    ChoiceCard(selected, !state.submitting, motion, layout, label, "",
        leading = { MiniAppOnboardingIcon(icon, if (selected) PompColors.CinnabarInk else PompColors.InkSecondary) },
        onClick = onClick, minHeight = 68.dp, nativeLi = true)
}

@Composable
private fun LiStreakChoices(state: OnboardingUiState, onStreak: (Int) -> Unit,
    layout: OnboardingLayoutSpec, short: Boolean, motion: Boolean) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        Box(Modifier.fillMaxWidth().padding(horizontal = layout.horizontalPadding.dp, vertical = PompSpacing.Large), contentAlignment = Alignment.Center) {
            SpeechBubble(stringResource(liStreakSay(state.streakTargetDays)), centeredTail = true, large = false)
        }
        Row(Modifier.fillMaxWidth().padding(vertical = PompSpacing.Small), horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.Bottom) {
            Box(Modifier.size(if (short) 100.dp else 118.dp), contentAlignment = Alignment.Center) {
                Image(painterResource(R.drawable.li_streak_flame), null, Modifier.fillMaxSize())
                Text("${state.streakTargetDays.takeIf { it > 0 } ?: 7}", style = MaterialTheme.typography.titleMedium,
                    color = PompColors.CinnabarInk, modifier = Modifier.padding(top = 36.dp))
            }
            LiPanda(if (state.streakTargetDays > 0) LiPandaPose.Cheer else LiPandaPose.Point,
                Modifier.size(104.dp, 114.dp), reactionKey = state.streakTargetDays.toString())
        }
        Column(Modifier.padding(horizontal = layout.horizontalPadding.dp, vertical = PompSpacing.Small),
            verticalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
            listOf(7 to R.string.li_streaks_7_len, 14 to R.string.li_streaks_14_len,
                30 to R.string.li_streaks_30_len, 50 to R.string.li_streaks_50_len).forEach { (days, length) ->
                ChoiceCard(state.streakTargetDays == days, !state.submitting, motion, layout,
                    "$days ${stringResource(R.string.li_copy_days)}", "", leading = null,
                    onClick = { onStreak(days) }, minHeight = 58.dp, nativeLi = true,
                    aside = stringResource(length), showCheck = false)
            }
        }
    }
}

@Composable
internal fun LiFooter(label: String, enabled: Boolean, onClick: () -> Unit,
    layout: OnboardingLayoutSpec, arrow: Boolean = false, error: String? = null,
    supporting: (@Composable ColumnScope.() -> Unit)? = null) {
    Column(Modifier.fillMaxWidth().background(PompColors.Paper)
        .padding(horizontal = layout.footerHorizontalPadding.dp, vertical = PompSpacing.Large),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
        if (error != null) Text(error, style = MaterialTheme.typography.bodyMedium,
            color = PompColors.FlameInk, textAlign = TextAlign.Center, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        Surface(onClick = onClick, enabled = enabled, shape = RoundedCornerShape(12.dp),
            color = if (enabled) PompColors.Cinnabar else PompColors.Divider,
            contentColor = if (enabled) PompColors.OnCinnabar else PompColors.InkSecondary,
            modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) {
            Row(Modifier.padding(PompSpacing.Large), horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically) {
                Text(label, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center,
                    modifier = Modifier.weight(1f, fill = false))
                if (arrow) { Spacer(Modifier.width(PompSpacing.Small)); MiniAppOnboardingIcon(OnboardingIconKind.Arrow, PompColors.OnCinnabar) }
            }
        }
        supporting?.invoke(this)
    }
}

private data class LiGoal(val key: String, val title: Int, val subtitle: Int, val say: Int)
private val liGoals = listOf(
    LiGoal("hsk_exam", R.string.li_goals_hsk_exam_hd, R.string.li_goals_hsk_exam_s, R.string.li_goals_hsk_exam_say),
    LiGoal("daily_communication", R.string.li_goals_daily_communication_hd, R.string.li_goals_daily_communication_s, R.string.li_goals_daily_communication_say),
    LiGoal("travel", R.string.li_goals_travel_hd, R.string.li_goals_travel_s, R.string.li_goals_travel_say),
    LiGoal("work_china", R.string.li_goals_work_china_hd, R.string.li_goals_work_china_s, R.string.li_goals_work_china_say),
    LiGoal("study_china", R.string.li_goals_study_china_hd, R.string.li_goals_study_china_s, R.string.li_goals_study_china_say),
)
private data class LiFocus(val key: String, val title: Int, val say: Int, val icon: OnboardingIconKind)
private val liFocus = listOf(
    LiFocus("speaking", R.string.li_focus_speaking_hd, R.string.li_focus_speaking_say, OnboardingIconKind.Speaking),
    LiFocus("listening", R.string.li_focus_listening_hd, R.string.li_focus_listening_say, OnboardingIconKind.Listening),
    LiFocus("vocabulary", R.string.li_focus_vocabulary_hd, R.string.li_focus_vocabulary_say, OnboardingIconKind.Vocabulary),
    LiFocus("grammar", R.string.li_focus_grammar_hd, R.string.li_focus_grammar_say, OnboardingIconKind.Grammar),
    LiFocus("none", R.string.li_focus_none_hd, R.string.li_focus_none_say, OnboardingIconKind.None),
)
private data class LiLevel(val key: String, val title: Int?, val subtitle: Int, val say: Int)
private fun liLevels(state: OnboardingUiState) = if (state.selectedTrack == "hsk30") listOf(
    LiLevel("nhsk1", null, R.string.li_lv30_nhsk1_s, R.string.li_lv30_nhsk1_say),
    LiLevel("nhsk2", null, R.string.li_lv30_nhsk2_s, R.string.li_lv30_nhsk2_say),
    LiLevel("nhsk3", null, R.string.li_lv30_nhsk3_s, R.string.li_lv30_nhsk3_say),
).filter { it.key in state.hsk30LiveLevels } else listOf(
    LiLevel("beginner", R.string.li_lv20_beginner_hd, R.string.li_lv20_beginner_s, R.string.li_lv20_beginner_say),
    LiLevel("hsk1", null, R.string.li_lv20_hsk1_s, R.string.li_lv20_hsk1_say),
    LiLevel("hsk2", null, R.string.li_lv20_hsk2_s, R.string.li_lv20_hsk2_say),
    LiLevel("hsk3", null, R.string.li_lv20_hsk3_s, R.string.li_lv20_hsk3_say),
    LiLevel("hsk4", null, R.string.li_lv20_hsk4_s, R.string.li_lv20_hsk4_say),
)
private fun liQuestion(state: OnboardingUiState): Int = when (state.liScene) {
    LiOnboardingScene.Version -> R.string.li_copy_askversion
    LiOnboardingScene.Level -> liLevels(state).find { it.key == state.selectedLevel }?.say ?: R.string.li_copy_ask
    LiOnboardingScene.Goal -> liGoals.find { it.key == state.selectedGoals.lastOrNull() }?.say ?: R.string.li_copy_askgoal
    LiOnboardingScene.Time -> when (state.dailyMinutes) {
        5 -> R.string.li_times_5_say; 10 -> R.string.li_times_10_say; 15 -> R.string.li_times_15_say
        20 -> R.string.li_times_20_say; 30 -> R.string.li_times_30_say; else -> R.string.li_copy_timeq
    }
    else -> liFocus.find { it.key == state.preferredFocus }?.say ?: R.string.li_copy_focusq
}
private fun liStreakSay(value: Int): Int = when (value) {
    7 -> R.string.li_streaks_7_say; 14 -> R.string.li_streaks_14_say
    30 -> R.string.li_streaks_30_say; 50 -> R.string.li_streaks_50_say; else -> R.string.li_copy_streakq
}
private fun liAnswerKey(state: OnboardingUiState): String = when (state.liScene) {
    LiOnboardingScene.Level -> state.selectedLevel; LiOnboardingScene.Goal -> state.selectedGoals.joinToString()
    LiOnboardingScene.Time -> state.dailyMinutes.takeIf { it > 0 }?.toString().orEmpty()
    LiOnboardingScene.Focus -> state.preferredFocus; else -> ""
}
private fun liHasAnswer(state: OnboardingUiState) = liAnswerKey(state).isNotBlank()
