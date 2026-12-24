package com.pomp.hskai.feature.course

import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.EaseOut
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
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
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentWidth
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.GenericShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Group
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowCompat
import com.pomp.hskai.R
import com.pomp.hskai.core.auth.authActivity
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskDepthButton
import com.pomp.hskai.core.design.components.HskKey
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskNewLabel
import com.pomp.hskai.core.design.components.PandaPose
import com.pomp.hskai.core.design.components.hskTrack
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.core.time.AppClock
import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.core.time.serverInstant
import com.pomp.hskai.domain.model.CourseQuests
import com.pomp.hskai.domain.model.QuestChestState
import com.pomp.hskai.domain.model.QuestInvite
import com.pomp.hskai.domain.model.QuestMonth
import com.pomp.hskai.domain.model.QuestPerson
import com.pomp.hskai.domain.model.QuestWeek
import java.time.Instant
import java.time.LocalDate
import java.time.YearMonth
import java.time.ZoneId
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

internal const val QUESTS_TILE_TAG = "quests-tile"
internal const val QUESTS_PAGE_TAG = "quests-page"
internal const val QUESTS_MONTH_TAG = "quests-month"
internal const val QUESTS_WEEK_TAG = "quests-week"

/*
 * The page behind the Quests tile, drawn as in the web module
 * (`course-quests.js`): the month and the week, never the day's tasks, which
 * live in the plan card. The server decides every state.
 */

private val TileBump = arrayOf(HskKey(0f, 1f, EaseOut), HskKey(.3f, 1.12f, EaseOut), HskKey(.6f, .97f, EaseOut), HskKey(1f, 1f))
private val PlusRise = arrayOf(HskKey(0f, 12f, EaseOut), HskKey(.25f, -4f, EaseOut), HskKey(.7f, -16f, EaseOut), HskKey(1f, -28f))
private val PlusShown = arrayOf(HskKey(0f, 0f, EaseOut), HskKey(.25f, 1f, EaseOut), HskKey(.7f, 1f, EaseOut), HskKey(1f, 0f))
private const val GROWING_MILLIS = 1_600f

private val BandLight = Color(0xFFB5322B)
private val BandDark = Color(0xFF7A2A2C)
private val TileDepth = Color(0xFF8E2620)
private val BarInk = Color(0xFF211D17)

/** The way into Quests from the Course map; the mark counts what waits on the page: the week's chest, friends who ask. */
@Composable
internal fun QuestsTile(
    month: String,
    weekReady: Boolean,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
    taking: Int = 0,
    asks: List<QuestInvite> = emptyList(),
) {
    // One more chest for the month: the tile bumps and says +1. [taking] counts them.
    val take = remember { Animatable(1f) }
    LaunchedEffect(taking) {
        if (taking == 0) return@LaunchedEffect
        take.snapTo(0f)
        take.animateTo(1f, tween(1_100, easing = LinearEasing))
    }
    val title = questsTitle(month)
    val waiting = asks.size + if (weekReady) 1 else 0
    val label = listOfNotNull(
        title,
        if (weekReady) stringResource(R.string.hsk_course_quests_open) else null,
        *asks.map { stringResource(R.string.hsk_course_quests_friend_calls).replace("{name}", questName(it.person)) }.toTypedArray(),
    ).joinToString(". ")
    Box(modifier.size(64.dp, 84.dp)) {
        Box(
            Modifier
                .fillMaxSize()
                .knocked { hskTrack(TileBump, take.value * 1_100f / 500f) }
                .background(TileDepth, RoundedCornerShape(18.dp))
                .padding(bottom = 4.dp)
                .clip(RoundedCornerShape(18.dp))
                .background(Brush.verticalGradient(listOf(Color(0xFFFFF0CB), Color(0xFFF4B92E))))
                .clickable(role = Role.Button, onClick = onOpen)
                .semantics { contentDescription = label }
                .testTag(QUESTS_TILE_TAG),
        ) {
            QuestChestArt(Modifier.padding(start = 7.dp, top = 8.5.dp).size(50.dp, 41.dp))
            Box(
                Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(24.dp).background(BandLight),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    stringResource(R.string.hsk_course_quests_tile),
                    color = Color.White, fontSize = steady(12), fontWeight = FontWeight.ExtraBold, maxLines = 1,
                    modifier = Modifier.clearAndSetSemantics {},
                )
            }
        }
        if (waiting > 0) {
            Box(
                Modifier
                    .align(Alignment.TopEnd)
                    .offset(x = 6.dp, y = (-6).dp)
                    .size(22.dp)
                    .background(PompColors.Cinnabar, CircleShape)
                    .border(2.dp, PompColors.Paper, CircleShape)
                    .clearAndSetSemantics {},
                contentAlignment = Alignment.Center,
            ) {
                Text("$waiting", color = PompColors.OnCinnabar, fontSize = steady(12), fontWeight = FontWeight.ExtraBold, maxLines = 1)
            }
        }
        // Beside the name; wider than the tile leaves room for.
        HskNewLabel(
            "quests",
            Modifier.align(Alignment.BottomStart).offset(x = 64.dp, y = (-4).dp).wrapContentWidth(Alignment.Start, unbounded = true),
        )
        if (take.value < 1f) {
            Text(
                "+1", color = PompColors.CinnabarDark, fontSize = steady(20), fontWeight = FontWeight.ExtraBold,
                modifier = Modifier
                    .align(Alignment.TopCenter)
                    .graphicsLayer {
                        translationY = hskTrack(PlusRise, take.value).dp.toPx()
                        alpha = hskTrack(PlusShown, take.value)
                    }
                    .clearAndSetSemantics {},
            )
        }
    }
}

