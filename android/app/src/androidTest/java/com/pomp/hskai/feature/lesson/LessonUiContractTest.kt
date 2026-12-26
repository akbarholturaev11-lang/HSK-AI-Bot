package com.pomp.hskai.feature.lesson

import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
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
import androidx.compose.ui.test.*
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivityResultRegistryOwner
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompTypography
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.design.pompColorScheme
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.settings.PinyinVisibility
import com.pomp.hskai.data.api.AdaptiveItemDto
import com.pomp.hskai.data.api.AdaptiveAnswerResponseDto
import com.pomp.hskai.data.api.MistakeReviewQuestionDto
import com.pomp.hskai.domain.model.*
import com.pomp.hskai.feature.foundation.*
import java.io.File
import java.util.Locale
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** Real Compose screens, local fixture state. No account, network or result writes. */
@RunWith(AndroidJUnit4::class)
class LessonUiContractTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val base = InstrumentationRegistry.getInstrumentation().targetContext
    private var ui by mutableStateOf(LessonUiState())
    private var foundationUi by mutableStateOf<FoundationUiState?>(null)
    private var locale by mutableStateOf("uz")
    private var dark by mutableStateOf(false)
    private var width by mutableStateOf(390)
    private var height by mutableStateOf(780)
    private var fontScale by mutableStateOf(1f)
    private var shell by mutableStateOf(false)
    private var submitted: List<String>? = null
    private var selected: Int? = null
    private val evidence = File(base.getExternalFilesDir(null), "lesson-ui-qa")

    private fun render() {
        compose.setContent {
            val config = Configuration(LocalConfiguration.current).apply {
                setLocale(Locale.forLanguageTag(this@LessonUiContractTest.locale))
                screenWidthDp = width
                screenHeightDp = height
                this.fontScale = this@LessonUiContractTest.fontScale
            }
            val local = base.createConfigurationContext(config)
            val density = LocalDensity.current.density
            SideEffect { PompColors.useDarkTheme(dark) }
            CompositionLocalProvider(LocalContext provides local, LocalConfiguration provides config,
                LocalDensity provides Density(density, fontScale), LocalActivityResultRegistryOwner provides compose.activity,
                LocalCardShell provides shell) {
                MaterialTheme(colorScheme = pompColorScheme(dark, PompColors.paletteFor(dark)), typography = PompTypography) {
                    Box(Modifier.fillMaxSize()) {
                    Box(Modifier.requiredSize(width.dp, height.dp).testTag("lesson-screen")) {
                        val foundation = foundationUi
                        if (foundation != null) FoundationScreen(
                            state = foundation, onChoose = {}, onAddBuilderToken = {}, onUndoBuilderToken = {},
                            onSubmitBuilder = {}, onCheckPronunciation = {}, onSkipSpeaking = {}, onPlayAudio = {},
                            onPlayText = {}, onAdvance = {}, onRetry = {}, onClose = {},
                        ) else LessonScreen(state = ui, pinyin = PinyinVisibility.ALL,
                            onAnswerChoice = { _, index -> selected = index },
                            onAnswerBuilder = { _, tokens -> submitted = tokens },
                            onAnswerPairs = {}, onAcknowledge = {}, onAdvance = {}, onPlayAudio = {},
                            onSpeakPronunciation = {}, onSkipPronunciation = {}, onRetryCompletion = {},
                            onOpenPinyinSettings = {}, onOpenWriter = {}, onShowWriterCharacter = {},
                            onCloseWriter = {}, onExit = {}, onAskAssistant = { _, _ -> })
                    }
                    }
                }
            }
        }
    }
    private fun state(card: LessonCard) = LessonUiState(isLoading = false, cardIndex = 13,
        lesson = Lesson("hsk1", 1, 1, 1, 1, false, "你好", "nǐ hǎo",
            listOf(LessonSection(1, "Practice", "practice", List(18) { card }))))
    private fun choice(kind: ChoiceKind = ChoiceKind.MEANING) = ChoiceCard("ui:$kind", kind,
        "Choose the correct answer", "没关系！", listOf("Nothing to worry about", "Sorry", "Thank you"),
        0, "没关系！ · Méi guānxi!", sentence = "我每天____中文。",
        audioText = if (kind == ChoiceKind.LISTENING) "我学习中文。" else null,
        lines = listOf(DialogLine("A", "你叫什么名字？", false), DialogLine("B", "", true)))
    private fun waitForEntry() {
        val entry = base.createConfigurationContext(Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(this@LessonUiContractTest.locale)) }).getString(R.string.lesson_entry_title)
        compose.waitUntil(5_000) { compose.onAllNodesWithText(entry).fetchSemanticsNodes().isEmpty() }
        compose.waitForIdle()
    }
    @Test fun choiceOnlyGradesAfterOneFixedCheck() {
        val card = choice()
        ui = state(card); render(); waitForEntry()
        val check = base.getString(R.string.hsk_course_check)
        compose.onAllNodesWithText(check).assertCountEquals(1)
        compose.onNodeWithText(check).assertIsNotEnabled()
        compose.onNodeWithText(card.options[1]).performClick().assertIsSelected()
        assertNull(selected)
        compose.onNodeWithText(check).assertIsEnabled().performClick()
        assertEquals(1, selected)
    }
    @Test fun builderPinsOneActionAndKeepsOriginalAnswerTokens() {
        val card = ReverseBuilderCard("reverse", "没关系！", "Méi guānxi!", "Nothing to worry about",
            listOf("Nothing", "to worry about", "Sorry"), listOf("Nothing", "to worry about"), "")
        ui = state(card); render(); waitForEntry()
        val check = base.getString(R.string.hsk_course_check)
        compose.onAllNodesWithText(check).assertCountEquals(1)
        val before = compose.onNodeWithText(check).fetchSemanticsNode().boundsInRoot
        compose.onNodeWithText(check).assertIsNotEnabled()
        compose.onNodeWithText("Nothing").performClick()
        compose.onNodeWithText("to worry about").performClick()
        assertEquals(before.bottom, compose.onNodeWithText(check).fetchSemanticsNode().boundsInRoot.bottom, 1f)
        compose.onNodeWithText(check).performClick()
        assertEquals(listOf("Nothing", "to worry about"), submitted)
        compose.runOnIdle { ui = ui.copy(answer = AnswerState.Checked(true, "没关系！")) }
        compose.onAllNodesWithText(check).assertCountEquals(0)
        compose.onAllNodesWithText(base.getString(R.string.hsk_common_action_continue)).assertCountEquals(1)
    }
    @Test fun listeningDoesNotRevealWrittenAnswerBeforeCheck() {
        val card = choice(ChoiceKind.LISTENING)
        ui = state(card); render(); waitForEntry()
        compose.onAllNodesWithText(card.audioText!!).assertCountEquals(0)
        compose.onAllNodesWithContentDescription(base.getString(R.string.lesson_writer_replay)).assertCountEquals(0)
    }
    @Test fun adaptiveListeningKeepsTranscriptAndPinyinHidden() {
        val question = MistakeReviewQuestionDto(id = "listen", format = "listening_pinyin", prompt = "Listen",
            audioText = "你好", sentence = "你好", pinyin = "nǐ hǎo", options = listOf("nǐ hǎo", "xièxie"), autoplay = true)
        ui = state(choice()).copy(adaptive = AdaptiveReviewState(1, AdaptiveItemDto(id = "listen", question = question)))
        render()
        compose.onAllNodesWithText("你好").assertCountEquals(0)
        // The option is intentional; no second pinyin line gives away the answer.
        compose.onAllNodesWithText("nǐ hǎo").assertCountEquals(1)
    }

    @Test fun pictureKeepsItsStimulusAccessibleWithoutRevealingTheChineseAnswer() {
        val card = PictureReviewCard("picture", listOf(PictureWord("苹果", "píngguǒ", "apple", "🍎")))
        ui = state(card).copy(pictureDeck = PictureDeckState(listOf(0)))
        render(); waitForEntry()
        compose.onAllNodesWithText("苹果").assertCountEquals(0)
        compose.onAllNodesWithText("píngguǒ").assertCountEquals(0)
        compose.onAllNodesWithContentDescription("apple").assertCountEquals(1)
        compose.runOnIdle { ui = ui.copy(pictureDeck = ui.pictureDeck!!.copy(phase = PicturePhase.Reveal(true))) }
        compose.waitUntil(5_000) { compose.onAllNodesWithText("苹果").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithText("苹果").assertIsDisplayed()
    }
    @Test fun lessonMicrophonesStayInTheBottomThumbAreaAcrossLanguagesAndTextSizes() {
        val pronunciation = PronunciationCard("pron-bottom", "没关系！", "Méi guānxi!", "Hammasi joyida. ".repeat(12))
        val picture = PictureReviewCard("picture-bottom", listOf(PictureWord("苹果", "píngguǒ", "apple", "🍎")))
        val foundation = FoundationUiState(loading = false, cards = listOf(FoundationCard(
            type = "speak", id = "foundation-bottom", title = "Repeat", text = "", prompt = "", audioText = "你好",
            naturalPinyin = "", example = FoundationExample("你好", "nǐ hǎo", "Salom"), examples = emptyList(),
            options = emptyList(), correctIndex = null, tokens = emptyList(), answerTokens = emptyList(),
            explanation = "", objectiveId = null, optional = true, objectives = emptyList())))
        ui = state(pronunciation); render(); waitForEntry()
        evidence.mkdirs()
        val records = mutableListOf<String>()
        for (language in listOf("uz", "ru", "tg")) for (large in listOf(false, true)) {
            compose.runOnIdle {
                locale = language; width = if (large) 320 else 390; height = if (large) 640 else 780
                fontScale = if (large) 2f else 1f
            }
            for ((name, next) in listOf("pronunciation" to state(pronunciation),
                    "picture" to state(picture).copy(pictureDeck = PictureDeckState(listOf(0))),
                    "foundation" to state(pronunciation))) {
                compose.runOnIdle { ui = next; foundationUi = foundation.takeIf { name == "foundation" } }
                val local = base.createConfigurationContext(Configuration(base.resources.configuration).apply {
                    setLocale(Locale.forLanguageTag(language))
                })
                val mic = compose.onNodeWithContentDescription(local.getString(R.string.hsk_course_course_voice_inline_a11y_mic))
                mic.assertIsDisplayed()
                val screen = compose.onNodeWithTag("lesson-screen").fetchSemanticsNode().boundsInRoot
                val bounds = mic.fetchSemanticsNode().boundsInRoot
                assertTrue("$name/$language/$large: $bounds outside bottom area $screen",
                    bounds.center.y > screen.top + screen.height * .55f && bounds.bottom < screen.bottom)
                compose.onAllNodesWithContentDescription(local.getString(R.string.hsk_course_course_voice_inline_a11y_mic)).assertCountEquals(1)
                if (!large && language == "uz") capture("bottom-$name", records)
            }
        }
    }
    @Test fun everyScreenHasNativeEvidenceAcrossLocalesThemesAndLargeType() {
        evidence.mkdirs(); ui = state(choice()); render(); waitForEntry()
        val records = mutableListOf<String>()
        for (language in listOf("uz", "ru", "tg")) for (night in listOf(false, true)) for (preset in 0..3) {
            val large = preset == 3
            val phoneWidth = listOf(320, 390, 430, 320)[preset]
            val phoneHeight = if (phoneWidth == 320) 640 else if (phoneWidth == 390) 780 else 860
            compose.runOnIdle {
                locale = language; dark = night; width = phoneWidth
                height = phoneHeight; fontScale = if (large) 2f else 1f
            }
            for ((name, next) in scenarios(language)) {
                val gradedChoice = next.currentCard as? ChoiceCard
                val verdict = next.answer as? AnswerState.Checked
                compose.runOnIdle {
                    ui = if (gradedChoice != null && verdict != null) next.copy(answer = AnswerState.Unanswered) else next
                }
                if (!next.isLoading && next.currentCard != null && next.outcome is LessonOutcome.InProgress && next.adaptive == null) waitForEntry()
                compose.waitForIdle()
                if (gradedChoice != null && verdict != null) {
                    val picked = if (verdict.isCorrect) gradedChoice.correctIndex else (gradedChoice.correctIndex + 1) % gradedChoice.options.size
                    compose.onNodeWithText(gradedChoice.options[picked]).performScrollTo().performClick()
                    compose.runOnIdle { ui = next }
                }
                (next.currentCard as? NewWordCard)?.let { word ->
                    compose.waitUntil(4_000) { compose.onAllNodesWithText(word.meaning).fetchSemanticsNodes().isNotEmpty() }
                }
                if (name == "choice-selected") compose.onNodeWithText((next.currentCard as ChoiceCard).options[1]).performClick()
                capture("$language-${if (night) "dark" else "light"}-${phoneWidth}-${if (large) "200" else "100"}-$name", records)
            }
        }
        File(evidence, "screens.txt").writeText(records.joinToString("\n"))
        assertTrue(records.size >= 3 * 2 * 4 * scenarios("uz").size)
    }
    /** The shared card shell: every card kind, three languages, small and wide, both themes, 200% type. */
    @Test fun sharedShellHasNativeEvidenceAcrossLocalesThemesAndLargeType() {
        evidence.mkdirs(); shell = true; ui = state(choice()); render(); waitForEntry()
        val records = mutableListOf<String>()
        val presets = listOf(Triple("uz", 390, false), Triple("ru", 320, false), Triple("tg", 430, true), Triple("ru", 320, true))
        presets.forEachIndexed { index, (language, phoneWidth, night) ->
            val large = index == 3
            compose.runOnIdle {
                locale = language; dark = night; width = phoneWidth
                height = if (phoneWidth == 320) 640 else 820; fontScale = if (large) 2f else 1f
            }
            for ((name, next) in scenarios(language)) {
                compose.runOnIdle { ui = next }
                if (!next.isLoading && next.currentCard != null && next.outcome is LessonOutcome.InProgress && next.adaptive == null) waitForEntry()
                (next.currentCard as? NewWordCard)?.let { word ->
                    compose.waitUntil(4_000) { compose.onAllNodesWithText(word.meaning).fetchSemanticsNodes().isNotEmpty() }
                }
                capture("shell-$language-${if (night) "dark" else "light"}-$phoneWidth-${if (large) "200" else "100"}-$name", records)
            }
        }
        assertTrue(records.size >= presets.size * scenarios("uz").size)
    }

    @Test fun sharedShellKeepsTheAnswerRulesAndHidesWhatWouldGiveTheAnswerAway() {
        shell = true
        val reading = choice(ChoiceKind.PINYIN).copy(prompt = "你 talaffuzini tanlang:", options = listOf("nǐ", "hǎo"))
        ui = state(reading); render(); waitForEntry()
        val check = base.getString(R.string.hsk_course_check).uppercase()
        val play = base.getString(R.string.lesson_play_audio)
        // The bubble asks about the word only; its sound would be the answer.
        compose.onNodeWithText("你").assertIsDisplayed()
        compose.onAllNodesWithContentDescription(play).assertCountEquals(0)
        compose.onNodeWithText(check).assertIsNotEnabled()
        compose.onNodeWithText("hǎo").performClick().assertIsSelected()
        assertNull(selected)
        compose.onNodeWithText(check).assertIsEnabled().performClick()
        assertEquals(1, selected)
        // A meaning question may be heard.
        compose.runOnIdle { ui = state(choice().copy(prompt = "你 so'zining ma'nosini tanlang:")) }
        compose.onAllNodesWithContentDescription(play).assertCountEquals(1)
        // A used tile leaves its place empty and cannot be laid twice.
        val card = ReverseBuilderCard("reverse", "没关系！", "Méi guānxi!", "", listOf("Nothing", "to worry about", "Sorry"),
            listOf("Nothing", "to worry about"), "")
        compose.runOnIdle { ui = state(card) }
        compose.onNodeWithText("Nothing").performClick()
        compose.onAllNodesWithText("Nothing").assertCountEquals(1)
        compose.onNodeWithText("to worry about").performClick()
        compose.onNodeWithText(check).performClick()
        assertEquals(listOf("Nothing", "to worry about"), submitted)
    }

    /** 360 x 640: the bank once began under the button, so the word that was needed could not be seen. */
    @Test fun aShortPhoneShowsEveryTileAboveTheButton() {
        shell = true; width = 360; height = 640
        ui = state(choice()); render(); waitForEntry()
        val check = base.getString(R.string.hsk_course_check).uppercase()
        val words = listOf("Hech", "salom", "Kechirasiz", "Hammangizga")
        val hanzi = listOf("喜欢", "我", "中文", "学习")
        val laying = scenarios("uz").toMap()
        val cards = listOf(
            words to state(ReverseBuilderCard("reverse", "你们好！", "Nǐmen hǎo!", "", words, listOf("Hammangizga", "salom"), "")),
            hanzi to laying.getValue("adaptive-sentence_builder"),
            hanzi to laying.getValue("adaptive-listen_builder"),
        )
        for ((tiles, next) in cards) {
            compose.runOnIdle { ui = next }
            compose.waitForIdle()
            val top = compose.onNodeWithText(check).getUnclippedBoundsInRoot().top
            for (tile in tiles) {
                val bottom = compose.onNodeWithText(tile).getUnclippedBoundsInRoot().bottom
                assertTrue("$tile ends at $bottom, the button begins at $top", bottom <= top)
            }
        }
    }

    @Test fun aSwitchChangedOnTheServerWaitsForTheNextLesson() {
        ui = state(choice()); render(); waitForEntry()
        val plain = base.getString(R.string.hsk_course_check)
        compose.onNodeWithText(plain).assertIsDisplayed()
        compose.runOnIdle { shell = true }
        compose.onNodeWithText(plain).assertIsDisplayed()
        compose.runOnIdle { ui = ui.copy(lesson = ui.lesson!!.copy(order = 2)) }
        waitForEntry()
        compose.onNodeWithText(plain.uppercase()).assertIsDisplayed()
    }

    /**
     * A still frame of the lesson screen. The frame clock is held while it is
     * drawn, so looping motion (characters, rain) cannot keep a slow emulator
     * from finishing the capture draw.
     */
    private fun still(): Bitmap {
        compose.mainClock.autoAdvance = false
        try {
            compose.waitForIdle()
            return compose.onNodeWithTag("lesson-screen").captureToImage().asAndroidBitmap()
        } finally {
            compose.mainClock.autoAdvance = true
        }
    }

    private fun capture(name: String, records: MutableList<String>) {
        val file = "$name.png"
        still().let { bitmap ->
            File(evidence, file).outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
        val actions = compose.onAllNodes(hasClickAction()).fetchSemanticsNodes()
        val texts = compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsActions.GetTextLayoutResult), useUnmergedTree = true).fetchSemanticsNodes()
        compose.runOnIdle {
            // Read measured layouts on their UI owner thread, in one snapshot.
            // A partly scrolled target still retains its complete native size.
            actions.forEach { node ->
                val layout = node.layoutInfo
                val minimum = 48f * layout.density.density - 1f
                assertTrue("$file narrow target ${node.id}: ${layout.width}", layout.width >= minimum)
                assertTrue("$file short target ${node.id}: ${layout.height}", layout.height >= minimum)
            }
            texts.forEach { node ->
                val layouts = mutableListOf<TextLayoutResult>()
                node.config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
                layouts.forEach { result ->
                    // Paragraph alignment and subpixel rounding are not clipping.
                    val clipped = result.didOverflowHeight || (0 until result.lineCount).any {
                        result.getLineRight(it) - result.getLineLeft(it) > result.size.width + 1f || result.isLineEllipsized(it)
                    }
                    assertFalse("$file clipped text: ${result.layoutInput.text}", clipped)
                }
            }
        }
        records += file
        val scrolls = compose.onAllNodes(hasScrollAction())
        val scrollNodes = scrolls.fetchSemanticsNodes()
        val overflowing = scrollNodes.indices.filter { index ->
            val range = scrollNodes[index].config.getOrElseNullable(androidx.compose.ui.semantics.SemanticsProperties.VerticalScrollAxisRange) { null }
            range != null && range.maxValue() > 0f
        }
        if (overflowing.isEmpty()) return
        for (index in overflowing) {
            scrolls[index].performSemanticsAction(SemanticsActions.ScrollBy) { it(0f, 10_000f) }
        }
        val bottom = file.removeSuffix(".png") + "-bottom.png"
        still().let { bitmap ->
            File(evidence, bottom).outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
        records += bottom
        for (index in overflowing) {
            scrolls[index].performSemanticsAction(SemanticsActions.ScrollBy) { it(0f, -10_000f) }
        }
    }

    @Test fun completionScenesHaveNativeEvidenceIncludingStreakRankAndLearningReview() {
        evidence.mkdirs(); ui = state(choice()); render(); waitForEntry()
        val records = mutableListOf<String>()
        val result = LessonOutcome.Completed(4, 5, false,
            com.pomp.hskai.data.api.CourseGamificationDto(awardedXp = 20), elapsedSeconds = 95)
        val board = LessonRankBoard(listOf(
            LessonRankRow(9, "A", "Aziza", 240, false),
            LessonRankRow(10, "M", "Malika", 220, true),
            LessonRankRow(11, "B", "Bobur", 210, false),
        ), "Bobur")
        for (language in listOf("uz", "ru", "tg")) for (night in listOf(false, true)) for (preset in 0..3) {
            val large = preset == 3
            val phoneWidth = listOf(320, 390, 430, 320)[preset]
            compose.runOnIdle {
                locale = language; dark = night; width = phoneWidth
                height = if (phoneWidth == 320) 640 else if (phoneWidth == 390) 780 else 860
                fontScale = if (large) 2f else 1f
            }
            val context = base.createConfigurationContext(Configuration(base.resources.configuration).apply {
                setLocale(Locale.forLanguageTag(language))
            })
            val continueText = context.getString(R.string.hsk_common_action_continue)
            val backText = context.getString(R.string.lesson_back_to_course)
            val review = LessonLearningResult(
                context.getString(R.string.lesson_done_title), "你好 · nǐ hǎo",
                com.pomp.hskai.data.api.CourseLearningReviewDto("我每天____中文。", "我每天学习中文。"),
            )
            val (statement, translation, next) = when (language) {
                "ru" -> Triple("Вы можете заказать чай в кафе", "Мне, пожалуйста, чашку чая.", "Как спросить цену?")
                "tg" -> Triple("Шумо дар қаҳвахона чой фармуда метавонед", "Як пиёла чой диҳед.", "Нархро чӣ тавр мепурсед?")
                else -> Triple("Kafeda choy so‘ray olasiz", "Bir piyola choy bering.", "Narxni qanday so‘raysiz?")
            }
            val loop = com.pomp.hskai.data.api.LearningLoopResult(
                mission = com.pomp.hskai.data.api.LearningLoopMission(
                    statement = statement, demonstrated = true, tiles = true,
                    zh = "我要一杯茶。", pinyin = "wǒ yào yì bēi chá.", translation = translation,
                ),
                goal = com.pomp.hskai.data.api.LearningLoopGoal.Exam(level = "hsk1", seen = 40, total = 150),
                newWords = 3,
                nextQuestion = next,
            )
            for (name in listOf("completed", "completed-checkpoint", "completed-learning-review", "completed-loop-mission", "completed-streak", "completed-rank", "completed-rank-fallback")) {
                val outcome = when (name) {
                    "completed-streak" -> result.copy(gamification = result.gamification.copy(streak = 7, previousStreak = 6, longestStreak = 7, streakUpdated = true))
                    "completed-rank", "completed-rank-fallback" -> result.copy(rankBefore = 12, rankAfter = 10)
                    "completed-learning-review" -> result.copy(learningResult = review)
                    "completed-loop-mission" -> result.copy(learningResult = review, learningLoop = loop)
                    else -> result
                }
                compose.runOnIdle {
                    // Leave the celebration branch so even the same outcome starts a fresh queue.
                    ui = state(choice())
                }
                compose.waitForIdle()
                compose.runOnIdle {
                    val lessonState = state(choice())
                    ui = lessonState.copy(
                        lesson = lessonState.lesson!!.copy(isCheckpoint = name == "completed-checkpoint"),
                        outcome = outcome,
                        rankBoard = if (name == "completed-rank") board else null,
                    )
                }
                compose.waitForIdle()
                if (name in setOf("completed-streak", "completed-rank", "completed-rank-fallback")) {
                    compose.waitUntil(5_000) { compose.onAllNodesWithText(continueText).fetchSemanticsNodes().isNotEmpty() }
                    compose.onNodeWithText(continueText).performClick()
                    compose.waitUntil(5_000) { compose.onAllNodesWithText(backText).fetchSemanticsNodes().isNotEmpty() }
                }
                compose.waitForIdle()
                if (name == "completed-learning-review" || name == "completed-loop-mission") {
                    // Step one is the result alone; what was learned is its own second step.
                    compose.waitUntil(5_000) { compose.onAllNodesWithText(continueText).fetchSemanticsNodes().isNotEmpty() }
                    compose.onAllNodesWithText(context.getString(R.string.lesson_done_title)).assertCountEquals(1)
                    compose.onNodeWithText(continueText).performClick()
                    val leave = context.getString(R.string.hsk_course_learning_result_continue)
                    compose.waitUntil(5_000) { compose.onAllNodesWithText(leave).fetchSemanticsNodes().isNotEmpty() }
                    // The second step never repeats the "done" headline.
                    compose.onAllNodesWithText(context.getString(R.string.lesson_done_title)).assertCountEquals(0)
                }
                if (name == "completed-loop-mission") {
                    compose.onAllNodesWithText("我要一杯茶。").assertCountEquals(1)
                    compose.onAllNodesWithText(next, substring = true).assertCountEquals(1)
                }
                if (name == "completed-streak") {
                    // Bring the week into view before reading clipped semantics bounds.
                    compose.onAllNodesWithText(context.resources.getStringArray(R.array.profile_week_days).first(), useUnmergedTree = true)[0].performScrollTo()
                    val screen = compose.onNodeWithTag("lesson-screen").fetchSemanticsNode()
                    val days = context.resources.getStringArray(R.array.profile_week_days).toSet()
                    val labels = compose.onAllNodes(hasText("", substring = true), useUnmergedTree = true)
                        .fetchSemanticsNodes().filter { node ->
                            node.config.getOrElseNullable(androidx.compose.ui.semantics.SemanticsProperties.Text) { null }
                                ?.any { it.text in days } == true
                        }
                    assertEquals(7, labels.size)
                    compose.runOnIdle {
                        val gutter = 24f * screen.layoutInfo.density.density
                        labels.forEach { label ->
                            assertTrue("$language weekday outside left gutter", label.boundsInRoot.left >= screen.boundsInRoot.left + gutter - 1f)
                            assertTrue("$language weekday outside right gutter", label.boundsInRoot.right <= screen.boundsInRoot.right - gutter + 1f)
                        }
                    }
                    val scrolls = compose.onAllNodes(hasScrollAction())
                    for (index in scrolls.fetchSemanticsNodes().indices) {
                        scrolls[index].performSemanticsAction(SemanticsActions.ScrollBy) { it(0f, -10_000f) }
                    }
                }
                capture("$language-${if (night) "dark" else "light"}-${phoneWidth}-${if (large) "200" else "100"}-$name", records)
            }
        }
        File(evidence, "screens-completion.txt").writeText(records.joinToString("\n"))
        assertTrue(records.size >= 144)
    }


    @Test fun starterScreensAlsoHaveNativeEvidenceAndNoClippedLearningText() {
        evidence.mkdirs()
        val first = foundationScenarios("uz").first().second
        foundationUi = first
        render()
        val records = mutableListOf<String>()
        for (language in listOf("uz", "ru", "tg")) for (night in listOf(false, true)) for (preset in 0..3) {
            val large = preset == 3
            val phoneWidth = listOf(320, 390, 430, 320)[preset]
            val phoneHeight = if (phoneWidth == 320) 640 else if (phoneWidth == 390) 780 else 860
            compose.runOnIdle {
                locale = language; dark = night; width = phoneWidth
                height = phoneHeight; fontScale = if (large) 2f else 1f
            }
            for ((name, next) in foundationScenarios(language)) {
                compose.runOnIdle { foundationUi = next }
                compose.waitForIdle()
                capture("$language-${if (night) "dark" else "light"}-${phoneWidth}-${if (large) "200" else "100"}-foundation-$name", records)
            }
        }
        File(evidence, "screens-foundation.txt").writeText(records.joinToString("\n"))
    }

    private fun foundationScenarios(language: String): List<Pair<String, FoundationUiState>> {
        val hello = when(language) { "ru" -> "Здравствуйте"; "tg" -> "Салом"; else -> "Salom" }
        val title = when(language) { "ru" -> "Основы китайского языка"; "tg" -> "Асосҳои забони чинӣ"; else -> "Xitoy tili asoslari" }
        val example = FoundationExample("你好", "nǐ hǎo", hello)
        fun card(type: String) = FoundationCard(
            type = type, id = "foundation:$type", title = title, text = "", prompt = "", audioText = "你好",
            naturalPinyin = "ní hǎo", example = example,
            examples = listOf(FoundationExample("妈", "mā", ""), FoundationExample("麻", "má", ""), FoundationExample("马", "mǎ", ""), FoundationExample("骂", "mà", "")),
            options = listOf("nǐ hǎo", "zài jiàn", "xiè xie"), correctIndex = 0,
            tokens = listOf("你", "好"), answerTokens = listOf("你", "好"), explanation = "$hello · 你好 · nǐ hǎo",
            objectiveId = "tones", optional = false, objectives = listOf(FoundationObjective("tones", title)),
        )
        fun state(type: String) = FoundationUiState(loading = false, required = true, cards = listOf(card(type)),
            sandhiWrittenLabel = "Pinyin", sandhiNaturalLabel = "Audio")
        return buildList {
            listOf("intro", "parts", "tones", "sandhi", "explain", "choice", "listen_choice", "builder", "speak", "result").forEach {
                add(it to state(it))
            }
            add("choice-correct" to state("choice").copy(selectedChoice = 0, answerCorrect = true))
            add("choice-wrong" to state("choice").copy(selectedChoice = 1, answerCorrect = false))
            add("builder-filled" to state("builder").copy(builderTokens = listOf("你", "好")))
            add("saving" to state("result").copy(saving = true))
            add("save-error" to state("result").copy(error = ApiError.Offline))
        }
    }

    private fun scenarios(language: String): List<Pair<String, LessonUiState>> {
        val prompt = when (language) { "ru" -> "Выберите правильный ответ"; "tg" -> "Ҷавоби дурустро интихоб кунед"; else -> "To‘g‘ri javobni tanlang" }
        val meanings = when (language) {
            "ru" -> listOf("Ничего страшного", "Извините", "Спасибо")
            "tg" -> listOf("Ҳеҷ гап не", "Мебахшед", "Ташаккур")
            else -> listOf("Hechqisi yo‘q", "Kechirasiz", "Rahmat")
        }
        val learningMeanings = when (language) {
            "ru" -> listOf("Мне нравится изучать китайский язык", "Я пью чай", "Я студент")
            "tg" -> listOf("Ман омӯхтани забони чиниро дӯст медорам", "Ман чой менӯшам", "Ман донишҷӯ ҳастам")
            else -> listOf("Men xitoy tilini o‘rganishni yaxshi ko‘raman", "Men choy ichaman", "Men talabaman")
        }
        val grammarTitle = when(language) { "ru" -> "Глагол-связка 是"; "tg" -> "Феъли пайвандаки 是"; else -> "是 bilan tanishtirish" }
        val grammarRule = when(language) {
            "ru" -> "是 связывает подлежащее с тем, кем или чем оно является."
            "tg" -> "是 мубтадоро ба исм ё номгӯй мепайвандад."
            else -> "是 shaxs yoki narsa kim yoki nima ekanini bildiradi."
        }
        val chinesePerson = when(language) { "ru" -> "Я китаец"; "tg" -> "Ман чинӣ ҳастам"; else -> "Men xitoylikman" }
        val reverseTokens = when(language) { "ru" -> listOf("страшного", "Ничего", "Извините"); "tg" -> listOf("Ҳеҷ", "гап", "не", "Мебахшед"); else -> listOf("Hechqisi", "yo‘q", "Kechirasiz") }
        val reverseAnswer = when(language) { "ru" -> listOf("Ничего", "страшного"); "tg" -> listOf("Ҳеҷ", "гап", "не"); else -> listOf("Hechqisi", "yo‘q") }
        val question = choice().copy(title = prompt, options = meanings)
        val picture = PictureReviewCard("picture", listOf(PictureWord("苹果", "píngguǒ", when(language) { "ru" -> "яблоко"; "tg" -> "себ"; else -> "olma" }, "🍎")))
        val adaptive = AdaptiveReviewState(planId = 1, item = AdaptiveItemDto(id = "a1", question = MistakeReviewQuestionDto(
            id = "q1", category = "vocab", format = "meaning_choice", prompt = prompt, sentence = "我喜欢学习中文。",
            pinyin = "Wǒ xǐhuan xuéxí Zhōngwén.", options = learningMeanings)))
        return buildList {
            ChoiceKind.entries.forEach { kind ->
                val native = when (kind) {
                    ChoiceKind.TRANSLATION -> question.copy(prompt = meanings[0], options = listOf("没关系！", "谢谢！", "对不起！"))
                    ChoiceKind.HANZI -> question.copy(prompt = "Méi guānxi!", options = listOf("没关系！", "谢谢！", "对不起！"))
                    ChoiceKind.PINYIN -> question.copy(options = listOf("Méi guānxi!", "Xièxie!", "Duìbuqǐ!"))
                    ChoiceKind.GAP_FILL -> question.copy(prompt = "", options = listOf("学习", "工作", "喝"))
                    ChoiceKind.DIALOG_CLOZE -> question.copy(prompt = "", options = listOf("我叫李明。", "没关系！", "谢谢！"))
                    else -> question
                }
                add("choice-${kind.name.lowercase()}" to state(native.copy(kind = kind)))
            }
            add("choice-selected" to state(question))
            add("choice-correct" to state(question).copy(answer = AnswerState.Checked(true, "没关系！ · Méi guānxi!")))
            add("choice-wrong" to state(question).copy(hearts = 1, answer = AnswerState.Checked(false, ("没关系！ · Méi guānxi! — ${meanings[0]}. ").repeat(8))))
            add("new-word" to state(NewWordCard("new", 1, "没关系", "Méi guānxi", "", meanings[0])))
            add("grammar" to state(GrammarCard("grammar", 1, grammarTitle, "是", grammarRule, listOf(GrammarExample("我是中国人。", "Wǒ shì Zhōngguórén.", chinesePerson)))))
            add("sentence-builder" to state(SentenceBuilderCard("builder", learningMeanings[0], listOf("我", "喜欢", "学习", "中文", "不"), listOf("我", "喜欢", "学习", "中文"), "")))
            add("reverse-builder" to state(ReverseBuilderCard("reverse", "没关系！", "Méi guānxi!", meanings[0], reverseTokens, reverseAnswer, "")))
            add("pairs" to state(MatchPairsCard("pairs", listOf("谢谢" to meanings[2], "对不起" to meanings[1], "没关系" to meanings[0]), "")))
            val pron = state(PronunciationCard("pron", "没关系！", "Méi guānxi!", meanings[0]))
            add("pronunciation" to pron)
            add("pronunciation-recording" to pron.copy(isPronunciationRecording = true))
            add("pronunciation-scoring" to pron.copy(isPronunciationScoring = true))
            add("pronunciation-error" to pron.copy(pronunciationError = ApiError.Offline))
            add("audio-error" to state(question.copy(kind = ChoiceKind.LISTENING)).copy(audioError = ApiError.Offline))
            add("audio-loading" to state(question.copy(kind = ChoiceKind.LISTENING)).copy(isAudioLoading = true))
            for ((name, phase) in listOf("ask" to PicturePhase.Ask, "recording" to PicturePhase.Recording, "scoring" to PicturePhase.Scoring, "correct" to PicturePhase.Reveal(true), "wrong" to PicturePhase.Reveal(false)))
                add("picture-$name" to state(picture).copy(pictureDeck = PictureDeckState(listOf(0), phase = phase)))
            add("adaptive" to state(question).copy(adaptive = adaptive))
            listOf("hanzi_choice", "hanzi_from_pinyin", "pinyin_choice", "listening_choice", "listening_pinyin", "sentence_listening", "sentence_meaning", "gap_fill", "dialog_choice", "correct_choice", "sentence_builder", "listen_builder").forEach { format ->
                val listening = format in setOf("listening_choice", "listening_pinyin", "sentence_listening", "listen_builder")
                val builder = format in setOf("sentence_builder", "listen_builder")
                val chineseOptions = listOf("我喜欢学习中文。", "我喝茶。", "我是学生。")
                val pinyinOptions = listOf("Wǒ xǐhuan xuéxí Zhōngwén.", "Wǒ hē chá.", "Wǒ shì xuésheng.")
                val options = when (format) {
                    "hanzi_choice", "hanzi_from_pinyin", "dialog_choice", "correct_choice" -> chineseOptions
                    "pinyin_choice", "listening_pinyin" -> pinyinOptions
                    "gap_fill" -> listOf("学习", "喝", "吃")
                    else -> learningMeanings
                }
                val sentence = when {
                    listening || format == "hanzi_from_pinyin" -> ""
                    builder || format == "hanzi_choice" -> learningMeanings[0]
                    format == "gap_fill" -> "我每天____中文。"
                    else -> "我喜欢学习中文。"
                }
                val question = adaptive.item.question.copy(
                    format = format, audioText = if (listening) "我喜欢学习中文。" else "",
                    sentence = sentence,
                    pinyin = if (format == "hanzi_from_pinyin" || format == "sentence_meaning") pinyinOptions[0] else "",
                    autoplay = listening,
                    options = if (builder) emptyList() else options,
                    tokens = if (builder) listOf("喜欢", "我", "中文", "学习") else emptyList(),
                )
                add("adaptive-$format" to state(this@LessonUiContractTest.choice()).copy(adaptive = adaptive.copy(item = adaptive.item.copy(id = format, question = question))))
            }
            add("adaptive-correct" to state(question).copy(adaptive = adaptive.copy(feedback = AdaptiveAnswerResponseDto(correct = true, correctIndex = 0))))
            add("adaptive-wrong" to state(question).copy(adaptive = adaptive.copy(feedback = AdaptiveAnswerResponseDto(correct = false, correctIndex = 0, correctAnswer = learningMeanings[0], explanation = "我喜欢学习中文。 · Wǒ xǐhuan xuéxí Zhōngwén."))))
            add("unsupported" to state(UnsupportedCard("unsupported", "future_type")))
            add("submitting" to state(question).copy(answer = AnswerState.Checked(true, "没关系！"), isSubmitting = true))
            add("offline" to state(question).copy(isStale = true))
            add("loading" to LessonUiState())
            add("error" to LessonUiState(isLoading = false, error = ApiError.Offline))
            add("save-error" to state(question).copy(outcome = LessonOutcome.Failed(ApiError.Offline)))
            add("preview-end" to state(question).copy(outcome = LessonOutcome.PreviewExhausted))
            add("completed" to state(question).copy(outcome = LessonOutcome.Completed(4, 5, false, com.pomp.hskai.data.api.CourseGamificationDto())))
        }
    }
}
