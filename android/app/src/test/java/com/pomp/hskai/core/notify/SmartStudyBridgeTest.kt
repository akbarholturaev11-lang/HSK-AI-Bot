package com.pomp.hskai.core.notify

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.*
import com.pomp.hskai.core.auth.AuthRepository
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.time.LearnerNow
import com.pomp.hskai.core.time.PhoneLook
import com.pomp.hskai.data.api.*
import com.pomp.hskai.widget.WidgetStore
import com.pomp.hskai.widget.WidgetSnapshot
import java.time.ZoneId
import java.time.ZonedDateTime
import java.util.UUID
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.*
import org.junit.Test

private class StudyPrefs : DataStore<Preferences> {
    override val data = MutableStateFlow(emptyPreferences())
    override suspend fun updateData(transform: suspend (Preferences) -> Preferences): Preferences =
        transform(data.value).also { data.value = it }
}

class SmartStudyBridgeTest {
    private class Fixture {
        val prefs = StudyPrefs()
        var store = WidgetStore(prefs)
        val job = UUID.randomUUID().toString()
        val grantId = UUID.randomUUID().toString()
        /** The server's time. The bridge never asks this machine what time it is. */
        var now = ZonedDateTime.parse("2026-10-29T21:00:00Z[Etc/UTC]")
        var zone = "Etc/UTC"
        /** Null is a server from before the day was named together with the job. */
        var dueDay: () -> String? = { now.toLocalDate().toString() }
        var elapsed = 1L
        var generation = 1L
        var allowed = true
        var posts = 0
        var openHint: SmartStudyOpenHint? = null
        var message: SmartStudyMessage? = null
        /** The time the reminder is posted by, and how wrong this phone's own clock is. */
        var moment: LearnerNow? = null
        var phoneError = 0L
        var claims = 0
        var observations = 0
        var required = true
        var modeFails = false
        var claimFails = false
        var ack = true
        var currentCap = SmartStudyCapability(true,1,1,1,true,true,true)
        var change: (SmartStudyGrant) -> SmartStudyGrant = { it }
        var onClaim: suspend () -> Unit = {}
        var onPost: () -> StudyPostOutcome = { StudyPostOutcome.POSTED_UNVERIFIED }
        val receipts = mutableListOf<SmartStudyReceipt>()
        suspend fun setup() { store.linked(); store.setReminder(true) }
        fun bridge() = SmartStudyBridge(store,
            session = { ApiResult.Success(AuthRepository.AuthenticatedSession("synthetic",1)) },
            commitCurrent = { gen, block -> if (gen == generation) { block(); true } else false },
            mode = { if (modeFails) ApiResult.Failure(ApiError.Offline) else ApiResult.Success(SmartStudyMode(true,1,false,required)) },
            capability = { ApiResult.Success(currentCap) },
            observe = { _, body ->
                observations++
                assertTrue(store.read().serverStudyOnly)
                ApiResult.Success(currentCap.copy(generation=currentCap.generation+1, protocolVersion=1,
                    autonomousDisabled=true,notificationsAllowed=body.notificationsAllowed,fresh=true))
            },
            due = { ApiResult.Success(SmartStudyDue(true,1,false,job,2,3,1,dueDay())) },
            claim = { _, _, body ->
                claims++
                assertEquals(body.requestId,store.read().studyOperations.single().requestId)
                val grant = SmartStudyGrant(true,1,true,job,grantId,body.localEpoch,
                    now.toInstant().toString(),now.plusMinutes(5).toInstant().toString(),2,3,1,
                    now.toLocalDate().toString(),now.zone.id,"hsk1",5)
                onClaim()
                if (claimFails) ApiResult.Failure(ApiError.Offline) else ApiResult.Success(change(grant))
            },
            receipt = { _, _, body -> receipts += body; ApiResult.Success(SmartStudyReceiptAck(ack,1)) },
            permission = { allowed }, post = { _, hint, text, at ->
                openHint = hint; message = text; moment = at; posts++; onPost()
            }, phone = { PhoneLook(now.toInstant().toEpochMilli() + elapsed + phoneError, elapsed, 1, ZoneId.of(zone)) })
    }

