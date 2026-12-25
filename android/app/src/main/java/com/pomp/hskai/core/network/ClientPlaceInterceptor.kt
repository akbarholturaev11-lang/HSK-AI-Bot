package com.pomp.hskai.core.network

import java.util.TimeZone
import okhttp3.Interceptor
import okhttp3.Response

/**
 * Which build asks and which time zone the phone uses, on every call to the
 * Android API. The server alone decides by them whether a Pro offer belongs
 * here (`app/services/pro_offer.py`); the app keeps no list of countries.
 */
class ClientPlaceInterceptor(
    private val channel: String,
    private val zone: () -> String = { TimeZone.getDefault().id },
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        if (!request.url.encodedPath.startsWith("/api/v3/android/")) return chain.proceed(request)
        return chain.proceed(
            request.newBuilder()
                .header("X-HSK-Android-Channel", channel)
                .header("X-HSK-Time-Zone", zone().filter { it in '!'..'~' }.take(64))
                .build(),
        )
    }
}
