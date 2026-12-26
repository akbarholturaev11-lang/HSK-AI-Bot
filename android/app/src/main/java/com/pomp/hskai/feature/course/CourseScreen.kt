package com.pomp.hskai.feature.course

import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.wrapContentSize
import androidx.compose.foundation.layout.wrapContentWidth
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bolt
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.LocalFireDepartment
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.LockOpen
import androidx.compose.material.icons.filled.TrackChanges
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.vector.PathParser
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalOptionCard
import com.pomp.hskai.core.design.components.HskModalPrimaryButton
import com.pomp.hskai.core.design.components.HskModalSecondaryButton
import com.pomp.hskai.core.design.components.HskModalTone
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.rememberModalBottomSheetState
import com.pomp.hskai.domain.model.CourseLessonLimit
import com.pomp.hskai.feature.assistant.AssistantModalBottomSheet as ModalBottomSheet
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.activity.compose.ReportDrawnWhen
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.pomp.hskai.R
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskSceneSurface
import com.pomp.hskai.core.design.components.HskSectionTitle
import com.pomp.hskai.core.design.components.HskBrandLoader
import com.pomp.hskai.core.design.components.HskContentSkeleton
import com.pomp.hskai.core.design.components.HskSkeletonBlock
import com.pomp.hskai.core.design.components.Hsk30BooksHeader
import com.pomp.hskai.core.design.components.HskGlassButton
import com.pomp.hskai.core.design.components.HskGlassSurface
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.core.navigation.LocalMainBottomInset
import com.pomp.hskai.data.api.AndroidHintDto
import com.pomp.hskai.feature.assistant.AssistantScreen
import com.pomp.hskai.feature.assistant.courseAssistantContext
import com.pomp.hskai.feature.hint.SectionHint
import com.pomp.hskai.feature.lesson.LessonCharacter
import com.pomp.hskai.feature.lesson.LessonCharacterMood
import com.pomp.hskai.feature.lesson.LessonCharacterReaction
import com.pomp.hskai.feature.lesson.LessonEntryOverlay
import com.pomp.hskai.feature.lesson.LessonCharacterStage
import com.pomp.hskai.core.design.PompTextStyles
import com.pomp.hskai.domain.model.CourseLesson
import com.pomp.hskai.domain.model.CourseMap
import com.pomp.hskai.domain.model.CourseMilestone
import com.pomp.hskai.domain.model.CourseUnit
import com.pomp.hskai.domain.model.LessonAccess
import com.pomp.hskai.domain.model.LessonStatus
import com.pomp.hskai.domain.model.QuestChestState
import com.pomp.hskai.domain.model.QuestDouble
import com.pomp.hskai.domain.model.TodayTask
import com.pomp.hskai.feature.limit.LimitGate
import com.pomp.hskai.feature.limit.SectionLimitOverlay
import com.pomp.hskai.feature.moments.StreakCourseCards
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Native rendering of the Mini App course shell. Mini App is source of truth. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CourseScreen(
    state: CourseUiState,
    limit: LimitGate,
    hints: List<AndroidHintDto> = emptyList(),
    onDismissHint: (String) -> Unit = {},
    onLesson: (CourseLesson) -> Unit,
    /** A lesson not reached yet: the host offers the Mini App's skip test. */
    onLockedLesson: (CourseLesson) -> Unit = {},
    onTodayTask: (TodayTask) -> Unit,
    onOpenChest: () -> Unit,
    onChestRewardConsumed: () -> Unit,
    onUnlockAnimationConsumed: () -> Unit = {},
    onSwitchTrack: (String, String?) -> Unit = { _, _ -> },
    onHsk30PromoShown: () -> Unit = {},
    onDismissHsk30Promo: () -> Unit = {},
    hsk30PromoAllowed: Boolean = true,
    expiryNoticeVisible: Boolean = false,
    onUnlockHsk30: () -> Unit = {},
    /** ALR-30: the recap badge was tapped; the host reopens the year in review or the month's recap. */
    onOpenRecap: (String) -> Unit = {},
    onOpenQuests: () -> Unit = {},
    questsSeen: QuestsSeen = remember { QuestsSeen() },
    onOpenQuestChest: () -> Unit = {},
    /** The streak journey: its window, and a lesson from its card. Nothing opens while it is closed. */
    onOpenStreak: () -> Unit = {},
    onStreakStudy: () -> Unit = {},
    onRetry: () -> Unit,
    onOpenPractice: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    AssistantScreen(courseAssistantContext(state), bottomBar = true)
    val map = state.map
    // NXT-001 3.2: the app is fully drawn at the first useful Course frame — a
    // cached map, or the skeleton of a first-ever open. The activity's
    // FullyDrawnReporter reports once; later frames change nothing.
    ReportDrawnWhen { map != null || state.isLoading }
    var pendingTrackSwitch by remember { mutableStateOf<Pair<String, String?>?>(null) }
    var showCourseChoice by remember { mutableStateOf(false) }
    // The limit window belongs to the map, not to the lesson host: the Mini App
    // answers a spent allowance where the learner tapped, without loading a
    // lesson it already knows it will refuse.
    var limitedLesson by remember(map?.lessonLimit) { mutableStateOf<CourseLesson?>(null) }
    // The same window opened with the crown in the header, where no lesson was refused.
    var limitOpen by remember(map?.lessonLimit) { mutableStateOf(false) }
    val promoAllowed = hsk30PromoAllowed && pendingTrackSwitch == null &&
        limitedLesson == null && !limitOpen && state.chestRewardXp == null &&
        !state.isSwitchingTrack && !state.isOpeningChest
    val hsk30PromoEligible = !state.isStale && map?.hsk30?.promo?.eligible == true
    LaunchedEffect(hsk30PromoEligible, state.isRefreshing, promoAllowed) {
        if (hsk30PromoEligible && !state.isRefreshing && promoAllowed) onHsk30PromoShown()
    }
    Box(modifier = modifier.fillMaxSize()) {
        HskSceneSurface(modifier = Modifier.fillMaxSize()) {
            PullToRefreshBox(
                isRefreshing = state.isRefreshing,
                onRefresh = { if (!state.isRefreshing && !state.isSwitchingTrack && !state.isOpeningChest) onRetry() },
                modifier = Modifier.fillMaxSize().testTag("course-refresh"),
            ) {
                when {
                    state.isLoading && map == null -> CourseMapSkeleton()

                    map == null -> CourseErrorBlock(
                        messageRes = state.error?.messageRes ?: R.string.error_unknown,
                        onRetry = onRetry,
                    )

                    else -> {
                        val rows = remember(map) { map.toRows() }
                        val listState = rememberLazyListState()
                        val viewportHeight = listState.layoutInfo.viewportSize.height
                        val foundationVisible = map.level.equals("hsk1", ignoreCase = true) && map.foundation != null
                        val foundationMustComeFirst = foundationVisible && map.foundation?.mustComeFirst == true
                        // The lost streak and the ten minutes stand above the path, as on the web.
                        val journey = map.progress.streakJourney.takeUnless { foundationMustComeFirst }

                        LaunchedEffect(
                            map.currentLesson?.order,
                            viewportHeight,
                            foundationVisible,
                            foundationMustComeFirst,
                        ) {
                            if (foundationMustComeFirst) {
                                listState.scrollToItem(0)
                                return@LaunchedEffect
                            }
                            val rowIndex = rows.indexOfFirst {
                                it is CourseRow.Path &&
                                    (it.item as? PathItem.Lesson)?.lesson?.isCurrent == true
                            }
                            if (rowIndex >= 0 && viewportHeight > 0) {
                                listState.scrollToItem(
                                    index = rowIndex + (if (journey != null) 1 else 0) + if (foundationVisible) 1 else 0,
                                    scrollOffset = -(viewportHeight * 0.42f).roundToInt(),
                                )
                            }
                        }

                        Column(Modifier.fillMaxSize()) {
                            CourseHeader(
                                map = map,
                                onOpenLimit = { limitOpen = true },
                                hints = hints,
                                onDismissHint = onDismissHint,
                                isSwitchingTrack = state.isSwitchingTrack,
                                onSwitchTrack = { targetTrack, targetLevel ->
                                    pendingTrackSwitch = targetTrack to targetLevel
                                },
                                onOpenCourseChoice = { showCourseChoice = true },
                                onOpenStreak = onOpenStreak.takeIf { map.progress.streakJourney != null },
                            )
                            if (!foundationMustComeFirst) {
                                map.today?.takeIf { it.tasks.isNotEmpty() }?.let { today ->
                                    TodayPlanCard(today = today, onTask = onTodayTask,
                                        modifier = Modifier.testTag(COURSE_TODAY_PLAN_TAG),
                                        chest = map.quests?.chest, onOpenChest = onOpenQuestChest,
                                        doubleXp = map.quests?.double == QuestDouble.READY,
                                        seen = questsSeen.takeIf { map.quests != null })
                                }
                            }
                            if (state.isStale) StaleBanner()

                            // With Quests the map keeps a free column on the left: the tile and the recap badge
                            // stand there and cover no banner, node, label or Panda.
                            val quests = map.quests.takeUnless { foundationMustComeFirst }
                            val screenWidth = LocalConfiguration.current.screenWidthDp.toFloat()
                            val swing = if (quests == null) COURSE_PATH_SWING_DP else courseQuestsSwingDp(screenWidth)
                            Box(Modifier.fillMaxWidth().weight(1f)) {
                            LazyColumn(
                                state = listState,
                                modifier = Modifier.fillMaxSize(),
                                contentPadding = androidx.compose.foundation.layout.PaddingValues(
                                    start = if (quests == null) 0.dp else COURSE_QUESTS_COLUMN_DP.dp,
                                    top = 8.dp,
                                    // The tab bar floats over the list now, so the
                                    // last lesson needs this to clear it.
                                    bottom = 8.dp + LocalMainBottomInset.current,
                                ),
                            ) {
                                if (journey != null) {
                                    item(key = "streak-journey") { StreakCourseCards(journey, onStudy = onStreakStudy) }
                                }
                                if (foundationVisible) {
                                    item {
                                        map.foundation?.let { FoundationEntry(it, cardShell = map.cardShell) }
                                    }
                                }
                                items(rows) { row ->
                                    when (row) {
                                        is CourseRow.Unit -> UnitHeader(row.unit, start = if (quests == null) 16.dp else 8.dp)
                                        is CourseRow.Path -> PathRow(
                                            row = row,
                                            swing = swing,
                                            pandaInset = if (quests == null) 8.dp else if (screenWidth < 360f) 0.dp else 8.dp,
                                            chestReady = map.progress.rewardChest?.ready == true,
                                            isOpeningChest = state.isOpeningChest,
                                            isStale = state.isStale,
                                            skipLimitReached = map.lessonLimit?.blocksNewLesson == true,
                                            unlockedLessonOrder = state.unlockedLessonOrder,
                                            onUnlockAnimationConsumed = onUnlockAnimationConsumed,
                                            onLesson = onLesson,
                                            onLimitedLesson = {
                                                val hsk30 = map.hsk30
                                                if (hsk30?.activeTrack == "hsk30" && !hsk30.access.allowed) {
                                                    onUnlockHsk30()
                                                } else {
                                                    limitedLesson = it
                                                }
                                            },
                                            onLockedLesson = onLockedLesson,
                                            onOpenChest = onOpenChest,
                                        )
                                    }
                                }
                                item { Spacer(Modifier.height(14.dp)) }
                            }
                            quests?.let {
                                val taking = questsTaking(it.month, calm = state.questOpening != null, questsSeen)
                                QuestsTile(
                                    taking = taking,
                                    month = it.month.month,
                                    weekReady = it.week.chest == QuestChestState.READY,
                                    asks = it.friends?.invites.orEmpty(),
                                    onOpen = onOpenQuests,
                                    modifier = Modifier.align(Alignment.TopStart).padding(start = 8.dp, top = 8.dp),
                                )
                            }
                            // ALR-30: the year in review or the month's recap, as a side tile
                            // under the header for its whole window (as on the web).
                            com.pomp.hskai.feature.moments.RecapPlan.badge(map.progress.recapBadge)?.let { badge ->
                                com.pomp.hskai.feature.moments.RecapBadge(
                                    badge = badge,
                                    onOpen = { onOpenRecap(badge.key) },
                                    modifier = Modifier.align(Alignment.TopStart)
                                        // Below the Quests tile, which takes its place.
                                        .padding(start = 8.dp, top = if (quests == null) 54.dp else 102.dp),
                                )
                            }
                            }
                        }
                    }
                }
            }
        }

        if (limitedLesson != null || limitOpen) {
            val offer = map?.lessonLimit?.offer
            SectionLimitOverlay(
                sectionTitle = stringResource(R.string.hsk_common_navigation_course),
                sourceKey = if (offer?.door == "lesson_icon") "course_icon" else "course_limit",
                limit = limit,
                reason = map?.lessonLimit?.limitText
                    ?: stringResource(R.string.limit_lesson_reason),
                // The server says when the allowance reopens; the hour is
                // never worked out here.
                resetAt = map?.lessonLimit?.resetAt,
                onClose = { limitedLesson = null; limitOpen = false },
                offer = offer,
                onPractice = { limitedLesson = null; limitOpen = false; onOpenPractice() },
                onOpened = { limitOpen = false; limitedLesson.also { limitedLesson = null }?.let(onLesson) },
            )
        }

        state.chestRewardXp?.let { reward ->
            RewardChestOverlay(
                rewardXp = reward,
                isFreeze = state.chestRewardIsFreeze,
                onContinue = onChestRewardConsumed,
            )
        }

        val hsk30 = map?.hsk30
        val hsk30Locked = hsk30 != null &&
            hsk30.activeTrack == "hsk30" &&
            hsk30.access.featureEnabled &&
            !hsk30.access.allowed

        // Both use separate native windows. Never mount the locked-book
        // dialog over the ordinary Pro renewal sheet. The map stays locked.
        if (hsk30Locked && hsk30 != null && !state.isSwitchingTrack && !expiryNoticeVisible) {
            Hsk30LockedEntryDialog(
                hsk30 = hsk30,
                onUnlock = onUnlockHsk30,
                onBackToHsk20 = { onSwitchTrack("hsk20", null) },
            )
        }

        if (!hsk30Locked && state.hsk30PromoVisible && hsk30 != null && promoAllowed) {
            Hsk30PromoDialog(
                hsk30 = hsk30,
                onDismiss = onDismissHsk30Promo,
                onContinue = {
                    onDismissHsk30Promo()
                    if (hsk30.hasSavedHsk30) {
                        if (hsk30.access.allowed) onSwitchTrack("hsk30", null)
                        else onUnlockHsk30()
                    } else {
                        pendingTrackSwitch = "hsk30" to null
                    }
                },
            )
        }

        // Covers both the server switch and the confirmed replacement course map.
        // Also shown for free HSK 3.0 entry (no checkout involved).
        if (state.isSwitchingTrack) {
            LessonEntryOverlay(
                alpha = 1f,
                key = "course-track-switch",
                titleRes = R.string.course_track_preparing_title,
                subtitleRes = R.string.course_track_preparing_subtitle,
            )
        }

        if (!hsk30Locked && showCourseChoice && hsk30 != null && !state.isSwitchingTrack) {
            CourseChoiceSheet(
                hsk30 = hsk30,
                currentLevel = map.level,
                onDismiss = { showCourseChoice = false },
                onConfirm = { track, level ->
                    showCourseChoice = false
                    onSwitchTrack(track, level)
                },
                onLocked = {
                    showCourseChoice = false
                    onUnlockHsk30()
                },
            )
        }

        if (!hsk30Locked) {
            pendingTrackSwitch?.let { (targetTrack, targetLevel) ->
                if (targetTrack == "hsk30" && hsk30 != null) {
                    Hsk30LevelChoiceDialog(
                        levels = hsk30.liveLevels,
                        onDismiss = { pendingTrackSwitch = null },
                        onChoose = { level ->
                            pendingTrackSwitch = null
                            if (hsk30.access.allowed) {
                                onSwitchTrack("hsk30", level)
                            } else {
                                // Never send a locked switch that the server will reject.
                                onUnlockHsk30()
                            }
                        },
                    )
                } else {
                    val targetLabel = "HSK 2.0"
                    HskCenteredModal(
                        onDismissRequest = { pendingTrackSwitch = null },
                        title = stringResource(R.string.profile_course_version_confirm_title, targetLabel),
                        subtitle = stringResource(R.string.profile_course_version_confirm_body),
                        icon = Icons.Filled.TrackChanges,
                        tone = HskModalTone.COURSE,
                        centeredHeader = true,
                        footer = {
                            HskModalPrimaryButton(
                                text = stringResource(R.string.hsk_common_action_continue),
                                onClick = {
                                    pendingTrackSwitch = null
                                    onSwitchTrack(targetTrack, targetLevel)
                                },
                            )
                            HskModalSecondaryButton(
                                text = stringResource(R.string.action_cancel),
                                onClick = { pendingTrackSwitch = null },
                            )
                        },
                    )
                }
            }
        }

    }
}

