package com.pomp.hskai.feature.subscription

import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.diagnostics.DiagTags
import com.pomp.hskai.core.network.apiCall
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.Serializable
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Headers
import retrofit2.http.POST

@Serializable
data class LavaContext(val mode: String = "subscription", val origin: String = "")
@Serializable
data class LavaStart(val plan_type: String, val email: String, val mode: String, val language: String, val currency: String? = null,
    val attempt_id: String? = null, val ui_source: String? = null)
@Serializable
data class LavaId(val checkout_id: Int)
@Serializable
data class ExitAction(val action: String, val source: String? = null)
@Serializable
data class LavaPlan(val plan_type: String = "", val months: Int = 0, val days: Int = 0,
    val amount: String? = null, val currency: String = "", val base_amount: String? = null, val discount_percent: Int? = null)
@Serializable
data class LavaSubscription(val status: String = "", val auto_renew: Boolean = false, val pro_until: String? = null)
@Serializable
data class LavaBlock(val mode: String = "manual_only", val plans: List<LavaPlan> = emptyList(),
    val blocked_reason: String? = null, val subscription: LavaSubscription? = null, val email: String? = null,
    val pending_checkout_id: Int? = null, val currency: String = "",
    val plans_by_currency: Map<String, List<LavaPlan>> = emptyMap())
@Serializable
data class LavaOverview(val ok: Boolean = false, val lava: LavaBlock? = null, val provider_entry_id: Int? = null,
    val pro_analytics_version: Int = 0)
@Serializable
data class LavaReply(val ok: Boolean = false, val checkout_id: Int = 0, val payment_url: String? = null,
    val status: String = "", val pro_until: String? = null, val error: String? = null)
@Serializable
data class ExitReply(val ok: Boolean = false, val available: Boolean = false, val accepted: Boolean = false,
    val percent: Int = 0, val expires_at: String? = null)

/** This transport and its consumers are compiled only into Direct. Headers are capability declarations, not identity. */
interface AndroidLavaApi {
    @Headers("X-HSK-Android-Channel: direct", "X-HSK-Lava-Capability: 1")
    @POST("api/v3/android/subscription/lava/overview")
    suspend fun providerOverview(@retrofit2.http.Header("Authorization") auth: String, @Body body: LavaContext): Response<LavaOverview>
    @Headers("X-HSK-Android-Channel: direct", "X-HSK-Lava-Capability: 1")
    @POST("api/v3/android/subscription/lava/start")
    suspend fun start(@retrofit2.http.Header("Authorization") auth: String, @Body body: LavaStart): Response<LavaReply>
    @Headers("X-HSK-Android-Channel: direct", "X-HSK-Lava-Capability: 1")
    @POST("api/v3/android/subscription/lava/status")
    suspend fun status(@retrofit2.http.Header("Authorization") auth: String, @Body body: LavaId): Response<LavaReply>
    @Headers("X-HSK-Android-Channel: direct", "X-HSK-Lava-Capability: 1")
    @POST("api/v3/android/subscription/lava/cancel")
    suspend fun cancel(@retrofit2.http.Header("Authorization") auth: String, @Body body: Map<String, String>): Response<LavaReply>
    @Headers("X-HSK-Android-Channel: direct", "X-HSK-Lava-Capability: 1")
    @POST("api/v3/android/subscription/lava/exit-offer")
    suspend fun exitOffer(@retrofit2.http.Header("Authorization") auth: String, @Body body: ExitAction): Response<ExitReply>
}

class LavaCheckoutRepository(private val api: AndroidLavaApi,
    private val token: suspend () -> ApiResult<String>, private val expired: suspend () -> Unit = {}, private val origin: String = "") {
    private suspend fun <T : Any> call(block: suspend (String) -> Response<T>): ApiResult<T> {
        val auth = when (val value = token()) {
            is ApiResult.Failure -> return value
            is ApiResult.Success -> value.value
        }
        val result = withTimeoutOrNull(20_000) { apiCall(DiagTags.PAYMENT, auth) { block("Bearer $auth") } } ?: ApiResult.Failure(ApiError.Timeout)
        if (result is ApiResult.Failure && result.error is ApiError.SessionExpired) expired()
        return result
    }
    suspend fun providerOverview(mode: String) = call { api.providerOverview(it, LavaContext(mode, origin)) }
    suspend fun start(plan: String, email: String, mode: String, language: String, currency: String? = null,
        telemetry: ProCheckoutTelemetry? = null) =
        call { bearer ->
            val attribution = telemetry?.takeIf { it.ownsSession(bearer.removePrefix("Bearer ")) }
            api.start(bearer, LavaStart(plan, email, mode, language, currency, attribution?.attemptId, attribution?.source))
        }
    suspend fun status(id: Int) = call { api.status(it, LavaId(id)) }
    suspend fun cancel() = call { api.cancel(it, emptyMap()) }
    /** The server gives the 20% offer only to a learner who stopped at a limit, so it hears where. */
    suspend fun exitOffer(action: String) = call { api.exitOffer(it, ExitAction(action, origin.takeIf(String::isNotBlank))) }
}
