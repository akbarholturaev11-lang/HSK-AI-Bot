package com.pomp.hskai.feature.streak

import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowCompat
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.data.api.MomentGoalDto
import com.pomp.hskai.data.api.StreakEarnbackDto
import com.pomp.hskai.data.api.StreakMonthDto
import com.pomp.hskai.domain.model.CourseProgress
import com.pomp.hskai.feature.moments.FlameByGoal
import com.pomp.hskai.feature.moments.JourneyLook
import com.pomp.hskai.feature.moments.LocalStreakMoments
import com.pomp.hskai.feature.moments.MomentFlame
import com.pomp.hskai.feature.moments.StreakMoments
import com.pomp.hskai.feature.moments.dayLabelRes
import com.pomp.hskai.feature.moments.earnbackLeft
import com.pomp.hskai.feature.moments.journeyText
import com.pomp.hskai.feature.moments.motionEnabled
import com.pomp.hskai.feature.moments.shareMoment
import kotlinx.coroutines.launch
import java.time.YearMonth

internal const val STREAK_WINDOW_TAG = "streak-window"

private val Orange = Color(0xFFFF9600)
private val OnOrange = Color(0xFF3D2200)
private val Band = Color(0xFFFFEBCB)
private val BandInk = Color(0xFF9A4E00)
private val CardInk = Color(0xFF211D17)

/** What stands at the top: today is studied, its lesson waits, or a lost streak is being won back. */
private enum class StreakMode(val top: Color, val bottom: Color, val ink: Color) {
    ON(Orange, Color(0xFFFFB02E), OnOrange),
    OFF(Color(0xFFFFF0D2), Color(0xFFFFF0D2), Color(0xFF8A5A12)),
    DARK(Color(0xFF1B3A78), Color(0xFF3A62AE), Color.White),
}

/**
 * The streak window (ALR-33 to ALR-35), the same page as `course-streak.js`
 * draws for the Mini App and the iPhone app: today on top, then the month, the
 * goal, the record and the reserve. Every number is the server's.
 */
@Composable
internal fun StreakWindow(
    progress: CourseProgress,
    loadMonth: suspend (String) -> StreakMonthDto?,
    saveGoal: suspend (Int) -> Boolean,
    onGoalSaved: () -> Unit,
    onStudy: () -> Unit,
    onBack: () -> Unit,
) {
    val journey = progress.streakJourney
    BackHandler(onBack = onBack)
    // The journey was closed for this learner while the window was open.
    LaunchedEffect(journey == null) { if (journey == null) onBack() }
    if (journey == null) return
    val today = remember(progress.localDate) { StreakMonthPlan.today(progress) }
    val studied = StreakMonthPlan.studiedToday(progress)
    val mode = if (journey.earnback != null) StreakMode.DARK else if (studied) StreakMode.ON else StreakMode.OFF
    val motion = remember { motionEnabled() }
    var goal by remember(journey.goal) { mutableStateOf(journey.goal) }
    var choosing by remember { mutableStateOf(false) }
    val narrow = LocalConfiguration.current.screenWidthDp < 360

    StatusBarOver(dark = mode == StreakMode.DARK)
    Column(Modifier.fillMaxSize().background(PompColors.Paper).testTag(STREAK_WINDOW_TAG), horizontalAlignment = Alignment.CenterHorizontally) {
        TopBar(mode, progress.streak, onBack)
        Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()), horizontalAlignment = Alignment.CenterHorizontally) {
            Today(mode, progress, journey.earnback, narrow, motion, onStudy)
            Column(Modifier.widthIn(max = PAGE).fillMaxWidth().navigationBarsPadding().padding(horizontal = 16.dp).padding(bottom = 24.dp)) {
                Heading(stringResource(R.string.hsk_course_streak_journey_calendar))
                Box(Modifier.fillMaxWidth().card()) { Month(progress, YearMonth.from(today), today, studied, motion, loadMonth) }
                goal?.takeIf { mode != StreakMode.DARK && (it.choices.isNotEmpty() || (it.current ?: 0) > progress.streak) }?.let {
                    GoalPart(it, progress.streak, motion) { choosing = true }
                }
                val best = days(maxOf(progress.streak, progress.longestStreak))
                val reserve = progress.streakFreezes
                val record: @Composable (Modifier) -> Unit = {
                    Fact(best, stringResource(R.string.hsk_course_streak_journey_record), it) {
                        MomentFlame(JourneyLook.LIT, Modifier.size(30.dp, 35.dp), shadow = false)
                    }
                }
                val ice: @Composable (Modifier) -> Unit = {
                    Fact("${reserve?.count ?: 0} / ${reserve?.max ?: 2}", stringResource(R.string.hsk_course_streak_journey_freeze), it) {
                        IceDrop(Modifier.size(30.dp, 35.dp))
                    }
                }
                Spacer(Modifier.height(16.dp))
                // Side by side; with large letters on a small phone one under the other, so no word breaks.
                if (narrow && LocalDensity.current.fontScale > 1.1f) {
                    record(Modifier.fillMaxWidth())
                    Spacer(Modifier.height(12.dp))
                    ice(Modifier.fillMaxWidth())
                } else Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    record(Modifier.weight(1f))
                    ice(Modifier.weight(1f))
                }
            }
        }
    }
    if (choosing) goal?.let { offer ->
        GoalSheet(offer, saveGoal, onDismiss = { choosing = false }) { days ->
            goal = offer.copy(current = days)
            choosing = false
            onGoalSaved()
        }
    }
}

