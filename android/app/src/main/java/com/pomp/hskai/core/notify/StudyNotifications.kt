package com.pomp.hskai.core.notify

import android.Manifest
import android.app.NotificationChannel
import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.core.graphics.drawable.toBitmap
import com.pomp.hskai.R
import com.pomp.hskai.core.navigation.AppDestination
import com.pomp.hskai.core.navigation.DeepLinkRouter
import com.pomp.hskai.core.i18n.AppLocale
import com.pomp.hskai.data.api.SmartStudyMessage
import com.pomp.hskai.widget.WidgetIntents

/**
 * Study reminders shown on the device itself.
 *
 * Legacy accounts use the local opt-in path; migrated accounts additionally
 * require a fresh server grant. Installing a widget never changes consent.
 */
object StudyNotifications {

    // Existing installs already have a DEFAULT channel whose importance cannot
    // be raised. A new ID lets future reminders appear on screen.
    const val CHANNEL_ID = "study_reminders_alerts"
    private const val LEGACY_CHANNEL_ID = "study_reminders"
    private const val REMINDER_NOTIFICATION_ID = 4201

    /**
     * The channel must exist before the first post. Creating it again is a
     * no-op, so this is safe to call on every delivery.
     */
    fun ensureChannel(context: Context): String {
        val manager = context.getSystemService(NotificationManager::class.java) ?: return CHANNEL_ID
        // Preserve a user's explicit quieter or muted setting on the old channel.
        val old = manager.getNotificationChannel(LEGACY_CHANNEL_ID)
        if (old != null && old.importance != NotificationManager.IMPORTANCE_DEFAULT) return LEGACY_CHANNEL_ID
        val channel = NotificationChannel(
            CHANNEL_ID,
            context.getString(R.string.notify_channel_name),
            NotificationManager.IMPORTANCE_HIGH,
        ).apply {
            description = context.getString(R.string.notify_channel_body)
            setShowBadge(true)
            lockscreenVisibility = Notification.VISIBILITY_PUBLIC
        }
        manager.createNotificationChannel(channel)
        return CHANNEL_ID
    }

