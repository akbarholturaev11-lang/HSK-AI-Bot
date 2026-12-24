package com.pomp.hskai.feature.streak

import android.content.Context
import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeUp
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.MomentGoalDto
import com.pomp.hskai.data.api.StreakBoostDto
import com.pomp.hskai.data.api.StreakCoveredDto
import com.pomp.hskai.data.api.StreakEarnbackDto
import com.pomp.hskai.data.api.StreakFreezesDto
import com.pomp.hskai.data.api.StreakJourneyDto
import com.pomp.hskai.data.api.StreakMonthDto
import com.pomp.hskai.domain.model.CourseProgress
import com.pomp.hskai.feature.moments.MomentLedger
import com.pomp.hskai.feature.moments.ProvideStreakMoments
import com.pomp.hskai.feature.moments.StreakMomentEnvironment
import com.pomp.hskai.feature.moments.StreakMomentScreen
import com.pomp.hskai.feature.moments.StreakMoments
import kotlinx.coroutines.MainScope
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.util.Locale
import java.util.concurrent.atomic.AtomicInteger

/** The streak journey as the learner meets it on Android, in all three languages and on a small phone. */
@RunWith(AndroidJUnit4::class)
class StreakJourneyUiTest {
    @get:Rule
    val compose = createComposeRule()

    private val reports = mutableListOf<Triple<String, String, Int?>>()
    private val done = AtomicInteger()
    private val later = AtomicInteger()
    private val week = listOf("2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24")
    private val xp = mapOf("75" to 525, "100" to 700, "150" to 1050)
    private val folder: File? by lazy {
        InstrumentationRegistry.getInstrumentation().targetContext.getExternalFilesDir("streak")?.apply { mkdirs() }
    }

    @Before
    fun setUp() = MomentLedger.clearForTest()

    @After
    fun tearDown() = MomentLedger.clearForTest()

    private fun lost(done: Int, left: Int = 2) = StreakEarnbackDto(12, done, 3, "2026-12-26", left)
    private fun journey(earnback: StreakEarnbackDto? = null, boost: StreakBoostDto? = null, counted: Boolean = false, goal: MomentGoalDto? = MomentGoalDto(75, listOf(75, 100, 150), xp)) =
        StreakJourneyDto(1, earnback, goal, boost, counted)

    private fun progress(streak: Int = 52, best: Int = streak, active: List<String> = week, journey: StreakJourneyDto? = journey(), freezes: Int = 1) = CourseProgress(
        completedLessons = 31, xp = 2400, dailyXp = 20, weeklyXp = 80, streak = streak, longestStreak = best, league = "", weekActivityDates = active,
        localDate = "2026-12-24", weekStart = "2026-12-21", rewardChest = null, streakFreezes = StreakFreezesDto(freezes, 2), streakJourney = journey,
    )

    private val full = StreakMonthDto(
        "2026-12", "2026-12-24", "2026-11", (1..24).filter { it != 8 && it != 17 }.map { "2026-12-%02d".format(it) },
        listOf(StreakCoveredDto("2026-12-08", "freeze"), StreakCoveredDto("2026-12-17", "freeze")),
    )

