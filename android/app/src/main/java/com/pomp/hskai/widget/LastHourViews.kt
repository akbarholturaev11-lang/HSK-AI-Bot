package com.pomp.hskai.widget

import android.app.PendingIntent
import android.content.Context
import android.widget.RemoteViews
import com.pomp.hskai.R

/**
 * The last hour of a streak that ends tonight: the running time stands in place
 * of the line. The three home screen sizes are drawn from the same frame; the
 * system runs the clock, so nothing here wakes up for a second.
 *
 * [midnight] is when it reaches zero, in time since boot.
 */
data class LastHour(val frame: PresenceFrame, val midnight: Long)

internal object LastHourViews {
    enum class Size(val layout: Int) {
        SMALL(R.layout.presence_last_hour_small),
        SQUARE(R.layout.presence_last_hour_square),
        MEDIUM(R.layout.presence_last_hour_medium),
    }

    fun build(context: Context, last: LastHour, size: Size, tap: PendingIntent?): RemoteViews {
        val medium = size == Size.MEDIUM
        val card = if (medium) last.frame.medium else last.frame.small
        val days = card.count ?: 0
        // A screen reader hears the days and the end of the day once, not every second.
        val spoken = context.resources.getQuantityString(R.plurals.widget_personal_streak_days, days, days) + ". " +
            context.getString(R.string.streak_countdown_spoken)
        return RemoteViews(context.packageName, size.layout).apply {
            setChronometerCountDown(R.id.presence_time, true)
            setChronometer(R.id.presence_time, last.midnight, null, true)
            val number = if (medium) R.id.presence_headline else R.id.presence_count
            setTextViewText(number, if (medium) card.headline?.let { HomePresenceResources.text(context, it) }.orEmpty()
                else days.toString())
            setContentDescription(number, spoken)
            if (medium) {
                // A redraw reuses the view on the home screen, so the old columns go first.
                removeAllViews(R.id.presence_calendar)
                card.calendar.forEach { addView(R.id.presence_calendar, day(context, it, card.background)) }
            }
            if (tap != null) setOnClickPendingIntent(android.R.id.background, tap)
        }
    }

    private fun day(context: Context, day: PresenceDay, background: String) =
        RemoteViews(context.packageName, R.layout.presence_last_hour_day).apply {
            setTextViewText(R.id.presence_day_label, HomePresenceResources.weekday(context, day.weekday))
            setImageViewResource(R.id.presence_day_dot, HomePresenceResources.day(day.kind, day.today, background))
            setContentDescription(R.id.presence_day_dot, HomePresenceResources.dayDescription(context, day))
        }
}
