package com.pomp.hskai.feature.moments

import android.content.res.Configuration
import android.graphics.Bitmap
import android.os.SystemClock
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasScrollAction
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isEnabled
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeUp
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.height
import androidx.compose.ui.unit.width
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.MomentGoalDto
import com.pomp.hskai.data.api.StudyTimeChangeDto
import com.pomp.hskai.data.api.StudyTimeDto
import com.pomp.hskai.data.api.StudyTimeOfferDto
import com.pomp.hskai.feature.profile.weekCalendarMeta
import java.io.File
import java.util.Locale
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.MainScope
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/**
 * The Android moments screens (T2, ALR-16/16b/17) in the default (Uzbek) copy:
 * the ignition with its goal step, and a later streak day.
 */
@RunWith(AndroidJUnit4::class)
class StreakMomentScreenTest {

    @get:Rule
    val compose = createComposeRule()

    private val reports = mutableListOf<Triple<String, String, Int?>>()
    private val times = mutableListOf<StudyTimeChangeDto>()
    private val done = AtomicInteger()

    @Before
    fun setUp() = MomentLedger.clearForTest()

    @After
    fun tearDown() = MomentLedger.clearForTest()

    private fun show(moment: StreakMoment) {
        val environment = StreakMomentEnvironment(
            scope = MainScope(),
            studyTime = { change ->
                synchronized(times) { times += change }
                StudyTimeDto(if (change.mode == "fixed") "fixed" else "auto", if (change.mode == "fixed") "fixed" else "saved", change.time)
            },
        ) { key, action, days ->
            synchronized(reports) { reports += Triple(key, action, days) }
            days
        }
        compose.setContent {
            PompHskAiTheme {
                ProvideStreakMoments(environment) {
                    StreakMomentScreen(moment = moment, onDone = { done.incrementAndGet() })
                }
            }
        }
    }

    private fun waitForText(text: String) = compose.waitUntil(timeoutMillis = 8_000) {
        compose.onAllNodes(hasText(text, substring = true, ignoreCase = true)).fetchSemanticsNodes().isNotEmpty()
    }

    private fun tapEnabled(text: String) {
        val matcher = hasText(text, ignoreCase = true) and isEnabled() and hasClickAction()
        compose.waitUntil(timeoutMillis = 8_000) {
            compose.onAllNodes(matcher).fetchSemanticsNodes().isNotEmpty()
        }
        compose.onAllNodes(matcher).onFirst().performClick()
    }

    @Test
    fun ignitionGoesThroughTheGoalAndSavesTheChoice() {
        val moment = checkNotNull(
            StreakMoments.idle(
                moment = CourseMomentDto(
                    kind = "ignite",
                    key = "ignite:2026-12-17",
                    trigger = "first",
                    askGoal = true,
                    goal = MomentGoalDto(
                        current = null,
                        choices = listOf(7, 14, 30, 50),
                        xp = mapOf("7" to 35, "14" to 140, "30" to 210, "50" to 350),
                    ),
                ),
                weekStart = "2026-12-14",
                activityDates = listOf("2026-12-17"),
                localDate = "2026-12-17",
            ),
        )
        show(moment)

        compose.waitUntil(timeoutMillis = 8_000) {
            compose.onAllNodes(hasContentDescription("Yuqoriga suring")).fetchSemanticsNodes().isNotEmpty()
        }
        // The words stand under the flame, never on it.
        val flame = compose.onAllNodes(hasContentDescription("Yuqoriga suring")).onFirst().fetchSemanticsNode().boundsInRoot
        val words = compose.onNodeWithText("Yuqoriga suring").fetchSemanticsNode().boundsInRoot
        assertTrue("words at ${words.top}, flame ends at ${flame.bottom}", words.top >= flame.bottom)
        compose.onAllNodes(hasContentDescription("Yuqoriga suring")).onFirst().performTouchInput { swipeUp() }
        waitForText("Kuniga bitta dars yetadi!")
        waitForText("Ertagacha!")
        tapEnabled("Ertagacha!")

        compose.onAllNodes(hasScrollAction()).onFirst().performScrollToNode(hasText("14 kun"))
        waitForText("+140 XP")
        compose.onAllNodes(hasText("14 kun")).onFirst().performClick()
        tapEnabled("Maqsadga!")
        compose.waitUntil(timeoutMillis = 8_000) { done.get() == 1 }

        val actions = synchronized(reports) { reports.toList() }
        assertTrue(actions.contains(Triple("ignite:2026-12-17", "shown", null)))
        assertTrue(actions.contains(Triple("ignite:2026-12-17", "goal", 14)))
        assertTrue("ignite:2026-12-17" in MomentLedger.keys())
    }