    private fun localized(language: String): Context {
        val base = InstrumentationRegistry.getInstrumentation().targetContext
        return base.createConfigurationContext(Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(language)) })
    }

    private fun show(language: String = "uz", width: Int? = null, height: Int = 568, fontScale: Float = 1f, content: @Composable () -> Unit) {
        val environment = StreakMomentEnvironment(MainScope()) { key, action, days ->
            synchronized(reports) { reports += Triple(key, action, days) }
            days
        }
        val context = localized(language)
        compose.setContent {
            val density = LocalDensity.current
            // The process's own configuration may not know the screen yet; the activity's does.
            val real = LocalConfiguration.current
            val screen = Configuration(context.resources.configuration).apply {
                screenWidthDp = width ?: real.screenWidthDp
                screenHeightDp = if (width != null) height else real.screenHeightDp
            }
            CompositionLocalProvider(
                LocalContext provides context, LocalConfiguration provides screen, LocalDensity provides Density(density.density, fontScale),
            ) {
                PompHskAiTheme {
                    ProvideStreakMoments(environment) {
                        if (width == null) content() else Box(Modifier.size(width.dp, height.dp)) { content() }
                    }
                }
            }
        }
    }

    private fun award(streak: Int, journey: StreakJourneyDto?, moment: CourseMomentDto? = null, updated: Boolean = true, previous: Int = 0, active: List<String> = week.drop(2)) =
        checkNotNull(
            StreakMoments.afterCompletion(
                CourseGamificationDto(
                    streak = streak, previousStreak = previous, streakUpdated = updated, localDate = "2026-12-24", weekStart = "2026-12-21",
                    weekActivityDates = active, moment = moment, streakJourney = journey,
                ),
                duplicate = false,
            ),
        )

    private fun shot(name: String) {
        val file = File(folder ?: return, "$name.png")
        // A sheet is a window of its own, so then the whole screen is taken.
        val picture = runCatching { compose.onRoot().captureToImage().asAndroidBitmap() }.getOrNull()
            ?: InstrumentationRegistry.getInstrumentation().uiAutomation.takeScreenshot() ?: return
        file.outputStream().use { picture.compress(Bitmap.CompressFormat.PNG, 90, it) }
    }

    private fun waitTag(tag: String) = compose.waitUntil(8_000) { compose.onAllNodesWithTag(tag, useUnmergedTree = true).fetchSemanticsNodes().isNotEmpty() }
    private fun waitGone(tag: String) = compose.waitUntil(8_000) { compose.onAllNodesWithTag(tag, useUnmergedTree = true).fetchSemanticsNodes().isEmpty() }

    /** No text may lose a line or a letter, and no catalog mark may reach the learner. */
    private fun textsAreWhole(where: String) {
        val nodes = compose.onAllNodes(SemanticsMatcher("text") { it.config.getOrNull(SemanticsActions.GetTextLayoutResult) != null }, useUnmergedTree = true).fetchSemanticsNodes()
        assertTrue(where, nodes.isNotEmpty())
        nodes.forEach { node ->
            val results = mutableListOf<TextLayoutResult>()
            node.config[SemanticsActions.GetTextLayoutResult].action?.invoke(results)
            val words = node.config.getOrNull(SemanticsProperties.Text)?.joinToString().orEmpty()
            assertTrue("$where: $words", words.none { it in "{}[]|" })
            // The count rolls behind its own window, so its other row is hidden on purpose.
            if (words.toIntOrNull() == null) results.forEach { laid ->
                val wide = (0 until laid.lineCount).maxOf { laid.getLineRight(it) - laid.getLineLeft(it) }
                assertTrue("$where cut: $words", wide <= laid.size.width + 1f && laid.multiParagraph.height <= laid.size.height + 1f)
                // A word broken in the middle reads as two.
                (0 until laid.lineCount - 1).forEach { line ->
                    val end = laid.getLineEnd(line)
                    assertTrue("$where broken: $words", end >= words.length || !(words[end - 1].isLetter() && words[end].isLetter()))
                }
            }
        }
    }

    @Test
    fun theWayBackHasItsButtonAtOnceAndLaterIsAnotherWay() {
        val moment = award(2, journey(lost(2), counted = true), updated = false)
        show { StreakMomentScreen(moment, onDone = { done.incrementAndGet() }, onLater = { later.incrementAndGet() }) }
        compose.onNodeWithText("Darsni boshlash", ignoreCase = true).assertIsDisplayed()
        waitTag("earnback-lit-1")
        compose.onNodeWithTag("earnback-empty-2", useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("earnback-left").assertExists()
        compose.onNodeWithText("Yana 1 ta dars, atigi 2 kun qoldi").assertExists()
        shot("way-back")
        compose.onNodeWithTag("earnback-later").performScrollTo().performClick()
        assertEquals(0 to 1, done.get() to later.get())
        compose.onNodeWithText("Darsni boshlash", ignoreCase = true).performClick()
        assertEquals(1, done.get())
        assertTrue("nothing is reported for a step without a key", reports.isEmpty())
    }

    @Test
    fun theStreakComesBackWithItsMissedDays() {
        val key = "earnback-done:2026-12-24"
        val won = CourseMomentDto(kind = "earnback_done", key = key, streak = 14, lost = 12, returned = week.take(2))
        val moment = award(14, journey(counted = true), won, updated = false, previous = 1)
        show { StreakMomentScreen(moment, onDone = { done.incrementAndGet() }) }
        waitTag("journey-flame")
        compose.waitUntil(8_000) { compose.onAllNodes(hasText("Qaytaman!", ignoreCase = true)).fetchSemanticsNodes().any { SemanticsProperties.Disabled !in it.config } }
        compose.onAllNodesWithTag("moment-day-back-0", useUnmergedTree = true).assertCountEquals(1)
        shot("back")
        compose.onNodeWithText("Qaytaman!", ignoreCase = true).performClick()
        compose.waitUntil(8_000) { done.get() == 1 && synchronized(reports) { reports.size == 2 } }
        assertEquals(listOf("shown", "close"), reports.map { it.second })
    }

    @Test
    fun aSwipeRenewsTheFlameAndTheNextGoalIsSaved() {
        val key = "goal-reached:2026-12-24:50"
        val reached = CourseMomentDto(kind = "goal_reached", key = key, streak = 50, xp = 350, nextChoices = listOf(75, 100, 150), goal = MomentGoalDto(50, listOf(75, 100, 150), xp))
        val moment = award(50, journey(goal = MomentGoalDto(null, listOf(75, 100, 150), xp)), reached, active = week)
        show { StreakMomentScreen(moment, onDone = { done.incrementAndGet() }) }
        waitTag("renew-hint")
        compose.onNodeWithText("Maqsadga yetdingiz!").assertExists()
        shot("reached")
        // A small move leaves everything where it was.
        compose.onNodeWithTag("renew-flame").performTouchInput { swipeUp(startY = centerY, endY = centerY - 20f, durationMillis = 80) }
        compose.onNodeWithTag("renew-hint").assertExists()
        compose.onNodeWithTag("renew-flame").performTouchInput { swipeUp(startY = centerY, endY = centerY - 500f, durationMillis = 200) }
        waitGone("renew-hint")
        shot("landing")
        compose.waitUntil(8_000) { compose.onAllNodes(hasText("Olovingiz yangilandi! Keyingisi 75 kunda.")).fetchSemanticsNodes().isNotEmpty() }
        compose.waitUntil(8_000) { compose.onAllNodes(hasText("Keyingi maqsad", ignoreCase = true)).fetchSemanticsNodes().any { SemanticsProperties.Disabled !in it.config } }
        shot("renewed")
        compose.onNodeWithText("Keyingi maqsad", ignoreCase = true).performClick()
        compose.onNodeWithText("75 kun").performScrollTo().performClick()
        shot("goals")
        compose.onNodeWithText("Maqsadga!", ignoreCase = true).performClick()
        compose.waitUntil(8_000) { done.get() == 1 }
        assertEquals(Triple(key, "goal", 75), reports.last())
    }

    @Test
    fun theWindowShowsTheMonthAndChangesTheGoal() {
        val asked = mutableListOf<String>()
        val saved = mutableListOf<Int>()
        var refuse = true
        show {
            StreakWindow(
                progress(), loadMonth = { asked += it; if (it == "2026-12") full else StreakMonthDto(it, "2026-12-24", "2026-11", listOf("2026-11-30")) },
                saveGoal = { saved += it; !refuse }, onGoalSaved = { done.incrementAndGet() }, onStudy = {}, onBack = { later.incrementAndGet() },
            )
        }
        waitTag("streak-day-2026-12-08-frozen")
        compose.onNodeWithTag("streak-day-2026-12-24-studied").assertExists()
        shot("window")
        compose.onNodeWithTag("streak-next").assertIsNotEnabled()
        compose.onNodeWithTag("streak-previous").performClick()
        waitTag("streak-day-2026-11-30-studied")
        compose.onNodeWithTag("streak-previous").assertIsNotEnabled()
        compose.onNodeWithTag("streak-next").performClick()
        waitTag("streak-day-2026-12-08-frozen")
        assertEquals(listOf("2026-12", "2026-11"), asked)
        compose.onNodeWithTag("streak-goal-change").performScrollTo().performClick()
        waitTag("streak-goal-100")
        compose.onNodeWithTag("streak-goal-100").performClick()
        Thread.sleep(500) // the sheet is a window of its own, the picture waits for it
        shot("window-goals")
        compose.onNodeWithTag("streak-goal-save").performClick()
        compose.waitUntil(8_000) { compose.onAllNodes(hasText("Saqlanmadi, qayta bosing")).fetchSemanticsNodes().isNotEmpty() }
        refuse = false
        compose.onNodeWithTag("streak-goal-save").performClick()
        compose.waitUntil(8_000) { done.get() == 1 }
        compose.onNodeWithText("52 / 100 kun").assertExists()
        assertEquals(listOf(100, 100), saved)
        compose.onNodeWithTag("streak-close").performClick()
        assertEquals(1, later.get())
    }

    @Test
    fun theWindowWithoutTheMonthKeepsThisWeekAndAsksAgain() {
        var answer: StreakMonthDto? = null
        show { StreakWindow(progress(51, active = week.dropLast(1)), { answer }, { true }, {}, { done.incrementAndGet() }, {}) }
        waitTag("streak-retry")
        compose.onNodeWithTag("streak-day-2026-12-23-studied").assertExists()
        compose.onNodeWithTag("streak-day-2026-12-24-none").assertExists()
        shot("window-today")
        answer = full.copy(studied = full.studied - "2026-12-24")
        compose.onNodeWithTag("streak-retry").performScrollTo().performClick()
        waitTag("streak-day-2026-12-08-frozen")
        compose.onNodeWithText("Darsni boshlash", ignoreCase = true).performScrollTo().performClick()
        assertEquals(1, done.get())
    }

    @Test
    fun theCourseCountsTheTenMinutesAndKeepsTheLostStreak() {
        var now = 1_000_000L
        show {
            StreakCourseCards(journey(lost(2), StreakBoostDto(secondsLeft = 90, untilMs = now + 90_000)), onStudy = { done.incrementAndGet() }, now = { now })
        }
        compose.onNodeWithText("1 daq 30 s").assertExists()
        shot("cards")
        now += 200_000
        waitGone("streak-boost")
        compose.onNodeWithTag("streak-lost-card").performClick()
        assertEquals(1, done.get())
    }

    @Test
    fun theReturnGreetsOnceAndStartsALesson() {
        show { StreakReturnSheet(10, onShown = { later.incrementAndGet() }, onStudy = { done.incrementAndGet() }, onDismiss = {}) }
        waitTag("streak-return-start")
        compose.onNodeWithText("10 daqiqa davomida XP ikki barobar!").assertExists()
        Thread.sleep(800)
        shot("return")
        compose.onNodeWithTag("streak-return-start").performScrollTo().performClick()
        assertEquals(1 to 1, done.get() to later.get())
    }

    private fun smallScreens(language: String, fontScale: Float) {
        var page = androidx.compose.runtime.mutableIntStateOf(0)
        val won = CourseMomentDto(kind = "earnback_done", key = "earnback-done:2026-12-24", streak = 14, lost = 12, returned = week.take(2))
        val reached = CourseMomentDto(kind = "goal_reached", key = "goal-reached:2026-12-24:50", streak = 50, xp = 350, nextChoices = listOf(75), goal = MomentGoalDto(50, listOf(75), xp))
        val way = award(1, journey(lost(1, 1), counted = true), updated = true, active = week.takeLast(1))
        val back = award(14, journey(counted = true), won, previous = 1)
        val renew = award(50, journey(), reached, active = week)
        val pages = listOf<Pair<String, @Composable () -> Unit>>(
            "way" to { StreakMomentScreen(way, {}) },
            "back" to { StreakMomentScreen(back, {}) },
            "renew" to { StreakMomentScreen(renew, {}) },
            "window" to { StreakWindow(progress(), { full }, { true }, {}, {}, {}) },
            "lost" to { StreakWindow(progress(2, 12, week.drop(2), journey(lost(2)), 0), { full.copy(covered = emptyList()) }, { true }, {}, {}, {}) },
            "new" to { StreakWindow(progress(0, 0, emptyList(), journey(goal = MomentGoalDto(null, listOf(7, 14, 30))), 0), { StreakMonthDto(it, "2026-12-24", it) }, { true }, {}, {}, {}) },
        )
        show(language, width = 320, fontScale = fontScale) { pages[page.intValue].second() }
        pages.forEachIndexed { index, (name, _) ->
            compose.runOnIdle { page.intValue = index }
            Thread.sleep(300)
            compose.waitForIdle()
            textsAreWhole("$name $language $fontScale")
            shot("small-$name-$language-$fontScale")
        }
    }

    @Test
    fun russianFitsASmallPhone() = smallScreens("ru", 1f)

    @Test
    fun tajikFitsASmallPhone() = smallScreens("tg", 1f)

    @Test
    fun uzbekFitsASmallPhoneWithLargeLetters() = smallScreens("uz", 1.3f)
}
