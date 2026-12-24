package com.pomp.hskai.widget

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.glance.appwidget.GlanceAppWidgetManager
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.AppActivity
import com.pomp.hskai.core.navigation.AppDestination
import com.pomp.hskai.core.navigation.DeepLinkRouter
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.network.apiCall
import com.pomp.hskai.core.notify.ReminderDecision
import com.pomp.hskai.core.notify.StreakCardWork
import com.pomp.hskai.core.notify.StreakCountdown
import com.pomp.hskai.core.notify.StudyNotifications
import com.pomp.hskai.core.time.LearnerNow
import com.pomp.hskai.core.time.PhoneLook
import com.pomp.hskai.data.repository.CourseMapSnapshot
import kotlinx.serialization.json.JsonObject
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.Serializable
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.GET
import retrofit2.http.Query

interface AndroidEventsApi {
    @GET("api/v3/android/course/map")
    suspend fun widgetMap(
        @Header("Authorization") bearer: String,
        @Query("tz") offsetMinutes: Int,
        @Query("widget_context_version") version: Int,
        @Query("widget_context_epoch") epoch: String,
    ): retrofit2.Response<JsonObject>

    @POST("api/v3/android/events")
    suspend fun record(@Header("Authorization") bearer: String, @Body event: AndroidWidgetEvent): retrofit2.Response<EventResponse>
}

@Serializable
data class EventResponse(val ok: Boolean = false)

/** Projection, refresh and telemetry are independent of the RemoteViews layout. */
class WidgetCoordinator(private val app: HskAiApplication, private val eventsApi: AndroidEventsApi) {
    private val refreshMutex = Mutex()
    private val eventsMutex = Mutex()
    private val bridge by lazy {
        WidgetRefreshBridge(app.widgetStore, app.authRepository::authenticatedSession,
            app.authRepository::withCurrentSession, app.authRepository::invalidateSessionIfCurrent,
            fetch = { token, epoch, offset -> apiCall { eventsApi.widgetMap("Bearer $token", offset, 2, epoch) } },
            phone = { PhoneLook.of(app) })
    }

    /** The server's moment of this map; one from the disk has only the phone's clock, without its known error. */
    private fun snapshotOf(told: CourseMapSnapshot, session: WidgetSession) = widgetSnapshot(told.map,
        told.answered?.server ?: (told.fetchedAtMillis + (session.clock?.ahead ?: 0)), PhoneLook.of(app).zone.id)

    suspend fun publish(snapshot: CourseMapSnapshot, epoch: String) {
        if (!snapshot.isStale) {
            snapshot.answered?.let { app.widgetStore.hear(epoch, it) }
            app.widgetStore.save(snapshotOf(snapshot, app.widgetStore.read()), epoch)
        }
        render()
    }

    suspend fun publishForeground(snapshot: CourseMapSnapshot, epoch: String) {
        // The app is offline: the widgets keep what they know.
        if (snapshot.isStale) { render(); return }
        val session = app.widgetStore.read()
        if (!session.linked || session.epoch != epoch) return
        if (session.contextBinding != null || HomePresenceRenderer.hasWidgets(app) ||
            GlanceAppWidgetManager(app).getGlanceIds(HskAiSmartWidget::class.java).isNotEmpty()) {
            // A map from the disk changes nothing here, and a live one brings the
            // day's facts at once; only the session bridge may personalize.
            snapshot.answered?.let {
                app.widgetStore.hear(epoch, it)
                app.widgetStore.saveForeground(snapshotOf(snapshot, session), epoch)
            }
            refresh()
            return
        }
        publish(snapshot, epoch)
    }

    suspend fun refresh() = refreshMutex.withLock {
        val session = app.widgetStore.read()
        if (session.linked) {
            app.smartPreferenceBridge.sync(session.epoch)
            bridge.refresh()
            render()
            flushEvents()
        } else render()
    }

    /** [moved]: the phone has just said that its clock was changed. */
    suspend fun render(moved: Boolean = false) {
        // The reminder's card leaves together with the widgets' clock; sleep is no reason to change it.
        val now = app.widgetStore.now(PhoneLook.of(app), moved).drawn(asleep = false)
        HskAiSmartWidget.advanceClock(app)
        val dark = dark(app)
        GlanceAppWidgetManager(app).getGlanceIds(HskAiSmartWidget::class.java).forEach { id ->
            if (dark) HskAiSmartWidget.drawNow(app, id) else HskAiSmartWidget().update(app, id)
        }
        // Home presence: the 2x1/4x2 cards and the launcher icon follow the same session.
        val session = app.widgetStore.read()
        if (ReminderDecision.answeredToday(session, now.at)) StudyNotifications.cancelReminder(app)
        else followReminder(now)
        val followsIcon = session.linked && session.snapshot?.dynamicIcon == true
        WidgetScheduler.rememberDynamicIcon(app, followsIcon)
        if (followsIcon) WidgetScheduler.schedule(app)
        HomePresenceRenderer.renderAll(app)
    }

