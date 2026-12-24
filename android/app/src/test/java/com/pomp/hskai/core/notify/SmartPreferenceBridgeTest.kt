package com.pomp.hskai.core.notify

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.*
import com.pomp.hskai.core.auth.AuthRepository
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.*
import com.pomp.hskai.widget.WidgetStore
import com.pomp.hskai.widget.StudyPreferenceIntent
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.*
import org.junit.Test

private class SettingPrefs : DataStore<Preferences> {
    override val data = MutableStateFlow(emptyPreferences())
    override suspend fun updateData(transform: suspend (Preferences) -> Preferences): Preferences =
        transform(data.value).also { data.value = it }
}

class SmartPreferenceBridgeTest {
    private class Fixture {
        val disk = SettingPrefs()
        var store = WidgetStore(disk)
        var generation = 1L
        var online = true
        var readError: ApiError? = null
        var lostAck = false
        var stops = 0
        var queued = 0
        var reads = 0
        var pref = SmartStudyPreferences(true, 0, null, "auto", null,
            SmartStudyPreferenceChannels(SmartStudyPhonePreference("unknown")))
        val bodies = mutableListOf<SmartStudyPreferencePatch>()
        val receipts = mutableMapOf<String, Pair<SmartStudyPreferencePatch, SmartStudyPreferenceAck>>()
        var beforePatch: suspend (SmartStudyPreferencePatch) -> Unit = {}
        suspend fun setup() { store.linked() }
        fun bridge() = SmartPreferenceBridge(store,
            session = { ApiResult.Success(AuthRepository.AuthenticatedSession("synthetic", generation)) },
            commitCurrent = { gen, action -> if (gen == generation) { action(); true } else false },
            invalidate = { if (it == generation) { generation++; store.clear() } },
            read = {
                reads++
                readError?.let { ApiResult.Failure(it) } ?: if (online) ApiResult.Success(pref) else ApiResult.Failure(ApiError.Offline)
            },
            patch = { _, body ->
                bodies += body
                beforePatch(body)
                val old = receipts[body.requestId]
                if (old != null) {
                    assertEquals(old.first, body)
                    ApiResult.Success(old.second)
                } else if (body.expectedRevision != pref.revision) {
                    ApiResult.Failure(ApiError.fromCode("smart_revision_conflict"))
                } else {
                    pref = pref.copy(revision = pref.revision + 1,
                        timezoneName = body.timezoneName ?: pref.timezoneName,
                        masterEnabled = body.masterEnabled ?: pref.masterEnabled,
                        channels = body.studyEnabled?.let { SmartStudyPreferenceChannels(
                            SmartStudyPhonePreference(if (it) "on" else "off")) } ?: pref.channels)
                    val ack = SmartStudyPreferenceAck(true, body.requestId, pref.revision, false)
                    receipts[body.requestId] = body to ack
                    if (lostAck) ApiResult.Failure(ApiError.Timeout) else ApiResult.Success(ack)
                }
            },
            stopLocal = { stops++ }, queueSync = { queued++ }, zone = { zone }, phoneZone = { phoneZone })
        var zone = "Asia/Tashkent"
        var phoneZone = "Asia/Tashkent"
    }

    /** OpenSpec `learner-zone`. */
    @Test fun `the account's zone follows a phone that proved wrong and leaves any other alone`() = runTest {
        suspend fun saved(account: String?, learner: String, phone: String): Pair<String?, Int> {
            val f = Fixture(); f.setup()
            f.pref = f.pref.copy(timezoneName = account); f.zone = learner; f.phoneZone = phone
            f.bridge().sync()
            return f.pref.timezoneName to f.bodies.size
        }
        // Moscow was saved from this very phone, and its screen shows Tashkent.
        assertEquals("Etc/GMT-5" to 1, saved("Europe/Moscow", "Etc/GMT-5", "Europe/Moscow"))
        assertEquals("Etc/GMT-5" to 1, saved(null, "Etc/GMT-5", "Europe/Moscow"))
        // Set right since, so the fixed zone gives way to the real one.
        assertEquals("Asia/Tashkent" to 1, saved("Etc/GMT-5", "Asia/Tashkent", "Asia/Tashkent"))
        // A zone saved elsewhere is not this phone's to change.
        assertEquals("Asia/Tashkent" to 0, saved("Asia/Tashkent", "Etc/GMT-5", "Europe/Moscow"))
        assertEquals("Asia/Tashkent" to 0, saved("Asia/Tashkent", "Europe/Moscow", "Europe/Moscow"))
        assertEquals("Etc/GMT-5" to 0, saved("Etc/GMT-5", "Etc/GMT-5", "Europe/Moscow"))
    }

