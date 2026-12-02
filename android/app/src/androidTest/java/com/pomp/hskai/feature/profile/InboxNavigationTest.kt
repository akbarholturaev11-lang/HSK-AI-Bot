package com.pomp.hskai.feature.profile

import android.content.res.Configuration
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.data.api.AndroidInboxResponse
import com.pomp.hskai.data.api.InboxNoticeDto
import com.pomp.hskai.feature.rating.RatingChallengesScreen
import com.pomp.hskai.feature.rating.RatingUiState
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.util.Locale

@RunWith(AndroidJUnit4::class)
class InboxNavigationTest {
    @get:Rule val compose = createComposeRule()

    @Test fun inboxChromeAndEmptyStateRemainReachableInAllLocalesAtLargeType() {
        val language = mutableStateOf("uz")
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        compose.setContent {
            val config = Configuration(LocalConfiguration.current).apply {
                setLocale(Locale.forLanguageTag(language.value))
                fontScale = 2f
            }
            val localized = context.createConfigurationContext(config)
            CompositionLocalProvider(LocalContext provides localized, LocalConfiguration provides config) {
                PompHskAiTheme {
                    Box(Modifier.width(320.dp)) {
                        InboxScreen(state = InboxUiState(feed = AndroidInboxResponse(true)),
                            listState = rememberLazyListState(), onBack = {}, onRetry = {},
                            onOpenChallenges = {}, onAction = {})
                    }
                }
            }
        }
        for (locale in listOf("uz", "ru", "tg")) {
            compose.runOnIdle { language.value = locale }
            val copy = context.createConfigurationContext(Configuration(context.resources.configuration).apply {
                setLocale(Locale.forLanguageTag(locale))
            })
            compose.onNodeWithContentDescription(copy.getString(R.string.hsk_common_action_back)).assertIsDisplayed()
            compose.onNodeWithContentDescription(copy.getString(R.string.hsk_common_common_refresh)).assertIsDisplayed()
            compose.onNodeWithText(copy.getString(R.string.hsk_course_pwa_inbox_empty)).assertIsDisplayed()
        }
    }

    @Test fun profileBellBesideSettingsOpensGeneralInboxAndChallengesReturnOneStep() {
        var settings = 0
        compose.setContent {
            PompHskAiTheme {
                var inbox by remember { mutableStateOf(false) }
                var challenges by remember { mutableStateOf(false) }
                val list = rememberLazyListState()
                when {
                    challenges -> RatingChallengesScreen(
                        state = RatingUiState(isLoading = false), onRespond = { _, _ -> },
                        onStartChallenge = {}, onBack = { challenges = false })
                    inbox -> InboxScreen(
                        state = InboxUiState(feed = AndroidInboxResponse(true)), listState = list,
                        onBack = { inbox = false }, onRetry = {},
                        onOpenChallenges = { challenges = true }, onAction = {})
                    else -> Column {
                        ProfileToolbar(onOpenSettings = { settings++ }, onOpenNotifications = { inbox = true },
                            hints = emptyList(), onDismissHint = {})
                    }
                }
            }
        }
        val bell = compose.onNodeWithContentDescription("Bildirishnomalar")
        val setting = compose.onNodeWithContentDescription("Sozlamalar")
        val bellBounds = bell.fetchSemanticsNode().boundsInRoot
        val settingsBounds = setting.fetchSemanticsNode().boundsInRoot
        assertTrue(bellBounds.right <= settingsBounds.left)
        setting.performClick()
        compose.runOnIdle { assertEquals(1, settings) }
        bell.performClick()
        compose.onNodeWithText("Hozircha bildirishnomalar yo‘q.").assertIsDisplayed()
        compose.onNodeWithText("Bellashuvlar va chaqiruvlar").performClick()
        compose.onNodeWithText("Bellashuvlar").assertIsDisplayed()
        compose.onNodeWithContentDescription("Orqaga").performClick()
        compose.onNodeWithText("Hozircha bildirishnomalar yo‘q.").assertIsDisplayed()
        compose.onNodeWithContentDescription("Orqaga").performClick()
        compose.onNodeWithContentDescription("Bildirishnomalar").assertIsDisplayed()
    }

    @Test fun failedRefreshKeepsNoticeAndRetryAndCourseActionUsable() {
        var retries = 0
        var action = ""
        val state = mutableStateOf(InboxUiState(error = ApiError.Offline, feed = AndroidInboxResponse(true,
            notifications = listOf(InboxNoticeDto(1, title = "Stored lesson", body = "Continue", action = "course")))))
        compose.setContent {
            PompHskAiTheme {
                InboxScreen(
                    state = state.value,
                    listState = rememberLazyListState(), onBack = {}, onRetry = { retries++ },
                    onOpenChallenges = {}, onAction = { action = it })
            }
        }
        val rowBefore = compose.onNodeWithText("Stored lesson").fetchSemanticsNode().boundsInRoot
        compose.runOnIdle { state.value = state.value.copy(loading = true, error = null) }
        assertEquals(rowBefore, compose.onNodeWithText("Stored lesson").fetchSemanticsNode().boundsInRoot)
        compose.runOnIdle { state.value = state.value.copy(loading = false, error = ApiError.Offline) }
        compose.onNodeWithText("Stored lesson").assertIsDisplayed().performClick()
        compose.runOnIdle { assertEquals("course", action) }
        compose.onAllNodesWithText("Qayta urinish").onFirst().performClick()
        compose.runOnIdle { assertEquals(1, retries) }
        compose.onNodeWithText("Hozircha bildirishnomalar yo‘q.").assertDoesNotExist()
    }
}
