package com.pomp.hskai.core.notify

import com.pomp.hskai.R
import com.pomp.hskai.core.auth.AuthRepository
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.data.api.SmartStudyPreferenceAck
import com.pomp.hskai.data.api.SmartStudyPreferencePatch
import com.pomp.hskai.data.api.SmartStudyPreferences
import com.pomp.hskai.widget.WidgetStore
import java.time.ZoneId
import java.util.UUID
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Durable phone choice; server acknowledgement separately controls delivery. */
internal class SmartPreferenceBridge(
    private val store: WidgetStore,
    private val session: suspend () -> ApiResult<AuthRepository.AuthenticatedSession>,
    private val commitCurrent: suspend (Long, suspend () -> Unit) -> Boolean,
    private val invalidate: suspend (Long) -> Unit,
    private val read: suspend (String) -> ApiResult<SmartStudyPreferences>,
    private val patch: suspend (String, SmartStudyPreferencePatch) -> ApiResult<SmartStudyPreferenceAck>,
    private val stopLocal: suspend () -> Unit,
    private val queueSync: (String) -> Unit = {},
    private val zone: () -> String = { LearnerZone.current().id },
    private val phoneZone: () -> String = { ZoneId.systemDefault().id },
) {
    private val mutex = Mutex()

    suspend fun setEnabled(enabled: Boolean, expectedEpoch: String? = null): ApiResult<Unit> {
        val local = store.read()
        if (!local.linked || expectedEpoch != null && expectedEpoch != local.epoch)
            return ApiResult.Failure(ApiError.SessionExpired)
        val intent = store.requestStudyPreference(local.epoch, enabled)
            ?: return ApiResult.Failure(ApiError.SessionExpired)
        if (!intent.enabled && store.read().epoch == local.epoch) stopLocal()
        queueSync(local.epoch)
        val result = sync(local.epoch, enabled)
        // The choice is already durable and queued. A temporary delivery refusal
        // must not turn the switch off or prevent a newer user action.
        return if (result is ApiResult.Failure && result.error is ApiError.SessionExpired) result
            else ApiResult.Success(Unit)
    }

    /** Owner default: one OS permission is enough, unless a saved user OFF exists. */
    suspend fun enableDefault(expectedEpoch: String, permissionGranted: Boolean) {
        val local = store.read()
        if (!permissionGranted || !local.linked || local.epoch != expectedEpoch ||
            local.studyReminderChoice != null || local.pendingStudyPreference != null) return
        // Read first so an existing account/device OFF survives an app upgrade.
        sync(expectedEpoch)
        val current = store.read()
        if (current.epoch == expectedEpoch &&
            store.requestStudyPreference(expectedEpoch, true, isDefault = true) != null) {
            queueSync(expectedEpoch)
            sync(expectedEpoch)
        }
    }

    suspend fun sync(expectedEpoch: String? = null, requestedEnabled: Boolean? = null): ApiResult<Unit> = mutex.withLock {
        val local = store.read()
        if (!local.linked || expectedEpoch != null && expectedEpoch != local.epoch)
            return@withLock if (requestedEnabled == null) ApiResult.Success(Unit) else ApiResult.Failure(ApiError.SessionExpired)
        val proof = when (val result = session()) {
            is ApiResult.Success -> result.value
            is ApiResult.Failure -> return@withLock result
        }
        val bearer = "Bearer ${proof.token}"
        suspend fun current(): Boolean {
            var same = false
            return commitCurrent(proof.generation) { same = store.read().epoch == local.epoch } && same
        }
        suspend fun failed(error: ApiError): ApiResult<Unit> {
            if (error is ApiError.SessionExpired) invalidate(proof.generation)
            return ApiResult.Failure(error)
        }
        suspend fun stopIfCurrent() {
            commitCurrent(proof.generation) {
                if (store.read().epoch == local.epoch && !store.read().reminderEnabled) stopLocal()
            }
        }
        suspend fun load(): ApiResult<SmartStudyPreferences> = read(bearer)
        fun confirmed(pref: SmartStudyPreferences): ApiResult<Unit> = when {
            requestedEnabled == true && pref.masterEnabled == false -> ApiResult.Failure(
                ApiError.Server("smart_master_off", R.string.smart_preferences_account_off))
            requestedEnabled != null && pref.channels?.android?.thisDeviceConsent !=
                if (requestedEnabled) "on" else "off" -> ApiResult.Failure(ApiError.Unknown)
            else -> ApiResult.Success(Unit)
        }
        // Rebase only definite CAS refusals. Unknown attempts retain the exact
        // original body. A newer account/device OFF wins over a stale ON.
        for (attempt in 0..1) {
            if (!current()) return@withLock ApiResult.Failure(ApiError.SessionExpired)
            val pref = when (val result = load()) {
                is ApiResult.Success -> result.value
                is ApiResult.Failure -> return@withLock failed(result.error)
            }
            if (!pref.valid()) return@withLock ApiResult.Failure(ApiError.Unknown)
            if (!current()) return@withLock ApiResult.Failure(ApiError.SessionExpired)
            val latest = store.read().pendingStudyPreference
            if (latest?.isDefault == true && (pref.masterEnabled == false ||
                pref.channels?.android?.thisDeviceConsent == "off")) {
                commitCurrent(proof.generation) {
                    store.finishStudyPreference(local.epoch, latest.requestId, false)
                    store.reconcileStudyPreference(local.epoch, pref.revision, false)
                }
                stopIfCurrent()
                return@withLock ApiResult.Success(Unit)
            }
            val observedZone = zone().takeIf { it in ZoneId.getAvailableZoneIds() }
            // Only two saved zones are replaced: the phone's own that proved wrong, and a fixed
            // one, which stood for want of a better (the Mini App treats it the same way).
            val renamed = observedZone != null && observedZone != pref.timezoneName &&
                (pref.timezoneName == phoneZone() ||
                    pref.timezoneName?.startsWith("Etc/GMT") == true && !observedZone.startsWith("Etc/"))
            if (latest == null && pref.timezoneName != null && !renamed) {
                commitCurrent(proof.generation) {
                    store.reconcileStudyPreference(local.epoch, pref.revision, pref.phoneEnabled())
                }
                stopIfCurrent()
                return@withLock confirmed(pref)
            }
            val frozen = latest?.let {
                store.freezeStudyPreference(local.epoch, it.requestId, pref.revision,
                    observedZone.takeIf { pref.timezoneName == null || renamed })
            }
            if (latest != null && frozen == null) return@withLock ApiResult.Success(Unit)
            if (frozen == null && observedZone == null) return@withLock ApiResult.Success(Unit)
            val body = if (frozen != null) SmartStudyPreferencePatch(frozen.requestId,
                frozen.expectedRevision!!, frozen.enabled, frozen.timezoneName,
                masterEnabled = frozen.masterEnabled)
                else SmartStudyPreferencePatch(UUID.randomUUID().toString(), pref.revision, timezoneName = observedZone)
            if (!current()) return@withLock ApiResult.Failure(ApiError.SessionExpired)
            when (val result = patch(bearer, body)) {
                is ApiResult.Failure -> {
                    if ((result.error as? ApiError.Server)?.code == "smart_revision_conflict") {
                        if (frozen?.enabled == true) {
                            val fresh = load()
                            if (fresh is ApiResult.Success && fresh.value.valid()) {
                                val off = fresh.value.masterEnabled == false ||
                                    fresh.value.channels?.android?.thisDeviceConsent == "off"
                                commitCurrent(proof.generation) {
                                    if (off) {
                                        store.finishStudyPreference(local.epoch, frozen.requestId, false)
                                        store.reconcileStudyPreference(local.epoch, fresh.value.revision, false)
                                    } else store.rebaseStudyPreference(local.epoch, frozen.requestId)
                                }
                                if (!off && attempt == 0) continue
                            }
                            stopIfCurrent()
                            return@withLock failed(result.error)
                        }
                        if (frozen != null) commitCurrent(proof.generation) {
                            store.rebaseStudyPreference(local.epoch, frozen.requestId)
                        }
                        if (attempt == 0) continue
                    }
                    return@withLock failed(result.error)
                }
                is ApiResult.Success -> {
                    val ack = result.value
                    if (!ack.ok || ack.dispatchAllowed || ack.requestId != body.requestId ||
                        ack.appliedRevision != body.expectedRevision + 1)
                        return@withLock ApiResult.Failure(ApiError.Unknown)
                    if (!current()) return@withLock ApiResult.Failure(ApiError.SessionExpired)
                    if (frozen != null) commitCurrent(proof.generation) {
                        store.finishStudyPreference(local.epoch, frozen.requestId, frozen.enabled)
                        store.reconcileStudyPreference(local.epoch, ack.appliedRevision, null)
                    }
                    // Fetch fresh effective state: a concurrent global OFF wins
                    // even when the original command has an immutable ACK.
                    var finalState: SmartStudyPreferences? = null
                    when (val fresh = load()) {
                        is ApiResult.Success -> if (fresh.value.valid()) {
                            commitCurrent(proof.generation) {
                                store.reconcileStudyPreference(local.epoch, fresh.value.revision, fresh.value.phoneEnabled())
                                finalState = fresh.value
                            }
                        }
                        is ApiResult.Failure -> if (fresh.error is ApiError.SessionExpired) return@withLock failed(fresh.error)
                    }
                    stopIfCurrent()
                    return@withLock finalState?.let(::confirmed) ?: ApiResult.Success(Unit)
                }
            }
        }
        ApiResult.Failure(ApiError.Unknown)
    }
}
