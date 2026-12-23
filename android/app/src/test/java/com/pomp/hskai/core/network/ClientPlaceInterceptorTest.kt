package com.pomp.hskai.core.network

import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ClientPlaceInterceptorTest {
    @Test
    fun `the Android API hears the build and the time zone and nothing else does`() {
        MockWebServer().use { server ->
            repeat(2) { server.enqueue(MockResponse()) }
            val client = OkHttpClient.Builder()
                .addInterceptor(ClientPlaceInterceptor("play") { "Asia/Dushanbe" }).build()
            for (path in listOf("/api/v3/android/course/map", "/assets/panda.png")) {
                client.newCall(Request.Builder().url(server.url(path)).build()).execute().close()
            }
            val course = server.takeRequest()
            assertEquals("play", course.getHeader("X-HSK-Android-Channel"))
            assertEquals("Asia/Dushanbe", course.getHeader("X-HSK-Time-Zone"))
            val picture = server.takeRequest()
            assertNull(picture.getHeader("X-HSK-Android-Channel"))
            assertNull(picture.getHeader("X-HSK-Time-Zone"))
        }
    }
}