@Composable
private fun days(n: Int): String = "$n " + stringResource(
    when (StreakMoments.dayForm(n)) {
        com.pomp.hskai.feature.moments.DayForm.ONE -> R.string.hsk_course_pwa_progress_day_one
        com.pomp.hskai.feature.moments.DayForm.FEW -> R.string.hsk_course_pwa_progress_day_few
        com.pomp.hskai.feature.moments.DayForm.MANY -> R.string.hsk_course_pwa_progress_day_many
    },
)

@Composable
private fun TopBar(mode: StreakMode, streak: Int, onBack: () -> Unit) {
    val context = LocalContext.current
    val bot = LocalStreakMoments.current?.botUsername
    val words = stringResource(R.string.moments_share_day, streak, stringResource(dayLabelRes(streak)))
    Row(
        Modifier.fillMaxWidth().background(mode.top).statusBarsPadding().padding(horizontal = 8.dp).heightIn(min = 56.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val tint = if (mode == StreakMode.DARK) Color.White else OnOrange
        IconButton(onClick = onBack, modifier = Modifier.testTag("streak-close")) {
            Icon(Icons.Filled.Close, stringResource(R.string.hsk_course_pwa_progress_back), tint = tint)
        }
        Text(
            stringResource(R.string.hsk_course_streak_journey_title), color = tint, fontSize = 18.sp, fontWeight = FontWeight.ExtraBold,
            textAlign = TextAlign.Center, modifier = Modifier.weight(1f).semantics { heading() },
        )
        IconButton(onClick = { shareMoment(context, words, StreakMoments.shareUrl(bot)) }) {
            Icon(Icons.Filled.Share, stringResource(R.string.moments_share), tint = tint)
        }
    }
}

@Composable
private fun Today(mode: StreakMode, progress: CourseProgress, offer: StreakEarnbackDto?, narrow: Boolean, motion: Boolean, onStudy: () -> Unit) {
    val n = progress.streak
    val breath = remember { Animatable(if (motion) 0.7f else 1f) }
    LaunchedEffect(Unit) { breath.animateTo(1f, spring(dampingRatio = 0.42f, stiffness = 260f)) }
    Column(
        Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(mode.top, mode.bottom))).padding(start = 20.dp, end = 20.dp, bottom = 20.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Row(Modifier.widthIn(max = PAGE - 24.dp).fillMaxWidth().heightIn(min = 142.dp).padding(horizontal = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Figure(n, mode, if (narrow) 76 else 92)
                Text(
                    stringResource(dayLabelRes(n)), color = mode.ink, fontSize = 22.sp, lineHeight = 26.sp, fontWeight = FontWeight.ExtraBold,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
            val colours = when {
                mode == StreakMode.DARK -> JourneyLook.LIT
                mode == StreakMode.ON -> JourneyLook.flame(StreakMoments.stage(n))
                n > 0 -> JourneyLook.PALE
                else -> JourneyLook.DEAD
            }
            val wide = if (narrow) 104.dp else 124.dp
            MomentFlame(
                colours, shadow = false, edge = Color.White.takeIf { mode != StreakMode.OFF },
                modifier = Modifier.size(wide, wide * 1.18f).graphicsLayer {
                    scaleX = breath.value; scaleY = breath.value; transformOrigin = TransformOrigin(0.5f, 0.92f)
                },
            )
        }
        when {
            offer != null -> LostStreakCard(offer, onStudy, Modifier.padding(top = 12.dp), Color.White, CardInk, Color(0xFF665D50))
            mode == StreakMode.ON -> StreakCard({ TodayMark(true, Modifier.size(42.dp)) }, journeyText(R.string.hsk_course_streak_journey_keep, n + 1), Modifier.padding(top = 12.dp))
            else -> StreakCard(
                { TodayMark(false, Modifier.size(42.dp)) },
                stringResource(if (n > 0) R.string.hsk_course_streak_journey_today else R.string.hsk_course_streak_journey_begin),
                Modifier.padding(top = 12.dp), action = onStudy,
            )
        }
    }
}

/** The day count: white on its colour, with a soft edge while today still waits. */
@Composable
private fun Figure(n: Int, mode: StreakMode, size: Int) = Box(Modifier.semantics(mergeDescendants = true) {}) {
    val style = TextStyle(fontSize = size.sp, lineHeight = size.sp, fontWeight = FontWeight.Black, letterSpacing = (-0.02 * size).sp)
    if (mode == StreakMode.OFF) {
        Text("$n", style = style.copy(color = Color(0xFFD9A24A), drawStyle = Stroke(18f, join = StrokeJoin.Round)), modifier = Modifier.clearAndSetSemantics {})
    } else if (mode == StreakMode.ON) {
        Text("$n", style = style.copy(color = Color(0xFFC96F00)), modifier = Modifier.offset(y = 4.dp).clearAndSetSemantics {})
    }
    Text("$n", style = style.copy(color = Color.White), modifier = Modifier.testTag("streak-count"))
}

@Composable
internal fun StreakCard(
    icon: @Composable () -> Unit,
    title: String,
    modifier: Modifier = Modifier,
    note: String? = null,
    fill: Color = Color.White,
    ink: Color = CardInk,
    noteInk: Color = Color(0xFF665D50),
    action: (() -> Unit)? = null,
) {
    val shape = RoundedCornerShape(18.dp)
    Row(
        modifier.widthIn(max = PAGE - 24.dp).fillMaxWidth().clip(shape).background(fill)
            .then(if (action != null) Modifier.clickable(role = Role.Button, onClick = action) else Modifier)
            .padding(horizontal = 14.dp, vertical = 13.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        icon()
        Column(Modifier.weight(1f).padding(start = 13.dp)) {
            Text(title, style = TextStyle(color = ink, fontSize = 17.sp, lineHeight = 22.sp, fontWeight = FontWeight.Bold, lineBreak = LineBreak.Heading))
            if (note != null) Text(note, color = noteInk, fontSize = 14.sp, lineHeight = 18.sp, modifier = Modifier.padding(top = 4.dp))
            if (action != null) Text(
                stringResource(R.string.hsk_course_streak_journey_start).uppercase(), color = Color(0xFFC23A32), fontSize = 15.sp, lineHeight = 18.sp,
                fontWeight = FontWeight.ExtraBold, letterSpacing = 0.6.sp, modifier = Modifier.padding(top = 9.dp),
            )
        }
    }
}

/** ALR-33: what is left until the lost streak is back; the same card stands on the course. */
@Composable
internal fun LostStreakCard(
    offer: StreakEarnbackDto, onStudy: () -> Unit, modifier: Modifier = Modifier,
    fill: Color = PompColors.PaperRaised, ink: Color = PompColors.Ink, noteInk: Color = PompColors.InkSecondary,
) = StreakCard(
    icon = { MomentFlame(JourneyLook.DEAD, Modifier.size(42.dp, 50.dp), shadow = false) },
    title = journeyText(R.string.hsk_course_streak_journey_card, offer.lost), note = earnbackLeft(offer),
    modifier = modifier.testTag("streak-lost-card"), fill = fill, ink = ink, noteInk = noteInk, action = onStudy,
)

@Composable
private fun Heading(text: String, action: (@Composable () -> Unit)? = null) = Row(
    Modifier.fillMaxWidth().padding(top = 12.dp, start = 4.dp).heightIn(min = 48.dp), verticalAlignment = Alignment.CenterVertically,
) {
    Text(text, color = PompColors.Ink, fontSize = 21.sp, lineHeight = 25.sp, fontWeight = FontWeight.ExtraBold, modifier = Modifier.weight(1f).semantics { heading() })
    action?.invoke()
}

private fun Modifier.card(): Modifier =
    clip(RoundedCornerShape(20.dp)).background(PompColors.PaperRaised).border(2.dp, PompColors.Divider, RoundedCornerShape(20.dp))

@Composable
private fun Month(
    progress: CourseProgress, thisMonth: YearMonth, today: java.time.LocalDate, studied: Boolean, motion: Boolean,
    loadMonth: suspend (String) -> StreakMonthDto?,
) {
    var month by remember(thisMonth) { mutableStateOf(thisMonth) }
    val loaded = remember(thisMonth, progress.weekActivityDates) { mutableStateMapOf<YearMonth, StreakMonthDto>() }
    var failed by remember(month) { mutableStateOf(false) }
    var attempt by remember { mutableIntStateOf(0) }
    LaunchedEffect(month, attempt, progress.weekActivityDates) {
        if (month in loaded) return@LaunchedEffect
        failed = false
        val found = loadMonth("$month")
        if (found != null) loaded[month] = found else failed = true
    }
    val data = loaded[month] ?: StreakMonthPlan.known(month, progress)
    val cells = remember(month, data, today, studied) { StreakMonthPlan.cells(month, data, today, studied) }
    val answer = remember { Animatable(if (motion) 0.4f else 1f) }
    LaunchedEffect(Unit) { if (motion) answer.animateTo(1f, spring(dampingRatio = 0.36f, stiffness = 240f)) }
    val name = stringArrayResource(R.array.moments_story_months).getOrElse(month.monthValue - 1) { "" } + " ${month.year}"
    Column(Modifier.padding(horizontal = 12.dp).padding(top = 6.dp, bottom = 12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            val back = loaded[month]?.let { "$month" > it.firstMonth } == true
            IconButton(onClick = { month = month.minusMonths(1) }, enabled = back, modifier = Modifier.testTag("streak-previous")) {
                Icon(Icons.AutoMirrored.Filled.KeyboardArrowLeft, stringResource(R.string.hsk_course_streak_journey_previous), tint = if (back) PompColors.Ink else PompColors.Divider)
            }
            Text(
                name, color = PompColors.Ink, fontSize = 17.sp, fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center,
                modifier = Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite }.testTag("streak-month"),
            )
            val on = month < thisMonth
            IconButton(onClick = { month = month.plusMonths(1) }, enabled = on, modifier = Modifier.testTag("streak-next")) {
                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, stringResource(R.string.hsk_course_streak_journey_next), tint = if (on) PompColors.Ink else PompColors.Divider)
            }
        }
        Row(Modifier.fillMaxWidth().clearAndSetSemantics {}) {
            stringArrayResource(R.array.profile_week_days).forEach {
                Text(it, color = PompColors.InkSecondary, fontSize = 14.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center, modifier = Modifier.weight(1f).padding(vertical = 5.dp))
            }
        }
        cells.chunked(7).forEach { week ->
            Row(Modifier.fillMaxWidth().padding(bottom = 5.dp)) {
                repeat(7) { index -> Day(week.getOrNull(index), name, { answer.value }, Modifier.weight(1f)) }
            }
        }
        if (failed) Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(
                stringResource(R.string.hsk_course_pwa_progress_unavailable), color = PompColors.InkSecondary, fontSize = 14.sp,
                modifier = Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite },
            )
            TextButton(onClick = { attempt++ }, modifier = Modifier.testTag("streak-retry")) {
                Text(stringResource(R.string.hsk_course_pwa_progress_retry), color = PompColors.CinnabarInk, fontWeight = FontWeight.ExtraBold)
            }
        }
    }
}

