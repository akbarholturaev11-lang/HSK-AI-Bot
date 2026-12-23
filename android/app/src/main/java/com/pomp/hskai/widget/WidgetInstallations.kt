package com.pomp.hskai.widget

import android.content.Context
import androidx.work.Data
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.UUID
import kotlinx.coroutines.flow.update

/**
 * Which of our widgets stand on a home screen, by the ids the system gave them.
 * Every receiver tells it the same way, so each placement and each removal is
 * one event, whatever the widget's size.
 */
internal object WidgetInstallations {
    private const val PREFS = "widget_installations"
    private const val PLACED = "pin_event_id"
    private const val REMOVED = "removed_event_id"

    /** Only actual provider ids mean "placed". Dispatching a pin request is not success. */
    fun placed(context: Context, keys: List<String>) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val added = keys.filterNot(prefs::contains)
        if (added.isEmpty()) return
        HskAiWidgetReceiver.placements.update { it + 1 }
        added.forEach { key ->
            prefs.edit().putBoolean(key, true).apply()
            tell(context, PLACED)
        }
    }

    /** Told only for a widget whose placement was told. */
    fun removed(context: Context, keys: List<String>) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        keys.filter(prefs::contains).forEach { key ->
            prefs.edit().remove(key).apply()
            tell(context, REMOVED)
        }
    }

    private fun tell(context: Context, name: String) {
        val id = UUID.randomUUID().toString()
        WorkManager.getInstance(context).enqueueUniqueWork(
            "widget-$name-$id", ExistingWorkPolicy.KEEP,
            OneTimeWorkRequestBuilder<WidgetRefreshWorker>().setInputData(workDataOf(name to id)).build(),
        )
    }

    /** The event a worker was started for; null for its other jobs. */
    fun event(input: Data): AndroidWidgetEvent? =
        input.getString(PLACED)?.let { AndroidWidgetEvent(PINNED_EVENT, it) }
            ?: input.getString(REMOVED)?.let { AndroidWidgetEvent(REMOVED_EVENT, it) }

    const val PINNED_EVENT = "android_widget_pinned"
    const val REMOVED_EVENT = "android_widget_removed"
}
