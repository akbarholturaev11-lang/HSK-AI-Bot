package com.pomp.hskai.feature.profile

import android.content.res.Configuration
import android.content.ContentValues
import android.provider.MediaStore
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.settings.AppSettings
import com.pomp.hskai.core.settings.AppThemeMode
import com.pomp.hskai.data.api.InboxPaymentDto
import kotlinx.coroutines.runBlocking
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

    @Test fun inboxChromeAndStatesRenderInAllLocalesBothThemesAndLargeType() {
        val language = mutableStateOf("uz")
        val large = mutableStateOf(false)
        val state = mutableStateOf(InboxUiState(feed = AndroidInboxResponse(true)))
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val settings = AppSettings(context)
        var hostContext: android.content.Context? = null
        compose.setContent {
            val host = LocalView.current.context
            SideEffect { hostContext = host }
            val config = Configuration(LocalConfiguration.current).apply {
                setLocale(Locale.forLanguageTag(language.value))
                fontScale = if (large.value) 2f else 1f
            }
            val localized = context.createConfigurationContext(config)
            val screenDensity = LocalDensity.current.density
            CompositionLocalProvider(
                LocalContext provides localized,
                LocalConfiguration provides config,
                LocalDensity provides Density(screenDensity, config.fontScale),
            ) {
                PompHskAiTheme {
                    Box(Modifier.width(if (large.value) 320.dp else 390.dp)) {
                        InboxScreen(state = state.value,
                            listState = rememberLazyListState(), onBack = {}, onRetry = {},
                            onOpenChallenges = {}, onAction = {})
                    }
                }
            }
        }
        compose.waitForIdle()
        val host = requireNotNull(hostContext)
        val originalConfig = Configuration(host.resources.configuration)
        try {
            for (dark in listOf(false, true)) {
                runBlocking { settings.setThemeMode(if (dark) AppThemeMode.DARK else AppThemeMode.LIGHT) }
                compose.waitUntil(5_000) { PompColors.IsDark == dark }
                for (largeType in listOf(false, true)) {
                for (locale in listOf("uz", "ru", "tg")) {
                    val copy = context.createConfigurationContext(Configuration(context.resources.configuration).apply {
                        setLocale(Locale.forLanguageTag(locale))
                    })
                    compose.runOnIdle {
                        @Suppress("DEPRECATION")
                        host.resources.updateConfiguration(Configuration(originalConfig).apply {
                            setLocale(Locale.forLanguageTag(locale))
                        }, host.resources.displayMetrics)
                        language.value = locale
                        large.value = largeType
                        state.value = InboxUiState(feed = AndroidInboxResponse(true))
                    }
                    compose.onNodeWithContentDescription(copy.getString(R.string.hsk_common_action_back)).assertIsDisplayed()
                    compose.onNodeWithContentDescription(copy.getString(R.string.hsk_common_common_refresh)).assertIsDisplayed()
                    compose.onNodeWithText(copy.getString(R.string.hsk_course_pwa_inbox_empty)).assertIsDisplayed()
                    fun shot(name: String) {
                        compose.waitUntil(5_000) { PompColors.IsDark == dark }
                        val bitmap = compose.onNodeWithTag("inbox-surface").captureToImage().asAndroidBitmap()
                        // Gradle uninstalls the QA APK after connected tests.
                        // App-owned external files disappear then; synthetic
                        // MediaStore images survive for the report collector.
                        val values = ContentValues().apply {
                            put(MediaStore.Images.Media.DISPLAY_NAME, "${BuildConfig.FLAVOR}-$locale-${if (dark) "dark" else "light"}-${if (largeType) "large" else "normal"}-$name.png")
                            put(MediaStore.Images.Media.MIME_TYPE, "image/png")
                            put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/hsk-inbox-qa/${BuildConfig.FLAVOR}")
                        }
                        val uri = requireNotNull(context.contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values))
                        requireNotNull(context.contentResolver.openOutputStream(uri)).use {
                            check(bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it))
                        }
                    }
                    shot("empty")
                    compose.runOnIdle { state.value = InboxUiState(loading = true) }
                    compose.onNodeWithContentDescription(copy.getString(R.string.hsk_common_state_loading)).assertIsDisplayed()
                    shot("loading")
                    compose.runOnIdle {
                        state.value = InboxUiState(feed = AndroidInboxResponse(true,
                            notifications = listOf(InboxNoticeDto(1, title = copy.getString(R.string.profile_notifications_category_study),
                                body = copy.getString(R.string.profile_notifications_goal), action = "course", createdAt = "2026-12-02T09:00:00Z")),
                            paymentReviews = listOf(InboxPaymentDto(7, "approved", planType = "hsk30_unlock",
                                reviewedAt = "2026-12-02T08:00:00Z", amount = "89", currency = "TJS"))))
                    }
                    compose.onNodeWithText(copy.getString(R.string.profile_notifications_category_study)).assertIsDisplayed()
                    shot("data")
                    compose.runOnIdle { state.value = InboxUiState(error = ApiError.Offline) }
                    compose.onNodeWithText(copy.getString(ApiError.Offline.messageRes)).assertIsDisplayed()
                    shot("error")
                }
            }
            }
        } finally {
            runBlocking { settings.setThemeMode(AppThemeMode.LIGHT) }
            compose.runOnIdle {
                @Suppress("DEPRECATION")
                host.resources.updateConfiguration(originalConfig, host.resources.displayMetrics)
            }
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