/** Counts the month's chests that were opened since the learner last looked at the tile; each one sounds. */
@Composable
internal fun questsTaking(month: QuestMonth, calm: Boolean, seen: QuestsSeen): Int {
    val cues = rememberHskCues()
    var taking by remember { mutableIntStateOf(0) }
    LaunchedEffect(month.month, month.opened, calm) {
        if (calm) return@LaunchedEffect
        val before = seen.opened
        seen.opened = month.month to month.opened
        if (before?.first == month.month && month.opened > before.second && questMotionOn()) {
            taking++
            cues.play(HskMoment.GAIN)
        }
    }
    return taking
}

@Composable
internal fun QuestsScreen(
    state: CourseUiState,
    onOpenWeekChest: () -> Unit,
    onRefresh: () -> Unit,
    onBack: () -> Unit,
    now: () -> Long = AppClock::now,
    seen: QuestsSeen = remember { QuestsSeen() },
    friends: QuestFriendActions = NoFriends,
    myAvatarKey: String = "",
) {
    val quests = state.map?.quests
    BackHandler(onBack = onBack)
    // Quests was closed for this learner while the page was open.
    val leave by rememberUpdatedState(onBack)
    LaunchedEffect(quests == null) { if (quests == null) leave() }
    if (quests == null) return

    LightStatusBarIcons()
    val monthEnds = remember(quests.month.month) { quests.month.endsAtMillis() }
    val weekEnds = remember(quests.week.start, quests.week.endsAt) { quests.week.endsAtMillis() }
    // A friend's part moves without this learner, so an old answer is asked again.
    LaunchedEffect(Unit) { if (quests.friends != null || quests.week.mate != null) onRefresh() }
    // The page may show last week's chest; its week is over already.
    val ends = remember(monthEnds, weekEnds) { listOfNotNull(monthEnds, weekEnds).filter { it > now() } }
    val refresh by rememberUpdatedState(onRefresh)
    var clock by remember { mutableLongStateOf(now()) }
    LaunchedEffect(ends) {
        while (true) {
            clock = now()
            // The learner's week or month is a new one now, so ask for it.
            if (ends.any { clock >= it }) refresh()
            delay(TICK_MILLIS)
        }
    }

    // A bar moves from where the learner last saw it, one after another, and rings when it stops.
    val covered = state.questOpening != null
    val monthAt = quests.month.opened / quests.month.goal.coerceAtLeast(1).toFloat()
    val weekAt = (quests.week.me + quests.week.other) / quests.week.goal.coerceAtLeast(1).toFloat()
    val weekOf = quests.week.start + quests.week.mate?.person?.ref.orEmpty()
    val growths = remember(covered, quests.month.month, monthAt, weekOf, weekAt) {
        if (covered) return@remember listOf(monthAt, weekAt).map { QuestGrowth(it, it, 0) }
        val month = seen.from("month", quests.month.month, monthAt.coerceAtMost(1f)) to monthAt.coerceAtMost(1f)
        val week = seen.from("week", weekOf, weekAt.coerceAtMost(1f)) to weekAt.coerceAtMost(1f)
        if (!questMotionOn()) return@remember listOf(month, week).map { QuestGrowth(it.second, it.second, 0) }
        listOf(
            QuestGrowth(month.first, month.second, 0),
            QuestGrowth(week.first, week.second, if (month.second > month.first) QuestGrowth.NEXT_MILLIS else 0),
        )
    }
    val cues = rememberHskCues()
    val growing = remember(growths) { Animatable(0f) }
    LaunchedEffect(growths) {
        val moving = growths.filter { it.moves }
        if (moving.isEmpty()) return@LaunchedEffect
        // The page is drawn first, or its first slow frame would swallow the movement.
        repeat(2) { withFrameNanos {} }
        delay(120)
        launch {
            for ((index, growth) in moving.withIndex()) {
                if (index > 0) delay(QuestGrowth.NEXT_MILLIS.toLong())
                cues.play(if (growth.to < 1f) HskMoment.FILL else HskMoment.FULL)
            }
        }
        growing.animateTo(GROWING_MILLIS, tween(GROWING_MILLIS.toInt(), easing = LinearEasing))
    }

    Box(Modifier.fillMaxSize().background(PompColors.Paper).testTag(QUESTS_PAGE_TAG)) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), horizontalAlignment = Alignment.CenterHorizontally) {
            MonthBand(quests.month, left = monthEnds?.minus(clock), growth = growths[0], at = { growing.value }, onBack = onBack)
            Column(Modifier.widthIn(max = PAGE_WIDTH).fillMaxWidth().navigationBarsPadding().padding(horizontal = 16.dp).padding(bottom = 24.dp)) {
                if (state.isStale) StaleBanner()
                WeekQuest(
                    quests, left = weekEnds?.minus(clock), growth = growths[1], at = { growing.value },
                    sending = state.questSending, onOpenChest = onOpenWeekChest, friends = friends,
                )
                quests.double?.let { DoubleXpRow(it) { TimeLeft(tomorrowMillis(clock) - clock, PompColors.InkSecondary) } }
            }
        }
    }
    state.questSheet?.let { QuestFriendSheet(it, state.questSending, myAvatarKey, friends) }
}

