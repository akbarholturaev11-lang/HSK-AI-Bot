package com.pomp.hskai.core.testing

import android.app.ActivityManager
import android.os.Build
import android.os.ParcelFileDescriptor
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.ComposeTimeoutException
import androidx.compose.ui.test.junit4.AndroidComposeTestRule
import androidx.lifecycle.Lifecycle
import androidx.test.espresso.Root
import androidx.test.espresso.matcher.RootMatchers.isDialog
import androidx.test.platform.app.InstrumentationRegistry
import org.hamcrest.Description
import org.hamcrest.Matcher
import org.hamcrest.Matchers.allOf
import org.hamcrest.TypeSafeMatcher
import org.junit.rules.TestRule

/** A resumed fixture is not necessarily the foreground input window. */
fun <R : TestRule, A : ComponentActivity> AndroidComposeTestRule<R, A>.bringActivityToForeground() {
    val host = activity
    val instrumentation = InstrumentationRegistry.getInstrumentation()
    val task = checkNotNull(host.getSystemService(ActivityManager::class.java).appTasks
        .singleOrNull { it.id() == host.taskId }) {
        "The fixture Activity must still own its task"
    }
    closeNotRespondingDialogOfAnotherApp()
    instrumentation.runOnMainSync { task.moveToFront() }
    try {
        waitUntil(timeoutMillis = 5_000) {
            var focused = false
            instrumentation.runOnMainSync {
                focused = host.hasWindowFocus() && host.lifecycle.currentState == Lifecycle.State.RESUMED
            }
            focused
        }
    } catch (timeout: ComposeTimeoutException) {
        throw IllegalStateException("The fixture Activity has no window focus: ${focusedWindow()}", timeout)
    }
}

/**
 * "Pixel Launcher isn't responding": an emulator that boots slowly can show it above every app, and
 * it keeps the input focus until somebody answers. Stopping its owner closes it. A dialog about the
 * app under test is a real finding: it stays, and the test fails.
 */
private fun closeNotRespondingDialogOfAnotherApp() {
    val owner = Regex("Application Not Responding: ([\\w.]+)").find(focusedWindow())?.groupValues?.get(1)
    if (owner == null || owner == InstrumentationRegistry.getInstrumentation().targetContext.packageName) return
    shell("am force-stop $owner")
}

private fun focusedWindow(): String =
    shell("dumpsys window displays").lines().filter { "mCurrentFocus=" in it }.joinToString { it.trim() }

private fun shell(command: String): String = ParcelFileDescriptor.AutoCloseInputStream(
    InstrumentationRegistry.getInstrumentation().uiAutomation.executeShellCommand(command),
).bufferedReader().use { it.readText() }

/** `taskId` came with Android 10; before it the same number is in `id`. */
@Suppress("DEPRECATION")
private fun ActivityManager.AppTask.id(): Int =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) taskInfo.taskId else taskInfo.id

/** A nested modal can leave its parent dialog visible but unable to take focus. */
fun focusedDialogRoot(): Matcher<Root> = allOf(
    isDialog(),
    object : TypeSafeMatcher<Root>() {
        override fun describeTo(description: Description) {
            description.appendText("a dialog that currently owns window focus")
        }

        override fun matchesSafely(root: Root): Boolean = root.decorView.hasWindowFocus()
    },
)
