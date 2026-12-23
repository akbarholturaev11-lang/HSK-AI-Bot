@file:OptIn(kotlinx.serialization.ExperimentalSerializationApi::class)
@file:kotlinx.serialization.UseSerializers(StrictStudyBoolean::class, StrictStudyInt::class)

package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.EncodeDefault
import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerializationException
import kotlinx.serialization.descriptors.*
import kotlinx.serialization.encoding.*
import kotlinx.serialization.json.*
import retrofit2.Response
import retrofit2.http.*

/** Default JSON decoding accepts quoted booleans/numbers; authority requires exact types. */
internal object StrictStudyBoolean : KSerializer<Boolean> {
    override val descriptor = PrimitiveSerialDescriptor("StrictStudyBoolean", PrimitiveKind.BOOLEAN)
    override fun serialize(encoder: Encoder, value: Boolean) = encoder.encodeBoolean(value)
    override fun deserialize(decoder: Decoder): Boolean {
        val value = (decoder as JsonDecoder).decodeJsonElement() as? JsonPrimitive
        if (value == null || value.isString || value.content !in setOf("true", "false"))
            throw SerializationException("Invalid study boolean")
        return value.content == "true"
    }
}
internal object StrictStudyInt : KSerializer<Int> {
    override val descriptor = PrimitiveSerialDescriptor("StrictStudyInt", PrimitiveKind.INT)
    override fun serialize(encoder: Encoder, value: Int) = encoder.encodeInt(value)
    override fun deserialize(decoder: Decoder): Int {
        val value = (decoder as JsonDecoder).decodeJsonElement() as? JsonPrimitive
        if (value == null || value.isString) throw SerializationException("Invalid study integer")
        return value.content.toIntOrNull() ?: throw SerializationException("Invalid study integer")
    }
}

/** Study authority is separate from account-notice ACKs and ordinary widget data. */
interface AndroidSmartReminderApi {
    @GET("api/v3/android/smart-reminder/preferences")
    suspend fun preferences(@Header("Authorization") bearer: String): Response<SmartStudyPreferences>
    @PATCH("api/v3/android/smart-reminder/preferences")
    suspend fun preferences(@Header("Authorization") bearer: String,
        @Body body: SmartStudyPreferencePatch): Response<SmartStudyPreferenceAck>
    @GET("api/v3/android/smart-reminder/mode")
    suspend fun mode(@Header("Authorization") bearer: String): Response<SmartStudyMode>
    @GET("api/v3/android/smart-reminder/capability")
    suspend fun capability(@Header("Authorization") bearer: String): Response<SmartStudyCapability>
    @PATCH("api/v3/android/smart-reminder/capability")
    suspend fun observe(@Header("Authorization") bearer: String, @Body body: SmartStudyObservation): Response<SmartStudyCapability>
    @GET("api/v3/android/smart-reminder/due")
    suspend fun due(@Header("Authorization") bearer: String): Response<SmartStudyDue>
    @POST("api/v3/android/smart-reminder/jobs/{job}/claim")
    suspend fun claim(@Header("Authorization") bearer: String, @Path("job") job: String, @Body body: SmartStudyClaim): Response<SmartStudyGrant>
    @POST("api/v3/android/smart-reminder/jobs/{job}/open")
    suspend fun opened(@Header("Authorization") bearer: String, @Path("job") job: String, @Body body: SmartStudyOpen): Response<SmartStudyOpenAck>
    @POST("api/v3/android/smart-reminder/jobs/{job}/receipt")
    suspend fun receipt(@Header("Authorization") bearer: String, @Path("job") job: String, @Body body: SmartStudyReceipt): Response<SmartStudyReceiptAck>
}

@Serializable data class SmartStudyPreferences(
    val ok: Boolean = false,
    val revision: Int = -1,
    @SerialName("master_enabled") val masterEnabled: Boolean? = null,
    @SerialName("time_mode") val timeMode: String = "",
    @SerialName("timezone_name") val timezoneName: String? = null,
    val channels: SmartStudyPreferenceChannels? = null,
) {
    fun valid(): Boolean = ok && revision in 0 until Int.MAX_VALUE && timeMode in setOf("auto", "manual_locked") &&
        (timeMode != "manual_locked" || timezoneName != null) &&
        (timezoneName == null || timezoneName in java.time.ZoneId.getAvailableZoneIds()) &&
        channels?.android?.thisDeviceConsent in setOf("on", "off", "unknown")

    fun phoneEnabled(): Boolean? = when {
        masterEnabled == false -> false
        channels?.android?.thisDeviceConsent == "on" -> true
        channels?.android?.thisDeviceConsent == "off" -> false
        else -> null // A legacy local mirror is neither new consent nor an OFF.
    }
}
@Serializable data class SmartStudyPreferenceChannels(val android: SmartStudyPhonePreference? = null)
@Serializable data class SmartStudyPhonePreference(
    @SerialName("this_device_consent") val thisDeviceConsent: String = "",
)
@Serializable data class SmartStudyPreferencePatch(
    @SerialName("request_id") val requestId: String,
    @SerialName("expected_revision") val expectedRevision: Int,
    @EncodeDefault(EncodeDefault.Mode.NEVER)
    @SerialName("study_enabled") val studyEnabled: Boolean? = null,
    @EncodeDefault(EncodeDefault.Mode.NEVER)
    @SerialName("timezone_name") val timezoneName: String? = null,
    @EncodeDefault(EncodeDefault.Mode.NEVER)
    @SerialName("master_enabled") val masterEnabled: Boolean? = null,
)
@Serializable data class SmartStudyPreferenceAck(
    val ok: Boolean = false,
    @SerialName("request_id") val requestId: String = "",
    @SerialName("applied_revision") val appliedRevision: Int = -1,
    @SerialName("dispatch_allowed") val dispatchAllowed: Boolean = true,
)