@Composable
internal fun Hsk30BookDialog(
    isNew: Boolean,
    onDismiss: () -> Unit,
    dismissible: Boolean = true,
    onCloseClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val parentContext = androidx.compose.ui.platform.LocalContext.current
    val parentConfiguration = androidx.compose.ui.platform.LocalConfiguration.current
    val parentDensity = LocalDensity.current

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(
            usePlatformDefaultWidth = false,
            dismissOnBackPress = dismissible,
            dismissOnClickOutside = dismissible,
        ),
    ) {
        CompositionLocalProvider(
            androidx.compose.ui.platform.LocalContext provides parentContext,
            androidx.compose.ui.platform.LocalConfiguration provides parentConfiguration,
            LocalDensity provides parentDensity,
        ) {
            BoxWithConstraints(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Surface(
                    modifier = Modifier
                        .padding(horizontal = 16.dp)
                        .widthIn(max = 388.dp)
                        .fillMaxWidth()
                        .heightIn(max = maxHeight * 0.92f),
                    shape = RoundedCornerShape(24.dp),
                    color = PompColors.PaperRaised,
                    border = BorderStroke(1.dp, PompColors.Divider),
                    shadowElevation = 18.dp,
                ) {
                    Box(Modifier.fillMaxWidth()) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .verticalScroll(rememberScrollState())
                                .padding(start = 20.dp, end = 20.dp, top = 20.dp, bottom = 20.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                        ) {
                            Hsk30BooksHeader(isNew = isNew, modifier = Modifier.fillMaxWidth())
                            Spacer(Modifier.height(16.dp))
                            content()
                        }
                        if (onCloseClick != null) {
                            IconButton(
                                onClick = onCloseClick,
                                modifier = Modifier
                                    .align(Alignment.TopEnd)
                                    .padding(top = 8.dp, end = 8.dp)
                                    .size(40.dp),
                            ) {
                                Icon(
                                    imageVector = Icons.Filled.Close,
                                    contentDescription = stringResource(R.string.hsk_common_action_close),
                                    tint = PompColors.InkSecondary,
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
internal fun Hsk30BookTitle(title: String, body: String) {
    Text(
        title,
        modifier = Modifier.testTag("hsk30-book-title"),
        color = PompColors.Ink,
        fontSize = 22.sp,
        lineHeight = 28.sp,
        fontWeight = FontWeight.Bold,
        textAlign = TextAlign.Center,
    )
    Spacer(Modifier.height(8.dp))
    Text(
        body,
        color = PompColors.InkSecondary,
        fontSize = 14.sp,
        lineHeight = 21.sp,
        textAlign = TextAlign.Center,
    )
}

@Composable
internal fun Hsk30BookPrice(price: String) {
    Spacer(Modifier.height(16.dp))
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp),
        color = PompColors.Paper,
        border = BorderStroke(1.dp, PompColors.Divider),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Column(Modifier.weight(1f)) {
                Text(
                    stringResource(R.string.hsk30_access_permanent),
                    color = PompColors.Ink,
                    fontSize = 14.sp,
                    fontWeight = FontWeight.SemiBold,
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    stringResource(R.string.hsk30_access_one_time),
                    color = PompColors.InkSecondary,
                    fontSize = 12.sp,
                )
            }
            Text(
                price,
                color = PompColors.Ink,
                fontSize = if (price.length > 10) 20.sp else 26.sp,
                fontWeight = FontWeight.Bold,
            )
        }
    }
    Spacer(Modifier.height(16.dp))
}

@Composable
internal fun Hsk30BookPrimary(label: String, enabled: Boolean = true, onClick: () -> Unit) {
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
        shape = RoundedCornerShape(14.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = PompColors.Cinnabar,
            contentColor = PompColors.OnCinnabar,
        ),
    ) {
        Text(
            label,
            fontSize = 16.sp,
            lineHeight = 21.sp,
            fontWeight = FontWeight.SemiBold,
            textAlign = TextAlign.Center,
            modifier = Modifier.weight(1f, fill = false),
        )
        Spacer(Modifier.width(12.dp))
        Text("→", fontSize = 23.sp)
    }
}

@Composable
internal fun Hsk30BookSecondary(label: String, onClick: () -> Unit) {
    Spacer(Modifier.height(8.dp))
    HskModalSecondaryButton(
        text = label,
        onClick = onClick,
    )
}

@Composable
private fun Hsk30LockedEntryDialog(
    hsk30: com.pomp.hskai.domain.model.CourseHsk30,
    onUnlock: () -> Unit,
    onBackToHsk20: () -> Unit,
) {
    val paymentAvailable = BuildConfig.EXTERNAL_CHECKOUT_ENABLED &&
        hsk30.paymentEnabled && hsk30.priceTjs > 0 &&
        hsk30.priceDisplay.isNotBlank()
    Hsk30BookDialog(isNew = false, onDismiss = {}, dismissible = false) {
        Hsk30BookTitle(
            title = stringResource(
                when {
                    !BuildConfig.EXTERNAL_CHECKOUT_ENABLED -> R.string.hsk30_play_access_title
                    hsk30.access.paymentRejected -> R.string.hsk30_payment_rejected_title
                    else -> R.string.hsk30_access_required_title
                },
            ),
            body = stringResource(
                if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED && hsk30.access.paymentRejected) R.string.hsk30_payment_rejected_body
                else R.string.hsk30_access_required_body,
            ),
        )
        if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED && hsk30.priceDisplay.isNotBlank()) {
            Hsk30BookPrice(hsk30.priceDisplay)
        } else {
            Spacer(Modifier.height(20.dp))
        }
        if (!paymentAvailable) {
            Text(
                stringResource(if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED) R.string.hsk30_unlock_unavailable else R.string.hsk30_play_access_status),
                color = PompColors.InkSecondary,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(bottom = 12.dp),
            )
        }
        if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED) {
            Hsk30BookPrimary(
                label = stringResource(R.string.hsk30_access_unlock_button),
                enabled = paymentAvailable,
                onClick = onUnlock,
            )
        }
        // On Play this is the only available escape from the mandatory gate:
        // make the return action a visible primary CTA, not muted helper text.
        if (BuildConfig.EXTERNAL_CHECKOUT_ENABLED) {
            Hsk30BookSecondary(stringResource(R.string.hsk30_access_back_hsk20), onBackToHsk20)
        } else {
            Hsk30BookPrimary(
                label = stringResource(R.string.hsk30_access_back_hsk20),
                onClick = onBackToHsk20,
            )
        }
    }
}

