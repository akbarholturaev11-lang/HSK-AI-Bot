package com.pomp.hskai.feature.practice

import android.graphics.Bitmap
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.statusBars
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.navigation.MainScaffold
import com.pomp.hskai.core.navigation.MainTab
import com.pomp.hskai.data.api.ExamCompleteResponse
import com.pomp.hskai.data.api.MistakeReviewCompleteResponse
import com.pomp.hskai.data.api.MistakeReviewQuestionDto
import com.pomp.hskai.data.api.MistakeReviewSessionDto
import com.pomp.hskai.data.api.PracticeCompleteResponse
import com.pomp.hskai.feature.assistant.AssistantBinding
import com.pomp.hskai.feature.assistant.LocalAssistant
import com.pomp.hskai.feature.assistant.ScreenRegistry
import com.pomp.hskai.feature.limit.LimitGate
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** Render the attempt inside the floating tab scaffold, where the overlap occurred. */
@RunWith(AndroidJUnit4::class)
class PracticeImmersiveLayoutTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val registry = ScreenRegistry()
    private val active = mutableStateOf(PracticeUiState())
    private var clock = 0
    private var gestures = 0

    private fun capture(name: String) {
        compose.mainClock.advanceTimeBy(500)
        compose.waitForIdle()
        val image = compose.onRoot().captureToImage().asAndroidBitmap()
        File(context.getExternalFilesDir(null), "ui-fix-$name.png").outputStream().use {
            image.compress(Bitmap.CompressFormat.PNG, 100, it)
        }
    }

    private fun render(initial: PracticeUiState, shell: Boolean = false) {
        active.value = initial
        val binding = AssistantBinding(
            registry, (context.applicationContext as HskAiApplication).assistant, {}, { _, _ -> },
        )
        compose.setContent {
            clock = WindowInsets.statusBars.getTop(LocalDensity.current)
            gestures = WindowInsets.navigationBars.getBottom(LocalDensity.current)
            CompositionLocalProvider(LocalAssistant provides binding, LocalCardShell provides shell) {
                PompHskAiTheme {
                    MainScaffold(
                        selectedTab = MainTab.PRACTICE,
                        onTabSelected = {},
                        bottomBarVisible = !active.value.isImmersive,
                        underStatusBar = active.value.isFinished && shell,
                    ) { _, modifier ->
                        PracticeScreen(
                            state = active.value, level = "hsk1", language = "ru", limit = LimitGate(),
                            onOpenDictionary = {}, onStartPractice = { _, _, _ -> },
                            onSelectPracticeOption = {}, onAdvancePractice = {},
                            onResetPractice = { active.value = PracticeUiState() },
                            onStartMistakeReview = {}, onAnswerReview = {}, onAdvanceReview = {},
                            onResetReview = { active.value = PracticeUiState() }, onSpeakReview = {},
                            onStartExam = {}, onOpenDrill = {}, onSelectExamOption = {},
                            onAdvanceExam = {}, onResetExam = { active.value = PracticeUiState() },
                            modifier = modifier,
                        )
                    }
                }
            }
        }
    }

    private fun assertImmersive() {
        compose.onNodeWithText(context.getString(R.string.nav_profile)).assertDoesNotExist()
        compose.runOnIdle { assertFalse(registry.current!!.showsButton) }
    }

    @Test fun mistakeReviewKeepsTheQuestionAndCheckButtonClearOfNavigation() {
        render(PracticeUiState(reviewSession = MistakeReviewSessionDto(
            id = "fixture-review",
            questions = listOf(MistakeReviewQuestionDto(
                id = "q1", category = "word", prompt = "Выберите значение",
                sentence = "你", pinyin = "nǐ", options = listOf("ты", "он"),
            )),
        )))
        compose.onNodeWithText("你").assertIsDisplayed()
        assertImmersive()
        capture("review")
    }

    @Test fun streakContinuationIsReachableAndRestoresNavigationWhenFinished() {
        render(PracticeUiState(result = PracticeCompleteResponse(
            ok = true, score = 9, total = 10, percent = 90,
            reward = buildJsonObject {
                put("awarded_xp", 15); put("streak", 2); put("streak_updated", true)
            },
        )))
        val next = context.getString(R.string.lesson_next)
        compose.onNodeWithText(next).performScrollTo().assertIsDisplayed().performClick()
        // The day's flame has one way out, and its button wakes after the scene.
        val leave = compose.onNodeWithText(context.getString(R.string.moments_back), ignoreCase = true)
        compose.waitUntil(timeoutMillis = 15_000) { runCatching { leave.assertIsEnabled() }.isSuccess }
        compose.onNodeWithTag("moment-line").assertIsDisplayed()
        assertImmersive()
        capture("streak")
        leave.performClick()
        compose.onNodeWithText(context.getString(R.string.nav_profile)).assertIsDisplayed()
        compose.runOnIdle { assertTrue(registry.current!!.showsButton) }
        capture("return-home")
    }

    /** The strip with the clock stayed cream over a coloured ending (owner, 2026-12-23). */
    @Test fun anEndingIsColouredUpToTheClockAndItsButtonStaysClearOfTheGestures() {
        compose.runOnUiThread { compose.activity.enableEdgeToEdge() }
        compose.mainClock.autoAdvance = false // the scene of an ending never rests
        val endings = listOf(
            PracticeUiState(result = PracticeCompleteResponse(ok = true, score = 9, total = 10, percent = 90)) to R.string.practice_back_to_tools,
            PracticeUiState(reviewResult = MistakeReviewCompleteResponse(ok = true, score = 4, total = 5, percent = 80, cleared = 2)) to R.string.mistakes_done,
            PracticeUiState(examLevel = "hsk1", examResult = ExamCompleteResponse(ok = true, score = 14, total = 18, percent = 78, passed = true)) to R.string.practice_back_to_tools,
        )
        render(endings.first().first, shell = true)
        for ((ending, button) in endings) {
            compose.runOnUiThread { active.value = ending }
            compose.mainClock.advanceTimeBy(3_000)
            assertTrue("the status bar is drawn over the app", clock > 0)
            val page = compose.onNodeWithTag("result-page").fetchSemanticsNode().boundsInRoot
            assertEquals("the ending starts at the edge of the screen", 0f, page.top, .5f)
            val done = compose.onNodeWithText(context.getString(button), ignoreCase = true).fetchSemanticsNode().boundsInRoot
            assertTrue("$done ends above the gestures ($gestures)", done.bottom <= page.bottom - gestures)
        }
        // Back among the tools the clock has its own room again.
        compose.runOnUiThread { active.value = PracticeUiState() }
        compose.mainClock.advanceTimeBy(1_000)
        compose.onNodeWithTag("result-page").assertDoesNotExist()
    }
}
