package com.pomp.hskai.feature.onboarding

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import com.pomp.hskai.core.design.PompTextStyles
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.ProColors
import com.pomp.hskai.core.design.components.HskCharacter
import com.pomp.hskai.core.design.components.HskCharacterMood
import com.pomp.hskai.core.design.components.HskCharacterStage
import com.pomp.hskai.core.design.components.HskContentSkeleton
import com.pomp.hskai.core.design.components.HskSceneSurface
import com.pomp.hskai.feature.profile.ProfileUiState

/** PWA trialIntro → 1/2/3 → verified trialDone → end. Pages never grant access. */
@Composable
internal fun LiTrialIntroduction(
    state: OnboardingUiState,
    profile: ProfileUiState,
    onFinish: () -> Unit,
    onTrial: () -> Unit,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var page by rememberSaveable { mutableIntStateOf(0) }
    var requested by rememberSaveable { mutableStateOf(false) }
    val confirmed = profile.trial?.active == true && !profile.trial.endsAt.isNullOrBlank()
    val eligible = profile.trial?.eligible == true && !confirmed
    val loading = profile.trialLoading || profile.trialStarting
    val unknown = profile.trialStatusError != null || profile.trial == null ||
        (profile.trial.active && !confirmed)
    val end = page == 5 || (!loading && !unknown && !eligible && !(requested && confirmed))
    LaunchedEffect(confirmed, loading) {
        if (confirmed && requested && !loading && page < 4) page = 4
    }
    BackHandler {
        if (!profile.trialStarting) { if (page in 1..3) page-- else onFinish() }
    }
    HskSceneSurface(modifier.fillMaxSize(), showScene = end) {
        BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding(), contentAlignment = Alignment.TopCenter) {
            val short = maxHeight <= 700.dp
            val layout = liLayout(maxWidth.value.toInt(), maxHeight.value.toInt())
            Column(Modifier.widthIn(max = 520.dp).fillMaxSize()) {
                if (!end) {
                    Text(buildAnnotatedString {
                        append("HSK AI ")
                        withStyle(SpanStyle(color = ProColors.GoldInk)) { append("PRO") }
                    }, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold,
                        color = ProColors.Ink, textAlign = TextAlign.Center,
                        modifier = Modifier.fillMaxWidth().padding(PompSpacing.Large))
                    if (page in 1..4 && !unknown && !loading) LiTrialStepper(page)
                }
                Box(Modifier.weight(1f).fillMaxWidth()) {
                    key(page, end) {
                        when {
                            end -> LiCenterScene(stringResource(R.string.li_copy_endnote), LiPandaPose.Wave,
                                short = short, halo = PompColors.JadeSoft)
                            loading && !eligible && !confirmed -> Column(Modifier.padding(PompSpacing.XLarge)) {
                                HskContentSkeleton(rows = 3)
                            }
                            unknown && !loading -> Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(PompSpacing.XLarge),
                                verticalArrangement = Arrangement.Center) {
                                Text(stringResource(R.string.hsk_course_android_onboarding_save_error),
                                    style = MaterialTheme.typography.bodyLarge, color = PompColors.FlameInk, textAlign = TextAlign.Center)
                            }
                            page == 0 -> Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(PompSpacing.XLarge),
                                horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                                Box(Modifier.sizeIn(maxWidth = 300.dp, maxHeight = 328.dp).aspectRatio(150f / 164f)
                                    .background(Brush.radialGradient(listOf(ProColors.Halo, Color.Transparent)))) {
                                    HskCharacterStage(HskCharacter.Panda, HskCharacterMood.Celebrate, modifier = Modifier.fillMaxSize())
                                }
                            }
                            page == 4 -> Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(PompSpacing.XLarge),
                                horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                                Text(stringResource(R.string.li_trialoffer_activated), style = MaterialTheme.typography.headlineSmall,
                                    color = ProColors.Ink, textAlign = TextAlign.Center)
                                Spacer(Modifier.height(PompSpacing.XLarge))
                                HskCharacterStage(HskCharacter.Panda, HskCharacterMood.Proud, modifier = Modifier.size(200.dp, 220.dp))
                            }
                            else -> LiTrialSlide(page, state)
                        }
                    }
                }
                LiFooter(
                    label = stringResource(when {
                        end -> R.string.li_copy_first
                        unknown && !loading -> R.string.hsk_course_onboarding_retry
                        loading -> R.string.hsk_course_onboarding_saving
                        page == 0 -> R.string.li_copy_letsgo
                        page == 3 -> R.string.li_copy_procta
                        page == 4 -> R.string.li_trialoffer_begin
                        else -> R.string.li_copy_cont
                    }),
                    enabled = !loading,
                    onClick = {
                        when {
                            end -> onFinish()
                            unknown -> onRetry()
                            page == 3 -> { requested = true; onTrial() }
                            else -> page++
                        }
                    }, layout = layout,
                    error = if (profile.trialError.isNotEmpty()) stringResource(R.string.hsk_course_onboarding_save_error) else null,
                    supporting = if (end || page == 4) null else {
                        {
                            TextButton(onClick = onFinish, enabled = !profile.trialStarting,
                                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                                Text(stringResource(R.string.li_copy_later), color = ProColors.Muted)
                            }
                        }
                    },
                )
            }
        }
    }
}

