package com.pomp.hskai.widget

import android.app.AlarmManager
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.workDataOf
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.core.notify.StudyReminderScheduler
import com.pomp.hskai.core.time.LearnerNow
import com.pomp.hskai.core.time.PhoneLook
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class WidgetRefreshWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val app = applicationContext as HskAiApplication
        inputData.getString("preferences_epoch")?.let { epoch ->
            val local = app.widgetStore.read()
            if (!local.linked || local.epoch != epoch) return Result.success()
            app.smartPreferenceBridge.sync(epoch)
            val current = app.widgetStore.read()
            if (current.epoch == epoch && current.reminderEnabled && com.pomp.hskai.core.notify.StudyNotifications.canPost(app))
                StudyReminderScheduler.schedule(app)
            return if (current.epoch == epoch && current.pendingStudyPreference != null) Result.retry()
                else Result.success()
        }
        WidgetInstallations.event(inputData)?.let { event ->
            app.widgetStore.enqueue(event)
            // The last widget may be gone, and with it the refresh that would send this.
            if (event.event_name == WidgetInstallations.REMOVED_EVENT) app.widgetCoordinator.flushEvents()
        }
        if (inputData.getBoolean(WidgetScheduler.RENDER_ONLY, false)) {
            // A home presence boundary: the cache is redrawn against the clock, no network.
            val exact = inputData.getLong(WidgetScheduler.EXACT_AT, 0)
            if (exact > 0) {
                val now = app.widgetStore.now(PhoneLook.of(app)).millis
                val left = exact - now
                // Too early: only the next step, no redraw, so the look on the screen stays as it is.
                if (left > WidgetScheduler.HOLD_MILLIS) { WidgetScheduler.approach(app, exact, now); return Result.success() }
                delay(left)
            }
            app.widgetCoordinator.render()
            return Result.success()
        }
        if (WidgetScheduler.followsLearner(app) && app.widgetStore.read().linked) app.widgetCoordinator.refresh()
        else WidgetScheduler.cancel(app)
        // A failed refresh still re-renders, so stale or a new local day is never shown as current.
        return Result.success()
    }
}

object WidgetScheduler {
    const val WORK_NAME = "smart_widget_refresh"
    private const val PREFS = "smart_widget_schedule"
    private const val VERSION = "version"
    /** Reuses the refresh worker, even when no widget/study timer is installed. */
    fun syncPreferences(context: Context, epoch: String) {
        WorkManager.getInstance(context).enqueueUniqueWork("smart_preferences_sync", ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<WidgetRefreshWorker>()
                .setInputData(workDataOf("preferences_epoch" to epoch))
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .build())
    }
    const val RENDER_ONLY = "render_only"
    const val BOUNDARY_WORK = "home_presence_boundary"

    /** A widget of this app on the home screen: the square widget or a 2x1/4x2 card. */
    fun hasWidgets(context: Context): Boolean = AppWidgetManager.getInstance(context)
        .getAppWidgetIds(ComponentName(context, HskAiWidgetReceiver::class.java)).isNotEmpty() ||
        HomePresenceRenderer.hasWidgets(context)

    /**
     * Anything on the home screen that follows the learner: a widget, or a
     * launcher icon the server allows to follow. It keeps the refresh jobs
     * alive; the install offer asks [hasWidgets], so an icon never hides it.
     */
    fun followsLearner(context: Context): Boolean = hasWidgets(context) ||
        LauncherIcons.current(context) != LauncherIcons.DEFAULT ||
        context.getSharedPreferences(DYNAMIC_ICON_PREFS, Context.MODE_PRIVATE).getBoolean(DYNAMIC_ICON, false)

    private const val DYNAMIC_ICON_PREFS = "home_presence_icon"
    private const val DYNAMIC_ICON = "allowed"

    /** Remembers the server switch, so the hourly refresh keeps running for an icon without widgets. */
    fun rememberDynamicIcon(context: Context, allowed: Boolean) {
        val prefs = context.getSharedPreferences(DYNAMIC_ICON_PREFS, Context.MODE_PRIVATE)
        if (prefs.getBoolean(DYNAMIC_ICON, false) != allowed) prefs.edit().putBoolean(DYNAMIC_ICON, allowed).apply()
    }

    /**
     * One redraw at the next minute the home presence can change (the personal
     * study minute, an urgency step, an evening hour or local midnight), through
     * the same worker. It is a single replaced job, never a polling loop; the
     * hourly refresh stays the safety net when Android delays it.
     */
    fun scheduleBoundary(context: Context, minute: Int?, now: LearnerNow, clock: NightClock = NightClock.NONE) {
        if (!followsLearner(context)) return
        val at = dayMinute(now, minute)
        when {
            // The running clock starts on its minute and is gone just before midnight.
            clock == NightClock.RUNS -> approach(context, at - MIDNIGHT_LEAD_MILLIS, now.millis)
            clock == NightClock.ASLEEP -> boundary(context, WAKE_LOOK_MILLIS)
            minute == HomePresence.LAST_HOUR_MINUTE -> approach(context, at + EXACT_SLACK_MILLIS, now.millis)
            // The other looks may come a little late.
            else -> boundary(context, (at - now.millis).coerceAtLeast(0) + BOUNDARY_SLACK_MILLIS)
        }
        wakeAtNight(context, now, minute != null, clock == NightClock.RUNS)
    }

