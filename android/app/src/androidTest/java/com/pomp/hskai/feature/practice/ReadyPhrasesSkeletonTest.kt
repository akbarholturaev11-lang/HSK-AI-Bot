package com.pomp.hskai.feature.practice

import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.design.components.HSK_SKELETON_TAG
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import kotlin.math.abs

/**
 * NXT-001 3.3: Ready Phrases shows its back button, search, filters and
 * placeholder cards while the catalogue loads, not a centred spinner, and the
 * search and the first card stay where they were when the phrases land.
 */
@RunWith(AndroidJUnit4::class)
class ReadyPhrasesSkeletonTest {
    @get:Rule val compose = createComposeRule()

    @Test fun theScreenFrameShowsWhileTheCatalogueLoadsAndStaysPut() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val app = context.applicationContext as HskAiApplication
        val asset = context.assets.open("ready-phrases-v1.json").bufferedReader().use { it.readText() }
        val held = CompletableDeferred<String>()
        compose.setContent {
            PompHskAiTheme {
                ReadyPhrasesScreen(
                    language = "uz",
                    settings = app.appSettings,
                    json = app.json,
                    onBack = {},
                    catalogText = { held.await() },
                )
            }
        }

        val search = compose.onNode(hasSetTextAction())
        search.assertIsDisplayed()
        val heading = compose.onNodeWithText(context.getString(R.string.hsk_course_ready_phrases))
        heading.assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.hsk_course_ready_phrases_all)).assertIsDisplayed()
        compose.onAllNodesWithTag(HSK_SKELETON_TAG, useUnmergedTree = true).onFirst().assertIsDisplayed()
        compose.onAllNodes(SemanticsMatcher.expectValue(SemanticsProperties.ProgressBarRangeInfo, ProgressBarRangeInfo.Indeterminate))
            .assertCountEquals(0)
        compose.onAllNodesWithText(context.getString(R.string.ready_phrases_count, 0, 0)).assertCountEquals(0)
        val searchTop = search.getUnclippedBoundsInRoot().top
        assertTrue(heading.getUnclippedBoundsInRoot().bottom <= searchTop)
        val placeholderTop = compose.onAllNodesWithTag(HSK_SKELETON_TAG, useUnmergedTree = true).onFirst()
            .getUnclippedBoundsInRoot().top

        held.complete(asset)
        compose.waitUntil(5_000) {
            compose.onAllNodesWithTag(HSK_SKELETON_TAG, useUnmergedTree = true).fetchSemanticsNodes().isEmpty()
        }
        val listTop = compose.onNodeWithTag(READY_PHRASES_LIST_TAG).getUnclippedBoundsInRoot().top
        assertTrue("search moved", abs((search.getUnclippedBoundsInRoot().top - searchTop).value) <= 0.5f)
        assertTrue("the first card starts where the placeholders started ($placeholderTop vs $listTop)",
            abs((listTop - placeholderTop).value) <= 8.5f)
    }
}
