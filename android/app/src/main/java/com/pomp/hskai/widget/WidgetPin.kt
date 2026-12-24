package com.pomp.hskai.widget

import android.app.Activity
import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.datastore.preferences.core.emptyPreferences
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.pomp.hskai.HskAiApplication
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * Asking the launcher to place the widget, and what came of it.
 *
 * The launcher owns the confirmation and tells nothing back, so the outcome is
 * read from what can be seen: a widget on the home screen, a sheet that covered
 * the app and went away, or nothing at all.
 */
@Stable
internal class WidgetPin(
    private val scope: CoroutineScope,
    private val manufacturer: String,
    private val hasWidget: () -> Boolean,
    /** Hands the request to the launcher; false when it cannot take one. */
    private val ask: suspend () -> Boolean,
    private val openPermission: () -> Unit,
) {
    /** A widget was there before the screen opened. */
    val startedInstalled = hasWidget()
    var installed by mutableStateOf(startedInstalled)
        private set
    var requesting by mutableStateOf(false)
        private set
    var unsupported by mutableStateOf(false)
        private set

    /** MIUI/HyperOS dropped the request because of its own permission. */
    var blocked by mutableStateOf(false)
        private set

    /** The request is over and no widget came of it: refused, closed or never answered. */
    var declined by mutableStateOf(false)
        private set

    // Anything that covered the app after a request: the launcher's sheet,
    // a system dialog. Its absence is what a silently dropped pin looks like.
    private var covered by mutableStateOf(false)
    private var waiting by mutableStateOf(false)

    fun request() {
        if (installed || requesting) return
        if (blocked) {
            openPermission()
            return
        }
        requesting = true
        unsupported = false
        declined = false
        covered = false
        scope.launch {
            try {
                val requested = ask()
                unsupported = !requested
                if (requested) {
                    waiting = true
                    scope.launch {
                        delay(WidgetInstallPromptPolicy.PIN_BLOCK_CHECK_MILLIS)
                        blocked = WidgetInstallPromptPolicy.pinLooksBlocked(manufacturer, covered, installed)
                        if (!covered) over()
                    }
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                unsupported = true
            } finally {
                requesting = false
            }
        }
    }

    fun check() {
        installed = hasWidget()
    }

    fun covered() {
        covered = true
    }

    /** Back from the permission screen: offer the pin again. */
    fun returned() {
        check()
        blocked = false
    }

    /** The app is in front again; a widget that was just added may arrive a moment later. */
    suspend fun inFront() {
        if (!waiting || !covered) return
        delay(WidgetInstallPromptPolicy.PIN_ARRIVAL_MILLIS)
        check()
        over()
    }

    private fun over() {
        waiting = false
        declined = !installed && !blocked
    }

    companion object {
        /** The launcher can place a widget for us, and there is none yet. */
        fun fits(context: Context): Boolean =
            AppWidgetManager.getInstance(context).isRequestPinAppWidgetSupported && !WidgetScheduler.hasWidgets(context)
    }
}

/** [sample] is the picture this screen shows; the launcher's window repeats it ([WidgetSample]). */
@Composable
internal fun rememberWidgetPin(sample: WidgetSample): WidgetPin {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val promised by rememberUpdatedState(sample)
    val pin = remember {
        val app = context.applicationContext as HskAiApplication
        WidgetPin(
            scope, Build.MANUFACTURER,
            hasWidget = { WidgetScheduler.hasWidgets(context) },
            ask = {
                app.widgetStore.enqueue(AndroidWidgetEvent("android_widget_pin_requested"))
                GlanceAppWidgetManager(context).requestPinGlanceAppWidget(
                    receiver = HskAiWidgetReceiver::class.java,
                    preview = HskAiSmartWidget(promised),
                    previewState = emptyPreferences(),
                ).also { app.applicationScope.launch { app.widgetCoordinator.flushEvents() } }
            },
            openPermission = { openPinPermission(context) },
        )
    }
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val windowInfo = LocalWindowInfo.current
    var resumed by remember { mutableStateOf(true) }
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_PAUSE) {
                resumed = false
                pin.covered()
            } else if (event == Lifecycle.Event.ON_RESUME) {
                resumed = true
                pin.returned()
            }
        }
        lifecycle.addObserver(observer)
        onDispose { lifecycle.removeObserver(observer) }
    }
    LaunchedEffect(windowInfo) {
        snapshotFlow { windowInfo.isWindowFocused }.collect { focused -> if (!focused) pin.covered() }
    }
    LaunchedEffect(resumed, windowInfo.isWindowFocused) {
        if (resumed && windowInfo.isWindowFocused) pin.inFront()
    }
    LaunchedEffect(Unit) {
        // A placement may already be the StateFlow's first value when this
        // effect subscribes. Provider IDs, not skipping an event, decide truth.
        HskAiWidgetReceiver.placements.collect { pin.check() }
    }
    return pin
}

/** MIUI/HyperOS's own screen for the app's permissions, else the app's info page. */
private fun openPinPermission(context: Context) {
    val miui = Intent("miui.intent.action.APP_PERM_EDITOR")
        .setClassName("com.miui.securitycenter", "com.miui.permcenter.permissions.PermissionsEditorActivity")
        .putExtra("extra_pkgname", context.packageName)
    val details = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        Uri.fromParts("package", context.packageName, null),
    )
    for (intent in listOf(miui, details)) {
        if (context !is Activity) intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (runCatching { context.startActivity(intent) }.isSuccess) return
    }
}
