package com.pomp.hskai.core.testing

import android.app.ActivityManager
import android.os.Build
import androidx.activity.ComponentActivity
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
    instrumentation.runOnMainSync { task.moveToFront() }
    fun focused(): Boolean {
        var focused = false
        instrumentation.runOnMainSync {
            focused = host.hasWindowFocus() && host.lifecycle.currentState == Lifecycle.State.RESUMED
        }
        return focused
    }
    val t0 = android.os.SystemClock.uptimeMillis()
    if (runCatching { waitUntil(timeoutMillis = 5_000) { focused() } }.isSuccess) {
        android.util.Log.i("SheetProbe", "focus ok after ${android.os.SystemClock.uptimeMillis() - t0}")
        return
    }
    fun shell(command: String, keep: (String) -> Boolean) = android.os.ParcelFileDescriptor.AutoCloseInputStream(
        instrumentation.uiAutomation.executeShellCommand(command)).bufferedReader().readLines().filter(keep).map { it.trim() }
    fun state(when_: String) {
        android.util.Log.e("SheetProbe", "$when_ state=${host.lifecycle.currentState} host=$host task=${host.taskId}")
        (shell("dumpsys window displays") { l -> listOf("mCurrentFocus", "mFocusedApp", "mFocusedWindow", "imeLayeringTarget", "mTopFocused").any { it in l } } +
            shell("dumpsys window windows") { "Window #" in it }.take(16) +
            shell("dumpsys activity activities") { l -> listOf("ResumedActivity", "topResumed", "* Task{", "* Hist").any { it in l } }.take(14))
            .forEach { android.util.Log.e("SheetProbe", "  $it") }
    }
    state("NO FOCUS after 5 s")
    shell("logcat -d -t 3000") { l -> listOf("ANR", "ActivityTaskManager", "InputDispatcher", "Focus", "WindowManager", "not responding").any { it in l } }
        .takeLast(60).forEach { android.util.Log.e("SheetProbe", "  log ${it.take(260)}") }
    val later = runCatching { waitUntil(timeoutMillis = 25_000) { focused() } }.isSuccess
    state("later=$later after ${android.os.SystemClock.uptimeMillis() - t0}")
    throw AssertionError("no window focus; later=$later")
}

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