    @Test fun `deletion refusal preserves durable ON and retries after restart`() = runTest {
        val f = Fixture(); f.setup()
        f.readError = ApiError.fromCode("smart_account_deletion_pending")
        assertTrue(f.bridge().setEnabled(true) is ApiResult.Success)
        assertTrue(f.store.read().studyNotificationsEnabled)
        assertNotNull(f.store.read().pendingStudyPreference)
        assertFalse(f.store.read().reminderEnabled) // Still no delivery grant.
        f.store = WidgetStore(f.disk)
        assertTrue(f.store.read().studyNotificationsEnabled)
        f.readError = null
        f.bridge().sync()
        assertTrue(f.store.read().reminderEnabled)
        assertNull(f.store.read().pendingStudyPreference)
        f.bridge().setEnabled(false)
        assertFalse(f.store.read().studyNotificationsEnabled)
    }

    @Test fun `OS permission enables default once and explicit OFF survives restart`() = runTest {
        val f = Fixture(); f.setup(); val epoch = f.store.read().epoch
        assertTrue(f.store.read().studyNotificationsEnabled)
        f.bridge().enableDefault(epoch, false)
        assertTrue(f.bodies.isEmpty())
        f.bridge().enableDefault(epoch, true)
        assertTrue(f.store.read().reminderEnabled)
        val count = f.bodies.size
        f.bridge().enableDefault(epoch, true)
        assertEquals(count, f.bodies.size)
        f.bridge().setEnabled(false)
        f.store = WidgetStore(f.disk)
        f.bridge().enableDefault(epoch, true)
        assertFalse(f.store.read().studyNotificationsEnabled)
        assertEquals("off", f.pref.channels!!.android!!.thisDeviceConsent)
    }

    @Test fun `offline default cannot override saved account OFF on reconnect`() = runTest {
        val f = Fixture(); f.setup(); val epoch = f.store.read().epoch
        f.online = false
        f.bridge().enableDefault(epoch, true)
        assertTrue(f.store.read().studyNotificationsEnabled)
        f.online = true; f.pref = f.pref.copy(masterEnabled = false)
        f.bridge().sync(epoch)
        assertFalse(f.store.read().studyNotificationsEnabled)
        assertTrue(f.bodies.isEmpty())
    }

    @Test fun `account OFF by user on another client is respected and phone can reenable`() = runTest {
        val f = Fixture(); f.setup()
        f.bridge().setEnabled(true)
        f.pref = f.pref.copy(revision = f.pref.revision + 1, masterEnabled = false)
        f.bridge().sync()
        assertFalse(f.store.read().studyNotificationsEnabled)
        assertFalse(f.store.read().reminderEnabled)
        f.bridge().setEnabled(true)
        assertTrue(f.pref.masterEnabled == true)
        assertTrue(f.store.read().reminderEnabled)
    }

    @Test fun `unrelated revision conflict does not discard selected ON`() = runTest {
        val f = Fixture(); f.setup()
        f.beforePatch = { if (f.bodies.size == 1) f.pref = f.pref.copy(revision = 3) }
        f.bridge().setEnabled(true)
        assertEquals(2, f.bodies.size)
        assertNotEquals(f.bodies[0].requestId, f.bodies[1].requestId)
        assertTrue(f.store.read().studyNotificationsEnabled)
        assertTrue(f.store.read().reminderEnabled)
        assertNull(f.store.read().pendingStudyPreference)
    }

    @Test fun `pre upgrade frozen request keeps original UUID and body`() = runTest {
        val f = Fixture(); f.setup()
        val old = StudyPreferenceIntent(requestId = "00000000-0000-4000-8000-000000000001",
            enabled = true, expectedRevision = 0, timezoneName = "Asia/Tashkent")
        val saved = Json.encodeToString(f.store.read().copy(pendingStudyPreference = old))
        f.disk.updateData { it.toMutablePreferences().apply { this[stringPreferencesKey("session_v1")] = saved } }
        f.store = WidgetStore(f.disk)
        f.bridge().sync()
        assertEquals(old.requestId, f.bodies.single().requestId)
        assertNull(f.bodies.single().masterEnabled)
        assertFalse(Json.encodeToString(f.bodies.single()).contains("master_enabled"))
    }