/** The month: a red band, the Panda looking over the card at the badge. */
@Composable
private fun MonthBand(month: QuestMonth, left: Long?, growth: QuestGrowth, at: () -> Float, onBack: () -> Unit) {
    Box(
        Modifier.fillMaxWidth().background(if (PompColors.IsDark) BandDark else BandLight),
        contentAlignment = Alignment.TopCenter,
    ) {
        Box(Modifier.widthIn(max = PAGE_WIDTH).fillMaxWidth().statusBarsPadding()) {
            if (month.month.takeLast(2) in WINTER) Snow(Modifier.align(Alignment.TopEnd).size(190.dp, 120.dp))
            Column(Modifier.fillMaxWidth().padding(bottom = 18.dp)) {
                Row(Modifier.fillMaxWidth().padding(start = 4.dp, end = 112.dp, top = 8.dp).heightIn(min = 72.dp)) {
                    IconButton(onClick = onBack, modifier = Modifier.size(48.dp)) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.hsk_common_action_back), tint = Color.White)
                    }
                    Column(Modifier.padding(top = 10.dp)) {
                        Text(
                            questsTitle(month.month),
                            color = Color.White, fontSize = 22.sp, lineHeight = 27.sp, fontWeight = FontWeight.Bold,
                            modifier = Modifier.semantics { heading() },
                        )
                        Spacer(Modifier.height(7.dp))
                        TimeLeft(left, Color.White.copy(alpha = .92f))
                    }
                }
                Spacer(Modifier.height(18.dp))
                MonthCard(month, growth, at)
            }
        }
    }
}

