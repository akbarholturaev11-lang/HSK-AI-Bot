package com.pomp.hskai.core.notify

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

/** Whether a study reminder would be shown on this phone, in the server's own words. */
enum class ReminderPermission(val wire: String) {
    GRANTED("granted"),

    /** The system window still opens. */
    ASKABLE("askable"),

    /** Refused once, or switched off in the phone's settings: only they can allow it. */
    BLOCKED("blocked"),
    ;

    companion object {
        /**
         * [canPost] already covers the app's switch and the reminder channel.
         * Before Android 13 there is no window to open, and a permission that is
         * held while the channel is muted has none either.
         */
        fun of(canPost: Boolean, sdk: Int, held: Boolean, askedBefore: Boolean): ReminderPermission = when {
            canPost -> GRANTED
            sdk >= Build.VERSION_CODES.TIRAMISU && !held && !askedBefore -> ASKABLE
            else -> BLOCKED
        }
    }
}

/** Read from the system every time; an earlier answer is never trusted. */
internal fun StudyNotifications.permission(context: Context, askedBefore: Boolean): ReminderPermission =
    ReminderPermission.of(
        canPost = canPost(context),
        sdk = Build.VERSION.SDK_INT,
        held = Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU || ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS,
        ) == PackageManager.PERMISSION_GRANTED,
        askedBefore = askedBefore,
    )

/** Opens the switch that is really off: the app's, or only the reminder channel's. False when nothing opened. */
internal fun StudyNotifications.openSettings(context: Context): Boolean {
    val own = context.packageName
    val app = Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, own)
    val channel = Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
        .putExtra(Settings.EXTRA_APP_PACKAGE, own)
        .putExtra(Settings.EXTRA_CHANNEL_ID, ensureChannel(context))
    val details = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$own"))
    val onlyChannel = NotificationManagerCompat.from(context).areNotificationsEnabled()
    return listOfNotNull(channel.takeIf { onlyChannel }, app, details).any { intent ->
        try {
            context.startActivity(intent)
            true
        } catch (_: ActivityNotFoundException) {
            false
        }
    }
}
