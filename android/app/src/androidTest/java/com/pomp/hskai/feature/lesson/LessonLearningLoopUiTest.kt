package com.pomp.hskai.feature.lesson

import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertWidthIsEqualTo
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.Density
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.LoopPresentationDto
import com.pomp.hskai.data.api.LoopQuestionDto
import com.pomp.hskai.data.api.LoopReceiptDto
import com.pomp.hskai.data.api.LoopTurnDto
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.Lesson
import com.pomp.hskai.domain.model.LessonSection
import java.io.File
import java.util.Locale
import kotlin.math.roundToInt
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/**
 * The Android Learning Loop item on a real screen (task 3.4): the partner's
 * line types and then speaks by itself once, an answer is one tap, a mission
 * waits neutrally for the server, and every state has one way on.
 */
@RunWith(AndroidJUnit4::class)
class LessonLearningLoopUiTest {
    @get:Rule val compose = createComposeRule()
    private val base = InstrumentationRegistry.getInstrumentation().targetContext
    private val evidence = File(base.getExternalFilesDir(null), "learning-loop-qa")

    private val language = mutableStateOf("uz")
    private val width = mutableStateOf(390)
    private val loop = mutableStateOf(scene("uz"))
    private val spoken = mutableListOf<Triple<String, Int, Boolean>>()
    private val answers = mutableListOf<Pair<Int?, List<String>?>>()
    private var continues = 0

    private val lessonState = LessonUiState(
        isLoading = false,
        cardIndex = 4,
        lesson = Lesson(
            "hsk1", 1, 1, 1, 1, false, "你好", "nǐ hǎo",
            listOf(LessonSection(1, "Practice", "practice", List(12) {
                ChoiceCard("ui:$it", ChoiceKind.MEANING, "Choose", "你好", listOf("Salom", "Xayr"), 0, "你好")
            })),
        ),
    )