@Composable
private fun MonthCard(month: QuestMonth, growth: QuestGrowth, at: () -> Float) {
    Box(Modifier.fillMaxWidth().padding(horizontal = 16.dp)) {
        PandaPart(
            width = 92.dp, height = 78.dp, left = 10f, top = 3f, wide = 80f,
            pose = PandaPose(gazeX = -1.3f, gazeY = 1.6f),
            modifier = Modifier
                .align(Alignment.TopEnd)
                .offset(x = (-12).dp, y = (-77).dp)
                .graphicsLayer {
                    rotationZ = -5f
                    transformOrigin = TransformOrigin(.5f, .9f)
                },
        )
        QuestLine(
            goal = stringResource(R.string.hsk_course_quests_month_goal).replace("{n}", "${month.goal}"),
            bar = { modifier -> QuestBar(listOf(QuestMate to month.opened), month.goal, modifier) { growth.fraction(at()) } },
            end = {
                QuestMedal(
                    month.month, earned = month.opened >= month.goal,
                    modifier = Modifier.offset(y = 8.dp).size(68.dp).knocked { growth.knock(at()) },
                )
            },
            modifier = Modifier
                .fillMaxWidth()
                .background(PompColors.PaperRaised, RoundedCornerShape(18.dp))
                .padding(start = 16.dp, end = 14.dp, top = 14.dp, bottom = 16.dp)
                .testTag(QUESTS_MONTH_TAG),
        )
        // Its paws hold the edge of the card.
        for (x in listOf(74.dp, 21.dp)) {
            Box(
                Modifier
                    .align(Alignment.TopEnd)
                    .offset(x = -x, y = (-8).dp)
                    .size(21.dp, 17.dp)
                    .background(PandaInk, RoundedCornerShape(topStart = 9.dp, topEnd = 9.dp, bottomStart = 10.dp, bottomEnd = 10.dp)),
            )
        }
    }
}

