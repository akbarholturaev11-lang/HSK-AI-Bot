package com.pomp.hskai.core.notify

import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.network.apiCall
import com.pomp.hskai.data.api.AndroidSmartReminderApi
import com.pomp.hskai.core.time.PhoneLook
import com.pomp.hskai.core.settings.DailyGoal
import com.pomp.hskai.widget.WidgetPolicy
import java.time.LocalTime
import com.pomp.hskai.widget.WidgetScheduler
import com.pomp.hskai.widget.widgetSnapshot
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.first

/**
 * One source of truth for deciding and posting an Android study reminder.
 *
 * FCM wakes the same worker used by periodic checks. Migrated links require
 * server claims and a durable journal; fresh non-migrated links retain the
 * existing local policy. WidgetStore guards both paths across account changes.
 */
class StudyReminderCoordinator(private val app: HskAiApplication, private val api: AndroidSmartReminderApi) {
    private val smart = SmartStudyBridge(app.widgetStore, app.authRepository::authenticatedSession,
        app.authRepository::withCurrentSession,
        mode = { apiCall { api.mode(it) } }, capability = { apiCall { api.capability(it) } },
        observe = { bearer, body -> apiCall { api.observe(bearer, body) } },
        due = { apiCall { api.due(it) } },
        claim = { bearer, job, body -> apiCall { api.claim(bearer, job, body) } },
        receipt = { bearer, job, body -> apiCall { api.receipt(bearer, job, body) } },
        permission = { StudyNotifications.canPost(app) },
        post = { day, hint, message, now -> StudyNotifications.postReminderOutcome(app, Reminder.DAILY_GOAL,
            ReminderDecision.variant(day), hint, message, StreakReminder.from(message, day, now)) },
        phone = { PhoneLook.of(app) })

    private val openReporter = SmartStudyOpenReporter(app.widgetStore,
        app.authRepository::authenticatedSession, app.authRepository::withCurrentSession,
        report = { bearer, job, proof -> apiCall { api.opened(bearer, job,
            com.pomp.hskai.data.api.SmartStudyOpen(proof = proof)) } })

    suspend fun recordOpen(hint: SmartStudyOpenHint) = openReporter.run(hint)

    internal suspend fun receive(hint: SmartStudyHint): Outcome =
        smart.run(hint).also { app.widgetCoordinator.followReminder() }.let { result ->
            afterSmartHint(result, WidgetScheduler.followsLearner(app)) { app.widgetCoordinator.refresh() }
        }

    enum class Outcome {
        DONE,
        RETRY,
        SESSION_EXPIRED,
    }

    suspend fun run(expectedLocalDay: String? = null): Outcome {
        val triggerEpoch = app.widgetStore.read().epoch
        app.smartPreferenceBridge.sync(triggerEpoch)
        when (smart.run(legacyHint = expectedLocalDay != null)) {
            SmartStudyBridge.Result.DONE -> {
                app.widgetCoordinator.followReminder()
                return Outcome.DONE
            }
            SmartStudyBridge.Result.RETRY -> return Outcome.RETRY
            SmartStudyBridge.Result.LEGACY -> Unit
        }
        val session = app.widgetStore.read()
        if (!session.linked || !session.reminderEnabled || session.epoch != triggerEpoch) return Outcome.DONE

        // This check was set for the evening by the phone's own clock, so the same clock is asked here.
        if (LocalTime.now().hour < WidgetPolicy.REMINDER_HOUR) return Outcome.DONE
        if (!StudyNotifications.canPost(app)) return Outcome.DONE

        val snapshot = when (val result = app.courseRepository.courseMap()) {
            is ApiResult.Success -> result.value
            is ApiResult.Failure -> {
                return if (result.error is ApiError.SessionExpired) {
                    Outcome.SESSION_EXPIRED
                } else {
                    Outcome.RETRY
                }
            }
        }

        if (snapshot.isStale) return Outcome.RETRY

        val map = snapshot.map
        val day = map.today?.localDay ?: map.progress.localDate
        snapshot.answered?.let { app.widgetStore.hear(session.epoch, it) }
        val now = app.widgetStore.now(PhoneLook.of(app))
        if (
            day == null ||
            day != now.at.toLocalDate().toString() ||
            (expectedLocalDay != null && expectedLocalDay != day) ||
            map.today?.complete == true
        ) {
            return Outcome.DONE
        }

        app.widgetCoordinator.publish(snapshot, session.epoch)

        val reminder = ReminderDecision.decide(
            ReminderFacts(
                notificationsEnabled = true,
                dailyXp = map.progress.dailyXp,
                dailyGoal = map.today?.goalXp
                    ?: DailyGoal.sanitize(app.appSettings.dailyGoal.first()),
                streak = map.progress.streak,
                localDate = day,
                lastNotified = session.lastReminderDay,
            )
        )
        if (reminder == Reminder.NONE) return Outcome.DONE

        // Judged on the map of this very moment, not on the widgets' older copy.
        val streak = StreakReminder.from(session.copy(snapshot = widgetSnapshot(map, now.millis, now.at.zone.id)), now)
        app.widgetStore.remindOnce(session.epoch, day) {
            StudyNotifications.postReminder(app, reminder, ReminderDecision.variant(day), streak)
        }
        app.widgetCoordinator.followReminder()
        return Outcome.DONE
    }
}

/**
 * Home presence: the reminder and the cards must tell one story, so a handled
 * push also refreshes them. It runs after the reminder itself and can never
 * delay, repeat or fail it.
 */
internal suspend fun afterSmartHint(
    result: SmartStudyBridge.Result,
    followsLearner: Boolean,
    refresh: suspend () -> Unit,
): StudyReminderCoordinator.Outcome {
    if (result == SmartStudyBridge.Result.RETRY) return StudyReminderCoordinator.Outcome.RETRY
    if (followsLearner) try {
        refresh()
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (_: Exception) {
        // The hourly refresh is the safety net for the cards.
    }
    return StudyReminderCoordinator.Outcome.DONE
}