@Composable
private fun Day(cell: StreakCell?, month: String, answer: () -> Float, modifier: Modifier) {
    if (cell == null) {
        Spacer(modifier.height(38.dp))
        return
    }
    val state = stringResource(
        when (cell.kind) {
            StreakDay.STUDIED -> R.string.hsk_course_pwa_progress_legend_yes
            StreakDay.FROZEN -> R.string.hsk_course_streak_journey_kept
            StreakDay.RETURNED -> R.string.hsk_course_streak_journey_returned
            StreakDay.NONE -> if (cell.future) R.string.hsk_course_pwa_progress_legend_future else R.string.hsk_course_pwa_progress_legend_no
        },
    )
    val now = if (cell.today) stringResource(R.string.hsk_course_pwa_progress_legend_today) + ", " else ""
    val says = "${cell.date.dayOfMonth} $month, $now$state"
    Box(
        modifier
            .height(38.dp)
            .then(
                if (cell.inRun) Modifier.background(
                    Band, RoundedCornerShape(
                        topStart = if (cell.starts) 19.dp else 0.dp, bottomStart = if (cell.starts) 19.dp else 0.dp,
                        topEnd = if (cell.ends) 19.dp else 0.dp, bottomEnd = if (cell.ends) 19.dp else 0.dp,
                    ),
                ) else Modifier,
            )
            .testTag("streak-day-${cell.date}-${cell.kind.name.lowercase()}")
            .clearAndSetSemantics { contentDescription = says },
        contentAlignment = Alignment.Center,
    ) {
        val lit = cell.today && cell.kind == StreakDay.STUDIED
        when {
            lit -> Box(Modifier.size(38.dp).graphicsLayer { scaleX = answer(); scaleY = answer() }.background(Orange, CircleShape))
            cell.today -> Box(Modifier.size(38.dp).background(PompColors.Divider, CircleShape))
            cell.kind == StreakDay.FROZEN -> IceDrop(Modifier.size(35.dp, 40.dp))
            cell.kind == StreakDay.RETURNED -> Box(Modifier.size(38.dp).padding(1.dp).border(2.5.dp, Color(0xFFE08600), CircleShape))
        }
        Text(
            "${cell.date.dayOfMonth}",
            color = when {
                lit -> OnOrange
                cell.today -> PompColors.Ink
                cell.kind == StreakDay.FROZEN -> Color.White
                cell.inRun -> BandInk
                else -> PompColors.InkSecondary
            },
            fontSize = 16.sp, fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(bottom = if (cell.kind == StreakDay.FROZEN && !cell.today) 3.dp else 0.dp),
        )
    }
}

