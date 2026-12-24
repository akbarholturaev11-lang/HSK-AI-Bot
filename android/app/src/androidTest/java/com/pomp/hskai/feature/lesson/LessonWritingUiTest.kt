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
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.getBoundsInRoot
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performImeAction
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.height
import androidx.compose.ui.unit.width
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompTypography
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.pompColorScheme
import com.pomp.hskai.core.hanzi.HanziGrid
import com.pomp.hskai.core.settings.PinyinVisibility
import com.pomp.hskai.domain.model.BlocksTask
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.HanziBlock
import com.pomp.hskai.domain.model.Lesson
import com.pomp.hskai.domain.model.LessonSection
import com.pomp.hskai.domain.model.TypingTask
import com.pomp.hskai.domain.model.WritingTask
import java.io.File
import java.util.Locale
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** A character drawn in a lesson on a real renderer, with a real touch. */
@RunWith(AndroidJUnit4::class)
class LessonWritingUiTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val base = InstrumentationRegistry.getInstrumentation().targetContext
    private val evidence = File(base.getExternalFilesDir(null), "writing-qa").apply { mkdirs() }

    private var locale by mutableStateOf("uz")
    private var width by mutableStateOf(390)
    private var height by mutableStateOf(780)
    private var type by mutableStateOf(1f)
    private var dark by mutableStateOf(false)
    private var writing by mutableStateOf<LessonWritingState?>(null)
    private var skipped = 0
    private var continued = 0
    private var typing by mutableStateOf<TypingTask?>(null)
    private var blocks by mutableStateOf<BlocksTask?>(null)
    private var answer by mutableStateOf<AnswerState>(AnswerState.Unanswered)
    private var built: List<String>? = null
    private val said = mutableListOf<String>()

    @After fun light() = PompColors.useDarkTheme(false)

    private fun task(recall: Boolean = false): WritingTask {
        val raw = JSONObject(base.assets.open("strokes/${'空'.code}.json").bufferedReader().use { it.readText() })
        val strokes = raw.getJSONArray("strokes")
        val medians = raw.getJSONArray("medians")
        return WritingTask(
            recall = recall, char = "空", hanzi = "有空儿", pinyin = "yǒu kòngr", meaning = "bo'sh vaqt", given = if (recall) 4 else 0,
            outlines = List(strokes.length()) { strokes.getString(it) },
            medians = List(medians.length()) { i -> medians.getJSONArray(i).let { m -> List(m.length()) { j -> m.getJSONArray(j).let { it.getDouble(0).toFloat() to it.getDouble(1).toFloat() } } } },
        )
    }

    private fun state() = LessonUiState(
        isLoading = false, cardIndex = 4, rhythm = LessonRhythm(run = 5), writing = writing, typing = typing, blocks = blocks, answer = answer,
        lesson = Lesson("hsk1", 1, 1, 1, 1, false, "你好", "nǐ hǎo", listOf(LessonSection(1, "Mashq", "practice", List(12) {
            if (blocks != null) ChoiceCard("writing:$it", ChoiceKind.LISTENING, "Eshitganingizni tanlang", "", listOf("没关系！", "好"), 0, "Hech gap emas!", audioText = "没关系！")
            else ChoiceCard("writing:$it", ChoiceKind.MEANING, "Ma'nosi nima?", "你", listOf("siz", "sen"), 1, "")
        }))),
    )

    private fun render(start: LessonWritingState?) {
        writing = start
        compose.setContent {
            val config = Configuration(LocalConfiguration.current).apply {
                setLocale(Locale.forLanguageTag(this@LessonWritingUiTest.locale)); screenWidthDp = this@LessonWritingUiTest.width; screenHeightDp = this@LessonWritingUiTest.height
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
                                state = state(), pinyin = PinyinVisibility.ALL,
                                onAnswerChoice = { _, _ -> }, onAnswerBuilder = { _, _ -> }, onAnswerPairs = {}, onAcknowledge = {}, onAdvance = {},
                                onPlayAudio = { said += it }, onPlaySlowAudio = { said += "slow $it" }, onSpeakPronunciation = {}, onSkipPronunciation = {}, onRetryCompletion = {}, onOpenPinyinSettings = {},
                                onOpenWriter = {}, onShowWriterCharacter = {}, onCloseWriter = {}, onExit = {},
                                onDrawStroke = { points -> writing = writing?.judge(points) },
                                onSkipWriting = { skipped++ }, onContinueWriting = { continued++ },
                                onNoPinyinKeyboard = { skipped++; typing = null }, onContinueTyping = { continued++ },
                                onAnswerBlocks = { built = it; answer = AnswerState.Checked(it == blocks?.answer, "没关系！ — Hech gap emas!") },
                            )
                        }
                    }
                }
            }
        }
        compose.waitForIdle()
    }

    private fun draw(points: List<Pair<Float, Float>>) {
        compose.onNodeWithTag(WRITING_SQUARE_TAG).performTouchInput {
            val room = this.width * MARGIN
            val side = this.width - 2 * room
            val spots = points.map { HanziGrid.toCanvas(Offset(it.first, it.second), side) + Offset(room, room) }
            down(spots.first())
            spots.zipWithNext().forEach { (a, b) -> repeat(4) { moveTo(a + (b - a) * ((it + 1) / 4f)) } }
            up()
        }
        compose.waitForIdle()
    }

    private fun shoot(name: String) {
        compose.waitForIdle()
        // The pictures are for the eye: a busy machine that cannot take one says nothing about the card.
        val image = runCatching { compose.onNodeWithTag("screen").captureToImage().asAndroidBitmap() }.getOrNull() ?: return
        File(evidence, "$name.png").outputStream().use { image.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun text(id: Int, vararg args: Any): String {
        val config = Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(this@LessonWritingUiTest.locale)) }
        return base.createConfigurationContext(config).getString(id, *args)
    }

    @Test
    fun aFingerDrawsTheWholeCharacterAndTheLessonGoesOn() {
        val task = task()
        render(LessonWritingState(task))
        compose.onNodeWithText(text(R.string.writing_card_trace, "bo'sh vaqt")).assertIsDisplayed()
        compose.onNode(hasText(text(R.string.hsk_course_check), ignoreCase = true) and hasClickAction()).assertIsNotEnabled()
        shoot("1-trace")
        task.medians.forEachIndexed { index, median ->
            assertEquals(index, writing?.index)
            draw(median)
            if (index == 3) shoot("2-half")
        }
        assertTrue(writing?.done == true)
        compose.waitUntil(5_000) { compose.onAllNodesWithTextCount(text(R.string.hsk_common_action_continue)) > 0 }
        shoot("3-done")
        compose.onNode(hasText(text(R.string.hsk_common_action_continue), ignoreCase = true) and hasClickAction()).performClick()
        assertEquals(1, continued)
    }

    private fun androidx.compose.ui.test.junit4.ComposeTestRule.onAllNodesWithTextCount(value: String) =
        onAllNodes(hasText(value, ignoreCase = true)).fetchSemanticsNodes().size

    @Test
    fun aWrongEndIsNamedAndTheThirdMissIsWrittenByTheCard() {
        val task = task()
        render(LessonWritingState(task))
        draw(task.medians[0].reversed())
        assertEquals(1, writing?.misses)
        compose.onNodeWithText(text(R.string.writing_miss_backwards)).assertIsDisplayed()
        repeat(2) { draw(listOf(900f to -80f, 940f to 60f)) }
        assertTrue(writing?.telling == true)
        shoot("4-told")
        draw(task.medians[0])
        assertEquals("the finger waits while the card draws", 0, writing?.index)
        compose.runOnUiThread { writing = writing?.told() }
        draw(task.medians[1])
        assertEquals(2, writing?.index)
        compose.onNodeWithTag(WRITING_SKIP_TAG).performClick()
        assertEquals(1, skipped)
    }

    @Test
    fun theMissingStrokesFitEveryScreen() {
        render(LessonWritingState(task(recall = true)))
        val looks = listOf(
            Look("uz", 390, 780), Look("ru", 320, 568), Look("tg", 360, 640), Look("ru", 390, 780, type = 1.5f), Look("uz", 390, 780, dark = true),
        )
        looks.forEachIndexed { index, look ->
            compose.runOnUiThread { locale = look.locale; width = look.width; height = look.height; type = look.type; dark = look.dark }
            compose.waitForIdle()
            compose.onNodeWithText(text(R.string.writing_card_recall)).assertIsDisplayed()
            val square = compose.onNodeWithTag(WRITING_SQUARE_TAG).getBoundsInRoot()
            val skip = compose.onNodeWithTag(WRITING_SKIP_TAG).getBoundsInRoot()
            val screen = compose.onNodeWithTag("screen").getBoundsInRoot()
            assertTrue("$look $square", square.width >= 180.dp && (square.width - square.height).value in -1f..1f)
            assertTrue("$look $square $skip", (square.bottom <= skip.top || skip.bottom <= square.top) && skip.bottom < screen.bottom && skip.right <= screen.right)
            shoot("5-recall-$index-${look.locale}")
        }
        assertFalse(writing?.done == true)
    }

    private fun button(id: Int) = compose.onNode(hasText(text(id), ignoreCase = true) and hasClickAction())

    /** A device with a keyboard of its own shows none, so this only waits. */
    private fun keyboardUp() {
        runCatching {
            compose.waitUntil(4_000) {
                ViewCompat.getRootWindowInsets(compose.activity.window.decorView)?.isVisible(WindowInsetsCompat.Type.ime()) == true
            }
        }
        compose.waitForIdle()
    }

    /** The phone's own keyboard takes half of the screen; the words still have to be on it. */
    private fun seen(words: String) = compose.waitUntil(5_000) {
        runCatching { compose.onNodeWithText(words).assertIsDisplayed() }.isSuccess
    }

    @Test
    fun aWordIsTypedAndTheThirdWrongOneIsWrittenByTheCard() {
        typing = TypingTask("高兴", "gāoxìng")
        render(null)
        compose.onNodeWithText(text(R.string.writing_card_type)).assertIsDisplayed()
        button(R.string.hsk_course_check).assertIsNotEnabled()
        shoot("6-type")
        val field = compose.onNodeWithTag(TYPING_FIELD_TAG)
        field.performTextReplacement("gaoxing")
        keyboardUp()
        button(R.string.hsk_course_check).performClick()
        seen(text(R.string.writing_card_type_latin))
        shoot("6-type-latin")
        field.performTextReplacement("兴高")
        button(R.string.hsk_course_check).performClick()
        seen(text(R.string.hsk_course_test_exam_tf_false))
        shoot("7-type-wrong")
        field.performTextReplacement(" 高兴。")
        field.performImeAction()
        compose.waitUntil(5_000) { compose.onAllNodesWithTextCount(text(R.string.hsk_common_action_continue)) > 0 }
        shoot("8-type-right")
        button(R.string.hsk_common_action_continue).performClick()
        assertEquals(1, continued)

        compose.runOnUiThread { typing = TypingTask("谢谢", "xièxie") }
        compose.waitForIdle()
        repeat(3) {
            field.performTextReplacement("错")
            button(R.string.hsk_course_check).performClick()
            compose.waitForIdle()
        }
        seen(text(R.string.hsk_common_action_done))
    }

    @Test
    fun aPhoneWithoutAPinyinKeyboardGetsTheOrdinaryCard() {
        typing = TypingTask("高兴", "gāoxìng")
        render(null)
        compose.onNodeWithTag(TYPING_NO_KEYBOARD_TAG).performClick()
        compose.waitForIdle()
        assertEquals(1, skipped)
        compose.onNodeWithText("siz").assertExists()
    }

    private val phrase = BlocksTask("没关系！", listOf("没", "关", "系"), listOf("系" to "xi", "没" to "méi", "不" to "bù", "起" to "qǐ", "关" to "guān", "对" to "duì").map { HanziBlock(it.first, it.second) })

    private fun tap(zh: String, place: String = BLOCKS_BANK_TAG) =
        compose.onNode(hasText(zh) and hasClickAction() and hasAnyAncestor(hasTestTag(place))).performScrollTo().performClick()

    @Test
    fun blocksAreHeardPutInOrderAndChecked() {
        blocks = phrase
        render(null)
        compose.onNodeWithText(text(R.string.writing_card_blocks)).assertIsDisplayed()
        compose.waitUntil(5_000) { said.isNotEmpty() }
        compose.onNodeWithTag(BLOCKS_SLOW_TAG).performClick()
        assertEquals(listOf("没关系！", "slow 没关系！"), said)
        button(R.string.hsk_course_check).assertIsNotEnabled()
        tap("没"); tap("不")
        shoot("9-blocks")
        tap("不", BLOCKS_LINE_TAG)
        tap("关"); tap("系")
        button(R.string.hsk_course_check).assertIsEnabled()
        // A full line takes no more.
        compose.onNode(hasText("对") and hasClickAction()).assertIsNotEnabled()
        shoot("10-blocks-full")
        button(R.string.hsk_course_check).performClick()
        assertEquals(listOf("没", "关", "系"), built)
        shoot("11-blocks-right")
    }

    @Test
    fun theNewCardsFitEveryScreen() {
        render(null)
        val looks = listOf(Look("uz", 390, 780), Look("ru", 320, 568), Look("tg", 360, 640), Look("ru", 390, 780, type = 1.5f), Look("uz", 390, 780, dark = true))
        for (kind in listOf("type", "blocks")) looks.forEachIndexed { index, look ->
            compose.runOnUiThread {
                locale = look.locale; width = look.width; height = look.height; type = look.type; dark = look.dark
                typing = TypingTask("高兴", "gāoxìng").takeIf { kind == "type" }
                blocks = phrase.takeIf { kind == "blocks" }
            }
            compose.waitForIdle()
            val screen = compose.onNodeWithTag("screen").getBoundsInRoot()
            val check = button(R.string.hsk_course_check).getBoundsInRoot()
            val around = compose.onNodeWithTag(if (kind == "type") TYPING_NO_KEYBOARD_TAG else "rhythm-mute").getBoundsInRoot()
            assertTrue("$kind $look $check $around", check.bottom <= screen.bottom && around.bottom <= check.top + 1.dp && check.right <= screen.right)
            compose.onNodeWithText(text(if (kind == "type") R.string.writing_card_type else R.string.writing_card_blocks)).assertIsDisplayed()
            shoot("12-$kind-$index-${look.locale}")
        }
    }

    private data class Look(val locale: String, val width: Int, val height: Int, val type: Float = 1f, val dark: Boolean = false)
}
