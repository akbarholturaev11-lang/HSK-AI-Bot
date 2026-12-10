package com.pomp.hskai.core.testing

import androidx.test.espresso.Root
import androidx.test.espresso.matcher.RootMatchers.isDialog
import org.hamcrest.Description
import org.hamcrest.Matcher
import org.hamcrest.Matchers.allOf
import org.hamcrest.TypeSafeMatcher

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