    /** The last hour's clock on the home screen: none, running, or put away because the phone sleeps. */
    enum class NightClock { NONE, RUNS, ASLEEP }

    /** Android holds this job back while the phone sleeps, so it brings the clock back when a person wakes it. */
    private const val WAKE_LOOK_MILLIS = 60_000L

    /** The learner's [minute] of today, or midnight. */
    private fun dayMinute(now: LearnerNow, minute: Int?): Long {
        val today = now.at.toLocalDate()
        val at = if (minute != null) today.atTime(minute / 60, minute % 60).atZone(now.at.zone)
            else today.plusDays(1).atStartOfDay(now.at.zone)
        return at.toInstant().toEpochMilli()
    }

    /**
     * A phone asleep on a table delays jobs for hours, and a clock that nobody
     * stops at midnight would count below zero. So the last hour and midnight
     * also have an alarm that works in that sleep. It is an inexact one and asks
     * for no permission.
     */
    private fun wakeAtNight(context: Context, now: LearnerNow, evening: Boolean, running: Boolean) {
        val at = nightAlarm(now, evening, running)
        val clockEnd = if (running) dayMinute(now, null) - MIDNIGHT_LEAD_MILLIS else 0
        runCatching {
            context.getSystemService(AlarmManager::class.java)
                ?.setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, at, night(context, clockEnd))
        }
    }

    private fun night(context: Context, clockEnd: Long = 0): PendingIntent = PendingIntent.getBroadcast(context, NIGHT_REQUEST,
        Intent(context, WidgetClockReceiver::class.java).setAction(WidgetClockReceiver.NIGHT_BOUNDARY)
            .putExtra(EXACT_AT, clockEnd),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)

    /**
     * The night alarm has rung; true when the widgets are due. A clock that runs on, up to [clockEnd], only gets
     * its next alarm: nothing on the screen changes. The last few seconds are waited for here.
     */
    internal suspend fun nightDue(app: HskAiApplication, clockEnd: Long): Boolean {
        if (clockEnd <= 0 || asleep(app)) return true
        val now = app.widgetStore.now(PhoneLook.of(app))
        val left = clockEnd - now.millis
        if (left > RING_HOLD_MILLIS) { wakeAtNight(app, now, evening = false, running = true); return false }
        delay(left)
        return true
    }

    /** So a phone asleep loses its clock well before midnight, and an old Android need not wake it again at once. */
    internal const val RING_SPARE_MILLIS = 10 * 60_000L

    /** Android takes no alarm nearer than five seconds, and lets a rung one work for ten. */
    internal const val RING_HOLD_MILLIS = 8_000L

    /**
     * When it rings, in time since boot. [evening]: something can still change today, so 23:00 comes first.
     *
     * Android may bring such an alarm late by three quarters of its wait (an hour at most), and since Android 12
     * it wakes a sleeping phone at that very last moment. That is harmless for a look, but not for a [running]
     * clock: then the alarm is set so early that even its latest moment leaves [RING_SPARE_MILLIS] before
     * midnight, or a quarter of what is left, and each ring sets the next, shorter one.
     */
    internal fun nightAlarm(now: LearnerNow, evening: Boolean, running: Boolean = false): Long {
        val midnight = dayMinute(now, null)
        if (running) {
            val left = midnight - MIDNIGHT_LEAD_MILLIS - now.millis
            return now.elapsed + neverLate(left - minOf(left / 4, RING_SPARE_MILLIS))
        }
        val last = dayMinute(now, HomePresence.LAST_HOUR_MINUTE)
        return now.elapsed + (if (evening && now.millis < last) last else midnight) - now.millis + EXACT_SLACK_MILLIS
    }

    /** The longest wait that ends within [left] even when Android adds three quarters to it. */
    private fun neverLate(left: Long): Long = left.coerceAtLeast(0) * 4 / 7

    private const val NIGHT_REQUEST = 7400

    private fun boundary(context: Context, delay: Long, exactAt: Long = 0) {
        WorkManager.getInstance(context).enqueueUniqueWork(BOUNDARY_WORK, ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<WidgetRefreshWorker>()
                .setInitialDelay(delay, TimeUnit.MILLISECONDS)
                .setInputData(workDataOf(RENDER_ONLY to true, EXACT_AT to exactAt))
                .build())
    }

    /** One step nearer to a redraw that must come on its second; both are the learner's own time. */
    fun approach(context: Context, at: Long, now: Long) = boundary(context, approachMillis(at - now), at)

    const val EXACT_AT = "exact_at"

    /** The last step waits this long at most inside the worker, for the exact second. */
    const val HOLD_MILLIS = 3 * 60_000L
    internal const val EXACT_SLACK_MILLIS = 200L

    /**
     * How long until the next step towards an exact boundary; 0 means "start now
     * and wait for it". Android may run a delayed job late by three quarters of
     * its delay, so each step leaves room for that and none can overshoot. This
     * needs no exact alarm permission.
     */
    internal fun approachMillis(left: Long): Long =
        if (left <= HOLD_MILLIS) 0L else minOf(left - HOLD_MILLIS / 2, neverLate(left))

    /** The redraw lands just after the boundary, never on the minute before it. */
    const val BOUNDARY_SLACK_MILLIS = 30_000L

    const val RECOVER_WORK = "home_presence_recover"

    /**
     * The cards are drawn from memory, because the last answer is old or of
     * another day: ask for one refresh as soon as there is a network, instead of
     * waiting for the next hourly job. One kept job, so a failing server is
     * asked at most once more per hourly run.
     */
    fun recoverWhenOnline(context: Context, now: java.time.ZonedDateTime) {
        if (!followsLearner(context)) return
        WorkManager.getInstance(context).enqueueUniqueWork(RECOVER_WORK, ExistingWorkPolicy.KEEP,
            OneTimeWorkRequestBuilder<WidgetRefreshWorker>()
                .setInitialDelay(recoverDelayMillis(now.hour, kotlin.random.Random.nextDouble()), TimeUnit.MILLISECONDS)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .build())
    }

    /** Every phone of a time zone turns stale at the same midnight, so that hour is spread out. */
    fun recoverDelayMillis(hour: Int, spread: Double): Long =
        if (hour == 0) (spread.coerceIn(0.0, 1.0) * RECOVER_SPREAD_MILLIS).toLong() else 0L

    const val RECOVER_SPREAD_MILLIS = 45 * 60_000L

    fun schedule(context: Context) {
        if (!followsLearner(context)) return
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        if (prefs.getInt(VERSION, -1) == WidgetPolicy.SCHEDULE_VERSION) return
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            WORK_NAME,
            ExistingPeriodicWorkPolicy.UPDATE,
            PeriodicWorkRequestBuilder<WidgetRefreshWorker>(WidgetPolicy.REFRESH_MINUTES, TimeUnit.MINUTES)
                .addTag("widget-policy:${WidgetPolicy.SCHEDULE_VERSION}")
                .build(),
        )
        prefs.edit().putInt(VERSION, WidgetPolicy.SCHEDULE_VERSION).apply()
    }

    fun cancel(context: Context) {
        WorkManager.getInstance(context).cancelUniqueWork(WORK_NAME)
        WorkManager.getInstance(context).cancelUniqueWork(BOUNDARY_WORK)
        WorkManager.getInstance(context).cancelUniqueWork(RECOVER_WORK)
        runCatching { context.getSystemService(AlarmManager::class.java)?.cancel(night(context)) }
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().remove(VERSION).apply()
    }
}

