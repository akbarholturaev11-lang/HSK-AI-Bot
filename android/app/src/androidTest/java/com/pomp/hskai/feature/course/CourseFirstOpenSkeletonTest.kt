package com.pomp.hskai.feature.course

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.MutableState
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.DpRect
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.design.components.HSK_SKELETON_TAG
import com.pomp.hskai.data.api.CourseLessonDto
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseProgressDto
import com.pomp.hskai.data.api.CourseTodayDto
import com.pomp.hskai.data.api.CourseTodayTaskDto
import com.pomp.hskai.data.api.CourseUnitDto
import com.pomp.hskai.data.api.CourseUserDto
import com.pomp.hskai.data.api.LocalizedText
import com.pomp.hskai.data.repository.CourseMapSnapshot
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.feature.assistant.AssistantBinding
import com.pomp.hskai.feature.assistant.LocalAssistant
import com.pomp.hskai.feature.assistant.ScreenRegistry
import com.pomp.hskai.feature.limit.LimitGate
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import kotlin.math.abs

/**
 * NXT-001 3.3: the first-ever Course open (no cached map) shows the map's
 * header and placeholder rows at once, never a centred spinner, and when the
 * map lands the header and the first row move by at most 8 dp.
 */
@RunWith(AndroidJUnit4::class)
class CourseFirstOpenSkeletonTest {
    @get:Rule val compose = createComposeRule()
    private val registry = ScreenRegistry()

    private fun loaded(withToday: Boolean): CourseUiState {
        val dto = CourseMapDto(
            ok = true,
            level = "hsk1",
            user = CourseUserDto(language = "uz"),
            progress = CourseProgressDto(xp = 120, streak = 3, dailyXp = 10),
            today = if (withToday) CourseTodayDto(
                goalXp = 30, total = 2, tasks = listOf(
                    CourseTodayTaskDto(type = "lesson", ref = "1"),
                    CourseTodayTaskDto(type = "review"),
                ),
            ) else null,
            units = listOf(CourseUnitDto(
                number = 1,
                title = LocalizedText(uz = "Salomlashish"),
                lessons = listOf(CourseLessonDto(
                    order = 1, sourceLesson = 1, part = 1, partCount = 1, status = "current",
                    hanzi = "你好", pinyin = "nǐ hǎo", subtitle = LocalizedText(uz = "Salom"),
                )),
            )),
        )
        return CourseUiState(
            isLoading = false,
            snapshot = CourseMapSnapshot(CourseMapper.toDomain(dto), isStale = false, fetchedAtMillis = 1L),
        )
    }

    private fun show(state: MutableState<CourseUiState>) {
        val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as HskAiApplication
        val binding = AssistantBinding(registry, app.assistant, {}, { _, _ -> })
        compose.setContent {
            CompositionLocalProvider(LocalAssistant provides binding) {
                PompHskAiTheme {
                    CourseScreen(
                        state = state.value,
                        dailyGoal = 30,
                        limit = LimitGate(),
                        onLesson = {},
                        onTodayTask = {},
                        onOpenGoal = {},
                        onOpenChest = {},
                        onChestRewardConsumed = {},
                        onRetry = {},
                    )
                }
            }
        }
    }

    private fun bounds(tag: String): DpRect = compose.onAllNodesWithTag(tag, useUnmergedTree = true)
        .onFirst().getUnclippedBoundsInRoot()

    private fun assertMovedAtMost(what: String, before: Dp, after: Dp) {
        val moved = abs((after - before).value)
        assertTrue("$what moved $moved dp (from $before to $after)", moved <= 8.5f)
    }

    private fun skeletonThenMap(withToday: Boolean) {
        val state = mutableStateOf(CourseUiState(isLoading = true))
        show(state)

        compose.onNodeWithTag(COURSE_SKELETON_TAG).assertIsDisplayed()
        compose.onNodeWithTag(COURSE_SKELETON_HEADER_TAG).assertIsDisplayed()
        compose.onAllNodesWithTag(HSK_SKELETON_TAG, useUnmergedTree = true).onFirst().assertIsDisplayed()
        compose.onAllNodes(SemanticsMatcher.expectValue(SemanticsProperties.ProgressBarRangeInfo, ProgressBarRangeInfo.Indeterminate))
            .assertCountEquals(0)
        val header = bounds(COURSE_SKELETON_HEADER_TAG)
        val firstRow = bounds(HSK_SKELETON_TAG)

        state.value = loaded(withToday)
        compose.waitForIdle()
        compose.onAllNodesWithTag(COURSE_SKELETON_TAG).assertCountEquals(0)
        val realHeader = bounds(COURSE_HEADER_TAG)
        assertMovedAtMost("header top", header.top, realHeader.top)
        assertMovedAtMost("header bottom", header.bottom, realHeader.bottom)
        val realFirstRow = bounds(if (withToday) COURSE_TODAY_PLAN_TAG else COURSE_UNIT_HEADER_TAG)
        assertMovedAtMost("first row", firstRow.top, realFirstRow.top)
        assertTrue("the placeholder rows started under the header", firstRow.top >= header.bottom)
    }

    @Test fun firstOpenShowsTheMapFrameAndTodaysPlanLandsInPlace() = skeletonThenMap(withToday = true)

    @Test fun firstOpenShowsTheMapFrameAndTheFirstUnitLandsInPlace() = skeletonThenMap(withToday = false)

    @Test fun theHeaderPlaceholderKeepsTheRealRowHeight() {
        val state = mutableStateOf(CourseUiState(isLoading = true))
        show(state)
        val header = bounds(COURSE_SKELETON_HEADER_TAG)
        assertTrue("the header row keeps the real goal ring's 40 dp", header.bottom - header.top >= 39.5.dp)
    }
}
