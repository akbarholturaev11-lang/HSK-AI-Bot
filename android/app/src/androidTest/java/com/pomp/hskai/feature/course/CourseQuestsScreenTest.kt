package com.pomp.hskai.feature.course

import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.CourseLessonDto
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseQuestsDto
import com.pomp.hskai.data.api.CourseTodayDto
import com.pomp.hskai.data.api.CourseTodayTaskDto
import com.pomp.hskai.data.api.CourseUnitDto
import com.pomp.hskai.data.api.CourseUserDto
import com.pomp.hskai.data.api.LocalizedText
import com.pomp.hskai.data.api.QuestChestDto
import com.pomp.hskai.data.api.QuestMonthDto
import com.pomp.hskai.data.api.QuestWeekDto
import com.pomp.hskai.data.repository.CourseMapSnapshot
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.feature.assistant.AssistantBinding
import com.pomp.hskai.feature.assistant.LocalAssistant
import com.pomp.hskai.feature.assistant.ScreenRegistry
import com.pomp.hskai.feature.limit.LimitGate
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Quests on the real Course screen: the chest inside the plan card, the way to
 * the page beside the path, the page itself and the opened chest. Without the
 * server's `quests` block the Course is the one before Quests.
 */
@RunWith(AndroidJUnit4::class)
class CourseQuestsScreenTest {
    @get:Rule val compose = createComposeRule()
    private val context get() = InstrumentationRegistry.getInstrumentation().targetContext

    private fun quests(chest: String? = null, week: String = "locked", yesterday: Boolean = false) = CourseQuestsDto(
        localDay = "2026-12-22",
        chest = chest?.let { QuestChestDto(day = "2026-12-22", chest = it, yesterday = yesterday) },
        week = QuestWeekDto(start = "2026-12-21", goal = 390, me = 165, panda = 100, pace = 20, chest = week),
        month = QuestMonthDto(month = "2026-12", opened = 12, goal = 20),
    )

    private fun state(quests: CourseQuestsDto?, done: Int = 1) = CourseUiState(
        isLoading = false,
        snapshot = CourseMapSnapshot(CourseMapper.toDomain(CourseMapDto(
            ok = true, level = "hsk1", user = CourseUserDto(language = "uz"), quests = quests,
            today = CourseTodayDto(goalXp = 50, doneXp = 20, total = 2, done = done, complete = done == 2, tasks = listOf(
                CourseTodayTaskDto(type = "lesson", ref = "1", done = done > 0),
                CourseTodayTaskDto(type = "review", done = done > 1),
            )),
            units = listOf(CourseUnitDto(
                number = 1, title = LocalizedText(uz = "Salomlashish"),
                lessons = (1..6).map {
                    CourseLessonDto(order = it, sourceLesson = 1, part = it, partCount = 6,
                        status = if (it == 1) "current" else "locked", completionAllowed = it == 1, hanzi = "你好", pinyin = "nǐ hǎo")
                },
            )),
        )), isStale = false, fetchedAtMillis = 1L),
    )

    private val shown = mutableStateOf(CourseUiState())
    private val pages = mutableIntStateOf(0)
    private val chests = mutableIntStateOf(0)
    private val tasks = mutableIntStateOf(0)

    @Composable
    private fun Course() {
        val app = context.applicationContext as HskAiApplication
        CompositionLocalProvider(LocalAssistant provides AssistantBinding(ScreenRegistry(), app.assistant, {}, { _, _ -> })) {
            PompHskAiTheme {
                CourseScreen(
                    state = shown.value, dailyGoal = 50, limit = LimitGate(),
                    onLesson = {}, onTodayTask = { tasks.intValue++ }, onOpenGoal = {}, onOpenChest = {},
                    onChestRewardConsumed = {}, onRetry = {},
                    onOpenQuests = { pages.intValue++ }, onOpenQuestChest = { chests.intValue++ },
                )
            }
        }
    }

    private fun text(id: Int) = compose.onNodeWithText(context.getString(id))

    /** The open lesson, the first node of the path. */
    private fun lessonCentre(): Float =
        compose.onNodeWithContentDescription(context.getString(R.string.course_part_label, 1), useUnmergedTree = true)
            .fetchSemanticsNode().boundsInRoot.center.x

    @Test fun withoutQuestsTheCourseIsTheOneBeforeThem() {
        shown.value = state(quests = null)
        compose.setContent { Course() }
        val width = compose.onAllNodes(isRoot()).fetchSemanticsNodes().first().boundsInRoot.width
        assertEquals("the path stays in the middle", width / 2, lessonCentre(), 2f)
        for (tag in listOf(QUESTS_TILE_TAG, PLAN_CHEST_TAG, PLAN_CHEST_BUTTON_TAG)) {
            compose.onAllNodesWithTag(tag, useUnmergedTree = true).assertCountEquals(0)
        }
        text(R.string.today_plan_go).assertIsDisplayed().performClick()
        assertEquals(1, tasks.intValue)

        shown.value = state(quests = null, done = 2)
        compose.waitForIdle()
        compose.onAllNodesWithTag(PLAN_CHEST_BUTTON_TAG).assertCountEquals(0)
    }

    @Test fun theTileStandsBesideThePathAndOpensThePage() {
        shown.value = state(quests())
        compose.setContent { Course() }
        val tile = compose.onNodeWithTag(QUESTS_TILE_TAG).assertIsDisplayed().fetchSemanticsNode().boundsInRoot
        val other = SemanticsMatcher("anything with words or a press") { node ->
            node.config.contains(SemanticsActions.OnClick) || node.config.contains(SemanticsProperties.Text) ||
                node.config.contains(SemanticsProperties.ContentDescription)
        } and !hasTestTag(QUESTS_TILE_TAG) and !hasAnyAncestor(hasTestTag(QUESTS_TILE_TAG))
        val covered: List<Rect> = compose.onAllNodes(other, useUnmergedTree = true).fetchSemanticsNodes().map { it.boundsInRoot }
        assertFalse("something of the map lies under the tile", covered.any { !it.isEmpty && it.overlaps(tile) })
        compose.onNodeWithTag(QUESTS_TILE_TAG).performClick()
        assertEquals(1, pages.intValue)
    }

