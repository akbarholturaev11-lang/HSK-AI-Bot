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
import android.os.Bundle
import android.os.SystemClock
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.core.graphics.drawable.toBitmap
import com.pomp.hskai.R
import com.pomp.hskai.core.navigation.AppDestination
import com.pomp.hskai.core.navigation.DeepLinkRouter
import com.pomp.hskai.core.i18n.AppLocale
import com.pomp.hskai.core.time.LearnerNow
import com.pomp.hskai.data.api.SmartStudyMessage
import com.pomp.hskai.widget.WidgetClockReceiver
import com.pomp.hskai.widget.WidgetIntents
import java.time.ZonedDateTime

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
    private const val STREAK_STATE = "com.pomp.hskai.streak_countdown"
    private const val CARD_PREFS = "streak_countdown_card"
    private const val CARD_EVENT = "event"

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

    fun postReminder(context: Context, reminder: Reminder, variant: Int = 0, streak: StreakReminder? = null): Boolean =
        postReminderOutcome(context, reminder, variant, streak = streak) == StudyPostOutcome.POSTED_UNVERIFIED

    /**
     * Invoke notify with an explicit outcome. Success does not prove display.
     * A thrown notify call remains unknown, never a pre-call decline.
     *
     * [streak] is set only while the countdown is open for this learner: the
     * reminder is, or may still become, its card.
     */
    fun postReminderOutcome(context: Context, reminder: Reminder, variant: Int = 0,
                            openHint: SmartStudyOpenHint? = null,
                            message: SmartStudyMessage? = null,
                            streak: StreakReminder? = null): StudyPostOutcome {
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
        val event = java.util.UUID.randomUUID().toString()
        val intent = WidgetIntents.open(context, "notification", destination = destination).apply {
            putExtra(WidgetIntents.EVENT_ID, event)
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

        val builder = { ordinary(context, channelId, title, body, pending) }
        val shown = streak?.let { ShownStreakReminder(it.day, it.days, event, card = false,
            posted = streak.now.millis) }
        val notification = shown?.takeIf { streak.card }?.let { asCard(localized, builder(), it, streak!!.now) }
            ?: builder().setLargeIcon(panda(localized, art)).apply { shown?.let { addExtras(extras(it)) } }.build()

        return try {
            NotificationManagerCompat.from(context)
                .notify(REMINDER_NOTIFICATION_ID, notification)
            StudyPostOutcome.POSTED_UNVERIFIED
        } catch (_: SecurityException) {
            // The permission can be revoked between the check and the post.
            StudyPostOutcome.UNKNOWN
        }
    }

    private fun ordinary(context: Context, channelId: String, title: CharSequence, body: CharSequence,
                         pending: PendingIntent) = NotificationCompat.Builder(context, channelId)
        .setSmallIcon(R.drawable.ic_notification)
        .setContentTitle(title)
        .setContentText(body)
        .setStyle(NotificationCompat.BigTextStyle().bigText(body))
        .setPriority(NotificationCompat.PRIORITY_HIGH)
        .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
        .setCategory(NotificationCompat.CATEGORY_REMINDER)
        .setAutoCancel(true)
        .setContentIntent(pending)

    /** A card that starts now, or null where it cannot be drawn: then the ordinary reminder speaks. */
    private fun asCard(localized: Context, builder: NotificationCompat.Builder, fresh: ShownStreakReminder,
                       now: LearnerNow): Notification? =
        card(localized, builder, StreakCountdown.after(fresh, StreakCountdown.Step.Card(0), now.at, now.elapsed))

    /**
     * The running clock over the same reminder. Its text stays the title and
     * body, for a watch, a car and any reader that does not draw the card.
     */
    private fun card(localized: Context, builder: NotificationCompat.Builder, shown: ShownStreakReminder): Notification? {
        val left = shown.midnight - SystemClock.elapsedRealtime()
        if (left <= 0) return null
        val folded = StreakCardViews.folded(localized, shown.stage, shown.midnight)
        val open = StreakCardViews.open(localized, shown.stage, shown.midnight)
        if (!StreakCardViews.proven(localized, folded, open)) return null
        // Android 12 and newer keep their own frame around the card; older ones give it whole.
        builder.setStyle(if (StreakCardViews.framed) NotificationCompat.DecoratedCustomViewStyle() else null)
            .setCustomContentView(folded)
            .setCustomBigContentView(open)
            .setCustomHeadsUpContentView(folded)
            // The system takes it away at midnight and wakes the widgets with it.
            .setTimeoutAfter(left)
            .setDeleteIntent(PendingIntent.getBroadcast(localized, REMINDER_NOTIFICATION_ID,
                Intent(localized, WidgetClockReceiver::class.java).setAction(WidgetClockReceiver.STREAK_NIGHT_OVER),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE))
            .addExtras(extras(shown))
        return builder.build().apply {
            if (StreakCountdown.resistsClearAll(shown.days, Build.VERSION.SDK_INT, Build.MANUFACTURER))
                flags = flags or Notification.FLAG_NO_CLEAR
        }
    }

    /**
     * Brings the reminder in the shade up to date: the ordinary one becomes the
     * card in the evening, the card changes its light, and it leaves once today's
     * lesson is done. Never makes a sound and never brings back a dismissed one.
     * Returns what stands there now, or null.
     */
    fun followStreakReminder(context: Context, tonight: StreakCountdown.Tonight, now: ZonedDateTime,
                             elapsed: Long): ShownStreakReminder? {
        val current = standing(context) ?: return null
        val shown = read(current) ?: return null
        val step = StreakCountdown.step(shown, tonight, now, elapsed)
        if (step == StreakCountdown.Step.Remove) { cancelReminder(context); return null }
        if (step == StreakCountdown.Step.Keep) return shown
        val localized = AppLocale.wrap(context)
        val next = StreakCountdown.after(shown, step, now, elapsed)
        val builder = ordinary(context, current.channelId,
            current.extras.getCharSequence(Notification.EXTRA_TITLE) ?: return shown,
            current.extras.getCharSequence(Notification.EXTRA_TEXT) ?: return shown,
            // The same tap, with the reminder's own open report inside.
            current.contentIntent ?: return shown)
            .setOnlyAlertOnce(true)
            .setWhen(current.`when`)
        val notification = (if (next.card) card(localized, builder, next)
            else builder.setLargeIcon(panda(localized, Reminder.STREAK_AT_RISK)).addExtras(extras(next)).build()) ?: return shown
        return try {
            NotificationManagerCompat.from(context).notify(REMINDER_NOTIFICATION_ID, notification)
            next
        } catch (_: SecurityException) {
            null
        }
    }

    fun shownStreakReminder(context: Context): ShownStreakReminder? = standing(context)?.let(::read)

    private fun standing(context: Context): Notification? = runCatching {
        context.getSystemService(NotificationManager::class.java)?.activeNotifications
            ?.firstOrNull { it.id == REMINDER_NOTIFICATION_ID && it.tag == null }?.notification
    }.getOrNull()

    /** The reminder carries its own state, so it is gone together with it. No account, lesson or proof inside. */
    private fun extras(shown: ShownStreakReminder) = Bundle().apply {
        putBundle(STREAK_STATE, Bundle().apply {
            putString("day", shown.day); putInt("days", shown.days); putString("event", shown.event)
            putBoolean("card", shown.card); putInt("stage", shown.stage)
            putLong("since", shown.since); putLong("midnight", shown.midnight)
            putLong("posted", shown.posted)
        })
    }

    private fun read(notification: Notification): ShownStreakReminder? = notification.extras?.getBundle(STREAK_STATE)?.let {
        ShownStreakReminder(it.getString("day") ?: return null, it.getInt("days"), it.getString("event") ?: return null,
            it.getBoolean("card"), it.getInt("stage"), it.getLong("since"), it.getLong("midnight"),
            it.getLong("posted"))
    }

    /** Remembers the reminder that was last drawn as the card; true the first time, so it is counted once. */
    fun rememberCard(context: Context, event: String): Boolean {
        val prefs = context.getSharedPreferences(CARD_PREFS, Context.MODE_PRIVATE)
        if (prefs.getString(CARD_EVENT, null) == event) return false
        prefs.edit().putString(CARD_EVENT, event).apply()
        return true
    }

    /** Whether the tapped reminder was the countdown card; the tap itself is the same for both. */
    fun wasCard(context: Context, event: String): Boolean =
        context.getSharedPreferences(CARD_PREFS, Context.MODE_PRIVATE).getString(CARD_EVENT, null) == event

    /** Clears a pending reminder, used when reminders are switched off. */
    fun cancelReminder(context: Context) {
        NotificationManagerCompat.from(context).cancel(REMINDER_NOTIFICATION_ID)
    }
}