/** The week: a friend's question, or XP that the learner collects with a friend or with the Panda, and its chest. */
@Composable
private fun ColumnScope.WeekQuest(
    quests: CourseQuests,
    left: Long?,
    growth: QuestGrowth,
    at: () -> Float,
    sending: Boolean,
    onOpenChest: () -> Unit,
    friends: QuestFriendActions,
) {
    val week = quests.week
    val mate = week.mate
    val asks = quests.friends?.invites?.firstOrNull()
    Row(
        Modifier.fillMaxWidth().padding(top = 24.dp, bottom = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            stringResource(if (asks != null || mate != null) R.string.hsk_course_quests_friend_title else R.string.hsk_course_quests_week).uppercase(),
            fontSize = 13.5.sp, letterSpacing = 0.7.sp, fontWeight = FontWeight.Bold,
            color = PompColors.InkSecondary, modifier = Modifier.weight(1f).semantics { heading() },
        )
        TimeLeft(left, PompColors.InkSecondary)
    }
    Row(
        Modifier
            .fillMaxWidth()
            .height(138.dp)
            .clip(RoundedCornerShape(18.dp))
            .background(if (PompColors.IsDark) Color(0xFF0B4C66) else Color(0xFFF9E9C6)),
        horizontalArrangement = Arrangement.spacedBy(18.dp, Alignment.CenterHorizontally),
        verticalAlignment = Alignment.Bottom,
    ) {
        LearnerBust(Modifier.size(112.dp, 120.dp))
        if (asks != null || mate != null) LearnerBust(Modifier.size(112.dp, 120.dp), QuestMate)
        else PandaPart(width = 112.dp, height = 120.dp, left = 8f, top = 0f, wide = 84f)
    }
    Spacer(Modifier.height(16.dp))
    if (asks != null) {
        QuestAsks(asks, enabled = !sending) { friends.answer(asks, it) }
        return
    }
    val waitsFor = sharedWeekWaitsFor(week)
    val opened = week.chest == QuestChestState.OPENED
    val said = stringResource(R.string.hsk_course_quests_opened)
    QuestLine(
        goal = when {
            mate == null -> stringResource(R.string.hsk_course_quests_week_goal).replace("{n}", "${week.goal}")
            week.chest != QuestChestState.LOCKED -> stringResource(R.string.hsk_course_quests_friend_done)
            waitsFor != null -> stringResource(R.string.hsk_course_quests_friend_full)
            else -> stringResource(R.string.hsk_course_quests_friend_goal).replace("{n}", "${week.goal}")
        },
        bar = { modifier -> QuestBar(listOf(QuestMe to week.me, QuestMate to week.other), week.goal, modifier) { growth.fraction(at()) } },
        end = {
            QuestChestArt(
                Modifier.offset(y = 3.dp).size(68.dp, 56.dp).knocked { growth.knock(at()) }.semantics { if (opened) contentDescription = said },
                ready = week.chest == QuestChestState.READY, opened = opened, friend = mate != null,
            )
        },
        modifier = Modifier.testTag(QUESTS_WEEK_TAG),
    )
    Spacer(Modifier.height(12.dp))
    Share(QuestMe, stringResource(R.string.hsk_course_you), week.me)
    if (mate != null) {
        Share(QuestMate, questName(mate.person), mate.xp) { if (mate.person.studiedToday) StudiedToday() }
    } else {
        Share(QuestMate, stringResource(R.string.hsk_course_quests_panda), week.panda) {
            Text(
                stringResource(R.string.hsk_course_quests_pace).replace("{n}", "${week.pace}"),
                fontSize = 13.5.sp, lineHeight = 17.sp, fontWeight = FontWeight.Medium, color = PompColors.InkSecondary,
            )
        }
    }
    if (waitsFor != null) {
        Text(
            if (waitsFor.isEmpty()) stringResource(R.string.hsk_course_quests_friend_your_turn)
            else stringResource(R.string.hsk_course_quests_friend_left).replace("{name}", waitsFor),
            fontSize = 14.5.sp, lineHeight = 21.sp, color = PompColors.InkSecondary, modifier = Modifier.padding(top = 4.dp),
        )
    }
    if (week.chest == QuestChestState.READY) {
        HskDepthButton(
            text = stringResource(R.string.hsk_course_quests_open),
            color = PompColors.Cinnabar,
            onClick = onOpenChest,
            modifier = Modifier.padding(top = 14.dp),
        )
    }
    if (mate?.canNudge == true) {
        QuestButton(
            stringResource(R.string.hsk_course_quests_nudge), friends::askReminder, Modifier.padding(top = 14.dp),
            primary = false, enabled = !sending, art = { QuestBellArt(Modifier.size(26.dp)) },
        )
    }
    val waiting = quests.friends?.waiting
    if (waiting != null) {
        QuestWaits(waiting, enabled = !sending, onCancel = friends::cancelOffer)
    } else if (quests.friends?.canOffer == true) {
        QuestButton(
            stringResource(R.string.hsk_course_quests_friend_start), friends::choosePartner, Modifier.padding(top = 14.dp), enabled = !sending,
            art = { Icon(Icons.Filled.Group, contentDescription = null, tint = PompColors.OnCinnabar, modifier = Modifier.size(20.dp)) },
        )
    }
}

/** What to do, how far it is, and what waits at the end of the bar. */
@Composable
private fun QuestLine(
    goal: String,
    bar: @Composable (Modifier) -> Unit,
    end: @Composable () -> Unit,
    modifier: Modifier = Modifier,
) {
    Box(modifier) {
        Column(Modifier.fillMaxWidth().padding(end = 82.dp)) {
            Text(goal, fontSize = 17.5.sp, lineHeight = 23.sp, fontWeight = FontWeight.SemiBold, color = PompColors.Ink)
            Spacer(Modifier.height(9.dp))
            bar(Modifier.fillMaxWidth())
        }
        Box(Modifier.align(Alignment.BottomEnd)) { end() }
    }
}

