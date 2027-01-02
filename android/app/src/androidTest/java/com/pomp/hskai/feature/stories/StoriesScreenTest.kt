package com.pomp.hskai.feature.stories

import android.view.View
import android.view.ViewGroup
import androidx.activity.ComponentActivity
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotSelected
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeDown
import androidx.compose.ui.test.swipeRight
import androidx.compose.ui.test.swipeUp
import androidx.compose.ui.unit.dp
import androidx.core.view.children
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.testing.useSmallPhoneBars
import com.pomp.hskai.data.api.StoryCardDto
import com.pomp.hskai.data.api.StoryCharDto
import com.pomp.hskai.data.api.StoryLineDto
import com.pomp.hskai.data.api.StoryPartDto
import com.pomp.hskai.data.api.StoryWordDto
import com.pomp.hskai.feature.limit.LimitGate
import java.lang.reflect.Proxy
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** Lenta's page: what is on it, what every touch asks for, and where it leaves. Its rules are in `StoriesViewModelTest`. */
@RunWith(AndroidJUnit4::class)
class StoriesScreenTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    private val asked = mutableListOf<String>()
    private var left = 0

    /** Writes down what was asked for: `openWord:想,0`. */
    private val actions = Proxy.newProxyInstance(StoriesActions::class.java.classLoader, arrayOf(StoriesActions::class.java)) { self, method, args ->
        when (method.name) { // Compose compares what it is given.
            "equals" -> self === args[0]
            "hashCode" -> System.identityHashCode(self)
            "toString" -> "actions"
            else -> {
                asked += (listOf(method.name) + args.orEmpty().joinToString(",").ifEmpty { null }).filterNotNull().joinToString(":")
                if (method.name == "other") state = state.beside(args[0] as Int).let { to ->
                    if (to == null) state.copy(none = true, part = null, spot = state.trail.size)
                    else state.copy(spot = state.spot + args[0] as Int).shown(to.card.series to to.part).copy(card = to.card, none = false)
                }
                null
            }
        }
    } as StoriesActions

    private val part = StoryPartDto(
        series = "cafe", part = 1, seconds = 30f, ratio = 1.184f, video = "https://media.hskai.app/a.mp4",
        lines = listOf(
            StoryLineDto(0f, 4f, "我想喝。", "Men ichmoqchiman.", listOf("我", "想", "喝", "。")),
            StoryLineDto(4f, 8f, "好。", "Yaxshi.", listOf("好", "。")),
        ),
        words = mapOf("我" to "men", "想" to "xohlamoq", "喝" to "ichmoq", "好" to "yaxshi")
            .mapValues { StoryWordDto(pinyin = "pin", meaning = it.value + " (ma'no)", gloss = it.value) },
        chars = mapOf("想" to StoryCharDto(parts = listOf(listOf("心", "xīn", "yurak")), hint = "yurakda")),
    )
    private val card = StoryCardDto("cafe", "Kafe", next = 2, parts = listOf(1, 2, 3), done = listOf(1))
    private var state by mutableStateOf(StoriesUiState(series = listOf(card, card.copy(series = "b")), card = card, part = part, rolling = true, picture = true)
        .shown("cafe" to 1))

    private fun text(id: Int) = context.getString(id)

    private fun show(limit: LimitGate = LimitGate(), modifier: Modifier = Modifier, screen: Player? = null) = compose.setContent {
        PompHskAiTheme {
            Box(modifier) {
                StoriesScreen(state, MutableStateFlow(1f), MutableStateFlow(9f), MutableSharedFlow(), screen, actions, limit, onBack = { left++ }, onOpenTraining = {})
            }
        }
    }

    @Test fun theTextIsUnderThePictureOnTheSmallestPhone() {
        compose.activity.useSmallPhoneBars()
        show(modifier = Modifier.size(320.dp, 568.dp))
        val picture = compose.onNodeWithTag("stories-picture").getUnclippedBoundsInRoot()
        val words = compose.onNodeWithTag("stories-text").getUnclippedBoundsInRoot()
        val ask = compose.onNodeWithTag("stories-ask").getUnclippedBoundsInRoot()
        assertTrue(picture.bottom <= words.top && words.bottom <= ask.top)
        assertTrue("the text has at least a third", words.bottom - words.top >= 189.dp)
        compose.onNodeWithText("Men ichmoqchiman.", useUnmergedTree = true).assertIsDisplayed()
    }

    @Test fun aWordTheLineAndTheSettingsAskForTheirSheets() {
        show()
        compose.onNodeWithText("想", useUnmergedTree = true).performClick()
        compose.onNodeWithTag("stories-ask").performClick()
        compose.onNodeWithContentDescription(text(R.string.hsk_course_voice_page_settings)).performClick()
        compose.onNodeWithTag("stories-play").performClick()
        assertEquals(listOf("openWord:想,0", "askLine", "openSettings", "playOrStop"), asked)
    }

    /** The owner, 2027-01-02: back and on beside the stop, and all the signs a little smaller. */
    @Test fun tenSecondsBackAndOnStandBesideTheStopOnASmallPhone() {
        state = state.copy(rolling = false, buttons = true)
        show(modifier = Modifier.size(320.dp, 568.dp))
        val names = listOf(R.string.hsk_course_stories_rewind, R.string.hsk_course_stories_play, R.string.hsk_course_stories_forward).map(::text)
        val signs = names.map { compose.onNodeWithContentDescription(it).assertIsDisplayed() }
        val places = signs.map { it.getUnclippedBoundsInRoot() }
        assertEquals("one row", 1, places.map { it.top }.toSet().size)
        assertTrue(places[0].left >= 0.dp && places[0].right <= places[1].left && places[1].right <= places[2].left && places[2].right <= 320.dp)
        assertTrue("a finger's place", places.all { it.right - it.left >= 48.dp && it.bottom - it.top >= 48.dp })
        val back = compose.onNodeWithContentDescription(text(R.string.hsk_common_action_back)).getUnclippedBoundsInRoot()
        assertTrue("Back keeps its place for a finger", back.right - back.left >= 48.dp && back.bottom <= places[0].top)
        signs[0].performClick()
        signs[2].performClick()
        assertEquals(listOf("skip:-10", "skip:10"), asked)
        state = state.copy(ended = true)
        compose.onNodeWithTag("stories-rewind").assertDoesNotExist()
        compose.onNodeWithTag("stories-forward").assertDoesNotExist()
        compose.onNodeWithTag("stories-play").assertIsDisplayed()
    }

    @Test fun atTheEndTheSignOffersThePartOnceMore() {
        show()
        compose.onNodeWithTag("stories-play").assertContentDescriptionEquals(text(R.string.hsk_course_stories_play))
        state = state.copy(rolling = false, ended = true)
        compose.onNodeWithTag("stories-play").assertContentDescriptionEquals(text(R.string.hsk_course_repeat))
    }

    @Test fun thePageFollowsTheFingerToAnotherSeriesAndSidewaysOut() {
        show()
        val picture = compose.onNodeWithTag("stories-picture")
        val stands = picture.getUnclippedBoundsInRoot().top
        picture.performTouchInput { down(center); moveBy(Offset(0f, -viewConfiguration.touchSlop - 60f)) }
        assertTrue("the page is under the finger", picture.getUnclippedBoundsInRoot().top < stands)
        picture.performTouchInput { advanceEventTime(400); moveBy(Offset(0f, 1f)); advanceEventTime(400); up() }
        compose.waitForIdle()
        assertEquals("a short pull changes nothing", emptyList<String>(), asked)
        assertEquals(stands, picture.getUnclippedBoundsInRoot().top)

        picture.performTouchInput { swipeUp() }
        compose.waitForIdle()
        assertEquals(listOf("other:1"), asked)
        // The text stands at its start, so pulling it down turns the page as well.
        compose.onNodeWithTag("stories-text").performTouchInput { swipeDown() }
        compose.waitForIdle()
        assertEquals(listOf("other:1", "other:-1"), asked)
        assertEquals("the new page has taken the place", stands, picture.getUnclippedBoundsInRoot().top)

        compose.onNodeWithTag("stories-text").performTouchInput { swipeRight() }
        assertEquals(1, left)
        compose.onNodeWithContentDescription(text(R.string.hsk_common_action_back)).performClick()
        assertEquals(2, left)
    }

    @Test fun backClosesTheSheetFirst() {
        state = state.copy(rolling = false, sheet = StorySheet.Word("想", StoryTalk(ready = listOf(StoryReady.Remember, StoryReady.Explain))))
        show()
        compose.onNodeWithText("xohlamoq (ma'no)").assertIsDisplayed()
        compose.onNodeWithTag("stories-keep").performClick()
        compose.onNodeWithText(text(R.string.hsk_course_stories_explain)).performClick()
        compose.onNodeWithTag("stories-question").performTextInput("A")
        compose.runOnUiThread { compose.activity.onBackPressedDispatcher.onBackPressed() }
        compose.waitForIdle()
        assertEquals(listOf("keepWord", "askReady:Explain", "draft:A"), asked.take(3))
        assertEquals(0, left)
        if ("closeSheet" !in asked) { // The first back only put the keyboard away.
            compose.runOnUiThread { compose.activity.onBackPressedDispatcher.onBackPressed() }
            compose.waitForIdle()
        }
        // A keyboard that goes away may say its text once more, also after the sheet.
        assertEquals("$asked", 1, asked.count { it == "closeSheet" })
        assertEquals(0, left)
    }

    @Test fun anAnswerLeavesAStripOfThePictureAboveTheSheet() {
        state = state.copy(rolling = false, sheet = StorySheet.Word("想", StoryTalk(said = listOf(
            StorySaid.MineReady(StoryReady.Explain), StorySaid.Characters, StorySaid.Mine("Savol"), StorySaid.Answer("**Javob**")))))
        show(modifier = Modifier.size(320.dp, 568.dp))
        val sheet = compose.onNodeWithTag("stories-sheet").getUnclippedBoundsInRoot()
        assertTrue("a strip stays: ${sheet.top}", sheet.top >= 50.dp && sheet.top <= 120.dp)
        compose.onNodeWithText("yurak", useUnmergedTree = true).assertExists()
        compose.onNodeWithText("Javob", useUnmergedTree = true).assertIsDisplayed()
    }

    /** The film keeps its last picture for as long as it is there. */
    @Test fun theLastFilmLeavesItsPlaceToTheWords() {
        lateinit var player: Player
        InstrumentationRegistry.getInstrumentation().runOnMainSync { player = ExoPlayer.Builder(context).build() }
        fun films(view: View): Int = if (view is PlayerView) 1 else (view as? ViewGroup)?.children?.sumOf(::films) ?: 0
        show(screen = player)
        assertEquals(1, compose.runOnUiThread { films(compose.activity.window.decorView) })
        val done = card.copy(next = null, done = listOf(1, 2, 3))
        state = state.copy(series = listOf(done), card = done, part = null, none = true, picture = false)
        compose.onNodeWithText(text(R.string.hsk_course_stories_nomore)).assertIsDisplayed()
        assertEquals(0, compose.runOnUiThread { films(compose.activity.window.decorView) })
        InstrumentationRegistry.getInstrumentation().runOnMainSync { player.release() }
    }

    @Test fun afterTheLastFilmThePlaceOfThePictureSaysSo() {
        val done = card.copy(next = null, done = listOf(1, 2, 3))
        state = state.copy(series = listOf(done), card = done)
        show(modifier = Modifier.size(320.dp, 568.dp))
        val picture = compose.onNodeWithTag("stories-picture")
        val stands = picture.getUnclippedBoundsInRoot().top
        picture.performTouchInput { swipeDown() } // Nothing was there before.
        compose.waitForIdle()
        assertEquals(emptyList<String>(), asked)
        picture.performTouchInput { swipeUp() }
        compose.waitForIdle()
        assertEquals(listOf("other:1"), asked)
        val place = picture.getUnclippedBoundsInRoot()
        assertEquals(stands, place.top)
        compose.onNodeWithText(text(R.string.hsk_course_stories_nomore)).assertIsDisplayed()
        val button = compose.onNodeWithText(text(R.string.hsk_course_stories_again))
        assertTrue("in the place of the film", button.getUnclippedBoundsInRoot().bottom <= place.bottom)
        compose.onNodeWithText(text(R.string.hsk_course_stories_next)).assertDoesNotExist()
        listOf("stories-ask", "stories-play", "stories-text").forEach { compose.onNodeWithTag(it).assertDoesNotExist() }
        button.performClick()
        assertEquals("round:true", asked.last())
        picture.performTouchInput { swipeUp() }
        compose.waitForIdle()
        assertEquals("there is nothing after it", "round:true", asked.last())
        state = state.copy(series = listOf(card), card = card)
        compose.onNodeWithText(text(R.string.hsk_course_stories_next)).performClick()
        assertEquals("round:false", asked.last())
    }

    /** The owner, 2027-01-02: a film that is over goes on with the next one by itself. */
    @Test fun aFilmThatIsOverTurnsThePageByItself() {
        show()
        val stands = compose.onNodeWithTag("stories-picture").getUnclippedBoundsInRoot().top
        state = state.copy(turns = true)
        compose.waitForIdle()
        assertEquals(listOf("other:1"), asked)
        assertEquals("the new page has taken the place", stands, compose.onNodeWithTag("stories-picture").getUnclippedBoundsInRoot().top)
    }

    @Test fun thePartsStayBehindTheirDotsAndOnlyTheOpenOnesAnswer() {
        state = state.copy(rolling = false, sheet = StorySheet.Settings)
        show()
        compose.onNodeWithText("1").assertIsDisplayed()
        compose.onNodeWithText("2").assertDoesNotExist()
        compose.onNodeWithText(text(R.string.hsk_course_stories_other)).assertDoesNotExist() // A swipe does it.
        compose.onNodeWithText("…").performClick()
        compose.onNodeWithText("3").performClick()
        compose.onNodeWithText("2").performClick()
        compose.onNodeWithText(text(R.string.hsk_course_stories_pinyin)).performClick()
        assertEquals("a later part stays closed", listOf("choosePart:2", "changeLook"), asked.map { it.substringBefore(":com").substringBefore(":(") })
    }

    /** The owner, 2027-01-02: one more, slower step. */
    @Test fun theThreeSpeedsStandInOneRowOnASmallPhone() {
        state = state.copy(rolling = false, sheet = StorySheet.Settings, look = StoryLook(slow = true))
        show(modifier = Modifier.size(320.dp, 568.dp))
        val speeds = listOf("0.5×", "0.75×", "1×").map { compose.onNodeWithText(it).assertIsDisplayed() }
        assertEquals("one row", 1, speeds.map { it.getUnclippedBoundsInRoot().top }.toSet().size)
        speeds[1].assertIsSelected()
        speeds[0].assertIsNotSelected().performClick()
        assertEquals(listOf("changeLook"), asked.map { it.substringBefore(":") })
    }

    @Test fun thePartEndsWithOneQuestionAndTheWayOn() {
        state = state.copy(rolling = false, panel = StoryPanel.Check("想", listOf("ichmoq", "xohlash", "kutmoq"), right = 1))
        show()
        val first = compose.onNodeWithText("ichmoq").getUnclippedBoundsInRoot()
        assertTrue("one under another", first.bottom <= compose.onNodeWithText("xohlash").getUnclippedBoundsInRoot().top)
        compose.onNodeWithTag("stories-ask").assertDoesNotExist()
        compose.onNodeWithText("xohlash").performClick()
        assertEquals(listOf("answer:1"), asked)
        state = state.copy(panel = StoryPanel.More(next = 2, left = 1))
        compose.onNodeWithText(text(R.string.hsk_course_stories_next)).performClick()
        assertEquals("next", asked.last())
    }

    @Test fun theLimitOpensTheWindowOfTheAppOverThePart() {
        val panel = StoryPanel.Limit(ApiError.LimitReached(null, "2099-01-01T00:00:00Z", R.string.hsk_course_stories_limit), "cafe" to 1)
        state = state.copy(rolling = false, panel = panel)
        show()
        compose.onNodeWithTag("section-limit-sheet").assertIsDisplayed()
        compose.onNodeWithContentDescription(text(R.string.hsk_common_action_close)).performClick()
        assertEquals(listOf("closeLimit"), asked)
        state = state.copy(panel = panel.copy(open = false))
        compose.onNodeWithTag("section-limit-sheet").assertDoesNotExist()
        compose.onNodeWithText(text(R.string.hsk_course_stories_limit)).assertIsDisplayed()
        compose.onNodeWithText(text(R.string.hsk_course_stories_again)).performClick()
        assertEquals("watchAgain", asked.last())
    }

    @Test fun whatNeedsNoLoadingIsThereFromTheStart() {
        state = StoriesUiState(loading = true)
        show()
        compose.onNodeWithTag("stories-bones").assertIsDisplayed()
        compose.onNodeWithContentDescription(text(R.string.hsk_course_voice_page_settings)).assertIsDisplayed()
        compose.onNodeWithTag("stories-ask").assertIsDisplayed().performClick()
        assertEquals("there is no line to ask about yet", emptyList<String>(), asked)
        val page = compose.onNodeWithTag("stories").getUnclippedBoundsInRoot()
        assertTrue("the bar ends the page", page.bottom - compose.onNodeWithTag("stories-ask").getUnclippedBoundsInRoot().bottom <= 70.dp)
    }

    @Test fun troubleIsSaidWithAWayBack() {
        val trouble = StoryPanel.Trouble(R.string.hsk_course_stories_failed, offline = false, other = false) {}
        state = StoriesUiState(card = card, panel = trouble)
        show()
        compose.onNodeWithText(text(R.string.hsk_course_stories_failed)).assertIsDisplayed()
        compose.onNodeWithContentDescription(text(R.string.hsk_common_action_back)).performClick()
        assertEquals(1, left)
    }
}
