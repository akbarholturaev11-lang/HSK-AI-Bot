package com.pomp.hskai.widget

import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import android.widget.FrameLayout
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.glance.appwidget.ExperimentalGlanceRemoteViewsApi
import androidx.glance.appwidget.GlanceRemoteViews
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.WidgetLooksDto
import com.pomp.hskai.feature.optin.NewSceneScreen
import com.pomp.hskai.feature.optin.WidgetScenesPage
import java.io.File
import java.time.ZonedDateTime
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** ALR-22: the collection in the real widget and on its two screens. */
@OptIn(ExperimentalGlanceRemoteViewsApi::class)
@RunWith(AndroidJUnit4::class)
class WidgetSceneScreenTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun theLauncherDrawsEveryScene() = runBlocking {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        val now = ZonedDateTime.now()
        val density = context.resources.displayMetrics.density
        val session = WidgetSession(linked = true, snapshot = WidgetSnapshot(now.toInstant().toEpochMilli(),
            now.toLocalDate().toString(), now.zone.id, "hsk1", 6, 500, 12, true, false))
        val pictures = mutableSetOf<Int>()
        for (scene in WidgetScenes.ART.keys) for ((width, height) in listOf(160 to 170, 150 to 60)) {
            val visual = WidgetVisual(WidgetVisualState.COMPLETED, 0, personalPhase = "completed", streakTier = 2,
                streakSecured = true, scene = scene)
            val views = GlanceRemoteViews().compose(context, DpSize(width.dp, height.dp)) {
                WidgetContent(context, session, WidgetAccess.ACTIVE, false, visual)
            }.remoteViews
            instrumentation.runOnMainSync {
                val view = views.apply(context, FrameLayout(context))
                val w = (width * density).toInt()
                val h = (height * density).toInt()
                view.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                    View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY))
                view.layout(0, 0, w, h)
                val bitmap = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
                view.draw(Canvas(bitmap))
                if (height > 100) pictures += IntArray(w * h).also { bitmap.getPixels(it, 0, w, 0, 0, w, h) }.contentHashCode()
                bitmap.recycle()
            }
        }
        assertEquals("every scene is its own picture", 20, pictures.size)
    }

    @Test
    fun theNewSceneOffersTheWidgetAndKeepsItsButtonOnTheScreen() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val taps = mutableListOf<String>()
        compose.setContent {
            PompHskAiTheme {
                NewSceneScreen(scene = 7, days = 4, open = listOf(4, 5, 6, 7), offering = true,
                    hint = R.string.widget_scene_add_to_see, blocked = false, busy = false,
                    onAdd = { taps += "add" }, onDone = { taps += "later" })
            }
        }
        compose.onNodeWithTag("widget-scene-reel").assertIsDisplayed()
        val screenshot = compose.onNodeWithTag("widget-scene-new").captureToImage().asAndroidBitmap()
        File(context.getExternalFilesDir(null), "widget-scene-new.png").outputStream().use {
            check(screenshot.compress(Bitmap.CompressFormat.PNG, 100, it))
        }
        compose.onNodeWithTag("widget-scene-add").assertIsDisplayed().performClick()
        compose.onNodeWithTag("widget-scene-later").assertIsDisplayed().performClick()
        compose.runOnIdle { assertEquals(listOf("add", "later"), taps) }
    }

    @Test
    fun anOpenSceneOpensLargeAndALockedOneDoesNot() {
        compose.setContent {
            PompHskAiTheme {
                WidgetScenesPage(WidgetLooksDto(total = 20, open = mapOf("1" to "2026-12-21", "4" to null)),
                    canAdd = false, onAdd = {})
            }
        }
        compose.onNodeWithTag("widget-scene-2").performClick()
        compose.onNodeWithTag("widget-scene-detail").assertDoesNotExist()
        compose.onNodeWithTag("widget-scene-1").performClick()
        compose.onNodeWithTag("widget-scene-detail").assertIsDisplayed()
        compose.onNodeWithTag("widget-scene-close").performClick()
        compose.onNodeWithTag("widget-scene-detail").assertDoesNotExist()
        assertTrue(WidgetScenes.known(WidgetLooksDto(total = 20)))
    }
}