@Composable
internal fun Hsk30LevelChoiceDialog(
    levels: List<String>,
    onDismiss: () -> Unit,
    onChoose: (String) -> Unit,
) {
    val selectable = levels
        .filter { Regex("^nhsk[1-3]$").matches(it.lowercase()) }
        .distinct()
    Hsk30BookDialog(isNew = false, onDismiss = onDismiss, onCloseClick = onDismiss) {
        Hsk30BookTitle(
            title = stringResource(R.string.hsk30_level_picker_title),
            body = stringResource(R.string.hsk30_level_picker_body),
        )
        Spacer(Modifier.height(16.dp))
        selectable.forEachIndexed { index, level ->
            val band = Regex("^nhsk([1-3])$").find(level.lowercase())
                ?.groupValues?.getOrNull(1)
                ?: level
            HskModalOptionCard(
                label = "HSK $band",
                onClick = { onChoose(level) },
            )
            if (index < selectable.lastIndex) {
                Spacer(Modifier.height(8.dp))
            }
        }
    }
}

@Composable
private fun Hsk30PromoDialog(
    hsk30: com.pomp.hskai.domain.model.CourseHsk30,
    onDismiss: () -> Unit,
    onContinue: () -> Unit,
) {
    // HSK 3.0 track access can also be free when the admin disables entry payment.
    val hasAccess = hsk30.access.allowed
    Hsk30BookDialog(isNew = false, onDismiss = onDismiss) {
        Hsk30BookTitle(
            title = stringResource(
                when {
                    hasAccess -> R.string.hsk30_promo_switch
                    !BuildConfig.EXTERNAL_CHECKOUT_ENABLED -> R.string.hsk30_play_access_title
                    else -> R.string.hsk30_promo_title
                },
            ),
            body = stringResource(
                if (hasAccess) R.string.hsk30_promo_body_unlocked else R.string.hsk30_access_required_body,
            ),
        )
        if (!hasAccess && BuildConfig.EXTERNAL_CHECKOUT_ENABLED && hsk30.priceDisplay.isNotBlank()) {
            Hsk30BookPrice(hsk30.priceDisplay)
        } else {
            Spacer(Modifier.height(20.dp))
        }
        if (hasAccess || BuildConfig.EXTERNAL_CHECKOUT_ENABLED) {
            Hsk30BookPrimary(stringResource(R.string.hsk30_promo_switch), onClick = onContinue)
        } else {
            Text(stringResource(R.string.hsk30_play_access_status), color = PompColors.InkSecondary)
        }
        Hsk30BookSecondary(stringResource(R.string.hsk30_promo_stay), onDismiss)
    }
}

