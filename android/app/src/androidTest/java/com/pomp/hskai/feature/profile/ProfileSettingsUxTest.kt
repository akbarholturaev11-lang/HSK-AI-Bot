package com.pomp.hskai.feature.profile

import android.content.res.Configuration
import androidx.activity.OnBackPressedDispatcherOwner
import androidx.activity.compose.LocalOnBackPressedDispatcherOwner
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isToggleable
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeDown
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.auth.AuthProvider
import com.pomp.hskai.core.auth.LinkedIdentity
import com.pomp.hskai.core.settings.DailyGoal
import com.pomp.hskai.core.auth.LinkedAccount
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.settings.AppSettings
import com.pomp.hskai.core.settings.AppThemeMode
import com.pomp.hskai.data.api.AndroidProfileResponse
import com.pomp.hskai.data.api.AndroidProfileUserDto
import java.io.File
import java.util.Locale
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ProfileSettingsUxTest {
    @get:Rule val compose = createComposeRule()
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private fun text(id: Int) = context.getString(id)
    private fun pressSystemBack(owner: OnBackPressedDispatcherOwner?) {
        // Exercise Compose's registered BackHandler directly. A synthetic
        // KEYCODE_BACK is focus-sensitive on headless CI emulators.
        compose.runOnIdle { checkNotNull(owner).onBackPressedDispatcher.onBackPressed() }
    }

    @Composable
    private fun Profile(
        onRefresh: () -> Unit = {},
        onSave: (String, String) -> Unit = { _, _ -> },
        loading: Boolean = false,
        onSelectLanguage: ((AppLanguage) -> Unit)? = null,
        onSelectGoal: ((Int) -> Unit)? = null,
        onSettingsVisibilityChange: (Boolean) -> Unit = {},
        studySettings: ProfileSettingsState = ProfileSettingsState(),
        onStudyToggle: (Boolean) -> Unit = {},
        onOpenSupport: (String) -> Unit = {},
        websiteOpening: Boolean = false,
    ) {
        ProfileScreen(
            account = LinkedAccount("Test learner", AppLanguage.UZBEK, "hsk1", "pro", true),
            state = ProfileUiState(isLoading = loading, profile = AndroidProfileResponse(
                ok = true, user = AndroidProfileUserDto(name = "Test learner", phone = "+998000000000"),
            )),
            settings = studySettings, courseProgress = null, courseUser = null,
            dailyXp = 10, dailyGoal = 20, notificationsEnabled = true,
            onOpenFriends = {}, onOpenGoal = {}, onOpenLanguage = {}, onToggleNotifications = onStudyToggle,
            onOpenWidget = {}, onOpenSupport = onOpenSupport, onRefresh = onRefresh,
            websiteOpening = websiteOpening,
            onLogout = {}, onUnlinkDevice = {}, onSaveProfile = onSave,
            onSelectLanguage = onSelectLanguage, onSelectGoal = onSelectGoal,
            onSettingsVisibilityChange = onSettingsVisibilityChange,
            identities = IdentitiesUiState(hasLoaded = true, telegramLinked = true,
                identities = listOf(LinkedIdentity("test-google", AuthProvider.GOOGLE, "l***@example.com", "Learner")),
                available = listOf(AuthProvider.GOOGLE, AuthProvider.APPLE)),
        )
    }

    @Test fun notificationSwitchStaysUsableDuringLanguageAndNotificationSync() {
        val choices = mutableListOf<Boolean>()
        compose.setContent { PompHskAiTheme {
            Profile(studySettings = ProfileSettingsState(isSavingNotifications = true,
                isSavingLanguage = true), onStudyToggle = choices::add)
        } }
        compose.onNodeWithContentDescription(text(R.string.profile_mini_settings)).performClick()
        compose.onNodeWithText(text(R.string.hsk_course_notif)).performClick()
        compose.onNode(isToggleable()).assertIsEnabled().performClick()
        compose.runOnIdle { assertEquals(listOf(false), choices) }
    }

    @Test fun websiteEntryUsesTheSameAccountNavigationInBothFlavors() {
        val opened = mutableListOf<String>()
        compose.setContent { PompHskAiTheme { Profile(onOpenSupport = opened::add) } }
        compose.onNodeWithContentDescription(text(R.string.profile_mini_settings)).performClick()
        compose.onNodeWithTag("profile-settings-scroll").performScrollToNode(
            androidx.compose.ui.test.hasText(text(R.string.hsk_common_action_openWebsite)))
        val folder = File(context.getExternalFilesDir(null), "profile-settings-qa").apply { mkdirs() }
        val bitmap = compose.onNodeWithTag("profile-settings-surface").captureToImage().asAndroidBitmap()
        File(folder, "website-${com.pomp.hskai.BuildConfig.FLAVOR}.png").outputStream().use {
            bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it)
        }
        compose.onNodeWithText(text(R.string.hsk_common_action_openWebsite)).assertIsEnabled().performClick()
        compose.runOnIdle { assertEquals(listOf("https://hskai.app/uz/"), opened) }
    }

    @Test fun settingsNavigateInlineAndRestoreTheHostBottomBar() {
        var fullScreenSettings = false
        compose.setContent {
            PompHskAiTheme { Profile(onSettingsVisibilityChange = { fullScreenSettings = it }) }
        }
        compose.onNodeWithContentDescription(text(R.string.profile_mini_settings)).performClick()
        compose.waitUntil(5_000) { fullScreenSettings }
        compose.onNodeWithTag("profile-settings-surface").assertIsDisplayed()
        compose.onNodeWithContentDescription(text(R.string.hsk_common_action_back)).performClick()
        compose.waitUntil(5_000) { !fullScreenSettings }
        compose.onNodeWithTag("profile-settings-surface").assertDoesNotExist()
    }

    @Test fun systemBackNavigatesSettingsSubpageThenReturnsToProfile() {
        var backOwner: OnBackPressedDispatcherOwner? = null
        compose.setContent {
            backOwner = LocalOnBackPressedDispatcherOwner.current
            PompHskAiTheme { Profile() }
        }
        compose.onNodeWithContentDescription(text(R.string.profile_mini_settings)).performClick()
        compose.onNodeWithText(text(R.string.profile_appearance)).performClick()
        compose.onNodeWithText(text(R.string.profile_theme_dark)).assertIsDisplayed()
        pressSystemBack(backOwner)
        compose.onNodeWithText(text(R.string.hsk_course_lang)).assertIsDisplayed()
        pressSystemBack(backOwner)
        compose.onNodeWithTag("profile-settings-surface").assertDoesNotExist()
        compose.onNodeWithContentDescription(text(R.string.profile_mini_settings)).assertIsDisplayed()
    }

    @Test fun settingsExposePreferencesDirectlyAndBackReturnsToTheSameList() {
        compose.setContent { PompHskAiTheme { Profile() } }
        compose.onNodeWithContentDescription(text(R.string.profile_mini_settings)).performClick()
        compose.onNodeWithText(text(R.string.hsk_course_lang)).assertIsDisplayed()
        compose.onNodeWithText(text(R.string.profile_mini_daily_goal)).assertIsDisplayed()
        compose.onNodeWithText(text(R.string.profile_appearance)).performClick()
        compose.onNodeWithText(text(R.string.profile_theme_dark)).assertIsDisplayed()
        compose.onNodeWithContentDescription(text(R.string.hsk_common_action_back)).performClick()
        compose.onNodeWithText(text(R.string.hsk_course_lang)).assertIsDisplayed()
        compose.onNodeWithText(text(R.string.profile_settings_intro)).assertDoesNotExist()
    }

    @Test fun accountHasEditableDetailsWithoutTechnicalFieldsAndClosesBackToSettings() {
        val saves = mutableListOf<Pair<String, String>>()
        compose.setContent { PompHskAiTheme { Profile(onSave = { name, avatar -> saves.add(name to avatar) }) } }
        compose.onNodeWithContentDescription(text(R.string.profile_mini_settings)).performClick()
        compose.onNodeWithTag("profile-settings-scroll").performScrollToNode(hasText(text(R.string.profile_account_title)))
        compose.onNodeWithText(text(R.string.profile_account_title)).performClick()
        compose.onNodeWithText(text(R.string.profile_account_subtitle)).assertDoesNotExist()
        compose.onNodeWithText(text(R.string.profile_security_note)).assertDoesNotExist()
        compose.onNodeWithText("+998000000000").assertDoesNotExist()
        compose.onNodeWithText(text(R.string.profile_account_telegram)).assertDoesNotExist()
        compose.onNodeWithText(text(R.string.profile_account_name)).performTextReplacement("  Renamed learner  ")
        compose.onNodeWithText(text(R.string.profile_account_save)).assertIsEnabled().performClick()
        compose.runOnIdle { assertEquals(listOf("Renamed learner" to ""), saves) }
        compose.onNodeWithContentDescription(text(R.string.hsk_common_action_close)).performClick()
        // The account bottom sheet may still be in its dismiss animation on CI emulators.
        // Wait until it leaves the semantics tree so "Hisob" resolves to the settings row only.
        compose.waitUntil(5_000) {
            compose.onAllNodesWithTag("profile-account").fetchSemanticsNodes().isEmpty()
        }
        compose.onNodeWithTag("profile-settings-scroll").assertIsDisplayed()
        compose.onNodeWithText(text(R.string.profile_account_title)).assertIsDisplayed()
    }

    @Test fun languageAndGoalPickersReturnToSettingsAfterChoosing() {
        val languages = mutableListOf<AppLanguage>()
        val goals = mutableListOf<Int>()
        compose.setContent {
            PompHskAiTheme { Profile(onSelectLanguage = { languages.add(it) }, onSelectGoal = { goals.add(it) }) }
        }
        compose.onNodeWithContentDescription(text(R.string.profile_mini_settings)).performClick()
        compose.onNodeWithText(text(R.string.hsk_course_lang)).performClick()
        compose.onNodeWithText(text(R.string.language_ru)).performClick()
        compose.onNodeWithTag("profile-settings-scroll").assertIsDisplayed()
        compose.runOnIdle { assertEquals(listOf(AppLanguage.RUSSIAN), languages) }
        compose.onNodeWithText(text(R.string.profile_mini_daily_goal)).performClick()
        val goal = DailyGoal.CHOICES.last()
        compose.onNodeWithText(context.getString(R.string.profile_goal_option, goal)).performClick()
        compose.onNodeWithTag("profile-settings-scroll").assertIsDisplayed()
        compose.runOnIdle { assertEquals(listOf(goal), goals) }
    }

    @Test fun avatarNameAndProBadgeStackInTheCenteredProfileHeader() {
        compose.setContent { PompHskAiTheme { Profile() } }
        val avatar = compose.onNodeWithTag("profile-edit-avatar").assertIsDisplayed().fetchSemanticsNode().boundsInRoot
        val name = compose.onNodeWithText("Test learner").assertIsDisplayed().fetchSemanticsNode().boundsInRoot
        val badge = compose.onNodeWithTag("profile-access-badge").assertIsDisplayed().fetchSemanticsNode().boundsInRoot
        assertTrue("The name sits below the avatar", name.top >= avatar.bottom)
        assertTrue("The badge sits below the name without overlap", badge.top >= name.bottom)
        assertEquals("Name centered under the avatar", avatar.center.x, name.center.x, 2f)
        assertEquals("Badge centered under the avatar", avatar.center.x, badge.center.x, 2f)
    }

    @Test fun pullDownRefreshesTheProfileWithoutOpeningSettingsOrWritingTheAccount() {
        var refreshes = 0
        var saves = 0
        compose.setContent { PompHskAiTheme { Profile(onRefresh = { refreshes++ }, onSave = { _, _ -> saves++ }) } }
        compose.onNodeWithTag("profile-refresh").performTouchInput {
            swipeDown(startY = height * .05f, endY = height * .85f, durationMillis = 600)
        }
        compose.waitUntil(5_000) { refreshes == 1 }
        compose.runOnIdle { assertEquals(0, saves) }
        compose.onNodeWithTag("profile-settings-scroll").assertDoesNotExist()
    }

    @Suppress("DEPRECATION")
    @Test fun profileSettingsAndAccountRenderInAllLocalesAndBothThemes() {
        val locale = mutableStateOf("uz")
        val appSettings = AppSettings(context)
        val folder = File(context.getExternalFilesDir(null), "profile-settings-qa").apply { mkdirs() }
        var hostContext: android.content.Context? = null
        compose.setContent {
            val viewContext = LocalView.current.context
            SideEffect { hostContext = viewContext }
            val configuration = Configuration(context.resources.configuration).apply {
                setLocale(Locale.forLanguageTag(locale.value))
            }
            val localized = context.createConfigurationContext(configuration)
            CompositionLocalProvider(LocalContext provides localized, LocalConfiguration provides configuration) {
                key(locale.value) { PompHskAiTheme { Profile() } }
            }
        }
        compose.waitForIdle()
        val host = requireNotNull(hostContext)
        val originalConfiguration = Configuration(host.resources.configuration)
        try {
            for (dark in listOf(false, true)) {
                runBlocking { appSettings.setThemeMode(if (dark) AppThemeMode.DARK else AppThemeMode.LIGHT) }
                compose.waitUntil(5_000) { PompColors.IsDark == dark }
                for (language in listOf("uz", "ru", "tg")) {
                    val config = Configuration(originalConfiguration).apply { setLocale(Locale.forLanguageTag(language)) }
                    // Recreate the screen even when the first locale repeats.
                    compose.runOnIdle {
                        host.resources.updateConfiguration(config, host.resources.displayMetrics)
                        locale.value = "en"
                    }
                    compose.waitForIdle()
                    compose.runOnIdle { locale.value = language }
                    compose.waitForIdle()
                    val strings = context.createConfigurationContext(config)
                    fun shot(tag: String, name: String) {
                        val bitmap = compose.onNodeWithTag(tag).captureToImage().asAndroidBitmap()
                        File(folder, "$language-${if (dark) "dark" else "light"}-$name.png").outputStream().use {
                            bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it)
                        }
                    }
                    shot("profile-refresh", "profile")
                    compose.onNodeWithContentDescription(strings.getString(R.string.profile_mini_settings)).performClick()
                    compose.onNodeWithTag("profile-settings-scroll").performScrollToNode(hasText(strings.getString(R.string.hsk_course_lang)))
                    compose.onNodeWithText(strings.getString(R.string.hsk_course_lang)).assertIsDisplayed()
                    shot("profile-settings-surface", "settings")
                    compose.onNodeWithTag("profile-settings-scroll").performScrollToNode(hasText(strings.getString(R.string.profile_account_title)))
                    compose.onNodeWithText(strings.getString(R.string.profile_account_title)).performClick()
                    compose.onNodeWithText(strings.getString(R.string.profile_account_name)).assertIsDisplayed()
                    compose.onNodeWithText(strings.getString(R.string.profile_account_save)).assertIsDisplayed()
                    shot("profile-account", "account")
                    compose.onNodeWithContentDescription(strings.getString(R.string.hsk_common_action_close)).performClick()
                    compose.onNodeWithContentDescription(strings.getString(R.string.hsk_common_action_back)).performClick()
                }
            }
        } finally {
            runBlocking { appSettings.setThemeMode(AppThemeMode.LIGHT) }
            compose.runOnIdle {
                host.resources.updateConfiguration(originalConfiguration, host.resources.displayMetrics)
            }
        }
    }
}
