package com.pomp.hskai.core.navigation

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.junit4.ComposeTestRule
import androidx.test.platform.app.InstrumentationRegistry

/** Exercise native Back in the OS-focused window after Compose has drawn it. */
fun ComposeTestRule.pressBackOnFocusedWindow(visibleText: String) {
    val instrumentation = InstrumentationRegistry.getInstrumentation()
    onNodeWithText(visibleText).assertIsDisplayed()
    waitForIdle()
    // Compose's test semantics need not appear in UIAutomation's accessibility
    // tree. Let InputManager dispatch to the focused modal rather than selecting
    // an Espresso Activity root or guessing focus from an accessibility query.
    instrumentation.uiAutomation.executeShellCommand("input keyevent KEYCODE_BACK").use {
        java.io.FileInputStream(it.fileDescriptor).readBytes()
    }
    waitForIdle()
}