/**
 * Bottom sheet shared by HSK 2.0 and HSK 3.0. Changing the version
 * preselects its saved band; tapping Confirm with this band sends null so
 * the backend restores its checkpoint instead of creating a new track.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun CourseChoiceSheet(
    hsk30: com.pomp.hskai.domain.model.CourseHsk30,
    currentLevel: String,
    onDismiss: () -> Unit,
    onConfirm: (String, String?) -> Unit,
    onLocked: () -> Unit,
) {
    val activeTrack = if (currentLevel.startsWith("nhsk")) "hsk30" else "hsk20"
    var selectedTrack by remember(activeTrack) { mutableStateOf(activeTrack) }
    fun saved(track: String): String = if (track == "hsk30") {
        hsk30.savedLevelHsk30.takeIf { it in hsk30.liveLevels }
            ?: hsk30.liveLevels.firstOrNull() ?: "nhsk1"
    } else {
        hsk30.savedLevelHsk20.takeIf { it in listOf("hsk1", "hsk2", "hsk3", "hsk4") } ?: "hsk1"
    }
    // The active version opens at its actual band; other versions reopen at their saved band.
    var selectedLevel by remember(activeTrack, currentLevel) { mutableStateOf(currentLevel) }
    val available = if (selectedTrack == "hsk30") {
        hsk30.liveLevels.filter { it in listOf("nhsk1", "nhsk2", "nhsk3") }
    } else listOf("hsk1", "hsk2", "hsk3", "hsk4")
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        modifier = Modifier.testTag("course-choice-sheet"),
        sheetState = sheetState,
        containerColor = PompColors.PaperRaised,
        showAssistant = false,
    ) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState())
                .padding(start = 18.dp, end = 18.dp, bottom = 16.dp),
        ) {
            Text(
                stringResource(R.string.hsk_course_course_picker_title),
                fontSize = 23.sp,
                fontWeight = FontWeight.Bold,
                color = PompColors.Ink,
            )
            Spacer(Modifier.height(18.dp))
            Text(stringResource(R.string.hsk_course_course_picker_version), color = PompColors.InkSecondary, fontSize = 14.sp)
            Spacer(Modifier.height(9.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                listOf("hsk20", "hsk30").forEach { track ->
                    val enabled = track != "hsk30" || (
                        hsk30.access.featureEnabled && hsk30.liveLevels.isNotEmpty()
                    )
                    CourseChoiceOption(
                        title = if (track == "hsk30") "HSK 3.0" else "HSK 2.0",
                        selected = selectedTrack == track,
                        enabled = enabled,
                        modifier = Modifier.weight(1f),
                        onClick = {
                            selectedTrack = track
                            selectedLevel = saved(track)
                        },
                    )
                }
            }
            Spacer(Modifier.height(22.dp))
            Text(stringResource(R.string.hsk_course_course_picker_level), color = PompColors.InkSecondary, fontSize = 14.sp)
            Spacer(Modifier.height(9.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                available.forEach { level ->
                    val label = "HSK " + level.removePrefix(if (selectedTrack == "hsk30") "nhsk" else "hsk")
                    CourseChoiceOption(
                        title = label,
                        selected = level == selectedLevel,
                        enabled = true,
                        compact = true,
                        modifier = Modifier.weight(1f),
                        onClick = { selectedLevel = level },
                    )
                }
            }
            Spacer(Modifier.height(14.dp))
            Text(
                stringResource(R.string.course_choice_note),
                color = PompColors.InkSecondary,
                fontSize = 12.sp,
                lineHeight = 18.sp,
            )
            Spacer(Modifier.height(16.dp))
            Button(
                enabled = selectedLevel in available,
                onClick = {
                    if (selectedTrack == activeTrack && selectedLevel == currentLevel) {
                        onDismiss()
                    } else if (selectedTrack == "hsk30" && !hsk30.access.allowed) {
                        onLocked()
                    } else {
                        onConfirm(
                            selectedTrack,
                            selectedLevel.takeIf { selectedTrack == activeTrack || it != saved(selectedTrack) },
                        )
                    }
                },
                modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = PompColors.Cinnabar,
                    contentColor = PompColors.OnCinnabar,
                ),
                shape = RoundedCornerShape(15.dp),
            ) {
                Text(
                    stringResource(R.string.hsk_course_course_picker_confirm),
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
        }
    }
}

@Composable
private fun CourseChoiceOption(
    title: String,
    selected: Boolean,
    enabled: Boolean,
    modifier: Modifier = Modifier,
    compact: Boolean = false,
    onClick: () -> Unit,
) {
    val border = if (selected) PompColors.Cinnabar else PompColors.Divider
    val background = if (selected) PompColors.CinnabarSoft else PompColors.Paper
    Row(
        modifier = modifier.heightIn(min = if (compact) 46.dp else 54.dp)
            .clip(RoundedCornerShape(if (compact) 12.dp else 15.dp))
            .background(background)
            .border(
                BorderStroke(if (selected) 2.dp else 1.dp, border),
                RoundedCornerShape(if (compact) 12.dp else 15.dp),
            )
            .clickable(enabled = enabled, onClick = onClick)
            .padding(horizontal = if (compact) 2.dp else 7.dp, vertical = if (compact) 9.dp else 12.dp),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            title,
            fontSize = if (compact) 12.sp else 15.sp,
            fontWeight = FontWeight.SemiBold,
            color = if (!enabled) PompColors.InkSecondary else if (selected) PompColors.CinnabarDark else PompColors.Ink,
            maxLines = 1,
        )
        // On a narrow Android device, four HSK level chips must fit in one row.
        // The selected border/color conveys state without consuming chip width.
        if (selected && !compact) {
            Spacer(Modifier.width(5.dp))
            Icon(Icons.Filled.Check, contentDescription = null, modifier = Modifier.size(15.dp), tint = PompColors.CinnabarDark)
        }
    }
}

private fun courseLevelLabel(level: String): String {
    val normalized = level.lowercase().trim()
    val nhsk = Regex("^nhsk([1-3])$").find(normalized)?.groupValues?.get(1)
    if (nhsk != null) return "HSK $nhsk"
    val number = normalized.removePrefix("hsk").toIntOrNull()
    return if (number != null) "HSK $number" else level.uppercase()
}

/**
 * NXT-001 3.3: the first-ever Course open, before any map is cached, shows the
 * map's own frame at once instead of a centred loader. The header placeholder
 * has the real header's padding and 40 dp row (the crown), so the header
 * does not move when the map lands. The rows start 8 dp below it: halfway
 * between where today's plan card and the first unit sit, so the first row
 * moves at most 8 dp whichever comes first.
 */
@Composable
internal fun CourseMapSkeleton(modifier: Modifier = Modifier) {
    Column(modifier.fillMaxSize().testTag(COURSE_SKELETON_TAG)) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = 16.dp, end = 16.dp, top = 14.dp, bottom = 10.dp)
                .heightIn(min = 40.dp)
                .testTag(COURSE_SKELETON_HEADER_TAG),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            HskSkeletonBlock(Modifier.width(96.dp).height(22.dp))
            Spacer(Modifier.weight(1f))
            HskSkeletonBlock(Modifier.width(38.dp).height(14.dp))
            Spacer(Modifier.width(4.dp))
        }
        HskContentSkeleton(
            rows = 5,
            modifier = Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 8.dp),
        )
    }
}

internal const val COURSE_SKELETON_TAG = "course-skeleton"
internal const val COURSE_SKELETON_HEADER_TAG = "course-skeleton-header"
internal const val COURSE_HEADER_TAG = "course-header"
internal const val COURSE_UNIT_HEADER_TAG = "course-unit-header"
internal const val COURSE_TODAY_PLAN_TAG = "course-today-plan"