    @Test
    fun aLaterDayIsAlreadyLitAndReportsNothing() {
        val moment = StreakMoment(
            kind = StreakMoment.Kind.DAILY,
            key = null,
            trigger = null,
            askGoal = false,
            goalCurrent = null,
            goalXp = emptyMap(),
            from = 5,
            to = 6,
            week = weekCalendarMeta("2026-12-14", listOf("2026-12-14", "2026-12-15"), "2026-12-15"),
        )
        show(moment)

        waitForText("Sizdan faxrlanaman!")
        waitForText("Qaytaman!")
        tapEnabled("Qaytaman!")
        compose.waitUntil(timeoutMillis = 4_000) { done.get() == 1 }
        assertEquals(emptyList<Triple<String, String, Int?>>(), synchronized(reports) { reports.toList() })
    }
    @Test
    fun aReachedGoalShowsOnlyServerXpAndCanChooseAHigherGoal() {
        show(StreakMoment(
            kind = StreakMoment.Kind.GOAL_REACHED,
            key = "goal-reached:2026-12-17:7",
            trigger = null,
            askGoal = true,
            goalCurrent = null,
            goalXp = mapOf(14 to 140),
            from = 6,
            to = 7,
            week = weekCalendarMeta("2026-12-21", listOf("2026-12-23"), "2026-12-23"),
            xp = 35,
            goalChoices = listOf(14),
        ))
        waitForText("Maqsadga yetdingiz!")
        waitForText("+35 XP")
        compose.onNodeWithTag("moment-goal-xp").assertIsDisplayed()
        tapEnabled("Keyingi maqsad")
        compose.onAllNodes(hasScrollAction()).onFirst().performScrollToNode(hasText("14 kun"))
        waitForText("+140 XP")
        compose.onAllNodes(hasText("14 kun")).onFirst().performClick()
        tapEnabled("Maqsadga!")
        compose.waitUntil(timeoutMillis = 8_000) { done.get() == 1 }
        assertTrue(synchronized(reports) { Triple("goal-reached:2026-12-17:7", "goal", 14) in reports })
    }

    @Test
    fun aProtectedDayIsDrawnInIceAndReportedOnlyAsAFreezeMoment() {
        show(StreakMoment(
            kind = StreakMoment.Kind.FREEZE_USED,
            key = "freeze-used:2026-12-23",
            trigger = null,
            askGoal = false,
            goalCurrent = null,
            goalXp = emptyMap(),
            from = 4,
            to = 5,
            week = weekCalendarMeta("2026-12-21", listOf("2026-12-21", "2026-12-23"), "2026-12-23"),
            iceDays = setOf("2026-12-22"),
        ))
        waitForText("Muzlatish seriyangizni saqlab qoldi!")
        compose.onNodeWithTag("moment-day-ice-1").assertIsDisplayed()
        tapEnabled("Qaytaman!")
        compose.waitUntil(timeoutMillis = 4_000) { done.get() == 1 }
        compose.waitUntil(timeoutMillis = 4_000) {
            synchronized(reports) { reports.map { it.second } == listOf("shown", "close") }
        }
    }


    /** ALR-31: the button names tomorrow's time, and another one can be fixed. */
    @Test
    fun theFirstDayButtonNamesTheStudyTimeAndAnotherOneCanBePicked() {
        show(
            StreakMoment(
                kind = StreakMoment.Kind.IGNITE,
                key = "ignite:2026-12-22",
                trigger = "first",
                askGoal = false,
                goalCurrent = null,
                goalXp = emptyMap(),
                from = 0,
                to = 1,
                week = weekCalendarMeta("2026-12-21", listOf("2026-12-22"), "2026-12-22"),
                studyTime = StudyTimeOfferDto("19:40"),
            ),
        )
        compose.onNode(hasContentDescription("Suring", substring = true, ignoreCase = true) and hasClickAction())
            .performClick()
        waitForText("Ertaga 19:40 da!")
        tapEnabled("Boshqa vaqt")
        compose.onNodeWithTag("study-time-sheet").assertIsDisplayed()
        compose.onNode(hasText("Ertalab") and hasClickAction()).performClick()
        compose.onNodeWithTag("study-time-save").performClick()
        waitForText("Ertaga 08:00 da!")
        tapEnabled("Ertaga 08:00 da!")
        compose.waitUntil(timeoutMillis = 4_000) { done.get() == 1 }
        // A picked time is fixed; the button then sends no second, soft one.
        assertEquals(listOf("fixed" to "08:00"), times.map { it.mode to it.time })
    }