    @Test fun aReadyChestIsTheOnlyMainActionOfTheCard() {
        shown.value = state(quests(chest = "first"))
        compose.setContent { Course() }
        compose.onAllNodesWithText(context.getString(R.string.today_plan_go)).assertCountEquals(0)
        compose.onNodeWithTag(PLAN_CHEST_TAG, useUnmergedTree = true).performClick()
        compose.onNodeWithTag(PLAN_CHEST_BUTTON_TAG).assertIsDisplayed().performClick()
        assertEquals(2, chests.intValue)
        assertEquals(0, tasks.intValue)

        // Opened: the same button leads to the next task again.
        shown.value = state(quests())
        compose.waitForIdle()
        compose.onAllNodesWithTag(PLAN_CHEST_BUTTON_TAG).assertCountEquals(0)
        text(R.string.today_plan_go).performClick()
        assertEquals(1, tasks.intValue)

        // The whole plan is done and its chest still has a button.
        shown.value = state(quests(chest = "all"), done = 2)
        compose.waitForIdle()
        text(R.string.hsk_course_quests_open).assertIsDisplayed()

        // Yesterday's chest belongs to no step of today.
        shown.value = state(quests(chest = "all", yesterday = true), done = 0)
        compose.waitForIdle()
        text(R.string.hsk_course_quests_yesterday).assertIsDisplayed()
        compose.onAllNodesWithTag(PLAN_CHEST_TAG, useUnmergedTree = true).assertCountEquals(0)
    }

    @Test fun thePageHoldsTheMonthAndTheWeekOnly() {
        shown.value = state(quests(chest = "first", week = "ready"))
        var opened = 0
        var left = 0
        compose.setContent {
            PompHskAiTheme { QuestsScreen(shown.value, onOpenWeekChest = { opened++ }, onRefresh = {}, onBack = { left++ }) }
        }
        compose.onNodeWithTag(QUESTS_MONTH_TAG).performScrollTo().assertIsDisplayed()
        compose.onNodeWithTag(QUESTS_WEEK_TAG).performScrollTo().assertIsDisplayed()
        compose.onAllNodesWithTag(PLAN_CHEST_BUTTON_TAG).assertCountEquals(0)
        compose.onAllNodesWithText(context.getString(R.string.today_plan_go)).assertCountEquals(0)
        compose.onNodeWithText(context.getString(R.string.hsk_course_quests_open), ignoreCase = true).performScrollTo().performClick()
        assertEquals(1, opened)

        // Nobody waits for the chest of the week: no button at all.
        shown.value = state(quests())
        compose.waitForIdle()
        compose.onAllNodesWithText(context.getString(R.string.hsk_course_quests_open), ignoreCase = true).assertCountEquals(0)
        assertEquals(0, left)

        // Quests were closed for this learner: an empty page never stays.
        shown.value = state(quests = null)
        compose.waitForIdle()
        compose.onAllNodesWithTag(QUESTS_PAGE_TAG).assertCountEquals(0)
        assertEquals(1, left)
    }

    /** On a phone with a camera cutout the window once started lower than it was measured, and the only button left the screen. */
    @Test fun theButtonOfTheOpeningStaysOnTheScreen() {
        compose.setContent { PompHskAiTheme { QuestOpeningDialog(QuestOpening(rewards = listOf(QuestReward.Xp(5))), onContinue = {}) } }
        compose.mainClock.advanceTimeBy(5_000)
        val button = compose.onNodeWithText(context.getString(R.string.hsk_common_action_continue), ignoreCase = true).fetchSemanticsNode()
        val display = android.util.DisplayMetrics().also {
            @Suppress("DEPRECATION")
            context.getSystemService(android.hardware.display.DisplayManager::class.java)
                .getDisplay(android.view.Display.DEFAULT_DISPLAY).getRealMetrics(it)
        }.heightPixels
        val bottom = button.positionOnScreen.y + button.size.height
        assertTrue("the button ends at $bottom of $display", bottom <= display)
    }

    @Test fun theChestCanBeLeftOnlyAfterTheServerAnswered() {
        val opening = mutableStateOf(QuestOpening())
        var left = 0
        val go = context.getString(R.string.hsk_common_action_continue)
        compose.setContent { PompHskAiTheme { QuestOpeningScreen(opening.value, onContinue = { left++ }) } }
        compose.mainClock.advanceTimeBy(5_000)
        compose.onAllNodesWithText(go, ignoreCase = true).assertCountEquals(0)

        opening.value = QuestOpening(rewards = listOf(QuestReward.Xp(5), QuestReward.Freeze), badge = "2026-12")
        compose.mainClock.advanceTimeBy(5_000)
        compose.onNodeWithText("+5 XP").assertIsDisplayed()
        text(R.string.moments_freeze_earned).assertIsDisplayed()

        opening.value = opening.value.copy(showsBadge = true)
        compose.mainClock.advanceTimeBy(5_000)
        val month = context.getString(R.string.hsk_course_quests_months).split("|")[11]
        compose.onNodeWithText(context.getString(R.string.hsk_course_quests_badge).replace("{month}", month)).assertIsDisplayed()
        compose.onNodeWithText(go, ignoreCase = true).performClick()
        assertEquals(1, left)
    }
}
