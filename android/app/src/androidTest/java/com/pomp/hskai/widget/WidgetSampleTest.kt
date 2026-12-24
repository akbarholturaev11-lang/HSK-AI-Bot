package com.pomp.hskai.widget

import android.view.View
import android.widget.FrameLayout
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.glance.appwidget.compose
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertNotNull
import org.junit.Assume.assumeFalse
import org.junit.Test
import org.junit.runner.RunWith

/** What the launcher's «add» window shows of the picture a screen has just promised. */
@RunWith(AndroidJUnit4::class)
class WidgetSampleTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context = instrumentation.targetContext

    /**
     * Glance draws that window at the smallest size the widget may be resized to (130 x 48 dp), a strip.
     * Drawn as a strip, the promised scene was a thumbnail beside an empty card.
     */
    @Test fun thePromisedSceneFillsTheAddWindow() = runBlocking {
        val app = context.applicationContext as HskAiApplication
        assumeFalse("a learner's own card goes before the sample", app.widgetStore.read().linked)
        val views = HskAiSmartWidget(WidgetSample(scene = 4, days = 1)).compose(context, size = DpSize(130.dp, 48.dp))
        var drawn: View? = null
        instrumentation.runOnMainSync { drawn = views.apply(context, FrameLayout(context)) }
        // The counter over a scene exists only where the scene fills the widget.
        assertNotNull(drawn!!.findViewById<View>(R.id.widget_scene_days))
    }
}