    @Test fun `open reporting uses current auth outside locks and no posting path`() = runTest {
        val f=Fixture(); f.setup(); var locked=false; var reports=0
        val hint=SmartStudyOpenHint(f.job,"a".repeat(64),f.store.read().epoch)
        val reporter=SmartStudyOpenReporter(f.store,
            session={ ApiResult.Success(AuthRepository.AuthenticatedSession("synthetic",1)) },
            commitCurrent={_,block -> locked=true;block();locked=false;true},
            report={bearer,job,proof -> assertFalse(locked);assertEquals("Bearer synthetic",bearer)
                assertEquals(hint.jobId,job);assertEquals(hint.proof,proof);reports++})
        reporter.run(hint)
        assertEquals(1,reports);assertEquals(0,f.posts);assertEquals(0,f.claims)
        f.store.clear();f.store.linked();reporter.run(hint)
        assertEquals(1,reports)
    }

    @Test fun `auth generation change and observation failure leave navigation free`() = runTest {
        val f=Fixture();f.setup();var reports=0
        val hint=SmartStudyOpenHint(f.job,"a".repeat(64),f.store.read().epoch)
        SmartStudyOpenReporter(f.store,
            session={ApiResult.Success(AuthRepository.AuthenticatedSession("synthetic",1))},
            commitCurrent={_,_ -> false},report={_,_,_ -> reports++}).run(hint)
        assertEquals(0,reports)
        SmartStudyOpenReporter(f.store,
            session={ApiResult.Success(AuthRepository.AuthenticatedSession("synthetic",1))},
            commitCurrent={_,block -> block();true},
            report={_,_,_ -> throw IllegalStateException("synthetic observation failure")}).run(hint)
        assertEquals(0,f.posts)
    }

    @Test fun `only live optional proof reaches the notification with the current link`() = runTest {
        val f=Fixture(); f.setup(); f.change = { it.copy(openProof="a".repeat(64)) }
        f.bridge().run()
        assertEquals(SmartStudyOpenHint(f.job,"a".repeat(64),f.store.read().epoch),f.openHint)
        assertEquals(1,f.posts)
    }

    @Test fun `server rendered message reaches the notification only when usable`() = runTest {
        val copy = SmartStudyMessage("comeback", "comeback.v3", "Title", "Body")
        val f = Fixture(); f.setup(); f.change = { it.copy(message = copy) }
        f.bridge().run()
        assertEquals(1, f.posts); assertEquals(copy, f.message)
        for (bad in listOf(copy.copy(title = " "), copy.copy(body = ""), copy.copy(body = "b".repeat(1001)))) {
            val g = Fixture(); g.setup(); g.change = { it.copy(message = bad) }; g.bridge().run()
            assertEquals(1, g.posts); assertNull(g.message)
        }
        val old = Fixture(); old.setup(); old.bridge().run()
        assertEquals(1, old.posts); assertNull(old.message)
    }

    @Test fun `missing or malformed optional metadata does not alter posting`() = runTest {
        for (proof in listOf(null,"bad","A".repeat(64),"a".repeat(65))) {
            val f=Fixture(); f.setup(); f.change = { it.copy(openProof=proof) }; f.bridge().run()
            assertEquals(1,f.posts); assertNull(f.openHint)
        }
        assertNull(SmartStudyOpenHint.parse("not-uuid","a".repeat(64),java.util.UUID.randomUUID().toString()))
    }

    @Test fun `FCM and worker race shares one persisted claim day and notification`() = runTest {
        val f=Fixture(); f.setup(); val bridge=f.bridge()
        (1..20).map { async { bridge.run(if (it%2==0) SmartStudyHint(f.job,"2026-10-29") else null) } }.awaitAll()
        assertEquals(1,f.claims); assertEquals(1,f.posts)
        assertEquals(StudyPostOutcome.POSTED_UNVERIFIED.wire,f.receipts.single().outcome)
        assertTrue(f.store.read().studyOperations.single().acknowledged)
    }

    @Test fun `lost claim response and recreated process cannot regrant or replay`() = runTest {
        val f=Fixture(); f.setup(); f.claimFails=true
        assertEquals(SmartStudyBridge.Result.RETRY,f.bridge().run())
        f.store=WidgetStore(f.prefs); f.claimFails=false
        f.bridge().run()
        assertEquals(1,f.claims); assertEquals(0,f.posts); assertTrue(f.receipts.isEmpty())
    }

    @Test fun `receipt retries retain identity and outcome without a second notify`() = runTest {
        val f=Fixture(); f.setup(); f.ack=false
        f.bridge().run(); f.store=WidgetStore(f.prefs); f.ack=true
        f.bridge().run()
        assertEquals(1,f.posts); assertEquals(1,f.claims)
        assertEquals(1,f.receipts.toSet().size); assertEquals(2,f.receipts.size)
    }

