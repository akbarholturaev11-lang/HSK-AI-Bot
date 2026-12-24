package com.pomp.hskai.widget

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.pomp.hskai.core.time.serverInstant
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import java.time.ZonedDateTime
import com.pomp.hskai.core.time.LearnerNow
import com.pomp.hskai.core.time.PhoneLook
import com.pomp.hskai.core.time.ServerClock
import com.pomp.hskai.core.notify.SmartStudyOperation
import com.pomp.hskai.core.notify.StudyPostOutcome
import kotlinx.coroutines.CancellationException

internal data class WidgetRefreshTicket(val epoch: String, val generation: Long)

private val Context.widgetDataStore by preferencesDataStore("pomp_smart_widget")

class WidgetStore(private val dataStore: DataStore<Preferences>) {
    constructor(context: Context) : this(context.applicationContext.widgetDataStore)

    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }
    private val key = stringPreferencesKey("session_v1")
    /** A widget placed during the onboarding, before there is an account to tell it to. */
    private val guestKey = stringPreferencesKey("guest_events_v1")
    private val mutex = Mutex()
    val state = dataStore.data.map { prefs ->
        prefs[key]?.let { runCatching { json.decodeFromString<WidgetSession>(it) }.getOrNull() }
            ?: WidgetSession(epoch = "uninitialized")
    }

    suspend fun read() = state.first()

    private suspend fun change(transform: (WidgetSession) -> WidgetSession) {
        dataStore.edit { prefs -> prefs[key] = json.encodeToString(transform(session(prefs))) }
    }

    private fun session(prefs: Preferences): WidgetSession = prefs[key]?.let {
        runCatching { json.decodeFromString<WidgetSession>(it) }.getOrNull()
    } ?: WidgetSession(epoch = "uninitialized")

    private fun guestEvents(prefs: Preferences): List<AndroidWidgetEvent> = prefs[guestKey]?.let {
        runCatching { json.decodeFromString<List<AndroidWidgetEvent>>(it) }.getOrNull()
    }.orEmpty()

    suspend fun linked(newSession: Boolean = false) = mutex.withLock {
        dataStore.edit { prefs ->
            if (newSession || !session(prefs).linked) {
                prefs[key] = json.encodeToString(WidgetSession(linked = true, events = guestEvents(prefs)))
                prefs.remove(guestKey)
            }
        }
        Unit
    }

    suspend fun clear() = mutex.withLock { change { WidgetSession() } }

    /** The learner's time by [look]. What the look taught about the phone's own clock stays for the next restart. */
    suspend fun now(look: PhoneLook, moved: Boolean = false): LearnerNow = mutex.withLock {
        val clock = read().clock
        val seen = clock?.seen(look, moved)
        if (seen != clock) change { if (it.clock == clock) it.copy(clock = seen) else it }
        read().now(look)
    }

    /** The server's own time, from any live answer to this link. */
    internal suspend fun hear(epoch: String, clock: ServerClock) = mutex.withLock {
        change { if (it.linked && it.epoch == epoch) it.copy(clock = clock) else it }
    }

    suspend fun save(snapshot: WidgetSnapshot, epoch: String) = mutex.withLock {
        change {
            if (it.linked && it.epoch == epoch && it.contextBinding == null &&
                snapshot.fetchedAtMillis >= (it.snapshot?.fetchedAtMillis ?: 0)
            ) it.copy(snapshot = snapshot.copy(personalContext = null)) else it
        }
    }

    internal suspend fun beginRefresh(epoch: String): WidgetRefreshTicket? = mutex.withLock {
        var ticket: WidgetRefreshTicket? = null
        change { old ->
            if (!old.linked || old.epoch != epoch || old.contextRequestGeneration == Long.MAX_VALUE) old
            else {
                ticket = WidgetRefreshTicket(epoch, old.contextRequestGeneration + 1)
                old.copy(contextRequestGeneration = old.contextRequestGeneration + 1)
            }
        }
        ticket
    }

    /**
     * The live map of the open app: today's lesson, the streak and the freezes
     * at once, before the widgets' own request, which may never get through. The
     * personal times are not in it, so the last ones told stay. It also revokes
     * the projections still on their way, which are older.
     */
    internal suspend fun saveForeground(snapshot: WidgetSnapshot, epoch: String) = mutex.withLock {
        change { old ->
            if (!old.linked || old.epoch != epoch || snapshot.fetchedAtMillis < (old.snapshot?.fetchedAtMillis ?: 0)) old
            else old.copy(snapshot = snapshot.copy(personalContext = old.snapshot?.personalContext,
                    rest = snapshot.rest ?: old.snapshot?.rest), contextRequestGeneration =
                if (old.contextRequestGeneration == Long.MAX_VALUE) Long.MAX_VALUE else old.contextRequestGeneration + 1)
        }
    }

    /** An answer that ends the old facts: the account refused them, or nobody can read them. */
    internal suspend fun failedRefresh(ticket: WidgetRefreshTicket) = mutex.withLock {
        change { old -> if (old.epoch == ticket.epoch && old.contextRequestGeneration == ticket.generation)
            old.copy(snapshot = null) else old }
    }

    /** Only the live, generation-checked bridge calls this; a cache cannot establish an owner. */
    internal suspend fun savePersonal(snapshot: WidgetSnapshot, raw: JsonElement?, ticket: WidgetRefreshTicket,
                                     now: ZonedDateTime, clock: () -> ZonedDateTime = { now }): Boolean = mutex.withLock {
        var saved = false
        val c = WidgetPersonalContext.parse(raw)
        change { old ->
            when {
                !old.linked || old.epoch != ticket.epoch || old.contextRequestGeneration != ticket.generation -> old
                raw == null -> { saved = true; old.copy(snapshot = snapshot.copy(personalContext = null)) }
                c == null -> old.copy(snapshot = null)
                old.contextBinding != null && old.contextBinding != c.binding -> old.copy(snapshot = null)
                c.revision < old.contextRevision || c.generatedMillis < old.contextGeneratedMillis -> old
                // Its day ended on the way here: the older answer is counted over midnight ([on]).
                !clock().toInstant().isBefore(serverInstant(c.validUntil)) -> old
                !c.current(snapshot, ticket.epoch, clock()) -> old.copy(snapshot = null)
                else -> {
                    saved = true
                    old.copy(snapshot = snapshot.copy(personalContext = raw), contextBinding = c.binding,
                             contextRevision = c.revision, contextGeneratedMillis = c.generatedMillis)
                }
            }
        }
        saved
    }

    suspend fun setReminder(enabled: Boolean) = mutex.withLock {
        change { it.copy(reminderEnabled = enabled && it.linked) }
    }

    internal suspend fun requestStudyPreference(epoch: String, enabled: Boolean, isDefault: Boolean = false): StudyPreferenceIntent? = mutex.withLock {
        var pending: StudyPreferenceIntent? = null
        change { old ->
            if (!old.linked || old.epoch != epoch ||
                isDefault && (old.studyReminderChoice != null || old.pendingStudyPreference != null)) old else {
                pending = StudyPreferenceIntent(enabled = enabled, previousEnabled = old.reminderEnabled,
                    isDefault = isDefault, masterEnabled = true.takeIf { enabled && !isDefault })
                old.copy(studyReminderChoice = enabled,
                    reminderEnabled = if (enabled) old.reminderEnabled else false, pendingStudyPreference = pending)
            }
        }
        pending
    }

    internal suspend fun freezeStudyPreference(epoch: String, id: String, revision: Int,
                                               timezoneName: String?): StudyPreferenceIntent? = mutex.withLock {
        var frozen: StudyPreferenceIntent? = null
        change { old ->
            val pending = old.pendingStudyPreference
            if (!old.linked || old.epoch != epoch || pending?.requestId != id) old else {
                frozen = if (pending.expectedRevision == null) pending.copy(
                    expectedRevision = revision, timezoneName = timezoneName) else pending
                old.copy(pendingStudyPreference = frozen)
            }
        }
        frozen
    }

    internal suspend fun finishStudyPreference(epoch: String, id: String, enabled: Boolean? = null) = mutex.withLock {
        change { old -> if (old.linked && old.epoch == epoch && old.pendingStudyPreference?.requestId == id)
            old.copy(pendingStudyPreference = null, reminderEnabled = enabled ?: old.reminderEnabled,
                studyReminderChoice = if (old.pendingStudyPreference.isDefault && enabled != null) enabled
                    else old.studyReminderChoice) else old }
    }

    /** A definite CAS refusal did not mutate the server; retry only the same live intent. */
    internal suspend fun rebaseStudyPreference(epoch: String, id: String) = mutex.withLock {
        change { old ->
            val pending = old.pendingStudyPreference
            if (!old.linked || old.epoch != epoch || pending?.requestId != id) old
            else old.copy(pendingStudyPreference = pending.copy(
                requestId = java.util.UUID.randomUUID().toString(), expectedRevision = null, timezoneName = null))
        }
    }

    internal suspend fun reconcileStudyPreference(epoch: String, revision: Int, enabled: Boolean?) = mutex.withLock {
        change { old ->
            if (!old.linked || old.epoch != epoch || revision < old.studyPreferenceRevision) old
            else old.copy(studyPreferenceRevision = revision,
                studyReminderChoice = if (old.pendingStudyPreference == null && enabled != null) enabled
                    else old.studyReminderChoice,
                contextRevision = maxOf(old.contextRevision, revision),
                reminderEnabled = if (old.pendingStudyPreference == null && enabled != null) enabled else old.reminderEnabled,
                // The times changed, the streak did not: only what they decided is dropped.
                snapshot = if (revision > old.contextRevision) old.snapshot?.copy(personalContext = null, rest = null)
                    else old.snapshot)
        }
    }

    suspend fun markOffered() = mutex.withLock { change { it.copy(onboardingOffered = true) } }

    suspend fun markInstallPromptShown(localDay: String) = mutex.withLock {
        change { it.copy(lastInstallPromptDay = localDay) }
    }

    suspend fun enqueue(event: AndroidWidgetEvent) = mutex.withLock {
        dataStore.edit { prefs ->
            val old = session(prefs)
            val queue = if (old.linked) old.events else guestEvents(prefs)
            if (queue.any { it.event_id == event.event_id }) return@edit
            val events = WidgetPolicy.boundedEvents(queue + event)
            if (old.linked) prefs[key] = json.encodeToString(old.copy(events = events))
            else if (event.event_name in GUEST_EVENTS) prefs[guestKey] = json.encodeToString(events)
        }
        Unit
    }

    suspend fun acknowledge(epoch: String, eventId: String) = mutex.withLock {
        change { if (it.epoch == epoch) it.copy(events = it.events.filterNot { e -> e.event_id == eventId }) else it }
    }

    /** Sticky per account link; an absent/false server answer cannot restore legacy posting. */
    internal suspend fun acceptStudyMode(epoch: String, required: Boolean): Boolean = mutex.withLock {
        var accepted = false
        change { old ->
            if (!old.linked || old.epoch != epoch) old else {
                accepted = true
                old.copy(serverStudyOnly = old.serverStudyOnly || required)
            }
        }
        accepted
    }

    /** [day] is the server's day of this job; an older server leaves it out and the grant brings it. */
    internal suspend fun reserveStudy(epoch: String, job: String, day: String?): SmartStudyOperation? = mutex.withLock {
        var reserved: SmartStudyOperation? = null
        change { old ->
            if (!old.linked || old.epoch != epoch || !old.serverStudyOnly || !old.reminderEnabled ||
                old.studyOperations.any { it.jobId == job } ||
                day != null && (old.lastReminderDay == day || old.studyOperations.any { it.localDay == day })) old
            else {
                val op = SmartStudyOperation(jobId = job, localDay = day)
                reserved = op
                old.copy(studyOperations = old.studyOperations + op)
            }
        }
        reserved
    }

    /** Persist possible external outcome before OS IO; never replay a stored grant. */
    internal suspend fun postStudy(epoch: String, request: String, grant: String, day: String?,
                                   valid: () -> Boolean, post: () -> StudyPostOutcome) = mutex.withLock {
        val old = read()
        val op = old.studyOperations.find { it.requestId == request } ?: return@withLock
        if (!old.linked || old.epoch != epoch || !old.serverStudyOnly || op.grantId != null) return@withLock
        val canPost = old.reminderEnabled && day != null && (op.localDay == null || op.localDay == day) &&
            old.lastReminderDay != day &&
            !(old.snapshot?.localDay == day && old.snapshot?.dayComplete == true) && valid()
        val initial = if (canPost) StudyPostOutcome.UNKNOWN else StudyPostOutcome.DECLINED_BEFORE_POST
        change { it.copy(lastReminderDay = if (canPost) day else it.lastReminderDay,
            studyOperations = it.studyOperations.map { item -> if (item.requestId == request)
                item.copy(grantId = grant, outcome = initial.wire, localDay = item.localDay ?: day) else item }) }
        if (!canPost) return@withLock
        val outcome = if (!valid()) StudyPostOutcome.DECLINED_BEFORE_POST else try { post() }
            catch (cancel: CancellationException) { throw cancel }
            catch (_: Exception) { StudyPostOutcome.UNKNOWN }
        change { it.copy(studyOperations = it.studyOperations.map { item ->
            if (item.requestId == request) item.copy(outcome = outcome.wire) else item }) }
    }

    internal suspend fun acknowledgeStudy(epoch: String, request: String) = mutex.withLock {
        change { old -> if (old.epoch != epoch) old else old.copy(studyOperations = old.studyOperations.map {
            if (it.requestId == request) it.copy(acknowledged = true) else it }) }
    }

    /** Reserve durably before legacy posting; sticky migration permanently vetoes it. */
    suspend fun remindOnce(epoch: String, day: String, post: () -> Boolean): Boolean = mutex.withLock {
        val current = read()
        if (!current.linked || !current.reminderEnabled || current.serverStudyOnly || current.epoch != epoch ||
            current.lastReminderDay == day
        ) return@withLock false
        change { it.copy(lastReminderDay = day) }
        val posted = post()
        if (!posted) change { it.copy(lastReminderDay = current.lastReminderDay) }
        posted
    }

    private companion object {
        /** The rest describe a signed-in learner's widget and mean nothing without one. */
        val GUEST_EVENTS = setOf(
            "android_widget_pin_requested", WidgetInstallations.PINNED_EVENT, WidgetInstallations.REMOVED_EVENT,
        )
    }
}
