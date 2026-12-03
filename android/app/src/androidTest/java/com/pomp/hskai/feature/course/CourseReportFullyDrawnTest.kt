package com.pomp.hskai.feature.course

import androidx.activity.ComponentActivity
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.data.api.CourseLessonDto
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseUnitDto
import com.pomp.hskai.data.api.LocalizedText
import com.pomp.hskai.data.repository.CourseMapSnapshot
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.feature.assistant.AssistantBinding
import com.pomp.hskai.feature.assistant.LocalAssistant
import com.pomp.hskai.feature.assistant.ScreenRegistry
import com.pomp.hskai.feature.limit.LimitGate
import java.util.concurrent.atomic.AtomicInteger
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/**
 * NXT-001 3.2: `reportFullyDrawn()` fires once, at the first useful Course
 * frame (the first-open skeleton or a map), never for an error-only frame and
 * never again when the map lands or refreshes.
 */
@RunWith(AndroidJUnit4::class)
class CourseReportFullyDrawnTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()

    private val map = CourseMapper.toDomain(CourseMapDto(
        ok = true, level = "hsk1",
        units = listOf(CourseUnitDto(number = 1, title = LocalizedText(uz = "Salomlashish"),
            lessons = listOf(CourseLessonDto(order = 1, sourceLesson = 1, part = 1, partCount = 1,
                status = "current", hanzi = "你好", pinyin = "nǐ hǎo")))),
    ))

    @Test fun reportsOnceAtTheFirstUsefulCourseFrame() {
        val reports = AtomicInteger()
        val reporter = compose.activity.fullyDrawnReporter
        val state = mutableStateOf(CourseUiState(isLoading = false, error = ApiError.Offline))
        val app = compose.activity.applicationContext as HskAiApplication
        val binding = AssistantBinding(ScreenRegistry(), app.assistant, {}, { _, _ -> })
        compose.setContent {
            CompositionLocalProvider(LocalAssistant provides binding) {
                PompHskAiTheme {
                    CourseScreen(
                        state = state.value, dailyGoal = 30, limit = LimitGate(),
                        onLesson = {}, onTodayTask = {}, onOpenGoal = {}, onOpenChest = {},
                        onChestRewardConsumed = {}, onRetry = {},
                    )
                }
            }
        }
        compose.waitForIdle()
        assertFalse("an error with no map is not a useful frame", reporter.isFullyDrawnReported)

        reporter.addOnReportDrawnListener { reports.incrementAndGet() }
        state.value = CourseUiState(isLoading = true)
        compose.waitForIdle()
        compose.waitUntil(5_000) { reporter.isFullyDrawnReported }
        assertTrue(reporter.isFullyDrawnReported)

        state.value = CourseUiState(isLoading = false,
            snapshot = CourseMapSnapshot(map, isStale = false, fetchedAtMillis = 1L))
        compose.waitForIdle()
        state.value = state.value.copy(isRefreshing = true)
        compose.waitForIdle()
        state.value = state.value.copy(isRefreshing = false)
        compose.waitForIdle()
        compose.runOnIdle { assertEquals("reported exactly once", 1, reports.get()) }
    }
}