@Composable
private fun GoalPart(goal: MomentGoalDto, streak: Int, motion: Boolean, onChange: () -> Unit) {
    val target = (goal.current ?: 0).takeIf { it > streak }
    Heading(stringResource(R.string.hsk_course_streak_journey_goal)) {
        if (goal.choices.isNotEmpty()) TextButton(onClick = onChange, modifier = Modifier.testTag("streak-goal-change")) {
            Text(
                stringResource(if (target != null) R.string.hsk_course_streak_journey_change else R.string.hsk_course_streak_journey_choose),
                color = PompColors.CinnabarInk, fontSize = 15.sp, fontWeight = FontWeight.ExtraBold,
            )
        }
    }
    Column(Modifier.fillMaxWidth().card().padding(horizontal = 14.dp, vertical = 14.dp)) {
        if (target != null) {
            val run = remember(target) { Animatable(if (motion) 0f else 1f) }
            LaunchedEffect(target) { run.animateTo(1f, tween(800, delayMillis = 250, easing = FastOutSlowInEasing)) }
            Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                Box(Modifier.fillMaxWidth().padding(horizontal = 36.dp).height(20.dp).background(PompColors.Divider), contentAlignment = Alignment.CenterStart) {
                    Box(Modifier.fillMaxWidth((streak / target.toFloat() * run.value).coerceIn(0.06f, 1f)).fillMaxHeight().background(Orange)) {
                        Box(Modifier.fillMaxWidth().padding(start = 12.dp, end = 10.dp, top = 5.dp).height(4.dp).background(Color.White.copy(alpha = 0.4f), CircleShape))
                    }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    GoalLeaf(null, Modifier.size(42.dp, 44.dp))
                    GoalLeaf(target, Modifier.size(42.dp, 44.dp))
                }
            }
            Text(
                journeyText(R.string.hsk_course_streak_journey_of, streak, "goal" to target), color = PompColors.InkSecondary, fontSize = 15.sp,
                fontWeight = FontWeight.ExtraBold, modifier = Modifier.padding(top = 12.dp, start = 4.dp).testTag("streak-goal-count"),
            )
        }
        Text(
            if (target != null) journeyText(R.string.hsk_course_streak_journey_more, target - streak) else stringResource(R.string.hsk_course_streak_journey_pick),
            color = PompColors.Ink, fontSize = 16.sp, lineHeight = 21.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 8.dp, start = 4.dp),
        )
    }
}