    /**
     * Whether a notification would actually be shown.
     *
     * `POST_NOTIFICATIONS` only exists from Android 13; asking about it on an
     * older release reports "denied" for a permission the platform does not
     * have, which would silence reminders on every device below 13. There the
     * honest question is whether the user has switched the app's notifications
     * off in system settings.
     */
    fun canPost(context: Context): Boolean =
        NotificationManagerCompat.from(context).areNotificationsEnabled() &&
        context.getSystemService(NotificationManager::class.java)
            ?.getNotificationChannel(ensureChannel(context))?.importance != NotificationManager.IMPORTANCE_NONE &&
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS,
            ) == PackageManager.PERMISSION_GRANTED
        } else {
            NotificationManagerCompat.from(context).areNotificationsEnabled()
        }

    /** The bodies each reminder rotates through, in [ReminderDecision.variant] order. */
    private fun bodies(reminder: Reminder): List<Int> = when (reminder) {
        Reminder.STREAK_AT_RISK -> listOf(
            R.string.notify_streak_body,
            R.string.notify_streak_body_2,
            R.string.notify_streak_body_3,
        )

        Reminder.DAILY_GOAL -> listOf(
            R.string.notify_goal_body,
            R.string.notify_goal_body_2,
            R.string.notify_goal_body_3,
        )

        Reminder.NONE -> emptyList()
    }

    /**
     * The panda face that goes with the reminder, as the notification's large
     * icon. It is the same artwork the home-screen widget uses, so the
     * reminder and the widget read as one character rather than two.
     */
    private fun panda(context: Context, reminder: Reminder): Bitmap? {
        val art = when (reminder) {
            // ALR-28: the one canonical Panda (generated from the web character pack).
            Reminder.STREAK_AT_RISK -> R.drawable.panda_pose_worried
            Reminder.DAILY_GOAL -> R.drawable.panda_pose_cheer
            Reminder.NONE -> return null
        }
        // A missing or unrenderable asset must not cost the learner the
        // reminder itself, so the icon is optional all the way down.
        return runCatching { ContextCompat.getDrawable(context, art)?.toBitmap() }.getOrNull()
    }

    /**
     * Invoke notify with an explicit outcome. Success does not prove display.
     * A thrown notify call remains unknown, never a pre-call decline.
     */
    fun postReminder(context: Context, reminder: Reminder, variant: Int = 0): Boolean =
        postReminderOutcome(context, reminder, variant) == StudyPostOutcome.POSTED_UNVERIFIED

    fun postReminderOutcome(context: Context, reminder: Reminder, variant: Int = 0,
                            openHint: SmartStudyOpenHint? = null,
                            message: SmartStudyMessage? = null): StudyPostOutcome {
        if (reminder == Reminder.NONE) return StudyPostOutcome.DECLINED_BEFORE_POST
        // Repeated inline rather than delegated: this is the guard that keeps
        // the notify() call below legal, and it has to be visible right here.
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS,
            ) != PackageManager.PERMISSION_GRANTED
        ) {
            return StudyPostOutcome.DECLINED_BEFORE_POST
        }
        if (!NotificationManagerCompat.from(context).areNotificationsEnabled()) return StudyPostOutcome.DECLINED_BEFORE_POST

        val localized = AppLocale.wrap(context)
        val channelId = ensureChannel(localized)
        if (context.getSystemService(NotificationManager::class.java)
                ?.getNotificationChannel(channelId)?.importance == NotificationManager.IMPORTANCE_NONE
        ) return StudyPostOutcome.DECLINED_BEFORE_POST

        val titleRes = when (reminder) {
            Reminder.STREAK_AT_RISK -> R.string.notify_streak_title
            Reminder.DAILY_GOAL -> R.string.notify_goal_title
            Reminder.NONE -> return StudyPostOutcome.DECLINED_BEFORE_POST
        }
        val choices = bodies(reminder)
        if (choices.isEmpty()) return StudyPostOutcome.DECLINED_BEFORE_POST
        val bodyRes = choices[variant.mod(choices.size)]
        // The server's situation-aware copy (D33) when present; otherwise the
        // app's own rotating text, exactly as before.
        val server = message?.takeIf { it.usable() }
        val title = server?.title ?: localized.getString(titleRes)
        val body = server?.body ?: localized.getString(bodyRes)
        val art = if (server?.worried() == true) Reminder.STREAK_AT_RISK else reminder

        // Tapping opens the lesson the server says is next, or Practice when
        // the server's copy says due words await review (D36). Resolving the
        // link is not authorisation: the app still checks entitlement before
        // the screen renders.
        val destination = if (server?.opensPractice() == true) AppDestination.Practice() else null
        val intent = WidgetIntents.open(context, "notification", destination = destination).apply {
            putExtra(WidgetIntents.EVENT_ID, java.util.UUID.randomUUID().toString())
            // Explicit nulls also clear prior optional metadata when a legacy
            // notification replaces this PendingIntent. Never put proof in URI.
            putExtra(WidgetIntents.SMART_JOB, openHint?.jobId)
            putExtra(WidgetIntents.SMART_PROOF, openHint?.proof)
            putExtra(WidgetIntents.SMART_EPOCH, openHint?.localEpoch)
        }
        val pending = PendingIntent.getActivity(
            context,
            REMINDER_NOTIFICATION_ID,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )

        val notification = NotificationCompat.Builder(context, channelId)
            .setSmallIcon(R.drawable.ic_notification)
            .setLargeIcon(panda(localized, art))
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setCategory(NotificationCompat.CATEGORY_REMINDER)
            .setAutoCancel(true)
            .setContentIntent(pending)
            .build()

        return try {
            NotificationManagerCompat.from(context)
                .notify(REMINDER_NOTIFICATION_ID, notification)
            StudyPostOutcome.POSTED_UNVERIFIED
        } catch (_: SecurityException) {
            // The permission can be revoked between the check and the post.
            StudyPostOutcome.UNKNOWN
        }
    }

    /** Clears a pending reminder, used when reminders are switched off. */
    fun cancelReminder(context: Context) {
        NotificationManagerCompat.from(context).cancel(REMINDER_NOTIFICATION_ID)
    }
}