/**
 * Re-evaluate wall clock boundaries after time zone/clock changes or an APK
 * update; after a device language change only redraw, so the cards' words
 * follow the new language at once instead of at the next refresh.
 */
class WidgetClockReceiver : BroadcastReceiver() {
    companion object {
        /** This app's own word, not in the manifest: the countdown card left the shade, at midnight or by a swipe. */
        const val STREAK_NIGHT_OVER = "com.pomp.hskai.STREAK_NIGHT_OVER"
        /** The alarm of the last hour and of midnight ([WidgetScheduler]); a redraw at most. */
        const val NIGHT_BOUNDARY = "com.pomp.hskai.WIDGET_NIGHT_BOUNDARY"
        private val REDRAW_ONLY = setOf(Intent.ACTION_LOCALE_CHANGED, STREAK_NIGHT_OVER, NIGHT_BOUNDARY)
    }

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action !in setOf(Intent.ACTION_TIME_CHANGED, Intent.ACTION_TIMEZONE_CHANGED,
                Intent.ACTION_MY_PACKAGE_REPLACED) + REDRAW_ONLY) return
        val pending = goAsync()
        val app = context.applicationContext as HskAiApplication
        app.applicationScope.launch {
            try {
                if (intent.action == NIGHT_BOUNDARY &&
                    !WidgetScheduler.nightDue(app, intent.getLongExtra(WidgetScheduler.EXACT_AT, 0))) return@launch
                app.widgetCoordinator.render(moved = intent.action == Intent.ACTION_TIME_CHANGED)
                if (intent.action in REDRAW_ONLY) return@launch
                WidgetScheduler.schedule(app)
                if (app.widgetStore.read().reminderEnabled) StudyReminderScheduler.schedule(app)
                if (intent.action == Intent.ACTION_TIMEZONE_CHANGED) {
                    app.paymentDecisionMonitor.syncPreferences()
                }
                if (intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
                    app.paymentDecisionMonitor.syncRegistration()
                    app.paymentDecisionMonitor.syncPreferences()
                }
            } finally { pending.finish() }
        }
    }
}