    /**
     * Opt-in (`-e momentShots true`): the lit first-day screen and the sheet in every language and
     * font size on the display the emulator is set to, e.g. `wm size 640x1136` with `wm density 320`.
     * The button, «Boshqa vaqt» and the week must be on screen together; the pictures are for the eye.
     * The sheet is a window of its own and follows only the app's real language and font size, so it is
     * taken with `-e momentShots device`, one run for each `cmd locale set-app-locales` and `font_scale`.
     */
    @Test
    fun theFirstDayScreenFitsTheDisplayInEveryLanguage() {
        val args = InstrumentationRegistry.getArguments()
        val device = args.getString("momentShots") == "device"
        assumeTrue(device || args.getString("momentShots") == "true")
        val app = InstrumentationRegistry.getInstrumentation().targetContext
        val output = File(app.getExternalFilesDir(null), "study-time-qa").apply { mkdirs() }
        val problems = mutableListOf<String>()
        val own = app.resources.configuration
        val looks = if (device) listOf(AppLanguage.entries.first { it.androidTag == own.locales[0].language } to own.fontScale)
            else AppLanguage.entries.flatMap { language -> listOf(1f, 1.3f, 2f).map { language to it } }
        var look by mutableStateOf(looks.first())
        val environment = StreakMomentEnvironment(MainScope(), { null }) { _, _, days -> days }
        compose.setContent {
            val (language, scale) = look
            val configuration = Configuration(LocalConfiguration.current).apply {
                setLocale(Locale.forLanguageTag(language.androidTag)); fontScale = scale
            }
            key(look) {
                CompositionLocalProvider(
                    LocalContext provides app.createConfigurationContext(configuration),
                    LocalConfiguration provides configuration,
                    LocalDensity provides Density(LocalDensity.current.density, scale),
                ) {
                    PompHskAiTheme {
                        ProvideStreakMoments(environment) {
                            StreakMomentScreen(moment = firstDay("ignite:$look"), onDone = {})
                        }
                    }
                }
            }
        }
        for (next in looks) {
            look = next
            val name = "${next.first.androidTag}-${(next.second * 10).toInt()}"
            compose.waitForIdle()
            compose.onAllNodes(hasClickAction()).onFirst().performClick()
            val time = hasText("19:40", substring = true)
            compose.waitUntil(timeoutMillis = 10_000) {
                compose.onAllNodes(time).fetchSemanticsNodes().isNotEmpty() &&
                    compose.onAllNodes(hasTestTag("moment-other-time") and isEnabled()).fetchSemanticsNodes().isNotEmpty()
            }
            compose.waitForIdle()
            capture(File(output, "streak-$name.png"))
            val root = compose.onRoot().getUnclippedBoundsInRoot()
            for ((what, matcher) in listOf("button" to time, "other time" to hasTestTag("moment-other-time"),
                "last day" to hasTestTag("moment-day-6"))) {
                val node = compose.onAllNodes(matcher).onFirst()
                val bounds = node.getUnclippedBoundsInRoot()
                if (bounds.top < root.top || bounds.bottom > root.bottom || bounds.left < root.left ||
                    bounds.right > root.right || bounds.height <= 0.dp) problems += "$name: $what $bounds outside $root"
                // A day is a circle; a row that lacks room presses it flat.
                if (what == "last day" && bounds.height < bounds.width * 0.8f) problems += "$name: the week is pressed flat, $bounds"
            }
            val lines = mutableListOf<TextLayoutResult>()
            compose.onAllNodes(time, useUnmergedTree = true).onFirst()
                .performSemanticsAction(SemanticsActions.GetTextLayoutResult) { it(lines) }
            lines.firstOrNull()?.let { text ->
                if (text.lineCount != 1 || text.isLineEllipsized(0)) problems += "$name: button text in ${text.lineCount} lines"
            }
            if (!device) continue
            compose.onNodeWithTag("moment-other-time").performClick()
            compose.waitUntil(timeoutMillis = 8_000) {
                compose.onAllNodes(hasTestTag("study-time-sheet")).fetchSemanticsNodes().isNotEmpty()
            }
            compose.waitForIdle()
            capture(File(output, "sheet-$name.png"))
        }
        assertEquals(problems.joinToString("\n"), 0, problems.size)
    }

    private fun firstDay(key: String) = StreakMoment(
        kind = StreakMoment.Kind.IGNITE, key = key, trigger = "first", askGoal = false, goalCurrent = null,
        goalXp = emptyMap(), from = 0, to = 1,
        week = weekCalendarMeta("2026-12-21", listOf("2026-12-22"), "2026-12-22"), studyTime = StudyTimeOfferDto("19:40"),
    )

    private fun capture(file: File) {
        SystemClock.sleep(400)
        InstrumentationRegistry.getInstrumentation().uiAutomation.takeScreenshot()?.let { bitmap ->
            file.outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
            bitmap.recycle()
        }
    }
}