@Composable
private fun CourseHeader(
    map: CourseMap,
    onOpenLimit: () -> Unit,
    hints: List<AndroidHintDto>,
    onDismissHint: (String) -> Unit,
    isSwitchingTrack: Boolean,
    onSwitchTrack: (String, String?) -> Unit,
    onOpenCourseChoice: () -> Unit,
    onOpenStreak: (() -> Unit)?,
) {
    val hsk30 = map.hsk30
    val activeTrack = hsk30?.activeTrack
        ?: if (map.level.startsWith("nhsk", ignoreCase = true)) "hsk30" else "hsk20"
    val targetTrack = if (activeTrack == "hsk30") "hsk20" else "hsk30"
    val canSwitchTrack = hsk30 != null && (
        targetTrack == "hsk20" ||
            (hsk30.access.featureEnabled && hsk30.liveLevels.isNotEmpty())
        )
    val switchVersionAction = stringResource(R.string.course_switch_version)
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(start = 16.dp, end = 16.dp, top = 14.dp, bottom = 10.dp)
            .heightIn(min = 40.dp)
            .testTag(COURSE_HEADER_TAG),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            HskSectionTitle(
                text = courseLevelLabel(map.level),
                modifier = if (hsk30 != null) {
                    Modifier.testTag("course-level-heading").clickable(
                        enabled = !isSwitchingTrack,
                        role = Role.Button,
                        onClickLabel = switchVersionAction,
                    ) {
                        onOpenCourseChoice()
                    }
                } else Modifier.testTag("course-level-heading"),
            )
        }
        Spacer(Modifier.width(8.dp))
        SectionHint(hints = hints, section = "course", onDismiss = onDismissHint)
        Spacer(Modifier.weight(1f))
        StatChip(
            Icons.Filled.LocalFireDepartment,
            PompColors.CinnabarInk,
            map.progress.streak,
            stringResource(R.string.today_streak),
            key = "streak",
            onClick = onOpenStreak,
        )
        map.lessonLimit?.takeIf { it.icon }?.let { LimitCrown(it, onOpenLimit) }
    }
}

/**
 * The crown in the course header, the native twin of the web `limitIconHtml`: it opens the
 * lesson limit. A build without an offer (Google Play) only says how many lessons are left.
 */
@Composable
private fun LimitCrown(limit: CourseLessonLimit, onOpen: () -> Unit) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val left = limit.remaining ?: 0
    val label = if (left > 0) {
        stringResource(R.string.hsk_course_pro_offer_left).replace("{count}", left.toString())
    } else {
        stringResource(R.string.hsk_course_pro_offer_title)
    }
    val crown = remember { PathParser().parsePathString("M6 12l13 11L32 4l13 19 13-11-5 30H11z").toPath() }
    Box(
        Modifier.padding(start = 4.dp).size(width = 44.dp, height = 40.dp).testTag("course-limit-crown")
            .clip(RoundedCornerShape(12.dp))
            .clickable(role = Role.Button) {
                if (limit.offer != null || left == 0) onOpen()
                else android.widget.Toast.makeText(context, label, android.widget.Toast.LENGTH_SHORT).show()
            }
            .semantics { contentDescription = label },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.size(width = 31.dp, height = 29.dp)) {
            scale(size.width / 64f, size.height / 60f, Offset.Zero) {
                drawPath(crown, Brush.linearGradient(
                    listOf(Color(0xFFF6C945), Color(0xFFE9A916), Color(0xFFE88A1C)), Offset(6f, 4f), Offset(58f, 42f)))
                drawPath(crown, Color(0xFFB9820A), style = Stroke(3f, join = StrokeJoin.Round))
                limitBars(left, limit.limit ?: 0).forEach { (x, width, color) ->
                    drawRoundRect(Color(color), Offset(x, 48f), Size(width, 9f), CornerRadius(4.5f))
                }
            }
        }
    }
}

/**
 * The bars under the crown as (x, width, colour) in its 64 by 60 box, as the web `limitBars`: green is
 * a lesson left today, grey a used one, red means none is left. A long allowance is one bar.
 */
internal fun limitBars(left: Int, limit: Int): List<Triple<Float, Float, Long>> {
    val long = limit > 4
    val count = if (long) 1 else limit.coerceAtLeast(1)
    val width = (49f - 3 * count) / count
    val off = if (left > 0) 0xFFE2D8C5 else 0xFFE04A40
    val bars = List(count) { Triple(9 + it * (width + 3), width, if (!long && it < left) 0xFF2FA06A else off) }
    if (!long || left <= 0) return bars
    return bars + Triple(9f, (46f * left / limit).coerceIn(9f, 46f), 0xFF2FA06A)
}

/** NXT-022: counter timing, the same curve length as the web chips (240 ms + 8 ms a step, 700 ms at most). */
private const val COUNTER_BASE_MS = 240f
private const val COUNTER_PER_STEP_MS = 8f
private const val COUNTER_MAX_MS = 700

/**
 * How long the verified counter counts from [from] to [to], or null when it
 * must not count: the first value, an unchanged value and a drop are shown
 * at once, because only a server-confirmed rise earns motion (NXT-022).
 */
internal fun statCounterMillis(from: Float, to: Int): Int? =
    if (to > from) {
        (COUNTER_BASE_MS + (to - from) * COUNTER_PER_STEP_MS).toInt().coerceAtMost(COUNTER_MAX_MS)
    } else {
        null
    }

@Composable
private fun StatChip(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    tint: Color,
    value: Int,
    label: String,
    key: String,
    onClick: (() -> Unit)? = null,
) {
    // NXT-022 verified counter, like `countVerifiedChips` on the web: when the
    // server-reported total grows (back from a lesson, say), the figure counts
    // up from the last one this chip showed. The first value and any drop are
    // shown at once. Only the drawn number moves; TalkBack reads the final
    // value, and Compose runs the tween instantly at animator scale 0.
    var lastShown by rememberSaveable(key) { mutableStateOf(value) }
    val shown = remember(key) { Animatable(lastShown.toFloat()) }
    LaunchedEffect(key, value) {
        val from = shown.value
        lastShown = value
        val ms = statCounterMillis(from, value)
        if (ms != null) {
            shown.animateTo(value.toFloat(), tween(ms, easing = FastOutSlowInEasing))
        } else {
            shown.snapTo(value.toFloat())
        }
    }
    Row(
        modifier = Modifier
            .then(
                if (onClick != null) Modifier.clip(CircleShape).clickable(role = Role.Button, onClick = onClick)
                    .testTag("course-$key").defaultMinSize(minHeight = 44.dp) else Modifier,
            )
            .padding(horizontal = 4.dp, vertical = 4.dp)
            .semantics { contentDescription = "$label: $value" },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(16.dp))
        Spacer(Modifier.width(5.dp))
        Text(
            Math.round(shown.value).toString(),
            style = MaterialTheme.typography.labelLarge.copy(
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
                letterSpacing = 0.sp,
            ),
            color = tint,
        )
    }
}

@Composable
fun GoalRing(
    dailyXp: Int,
    dailyGoal: Int,
    onClick: () -> Unit,
    size: Dp = 40.dp,
) {
    val goal = dailyGoal.coerceAtLeast(1)
    val fraction = (dailyXp.toFloat() / goal).coerceIn(0f, 1f)
    val complete = fraction >= 1f
    val description = stringResource(R.string.course_goal_progress, dailyXp, goal)
    Box(
        modifier = Modifier
            .size(size)
            .clip(CircleShape)
            .clickable(onClick = onClick)
            .semantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.fillMaxSize()) {
            val stroke = 5.dp.toPx()
            val inset = stroke / 2
            val arcSize = Size(this.size.width - stroke, this.size.height - stroke)
            drawArc(
                PompColors.Divider,
                0f,
                360f,
                false,
                Offset(inset, inset),
                arcSize,
                style = Stroke(stroke),
            )
            if (fraction > 0f) {
                drawArc(
                    if (complete) PompColors.Gold else PompColors.Cinnabar,
                    -90f,
                    360f * fraction,
                    false,
                    Offset(inset, inset),
                    arcSize,
                    style = Stroke(stroke, cap = StrokeCap.Round),
                )
            }
        }
        Icon(
            if (complete) Icons.Filled.Check else Icons.Filled.TrackChanges,
            contentDescription = null,
            tint = if (complete) PompColors.Gold else PompColors.Cinnabar,
            modifier = Modifier.size(size * 0.42f),
        )
    }
}

@Composable
internal fun StaleBanner() {
    Surface(
        color = PompColors.GoldSoft,
        shape = RoundedCornerShape(12.dp),
        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),
    ) {
        Text(
            stringResource(R.string.today_stale),
            style = MaterialTheme.typography.bodyMedium,
            color = PompColors.Ink,
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
        )
    }
}

