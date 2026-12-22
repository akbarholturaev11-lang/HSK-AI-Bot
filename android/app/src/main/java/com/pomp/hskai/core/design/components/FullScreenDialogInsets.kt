package com.pomp.hskai.core.design.components

import android.os.Build
import android.view.View
import android.view.WindowManager
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.window.DialogWindowProvider

/**
 * For the first line of a full-screen `Dialog(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)`.
 *
 * Compose 1.7 measures the full display height on Android 15+, while the window itself starts under
 * the status bar, so the last button left the screen. Match the window to that viewport; the content
 * then keeps its own system bar padding.
 */
@Composable
internal fun FullScreenDialogInsets() {
    val view = LocalView.current
    val configuration = LocalConfiguration.current
    // The window is measured once; a turned phone has to ask for it again.
    LaunchedEffect(configuration.orientation) {
        generateSequence(view as View?) { it.parent as? View }.forEach(View::requestLayout)
    }
    DisposableEffect(view) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            (view.parent as? DialogWindowProvider)?.window?.let { window ->
                window.attributes = window.attributes.apply {
                    setFitInsetsTypes(0)
                    layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
                    // The window grows under the status bar at once instead of sliding there.
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) setCanPlayMoveAnimation(false)
                }
            }
        }
        onDispose { }
    }
}
