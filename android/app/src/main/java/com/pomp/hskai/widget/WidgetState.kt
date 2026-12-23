package com.pomp.hskai.widget

import java.time.ZonedDateTime
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

/** No credentials, raw account IDs, private lesson content or access grants in this cache. */
@Serializable
data class WidgetSnapshot(
    val fetchedAtMillis: Long,
    val localDay: String,
    val zoneId: String,
    val level: String,
    val lessonOrder: Int?,
    val xp: Int,
    val streak: Int,
    val dayComplete: Boolean,
    val foundationRequired: Boolean,
    /**
     * Today's progress against the server's own daily goal.
     *
     * Both default, so a cache written by an older build still decodes — a
     * failed decode would drop the stored session and show "link your
     * account" to someone who is linked. A zero goal means "not known", and
     * nothing claims progress from it.
     */
    val dailyXp: Int = 0,
    val goalXp: Int = 0,
    /** Strictly validated passive allowlist; never an auth or notification grant. */
    val personalContext: JsonElement? = null,
    /** Canonical game-streak day from the live server map, separate from goal completion. */
    val streakRecordedToday: Boolean = false,
    /** ALR-22: the open scenes ([WidgetScenes]); none for a cache or a server without them. */
    val scenes: List<Int> = emptyList(),
    /** The scene opened last; on its own day the widget draws exactly it. */
    val newestScene: Int? = null,
    val newestSceneDay: String? = null,
    /** ALR-22: the server's special state for today (`new_user`, `comeback`, `streak_broken`). */
    val special: String? = null,
    val specialStreak: Int = 0,
    /**
     * Home presence: the server's freeze reserve, Pro repair offer and five-day
     * calendar of the same fetch. All default, so an older cache still decodes
     * and draws no frozen, repaired or studied day it was never told about.
     */
    val freezes: Int = 0,
    val repairUntil: String? = null,
    val repairStreak: Int = 0,
    val recentDays: List<WidgetRecentDay> = emptyList(),
    /** Server allowlist for the dynamic launcher icon; false keeps the brand icon. */
    val dynamicIcon: Boolean = false,
    /** The server opens the streak countdown for this learner tonight ([com.pomp.hskai.core.notify.StreakCountdown]). */
    val countdown: Boolean = false,
    /** Server clock minus phone clock at the fetch; 0 while it was not told. */
    val clockSkewMillis: Long = 0,
    /** Time since boot at the fetch, to notice a clock moved by hand; 0 while unknown. */
    val fetchedElapsedMillis: Long = 0,
)

/** One calendar day as the server kept it: `studied`, `freeze`, `repair` or `none`. */
@Serializable
data class WidgetRecentDay(val date: String, val kind: String) {
    companion object {
        val KINDS = setOf("studied", "freeze", "repair", "none")
    }
}

/**
 * Whether the widget may speak for this learner, and nothing else.
 *
 * It never decides how the day is going: that is [WidgetVisualResolver], the
 * one engine that produces a [WidgetVisualState]. Keeping the two apart is
 * what stops an expired cache from being read as a mood.
 */
object WidgetStateResolver {
    fun resolve(session: WidgetSession, now: ZonedDateTime = ZonedDateTime.now()): WidgetAccess {
        val base = resolve(session.linked, session.snapshot, now)
        if (base != WidgetAccess.ACTIVE) return base
        val personal = WidgetPersonalContext.current(session, now)
        return when {
            personal?.phase == "unavailable" -> WidgetAccess.STALE
            personal?.action == "foundation" -> WidgetAccess.FOUNDATION
            else -> base
        }
    }
    fun resolve(
        linked: Boolean,
        snapshot: WidgetSnapshot?,
        now: ZonedDateTime = ZonedDateTime.now(),
    ): WidgetAccess {
        if (!linked) return WidgetAccess.UNLINKED
        if (snapshot == null) return WidgetAccess.STALE
        val age = now.toInstant().toEpochMilli() - snapshot.fetchedAtMillis
        if (age < 0 || age >= WidgetPolicy.STALE_AFTER_MILLIS ||
            snapshot.localDay != now.toLocalDate().toString() ||
            snapshot.zoneId != now.zone.id
        ) return WidgetAccess.STALE
        if (snapshot.foundationRequired) return WidgetAccess.FOUNDATION
        return WidgetAccess.ACTIVE
    }
}

@Serializable
data class AndroidWidgetEvent(
    val event_name: String,
    val event_id: String = java.util.UUID.randomUUID().toString(),
    /** Only for an opened Practice section; never sent for any other event. */
    val section: String? = null,
    val entry: String? = null,
)

@Serializable
data class WidgetSession(
    /**
     * A UUID this install made for itself on link. It guards late responses
     * from a previous account, and it is also the stable key the panda's
     * variant is hashed from — no account id is stored to get one.
     */
    val epoch: String = java.util.UUID.randomUUID().toString(),
    val linked: Boolean = false,
    val snapshot: WidgetSnapshot? = null,
    val reminderEnabled: Boolean = false,
    /** Phone preference, independent of temporary server/OS delivery eligibility. */
    val studyReminderChoice: Boolean? = null,
    val lastReminderDay: String? = null,
    val onboardingOffered: Boolean = false,
    val lastInstallPromptDay: String? = null,
    val events: List<AndroidWidgetEvent> = emptyList(),
    val contextBinding: String? = null,
    val contextRevision: Int = 0,
    val contextGeneratedMillis: Long = 0,
    val contextRequestGeneration: Long = 0,
    val serverStudyOnly: Boolean = false,
    val studyOperations: List<com.pomp.hskai.core.notify.SmartStudyOperation> = emptyList(),
    val pendingStudyPreference: StudyPreferenceIntent? = null,
    val studyPreferenceRevision: Int = 0,
) {
    val studyNotificationsEnabled: Boolean
        get() = pendingStudyPreference?.enabled ?: studyReminderChoice ?: true
}

/** Latest explicit phone intent; no token or account identifiers are persisted. */
@Serializable
data class StudyPreferenceIntent(
    val requestId: String = java.util.UUID.randomUUID().toString(),
    val enabled: Boolean,
    val previousEnabled: Boolean = false,
    val expectedRevision: Int? = null,
    val timezoneName: String? = null,
    val isDefault: Boolean = false,
    /** Frozen with the UUID, so pre-upgrade retries keep their original body. */
    val masterEnabled: Boolean? = null,
)
