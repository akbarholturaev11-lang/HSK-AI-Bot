package com.pomp.hskai.feature.profile

import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.auth.LinkedAccount
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.data.api.AndroidProfileResponse
import com.pomp.hskai.data.api.AndroidProfileUserDto
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import kotlin.math.abs

/**
 * NXT-001 3.4: while the profile loads, its compact loader is a row of the
 * list after the last section (not an overlay or a blank screen), and the
 * header and the first section stay within 8 dp when the profile lands.
 */
@RunWith(AndroidJUnit4::class)
class ProfileLoadingLayoutTest {
    @get:Rule val compose = createComposeRule()
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val account = LinkedAccount("Test learner", AppLanguage.UZBEK, "hsk1", "free", false)
    private val state = mutableStateOf(ProfileUiState(isLoading = true))

    private val inlineLoader = SemanticsMatcher.expectValue(SemanticsProperties.ProgressBarRangeInfo,
        ProgressBarRangeInfo.Indeterminate) and hasAnyAncestor(hasTestTag("profile-list"))

    @Test fun theLoaderIsAListRowAndTheHeaderStaysPut() {
        compose.setContent {
            PompHskAiTheme {
                ProfileScreen(
                    account = account, state = state.value,
                    settings = ProfileSettingsState(), courseProgress = null, courseUser = null,
                    dailyXp = 0, dailyGoal = 20, notificationsEnabled = true,
                    onOpenFriends = {}, onOpenGoal = {}, onOpenLanguage = {}, onToggleNotifications = {},
                    onOpenWidget = {}, onOpenSupport = {}, onRefresh = {},
                    onLogout = {}, onUnlinkDevice = {}, onSaveProfile = { _, _ -> },
                    identities = IdentitiesUiState(hasLoaded = true),
                )
            }
        }
        val settings = compose.onNodeWithContentDescription(context.getString(R.string.profile_mini_settings))
        val headerTop = settings.getUnclippedBoundsInRoot().top
        val nameTop = compose.onAllNodesWithText("Test learner", useUnmergedTree = true).onFirst()
            .getUnclippedBoundsInRoot().top

        compose.onNodeWithTag("profile-list").performScrollToNode(inlineLoader)
        val list = compose.onNodeWithTag("profile-list").getUnclippedBoundsInRoot()
        val loader = compose.onNode(inlineLoader, useUnmergedTree = true).getUnclippedBoundsInRoot()
        assertTrue("the loader sits inside the list ($loader in $list)",
            loader.top >= list.top && loader.bottom <= list.bottom)

        state.value = ProfileUiState(isLoading = false, profile = AndroidProfileResponse(
            ok = true, user = AndroidProfileUserDto(name = "Test learner"),
        ))
        compose.waitForIdle()
        compose.onNodeWithTag("profile-list").performScrollToNode(
            SemanticsMatcher.expectValue(SemanticsProperties.ContentDescription,
                listOf(context.getString(R.string.profile_mini_settings))))
        val headerAfter = settings.getUnclippedBoundsInRoot().top
        val nameAfter = compose.onAllNodesWithText("Test learner", useUnmergedTree = true).onFirst()
            .getUnclippedBoundsInRoot().top
        assertTrue("header moved ${headerAfter - headerTop}", abs((headerAfter - headerTop).value) <= 8.5f)
        assertTrue("first section moved ${nameAfter - nameTop}", abs((nameAfter - nameTop).value) <= 8.5f)
        compose.onAllNodes(inlineLoader, useUnmergedTree = true).fetchSemanticsNodes().let {
            assertTrue("the loader leaves with the data", it.isEmpty())
        }
        compose.onNodeWithTag("profile-edit-avatar").performClick()
        compose.onNodeWithTag("profile-avatar-editor").assertExists()
        compose.onNodeWithTag("profile-account").assertDoesNotExist()
    }
}