/** Shares fill the bar one after another; the number is drawn twice so that it stays readable over both parts. */
@Composable
private fun QuestBar(shares: List<Pair<Color, Int>>, goal: Int, modifier: Modifier = Modifier, filled: () -> Float) {
    val whole = goal.coerceAtLeast(1)
    val sum = shares.sumOf { it.second }.coerceIn(0, whole)
    val fraction = sum / whole.toFloat()
    val text = "$sum / $goal"
    Box(
        modifier
            .height(24.dp)
            .clip(RoundedCornerShape(12.dp))
            .background(PompColors.Divider)
            .semantics(mergeDescendants = true) { progressBarRangeInfo = ProgressBarRangeInfo(sum.toFloat(), 0f..whole.toFloat()) },
        contentAlignment = Alignment.Center,
    ) {
        Text(text, fontSize = steady(14), lineHeight = steady(18), fontWeight = FontWeight.Bold, color = PompColors.Ink)
        Box(
            Modifier
                .fillMaxWidth(fraction)
                .fillMaxHeight()
                .align(Alignment.CenterStart)
                // While it moves, the whole fill is there and only a part of it shows.
                .graphicsLayer {
                    val part = if (fraction <= 0f) 1f else (filled() / fraction).coerceIn(0f, 1f)
                    shape = GenericShape { size, _ ->
                        addRoundRect(RoundRect(0f, 0f, size.width * part, size.height, topRightCornerRadius = CornerRadius(12.dp.toPx()), bottomRightCornerRadius = CornerRadius(12.dp.toPx())))
                    }
                    clip = true
                },
        ) {
            Row(Modifier.fillMaxSize()) {
                var before = 0
                shares.forEachIndexed { index, (color, value) ->
                    val part = value.coerceIn(0, sum - before)
                    before += part
                    if (part > 0) {
                        Box(Modifier.weight(part.toFloat()).fillMaxHeight().background(color)) {
                            Box(
                                Modifier
                                    .fillMaxWidth()
                                    .padding(start = if (index == 0) 9.dp else 2.dp, end = 9.dp, top = 5.dp)
                                    .height(4.dp)
                                    .background(Color.White.copy(alpha = .32f), CircleShape),
                            )
                        }
                    }
                }
            }
        }
        Text(
            text, fontSize = steady(14), lineHeight = steady(18), fontWeight = FontWeight.Bold, color = BarInk,
            modifier = Modifier.fillMaxWidth().clearAndSetSemantics {}.drawWithContent {
                clipRect(right = size.width * fraction) { this@drawWithContent.drawContent() }
            },
            textAlign = TextAlign.Center,
        )
    }
}

/** Text inside a drawn box of a fixed size keeps its size too; large system text would be cut there. */
@Composable
internal fun steady(size: Int) = with(LocalDensity.current) { size.dp.toSp() }

private fun Modifier.knocked(scale: () -> Float) = graphicsLayer {
    scaleX = scale()
    scaleY = scaleX
}

@Composable
private fun Share(color: Color, name: String, xp: Int, note: @Composable () -> Unit = {}) {
    Row(
        Modifier.fillMaxWidth().heightIn(min = 44.dp).semantics(mergeDescendants = true) {},
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box(Modifier.size(14.dp).background(color, CircleShape))
        Column(Modifier.weight(1f)) {
            Text(name, fontSize = 17.sp, fontWeight = FontWeight.SemiBold, color = PompColors.Ink, maxLines = 1, overflow = TextOverflow.Ellipsis)
            note()
        }
        Text("$xp XP", fontSize = 17.sp, fontWeight = FontWeight.Medium, color = PompColors.InkSecondary, maxLines = 1)
    }
}

/** Days, then hours, then minutes; nothing once the time is over. */
@Composable
private fun TimeLeft(millis: Long?, color: Color) {
    if (millis == null || millis <= 0) return
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
        Icon(Icons.Filled.Schedule, contentDescription = null, tint = color, modifier = Modifier.size(17.dp))
        Text(
            questTimeLeft(
                millis,
                days = stringResource(R.string.hsk_course_quests_days),
                hours = stringResource(R.string.hsk_course_quests_hours),
                minutes = stringResource(R.string.hsk_course_quests_minutes),
            ).uppercase(),
            fontSize = 13.5.sp, letterSpacing = 0.4.sp, fontWeight = FontWeight.Bold, color = color,
        )
    }
}