@Composable
private fun UnitHeader(unit: CourseUnit, start: Dp) {
    val shape = RoundedCornerShape(14.dp)
    val foreground = if (unit.isLocked) PompColors.InkSecondary else PompColors.Paper
    val bannerModifier = Modifier
        .fillMaxWidth()
        .padding(start = start, end = 16.dp, top = 8.dp)
        .testTag(COURSE_UNIT_HEADER_TAG)
        .then(
            if (unit.isLocked) Modifier else Modifier.background(
                brush = Brush.linearGradient(
                    colors = listOf(PompColors.Cinnabar, PompColors.CinnabarDark),
                ),
                shape = shape,
            )
        )
    if (unit.isLocked) {
        HskGlassSurface(
            modifier = bannerModifier,
            shape = shape,
            shadowElevation = 5.dp,
        ) {
            UnitHeaderBody(unit = unit, foreground = foreground)
        }
    } else {
        Surface(
            color = Color.Transparent,
            shape = shape,
            modifier = bannerModifier,
        ) {
            UnitHeaderBody(unit = unit, foreground = foreground)
        }
    }
}

@Composable
private fun UnitHeaderBody(unit: CourseUnit, foreground: Color) {
    Row(
        modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = unit.title.ifBlank { unit.number.toString() },
            style = MaterialTheme.typography.titleMedium.copy(
                fontSize = 15.sp,
                lineHeight = 20.sp,
                fontWeight = FontWeight.SemiBold,
            ),
            color = foreground,
            modifier = Modifier.weight(1f),
            maxLines = 2,
        )
        MiniAppNodeIcon(
            kind = if (unit.isLocked) CourseNodeIconKind.Lock else CourseNodeIconKind.Book2,
            tint = foreground.copy(alpha = 0.85f),
            size = 18.dp,
        )
    }
}

private val NODE_SIZE = 64.dp
private val CURRENT_RING_SIZE = 76.dp

/** Bitta o'lchov — [COURSE_PATH_ROW_HEIGHT_DP] bilan bir xil bo'lishi shart. */
private val PATH_ROW_HEIGHT = COURSE_PATH_ROW_HEIGHT_DP.dp
private val PATH_SWING = COURSE_PATH_SWING_DP.dp

private fun courseNodeLabel(value: String): String =
    if (value.length > 10) value.take(9) + "…" else value

