package com.pomp.hskai.data.api

import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.*
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

class AndroidAuthApiTest {
    @Test fun `website proof request is a bearer POST with no credential URL fields`() = runTest {
        val server = MockWebServer()
        server.start()
        try {
            val api = Retrofit.Builder().baseUrl(server.url("/"))
                .addConverterFactory(Json.asConverterFactory("application/json".toMediaType()))
                .build().create(AndroidAuthApi::class.java)
            server.enqueue(MockResponse().setBody("""{"ok":true,"url":"https://hskai.app/iphone-pwa/handoff#t=proof","expires_in":120}"""))
            val reply = api.websiteHandoff("Bearer synthetic-native", WebsiteHandoffRequest("/uz/"))
            assertTrue(reply.body()!!.ok)
            assertEquals(120, reply.body()!!.expiresIn)
            val call = server.takeRequest()
            assertEquals("POST", call.method)
            assertEquals("/api/v3/android-auth/website-handoff", call.path)
            assertEquals("Bearer synthetic-native", call.getHeader("Authorization"))
            assertEquals("""{"destination":"/uz/"}""", call.body.readUtf8())
        } finally { server.shutdown() }
    }
}