@Composable
private fun LiTrialStepper(page: Int) {
    val positions = listOf(0.16f, 0.40f, 0.64f, 0.96f)
    BoxWithConstraints(Modifier.fillMaxWidth().padding(horizontal = PompSpacing.XLarge, vertical = PompSpacing.Small)
        .height(44.dp).semantics { progressBarRangeInfo = ProgressBarRangeInfo(page.toFloat(), 1f..4f, 3) }) {
        val width = maxWidth
        Box(Modifier.fillMaxWidth().height(8.dp).align(Alignment.Center).background(ProColors.Line, CircleShape))
        Box(Modifier.fillMaxWidth(positions[page - 1]).height(8.dp).align(Alignment.CenterStart).background(ProColors.Cta, CircleShape))
        (1..4).forEach { step ->
            Box(Modifier.offset(x = width * positions[step - 1] - 22.dp).size(44.dp)
                .background(if (step == page) ProColors.Cta.copy(alpha = 0.24f) else Color.Transparent, CircleShape),
                contentAlignment = Alignment.Center) {
                Surface(shape = CircleShape, color = if (step <= page) ProColors.Cta else ProColors.Line) {
                    Box(Modifier.size(32.dp), contentAlignment = Alignment.Center) {
                        val ink = if (step <= page) {
                            if (PompColors.IsDark) ProColors.OnCta else ProColors.Surface
                        } else ProColors.Muted
                        if (step == 4) MiniAppOnboardingIcon(OnboardingIconKind.Check, ink, size = 16.dp)
                        else Text("$step", style = MaterialTheme.typography.labelLarge, color = ink)
                    }
                }
            }
        }
    }
}

