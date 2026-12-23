package com.pomp.hskai.core.testing

import android.app.ActivityManager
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
        .singleOrNull { it.taskInfo.taskId == host.taskId }) {
        "The fixture Activity must still own its task"
    }
    instrumentation.runOnMainSync { task.moveToFront() }
    waitUntil(timeoutMillis = 5_000) {
        var focused = false
        instrumentation.runOnMainSync {
            focused = host.hasWindowFocus() && host.lifecycle.currentState == Lifecycle.State.RESUMED
        }
        focused
    }
}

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