    @Test fun `crash at OS boundary retains unknown and restart only sends receipt`() = runTest {
        val f=Fixture(); f.setup()
        f.onPost={ throw kotlinx.coroutines.CancellationException("synthetic process interruption") }
        try { f.bridge().run(); fail("interruption expected") } catch (_: kotlinx.coroutines.CancellationException) { }
        f.store=WidgetStore(f.prefs); f.store.setReminder(false); f.allowed=false
        f.bridge().run()
        assertEquals(1,f.posts); assertEquals(1,f.claims)
        assertEquals(StudyPostOutcome.UNKNOWN.wire,f.receipts.single().outcome)
    }

    @Test fun `local OFF arriving during claim refuses posting and keeps original receipt`() = runTest {
        val f=Fixture(); f.setup(); f.onClaim={ f.store.setReminder(false) }
        f.bridge().run()
        assertEquals(0,f.posts)
        assertEquals(StudyPostOutcome.DECLINED_BEFORE_POST.wire,f.receipts.single().outcome)
        f.ack=false; f.bridge().run(); assertEquals(1,f.claims)
    }

    @Test fun `permission revoked while claim waits refuses before OS call`() = runTest {
        val f=Fixture(); f.setup(); f.onClaim={ f.allowed=false }; f.bridge().run()
        assertEquals(0,f.posts)
        assertEquals(StudyPostOutcome.DECLINED_BEFORE_POST.wire,f.receipts.single().outcome)
    }

    @Test fun `logout relink cannot accept an old response into new account`() = runTest {
        val f=Fixture(); f.setup(); val epoch=f.store.read().epoch
        f.onClaim={ f.store.clear(); f.store.linked(); f.store.setReminder(true) }
        f.bridge().run()
        assertNotEquals(epoch,f.store.read().epoch); assertEquals(0,f.posts)
        assertTrue(f.store.read().studyOperations.isEmpty()); assertTrue(f.receipts.isEmpty())
    }

    @Test fun `auth generation change vetoes live grant without posting`() = runTest {
        val f=Fixture(); f.setup(); f.onClaim={ f.generation=2 }; f.bridge().run()
        assertEquals(0,f.posts); assertTrue(f.receipts.isEmpty())
    }

    @Test fun `expiry timezone day and malformed target never post`() = runTest {
        val changes: List<(SmartStudyGrant)->SmartStudyGrant> = listOf(
            { it.copy(expiresAt="2026-10-29T20:59:00Z") }, { it.copy(issuedAt="2026-10-29T21:06:00Z") },
            { it.copy(timezoneName=null) }, { it.copy(localDay=null) },
            { it.copy(timezoneName="Asia/Tashkent") }, { it.copy(localDay="2026-10-28") },
            { it.copy(lessonOrder=0) }, { it.copy(courseKey=null) }, { it.copy(expiresAt="bad") })
        for (change in changes) {
            val f=Fixture(); f.setup(); f.change=change; f.bridge().run()
            assertEquals(0,f.posts)
            assertEquals(StudyPostOutcome.DECLINED_BEFORE_POST.wire,f.receipts.single().outcome)
        }
    }

    @Test fun `forged response bindings never become local posting authority`() = runTest {
        val changes: List<(SmartStudyGrant)->SmartStudyGrant> = listOf(
            { it.copy(version=2) }, { it.copy(jobId=UUID.randomUUID().toString()) },
            { it.copy(grantId="bad") }, { it.copy(localEpoch=UUID.randomUUID().toString()) },
            { it.copy(preferenceRevision=1) }, { it.copy(capabilityGeneration=2) }, { it.copy(grantEpoch=0) })
        for (change in changes) {
            val f=Fixture(); f.setup(); f.change=change; f.bridge().run(); f.bridge().run()
            assertEquals(0,f.posts); assertEquals(1,f.claims); assertTrue(f.receipts.isEmpty())
        }
    }

    @Test fun `monotonic elapsed deadline prevents rollback from extending grant`() = runTest {
        val f=Fixture(); f.setup(); f.onClaim={ f.elapsed+=300_000 }; f.bridge().run()
        assertEquals(0,f.posts)
    }