@Serializable data class SmartStudyMode(
    val ok: Boolean = false, val version: Int = 0,
    @SerialName("dispatch_allowed") val dispatchAllowed: Boolean = false,
    @SerialName("server_claim_required") val serverClaimRequired: Boolean? = null,
)
@Serializable data class SmartStudyCapability(
    val ok: Boolean = false, val version: Int = 0, val generation: Int = -1,
    @SerialName("protocol_version") val protocolVersion: Int = 0,
    @SerialName("autonomous_study_disabled") val autonomousDisabled: Boolean? = null,
    @SerialName("study_notifications_allowed") val notificationsAllowed: Boolean? = null,
    val fresh: Boolean = false,
)
@Serializable data class SmartStudyObservation(
    @SerialName("expected_generation") val expectedGeneration: Int,
    @EncodeDefault @SerialName("protocol_version") val protocolVersion: Int = 1,
    @EncodeDefault @SerialName("autonomous_study_disabled") val autonomousDisabled: Boolean = true,
    @SerialName("study_notifications_allowed") val notificationsAllowed: Boolean,
)
@Serializable data class SmartStudyDue(
    val ok: Boolean = false, val version: Int = 0,
    @SerialName("dispatch_allowed") val dispatchAllowed: Boolean = false,
    @SerialName("job_id") val jobId: String? = null,
    @SerialName("preference_revision") val preferenceRevision: Int = -1,
    @SerialName("grant_epoch") val grantEpoch: Int = -1,
    @SerialName("capability_generation") val capabilityGeneration: Int = -1,
    /** The learner's day this job belongs to, by the server's clock; older servers omit it. */
    @SerialName("local_day") val localDay: String? = null,
)
@Serializable data class SmartStudyClaim(
    @EncodeDefault val version: Int = 1,
    @SerialName("request_id") val requestId: String,
    @SerialName("local_epoch") val localEpoch: String,
    @SerialName("capability_generation") val capabilityGeneration: Int,
    @SerialName("preference_revision") val preferenceRevision: Int,
    @SerialName("grant_epoch") val grantEpoch: Int,
    /** D36: this build opens Practice from a `review` reminder. */
    @EncodeDefault @SerialName("practice_target") val practiceTarget: Boolean = true,
)
@Serializable data class SmartStudyGrant(
    val ok: Boolean = false, val version: Int = 0,
    @SerialName("dispatch_allowed") val dispatchAllowed: Boolean = false,
    @SerialName("job_id") val jobId: String? = null,
    @SerialName("grant_id") val grantId: String? = null,
    @SerialName("local_epoch") val localEpoch: String? = null,
    @SerialName("issued_at") val issuedAt: String? = null,
    @SerialName("expires_at") val expiresAt: String? = null,
    @SerialName("preference_revision") val preferenceRevision: Int = -1,
    @SerialName("grant_epoch") val grantEpoch: Int = -1,
    @SerialName("capability_generation") val capabilityGeneration: Int = -1,
    @SerialName("local_day") val localDay: String? = null,
    @SerialName("timezone_name") val timezoneName: String? = null,
    @SerialName("course_key") val courseKey: String? = null,
    @SerialName("lesson_order") val lessonOrder: Int? = null,
    @SerialName("open_proof") val openProof: String? = null,
    /** Server-rendered copy (D33); older backends omit it. */
    val message: SmartStudyMessage? = null,
)
@Serializable data class SmartStudyMessage(
    val situation: String? = null,
    @SerialName("content_key") val contentKey: String? = null,
    val title: String = "",
    val body: String = "",
    /** The streak ends tonight and the server opens the running clock for this learner. */
    val countdown: Boolean = false,
    val streak: Int = 0,
) {
    /** Blank or oversized copy keeps the app's own reminder text. */
    fun usable(): Boolean = title.isNotBlank() && body.isNotBlank() &&
        title.length <= MAX_TITLE && body.length <= MAX_BODY

    /** The worried panda while a streak or a break is at stake. */
    fun worried(): Boolean = situation in setOf("streak", "comeback", "long_break")

    /** D36: due words await review; the notification opens Practice. */
    fun opensPractice(): Boolean = situation == "review"

    private companion object {
        const val MAX_TITLE = 120
        const val MAX_BODY = 1000
    }
}
@Serializable data class SmartStudyReceipt(
    @EncodeDefault val version: Int = 1,
    @SerialName("grant_id") val grantId: String,
    @SerialName("receipt_id") val receiptId: String,
    @SerialName("local_epoch") val localEpoch: String,
    val outcome: String,
)
@Serializable data class SmartStudyReceiptAck(val ok: Boolean = false, val version: Int = 0)

@Serializable data class SmartStudyOpen(
    @EncodeDefault val version: Int = 1,
    val proof: String,
)
@Serializable data class SmartStudyOpenAck(val ok: Boolean = false, val version: Int = 0)