@Composable
private fun LiTrialSlide(page: Int, state: OnboardingUiState) {
    val priorities = when (page) {
        1 -> listOf("work_china", "study_china", "travel")
        2 -> listOf("daily_communication", "travel", "work_china")
        else -> listOf("hsk_exam", "study_china")
    }
    val goal = priorities.firstOrNull { it in state.selectedGoals } ?: state.selectedGoals.firstOrNull().orEmpty()
    val title = when (goal) {
        "travel" -> R.string.li_progoal_travel_title
        "study_china" -> R.string.li_progoal_study_china_title
        "work_china" -> R.string.li_progoal_work_china_title
        "daily_communication" -> R.string.li_progoal_daily_communication_title
        else -> R.string.li_progoal_hsk_exam_title
    }
    val subtitle = when (goal) {
        "travel" -> R.string.li_progoal_travel_subtitle
        "study_china" -> R.string.li_progoal_study_china_subtitle
        "work_china" -> R.string.li_progoal_work_china_subtitle
        "daily_communication" -> R.string.li_progoal_daily_communication_subtitle
        else -> R.string.li_progoal_hsk_exam_subtitle
    }
    val personal = when (page) {
        2 -> stringResource(R.string.li_trialoffer_daily).replace("{minutes}", "${state.dailyMinutes}")
        3 -> stringResource(R.string.li_trialoffer_streak).replace("{days}", "${state.streakTargetDays}")
        else -> ""
    }
    BoxWithConstraints(Modifier.fillMaxSize()) {
    val viewportHeight = maxHeight
    val largeText = LocalDensity.current.fontScale > 1f
    Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).heightIn(min = viewportHeight).padding(PompSpacing.XLarge),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(PompSpacing.Large)) {
        Text(stringResource(title), style = MaterialTheme.typography.headlineSmall, color = ProColors.Ink, textAlign = TextAlign.Center)
        Text(listOf(stringResource(subtitle), personal).filter { it.isNotBlank() }.joinToString(" "),
            style = MaterialTheme.typography.bodyMedium, color = ProColors.Muted, textAlign = TextAlign.Center)
        // These are the PWA's illustrative phone scenes, not interactive graded questions.
        Box(Modifier.then(if (largeText) Modifier else Modifier.weight(1f)).fillMaxWidth().heightIn(min = 340.dp), contentAlignment = Alignment.BottomCenter) {
            Box(Modifier.width(212.dp).align(if (page == 2) Alignment.BottomStart else Alignment.BottomEnd)) {
            Surface(shape = RoundedCornerShape(topStart = 32.dp, topEnd = 32.dp), color = ProColors.Paper,
                border = BorderStroke(8.dp, ProColors.Ink), modifier = Modifier.fillMaxWidth().heightIn(min = 320.dp)) {
                Column(Modifier.padding(start = PompSpacing.XLarge, end = PompSpacing.XLarge, top = 40.dp, bottom = PompSpacing.Large), verticalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    if (page != 2) Box(Modifier.fillMaxWidth().height(6.dp).background(ProColors.Line, CircleShape)) {
                        Box(Modifier.fillMaxWidth(if (page == 3) 0.7f else 0.45f).fillMaxHeight().background(ProColors.Cta, CircleShape))
                    }
                    when (page) {
                        1 -> {
                            Surface(shape = RoundedCornerShape(12.dp), color = ProColors.Surface, border = BorderStroke(1.dp, ProColors.Line)) {
                                Column(Modifier.fillMaxWidth().padding(PompSpacing.Medium), horizontalAlignment = Alignment.CenterHorizontally) {
                                    Text(stringResource(R.string.li_copy_hello1), style = PompTextStyles.hanziMedium, color = ProColors.Ink)
                                    Text(stringResource(R.string.li_copy_hello1py), style = PompTextStyles.pinyin, color = PompColors.CinnabarInk)
                                    Text(stringResource(R.string.li_copy_hello1tr), style = MaterialTheme.typography.bodyMedium, color = ProColors.Muted)
                                }
                            }
                            TrialExampleRow(stringResource(R.string.li_copy_optb))
                            TrialExampleRow(stringResource(R.string.li_copy_opta))
                        }
                        2 -> {
                            TrialDialogue("你好！你好吗？", "nǐ hǎo! nǐ hǎo ma?", stringResource(R.string.li_copy_voicetr))
                            TrialDialogue("我很好，谢谢！", "wǒ hěn hǎo, xièxie!", stringResource(R.string.li_copy_voiceme), mine = true)
                            Box(Modifier.size(52.dp).background(ProColors.Cta, CircleShape), contentAlignment = Alignment.Center) {
                                MiniAppOnboardingIcon(OnboardingIconKind.Microphone, ProColors.OnCta)
                            }
                        }
                        else -> {
                            Text(stringResource(R.string.li_copy_q1), style = MaterialTheme.typography.bodyMedium, color = ProColors.Ink)
                            TrialExampleRow(stringResource(R.string.li_copy_opta))
                            TrialExampleRow(stringResource(R.string.li_copy_optok), correct = true)
                            TrialExampleRow(stringResource(R.string.li_copy_optb))
                        }
                    }
                }
            }
            Box(Modifier.width(84.dp).height(18.dp).align(Alignment.TopCenter)
                .background(ProColors.Ink, RoundedCornerShape(bottomStart = 12.dp, bottomEnd = 12.dp)))
            }
            if (page == 1) Surface(color = PompColors.Jade, shape = CircleShape,
                modifier = Modifier.align(Alignment.BottomEnd).padding(bottom = 284.dp)) {
                Row(Modifier.padding(horizontal = PompSpacing.Medium, vertical = PompSpacing.Small),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(PompSpacing.XSmall)) {
                    MiniAppOnboardingIcon(OnboardingIconKind.NoAds, PompColors.PaperRaised, size = 16.dp)
                    Text(stringResource(R.string.li_copy_noads), style = MaterialTheme.typography.bodyMedium, color = PompColors.PaperRaised)
                }
            }
            HskCharacterStage(
                when (page) { 1 -> HskCharacter.Rabbit; 2 -> HskCharacter.Panda; else -> HskCharacter.Dragon },
                when (page) { 3 -> HskCharacterMood.Celebrate; 2 -> HskCharacterMood.Idle; else -> HskCharacterMood.Proud },
                modifier = Modifier.size(128.dp, 140.dp).align(if (page == 2) Alignment.BottomEnd else Alignment.BottomStart),
            )
        }
    }
    }
}

@Composable
private fun TrialExampleRow(text: String, correct: Boolean = false) {
    Surface(color = if (correct) PompColors.JadeSoft else ProColors.Surface, shape = RoundedCornerShape(8.dp),
        border = BorderStroke(1.dp, if (correct) PompColors.Jade else ProColors.Line),
        modifier = Modifier.fillMaxWidth()) {
        Row(Modifier.padding(PompSpacing.Small), verticalAlignment = Alignment.CenterVertically) {
            Text(text, style = MaterialTheme.typography.bodyMedium, color = ProColors.Ink, modifier = Modifier.weight(1f))
            if (correct) MiniAppOnboardingIcon(OnboardingIconKind.Check, PompColors.Jade, size = 16.dp)
        }
    }
}

@Composable
private fun TrialDialogue(hanzi: String, pinyin: String, translation: String, mine: Boolean = false) {
    Box(Modifier.fillMaxWidth(), contentAlignment = if (mine) Alignment.CenterEnd else Alignment.CenterStart) {
    Surface(color = if (mine) PompColors.CinnabarSoft else ProColors.Surface,
        shape = RoundedCornerShape(12.dp), border = BorderStroke(1.dp, ProColors.Line)) {
        Column(Modifier.padding(PompSpacing.Small), verticalArrangement = Arrangement.spacedBy(PompSpacing.XSmall)) {
            Text(hanzi, style = MaterialTheme.typography.titleMedium, color = ProColors.Ink)
            Text(pinyin, style = MaterialTheme.typography.bodyMedium, color = ProColors.Muted)
            Text(translation, style = MaterialTheme.typography.bodyMedium, color = ProColors.Ink)
        }
    }
    }
}