    /** X8: a phone one second behind the server lost every reminder. This machine's own clock plays the phone. */
    @Test fun `a phone clock wrong by any amount still shows the reminder`() = runTest {
        val phone = ZonedDateTime.now(java.time.ZoneOffset.UTC)
        val wrongBySeconds = listOf(0L, 1, 60, 5 * 60, 11 * 60, 20 * 60, 2 * 3600, 26 * 3600, 400 * 86_400L)
        for (seconds in wrongBySeconds + wrongBySeconds.map { -it }) {
            val f=Fixture(); f.setup()
            // Away from midnight: the day's end has a test of its own.
            f.now = phone.plusSeconds(seconds).withZoneSameInstant(java.time.ZoneId.of("Etc/UTC"))
                .let { if (it.hour == 23 && it.minute >= 50) it.minusMinutes(20) else it }
            val day = f.now.toLocalDate().toString()
            f.onClaim = { f.elapsed += 300 }
            f.bridge().run(SmartStudyHint(f.job, day))
            assertEquals("server ahead of the phone by $seconds s", 1, f.posts)
            assertEquals(StudyPostOutcome.POSTED_UNVERIFIED.wire, f.receipts.single().outcome)
            assertEquals(day, f.store.read().lastReminderDay)
        }
    }

    @Test fun `a grant whose times carry an offset is posted`() = runTest {
        val f=Fixture(); f.setup()
        f.change={ it.copy(issuedAt="2026-10-29T21:00:00.123456+00:00", expiresAt="2026-10-29T21:05:00+00:00") }
        f.bridge().run(); assertEquals(1,f.posts)
    }

    @Test fun `the wrong clock changes neither the deadline nor one grant one reminder`() = runTest {
        val f=Fixture(); f.setup(); f.now=ZonedDateTime.now(java.time.ZoneOffset.UTC).plusDays(3).withHour(12)
            .withZoneSameInstant(java.time.ZoneId.of("Etc/UTC"))
        f.onClaim={ f.elapsed+=299_999 }; f.bridge().run(); f.bridge().run()
        assertEquals("one millisecond before the deadline", 1, f.posts); assertEquals(1, f.claims)
        val late=Fixture(); late.setup(); late.now=f.now
        late.onClaim={ late.elapsed+=300_000 }; late.bridge().run()
        assertEquals("the deadline itself", 0, late.posts)
        assertEquals(StudyPostOutcome.DECLINED_BEFORE_POST.wire, late.receipts.single().outcome)
    }

    @Test fun `the day is the server's moment in the grant's zone and ends at its midnight`() = runTest {
        val f=Fixture(); f.setup(); f.now=ZonedDateTime.parse("2026-10-29T23:59:58Z[Etc/UTC]")
        f.onClaim={ f.elapsed+=1_000 }; f.bridge().run(); assertEquals(1,f.posts)
        val late=Fixture(); late.setup(); late.now=f.now
        late.onClaim={ late.elapsed+=2_000 }; late.bridge().run(); assertEquals("midnight has come",0,late.posts)
        val east=Fixture(); east.setup(); east.zone="Asia/Tashkent"
        east.now=ZonedDateTime.parse("2026-10-30T00:30:00+05:00[Asia/Tashkent]")
        east.bridge().run()
        assertEquals("still the 29th in UTC, already the 30th for the learner", 1, east.posts)
        assertEquals("2026-10-30", east.store.read().lastReminderDay)
    }

    @Test fun `a phone with a wrong clock posts by the server's time and tells it to the widgets`() = runTest {
        for (error in listOf(-1_440L, -20L, -5L, -1L, 0L, 1L, 5L, 20L, 1_440L)) {
            val f=Fixture(); f.phoneError=error*60_000; f.setup(); f.onClaim={ f.elapsed+=4_000 }; f.bridge().run()
            assertEquals("$error",1,f.posts)
            // Half of the four seconds of the request.
            assertEquals("$error",f.now.plusSeconds(2).toInstant(),f.moment!!.at.toInstant())
            assertTrue("$error",f.moment!!.exact)
            val clock=f.store.read().clock!!
            assertEquals("$error",f.moment!!.millis,clock.millis(PhoneLook(0,f.elapsed,1,ZoneId.of("Etc/UTC"))))
        }
    }

    @Test fun `a reminder belongs to a clock, not to the name of its zone`() = runTest {
        // The account keeps `Etc/UTC`; the phone calls the same time otherwise.
        for (name in listOf("Etc/GMT", "Africa/Abidjan")) {
            val f=Fixture(); f.setup(); f.zone=name; f.bridge().run()
            assertEquals(name,1,f.posts)
        }
        val other=Fixture(); other.setup(); other.zone="Etc/GMT-1"; other.bridge().run()
        assertEquals("another time on the clock",0,other.posts)
        assertEquals(StudyPostOutcome.DECLINED_BEFORE_POST.wire, other.receipts.single().outcome)
    }