    @Test fun `offline ON stays selected without inventing delivery acknowledgement`() = runTest {
        val f = Fixture(); f.setup(); f.online = false
        assertTrue(f.bridge().setEnabled(true) is ApiResult.Success)
        f.store = WidgetStore(f.disk)
        assertTrue(f.store.read().studyNotificationsEnabled)
        assertFalse(f.store.read().reminderEnabled)
        f.online = true; f.bridge().sync()
        assertTrue(f.store.read().reminderEnabled)
        assertNull(f.store.read().pendingStudyPreference)
    }

    @Test fun `first use initializes actual zone without importing legacy local ON`() = runTest {
        val f = Fixture(); f.setup(); f.store.setReminder(true)
        assertTrue(f.bridge().sync() is ApiResult.Success)
        assertEquals("Asia/Tashkent", f.pref.timezoneName)
        assertEquals("unknown", f.pref.channels!!.android!!.thisDeviceConsent)
        assertNull(f.bodies.single().studyEnabled)
        assertNull(f.pref.masterEnabled)
        assertTrue(f.store.read().reminderEnabled)
        f.bridge().sync(); assertEquals(1, f.bodies.size)
    }

    @Test fun `existing manual zone and time mode are preserved on explicit phone intent`() = runTest {
        val f = Fixture(); f.setup()
        f.pref = f.pref.copy(timeMode = "manual_locked", timezoneName = "Asia/Tokyo")
        f.bridge().sync(); assertTrue(f.bodies.isEmpty())
        f.bridge().setEnabled(true)
        assertNull(f.bodies.single().timezoneName)
        assertEquals("manual_locked", f.pref.timeMode)
        assertEquals("Asia/Tokyo", f.pref.timezoneName)
        assertTrue(f.store.read().reminderEnabled)
    }

    @Test fun `offline OFF stops now and survives process restart without a widget`() = runTest {
        val f = Fixture(); f.setup(); f.store.setReminder(true); f.online = false
        assertTrue(f.bridge().setEnabled(false) is ApiResult.Success)
        assertFalse(f.store.read().reminderEnabled)
        assertEquals(1, f.stops); assertEquals(1, f.queued)
        assertNotNull(f.store.read().pendingStudyPreference)
        f.store = WidgetStore(f.disk); f.online = true
        f.bridge().sync()
        assertEquals("off", f.pref.channels!!.android!!.thisDeviceConsent)
        assertNull(f.store.read().pendingStudyPreference)
    }

    @Test fun `lost response retries original UUID body and revision without another mutation`() = runTest {
        val f = Fixture(); f.setup(); f.lostAck = true
        f.bridge().setEnabled(true)
        assertFalse(f.store.read().reminderEnabled)
        f.store = WidgetStore(f.disk); f.lostAck = false
        f.bridge().sync()
        assertEquals(2, f.bodies.size); assertEquals(f.bodies[0], f.bodies[1])
        assertEquals(1, f.pref.revision); assertTrue(f.store.read().reminderEnabled)
    }

    @Test fun `pending ON does not enable posting before acknowledgement`() = runTest {
        val f = Fixture(); f.setup()
        val sent = CompletableDeferred<Unit>(); val release = CompletableDeferred<Unit>()
        f.beforePatch = { sent.complete(Unit); release.await() }
        val request = async { f.bridge().setEnabled(true) }
        sent.await(); assertFalse(f.store.read().reminderEnabled)
        release.complete(Unit); request.await()
        assertTrue(f.store.read().reminderEnabled)
    }