    /** The study reminder in the shade follows the evening: its card, its light, its end. Silent, and nothing without it. */
    suspend fun followReminder() = followReminder(app.widgetStore.now(PhoneLook.of(app)))

    private suspend fun followReminder(now: LearnerNow) {
        val standing = StudyNotifications.shownStreakReminder(app) ?: return
        val tonight = StreakCountdown.tonight(app.widgetStore.read(), now, since = standing.posted)
        val shown = StudyNotifications.followStreakReminder(app, tonight, now.at, now.elapsed) ?: return
        if (shown.card && StudyNotifications.rememberCard(app, shown.event))
            app.widgetStore.enqueue(AndroidWidgetEvent(COUNTDOWN_SHOWN, countdownEventId(COUNTDOWN_SHOWN, shown.event)))
        StreakCountdown.nextLook(shown, tonight, now.at, now.elapsed)?.let { StreakCardWork.schedule(app, it) }
    }

    /** One fresh look at the day while a reminder stands: the lesson may be done on another device. */
    suspend fun refreshReminder() {
        val session = app.widgetStore.read()
        if (!session.linked) return
        if (session.contextBinding != null || WidgetScheduler.followsLearner(app)) { refresh(); return }
        when (val result = app.courseRepository.courseMap()) {
            is ApiResult.Success -> { publish(result.value, session.epoch); flushEvents() }
            is ApiResult.Failure -> render()
        }
    }

    suspend fun event(name: String, id: String = java.util.UUID.randomUUID().toString()) =
        event(AndroidWidgetEvent(name, id))

    suspend fun event(event: AndroidWidgetEvent) {
        app.widgetStore.enqueue(event)
        flushEvents()
    }

    suspend fun flushEvents() = eventsMutex.withLock {
        val session = app.widgetStore.read()
        if (!session.linked || session.events.isEmpty()) return@withLock
        val token = (app.authRepository.accessToken() as? ApiResult.Success)?.value ?: return@withLock
        for (event in session.events) {
            if (app.widgetStore.read().epoch != session.epoch) break
            when (val result = apiCall { eventsApi.record("Bearer $token", event) }) {
                is ApiResult.Success -> if (result.value.ok) app.widgetStore.acknowledge(session.epoch, event.event_id)
                is ApiResult.Failure -> {
                    if (WidgetPolicy.isPermanentEventRejection(result.error)) {
                        // The server refused this body itself; it would fail forever
                        // and hold back every valid event queued behind it.
                        app.widgetStore.acknowledge(session.epoch, event.event_id)
                        continue
                    }
                    if (result.error is com.pomp.hskai.core.network.ApiError.SessionExpired) app.authRepository.invalidateSession()
                    break // Stable IDs are retried on the next open/refresh.
                }
            }
        }
    }
}

/** The countdown card's own two facts, beside the notification's: it was drawn, and it was the one tapped. */
const val COUNTDOWN_SHOWN = "android_streak_countdown_shown"
const val COUNTDOWN_OPENED = "android_streak_countdown_opened"

/** One reminder, one id for each fact: a repeated report is the same event. */
internal fun countdownEventId(name: String, reminderEvent: String): String =
    java.util.UUID.nameUUIDFromBytes("$name:$reminderEvent".toByteArray()).toString()

object WidgetIntents {
    const val SOURCE = "native_entry_source"
    const val EVENT_ID = "native_entry_event_id"
    const val SMART_JOB = "smart_study_open_job"
    const val SMART_PROOF = "smart_study_open_proof"
    const val SMART_EPOCH = "smart_study_open_epoch"

    fun open(
        context: Context,
        source: String,
        courseOnly: Boolean = false,
        destination: AppDestination? = null,
    ): Intent =
        Intent(context, AppActivity::class.java).apply {
            action = Intent.ACTION_VIEW
            data = Uri.parse(DeepLinkRouter.uriFor(target(courseOnly, destination)))
            putExtra(SOURCE, source)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        }

    /** An explicit destination wins; otherwise the course or the current lesson, as before. */
    fun target(courseOnly: Boolean, destination: AppDestination?): AppDestination =
        destination ?: if (courseOnly) AppDestination.Course else AppDestination.CurrentLesson
}
