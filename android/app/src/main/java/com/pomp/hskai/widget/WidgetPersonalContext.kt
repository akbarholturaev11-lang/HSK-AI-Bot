package com.pomp.hskai.widget

import com.pomp.hskai.core.time.sameClock
import com.pomp.hskai.core.time.serverInstant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime
import java.util.UUID
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.*

/** The shared v1 passive allowlist. It contains no identity, bearer or grant. */
@Serializable
data class WidgetPersonalContext(
    val version: Int,
    @SerialName("policy_version") val policyVersion: String,
    val binding: String,
    @SerialName("request_epoch") val requestEpoch: String,
    val revision: Int,
    @SerialName("generated_at") val generatedAt: String,
    @SerialName("valid_until") val validUntil: String,
    val level: String,
    val track: String,
    @SerialName("local_day") val localDay: String?,
    @SerialName("timezone_name") val timezoneName: String?,
    @SerialName("completed_parts") val completedParts: Int?,
    @SerialName("total_parts") val totalParts: Int?,
    @SerialName("verified_today_xp") val verifiedTodayXp: Int?,
    @SerialName("goal_xp") val goalXp: Int?,
    @SerialName("goal_state") val goalState: String,
    @SerialName("plan_completed") val planCompleted: Boolean?,
    @SerialName("time_local") val timeLocal: String?,
    @SerialName("time_source") val timeSource: String,
    @SerialName("time_reason") val timeReason: String,
    val phase: String,
    val reason: String,
    val action: String,
    @SerialName("lesson_order") val lessonOrder: Int?,
    @SerialName("coverage_limits") val coverageLimits: List<String>,
    @SerialName("calibration_version") val calibrationVersion: String?,
    @SerialName("dispatch_allowed") val dispatchAllowed: Boolean,
    @SerialName("action_requires_authorization") val actionRequiresAuthorization: Boolean,
    @SerialName("last_observed_study_at") val lastObservedStudyAt: String? = null,
) {
    val generatedMillis: Long get() = serverInstant(generatedAt).toEpochMilli()

    fun current(snapshot: WidgetSnapshot, epoch: String, now: ZonedDateTime): Boolean =
        requestEpoch == epoch && level == snapshot.level &&
            snapshot.zoneId == now.zone.id && snapshot.localDay == now.toLocalDate().toString() &&
            (timezoneName == null || sameClock(timezoneName, now.zone, now.toInstant()) && localDay == snapshot.localDay) &&
            !now.toInstant().isBefore(serverInstant(generatedAt)) &&
            now.toInstant().isBefore(serverInstant(validUntil))

    /**
     * The phase at [now]. The server's own word holds until [validUntil], which
     * is its access proof or the next boundary of the day. The facts under it
     * stay true until midnight: the study time, the rest, today's result. So
     * after that moment they answer by the same rule, and an evening never
     * turns calm because a proof ran out.
     */
    fun phaseAt(now: ZonedDateTime, rest: WidgetRest?): String {
        if (now.toInstant().isBefore(serverInstant(validUntil))) return phase
        val study = timeLocal?.let(LocalTime::parse)
        return when {
            phase == "completed" || phase == "neutral" -> phase
            phase == "unavailable" -> "neutral"
            // An older server does not tell the rest, so its last word stands.
            rest == null && phase !in STUDY_PHASES -> phase
            else -> rest?.phase(now, study) ?: when {
                study == null -> "neutral"
                now.toLocalTime() < study -> "before_study"
                else -> "study_time_reached"
            }
        }
    }

    companion object {
        private val json = Json { ignoreUnknownKeys = false }
        private val keys = setOf("version", "policy_version", "binding", "request_epoch", "revision",
            "generated_at", "valid_until", "level", "track", "local_day", "timezone_name",
            "completed_parts", "total_parts", "verified_today_xp", "goal_xp", "goal_state",
            "plan_completed", "time_local", "time_source", "time_reason", "phase", "reason",
            "action", "lesson_order", "coverage_limits", "calibration_version", "dispatch_allowed",
            "action_requires_authorization")

        /** Malformed personalization never breaks decoding the older linked session. */
        fun parse(raw: JsonElement?): WidgetPersonalContext? = runCatching {
            val obj = raw as? JsonObject ?: error("Missing context")
            val protocol = (obj["version"] as? JsonPrimitive)?.intOrNull
            require(protocol in setOf(1, 2))
            require(obj.keys == if (protocol == 2) keys + "last_observed_study_at" else keys)
            for (key in listOf("policy_version", "binding", "request_epoch", "generated_at", "valid_until",
                "level", "track", "local_day", "timezone_name", "goal_state", "time_local", "time_source",
                "time_reason", "phase", "reason", "action", "calibration_version")) {
                val value = obj.getValue(key)
                if (value != JsonNull) require(value is JsonPrimitive && value.isString)
            }
            require(obj["coverage_limits"] is JsonArray && (obj.getValue("coverage_limits") as JsonArray)
                .all { it is JsonPrimitive && it.isString })
            if (protocol == 2) {
                val observed = obj.getValue("last_observed_study_at")
                require(observed == JsonNull || observed is JsonPrimitive && observed.isString)
            }
            for (key in listOf("version", "revision", "completed_parts", "total_parts",
                "verified_today_xp", "goal_xp", "lesson_order")) {
                val value = obj.getValue(key)
                if (value != JsonNull) require(value is JsonPrimitive && !value.isString && value.intOrNull != null)
            }
            for (key in listOf("plan_completed", "dispatch_allowed", "action_requires_authorization")) {
                val value = obj.getValue(key)
                if (value != JsonNull) require(value is JsonPrimitive && !value.isString && value.booleanOrNull != null)
            }
            val c = json.decodeFromJsonElement(serializer(), obj)
            require(c.policyVersion == "smart-widget-context-v${c.version}")
            require(!c.dispatchAllowed && c.actionRequiresAuthorization)
            require(c.binding.matches(Regex("[0-9a-f]{64}")))
            require(UUID.fromString(c.requestEpoch).toString() == c.requestEpoch && c.revision >= 0)
            require(c.level.matches(Regex("n?hsk[1-4]")))
            require(c.track == if (c.level.startsWith("n")) "hsk30" else "hsk20")
            val generated = serverInstant(c.generatedAt)
            val until = serverInstant(c.validUntil)
            require(generated < until)
            c.lastObservedStudyAt?.let { require(serverInstant(it) <= generated) }
            require((c.localDay == null) == (c.timezoneName == null))
            if (c.localDay != null) {
                require(c.timezoneName in ZoneId.getAvailableZoneIds())
                val zone = ZoneId.of(c.timezoneName)
                val day = LocalDate.parse(c.localDay)
                require(day.toString() == c.localDay && generated.atZone(zone).toLocalDate() == day)
                require(until <= day.plusDays(1).atStartOfDay(zone).toInstant())
            } else require(c.verifiedTodayXp == null && c.planCompleted == null &&
                c.goalState == "unknown" && c.phase in setOf("neutral", "unavailable"))
            require((c.completedParts == null) == (c.totalParts == null))
            require(c.completedParts == null || c.completedParts >= 0 && c.totalParts!! > 0 && c.completedParts <= c.totalParts)
            require(c.verifiedTodayXp == null || c.verifiedTodayXp >= 0)
            require(c.goalXp == null || c.goalXp > 0)
            require(c.goalState in setOf("met", "not_proven", "unknown"))
            require(c.timeSource in setOf("manual", "saved", "habit", "unknown"))
            require((c.timeLocal == null) == (c.timeSource == "unknown"))
            if (c.timeLocal != null) {
                require(c.timeLocal.matches(Regex("[0-9]{2}:[0-9]{2}")))
                LocalTime.parse(c.timeLocal)
            }
            require(c.phase in setOf("neutral", "before_study", "study_time_reached", "completed", "paused", "quiet", "unavailable"))
            require(c.action in setOf("course", "continue", "foundation", "none"))
            if (c.action == "continue") require(c.completedParts != null && c.totalParts != null && c.lessonOrder != null &&
                c.lessonOrder == c.completedParts + 1 && c.lessonOrder <= c.totalParts && c.phase != "unavailable")
            else require(c.lessonOrder == null)
            if (c.phase in setOf("before_study", "study_time_reached")) require(c.timeLocal != null)
            if (c.goalState == "met") require(c.goalXp != null && c.verifiedTodayXp != null && c.verifiedTodayXp >= c.goalXp)
            if (c.phase == "completed") require(c.goalState == "met" || c.planCompleted == true ||
                c.totalParts != null && c.completedParts == c.totalParts)
            c
        }.getOrNull()

        /** What this link was told about the snapshot's own day, whatever became of the access proof. */
        fun known(session: WidgetSession): WidgetPersonalContext? {
            if (!session.linked) return null
            val snapshot = session.snapshot ?: return null
            val c = parse(snapshot.personalContext) ?: return null
            return c.takeIf { session.contextBinding == it.binding && it.revision >= session.contextRevision &&
                it.generatedMillis >= session.contextGeneratedMillis && it.requestEpoch == session.epoch &&
                it.level == snapshot.level &&
                (it.timezoneName == null || it.localDay == snapshot.localDay && runCatching {
                    sameClock(it.timezoneName, ZoneId.of(snapshot.zoneId), serverInstant(it.generatedAt)) }.getOrDefault(false)) }
        }

        /** The same, while that day lasts for the learner. It opens nothing: every tap asks the server again. */
        fun today(session: WidgetSession, now: ZonedDateTime): WidgetPersonalContext? = known(session)?.takeIf {
            session.snapshot?.localDay == now.toLocalDate().toString() && session.snapshot.zoneId == now.zone.id &&
                !now.toInstant().isBefore(serverInstant(it.generatedAt))
        }
    }
}
