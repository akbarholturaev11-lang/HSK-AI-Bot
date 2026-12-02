package com.pomp.hskai.core.navigation

import android.view.KeyEvent
import androidx.compose.ui.test.junit4.ComposeTestRule
import androidx.test.platform.app.InstrumentationRegistry

/** Wait for the actual input window, then exercise Android's hardware Back. */
fun ComposeTestRule.pressBackOnFocusedWindow(visibleText: String) {
    val instrumentation = InstrumentationRegistry.getInstrumentation()
    waitForIdle()
    // An Activity's hasWindowFocus can lag dialog attachment on API 35.
    // Espresso's default root picker can also wait for the obscured Activity.
    // The active accessibility root identifies the window receiving the key.
    waitUntil(timeoutMillis = 5_000) {
        instrumentation.uiAutomation.rootInActiveWindow
            ?.findAccessibilityNodeInfosByText(visibleText)?.isNotEmpty() == true
    }
    instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
}
