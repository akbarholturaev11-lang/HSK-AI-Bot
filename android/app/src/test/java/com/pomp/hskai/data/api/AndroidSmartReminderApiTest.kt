package com.pomp.hskai.data.api

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.network.apiCall
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.*
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

class AndroidSmartReminderApiTest {
    private val json=Json { ignoreUnknownKeys=true; explicitNulls=false }

    @Test fun `canonical settings HTTP contains only current-device intent and explicit revision`() = runTest {
        val server=MockWebServer();server.start()
        try {
            val api=Retrofit.Builder().baseUrl(server.url("/"))
                .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
                .build().create(AndroidSmartReminderApi::class.java)
            server.enqueue(MockResponse().setBody("""{"ok":true,"revision":0,"master_enabled":null,"time_mode":"auto","timezone_name":null,"channels":{"android":{"this_device_consent":"unknown"}}}"""))
            assertTrue(api.preferences("Bearer synthetic").body()!!.valid())
            assertEquals("/api/v3/android/smart-reminder/preferences",server.takeRequest().path)
            server.enqueue(MockResponse().setBody("""{"ok":true,"request_id":"test","applied_revision":1,"dispatch_allowed":false}"""))
            api.preferences("Bearer synthetic",SmartStudyPreferencePatch("test",0,studyEnabled=false))
            val call=server.takeRequest()
            assertEquals("PATCH",call.method);assertEquals("Bearer synthetic",call.getHeader("Authorization"))
            val body=json.parseToJsonElement(call.body.readUtf8()).jsonObject
            assertEquals(setOf("request_id","expected_revision","study_enabled"),body.keys)
            assertFalse(body["study_enabled"]!!.jsonPrimitive.boolean)
            server.enqueue(MockResponse().setBody("""{"ok":true,"revision":"0"}"""))
            assertTrue(apiCall { api.preferences("Bearer synthetic") } is ApiResult.Failure)
            server.enqueue(MockResponse().setBody("""{"ok":true,"revision":0,"master_enabled":1}"""))
            assertTrue(apiCall { api.preferences("Bearer synthetic") } is ApiResult.Failure)
        } finally {server.shutdown()}
    }

    @Test fun `real HTTP uses exact native study paths and required default fields`() = runTest {
        val server=MockWebServer(); server.start()
        try {
            val api=Retrofit.Builder().baseUrl(server.url("/"))
                .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
                .build().create(AndroidSmartReminderApi::class.java)
            server.enqueue(MockResponse().setBody("""{"ok":true,"version":1,"dispatch_allowed":false,"server_claim_required":true}"""))
            assertTrue(api.mode("Bearer synthetic").body()!!.serverClaimRequired!!)
            assertEquals("/api/v3/android/smart-reminder/mode",server.takeRequest().path)
            server.enqueue(MockResponse().setBody("""{"ok":true,"version":1,"generation":2}"""))
            api.observe("Bearer synthetic",SmartStudyObservation(expectedGeneration=1,notificationsAllowed=false))
            val observation=server.takeRequest()
            assertEquals("PATCH",observation.method)
            assertEquals("Bearer synthetic",observation.getHeader("Authorization"))
            val body=json.parseToJsonElement(observation.body.readUtf8()).jsonObject
            assertEquals(setOf("expected_generation","protocol_version","autonomous_study_disabled","study_notifications_allowed"),body.keys)
            assertEquals(1,body["protocol_version"]!!.jsonPrimitive.int)
            assertTrue(body["autonomous_study_disabled"]!!.jsonPrimitive.boolean)
            assertFalse(body["study_notifications_allowed"]!!.jsonPrimitive.boolean)
            val job="00000000-0000-4000-8000-000000000001"
            server.enqueue(MockResponse().setBody("""{"ok":true,"version":1,"dispatch_allowed":false}"""))
            api.claim("Bearer synthetic",job,SmartStudyClaim(requestId=job,localEpoch=job,
                capabilityGeneration=2,preferenceRevision=3,grantEpoch=4))
            val claim=server.takeRequest()
            assertEquals("/api/v3/android/smart-reminder/jobs/$job/claim",claim.path)
            val fields=json.parseToJsonElement(claim.body.readUtf8()).jsonObject
            assertEquals(setOf("version","request_id","local_epoch","capability_generation","preference_revision","grant_epoch","practice_target"),fields.keys)
            assertEquals(1,fields["version"]!!.jsonPrimitive.int)
            assertTrue(fields["practice_target"]!!.jsonPrimitive.boolean) // D34: this build opens Practice
            server.enqueue(MockResponse().setBody("""{"ok":true,"version":1}"""))
            api.receipt("Bearer synthetic",job,SmartStudyReceipt(grantId=job,receiptId=job,localEpoch=job,outcome="client_outcome_unknown"))
            val receipt=server.takeRequest()
            assertEquals("/api/v3/android/smart-reminder/jobs/$job/receipt",receipt.path)
            assertEquals("client_outcome_unknown",json.parseToJsonElement(receipt.body.readUtf8()).jsonObject["outcome"]!!.jsonPrimitive.content)
            server.enqueue(MockResponse().setBody("""{"ok":true,"version":1,"dispatch_allowed":"true"}"""))
            assertTrue(apiCall { api.due("Bearer synthetic") } is ApiResult.Failure)
            server.enqueue(MockResponse().setBody("""{"ok":true,"version":"1","server_claim_required":false}"""))
            assertTrue(apiCall { api.mode("Bearer synthetic") } is ApiResult.Failure)
        } finally { server.shutdown() }
    }

    @Test fun `claim message is optional and old shapes still decode`() {
        val base = """{"ok":true,"version":1,"dispatch_allowed":true,"job_id":"j","lesson_order":5"""
        assertNull(json.decodeFromString(SmartStudyGrant.serializer(), "$base}").message)
        val grant = json.decodeFromString(SmartStudyGrant.serializer(),
            base + ""","message":{"situation":"long_break","content_key":"long_break.v2","title":"T","body":"B","extra":1}}""")
        val message = grant.message!!
        assertEquals(SmartStudyMessage("long_break", "long_break.v2", "T", "B"), message)
        assertTrue(message.usable()); assertTrue(message.worried())
        assertFalse(message.copy(situation = "daily").worried())
        assertFalse(message.copy(situation = null).worried())
        val custom = json.decodeFromString(SmartStudyGrant.serializer(),
            base + ""","message":{"situation":null,"content_key":null,"title":"T","body":"Admin 5"}}""").message!!
        assertTrue(custom.usable()); assertFalse(custom.worried())
        assertFalse(SmartStudyMessage(title = "", body = "B").usable())
    }
}