    @Test fun `a zone changed while the claim waits never posts`() = runTest {
        val f=Fixture(); f.setup(); f.onClaim={ f.zone="Asia/Tashkent" }; f.bridge().run()
        assertEquals(0,f.posts)
    }

    @Test fun `a server that does not name the day still gives one reminder a day`() = runTest {
        val f=Fixture(); f.setup(); f.dueDay={ null }; f.bridge().run()
        assertEquals(1,f.posts)
        assertEquals("the grant brought the day","2026-10-29",f.store.read().studyOperations.single().localDay)
        assertNull("another job of the same day is refused",
            f.store.reserveStudy(f.store.read().epoch, UUID.randomUUID().toString(), "2026-10-29"))
        val other=f.store.reserveStudy(f.store.read().epoch, UUID.randomUUID().toString(), null)!!
        f.store.postStudy(f.store.read().epoch, other.requestId, UUID.randomUUID().toString(), "2026-10-29",
            valid={ true }, post={ f.posts++; StudyPostOutcome.POSTED_UNVERIFIED })
        assertEquals(1,f.posts)
        assertEquals(StudyPostOutcome.DECLINED_BEFORE_POST.wire,f.store.read().studyOperations.last().outcome)
    }

    @Test fun `notify exception is unknown and consumed local day is never refunded`() = runTest {
        val f=Fixture(); f.setup(); f.onPost={ error("synthetic OS failure") }; f.bridge().run(); f.bridge().run()
        assertEquals(1,f.posts); assertEquals(StudyPostOutcome.UNKNOWN.wire,f.receipts.single().outcome)
        assertEquals("2026-10-29",f.store.read().lastReminderDay)
    }

    @Test fun `completed goal detected before notify declines`() = runTest {
        val f=Fixture(); f.setup()
        f.onClaim={ f.store.save(WidgetSnapshot(1,"2026-10-29","Etc/UTC","hsk1",5,1,1,true,false), f.store.read().epoch) }
        f.bridge().run(); assertEquals(0,f.posts)
    }

    @Test fun `sticky mode persists over recreation false mode and local OFF`() = runTest {
        val f=Fixture(); f.setup(); f.allowed=false; f.bridge().run()
        f.store=WidgetStore(f.prefs); f.required=false; f.store.setReminder(false)
        assertEquals(SmartStudyBridge.Result.DONE,f.bridge().run())
        assertTrue(f.store.read().serverStudyOnly)
        assertFalse(f.store.remindOnce(f.store.read().epoch,"2026-10-29") { error("legacy") })
    }

    @Test fun `unknown mode cannot fall back but fresh non-migrated mode preserves legacy`() = runTest {
        val f=Fixture(); f.setup(); f.required=false; f.modeFails=true
        assertEquals(SmartStudyBridge.Result.RETRY,f.bridge().run())
        f.modeFails=false
        assertEquals(SmartStudyBridge.Result.LEGACY,f.bridge().run())
        assertFalse(f.store.read().serverStudyOnly); assertEquals(0,f.claims)
    }

    @Test fun `old hint and legacy hint never claim a different current job`() = runTest {
        val f=Fixture(); f.setup()
        f.bridge().run(SmartStudyHint(UUID.randomUUID().toString(),"2026-10-29"))
        f.bridge().run(SmartStudyHint(f.job,"2026-10-28"))
        f.bridge().run(legacyHint=true)
        assertEquals(0,f.claims); assertEquals(0,f.posts)
        // Without the day in the answer the job's identity decides, and the grant's own day is checked last.
        f.dueDay={ null }; f.bridge().run(SmartStudyHint(f.job,"2026-10-28"))
        assertEquals(1,f.claims); assertEquals(0,f.posts)
    }

    @Test fun `capability reporting follows durable autonomous disable and never grants consent`() = runTest {
        val f=Fixture(); f.setup(); f.currentCap=f.currentCap.copy(fresh=false,autonomousDisabled=null)
        f.allowed=false; f.bridge().run()
        assertEquals(1,f.observations); assertEquals(0,f.claims); assertEquals(0,f.posts)
    }

    @Test fun `FCM hint accepts only exact version canonical UUID and ISO day`() {
        val base=mapOf("version" to "1","job_id" to UUID.randomUUID().toString(),"local_day" to "2026-10-29")
        assertNotNull(SmartStudyHint.parse(base))
        for (bad in listOf(base+ ("version" to "2"),base+("job_id" to "bad"),base+("local_day" to "2026-02-30")))
            assertNull(SmartStudyHint.parse(bad))
    }
}
