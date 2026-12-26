package com.pomp.hskai.core.design

import android.view.View
import androidx.activity.ComponentActivity
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

/** Signing in recreates the activity; its content must still reach both edges of the screen. */
@RunWith(AndroidJUnit4::class)
class EdgeToEdgeRecreateTest {
    @Test fun theContentKeepsTheWholeWindowAfterARecreate() {
        ActivityScenario.launch(ComponentActivity::class.java).use { scenario ->
            assertWholeWindow(scenario, "opened")
            scenario.recreate()
            assertWholeWindow(scenario, "recreated")
        }
    }

    private fun assertWholeWindow(scenario: ActivityScenario<ComponentActivity>, step: String) {
        scenario.onActivity { activity ->
            activity.drawEdgeToEdge()
            activity.setContentView(View(activity))
        }
        InstrumentationRegistry.getInstrumentation().waitForIdleSync()
        scenario.onActivity { activity ->
            val content = activity.findViewById<View>(android.R.id.content)
            val place = IntArray(2).also(content::getLocationInWindow)
            assertEquals("$step: top", 0, place[1])
            assertEquals("$step: height", activity.window.decorView.height, content.height)
        }
    }
}
