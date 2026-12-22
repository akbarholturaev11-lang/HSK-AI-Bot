package com.pomp.hskai.feature.moments

import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import androidx.activity.ComponentActivity
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.components.PandaReel
import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.feature.practice.PracticeCompletionKind
import com.pomp.hskai.feature.practice.PracticeCompletionOutcome
import com.pomp.hskai.feature.practice.PracticeResultPage
import com.pomp.hskai.feature.practice.drillCompletionOutcome
import java.io.File
import java.util.Locale
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The endings of the shared card shell on a real renderer. */
@RunWith(AndroidJUnit4::class)
class ResultScreenTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val base = InstrumentationRegistry.getInstrumentation().targetContext
    private val evidence = File(base.getExternalFilesDir(null), "result-qa").apply { mkdirs() }

    private var scene by mutableStateOf(ResultScene.Dance)
    private var frame by mutableStateOf<Float?>(2.9f)
    private var locale by mutableStateOf("uz")
    private var width by mutableStateOf(390)
    private var height by mutableStateOf(780)
    private var type by mutableStateOf(1f)
    private var practice by mutableStateOf<PracticeCompletionOutcome?>(null)
    private var pressed = 0

    private fun render() = compose.setContent {
        val config = Configuration(LocalConfiguration.current).apply {
            setLocale(Locale.forLanguageTag(this@ResultScreenTest.locale)); screenWidthDp = this@ResultScreenTest.width; screenHeightDp = this@ResultScreenTest.height; fontScale = type
        }
        CompositionLocalProvider(
            LocalContext provides base.createConfigurationContext(config), LocalConfiguration provides config,
            LocalDensity provides Density(LocalDensity.current.density, type), LocalCardShell provides true,
        ) {
            Box(Modifier.fillMaxSize()) {
                Box(Modifier.requiredSize(width.dp, height.dp).testTag("screen")) {
                    val outcome = practice
                    if (outcome != null) key(outcome) { PracticeResultPage(outcome, "TAYYOR", { pressed++ }, frozenAt = frame, text = if (outcome.kind == PracticeCompletionKind.HSK_EXAM) "HSK 1" else "") }
                    else key(scene, locale, width) {
                        ResultPage(
                            scene = scene, cue = scene.name, title = config.text(scene.title),
                            figures = listOf(xpFigure(37), accuracyFigure(if (scene in ResultGroup.Hard.scenes) 60 else 92), timeFigure(334)),
                            primary = config.text(R.string.result_claim), onPrimary = { pressed++ }, sound = false, frozenAt = frame,
                        )
                    }
                }
            }
        }
    }
    private fun Configuration.text(id: Int): String = base.createConfigurationContext(this).getString(id, 13)

    private fun loaded(name: String) = compose.waitUntil(8_000) { compose.onAllNodesWithTag("result-scene-$name").fetchSemanticsNodes().isNotEmpty() }

    private fun capture(name: String) {
        compose.mainClock.autoAdvance = false
        try {
            val bitmap = compose.onNodeWithTag("screen").captureToImage().asAndroidBitmap()
            File(evidence, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        } finally { compose.mainClock.autoAdvance = true }
        val texts = compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsActions.GetTextLayoutResult), useUnmergedTree = true).fetchSemanticsNodes()
        compose.runOnIdle {
            texts.forEach { node ->
                val layouts = mutableListOf<TextLayoutResult>()
                node.config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
                layouts.forEach { assertFalse("$name clipped: ${it.layoutInput.text}", it.didOverflowHeight || (0 until it.lineCount).any(it::isLineEllipsized)) }
            }
        }
    }

    /** Every file is read by the player, and moves: a still reel would mean a broken track. */
    @Test fun everySceneIsReadAndMoves() {
        for (scene in ResultScene.entries) {
            val reel = PandaReel.load(base, scene.file)
            assertNotNull(scene.file, reel)
            fun at(seconds: Float) = Bitmap.createBitmap(190, 170, Bitmap.Config.ARGB_8888).also { reel!!.draw(Canvas(it), 190f, 170f, seconds) }
            val early = at(.9f); val rest = at(reel!!.restSeconds)
            assertFalse(scene.file, early.sameAs(rest))
            val inked = IntArray(190 * 170).also { rest.getPixels(it, 0, 190, 0, 0, 190, 170) }.count { Color.alpha(it) > 200 }
            assertTrue("${scene.file} drew $inked pixels", inked in 4_000..26_000)
            at(-1f); at(99f) // out of range is the first and the last frame
        }
    }

    @Test fun everyEndingFitsInThreeLanguagesAndLargeType() {
        render()
        for ((tag, w, h, t) in listOf(Preset("uz", 390, 780, 1f), Preset("ru", 320, 568, 1f), Preset("tg", 360, 720, 1f), Preset("ru", 320, 640, 2f))) {
            compose.runOnIdle { locale = tag; width = w; height = h; type = t }
            for (next in ResultScene.entries) {
                compose.runOnIdle { scene = next }
                loaded(next.file)
                capture("$tag-$w-${(t * 100).toInt()}-${next.file}")
            }
        }
    }

    @Test fun drillsTestsAndMistakesUseTheSameEnding() {
        val reward = CourseGamificationDto(awardedXp = 10)
        val cases = mapOf(
            "drill" to drillCompletionOutcome(PracticeCompletionKind.RECOGNITION, 8, 10),
            "mistakes" to PracticeCompletionOutcome(PracticeCompletionKind.MISTAKE_REVIEW, 4, 5, 80, gamification = CourseGamificationDto(awardedXp = 5)),
            "exam-passed" to PracticeCompletionOutcome(PracticeCompletionKind.HSK_EXAM, 14, 18, 78, passed = true, gamification = reward),
            "exam-failed" to PracticeCompletionOutcome(PracticeCompletionKind.HSK_EXAM, 7, 18, 39, passed = false),
            "placement" to PracticeCompletionOutcome(PracticeCompletionKind.PLACEMENT, 3, 6, 50),
        )
        practice = cases.values.first(); render()
        for ((name, outcome) in cases) {
            compose.runOnIdle { practice = outcome }
            compose.waitForIdle()
            compose.waitUntil(8_000) { ResultScene.entries.any { compose.onAllNodesWithTag("result-scene-${it.file}").fetchSemanticsNodes().isNotEmpty() } }
            capture("practice-$name")
        }
        // A test that did not pass keeps its honest title, its percent and no reward.
        compose.runOnIdle { practice = cases.getValue("exam-failed") }
        loaded("encourage")
        compose.onNodeWithText(base.createConfigurationContext(Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag("uz")) }).getString(R.string.exam_result_failed)).assertIsDisplayed()
        compose.onAllNodesWithTag("result-scene-trophy").assertCountEquals(0)
    }

    @Test fun theButtonWorksBeforeTheSceneHasPlayed() {
        frame = null
        compose.mainClock.autoAdvance = false
        render()
        compose.mainClock.advanceTimeBy(80)
        compose.onNodeWithText(base.createConfigurationContext(Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag("uz")) }).getString(R.string.result_claim).uppercase()).performClick()
        assertEquals(1, pressed)
        compose.mainClock.autoAdvance = true
    }

    @Test fun aFigureSaysWhatItIsToAScreenReader() {
        render()
        loaded("dance")
        val uz = base.createConfigurationContext(Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag("uz")) })
        compose.onNodeWithContentDescription("${uz.getString(R.string.hsk_course_level_stats_acc)}: 92%, ${uz.getString(R.string.result_acc_1)}").assertIsDisplayed()
        compose.onNodeWithContentDescription("${uz.getString(R.string.hsk_course_level_stats_time)}: 5:34, ${uz.getString(R.string.result_time_1)}").assertIsDisplayed()
    }

    private data class Preset(val tag: String, val width: Int, val height: Int, val type: Float)
}
