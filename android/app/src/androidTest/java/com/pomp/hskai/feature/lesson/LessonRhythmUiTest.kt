package com.pomp.hskai.feature.lesson

import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivityResultRegistryOwner
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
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
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.getBoundsInRoot
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompTypography
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.pompColorScheme
import com.pomp.hskai.core.settings.PinyinVisibility
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.Lesson
import com.pomp.hskai.domain.model.LessonSection
import java.io.File
import java.util.Locale
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The rhythm of a lesson on a real renderer: it shows, it fits and it holds nothing up. */
@RunWith(AndroidJUnit4::class)
class LessonRhythmUiTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val base = InstrumentationRegistry.getInstrumentation().targetContext
    private val evidence = File(base.getExternalFilesDir(null), "rhythm-qa").apply { mkdirs() }

    private var locale by mutableStateOf("uz")
    private var width by mutableStateOf(390)
    private var height by mutableStateOf(780)
    private var type by mutableStateOf(1f)
    private var dark by mutableStateOf(false)
    private var ui by mutableStateOf(LessonUiState())
    private var advanced = 0
    private var muted = 0
    private var continued = 0
    private var left = 0

    @After fun light() = PompColors.useDarkTheme(false)

    private fun card(kind: ChoiceKind) = ChoiceCard(
        "rhythm:$kind", kind, "Ma'nosi nima?", "你", listOf("siz (rasmiy/hurmat)", "yaxshi, ajoyib", "sen (birlik)"), 2, "你 = sen (birlik) (nǐ)",
        audioText = if (kind == ChoiceKind.LISTENING) "你" else null,
    )

    private fun lesson(rhythm: LessonRhythm?, answer: AnswerState = AnswerState.Unanswered, kind: ChoiceKind = ChoiceKind.MEANING, half: Boolean = false, order: Int = 1) = LessonUiState(
        isLoading = false, cardIndex = 8, answer = answer, rhythm = rhythm, answerStreak = rhythm?.run ?: 0, halfCard = half,
        lesson = Lesson("hsk1", order, 1, 1, 1, false, "你好", "nǐ hǎo", listOf(LessonSection(1, "Mashq", "practice", List(14) { card(kind) }))),
    )

    private fun right(rhythm: LessonRhythm) = lesson(rhythm, AnswerState.Checked(true, "你 = sen (birlik) (nǐ)", "sen (birlik)"))
    private fun wrong(rhythm: LessonRhythm) = lesson(rhythm, AnswerState.Checked(false, "sen (birlik)", "yaxshi, ajoyib"))

    private fun render() = compose.setContent {
        val config = Configuration(LocalConfiguration.current).apply {
            setLocale(Locale.forLanguageTag(this@LessonRhythmUiTest.locale)); screenWidthDp = this@LessonRhythmUiTest.width; screenHeightDp = this@LessonRhythmUiTest.height
        }
        SideEffect { PompColors.useDarkTheme(dark) }
        CompositionLocalProvider(
            LocalContext provides base.createConfigurationContext(config), LocalConfiguration provides config,
            LocalDensity provides Density(LocalDensity.current.density, type), LocalActivityResultRegistryOwner provides compose.activity, LocalCardShell provides true,
        ) {
            MaterialTheme(colorScheme = pompColorScheme(dark, PompColors.paletteFor(dark)), typography = PompTypography) {
                Box(Modifier.fillMaxSize()) {
                    Box(Modifier.requiredSize(width.dp, height.dp).testTag("screen")) {
                        LessonScreen(
                            state = ui, pinyin = PinyinVisibility.ALL,
                            onAnswerChoice = { _, _ -> }, onAnswerBuilder = { _, _ -> }, onAnswerPairs = {}, onAcknowledge = {}, onAdvance = { advanced++ },
                            onPlayAudio = {}, onSpeakPronunciation = {}, onSkipPronunciation = {}, onRetryCompletion = {}, onOpenPinyinSettings = {},
                            onOpenWriter = {}, onShowWriterCharacter = {}, onCloseWriter = {}, onExit = { left++ },
                            onSkipListening = { muted++ }, onContinueHalf = { continued++ },
                        )
                    }
                }
            }
        }
    }

    private fun text(id: Int, vararg values: Any): String =
        base.createConfigurationContext(Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(this@LessonRhythmUiTest.locale)) }).getString(id, *values)

    private fun seen(tag: String) = compose.onAllNodesWithTag(tag, useUnmergedTree = true).fetchSemanticsNodes().isNotEmpty()

    /** The curtain in front of a lesson's first card. */
    private fun uncovered() = compose.waitUntil(6_000) { compose.onAllNodesWithText(text(R.string.lesson_entry_title)).fetchSemanticsNodes().isEmpty() }

    private fun capture(name: String) {
        compose.mainClock.autoAdvance = false
        try {
            val bitmap = compose.onNodeWithTag("screen").captureToImage().asAndroidBitmap()
            File(evidence, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        } finally { compose.mainClock.autoAdvance = true }
    }

    /** The whole screen: a dialog and a sheet are windows of their own. */
    private fun photograph(name: String) {
        Thread.sleep(700)
        val bitmap = InstrumentationRegistry.getInstrumentation().uiAutomation.takeScreenshot() ?: return
        File(evidence, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun unclipped(name: String) {
        val texts = compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsActions.GetTextLayoutResult), useUnmergedTree = true).fetchSemanticsNodes()
        compose.runOnIdle {
            texts.forEach { node ->
                val layouts = mutableListOf<TextLayoutResult>()
                node.config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
                layouts.forEach { assertFalse("$name clipped: ${it.layoutInput.text}", it.didOverflowHeight || (0 until it.lineCount).any(it::isLineEllipsized)) }
            }
        }
    }

    @Test fun theBeatStandsOverThePanelAndLocksNothing() {
        ui = lesson(LessonRhythm(run = 4)); render(); uncovered()
        compose.mainClock.autoAdvance = false
        ui = right(LessonRhythm(run = 4).answer(true))
        compose.mainClock.advanceTimeBy(500)
        val beat = compose.onNodeWithTag("rhythm-beat")
        beat.assertIsDisplayed()
        compose.onNodeWithText(text(R.string.rhythm_beat, 5)).assertIsDisplayed()
        val next = compose.onNode(hasText(text(R.string.hsk_common_action_continue), ignoreCase = true) and hasClickAction())
        assertTrue(beat.getBoundsInRoot().bottom <= next.getBoundsInRoot().top)
        next.performClick()
        assertEquals("Continue works while the beat is up", 1, advanced)
        compose.mainClock.advanceTimeBy(900)
        compose.onAllNodesWithTag("rhythm-beat").assertCountEquals(0)
        compose.mainClock.autoAdvance = true
    }

    @Test fun anOrdinaryAnswerAndTheOldLookShowNothingNew() {
        ui = right(LessonRhythm(run = 5).answer(true)); render(); uncovered()
        for (tag in listOf("rhythm-beat", "rhythm-lost", "rhythm-calm")) assertFalse(tag, seen(tag))
        ui = lesson(null, kind = ChoiceKind.LISTENING, order = 2)
        uncovered()
        assertFalse(seen("rhythm-mute"))
    }

    @Test fun listeningTheMiddleAndLeavingHaveTheirOwnWays() {
        ui = lesson(LessonRhythm(), kind = ChoiceKind.LISTENING); render(); uncovered()
        compose.onNodeWithTag("rhythm-mute").performClick()
        assertEquals(1, muted)
        ui = right(LessonRhythm(run = 1).answer(true)).copy(halfCard = true)
        compose.waitUntil(6_000) { seen("rhythm-half") }
        compose.onNodeWithText(text(R.string.hsk_common_action_continue), ignoreCase = true).performClick()
        assertEquals(1, continued)
        // Six cards left at the default 20 seconds.
        ui = lesson(LessonRhythm())
        compose.waitForIdle()
        assertTrue("the lesson's curtain came back after the middle card", compose.onAllNodesWithText(text(R.string.lesson_entry_title)).fetchSemanticsNodes().isEmpty())
        compose.runOnUiThread { compose.activity.onBackPressedDispatcher.onBackPressed() }
        compose.waitUntil(6_000) { seen("rhythm-quit") }
        compose.onNodeWithText(text(R.string.rhythm_left, 2)).assertIsDisplayed()
        val dialog = compose.onNodeWithTag("rhythm-quit")
        dialog.assertIsDisplayed()
        photograph("uz-quit")
        compose.onNodeWithText(text(R.string.hsk_common_action_exit)).performClick()
        compose.waitForIdle()
        assertEquals(1, left)
    }

    @Test fun theMiddleCardHasItsSwitchInTheLessonSettings() {
        var on by mutableStateOf(true)
        var pinyin: PinyinVisibility? = null
        compose.setContent {
            MaterialTheme(colorScheme = pompColorScheme(false, PompColors.paletteFor(false)), typography = PompTypography) {
                com.pomp.hskai.PinyinPicker(PinyinVisibility.ALL, { pinyin = it }, {}, onExit = { left++ }, halfCard = on, onHalfCard = { on = it })
            }
        }
        compose.waitForIdle()
        photograph("settings")
        compose.onNodeWithTag("rhythm-half-switch").assertIsOn().performClick()
        compose.onNodeWithTag("rhythm-half-switch").assertIsOff()
        assertEquals(null, pinyin)
        assertEquals(0, left)
    }

    @Test fun everyStateFitsInThreeLanguagesLargeTypeAndTheDark() {
        ui = lesson(LessonRhythm()); render(); uncovered()
        data class Preset(val tag: String, val w: Int, val h: Int, val type: Float, val dark: Boolean = false)
        for (p in listOf(Preset("uz", 390, 780, 1f), Preset("ru", 320, 568, 1f), Preset("tg", 360, 720, 1f, dark = true), Preset("ru", 320, 640, 2f))) {
            compose.runOnIdle { locale = p.tag; width = p.w; height = p.h; type = p.type; dark = p.dark }
            val name = "${p.tag}-${p.w}-${(p.type * 100).toInt()}${if (p.dark) "-dark" else ""}"
            for ((state, next) in listOf(
                "a-beat5" to right(LessonRhythm(run = 4).answer(true)),
                "b-beat10" to right(LessonRhythm(run = 9).answer(true)),
                "c-record" to right(LessonRhythm(run = 12, best = 12).answer(true)),
                "d-lost" to wrong(LessonRhythm(run = 7).answer(false)),
                "e-calm" to wrong(LessonRhythm(run = 2, calm = true).answer(false)),
                "f-half" to right(LessonRhythm(run = 5)).copy(halfCard = true),
                "h-mute" to lesson(LessonRhythm(run = 5), kind = ChoiceKind.LISTENING),
            )) {
                compose.mainClock.autoAdvance = false
                compose.runOnUiThread { ui = next }
                compose.mainClock.advanceTimeBy(450)
                if (state == "f-half") compose.waitUntil(6_000) { compose.mainClock.advanceTimeByFrame(); seen("rhythm-half") }
                Thread.sleep(150)
                compose.mainClock.advanceTimeBy(100)
                capture("$name-$state")
                compose.mainClock.autoAdvance = true
                unclipped("$name-$state")
            }
        }
    }
}
