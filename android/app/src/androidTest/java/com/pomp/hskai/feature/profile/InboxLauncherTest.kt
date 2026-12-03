package com.pomp.hskai.feature.profile

import android.content.Intent
import android.view.KeyEvent
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.HskAiApplication
import java.time.LocalDate
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class InboxLauncherTest {
    @get:Rule val compose = createEmptyComposeRule()

    @Test fun ratingAndProfileUseTheSignedInLauncherRoutes() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val app = instrumentation.targetContext.applicationContext as HskAiApplication
        check(BuildConfig.QA_BUILD && android.net.Uri.parse(BuildConfig.API_ORIGIN).host == "10.0.2.2")
        runBlocking {
            app.credentialStore.saveRefreshToken("inbox-test-refresh")
            app.widgetStore.markInstallPromptShown(LocalDate.now().toString())
        }
        val launcher = requireNotNull(app.packageManager.getLaunchIntentForPackage(app.packageName))
        check(launcher.action == Intent.ACTION_MAIN)
        val bell = hasContentDescription("Bildirishnomalar")
        val settings = hasContentDescription("Sozlamalar")
        val notice = hasText("Inbox QA ${BuildConfig.FLAVOR}")
        fun visible(matcher: SemanticsMatcher): SemanticsNodeInteraction {
            compose.waitUntil(30_000) { compose.onAllNodes(matcher).fetchSemanticsNodes().size == 1 }
            return compose.onNode(matcher).assertIsDisplayed()
        }
        ActivityScenario.launch<ComponentActivity>(launcher).use {
            visible(hasText("Reyting") and isSelectable()).performClick()
            visible(hasTestTag("rating-refresh"))
            compose.onNode(bell).assertDoesNotExist()
            visible(hasText("Profil") and isSelectable()).performClick()
            val bellBounds = visible(bell).fetchSemanticsNode().boundsInRoot
            val settingsBounds = visible(settings).fetchSemanticsNode().boundsInRoot
            assertTrue(bellBounds.right <= settingsBounds.left && bellBounds.top < settingsBounds.bottom)
            visible(bell).performClick()
            visible(notice)
            visible(hasText("Bellashuvlar va chaqiruvlar")).performClick()
            visible(hasText("Bellashuvlar"))
            instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
            visible(notice)
            instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
            visible(bell)
            visible(settings)
        }
    }
}
