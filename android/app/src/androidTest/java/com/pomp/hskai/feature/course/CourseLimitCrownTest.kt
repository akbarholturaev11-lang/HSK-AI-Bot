package com.pomp.hskai.feature.course

import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.CourseLessonDto
import com.pomp.hskai.data.api.CourseLessonLimitDto
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseUnitDto
import com.pomp.hskai.data.api.CourseUserDto
import com.pomp.hskai.data.api.LocalizedText
import com.pomp.hskai.data.repository.CourseMapSnapshot
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.feature.limit.LimitGate
import com.pomp.hskai.feature.limit.LimitGateActions
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The crown in the course header: the server shows it, and a tap opens the lesson limit. */
@RunWith(AndroidJUnit4::class)
class CourseLimitCrownTest {
    @get:Rule val compose = createComposeRule()
    private val context get() = InstrumentationRegistry.getInstrumentation().targetContext

    private fun state(limit: CourseLessonLimitDto) = CourseUiState(
        isLoading = false,
        snapshot = CourseMapSnapshot(CourseMapper.toDomain(CourseMapDto(
            ok = true, level = "hsk1", user = CourseUserDto(language = "uz"), lessonLimit = limit,
            units = listOf(CourseUnitDto(number = 1, title = LocalizedText(uz = "Salomlashish"),
                lessons = listOf(CourseLessonDto(order = 1, sourceLesson = 1, part = 1, partCount = 1,
                    status = "current", completionAllowed = true, hanzi = "你好", pinyin = "nǐ hǎo")))),
        )), isStale = false, fetchedAtMillis = 1L),
    )

    @Test fun theCrownNeedsTheServerAndOpensTheLimitOnlyWhenNoLessonIsLeft() {
        val shown = mutableStateOf(state(CourseLessonLimitDto(remaining = 2)))
        var opened = 0
        compose.setContent {
            PompHskAiTheme {
                CourseScreen(state = shown.value, limit = LimitGate(actions = LimitGateActions(onPresented = { opened++ })),
                    onLesson = {}, onTodayTask = {}, onOpenChest = {}, onChestRewardConsumed = {}, onRetry = {})
            }
        }
        compose.onAllNodesWithTag(CROWN).assertCountEquals(0)

        // No offer came with it (Google Play): the tap only says how many lessons are left.
        shown.value = state(CourseLessonLimitDto(remaining = 2, icon = true))
        compose.onNodeWithTag(CROWN).assertIsDisplayed().assertContentDescriptionEquals(
            context.getString(R.string.hsk_course_pro_offer_left).replace("{count}", "2")).performClick()
        compose.runOnIdle { assertEquals(0, opened) }

        shown.value = state(CourseLessonLimitDto(allowed = false, remaining = 0, icon = true))
        compose.onNodeWithTag(CROWN).assertContentDescriptionEquals(
            context.getString(R.string.hsk_course_pro_offer_title)).performClick()
        compose.runOnIdle { assertEquals(1, opened) }
    }

    private companion object { const val CROWN = "course-limit-crown" }
}
