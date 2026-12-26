package com.pomp.hskai.core.design

import android.view.ViewGroup
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import androidx.core.view.ViewCompat

/**
 * The app draws under the clock and the gesture bar, and keeps doing so after
 * `recreate()`.
 *
 * Android 15 hands a recreated activity its old window and fits the content
 * between the bars again; `enableEdgeToEdge()` is a no-op there. Signing in and
 * changing the language recreate the activity, so a new learner's first lesson
 * ended with paper-coloured strips above and below its colour. The platform's
 * frame around the content now lets the insets through untouched.
 */
fun ComponentActivity.drawEdgeToEdge() {
    enableEdgeToEdge()
    val frame = (window.decorView as? ViewGroup)?.getChildAt(0) ?: return
    frame.setPadding(0, 0, 0, 0)
    ViewCompat.setOnApplyWindowInsetsListener(frame) { _, insets -> insets }
}
