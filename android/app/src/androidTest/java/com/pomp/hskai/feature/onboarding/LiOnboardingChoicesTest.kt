package com.pomp.hskai.feature.onboarding

import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.activity.ComponentActivity
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompTypography
import com.pomp.hskai.core.design.pompColorScheme
import com.pomp.hskai.core.testing.bringActivityToForeground
import androidx.compose.material3.MaterialTheme
import com.pomp.hskai.data.api.AndroidTrialDto
import com.pomp.hskai.feature.profile.ProfileUiState
import java.io.File
import java.util.Locale
import org.junit.Rule
import org.junit.Test
import org.junit.Assert.*

class LiOnboardingChoicesTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val context get() = InstrumentationRegistry.getInstrumentation().targetContext
    private fun capture(name: String) {
        val image = compose.onRoot().captureToImage().asAndroidBitmap()
        File(context.cacheDir, "li-parity-$name.png").outputStream().use { image.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }
    private fun renderChoices(lang: String, height: Int = 700, fontScale: Float = 1f) {
        val configuration = Configuration(context.resources.configuration).apply { setLocale(Locale.forLanguageTag(lang)) }
        val localized = context.createConfigurationContext(configuration)
        var minutes by mutableIntStateOf(10)
        var backCalls = 0; var nextCalls = 0
        compose.setContent {
            CompositionLocalProvider(LocalContext provides localized, LocalConfiguration provides configuration,
                LocalDensity provides Density(LocalDensity.current.density, fontScale)) {
                PompHskAiTheme {
                    LiOnboardingChoices(OnboardingUiState(liEnabled = true, step = LiOnboardingScene.Time.ordinal, dailyMinutes = minutes), ProfileUiState(),
                        onGoal = {}, onMinutes = { minutes = it }, onFocus = {}, onStreak = {},
                        onBack = { backCalls++ }, onNext = { nextCalls++ }, onFinish = {}, onTrial = {}, onRetryTrial = {},
                        modifier = Modifier.size(320.dp, height.dp))
                }
            }
        }
        val backLabel = localized.getString(R.string.li_copy_back)
        compose.onNodeWithText(backLabel).assertDoesNotExist()
        val back = compose.onNodeWithContentDescription(backLabel).assertIsDisplayed()
        val next = compose.onNodeWithText(localized.getString(R.string.li_copy_cont)).assertIsDisplayed()
        val footerTop = next.getUnclippedBoundsInRoot().top
        val backBounds = back.getUnclippedBoundsInRoot()
        assertTrue(backBounds.bottom - backBounds.top >= 48.dp)
        val unit = localized.getString(R.string.li_copy_min)
        listOf(5, 10, 15, 20, 30).forEach { value ->
            val choice = compose.onNodeWithText("$value $unit").performScrollTo().assertIsDisplayed()
            assertTrue("Choice $value must stay above footer", choice.getUnclippedBoundsInRoot().bottom < footerTop)
            assertEquals(footerTop, next.getUnclippedBoundsInRoot().top)
        }
        compose.onNodeWithText("20 $unit").performScrollTo().performClick()
        compose.onNodeWithText(localized.getString(R.string.li_times_20_say)).performScrollTo().assertIsDisplayed()
        capture("time-$lang-$height-font$fontScale")
        back.performClick(); next.performClick()
        compose.runOnIdle { assertEquals(20, minutes); assertEquals(1, backCalls); assertEquals(1, nextCalls) }
    }
    @Test fun uzbekChoicesAt320() = renderChoices("uz")
    @Test fun russianChoicesAt320() = renderChoices("ru")
    @Test fun tajikChoicesAt320() = renderChoices("tg")
    @Test fun shortViewportScrollsChoicesWithoutMovingFooter() = renderChoices("ru", height = 510)
    @Test fun enlargedTajikTextKeepsChoicesAndFooterReachable() = renderChoices("tg", height = 700, fontScale = 2f)

    @Test fun versionBooksBlendIntoTheSameLightPaperAsThePwa() {
        compose.setContent { PompHskAiTheme {
            LiOnboardingChoices(OnboardingUiState(liEnabled = true, step = LiOnboardingScene.Version.ordinal), ProfileUiState(),
                onGoal = {}, onMinutes = {}, onFocus = {}, onStreak = {}, onBack = {}, onNext = {},
                onFinish = {}, onTrial = {}, onRetryTrial = {})
        } }
        val bitmap = compose.onNodeWithContentDescription(context.getString(R.string.li_copy_hsk20note))
            .captureToImage().asAndroidBitmap()
        val pixel = bitmap.getPixel(2, 2)
        assertTrue(kotlin.math.abs(android.graphics.Color.red(pixel) - 253) <= 3)
        assertTrue(kotlin.math.abs(android.graphics.Color.green(pixel) - 249) <= 3)
        assertTrue(kotlin.math.abs(android.graphics.Color.blue(pixel) - 240) <= 3)
    }

    @Test fun goalsUseCheckboxesAndClearingLastChoiceDisablesContinue() {
        var state by mutableStateOf(OnboardingUiState(liEnabled = true, step = LiOnboardingScene.Goal.ordinal, selectedGoals = emptyList()))
        compose.setContent { PompHskAiTheme {
            LiOnboardingChoices(state, ProfileUiState(),
                onGoal = { goal -> state = state.copy(selectedGoals = if (goal in state.selectedGoals) state.selectedGoals - goal else state.selectedGoals + goal) },
                onMinutes = {}, onFocus = {}, onStreak = {}, onBack = {}, onNext = {}, onFinish = {}, onTrial = {}, onRetryTrial = {})
        } }
        compose.onNodeWithText(context.getString(R.string.li_copy_cont)).assertIsNotEnabled()
        compose.onAllNodes(SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Checkbox)).assertCountEquals(5)
        val travel = compose.onNodeWithText(context.getString(R.string.li_goals_travel_hd))
        travel.performScrollTo().performClick()
        compose.onNodeWithText(context.getString(R.string.li_copy_cont)).assertIsEnabled()
        travel.performScrollTo().performClick()
        compose.onNodeWithText(context.getString(R.string.li_copy_cont)).assertIsNotEnabled()
    }
    private fun trial(state: State<ProfileUiState>, onRetry: () -> Unit = {}, onTrial: () -> Unit = {}) {
        compose.setContent { PompHskAiTheme {
            LiOnboardingChoices(OnboardingUiState(liEnabled = true, step = LiOnboardingScene.ProIntro.ordinal,
                selectedGoals = listOf("travel"), dailyMinutes = 20, streakTargetDays = 30), state.value,
                onGoal = {}, onMinutes = {}, onFocus = {}, onStreak = {}, onBack = {}, onNext = {},
                onFinish = {}, onTrial = onTrial, onRetryTrial = onRetry)
        } }
    }
    @Test fun loadingTrialStatusShowsTheProStepFrameWithoutASpinner() {
        trial(mutableStateOf(ProfileUiState(trialLoading = true)))
        compose.onNodeWithText("HSK AI PRO").assertIsDisplayed()
        compose.onAllNodesWithTag(com.pomp.hskai.core.design.components.HSK_SKELETON_TAG, useUnmergedTree = true).onFirst().assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.li_copy_procta)).assertDoesNotExist()
        compose.onNodeWithText(context.getString(R.string.li_copy_later)).assertDoesNotExist()
    }
    @Test fun unknownTrialStatusRetainsRetryWithoutALaterButton() {
        var retries = 0
        trial(mutableStateOf(ProfileUiState(trialLoading = false)), onRetry = { retries++ })
        compose.onNodeWithText(context.getString(R.string.li_copy_later)).assertDoesNotExist()
        compose.onNodeWithText(context.getString(R.string.hsk_course_onboarding_retry)).performClick()
        compose.runOnIdle { assertEquals(1, retries) }
    }
    @Test fun ineligibleServerTrialNeverDisplaysFreeTrialOffer() {
        trial(mutableStateOf(ProfileUiState(trialLoading = false, trial = AndroidTrialDto(eligible = false))))
        compose.onNodeWithText(context.getString(R.string.li_copy_procta)).assertDoesNotExist()
        compose.onNodeWithText(context.getString(R.string.li_copy_protitle)).assertDoesNotExist()
        compose.onNodeWithText(context.getString(R.string.li_copy_first)).assertIsDisplayed()
    }
    @Test fun trialSlidesOnlyClaimActivationAfterServerActiveWithExpiry() {
        val state = mutableStateOf(ProfileUiState(trialLoading = false, trial = AndroidTrialDto(eligible = true)))
        var starts = 0
        trial(state) { starts++; state.value = state.value.copy(trialStarting = true) }
        compose.onNodeWithText(context.getString(R.string.li_copy_later)).assertDoesNotExist()
        compose.onNodeWithText(context.getString(R.string.li_copy_letsgo)).performClick()
        compose.onNodeWithText(context.getString(R.string.li_copy_later)).assertDoesNotExist()
        capture("trial-1")
        for (page in 2..3) {
            compose.onNodeWithText(context.getString(R.string.li_copy_cont)).performClick()
            compose.onNodeWithText(context.getString(R.string.li_copy_later)).assertDoesNotExist()
            capture("trial-$page")
        }
        compose.onNodeWithText(context.getString(R.string.li_copy_procta)).performClick()
        compose.onNodeWithText(context.getString(R.string.li_trialoffer_activated)).assertDoesNotExist()
        compose.runOnIdle {
            assertEquals(1, starts)
            state.value = state.value.copy(trialStarting = false, trial = AndroidTrialDto(active = true))
        }
        compose.onNodeWithText(context.getString(R.string.li_trialoffer_activated)).assertDoesNotExist()
        compose.runOnIdle { state.value = state.value.copy(trial = AndroidTrialDto(active = true, endsAt = "2030-01-01T00:00:00Z")) }
        compose.onNodeWithText(context.getString(R.string.li_trialoffer_activated)).assertIsDisplayed()
        capture("trial-confirmed")
    }
    @Test fun systemBackMovesOneSceneAndDoesNotTriggerPrimaryAction() = verifySystemBack()

    @Test fun systemBackFromRestoredTaskMovesOneSceneAndDoesNotTriggerPrimaryAction() =
        verifySystemBack(backgroundFirst = true)

    private fun verifySystemBack(backgroundFirst: Boolean = false) {
        var calls = 0
        var state by mutableStateOf(OnboardingUiState(liEnabled = true, step = LiOnboardingScene.Time.ordinal, selectedGoals = emptyList()))
        compose.setContent {
            PompHskAiTheme {
                LiOnboardingChoices(state, ProfileUiState(), onGoal = {}, onMinutes = {}, onFocus = {}, onStreak = {},
                    onBack = { calls++; state = state.copy(step = LiOnboardingScene.Goal.ordinal) },
                    onNext = { error("Back must never submit") }, onFinish = {}, onTrial = {}, onRetryTrial = {})
            }
        }
        compose.waitForIdle()
        if (backgroundFirst) {
            val instrumentation = InstrumentationRegistry.getInstrumentation()
            val host = compose.activity
            assertTrue(instrumentation.uiAutomation.performGlobalAction(
                android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_HOME,
            ))
            // Focus leaves before the way Home is finished. A task restored in between
            // is still sent to the background afterwards, so wait for the real stop.
            compose.waitUntil(timeoutMillis = 5_000) {
                !host.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)
            }
        }
        compose.bringActivityToForeground()
        // Select this fixture's Activity before injecting the real Back key;
        // a global accessibility action does not bind its target window.
        androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.isRoot())
            .inRoot(androidx.test.espresso.matcher.RootMatchers.withDecorView(org.hamcrest.Matchers.sameInstance(compose.activity.window.decorView)))
            .perform(androidx.test.espresso.action.ViewActions.pressBack())
        compose.waitUntil(5_000) { calls == 1 }
        compose.onNodeWithText(context.getString(R.string.li_copy_askgoal)).assertIsDisplayed()
        compose.runOnIdle { assertEquals(1, calls) }
    }
    @Test fun allApplicableScenesRenderInThreeLanguagesWithActualAssets() {
        var scene by mutableStateOf(LiOnboardingScene.Hello)
        var locale by mutableStateOf("uz")
        var dark by mutableStateOf(false)
        var scale by mutableFloatStateOf(1f)
        compose.setContent {
            val base = LocalContext.current
            val config = remember(locale) { Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(locale)) } }
            val localized = remember(locale) { base.createConfigurationContext(config) }
            CompositionLocalProvider(LocalContext provides localized, LocalConfiguration provides config,
                LocalDensity provides Density(LocalDensity.current.density, scale)) {
                MaterialTheme(colorScheme = pompColorScheme(dark, PompColors.paletteFor(dark)), typography = PompTypography) {
                    LiOnboardingChoices(OnboardingUiState(liEnabled = true, step = scene.ordinal, selectedGoals = listOf("travel"),
                        dailyMinutes = 20, preferredFocus = "listening", streakTargetDays = 30, hsk30Enabled = true),
                        ProfileUiState(trialLoading = false, trial = AndroidTrialDto(eligible = true)),
                        onGoal = {}, onMinutes = {}, onFocus = {}, onStreak = {}, onBack = {}, onNext = {},
                        onFinish = {}, onTrial = {}, onRetryTrial = {}, modifier = Modifier.size(393.dp, 820.dp))
                }
            }
        }
        for (lang in listOf("uz", "ru", "tg")) for (mode in listOf("light", "dark", "large")) for (step in LiOnboardingScene.entries) {
            compose.runOnIdle {
                locale = lang; scene = step; dark = mode == "dark"; scale = if (mode == "large") 2f else 1f
                PompColors.useDarkTheme(dark)
            }
            compose.waitForIdle()
            val noLaterConfig = Configuration(context.resources.configuration).apply { setLocale(Locale.forLanguageTag(lang)) }
            val noLaterLabel = context.createConfigurationContext(noLaterConfig).getString(R.string.li_copy_later)
            compose.onNodeWithText(noLaterLabel).assertDoesNotExist()
            if (step != LiOnboardingScene.ProIntro) {
                val config = Configuration(context.resources.configuration).apply { setLocale(Locale.forLanguageTag(lang)) }
                val backLabel = context.createConfigurationContext(config).getString(R.string.li_copy_back)
                compose.onNodeWithContentDescription(backLabel).assertIsDisplayed()
            }
            capture("$lang-$mode-${step.name}")
        }
        compose.runOnIdle { PompColors.useDarkTheme(false) }
    }
    @Test fun enlargedTrialSlidesKeepChinesePinyinAndTranslationReachable() {
        compose.setContent {
            CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, 2f)) {
                PompHskAiTheme {
                    LiOnboardingChoices(OnboardingUiState(liEnabled = true, step = LiOnboardingScene.ProIntro.ordinal,
                        selectedGoals = listOf("travel"), dailyMinutes = 20, streakTargetDays = 30),
                        ProfileUiState(trialLoading = false, trial = AndroidTrialDto(eligible = true)),
                        onGoal = {}, onMinutes = {}, onFocus = {}, onStreak = {}, onBack = {}, onNext = {},
                        onFinish = {}, onTrial = {}, onRetryTrial = {}, modifier = Modifier.size(320.dp, 700.dp))
                }
            }
        }
        compose.onNodeWithText(context.getString(R.string.li_copy_letsgo)).performClick()
        compose.onNodeWithText(context.getString(R.string.li_copy_hello1tr)).performScrollTo().assertIsDisplayed()
        capture("trial-large-1")
        compose.onNodeWithText(context.getString(R.string.li_copy_cont)).performClick()
        compose.onNodeWithText(context.getString(R.string.li_copy_voiceme)).performScrollTo().assertIsDisplayed()
        capture("trial-large-2")
        compose.onNodeWithText(context.getString(R.string.li_copy_cont)).performClick()
        compose.onNodeWithText(context.getString(R.string.li_copy_optok)).performScrollTo().assertIsDisplayed()
        capture("trial-large-3")
    }
}
