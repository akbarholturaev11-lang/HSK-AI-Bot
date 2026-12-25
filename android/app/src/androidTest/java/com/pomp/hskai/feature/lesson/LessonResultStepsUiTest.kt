package com.pomp.hskai.feature.lesson

import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.data.api.LearningLoopGoal
import com.pomp.hskai.data.api.LearningLoopMission
import com.pomp.hskai.data.api.LearningLoopResult
import java.io.File
import java.util.Locale
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The light steps after a lesson's result and the progress line under its figures (owner, 2026-12-25). */
@RunWith(AndroidJUnit4::class)
class LessonResultStepsUiTest {
    @get:Rule val compose = createComposeRule()
    private val base = InstrumentationRegistry.getInstrumentation().targetContext
    private val evidence = File(base.getExternalFilesDir(null), "result-steps").apply { mkdirs() }

    private fun outcome(mission: LearningLoopMission, goal: LearningLoopGoal?) = LessonOutcome.Completed(
        correct = 10, graded = 12, duplicate = false, elapsedSeconds = 180, rankBefore = 9, rankAfter = 7,
        gamification = CourseGamificationDto(awardedXp = 20, streak = 3, previousStreak = 3, localDate = "2026-12-25", weekStart = "2026-12-21"),
        learningLoop = LearningLoopResult(mission = mission, goal = goal, newWords = 3, nextQuestion = ""),
    )

    private fun show(tag: String, width: Int, height: Int, result: LessonOutcome.Completed, board: LessonRankBoard?, onExit: () -> Unit) {
        compose.setContent {
            val config = Configuration(LocalConfiguration.current).apply { setLocale(Locale.forLanguageTag(tag)); screenWidthDp = width; screenHeightDp = height }
            CompositionLocalProvider(
                LocalContext provides base.createConfigurationContext(config), LocalConfiguration provides config, LocalCardShell provides true,
            ) {
                PompHskAiTheme {
                    Box(Modifier.requiredSize(width.dp, height.dp).testTag("screen")) {
                        LessonCompletionCelebration(result, rankBoard = board, way = LessonWay("7-dars · 你好", done = 3, from = 2, total = 5), onExit = onExit)
                    }
                }
            }
        }
    }

    private fun shoot(name: String) {
        compose.waitForIdle()
        // For the eye: a busy machine that cannot take a picture says nothing about the screen.
        val image = runCatching { compose.onNodeWithTag("screen").captureToImage().asAndroidBitmap() }.getOrNull() ?: return
        File(evidence, "$name.png").outputStream().use { image.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun text(tag: String, id: Int): String =
        base.createConfigurationContext(Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(tag)) }).getString(id)

    private fun waitFor(text: String) = compose.waitUntil(10_000) {
        compose.onAllNodes(hasText(text, ignoreCase = true)).fetchSemanticsNodes().isNotEmpty()
    }

    @Test fun progressThenWhatWasLearnedThenTheLeagueAllInOneLightLayout() {
        var exits = 0
        val board = LessonRankBoard(
            rows = listOf(LessonRankRow(6, "A", "Aziz", 340, false), LessonRankRow(7, "S", "Siz", 320, true), LessonRankRow(8, "B", "Bek", 310, false)),
            passedName = "Bek",
        )
        val mission = LearningLoopMission("Я узнаю китайское слово со значением «изначально, вообще-то».", demonstrated = false, tiles = false,
            zh = "本来", pinyin = "běnlái", translation = "изначально, вообще-то")
        show("ru", 390, 780, outcome(mission, LearningLoopGoal.Exam("hsk4", 142, 600)), board) { exits++ }
        waitFor(text("ru", R.string.result_claim))
        compose.onNodeWithTag("lesson-way").assertContentDescriptionEquals("7-dars · 你好, 3 / 5")
        compose.mainClock.advanceTimeBy(3_000)
        shoot("1-progress-ru")
        compose.onNodeWithText(text("ru", R.string.result_claim), ignoreCase = true).performClick()

        waitFor("本来")
        compose.onNodeWithText(text("ru", R.string.hsk_course_learning_loop_status_practised)).assertIsDisplayed()
        compose.onNodeWithText(mission.statement).assertDoesNotExist() // the card already says it
        compose.onNodeWithTag("level-words").performScrollTo().assertIsDisplayed()
        compose.onAllNodes(hasClickAction()).assertCountEquals(1)
        shoot("2-learned-ru")
        compose.onNodeWithText(text("ru", R.string.hsk_common_action_continue), ignoreCase = true).performClick()

        waitFor("Aziz")
        compose.mainClock.advanceTimeBy(2_000)
        listOf("Aziz", "Siz", "Bek").forEach { compose.onNodeWithText(it).assertIsDisplayed() }
        shoot("3-league-ru")
        assertEquals(0, exits)
        compose.onNodeWithText(text("ru", R.string.lesson_back_to_course), ignoreCase = true).performClick()
        assertEquals(1, exits)
    }

    @Test fun aSmallPhoneShowsTheWholeLearnedStep() {
        val mission = LearningLoopMission("Rahmatga javob bera olaman.", demonstrated = true, tiles = false, zh = "没关系！", pinyin = "Méi guānxi!", translation = "Hechqisi yo'q!")
        show("uz", 320, 568, outcome(mission, LearningLoopGoal.Exam("hsk1", 42, 150)).copy(rankBefore = 0, rankAfter = 0), null) {}
        waitFor(text("uz", R.string.result_claim))
        shoot("4-progress-uz-320")
        compose.onNodeWithText(text("uz", R.string.result_claim), ignoreCase = true).performClick()
        waitFor(mission.statement)
        compose.onNodeWithText(text("uz", R.string.hsk_course_learning_loop_mode_choice)).assertExists()
        compose.onNodeWithTag("level-words").assertIsDisplayed()
        shoot("5-learned-uz-320")
    }
}