@Composable
private fun Snow(modifier: Modifier) {
    Canvas(modifier) {
        for ((x, y, r) in SNOW) drawCircle(Color.White.copy(alpha = .85f), r.dp.toPx(), Offset(x.dp.toPx(), y.dp.toPx()))
    }
}

/* ---------- small helpers ---------- */

@Composable
private fun questsTitle(month: String) =
    stringResource(R.string.hsk_course_quests_title).replace("{month}", questMonthName(month))

@Composable
internal fun questMonthName(month: String): String {
    val names = stringResource(R.string.hsk_course_quests_months).split('|')
    return names.getOrElse((month.substringAfter('-', "").toIntOrNull() ?: 0) - 1) { "" }
}

/** [days] holds the three Russian forms as `{n} день|дня|дней`; the other languages have one. */
internal fun questTimeLeft(millis: Long, days: String, hours: String, minutes: String): String {
    val whole = millis / MINUTE_MILLIS
    if (whole < 60) return minutes.replace("{n}", "${((millis + MINUTE_MILLIS - 1) / MINUTE_MILLIS).coerceAtLeast(1)}")
    if (whole < DAY_MINUTES) return hours.replace("{n}", "${whole / 60}")
    val count = whole / DAY_MINUTES
    val forms = days.replace("{n}", "$count").split('|')
    val few = count % 10 in 2..4 && count % 100 !in 12..14
    return when {
        forms.size < 3 || (count % 10 == 1L && count % 100 != 11L) -> forms[0]
        else -> "$count ${forms[if (few) 1 else 2]}"
    }
}

/** Both end at the learner's midnight; counted here, because a saved map has an old remainder. */
internal fun QuestWeek.endsAtMillis(zone: ZoneId = LearnerZone.current()): Long? =
    endsAt?.let { runCatching { serverInstant(it).toEpochMilli() }.getOrNull() } ?: runCatching { LocalDate.parse(start).plusDays(7).startMillis(zone) }.getOrNull()

internal fun QuestMonth.endsAtMillis(zone: ZoneId = LearnerZone.current()): Long? =
    runCatching { YearMonth.parse(month).plusMonths(1).atDay(1).startMillis(zone) }.getOrNull()

/** What the second one of the week has: the friend, or the Panda. */
private val QuestWeek.other get() = mate?.xp ?: panda

private fun tomorrowMillis(now: Long, zone: ZoneId = LearnerZone.current()): Long =
    Instant.ofEpochMilli(now).atZone(zone).toLocalDate().plusDays(1).startMillis(zone)

private object NoFriends : QuestFriendActions {
    override fun choosePartner() = Unit
    override fun offer(person: QuestPerson) = Unit
    override fun cancelOffer() = Unit
    override fun answer(invite: QuestInvite, accept: Boolean) = Unit
    override fun askReminder() = Unit
    override fun remind(line: QuestLine) = Unit
    override fun closeQuestSheet() = Unit
    override fun questNoticeShown() = Unit
    override fun questBeganSeen() = Unit
}

private fun LocalDate.startMillis(zone: ZoneId) = atStartOfDay(zone).toInstant().toEpochMilli()

/** White clock and battery over the red band; restored on leave. */
@Composable
private fun LightStatusBarIcons() {
    val view = LocalView.current
    DisposableEffect(view) {
        val window = view.context.authActivity()?.window
        val bars = window?.let { WindowCompat.getInsetsController(it, view) }
        val before = bars?.isAppearanceLightStatusBars
        bars?.isAppearanceLightStatusBars = false
        onDispose { before?.let { bars.isAppearanceLightStatusBars = it } }
    }
}

private val PAGE_WIDTH = 520.dp
private val WINTER = setOf("12", "01", "02")
private val SNOW = listOf(
    Triple(58f, 48f, 2.6f), Triple(70f, 22f, 2f), Triple(52f, 84f, 2.2f), Triple(96f, 12f, 2.6f), Triple(132f, 8f, 1.8f),
    Triple(176f, 26f, 2.6f), Triple(182f, 62f, 2.2f), Triple(168f, 92f, 1.8f), Triple(30f, 64f, 1.6f),
)
private const val MINUTE_MILLIS = 60_000L
private const val DAY_MINUTES = 24 * 60L
private const val TICK_MILLIS = 30_000L
