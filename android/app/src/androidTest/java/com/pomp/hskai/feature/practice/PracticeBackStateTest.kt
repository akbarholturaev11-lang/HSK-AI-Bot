package com.pomp.hskai.feature.practice

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.dp
import androidx.activity.OnBackPressedDispatcherOwner
import androidx.activity.compose.LocalOnBackPressedDispatcherOwner
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.feature.limit.LimitGate
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/**
 * NXT-001 3.4: leaving a step that took the Practice home's place is one back
 * step, and the home comes back as it was: the open Test Centre group and the
 * list's scroll.
 */
@RunWith(AndroidJUnit4::class)
class PracticeBackStateTest {
    @get:Rule val compose = createComposeRule()
    private var backOwner: OnBackPressedDispatcherOwner? = null
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val state = mutableStateOf(PracticeUiState())

    private fun show(height: Int? = null) {
        compose.setContent {
            backOwner = LocalOnBackPressedDispatcherOwner.current
            PompHskAiTheme {
                Box(if (height == null) Modifier else Modifier.fillMaxWidth().height(height.dp)) {
                    PracticeScreen(
                        state = state.value, level = "hsk1", language = "uz", limit = LimitGate(),
                        onOpenDictionary = {}, onStartPractice = { _, _, _ -> }, onSelectPracticeOption = {},
                        onAdvancePractice = {}, onResetPractice = {}, onStartMistakeReview = {},
                        onAnswerReview = {}, onAdvanceReview = {}, onResetReview = {}, onSpeakReview = {},
                        onStartExam = { state.value = PracticeUiState(isStarting = true) },
                        onOpenDrill = {}, onSelectExamOption = {}, onAdvanceExam = {},
                        onResetExam = { state.value = PracticeUiState() },
                    )
                }
            }
        }
    }

    @Test fun anExamStartedFromTheTestCentreReturnsToTheTestCentre() {
        show()
        compose.onNodeWithText(context.getString(R.string.hsk_course_test_center)).performClick()
        compose.onNodeWithText("HSK 2").assertIsDisplayed().performClick()
        compose.runOnIdle { assertEquals(true, state.value.isStarting) }

        state.value = PracticeUiState()
        compose.onNodeWithText("HSK 2").assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.practice_dictionary_title)).assertDoesNotExist()
    }

    @Test fun backFromMistakesIsOneStepAndKeepsTheListScroll() {
        show(height = 420)
        val title = context.getString(R.string.hsk_course_mistakes_page_title)
        val row = compose.onNodeWithText(title, useUnmergedTree = true)
        row.performScrollTo()
        val before = row.getUnclippedBoundsInRoot().top
        row.performClick()
        compose.onNodeWithText(context.getString(R.string.practice_dictionary_title)).assertDoesNotExist()

        compose.runOnIdle { checkNotNull(backOwner).onBackPressedDispatcher.onBackPressed() }
        compose.waitForIdle()
        val after = compose.onNodeWithText(title, useUnmergedTree = true).getUnclippedBoundsInRoot().top
        assertEquals("the list came back where it was", before.value, after.value, 1f)
    }
}