@Composable
private fun PathRow(
    row: CourseRow.Path,
    swing: Float,
    pandaInset: Dp,
    chestReady: Boolean,
    isOpeningChest: Boolean,
    isStale: Boolean,
    skipLimitReached: Boolean,
    unlockedLessonOrder: Int?,
    onUnlockAnimationConsumed: () -> Unit,
    onLesson: (CourseLesson) -> Unit,
    /** A lesson the spent daily allowance is holding shut. */
    onLimitedLesson: (CourseLesson) -> Unit,
    /** A lesson not reached yet — the Mini App offers a skip test here. */
    onLockedLesson: (CourseLesson) -> Unit,
    onOpenChest: () -> Unit,
) {
    val offsetX = coursePathOffsetDp(row.unitIndex, row.nodeIndex, swing).dp
    val pandaPrompts = stringArrayResource(R.array.course_panda_prompts)
    val pandaPrompt = row.pandaPromptIndex?.let { pandaPrompts[it % pandaPrompts.size] }
    val chestDescription = stringResource(R.string.course_chest_cd)

    Box(
        modifier = Modifier.fillMaxWidth().height(PATH_ROW_HEIGHT),
        // TopCenter, Center EMAS. Tugun qatorning tepasida turishi shart:
        // yo'lakcha uning markazini qatorning tepasidan 38dp pastda deb
        // hisoblaydi, va ustun markazlashtirilsa tugun yuqoriga surilib
        // yo'lakcha uning yonidan o'tib ketadi.
        contentAlignment = Alignment.TopCenter,
    ) {
        if (row.nodeCount >= 2) PathTrailSlice(row, swing)

        if (pandaPrompt != null) {
            val onLeft = offsetX.value >= 0f
            PathPanda(
                text = pandaPrompt,
                leftBubble = onLeft,
                animationDelayMillis = (row.nodeIndex % 4) * 400,
                modifier = Modifier
                    .align(if (onLeft) Alignment.CenterStart else Alignment.CenterEnd)
                    .padding(start = if (onLeft) pandaInset else 0.dp, end = if (onLeft) 0.dp else pandaInset),
            )
        }

        Column(
            // Tugun markazi `COURSE_NODE_CENTER_DP` ga to'g'ri keladi,
            // shuning uchun yo'lakcha aynan shu nuqtadan o'tadi.
            modifier = Modifier.offset(x = offsetX, y = COURSE_NODE_TOP_GAP_DP.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(modifier = Modifier.size(CURRENT_RING_SIZE), contentAlignment = Alignment.Center) {
                when (val item = row.item) {
                    is PathItem.Lesson -> {
                        val lesson = item.lesson
                        // Every node answers a tap, the way the Mini App's
                        // `openLessonSheet` does. Which answer depends on why
                        // the lesson is shut: a spent allowance opens the limit
                        // window, a lesson not reached yet offers the skip
                        // test. A node that silently does nothing reads as a
                        // broken app, which is what it was.
                        val canSkip = lesson.canOfferSkipTest && !skipLimitReached
                        val lessonDescription = if (canSkip) stringResource(R.string.skip_test_tag) else lesson.stateLabel()
                        Box(
                            modifier = Modifier
                                .size(CURRENT_RING_SIZE)
                                .clickable(enabled = lesson.access != LessonAccess.NotReached || lesson.canOfferSkipTest) {
                                    when (lesson.access) {
                                        LessonAccess.Open,
                                        LessonAccess.HalfPreview,
                                        -> onLesson(lesson)
                                        // Progress styling and access are
                                        // independent: current still pulses,
                                        // while a spent allowance opens this window.
                                        LessonAccess.PremiumLocked -> onLimitedLesson(lesson)
                                        LessonAccess.NotReached -> if (lesson.canOfferSkipTest) {
                                            if (skipLimitReached) onLimitedLesson(lesson) else onLockedLesson(lesson)
                                        } else Unit
                                    }
                                }
                                .semantics { contentDescription = lessonDescription },
                            contentAlignment = Alignment.Center,
                        ) {
                            UnlockingLessonNode(
                                lesson = lesson,
                                active = unlockedLessonOrder == lesson.order,
                                canSkip = canSkip,
                                onFinished = onUnlockAnimationConsumed,
                            )
                        }
                    }

                    PathItem.Chest -> {
                        val clickable = chestReady && !isStale && !isOpeningChest
                        Box(
                            modifier = Modifier
                                .size(CURRENT_RING_SIZE)
                                .then(if (clickable) Modifier.clickable(onClick = onOpenChest) else Modifier)
                                .semantics { contentDescription = chestDescription },
                            contentAlignment = Alignment.Center,
                        ) {
                            ChestNodeFace(isOpeningChest)
                        }
                    }

                    is PathItem.Boss -> BossNodeFace()
                }
            }

            when (val item = row.item) {
                is PathItem.Lesson -> {
                    val lesson = item.lesson
                    Text(
                        text = courseNodeLabel(lesson.hanziPreview),
                        style = MaterialTheme.typography.labelMedium
                            .copy(fontSize = 12.sp, lineHeight = 15.sp),
                        color = if (lesson.status == LessonStatus.LOCKED) {
                            PompColors.InkDisabled
                        } else {
                            PompColors.InkSecondary
                        },
                        fontWeight = FontWeight.Medium,
                        maxLines = 1,
                        textAlign = TextAlign.Center,
                    )
                    Text(
                        text = if (lesson.isCheckpoint) {
                            stringResource(R.string.hsk_course_part_sections_r)
                        } else {
                            stringResource(R.string.course_part_label, lesson.part)
                        },
                        style = MaterialTheme.typography.labelSmall
                            .copy(fontSize = 10.sp, lineHeight = 13.sp),
                        color = PompColors.InkDisabled,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1,
                    )
                }

                PathItem.Chest -> Unit
                is PathItem.Boss -> Text(
                    text = item.milestone.title.substringBefore(' ').ifBlank { item.milestone.title },
                    style = MaterialTheme.typography.labelMedium
                        .copy(fontSize = 12.sp, lineHeight = 15.sp),
                    color = PompColors.InkDisabled,
                    fontWeight = FontWeight.Medium,
                    maxLines = 1,
                )
            }
        }
    }
}

/**
 * Bu qatorga to'g'ri keladigan yo'lakcha bo'lagi.
 *
 * Qo'shnilarning gorizontal siljishi shu yerda hisoblanadi — chiziq
 * tugunlarni bog'lashi uchun u ularning joylashuvidan chiqishi kerak, aks
 * holda ikkalasi mustaqil ravishda "taxminan" bir joyga chiziladi.
 */
@Composable
private fun PathTrailSlice(row: CourseRow.Path, swing: Float) {
    val previousX = if (row.nodeIndex > 0) {
        coursePathOffsetDp(row.unitIndex, row.nodeIndex - 1, swing)
    } else {
        null
    }
    val nextX = if (row.nodeIndex < row.nodeCount - 1) {
        coursePathOffsetDp(row.unitIndex, row.nodeIndex + 1, swing)
    } else {
        null
    }
    Box(modifier = Modifier.fillMaxSize().clipToBounds()) {
        ContinuousCourseTrail(
            previousXDp = previousX,
            currentXDp = coursePathOffsetDp(row.unitIndex, row.nodeIndex, swing),
            nextXDp = nextX,
            modifier = Modifier.fillMaxSize(),
        )
    }
}

@Composable
private fun UnlockingLessonNode(
    lesson: CourseLesson,
    active: Boolean,
    canSkip: Boolean,
    onFinished: () -> Unit,
) {
    if (!active) {
        LessonNodeFace(lesson, canSkip)
        return
    }

    val haptics = LocalHapticFeedback.current
    val density = LocalDensity.current
    val nodeScale = remember(lesson.order) { Animatable(.78f) }
    val ringScale = remember(lesson.order) { Animatable(.60f) }
    val ringAlpha = remember(lesson.order) { Animatable(0f) }
    val lockScale = remember(lesson.order) { Animatable(.45f) }
    val lockAlpha = remember(lesson.order) { Animatable(0f) }
    val lockY = remember(lesson.order) { Animatable(0f) }

    LaunchedEffect(lesson.order) {
        delay(260)
        haptics.performHapticFeedback(HapticFeedbackType.LongPress)
        coroutineScope {
            launch {
                nodeScale.animateTo(
                    1f,
                    keyframes {
                        durationMillis = 1050
                        .78f at 0
                        1.18f at 368
                        .96f at 651
                        1f at 1050
                    },
                )
            }
            launch {
                ringAlpha.animateTo(
                    0f,
                    keyframes {
                        durationMillis = 1100
                        0f at 0
                        1f at 330
                        0f at 1100
                    },
                )
            }
            launch {
                ringScale.animateTo(
                    1.65f,
                    keyframes {
                        durationMillis = 1100
                        .60f at 0
                        .88f at 330
                        1.65f at 1100
                    },
                )
            }
            launch {
                lockAlpha.animateTo(
                    0f,
                    keyframes {
                        durationMillis = 900
                        0f at 0
                        1f at 342
                        1f at 702
                        0f at 900
                    },
                )
            }
            launch {
                lockScale.animateTo(
                    .82f,
                    keyframes {
                        durationMillis = 900
                        .45f at 0
                        1.14f at 342
                        .98f at 702
                        .82f at 900
                    },
                )
            }
            launch {
                lockY.animateTo(
                    -36f,
                    keyframes {
                        durationMillis = 900
                        0f at 0
                        -10f at 342
                        -22f at 702
                        -36f at 900
                    },
                )
            }
        }
        onFinished()
    }

    Box(modifier = Modifier.size(CURRENT_RING_SIZE), contentAlignment = Alignment.Center) {
        Canvas(
            modifier = Modifier
                .size(NODE_SIZE + 16.dp)
                .graphicsLayer {
                    scaleX = ringScale.value
                    scaleY = ringScale.value
                    alpha = ringAlpha.value
                },
        ) {
            drawCircle(
                color = PompColors.Gold,
                radius = size.minDimension / 2f,
                style = Stroke(width = 3.dp.toPx()),
            )
        }
        Box(
            modifier = Modifier.graphicsLayer {
                scaleX = nodeScale.value
                scaleY = nodeScale.value
            },
        ) {
            LessonNodeFace(lesson, canSkip)
        }
        Surface(
            shape = CircleShape,
            color = PompColors.Gold,
            modifier = Modifier
                .size(42.dp)
                .graphicsLayer {
                    alpha = lockAlpha.value
                    scaleX = lockScale.value
                    scaleY = lockScale.value
                    translationY = with(density) { lockY.value.dp.toPx() }
                    rotationZ = -16f * (1f - lockAlpha.value)
                },
        ) {
            Box(contentAlignment = Alignment.Center) {
                Icon(
                    imageVector = Icons.Filled.LockOpen,
                    contentDescription = null,
                    tint = Color(0xFF3A2C08),
                    modifier = Modifier.size(21.dp),
                )
            }
        }
        LessonCharacterStage(
            character = LessonCharacter.Dragon,
            mood = LessonCharacterMood.Celebrate,
            reaction = LessonCharacterReaction.Celebrate,
            reactionKey = lesson.order,
            modifier = Modifier
                .size(76.dp)
                .offset(x = 70.dp, y = (-4).dp),
        )
    }
}

@Composable
private fun LessonNodeFace(lesson: CourseLesson, canSkip: Boolean) {
    val current = lesson.isCurrent
    val checkpoint = lesson.isCheckpoint
    val (background, depth, content, contentColor, border) = when {
        lesson.status == LessonStatus.DONE -> NodeStyle(
            PompColors.Jade,
            PompColors.DoneDepth,
            NodeContent.Done,
            PompColors.Paper,
            null,
        )
        current -> NodeStyle(
            PompColors.Cinnabar,
            PompColors.CinnabarDark,
            if (checkpoint) NodeContent.Checkpoint else NodeContent.Glyph,
            PompColors.OnCinnabar,
            null,
        )
        canSkip -> NodeStyle(
            PompColors.GoldSoft,
            PompColors.LockedDepth,
            NodeContent.SkipTest,
            PompColors.GoldInk,
            BorderStroke(2.dp, PompColors.Gold),
        )
        lesson.access.isPremiumLocked || lesson.access == LessonAccess.NotReached -> NodeStyle(
            PompColors.Divider,
            PompColors.LockedDepth,
            if (checkpoint) NodeContent.Checkpoint else NodeContent.Locked,
            PompColors.InkDisabled,
            null,
        )
        checkpoint -> NodeStyle(
            PompColors.CinnabarSoft,
            PompColors.BossDepth,
            NodeContent.Checkpoint,
            PompColors.Cinnabar,
            BorderStroke(2.dp, PompColors.Cinnabar),
        )
        else -> NodeStyle(
            PompColors.Cinnabar,
            PompColors.CinnabarDark,
            NodeContent.Glyph,
            PompColors.OnCinnabar,
            null,
        )
    }

    Box(modifier = Modifier.size(CURRENT_RING_SIZE), contentAlignment = Alignment.Center) {
        if (current) {
            Surface(
                color = Color.Transparent,
                shape = CircleShape,
                border = BorderStroke(2.dp, PompColors.CinnabarInk.copy(alpha = 0.48f)),
                modifier = Modifier.size(NODE_SIZE + 10.dp),
            ) {}
        }
        Box(Modifier.size(NODE_SIZE).offset(y = 4.dp).background(depth, CircleShape))
        Surface(
            color = background,
            shape = CircleShape,
            border = border,
            modifier = Modifier.size(NODE_SIZE),
        ) {
            Box(contentAlignment = Alignment.Center) {
                when (content) {
                    NodeContent.Done -> MiniAppLessonNodeIcon(
                        kind = CourseNodeIconKind.Check,
                        tint = contentColor,
                    )
                    NodeContent.Locked -> MiniAppLessonNodeIcon(
                        kind = CourseNodeIconKind.Lock,
                        tint = contentColor,
                    )
                    NodeContent.SkipTest -> Icon(
                        imageVector = Icons.Filled.LockOpen,
                        contentDescription = null,
                        tint = contentColor,
                        modifier = Modifier.size(22.dp),
                    )
                    NodeContent.Checkpoint -> MiniAppLessonNodeIcon(
                        kind = CourseNodeIconKind.Flag,
                        tint = contentColor,
                    )
                    NodeContent.Glyph -> Text(
                        text = "学",
                        style = PompTextStyles.hanziSmall.copy(fontSize = 19.sp),
                        color = contentColor,
                    )
                }
            }
        }
    }
}

@Composable
private fun ChestNodeFace(opening: Boolean) {
    Box(modifier = Modifier.size(CURRENT_RING_SIZE), contentAlignment = Alignment.Center) {
        Box(
            Modifier
                .size(NODE_SIZE)
                .offset(y = 4.dp)
                .background(PompColors.ChestDepth, CircleShape),
        )
        Surface(
            color = PompColors.GoldSoft,
            shape = CircleShape,
            border = BorderStroke(2.dp, PompColors.Gold),
            modifier = Modifier.size(NODE_SIZE),
        ) {
            Box(contentAlignment = Alignment.Center) {
                if (opening) {
                    HskBrandLoader(compact = true)
                } else {
                    MiniAppLessonNodeIcon(
                        kind = CourseNodeIconKind.Gift,
                        tint = PompColors.Gold,
                    )
                }
            }
        }
    }
}

@Composable
private fun BossNodeFace() {
    Box(modifier = Modifier.size(CURRENT_RING_SIZE), contentAlignment = Alignment.Center) {
        Box(
            Modifier
                .size(NODE_SIZE)
                .offset(y = 4.dp)
                .background(PompColors.BossDepth, CircleShape),
        )
        Surface(
            color = PompColors.CinnabarSoft,
            shape = CircleShape,
            border = BorderStroke(2.dp, PompColors.Cinnabar),
            modifier = Modifier.size(NODE_SIZE),
        ) {
            Box(contentAlignment = Alignment.Center) {
                MiniAppLessonNodeIcon(
                    kind = CourseNodeIconKind.Star,
                    tint = PompColors.Cinnabar,
                )
            }
        }
    }
}

@Composable
private fun ChestGlyph(modifier: Modifier = Modifier) {
    Canvas(modifier) {
        val stroke = 2.dp.toPx()
        drawRoundRect(
            color = PompColors.Gold,
            topLeft = Offset(size.width * 0.08f, size.height * 0.30f),
            size = Size(size.width * 0.84f, size.height * 0.58f),
            cornerRadius = androidx.compose.ui.geometry.CornerRadius(5.dp.toPx()),
            style = Stroke(stroke),
        )
        drawRoundRect(
            color = PompColors.Gold,
            topLeft = Offset(size.width * 0.12f, size.height * 0.18f),
            size = Size(size.width * 0.76f, size.height * 0.28f),
            cornerRadius = androidx.compose.ui.geometry.CornerRadius(5.dp.toPx()),
            style = Stroke(stroke),
        )
        drawLine(
            color = PompColors.Gold,
            start = Offset(size.width * 0.50f, size.height * 0.32f),
            end = Offset(size.width * 0.50f, size.height * 0.84f),
            strokeWidth = stroke,
        )
        drawCircle(
            color = PompColors.Gold,
            radius = 2.5.dp.toPx(),
            center = Offset(size.width * 0.50f, size.height * 0.58f),
        )
    }
}

@Composable
internal fun PathPanda(
    text: String,
    leftBubble: Boolean,
    animationDelayMillis: Int,
    modifier: Modifier = Modifier,
) {
    val bubbleFill = if (PompColors.IsDark) {
        PompColors.PaperRaised.copy(alpha = 0.88f)
    } else {
        Color.White.copy(alpha = 0.72f)
    }
    Box(modifier = modifier.size(72.dp), contentAlignment = Alignment.Center) {
        CoursePandaMascot(
            modifier = Modifier.size(72.dp),
            animationDelayMillis = animationDelayMillis,
        )
        Box(
            modifier = Modifier
                .align(if (leftBubble) Alignment.TopStart else Alignment.TopEnd)
                .offset(y = (-28).dp)
                // The line is as wide as its words, not as the Panda under it.
                .wrapContentWidth(if (leftBubble) Alignment.Start else Alignment.End, unbounded = true),
        ) {
            HskGlassSurface(
                shape = RoundedCornerShape(14.dp),
                shadowElevation = 4.dp,
            ) {
                Text(
                    text = text,
                    style = MaterialTheme.typography.labelSmall.copy(
                        fontSize = 11.sp,
                        lineHeight = 11.sp,
                        fontWeight = FontWeight.Medium,
                    ),
                    color = PompColors.Ink,
                    modifier = Modifier.padding(horizontal = 11.dp, vertical = 6.dp),
                    maxLines = 1,
                )
            }
            Canvas(
                modifier = Modifier
                    .size(8.dp)
                    .align(if (leftBubble) Alignment.BottomStart else Alignment.BottomEnd)
                    .offset(
                        x = if (leftBubble) 20.dp else (-20).dp,
                        y = 4.dp,
                    ),
            ) {
                val path = Path().apply {
                    moveTo(size.width / 2f, size.height)
                    lineTo(0f, size.height / 2f)
                    lineTo(size.width / 2f, 0f)
                    lineTo(size.width, size.height / 2f)
                    close()
                }
                drawPath(path, color = bubbleFill)
                drawLine(
                    PompColors.Divider,
                    Offset(size.width / 2f, size.height),
                    Offset(size.width, size.height / 2f),
                    strokeWidth = 1.dp.toPx(),
                )
                drawLine(
                    PompColors.Divider,
                    Offset(size.width, size.height / 2f),
                    Offset(size.width / 2f, 0f),
                    strokeWidth = 1.dp.toPx(),
                )
            }
        }
    }
}

@Composable
private fun RewardChestOverlay(rewardXp: Int, isFreeze: Boolean, onContinue: () -> Unit) {
    Surface(
        color = PompColors.Overlay.copy(alpha = 0.56f),
        modifier = Modifier.fillMaxSize(),
    ) {
        Box(contentAlignment = Alignment.Center) {
            HskGlassSurface(
                modifier = Modifier.fillMaxWidth().padding(horizontal = 28.dp),
                shape = RoundedCornerShape(22.dp),
                shadowElevation = 16.dp,
            ) {
                Column(
                    modifier = Modifier.padding(horizontal = 22.dp, vertical = 24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    CoursePandaMascot(mood = PandaMood.Celebrate, modifier = Modifier.size(104.dp))
                    Spacer(Modifier.height(6.dp))
                    ChestGlyph(Modifier.size(58.dp))
                    Spacer(Modifier.height(12.dp))
                    Text(
                        text = if (isFreeze) {
                            // ALR-10: the path chest's freeze, while the reserve has room.
                            stringResource(R.string.moments_freeze_earned)
                        } else {
                            stringResource(R.string.course_chest_reward, rewardXp)
                        },
                        style = MaterialTheme.typography.headlineSmall,
                        color = PompColors.Gold,
                        fontWeight = FontWeight.Bold,
                    )
                    Spacer(Modifier.height(18.dp))
                    HskPrimaryButton(
                        text = stringResource(R.string.hsk_common_action_continue),
                        onClick = onContinue,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
        }
    }
}

@Composable
private fun CourseErrorBlock(messageRes: Int, onRetry: () -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            stringResource(messageRes),
            style = MaterialTheme.typography.bodyLarge,
            color = PompColors.InkSecondary,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(16.dp))
        HskGlassButton(
            text = stringResource(R.string.hsk_course_lesson_flow_retry),
            onClick = onRetry,
        )
    }
}

@Composable
private fun CourseLesson.stateLabel(): String = when (access) {
    LessonAccess.Open -> stringResource(R.string.course_part_label, part)
    LessonAccess.HalfPreview -> stringResource(R.string.today_reason_preview)
    LessonAccess.PremiumLocked -> stringResource(R.string.today_reason_premium)
    LessonAccess.NotReached -> stringResource(R.string.today_reason_not_reached)
}

private data class NodeStyle(
    val background: Color,
    val depth: Color,
    val content: NodeContent,
    val contentColor: Color,
    val border: BorderStroke?,
)

private enum class NodeContent { Done, Locked, SkipTest, Checkpoint, Glyph }

private sealed interface PathItem {
    data class Lesson(val lesson: CourseLesson) : PathItem
    data object Chest : PathItem
    data class Boss(val milestone: CourseMilestone) : PathItem
}

private sealed interface CourseRow {
    data class Unit(val unit: CourseUnit) : CourseRow
    data class Path(
        val item: PathItem,
        val unitIndex: Int,
        val nodeIndex: Int,
        val previousNodeIndex: Int?,
        val pandaPromptIndex: Int?,
        val nodeCount: Int,
    ) : CourseRow
}

private fun CourseMap.toRows(): List<CourseRow> = buildList {
    var mascotCount = 0
    units.forEachIndexed { unitIndex, unit ->
        add(CourseRow.Unit(unit))
        val nodes = unit.lessons
            .map { lesson -> PathItem.Lesson(lesson) as PathItem }
            .toMutableList()
        if (!unit.isLocked && unit.milestone != null) {
            nodes.add(minOf(3, nodes.size), PathItem.Chest)
            nodes.add(PathItem.Boss(unit.milestone))
        }
        nodes.forEachIndexed { nodeIndex, item ->
            val pandaPrompt = if (
                item is PathItem.Lesson &&
                !item.lesson.isCurrent &&
                nodeIndex % 5 == 2
            ) {
                mascotCount++ % 4
            } else {
                null
            }
            add(
                CourseRow.Path(
                    item = item,
                    unitIndex = unitIndex,
                    nodeIndex = nodeIndex,
                    previousNodeIndex = if (nodeIndex > 0) nodeIndex - 1 else null,
                    pandaPromptIndex = pandaPrompt,
                    nodeCount = nodes.size,
                )
            )
        }
    }
}