    private fun strings(tag: String) = base.createConfigurationContext(
        Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(tag)) },
    ).resources

    private fun render() {
        compose.setContent {
            val tag = language.value
            val phone = width.value
            val deviceDensity = LocalDensity.current
            // A 430 dp viewport must fit the host window instead of silently clamping to 411 dp.
            val fittedDensity = minOf(deviceDensity.density, base.resources.displayMetrics.widthPixels.toFloat() / phone)
            val localized = remember(tag, phone, fittedDensity, deviceDensity.fontScale) {
                base.createConfigurationContext(Configuration(base.resources.configuration).apply {
                    setLocale(Locale.forLanguageTag(tag))
                    screenWidthDp = phone
                    screenHeightDp = 780
                    densityDpi = (fittedDensity * 160).roundToInt()
                })
            }
            CompositionLocalProvider(
                LocalContext provides localized,
                LocalConfiguration provides localized.resources.configuration,
                LocalDensity provides Density(fittedDensity, deviceDensity.fontScale),
            ) {
                PompHskAiTheme {
                    Box(Modifier.width(width.value.dp).height(780.dp).testTag("loop-root")) {
                        LessonLearningLoop(
                            state = lessonState,
                            loop = loop.value,
                            showPinyin = true,
                            onAnswer = { index, tokens -> answers += index to tokens },
                            onContinue = { continues++ },
                            onSpeak = { part, index, automatic -> spoken += Triple(part, index, automatic) },
                            onOpenPinyinSettings = {},
                        )
                    }
                }
            }
        }
    }

    private fun waitForText(text: String) {
        compose.waitUntil(timeoutMillis = 8_000) {
            compose.onAllNodesWithText(text).fetchSemanticsNodes().isNotEmpty()
        }
    }

    @Test fun aSceneSpeaksItsPartnerLineOnceAndTakesOneTap() {
        render()
        waitForText("你好吗？")
        compose.onNodeWithText("nǐ hǎo ma?").assertIsDisplayed()
        compose.onNodeWithText("Qalaysiz?").assertIsDisplayed()
        compose.onNodeWithText(strings("uz").getString(R.string.hsk_course_learning_loop_your_turn)).assertIsDisplayed()
        compose.waitUntil(timeoutMillis = 5_000) { spoken.isNotEmpty() }
        compose.waitForIdle()
        assertEquals(listOf(Triple(LessonViewModel.LOOP_PART_TURN, 0, true)), spoken)
        compose.onNodeWithText("我很好。").performScrollTo().performClick()
        assertEquals(listOf<Pair<Int?, List<String>?>>(0 to null), answers)
    }

    @Test fun anAnsweredSceneShowsTheModelAndOneWayOn() {
        loop.value = answered(scene("uz"))
        render()
        waitForText("太好了！")
        val next = strings("uz").getString(R.string.hsk_common_action_continue)
        compose.onAllNodes(hasClickAction() and hasText(next)).fetchSemanticsNodes().let { assertEquals(1, it.size) }
        compose.onNodeWithText(next).performClick()
        assertEquals(1, continues)
        // The partner's reply speaks once by itself after it has typed.
        compose.waitUntil(timeoutMillis = 5_000) { spoken.any { it.first == LessonViewModel.LOOP_PART_CONTINUATION } }
        assertEquals(1, spoken.count { it == Triple(LessonViewModel.LOOP_PART_CONTINUATION, 0, true) })
    }

    @Test fun pacedLessonUsesTheExistingCounterWithoutRestartingTheCourseBar() {
        val state = lessonState.copy(lesson = lessonState.lesson!!.copy(segmentStarts = listOf(4, 8)))
        assertEquals(lessonState.progress, state.progress, 0.0001f)
        compose.setContent {
            PompHskAiTheme {
                Box(Modifier.width(320.dp)) {
                    LessonTopBar(progress = state.progress, onOpenPinyinSettings = {},
                        counter = state.studyCounter, onOpenWriter = {})
                }
            }
        }
        compose.onNodeWithText("2/3 · 1/4").assertIsDisplayed()
    }

    @Test fun wordMissionUsesRecognitionAndKeepsThePrivateModelHidden() {
        val base = mission("uz", tiles = false)
        loop.value = base.copy(receipt = base.receipt.copy(
            question = LoopQuestionDto(prompt = "maktab", options = listOf("猫", "学校", "水")),
            presentation = base.receipt.presentation!!.copy(setting = "classroom", turns = emptyList()),
        ))
        render()
        waitForText("学校")
        compose.onNodeWithText("学校").performClick()
        compose.runOnIdle { assertEquals(1, answers.single().first) }
        assertTrue(compose.onAllNodesWithText("xuéxiào").fetchSemanticsNodes().isEmpty())
    }

    @Test fun aMissionWaitsNeutrallyAndAnUncheckedAnswerStillMovesOn() {
        loop.value = mission("uz", tiles = false).copy(checking = true, selectedIndex = 0)
        render()
        waitForText(strings("uz").getString(R.string.hsk_course_learning_loop_checking))
        compose.onNodeWithText("我是茶。").assertIsNotEnabled()
        // No verdict and no model while the server decides.
        assertTrue(compose.onAllNodesWithText(strings("uz").getString(R.string.hsk_course_learning_loop_model)).fetchSemanticsNodes().isEmpty())

        compose.runOnIdle { loop.value = loop.value.copy(checking = false, unchecked = true) }
        val next = strings("uz").getString(R.string.hsk_course_next)
        waitForText(strings("uz").getString(R.string.hsk_course_learning_loop_unchecked))
        compose.onNodeWithText(next).performClick()
        assertEquals(1, continues)
    }

    @Test fun missionTilesAnswerOnceTheLineIsFull() {
        loop.value = mission("uz", tiles = true)
        render()
        waitForText("Choy so‘rang")
        for (token in listOf("我", "要", "茶。")) {
            compose.onNodeWithText(token).performScrollTo().performClick()
        }
        assertEquals(listOf<Pair<Int?, List<String>?>>(null to listOf("我", "要", "茶。")), answers)
    }

    @Test fun aProbeIsTheLessonsOwnQuestionAndStaysNeutralUntilTheVerdict() {
        loop.value = probe()
        render()
        val uz = strings("uz")
        waitForText(uz.getString(R.string.hsk_course_lesson_flow_meaning_question))
        compose.onNodeWithText("茶").assertIsDisplayed()
        compose.onNodeWithText("chá").assertIsDisplayed()
        // No scene, partner or task label: the same plain question in both arms.
        for (label in listOf(R.string.hsk_course_learning_loop_scene, R.string.hsk_course_learning_loop_mission)) {
            assertTrue(compose.onAllNodesWithText(uz.getString(label)).fetchSemanticsNodes().isEmpty())
        }
        compose.onNodeWithText("suv").performScrollTo().performClick()
        assertEquals(listOf<Pair<Int?, List<String>?>>(1 to null), answers)

        compose.runOnIdle { loop.value = loop.value.copy(checking = true, selectedIndex = 1) }
        waitForText(uz.getString(R.string.hsk_course_learning_loop_checking))
        compose.onNodeWithText("choy").assertIsNotEnabled()
        val next = uz.getString(R.string.hsk_common_action_continue)
        assertTrue("no verdict and no way on before the server's", compose.onAllNodesWithText(next).fetchSemanticsNodes().isEmpty())

        compose.runOnIdle { loop.value = loop.value.copy(checking = false, correct = false, correctIndex = 0) }
        waitForText(next)
        compose.onAllNodes(hasClickAction() and hasText(next)).fetchSemanticsNodes().let { assertEquals(1, it.size) }
        compose.onNodeWithText(next).performClick()
        assertEquals(1, continues)
        assertTrue("a probe says nothing by itself", spoken.isEmpty())
    }

    @Test fun everyStateHasNativeEvidenceInEachLanguageAndWidth() {
        evidence.mkdirs()
        render()
        var shots = 0
        for (tag in listOf("uz", "ru", "tg")) for (phone in listOf(320, 430)) {
            for ((name, state) in listOf(
                "scene" to scene(tag),
                "scene-answered" to answered(scene(tag)),
                "mission-tiles" to mission(tag, tiles = true),
                "mission-checking" to mission(tag, tiles = false).copy(checking = true, selectedIndex = 1),
                "probe-checking" to probe(tag).copy(checking = true, selectedIndex = 1),
                "probe-answered" to probe(tag).copy(selectedIndex = 1, correct = false, correctIndex = 0),
            )) {
                compose.runOnIdle { language.value = tag; width.value = phone; loop.value = state }
                waitForText(
                    when {
                        name == "scene-answered" -> "太好了！"
                        state.isProbe -> "茶"
                        else -> state.turns.last().zh
                    },
                )
                compose.mainClock.advanceTimeBy(2_000)
                // Hold the frame clock so the idle character and typing dots
                // cannot keep a slow emulator from finishing the capture draw.
                compose.mainClock.autoAdvance = false
                compose.waitForIdle()
                compose.onNodeWithTag("loop-root").assertWidthIsEqualTo(phone.dp)
                val bitmap = compose.onNodeWithTag("loop-root").captureToImage().asAndroidBitmap()
                File(evidence, "$tag-$phone-$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
                compose.mainClock.autoAdvance = true
                shots++
            }
        }
        assertEquals(36, shots)
    }

    private fun scene(tag: String) = LearningLoopCardState(
        receipt = LoopReceiptDto(
            id = "scene-$tag",
            purpose = "formative",
            keyExposed = true,
            question = LoopQuestionDto(options = listOf("我很好。", "再见。", "谢谢。"), answerIndex = 0),
            presentation = LoopPresentationDto(
                family = "scene",
                sceneLabel = when (tag) { "ru" -> "Кафе"; "tg" -> "Қаҳвахона"; else -> "Kafe" },
                setting = "cafe",
                partner = "monkey",
                turns = listOf(
                    LoopTurnDto("A", "你好吗？", "nǐ hǎo ma?", when (tag) { "ru" -> "Как дела?"; "tg" -> "Чӣ хел шумо?"; else -> "Qalaysiz?" }),
                ),
            ),
        ),
        family = LearningLoopCardState.FAMILY_SCENE,
        purpose = "formative",
    )

    /** A common probe's public receipt: no key, no scene. */
    private fun probe(tag: String = "uz") = LearningLoopCardState(
        receipt = LoopReceiptDto(
            id = "probe-$tag",
            purpose = "probe_immediate",
            keyExposed = false,
            question = LoopQuestionDto(
                prompt = "茶",
                pinyin = "chá",
                options = when (tag) {
                    "ru" -> listOf("чай", "вода", "хлеб", "рис")
                    "tg" -> listOf("чой", "об", "нон", "биринҷ")
                    else -> listOf("choy", "suv", "non", "guruch")
                },
            ),
        ),
        family = LearningLoopCardState.FAMILY_PROBE,
        purpose = "probe_immediate",
    )

    private fun answered(state: LearningLoopCardState) = state.copy(
        selectedIndex = 0,
        correct = true,
        correctIndex = 0,
        model = LoopTurnDto("B", "我很好。", "wǒ hěn hǎo.", "Yaxshiman."),
        continuation = listOf(LoopTurnDto("A", "太好了！", "tài hǎo le!", "Juda yaxshi!")),
    )

    private fun mission(tag: String, tiles: Boolean) = LearningLoopCardState(
        receipt = LoopReceiptDto(
            id = "mission-$tag-$tiles",
            purpose = "mission",
            keyExposed = false,
            question = LoopQuestionDto(
                prompt = when (tag) { "ru" -> "Попросите чай"; "tg" -> "Чой пурсед"; else -> "Choy so‘rang" },
                options = if (tiles) null else listOf("我要茶。", "我是茶。", "茶我要。"),
                tokens = if (tiles) listOf("我", "要", "茶。") else null,
            ),
            presentation = LoopPresentationDto(
                family = "mission",
                sceneLabel = when (tag) { "ru" -> "Кафе"; "tg" -> "Қаҳвахона"; else -> "Kafe" },
                setting = "cafe",
                partner = "rabbit",
                turns = listOf(
                    LoopTurnDto("A", "你要什么？", "nǐ yào shénme?", when (tag) { "ru" -> "Что вы будете?"; "tg" -> "Шумо чӣ мехоҳед?"; else -> "Nima olasiz?" }),
                ),
            ),
        ),
        family = LearningLoopCardState.FAMILY_MISSION,
        purpose = "mission",
    )
}
