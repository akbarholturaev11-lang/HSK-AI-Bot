package com.pomp.hskai.widget

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.view.View
import android.widget.RemoteViews
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import com.pomp.hskai.core.i18n.AppLocale
import com.pomp.hskai.core.navigation.AppDestination
import java.time.ZonedDateTime
import java.util.UUID
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** The two measured home presence sizes; the square Glance widget stays as it is. */
enum class PresenceSize(val layout: Int, val receiver: Class<out PresenceWidgetReceiver>) {
    SMALL(R.layout.presence_widget_small, StreakSmallWidgetReceiver::class.java),
    MEDIUM(R.layout.presence_widget_medium, StreakMediumWidgetReceiver::class.java),
}

/**
 * Text colours for each card background (headline, line). Every pair keeps at
 * least 4.5:1 wherever the card puts text; `tests/test_home_presence.py`
 * measures it from the drawables.
 */
internal object PresenceInk {
    private val INK = mapOf(
        "complete" to (0xFFA34A00.toInt() to 0xFF875100.toInt()),
        "early" to (0xFFFFFFFF.toInt() to 0xFFF0FFFC.toInt()),
        "ready" to (0xFFFFFFFF.toInt() to 0xFFF0FFFC.toInt()),
        "waiting" to (0xFFFFFFFF.toInt() to 0xFFF3EEFF.toInt()),
        "evening" to (0xFFFFFFFF.toInt() to 0xFFFFF0FA.toInt()),
        "late" to (0xFFFFFFFF.toInt() to 0xFFFFECEB.toInt()),
        "critical" to (0xFFFFDADD.toInt() to 0xFFFFDADD.toInt()),
        "sleep" to (0xFFFFFFFF.toInt() to 0xFFD8DEFF.toInt()),
        "away" to (0xFFFFFFFF.toInt() to 0xFFEDF1F7.toInt()),
        "desert" to (0xFFFFFFFF.toInt() to 0xFFFFFFFF.toInt()),
    )
    fun of(background: String): Pair<Int, Int> = INK[background] ?: (0xFFFFFFFF.toInt() to 0xFFFFFFFF.toInt())
}

/**
 * Builds the RemoteViews of one card from one frame. Pure presentation: no
 * store, network, clock or access decision happens here.
 */
object HomePresenceViews {
    private val DAY_LABELS = intArrayOf(R.id.presence_day0_label, R.id.presence_day1_label, R.id.presence_day2_label,
        R.id.presence_day3_label, R.id.presence_day4_label)
    private val DAY_DOTS = intArrayOf(R.id.presence_day0_dot, R.id.presence_day1_dot, R.id.presence_day2_dot,
        R.id.presence_day3_dot, R.id.presence_day4_dot)

    fun build(context: Context, frame: PresenceFrame, size: PresenceSize, tap: PendingIntent?): RemoteViews {
        val card = if (size == PresenceSize.SMALL) frame.small else frame.medium
        val (headInk, lineInk) = PresenceInk.of(card.background)
        return RemoteViews(context.packageName, size.layout).apply {
            setInt(android.R.id.background, "setBackgroundResource",
                HomePresenceResources.BACKGROUNDS[card.background] ?: R.drawable.presence_bg_ready)
            setImageViewResource(R.id.presence_panda, HomePresenceResources.POSES[card.pose] ?: R.drawable.panda_pose_idle)
            val badges = if (size == PresenceSize.SMALL) HomePresenceResources.SMALL_BADGES else HomePresenceResources.BADGES
            val badge = card.badge?.let { badges[it] }
            if (badge != null) {
                setImageViewResource(R.id.presence_badge, badge)
                setViewVisibility(R.id.presence_badge, View.VISIBLE)
            } else setViewVisibility(R.id.presence_badge, View.GONE)
            val flame = HomePresenceResources.FLAMES[card.flame]
            if (flame != null) {
                setImageViewResource(R.id.presence_flame, flame)
                setViewVisibility(R.id.presence_flame, View.VISIBLE)
            } else setViewVisibility(R.id.presence_flame, View.GONE)
            val count = card.count
            val line = card.line?.let { HomePresenceResources.text(context, it) }.orEmpty()
            // A card with a count shows count + line; without one, the message takes the count's place.
            val message = if (count == null) (card.headline ?: card.line)?.let { HomePresenceResources.text(context, it) }.orEmpty() else ""
            setTextViewText(R.id.presence_message, message)
            setTextColor(R.id.presence_message, headInk)
            setViewVisibility(R.id.presence_message, if (count == null) View.VISIBLE else View.GONE)
            setTextViewText(R.id.presence_line, if (count != null) line else "")
            setTextColor(R.id.presence_line, lineInk)
            setViewVisibility(R.id.presence_line, if (count != null && line.isNotEmpty()) View.VISIBLE else View.GONE)
            if (size == PresenceSize.SMALL) {
                setViewVisibility(R.id.presence_count_row, if (count != null) View.VISIBLE else View.GONE)
                setTextViewText(R.id.presence_count, count?.toString().orEmpty())
                setTextColor(R.id.presence_count, headInk)
                count?.let { setContentDescription(R.id.presence_count,
                    context.resources.getQuantityString(R.plurals.widget_personal_streak_days, it, it)) }
            } else {
                setViewVisibility(R.id.presence_head_row, if (count != null) View.VISIBLE else View.GONE)
                setTextViewText(R.id.presence_headline,
                    if (count != null) card.headline?.let { HomePresenceResources.text(context, it) }.orEmpty() else "")
                setTextColor(R.id.presence_headline, headInk)
                setViewVisibility(R.id.presence_calendar, if (card.calendar.size == 5) View.VISIBLE else View.GONE)
                card.calendar.take(5).forEachIndexed { index, day ->
                    setTextViewText(DAY_LABELS[index], HomePresenceResources.weekday(context, day.weekday))
                    setTextColor(DAY_LABELS[index], lineInk)
                    setImageViewResource(DAY_DOTS[index], HomePresenceResources.day(day.kind, day.today, card.background))
                    setContentDescription(DAY_DOTS[index], HomePresenceResources.dayDescription(context, day))
                }
            }
            if (tap != null) setOnClickPendingIntent(android.R.id.background, tap)
        }
    }