@Composable
private fun Fact(value: String, name: String, modifier: Modifier, icon: @Composable () -> Unit) = Row(
    modifier.clip(RoundedCornerShape(18.dp)).background(PompColors.PaperRaised).border(2.dp, PompColors.Divider, RoundedCornerShape(18.dp))
        .semantics(mergeDescendants = true) {}.padding(horizontal = 12.dp, vertical = 13.dp),
    verticalAlignment = Alignment.CenterVertically,
) {
    icon()
    Spacer(Modifier.width(10.dp))
    Column {
        Text(value, color = PompColors.Ink, fontSize = 19.sp, lineHeight = 22.sp, fontWeight = FontWeight.Bold)
        Text(name, color = PompColors.InkSecondary, fontSize = 13.sp, lineHeight = 16.sp)
    }
}

/** The goals ahead with the server's XP for each; a refused choice stays on the sheet. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GoalSheet(goal: MomentGoalDto, save: suspend (Int) -> Boolean, onDismiss: () -> Unit, onSaved: (Int) -> Unit) {
    val cues = rememberHskCues()
    val scope = rememberCoroutineScope()
    var picked by remember { mutableIntStateOf(goal.current?.takeIf { it in goal.choices } ?: 0) }
    var saving by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    ModalBottomSheet(
        onDismissRequest = { if (!saving) onDismiss() }, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = PompColors.Paper, shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
    ) {
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).navigationBarsPadding().padding(horizontal = 20.dp).padding(bottom = 16.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(
                stringResource(R.string.hsk_course_streak_journey_pick),
                style = TextStyle(color = PompColors.Ink, fontSize = 23.sp, lineHeight = 29.sp, fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center, lineBreak = LineBreak.Heading),
                modifier = Modifier.semantics { heading() },
            )
            Text(
                stringResource(R.string.hsk_course_streak_journey_why), color = PompColors.InkSecondary, fontSize = 16.sp, lineHeight = 22.sp,
                fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 8.dp, bottom = 8.dp),
            )
            goal.choices.forEach { n ->
                val chosen = n == picked
                val shape = RoundedCornerShape(16.dp)
                Row(
                    Modifier.padding(top = 10.dp).fillMaxWidth().clip(shape).background(if (chosen) Color(0xFFFFF3DF) else PompColors.PaperRaised)
                        .border(2.dp, if (chosen) Orange else PompColors.Divider, shape)
                        .selectable(chosen, enabled = !saving, role = Role.RadioButton) { picked = n; failed = false; cues.tick() }
                        .heightIn(min = 60.dp).padding(horizontal = 16.dp, vertical = 9.dp).testTag("streak-goal-$n"),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    val ink = if (chosen) Color(0xFF7A3300) else PompColors.Ink
                    MomentFlame(FlameByGoal[n] ?: JourneyLook.LIT, Modifier.size(30.dp, 35.dp), shadow = false)
                    Text(days(n), color = ink, fontSize = 18.sp, fontWeight = FontWeight.ExtraBold, modifier = Modifier.weight(1f).padding(start = 12.dp))
                    goal.xp["$n"]?.let { Text("+$it XP", color = if (chosen) ink else PompColors.InkSecondary, fontSize = 16.sp, fontWeight = FontWeight.SemiBold) }
                }
            }
            Text(
                if (failed) stringResource(R.string.moments_error) else "", color = PompColors.CinnabarInk, fontSize = 14.sp,
                modifier = Modifier.padding(top = 8.dp).heightIn(min = 20.dp).semantics { liveRegion = LiveRegionMode.Polite },
            )
            HskPrimaryButton(
                text = stringResource(R.string.moments_goal_cta).uppercase(), enabled = picked != 0 && !saving, loading = saving,
                modifier = Modifier.fillMaxWidth().testTag("streak-goal-save"),
                onClick = {
                    saving = true
                    failed = false
                    scope.launch {
                        val ok = save(picked)
                        saving = false
                        if (ok) { cues.play(HskMoment.SET); onSaved(picked) } else failed = true
                    }
                },
            )
        }
    }
}

/** The clock and battery over the coloured top; restored on leave. */
@Composable
private fun StatusBarOver(dark: Boolean) {
    val view = LocalView.current
    DisposableEffect(view, dark) {
        val window = (view.context as? android.app.Activity)?.window
        val bars = window?.let { WindowCompat.getInsetsController(it, view) }
        val before = bars?.isAppearanceLightStatusBars
        bars?.isAppearanceLightStatusBars = !dark
        onDispose { before?.let { bars.isAppearanceLightStatusBars = it } }
    }
}

private val PAGE = 520.dp
