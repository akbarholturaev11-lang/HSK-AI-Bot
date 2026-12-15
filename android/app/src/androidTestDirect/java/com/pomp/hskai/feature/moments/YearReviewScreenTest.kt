package com.pomp.hskai.feature.moments

import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.YearReviewDto
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** ALR-19 on Android: the year in review story, in the default (Uzbek) copy. */
@RunWith(AndroidJUnit4::class)
class YearReviewScreenTest {

    @get:Rule
    val compose = createComposeRule()

    private val reports = mutableListOf<Pair<String, String>>()
    private var done = 0

    @Before
    fun setUp() = MomentLedger.clearForTest()

    @After
    fun tearDown() = MomentLedger.clearForTest()

    private val review = YearReviewDto(
        year = 2026, key = "year:2026", days = 3, lessons = 0, xp = 60, words = 0,
        longestStreak = 0, level = "HSK 1", topMonth = 12, persona = null,
    )

    private fun show() {
        compose.setContent {
            PompHskAiTheme {
                YearReviewScreen(
                    review = review,
                    report = { action, card -> synchronized(reports) { reports += action to card } },
                    onDone = { done += 1 },
                )
            }
        }
    }

    private fun waitForText(text: String) = compose.waitUntil(timeoutMillis = 8_000) {
        compose.onAllNodes(hasText(text, substring = true, ignoreCase = true)).fetchSemanticsNodes().isNotEmpty()
    }

    private fun tap(text: String) = compose.onAllNodes(hasText(text, substring = true)).onFirst().performClick()

    @Test
    fun theStoryWalksThroughTheServersNumbersOnce() {
        show()
        waitForText("2026-yil natijalaringizni")
        waitForText("1 / 6")
        tap("Boshladik")
        waitForText("Bu yil 3 kun o'qidingiz.")
        tap("Davom etish")
        waitForText("60 XP to'pladingiz.")
        tap("Davom etish")
        waitForText("Hozir siz HSK 1 darajasidasiz.")
        tap("Davom etish")
        waitForText("Moment keldi")
        assertTrue(compose.onAllNodes(hasText("Davom etish")).fetchSemanticsNodes().isEmpty())
        tap("Moment keldi")
        waitForText("Natijalaringizni ulashing")
        waitForText("6 / 6")
        tap("Davom etish")
        compose.waitUntil(timeoutMillis = 4_000) { done == 1 }

        assertEquals(listOf("shown" to "intro", "done" to "share"), synchronized(reports) { reports.toList() })
        assertTrue("year:2026" in MomentLedger.keys())
    }

    @Test
    fun aParentRefreshDoesNotDismissAnOpenStoryOrReplayItOnReentry() {
        val step = mutableStateOf(0)
        val offer = CourseMomentDto(kind = "year", key = review.key)
        val rendered = mutableListOf<Pair<Int, String?>>()
        compose.setContent {
            val revision = step.value
            val history = rememberHomeMomentHistory(offer.key, idle = revision != 2)
            val offered = YearReviewPlan.offered(offer, history)
            androidx.compose.runtime.SideEffect { rendered += revision to offered }
            if (offered != null && revision != 2) {
                PompHskAiTheme {
                    YearReviewScreen(review = review, report = { _, _ -> }, onDone = {})
                }
            }
        }
        waitForText("2026-yil natijalaringizni")
        compose.runOnIdle {
            assertTrue(review.key in MomentLedger.keys())
            step.value = 1
        }
        compose.runOnIdle {
            assertEquals(1 to review.key, rendered.last())
            step.value = 2
        }
        compose.runOnIdle { step.value = 3 }
        compose.runOnIdle {
            assertEquals(3 to null, rendered.last())
            MomentLedger.clearSession()
            assertEquals(review.key, YearReviewPlan.offered(offer))
        }
    }

    @Test
    fun closingReportsTheCardItWasClosedOn() {
        show()
        waitForText("2026-yil natijalaringizni")
        compose.onAllNodes(hasContentDescription("Yopish")).onFirst().performClick()
        compose.waitUntil(timeoutMillis = 4_000) { done == 1 }
        assertEquals(listOf("shown" to "intro", "close" to "intro"), synchronized(reports) { reports.toList() })
    }
}