    /** Semantic action to the app's own authenticated routes; the app re-checks everything. */
    fun destination(action: String): AppDestination = when (action) {
        "open_course", "sign_in" -> AppDestination.Course
        else -> AppDestination.CurrentLesson
    }

    fun tap(context: Context, frame: PresenceFrame, size: PresenceSize): PendingIntent =
        PendingIntent.getActivity(context, 7300 + size.ordinal,
            WidgetIntents.open(context, "widget", destination = destination(frame.action)),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
}

/**
 * Reads the one store and the one engine, projects one frame and draws every
 * placed 2x1 and 4x2 card with it. The launcher icon follows the same frame.
 */
object HomePresenceRenderer {
    fun hasWidgets(context: Context): Boolean = PresenceSize.entries.any { ids(context, it).isNotEmpty() }

    fun ids(context: Context, size: PresenceSize): IntArray =
        AppWidgetManager.getInstance(context).getAppWidgetIds(ComponentName(context, size.receiver))

    suspend fun frame(app: HskAiApplication, now: ZonedDateTime = ZonedDateTime.now()): PresenceFrame {
        val session = app.widgetStore.read()
        val access = WidgetStateResolver.resolve(session, now)
        val visual = WidgetVisualResolver.resolve(session, now)
        val snapshot = session.snapshot
        val inProgress = access == WidgetAccess.ACTIVE && snapshot?.lessonOrder != null &&
            app.appSettings.lessonResumePoint(snapshot.level, snapshot.lessonOrder).index > 0
        return HomePresence.project(HomePresence.facts(session, access, visual, now, inProgress))
    }

    suspend fun renderAll(app: HskAiApplication, now: ZonedDateTime = ZonedDateTime.now()): PresenceFrame {
        val frame = frame(app, now)
        val localized = AppLocale.wrap(app)
        val manager = AppWidgetManager.getInstance(app)
        for (size in PresenceSize.entries) {
            val ids = ids(app, size)
            if (ids.isEmpty()) continue
            val views = HomePresenceViews.build(localized, frame, size, HomePresenceViews.tap(app, frame, size))
            ids.forEach { manager.updateAppWidget(it, views) }
        }
        val session = app.widgetStore.read()
        LauncherIcons.sync(app, if (session.linked && session.snapshot?.dynamicIcon == true) frame.icon else null)
        if (session.linked && frame.state == "offline") WidgetScheduler.recoverWhenOnline(app, now)
        // Last: a redraw that runs inside the boundary job replaces, so ends, its own job here.
        WidgetScheduler.scheduleBoundary(app, frame.recomputeMinute, now)
        return frame
    }
}

/** Shared provider: placement events, the existing schedule and a redraw through the coordinator. */
abstract class PresenceWidgetReceiver : AppWidgetProvider() {
    override fun onUpdate(context: Context, appWidgetManager: AppWidgetManager, appWidgetIds: IntArray) {
        val prefs = context.getSharedPreferences("widget_installations", Context.MODE_PRIVATE)
        val actual = appWidgetManager.getAppWidgetIds(ComponentName(context, javaClass)).toSet()
        val added = appWidgetIds.filter { it in actual && !prefs.contains(key(it)) }
        if (added.isNotEmpty()) HskAiWidgetReceiver.placements.update { it + 1 }
        added.forEach { id ->
            val eventId = UUID.randomUUID().toString()
            prefs.edit().putBoolean(key(id), true).apply()
            WorkManager.getInstance(context).enqueueUniqueWork(
                "widget-pin-$eventId", ExistingWorkPolicy.KEEP,
                OneTimeWorkRequestBuilder<WidgetRefreshWorker>().setInputData(workDataOf("pin_event_id" to eventId)).build(),
            )
        }
        WidgetScheduler.schedule(context)
        redraw(context)
    }

    override fun onDeleted(context: Context, appWidgetIds: IntArray) {
        val edit = context.getSharedPreferences("widget_installations", Context.MODE_PRIVATE).edit()
        appWidgetIds.forEach { edit.remove(key(it)) }
        edit.apply()
    }

    override fun onDisabled(context: Context) {
        if (!WidgetScheduler.followsLearner(context)) WidgetScheduler.cancel(context)
    }

    private fun key(id: Int) = "${javaClass.simpleName}:$id"

    private fun redraw(context: Context) {
        val pending = goAsync()
        val app = context.applicationContext as HskAiApplication
        app.applicationScope.launch {
            try { HomePresenceRenderer.renderAll(app) } finally { pending.finish() }
        }
    }
}

class StreakSmallWidgetReceiver : PresenceWidgetReceiver()

class StreakMediumWidgetReceiver : PresenceWidgetReceiver()