    @Test fun `late ON acknowledgement cannot erase a newer explicit OFF`() = runTest {
        val f = Fixture(); f.setup(); val bridge = f.bridge()
        val sent = CompletableDeferred<Unit>(); val release = CompletableDeferred<Unit>()
        f.beforePatch = { if (it.studyEnabled == true) { sent.complete(Unit); release.await() } }
        val on = async { bridge.setEnabled(true) }; sent.await()
        val off = async { bridge.setEnabled(false) }
        kotlinx.coroutines.yield()
        assertFalse(f.store.read().reminderEnabled)
        release.complete(Unit); on.await(); off.await()
        assertFalse(f.store.read().reminderEnabled)
        assertEquals("off", f.pref.channels!!.android!!.thisDeviceConsent)
        assertNull(f.store.read().pendingStudyPreference)
    }

    @Test fun `default honors global OFF but explicit phone ON enables account`() = runTest {
        val f = Fixture(); f.setup(); f.pref = f.pref.copy(masterEnabled = false)
        f.bridge().sync()
        assertFalse(f.pref.masterEnabled!!); assertNull(f.bodies.single().studyEnabled)
        assertTrue(f.bridge().setEnabled(true) is ApiResult.Success)
        assertEquals(true, f.bodies.last().masterEnabled)
        assertTrue(f.store.read().reminderEnabled)
    }

    @Test fun `stale ON is not rebased over a concurrent global OFF`() = runTest {
        val f = Fixture(); f.setup()
        f.beforePatch = { f.pref = f.pref.copy(revision = 1, masterEnabled = false) }
        assertTrue(f.bridge().setEnabled(true) is ApiResult.Success)
        assertEquals(1, f.bodies.size); assertNull(f.store.read().pendingStudyPreference)
        assertFalse(f.store.read().reminderEnabled)
    }

    @Test fun `OFF safely replaces only a definitely refused revision not an unknown attempt`() = runTest {
        val f = Fixture(); f.setup()
        f.beforePatch = { if (f.bodies.size == 1) f.pref = f.pref.copy(revision = 3) }
        assertTrue(f.bridge().setEnabled(false) is ApiResult.Success)
        assertEquals(2, f.bodies.size)
        assertNotEquals(f.bodies[0].requestId, f.bodies[1].requestId)
        assertEquals(3, f.bodies[1].expectedRevision)
        assertEquals("off", f.pref.channels!!.android!!.thisDeviceConsent)
    }

    @Test fun `foreground confirms worker handled intent against current effective state`() = runTest {
        val f = Fixture(); f.setup(); val bridge = f.bridge()
        val epoch = f.store.read().epoch
        f.store.requestStudyPreference(epoch, true)
        assertTrue(bridge.sync(epoch) is ApiResult.Success)
        assertNull(f.store.read().pendingStudyPreference)
        assertTrue(bridge.sync(epoch, true) is ApiResult.Success)
        assertEquals(1, f.bodies.size)
        f.pref = f.pref.copy(revision = 2, masterEnabled = false)
        val result = bridge.sync(epoch, true) as ApiResult.Failure
        assertEquals("smart_master_off", (result.error as ApiError.Server).code)
        assertFalse(f.store.read().reminderEnabled)
        assertEquals(1, f.bodies.size)
    }

    @Test fun `old account callback and queued epoch cannot affect replacement login`() = runTest {
        val f = Fixture(); f.setup(); val oldEpoch = f.store.read().epoch
        val sent = CompletableDeferred<Unit>(); val release = CompletableDeferred<Unit>()
        f.beforePatch = { sent.complete(Unit); release.await() }
        val request = async { f.bridge().setEnabled(true, oldEpoch) }; sent.await()
        f.generation++; f.store.clear(); f.store.linked()
        release.complete(Unit); assertTrue(request.await() is ApiResult.Failure)
        assertFalse(f.store.read().reminderEnabled); assertNull(f.store.read().pendingStudyPreference)
        val count = f.reads
        f.bridge().sync(oldEpoch)
        assertEquals(count, f.reads)
        assertTrue(f.bridge().setEnabled(true, oldEpoch) is ApiResult.Failure)
    }

    @Test fun `foreground uses known server OFF while unknown legacy consent is left alone`() = runTest {
        val f = Fixture(); f.setup(); f.store.setReminder(true)
        f.pref = f.pref.copy(timezoneName = "Asia/Tashkent",
            channels = SmartStudyPreferenceChannels(SmartStudyPhonePreference("off")))
        f.bridge().sync(); assertFalse(f.store.read().reminderEnabled)
        assertTrue(f.bodies.isEmpty()); assertTrue(f.stops > 0)
    }
}
