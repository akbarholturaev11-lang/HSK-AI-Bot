package com.pomp.hskai.widget

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.mutablePreferencesOf
import androidx.datastore.preferences.core.stringPreferencesKey
import com.pomp.hskai.core.auth.AuthRepository
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.core.time.PhoneLook
import com.pomp.hskai.core.time.ServerClock
import com.pomp.hskai.data.api.*
import java.time.ZoneId
import java.time.ZonedDateTime
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import org.junit.Assert.*
import org.junit.Test

private class ContextPreferences : DataStore<Preferences> {
    override val data = MutableStateFlow(emptyPreferences())
    override suspend fun updateData(transform: suspend (Preferences) -> Preferences): Preferences =
        transform(data.value).also { data.value = it }
}

class WidgetPersonalContextTest {
    private fun changed(raw: JsonObject = PersonalFixtures.raw(), vararg pairs: Pair<String, JsonElement>) =
        JsonObject(raw.toMutableMap().apply { putAll(pairs) })

    @Test fun `confirmed settings revision rejects a late pre-change widget response`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked()
        val epoch = store.read().epoch
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(epoch)))
        val ticket = store.beginRefresh(epoch)!!
        val revision = raw.getValue("revision").jsonPrimitive.int
        store.reconcileStudyPreference(epoch, revision + 1, null)
        assertFalse(store.savePersonal(PersonalFixtures.snapshot(raw), raw, ticket, PersonalFixtures.now(raw)))
        assertNull(store.read().snapshot)
        assertEquals(revision + 1, store.read().contextRevision)
    }

    @Test fun `the real Retrofit adapter sends only passive protocol fields and bearer header`() = runTest {
        val server=MockWebServer()
        try {
            server.enqueue(MockResponse().setBody("{\"ok\":true}"))
            val api=Retrofit.Builder().baseUrl(server.url("/"))
                .addConverterFactory(Json.asConverterFactory("application/json".toMediaType()))
                .build().create(AndroidEventsApi::class.java)
            assertTrue(api.widgetMap("Bearer synthetic",0,1,PersonalFixtures.EPOCH).isSuccessful)
            val request=server.takeRequest()
            assertEquals("Bearer synthetic",request.getHeader("Authorization"))
            assertEquals("/api/v3/android/course/map",request.requestUrl!!.encodedPath)
            assertEquals(setOf("tz","widget_context_version","widget_context_epoch"),request.requestUrl!!.queryParameterNames)
            assertEquals("1",request.requestUrl!!.queryParameter("widget_context_version"))
            assertEquals(PersonalFixtures.EPOCH,request.requestUrl!!.queryParameter("widget_context_epoch"))
            assertEquals(0L,request.bodySize)
        } finally { server.shutdown() }
    }

    @Test fun `strict wire flags numbers extra fields and semantic forgeries are rejected`() {
        val invalid = listOf(
            changed(pairs = arrayOf("version" to JsonPrimitive(2))),
            changed(pairs = arrayOf("version" to JsonPrimitive("1"))),
            changed(pairs = arrayOf("dispatch_allowed" to JsonPrimitive(0))),
            changed(pairs = arrayOf("dispatch_allowed" to JsonPrimitive("false"))),
            changed(pairs = arrayOf("dispatch_allowed" to JsonPrimitive(true))),
            changed(pairs = arrayOf("plan_completed" to JsonPrimitive(1))),
            changed(pairs = arrayOf("token" to JsonPrimitive("forbidden"))),
            changed(pairs = arrayOf("track" to JsonPrimitive("hsk30"))),
            changed(pairs = arrayOf("phase" to JsonPrimitive("completed"))),
            changed(pairs = arrayOf("goal_state" to JsonPrimitive("met"))),
            changed(pairs = arrayOf("lesson_order" to JsonPrimitive(99))),
            changed(pairs = arrayOf("time_local" to JsonPrimitive("14:00:00"))),
        )
        invalid.forEach { assertNull(it.toString(), WidgetPersonalContext.parse(it)) }
        assertNull(WidgetPersonalContext.parse(JsonPrimitive("bad")))
        assertNull(WidgetPersonalContext.parse(JsonArray(emptyList())))
    }

    @Test fun `an arbitrary cached envelope cannot establish a current binding`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked()
        val epoch = store.read().epoch
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(epoch)))
        store.save(PersonalFixtures.snapshot(raw), epoch)
        assertNull(store.read().contextBinding)
        assertNull(store.read().snapshot?.personalContext)
        assertEquals("neutral", WidgetVisualResolver.resolve(store.read(), PersonalFixtures.now(raw)).personalPhase)
    }

    @Test fun `live acceptance preserves flags while older revisions generations and ordinary maps cannot rewind`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked(); store.setReminder(true)
        val epoch = store.read().epoch
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(epoch)))
        val now = PersonalFixtures.now(raw)
        val ticket = store.beginRefresh(epoch)!!
        assertTrue(store.savePersonal(PersonalFixtures.snapshot(raw), raw, ticket, now))
        assertTrue(store.read().reminderEnabled)
        assertTrue(store.read().events.isEmpty())
        val accepted = store.read().snapshot
        store.save(PersonalFixtures.snapshot(raw).copy(level = "hsk2", xp = 9999), epoch)
        assertEquals(accepted, store.read().snapshot)
        val newer = store.beginRefresh(epoch)!!
        assertFalse(store.savePersonal(PersonalFixtures.snapshot(raw), changed(raw,
            "revision" to JsonPrimitive(1)), newer, now))
        assertEquals(accepted, store.read().snapshot)
        assertFalse(store.savePersonal(PersonalFixtures.snapshot(raw), raw, ticket, now))
        assertEquals(accepted, store.read().snapshot)
    }

    @Test fun `generated time cannot rewind and expiry is checked at durable acceptance`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked()
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(store.read().epoch)))
        val now = PersonalFixtures.now(raw)
        assertTrue(store.savePersonal(PersonalFixtures.snapshot(raw), raw, store.beginRefresh(store.read().epoch)!!, now))
        val accepted = store.read().snapshot
        val earlier = changed(raw,"generated_at" to JsonPrimitive(now.minusSeconds(1).toInstant().toString()))
        assertFalse(store.savePersonal(PersonalFixtures.snapshot(earlier),earlier,store.beginRefresh(store.read().epoch)!!,now))
        assertEquals(accepted,store.read().snapshot)
        assertFalse(store.savePersonal(PersonalFixtures.snapshot(raw),raw,store.beginRefresh(store.read().epoch)!!,now,
            clock = { now.plusHours(2) }))
        assertEquals("an answer that came too late leaves the older one",accepted,store.read().snapshot)
    }

    @Test fun `a phone with a wrong clock shows the same day by the server's time`() = runTest {
        for (error in listOf(-1_440L, -20L, -5L, -1L, 0L, 1L, 5L, 20L, 1_440L)) {
            val store = WidgetStore(ContextPreferences()); store.linked()
            val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(store.read().epoch)))
            bridge(store, answer = { ApiResult.Success(frame(raw)) }, phone = { look(error = error) }).refresh()
            val session = store.read()
            assertEquals("$error", PersonalFixtures.now(raw).toInstant().toEpochMilli(), session.snapshot!!.fetchedAtMillis)
            val now = session.now(look(after = 60_000, error = error))
            assertEquals("$error", PersonalFixtures.now(raw).plusMinutes(1).toInstant(), now.at.toInstant())
            assertTrue("$error", now.exact)
            assertEquals("$error", "before_study", WidgetVisualResolver.resolve(session.on(now.at), now.at).personalPhase)
            assertEquals("$error", WidgetAccess.ACTIVE, WidgetStateResolver.resolve(session.on(now.at), now.at))
        }
    }

    @Test fun `the live map's own server time leads, and an older server's context fills in`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked()
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(store.read().epoch)))
        val at = PersonalFixtures.now(raw).toInstant().toEpochMilli()
        val answer = JsonObject(frame(raw) + ("home_presence" to buildJsonObject {
            put("version", 1); put("countdown", true); put("server_time_ms", at + 700)
            putJsonObject("rest") { put("pause_until_ms", JsonNull); put("quiet_start", "22:00"); put("quiet_end", "07:00") }
        }))
        bridge(store, answer = { ApiResult.Success(answer) }).refresh()
        val snapshot = store.read().snapshot!!
        assertEquals(at + 700, snapshot.fetchedAtMillis)
        assertEquals(at + 700, store.read().clock!!.server)
        assertTrue(snapshot.countdown)
        assertEquals(WidgetRest(0, "22:00", "07:00"), snapshot.rest)
    }

    @Test fun `known foreground changes and logout fence already pending responses`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked()
        val epoch = store.read().epoch
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(epoch)))
        val old = store.beginRefresh(epoch)!!
        store.saveForeground(PersonalFixtures.snapshot(raw).copy(streak = 8), epoch)
        assertFalse(store.savePersonal(PersonalFixtures.snapshot(raw), raw, old, PersonalFixtures.now(raw)))
        assertEquals("the open app's own map stays", 8, store.read().snapshot?.streak)
        val current = store.beginRefresh(epoch)!!
        assertTrue(store.savePersonal(PersonalFixtures.snapshot(raw), raw, current, PersonalFixtures.now(raw)))
        store.clear(); store.linked()
        store.failedRefresh(current)
        assertFalse(store.savePersonal(PersonalFixtures.snapshot(raw), raw, current, PersonalFixtures.now(raw)))
        assertNull(store.read().snapshot)
        assertNotEquals(epoch, store.read().epoch)
    }

    @Test fun `wrong binding and expired future or changed zone frames cannot become personal`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked()
        val epoch = store.read().epoch
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(epoch)))
        val now = PersonalFixtures.now(raw)
        assertTrue(store.savePersonal(PersonalFixtures.snapshot(raw), raw, store.beginRefresh(epoch)!!, now))
        assertFalse(store.savePersonal(PersonalFixtures.snapshot(raw), raw, store.beginRefresh(epoch)!!, now.plusHours(2)))
        for (at in listOf(now.minusNanos(1), now.withZoneSameInstant(ZoneId.of("Asia/Tashkent")))) {
            assertFalse(store.savePersonal(PersonalFixtures.snapshot(raw), raw, store.beginRefresh(epoch)!!, at))
            assertNull(store.read().snapshot)
        }
        assertFalse(store.savePersonal(PersonalFixtures.snapshot(raw), changed(raw,"binding" to JsonPrimitive("b".repeat(64))),
            store.beginRefresh(epoch)!!, now))
        assertEquals(PersonalFixtures.BINDING, store.read().contextBinding)
    }

    @Test fun `unsupported cached personal data remains linked and neutral on a fresh process`() = runTest {
        val memory = ContextPreferences()
        val snapshot = PersonalFixtures.snapshot().copy(personalContext = JsonPrimitive("future representation"))
        val encoded = Json.encodeToString(WidgetSession.serializer(), WidgetSession(
            epoch = PersonalFixtures.EPOCH, linked = true, snapshot = snapshot))
        memory.updateData { mutablePreferencesOf(stringPreferencesKey("session_v1") to encoded) }
        val session = WidgetStore(memory).read()
        assertTrue(session.linked)
        assertNotNull(session.snapshot)
        assertEquals("neutral", WidgetVisualResolver.resolve(session, PersonalFixtures.now()).personalPhase)
    }

    private fun frame(raw: JsonObject): JsonObject {
        val dto = CourseMapDto(ok = true, level = raw.getValue("level").jsonPrimitive.content,
            progress = CourseProgressDto(xp = 500, dailyXp = 500, streak = 7,
                localDate = PersonalFixtures.now(raw).toLocalDate().toString()),
            units = listOf(CourseUnitDto(number = 1, lessons = listOf(CourseLessonDto(order = 6, status = "current")))))
        return JsonObject(Json.encodeToJsonElement(CourseMapDto.serializer(), dto).jsonObject + ("widget_context" to raw))
    }

    /** This phone at the fixture's moment, [after] milliseconds later, with a clock wrong by [error] minutes. */
    private fun look(after: Long = 0, error: Long = 0, at: ZonedDateTime = PersonalFixtures.now()) =
        PhoneLook(at.toInstant().toEpochMilli() + after + error * 60_000, 9_000 + after, 1, at.zone)

    private fun bridge(store: WidgetStore, answer: suspend () -> ApiResult<JsonObject>, phone: () -> PhoneLook = { look() },
                       session: suspend () -> ApiResult<AuthRepository.AuthenticatedSession> =
                           { ApiResult.Success(AuthRepository.AuthenticatedSession("synthetic", 7)) },
                       invalidate: suspend (Long) -> Unit = { store.clear() }) =
        WidgetRefreshBridge(store, session, { _, accept -> accept(); true }, invalidate, fetch = { _, _, _ -> answer() }, phone = phone)

    @Test fun `the actual refresh bridge captures epoch token and bounded offset before request`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked(); store.setReminder(true)
        var calls = 0
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(store.read().epoch)))
        val bridge = WidgetRefreshBridge(store, { ApiResult.Success(AuthRepository.AuthenticatedSession("synthetic", 7)) },
            { generation, accept -> if (generation == 7L) { accept(); true } else false }, { error("No invalidation") }, fetch = { token, epoch, offset ->
                assertEquals("synthetic",token);assertEquals(store.read().epoch,epoch);assertEquals(0,offset)
                calls++;ApiResult.Success(frame(raw))
            }, phone = { look() })
        bridge.refresh()
        assertEquals(1,calls)
        assertEquals("before_study",WidgetVisualResolver.resolve(store.read(),PersonalFixtures.now(raw)).personalPhase)
        assertTrue(store.read().reminderEnabled);assertTrue(store.read().events.isEmpty())
        // The server's own time is kept with this phone's count since its start.
        assertEquals(ServerClock(PersonalFixtures.now(raw).toInstant().toEpochMilli(), 9_000, 1), store.read().clock)
    }

    @Test fun `a phone with a foreign zone asks with it and keeps the day of the zone it is told`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked()
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(store.read().epoch)))
        val foreign = ZoneId.of("Etc/GMT+2")
        var asked: Int? = null
        try {
            WidgetRefreshBridge(store, { ApiResult.Success(AuthRepository.AuthenticatedSession("synthetic", 7)) },
                { _, accept -> accept(); true }, { error("No invalidation") }, fetch = { _, _, offset ->
                    asked = offset
                    ApiResult.Success(JsonObject(frame(raw) + ("learner_zone" to JsonPrimitive("Etc/GMT"))))
                }, phone = { look(error = 120).copy(zone = LearnerZone.of(foreign), phone = foreign) }).refresh()
            // What the phone says goes out as it is: the rule belongs to the server alone.
            assertEquals(-120, asked)
            val session = store.read()
            assertEquals("Etc/GMT", session.snapshot!!.zoneId)
            val now = session.now(look(error = 120).copy(zone = LearnerZone.of(foreign), phone = foreign))
            assertEquals(PersonalFixtures.now(raw).toInstant(), now.at.toInstant())
            // `Etc/UTC` in the learner's facts and `Etc/GMT` here are one clock.
            assertEquals("before_study", WidgetVisualResolver.resolve(session, now.at).personalPhase)
        } finally {
            LearnerZone.told(foreign, null)
        }
    }

    @Test fun `late old session success and failure cannot affect the replacement account`() = runTest {
        for (failure in listOf(false,true)) {
            val store=WidgetStore(ContextPreferences());store.linked()
            val epoch=store.read().epoch
            val raw=changed(pairs=arrayOf("request_epoch" to JsonPrimitive(epoch)))
            val entered=CompletableDeferred<Unit>();val finish=CompletableDeferred<Unit>()
            var generation=1L;var invalidations=0
            val bridge=WidgetRefreshBridge(store,{ApiResult.Success(AuthRepository.AuthenticatedSession("old",1))},
                {g,accept->if(g==generation){accept();true}else false},{g->if(g==generation){invalidations++;store.clear()}},fetch={_,_,_->entered.complete(Unit);finish.await()
                    if(failure)ApiResult.Failure(ApiError.SessionExpired) else ApiResult.Success(frame(raw))},
                phone={look()})
            val request=async{bridge.refresh()};entered.await()
            generation=2;store.clear();store.linked();finish.complete(Unit);request.await()
            assertTrue(store.read().linked);assertNull(store.read().snapshot)
            assertNotEquals(epoch,store.read().epoch);assertEquals(0,invalidations)
        }
    }

    @Test fun `only an answer about the account itself clears the widgets`() = runTest {
        suspend fun left(error: ApiError, atSession: Boolean = false, change: WidgetSnapshot.() -> WidgetSnapshot = { this }): WidgetSession {
            val store = WidgetStore(ContextPreferences()); store.linked()
            store.save(PersonalFixtures.snapshot().change(), store.read().epoch)
            // Three hours without an answer: old for the clock, still this very day.
            val failed: ApiResult<Nothing> = ApiResult.Failure(error)
            bridge(store, answer = { failed }, phone = { look(after = 3 * 3_600_000L) },
                session = { if (atSession) failed else ApiResult.Success(AuthRepository.AuthenticatedSession("synthetic", 7)) }).refresh()
            return store.read()
        }
        for (error in listOf(ApiError.Offline, ApiError.Timeout, ApiError.Unknown, ApiError.fromCode("android_events_unavailable"),
                ApiError.fromCode("desktop_link_rate_limited"))) {
            assertEquals("$error", 7, left(error).snapshot?.streak)
            assertEquals("$error before the token", 7, left(error, atSession = true).snapshot?.streak)
            assertEquals("a freeze or a closed switch plays no part", 7, left(error) { copy(freezes = 1, countdown = false) }.snapshot?.streak)
        }
        val refused = left(ApiError.fromCode("smart_account_blocked"))
        assertNull("the account was refused", refused.snapshot)
        assertTrue(refused.linked)
        val revoked = left(ApiError.SessionExpired)
        assertNull("the key was revoked", revoked.snapshot)
        assertFalse(revoked.linked)
        assertNull(left(ApiError.SessionExpired, atSession = true).snapshot)
    }

    @Test fun `an unreadable answer and another time zone clear the old facts`() = runTest {
        val broken = JsonObject(mapOf("ok" to JsonPrimitive(false)))
        val store = WidgetStore(ContextPreferences()); store.linked()
        store.save(PersonalFixtures.snapshot(), store.read().epoch)
        bridge(store, answer = { ApiResult.Success(broken) }).refresh()
        assertNull(store.read().snapshot)
        // The learner landed while the request was on its way.
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(store.read().epoch)))
        var landed = false
        bridge(store, answer = { landed = true; ApiResult.Success(frame(raw)) },
            phone = { look().let { if (landed) ZoneId.of("Asia/Tashkent").let { moved -> it.copy(zone = moved, phone = moved) } else it } }).refresh()
        assertNull(store.read().snapshot)
    }

    @Test fun `the open app's live map reaches the widgets without a second request`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked()
        val epoch = store.read().epoch
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(epoch)))
        val now = PersonalFixtures.now(raw)
        assertTrue(store.savePersonal(PersonalFixtures.snapshot(raw).copy(rest = WidgetRest(quietStart = "22:00", quietEnd = "07:00")),
            raw, store.beginRefresh(epoch)!!, now))
        val after = now.plusMinutes(20)
        store.saveForeground(PersonalFixtures.snapshot(raw, after).copy(streak = 8, streakRecordedToday = true, personalContext = null), epoch)
        val session = store.read()
        assertEquals(8, session.snapshot!!.streak)
        assertTrue(WidgetVisualResolver.resolve(session, after).streakSecured)
        assertEquals("the study time told before stays", "before_study", WidgetVisualResolver.resolve(session, after).personalPhase)
        assertEquals("and so does the quiet time", "22:00", session.snapshot!!.rest?.quietStart)
        store.saveForeground(PersonalFixtures.snapshot(raw, now.minusMinutes(1)).copy(streak = 3), epoch)
        assertEquals("an older map cannot rewind it", 8, store.read().snapshot!!.streak)
        store.saveForeground(PersonalFixtures.snapshot(raw, after).copy(streak = 99), "another account")
        assertEquals(8, store.read().snapshot!!.streak)
    }

    @Test fun `new study times drop the old ones and leave the streak`() = runTest {
        val store = WidgetStore(ContextPreferences()); store.linked()
        val epoch = store.read().epoch
        val raw = changed(pairs = arrayOf("request_epoch" to JsonPrimitive(epoch)))
        val now = PersonalFixtures.now(raw)
        assertTrue(store.savePersonal(PersonalFixtures.snapshot(raw), raw, store.beginRefresh(epoch)!!, now))
        store.reconcileStudyPreference(epoch, raw.getValue("revision").jsonPrimitive.int + 1, null)
        val visual = WidgetVisualResolver.resolve(store.read(), now)
        assertEquals("neutral", visual.personalPhase)
        assertEquals(7, store.read().snapshot!!.streak)
    }

    @Test fun `unlinked bridge has zero auth network and events and failed refresh is stale`() = runTest {
        val store=WidgetStore(ContextPreferences());var calls=0
        val bridge=WidgetRefreshBridge(store,{calls++;ApiResult.Failure(ApiError.Unknown)},
            {_,_->error("No session")},{error("No invalidation")},fetch={_,_,_->error("No transport")},phone={look()})
        bridge.refresh();assertEquals(0,calls)
        store.linked();bridge.refresh();assertEquals(1,calls)
        assertTrue(store.read().linked);assertNull(store.read().snapshot);assertTrue(store.read().events.isEmpty())
    }
}
