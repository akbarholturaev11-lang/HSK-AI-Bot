package com.pomp.hskai.widget

import android.graphics.Bitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.WidgetLooksDto
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class WidgetLookUnlockScreenTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun launcherAndInstallPreviewDecodeTheSameNineteenDrawingsAsTheCarousel() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        WidgetArt.unlockLooks().forEachIndexed { index, asset ->
            val phase = when (asset.state) {
                WidgetVisualState.COMPLETED -> "completed"
                WidgetVisualState.DAY -> "before_study"
                else -> "study_time_reached"
            }
            val visual = WidgetVisual(asset.state, asset.variant, personalPhase = phase,
                streakTier = 2, streakSecured = phase == "completed", looksUnlocked = index + 1)
            // ALR-28: the earned look is the canonical Panda pose the carousel shows.
            val expected = WidgetPandaArt.render(context, asset.image, WidgetPandaArt.WIDGET_WIDTH)
            val rendered = WidgetPandaArt.bitmap(context, WidgetAccess.ACTIVE, visual)
            check(rendered.sameAs(expected)) { "Wrong launcher bitmap for reward ${index + 1}" }
            check(rendered.byteCount <= 256 * 160 * 4)
            val before = visual.copy(looksUnlocked = index)
            check(WidgetPandaArt.rewardImage(WidgetAccess.ACTIVE, before) == null)
        }
    }

    @Test
    fun showsNewArtAndLockedNextLookThenReportsClose() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val reports = mutableListOf<String>()
        var completed = false
        compose.setContent {
            PompHskAiTheme {
                WidgetLookUnlockScreen(
                    looks = WidgetLooksDto(unlocked = 2, total = 19, newestDay = "2026-12-23",
                        momentKey = "widget-look:2026-12-23"),
                    report = { reports += it },
                    onDone = { completed = true },
                )
            }
        }
        compose.onNodeWithTag("widget-look-new").assertIsDisplayed()
        compose.onNodeWithTag("widget-look-1").assertContentDescriptionEquals(context.getString(R.string.widget_look_open))
        compose.onNodeWithTag("widget-look-2").assertContentDescriptionEquals(context.getString(R.string.widget_look_locked))
        val screenshot = compose.onNodeWithTag("widget-look-unlock").captureToImage().asAndroidBitmap()
        File(context.getExternalFilesDir(null), "t6-widget-look-unlock.png").outputStream().use {
            check(screenshot.compress(Bitmap.CompressFormat.PNG, 100, it))
        }
        // The window once started under the status bar with the full display's height: the button left the screen.
        val button = compose.onNodeWithTag("widget-look-continue").fetchSemanticsNode()
        val display = context.resources.displayMetrics.let { metrics ->
            android.util.DisplayMetrics().also {
                @Suppress("DEPRECATION")
                context.getSystemService(android.hardware.display.DisplayManager::class.java)
                    .getDisplay(android.view.Display.DEFAULT_DISPLAY).getRealMetrics(it)
            }.heightPixels.coerceAtLeast(metrics.heightPixels)
        }
        val bottom = button.positionOnScreen.y + button.size.height
        assertTrue("button ends at $bottom of $display", bottom <= display)
        compose.onNodeWithTag("widget-look-continue").performClick()
        compose.runOnIdle {
            assertEquals(listOf("shown", "close"), reports)
            check(completed)
        }
    }
}
