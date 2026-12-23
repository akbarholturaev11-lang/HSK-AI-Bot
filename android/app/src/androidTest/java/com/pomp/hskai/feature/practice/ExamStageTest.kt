package com.pomp.hskai.feature.practice

import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.HoldCardShell
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.data.api.ExamQuestionDto
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The exam in the shared card shell keeps every verdict until the end. */
@RunWith(AndroidJUnit4::class)
class ExamStageTest {
    @get:Rule val compose = createComposeRule()
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test
    fun aPickIsFinalAndTellsNothingAboutBeingRight() {
        var state by mutableStateOf(PracticeUiState())
        val question = ExamQuestionDto(id = "q", section = "reading", prompt = "Gapning ma'nosini tanlang", sentence = "我是学生。",
            options = listOf("Men talabaman", "Men o'qituvchiman"))
        val picks = mutableListOf<Int>()
        var advanced = 0
        compose.setContent {
            CompositionLocalProvider(LocalCardShell provides true) {
                MaterialTheme {
                    ExamStage(state, question, total = 3, onSelect = { picks += it; state = state.copy(examSelectedIndex = it) },
                        onAdvance = { advanced++ }, onCancel = {}, onSpeak = {})
                }
            }
        }
        val next = context.getString(R.string.hsk_common_action_continue).uppercase()
        compose.onNodeWithText(next).assertIsNotEnabled()
        compose.onNodeWithText("Men o'qituvchiman").performClick().assertIsSelected().assertIsNotEnabled()
        compose.onNodeWithText("Men talabaman").performClick()
        assertEquals(listOf(1), picks)
        for (option in question.options) for (verdict in listOf(R.string.cd_answer_correct, R.string.cd_answer_wrong)) {
            assertEquals(0, compose.onAllNodesWithContentDescription(context.getString(verdict, option)).fetchSemanticsNodes().size)
        }
        compose.onNodeWithText(next).assertIsEnabled().performClick()
        assertEquals(1, advanced)
    }

    @Test
    fun aSwitchChangedDuringAnExamWaitsForTheNextOne() {
        var live by mutableStateOf(false)
        var session by mutableStateOf("first")
        val seen = mutableListOf<Pair<String, Boolean>>()
        compose.setContent {
            CompositionLocalProvider(LocalCardShell provides live) {
                HoldCardShell(session) { val look = LocalCardShell.current; SideEffect { seen += session to look } }
            }
        }
        compose.runOnIdle { live = true }
        compose.waitForIdle()
        assertEquals(setOf("first" to false), seen.toSet())
        compose.runOnIdle { session = "second" }
        compose.waitForIdle()
        assertEquals("second" to true, seen.last())
    }
}
