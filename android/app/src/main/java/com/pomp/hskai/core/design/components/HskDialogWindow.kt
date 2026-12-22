package com.pomp.hskai.core.design.components

import android.os.Build
import android.view.WindowManager
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.window.DialogWindowProvider

/**
 * Lets a full-screen dialog really cover the screen; call it first inside the
 * dialog. Without it the window of a phone with a camera cutout starts below
 * the status bar but keeps the height of the whole screen, so its last button
 * hangs under the lower edge. The content applies the bars' insets itself.
 */
@Composable
internal fun HskFullScreenDialogWindow() {
    val view = LocalView.current
    DisposableEffect(view) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            (view.parent as? DialogWindowProvider)?.window?.let { window ->
                window.attributes = window.attributes.apply {
                    setFitInsetsTypes(0)
                    layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
                }
            }
        }
        onDispose { }
    }
}
