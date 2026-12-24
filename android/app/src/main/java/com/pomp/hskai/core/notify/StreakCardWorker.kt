package com.pomp.hskai.core.notify

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.pomp.hskai.HskAiApplication
import java.util.concurrent.TimeUnit

/**
 * One later look at the evening reminder: the ordinary one may become the card
 * at 20:00, the card changes its light, and either leaves once the lesson is
 * done. It ends by itself when the reminder is no longer in the shade.
 */
class StreakCardWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val app = applicationContext as? HskAiApplication ?: return Result.success()
        if (StudyNotifications.shownStreakReminder(app) != null) app.widgetCoordinator.refreshReminder()
        return Result.success()
    }
}

/** No exact alarm and no permission: a light that changes a little late harms nothing. */
internal object StreakCardWork {
    fun schedule(context: Context, look: StreakCountdown.Look) {
        WorkManager.getInstance(context).enqueueUniqueWork("streak_countdown:${look.name}", ExistingWorkPolicy.KEEP,
            OneTimeWorkRequestBuilder<StreakCardWorker>()
                .setInitialDelay(look.delayMillis, TimeUnit.MILLISECONDS)
                .build())
    }
}
