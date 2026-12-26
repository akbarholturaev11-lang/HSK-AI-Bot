package com.pomp.hskai.core.auth

import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.storage.CredentialStore
import com.pomp.hskai.data.api.WebsiteHandoffRequest
import com.pomp.hskai.data.api.WebsiteHandoffResponse
import com.pomp.hskai.data.api.AndroidAuthApi
import com.pomp.hskai.data.api.BootstrapResponse
import com.pomp.hskai.data.api.BootstrapUser
import com.pomp.hskai.data.api.LinkStartRequest
import com.pomp.hskai.data.api.LinkStartResponse
import com.pomp.hskai.data.api.LinkStatusRequest
import com.pomp.hskai.data.api.LinkStatusResponse
import com.pomp.hskai.data.api.RefreshRequest
import com.pomp.hskai.data.api.RefreshResponse
import com.pomp.hskai.data.api.RevokeRequest
import com.pomp.hskai.data.api.RevokeResponse
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Response

private class FakeCredentialStore(
    var storedRefresh: String? = null,
    var storedAccount: String? = null,
) : CredentialStore {
    var clearSessionCalls = 0
    var clearEverythingCalls = 0
    val savedTokens = mutableListOf<String>()

    override suspend fun installationKey(): String = "installation-key-" + "k".repeat(40)

    override suspend fun refreshToken(): String? = storedRefresh

    override suspend fun saveRefreshToken(token: String) {
        savedTokens += token
        storedRefresh = token
    }

    override suspend fun cachedAccount(): String? = storedAccount

    override suspend fun saveCachedAccount(value: String) {
        storedAccount = value
    }

    override suspend fun clearSession() {
        clearSessionCalls++
        storedRefresh = null
        storedAccount = null
    }

    override suspend fun clearEverything() {
        clearEverythingCalls++
        storedRefresh = null
        storedAccount = null
    }
}

private fun <T> errorResponse(code: Int, body: String): Response<T> =
    Response.error(code, body.toResponseBody("application/json".toMediaType()))

private open class FakeAuthApi : AndroidAuthApi {
    override suspend fun websiteHandoff(authorization: String, body: WebsiteHandoffRequest): Response<WebsiteHandoffResponse> =
        error("Unexpected website handoff")

    override suspend fun startLink(body: LinkStartRequest): Response<LinkStartResponse> =
        throw NotImplementedError()

    override suspend fun linkStatus(body: LinkStatusRequest): Response<LinkStatusResponse> =
        throw NotImplementedError()

    override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
        throw NotImplementedError()

    override suspend fun revoke(
        authorization: String,
        body: RevokeRequest,
    ): Response<RevokeResponse> = Response.success(RevokeResponse(ok = true))

    override suspend fun bootstrap(
        authorization: String,
        appVersion: String,
    ): Response<BootstrapResponse> = throw NotImplementedError()
}

/**
 * `as ApiResult.Success` needs an explicit type argument, so these helpers keep
 * the assertions readable without repeating it at every call site.
 */
@Suppress("UNCHECKED_CAST")
private fun <T> ApiResult<T>.success(): T = (this as ApiResult.Success<T>).value

private fun ApiResult<*>.failure(): ApiError = (this as ApiResult.Failure).error

@OptIn(ExperimentalCoroutinesApi::class)
class AuthRepositoryTest {

    private var clock = 1_000_000L

    private fun repository(api: AndroidAuthApi, store: CredentialStore) =
        AuthRepository(api, store, appVersion = "1.0.0", now = { clock })

    @Test fun `widget privacy fence precedes new credentials even when persistence is interrupted`() = runTest {
        var cleared = false
        var linked = false
        val backing = FakeCredentialStore(storedRefresh = "old-account")
        val interrupted = object : CredentialStore by backing {
            override suspend fun saveRefreshToken(token: String) {
                assertTrue("Old widget must be cleared before new credentials persist", cleared)
                throw IllegalStateException("simulated credential interruption")
            }
        }
        val api = object : FakeAuthApi() {
            override suspend fun linkStatus(body: LinkStatusRequest): Response<LinkStatusResponse> =
                Response.success(LinkStatusResponse(ok = true, status = "linked", accessToken = "new-access",
                    refreshToken = "new-refresh", accessExpiresIn = 900))
        }
        val repository = AuthRepository(api, interrupted, "test", now = { clock },
            onSessionReplacing = { cleared = true }, onSessionLinked = { linked = true })
        try { repository.pollLink(pendingLink()); error("Expected interruption") }
        catch (expected: IllegalStateException) { assertEquals("simulated credential interruption", expected.message) }
        assertTrue(cleared)
        assertTrue(!linked)
        assertTrue(backing.savedTokens.isEmpty())
    }

    @Test fun `checkout country lifecycle hooks run on account replacement and revocation`() = runTest {
        var paymentRegion: String? = "ru"
        var replacementCalls = 0
        var clearedCalls = 0
        val backing = FakeCredentialStore(storedRefresh = "old-account")
        val store = object : CredentialStore by backing {
            override suspend fun saveRefreshToken(token: String) {
                assertNull("Previous account's region must be cleared before credentials are replaced", paymentRegion)
                backing.saveRefreshToken(token)
            }
        }
        val api = object : FakeAuthApi() {
            override suspend fun linkStatus(body: LinkStatusRequest): Response<LinkStatusResponse> =
                Response.success(LinkStatusResponse(ok = true, status = "linked", accessToken = "new-access",
                    refreshToken = "new-refresh", accessExpiresIn = 900))
        }
        val repository = AuthRepository(api, store, "test", now = { clock },
            onSessionReplacing = { replacementCalls++; paymentRegion = null },
            onSessionCleared = { clearedCalls++; paymentRegion = null })

        assertEquals(true, repository.pollLink(pendingLink()).success())
        assertEquals(1, replacementCalls)
        assertNull(paymentRegion)
        assertEquals("new-refresh", backing.storedRefresh)

        paymentRegion = "cn"
        repository.invalidateSession()
        assertEquals(1, clearedCalls)
        assertNull(paymentRegion)
        assertNull(backing.storedRefresh)
        assertEquals(AuthState.Unauthenticated, repository.state.value)
    }

    @Test fun `an old widget rejection cannot clear a replacement authenticated session`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "refresh-A")
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                Response.success(RefreshResponse(ok = true, accessToken = "access-" + body.refreshToken,
                    accessExpiresIn = 900, refreshToken = "rotated-" + body.refreshToken))
        }
        val repository = repository(api, store)
        val old = repository.authenticatedSession().success()
        repository.invalidateSession()
        store.storedRefresh = "refresh-B"
        val replacement = repository.authenticatedSession().success()
        assertTrue(old.generation != replacement.generation)
        repository.invalidateSessionIfCurrent(old.generation)
        assertTrue(repository.sessionIsCurrent(replacement.generation))
        var accepted = false
        assertTrue(repository.withCurrentSession(replacement.generation) { accepted = true })
        assertTrue(accepted)
        assertTrue(!repository.withCurrentSession(old.generation) { error("Stale acceptance") })
        assertEquals(replacement.token, repository.authenticatedSession().success().token)
        repository.invalidateSessionIfCurrent(replacement.generation)
        assertTrue(!repository.sessionIsCurrent(replacement.generation))
        assertNull(store.storedRefresh)
    }

    @Test
    fun `link start surfaces the display code without leaking the polling secret into it`() =
        runTest {
            val api = object : FakeAuthApi() {
                override suspend fun startLink(
                    body: LinkStartRequest,
                ): Response<LinkStartResponse> {
                    assertEquals("android", body.platform)
                    return Response.success(
                        LinkStartResponse(
                            ok = true,
                            status = "pending",
                            linkRequestId = "3f2504e0-4f89-11d3-9a0c-0305e82c3301",
                            displayCode = "HSK4827X",
                            pollingSecret = "s".repeat(43),
                            botDeepLink = "https://t.me/darsi_chini_bot?start=desktop_link",
                            expiresIn = 600,
                        )
                    )
                }
            }

            val result = repository(api, FakeCredentialStore()).startLink()

            val pending = result.success()
            assertEquals("HSK4827X", pending.displayCode)
            // The security property the desktop flow established.
            assertTrue(pending.displayCode !in pending.botDeepLink)
            assertEquals(clock + 600_000L, pending.expiresAtMillis)
        }

    @Test
    fun `pending poll does not persist anything`() = runTest {
        val store = FakeCredentialStore()
        val api = object : FakeAuthApi() {
            override suspend fun linkStatus(
                body: LinkStatusRequest,
            ): Response<LinkStatusResponse> = Response.success(
                LinkStatusResponse(ok = true, status = "pending", expiresIn = 540)
            )
        }

        val result = repository(api, store).pollLink(pendingLink())

        assertEquals(false, result.success())
        assertTrue(store.savedTokens.isEmpty())
        assertNull(store.storedRefresh)
    }

    @Test
    fun `approved poll persists the refresh token before returning`() = runTest {
        val store = FakeCredentialStore()
        val api = object : FakeAuthApi() {
            override suspend fun linkStatus(
                body: LinkStatusRequest,
            ): Response<LinkStatusResponse> = Response.success(
                LinkStatusResponse(
                    ok = true,
                    status = "linked",
                    accessToken = "access-1",
                    accessExpiresIn = 900,
                    refreshToken = "pomp_r1_first",
                    refreshExpiresIn = 2_592_000,
                )
            )
        }

        val result = repository(api, store).pollLink(pendingLink())

        assertEquals(true, result.success())
        assertEquals(listOf("pomp_r1_first"), store.savedTokens)
    }

    @Test
    fun `a valid access token is reused instead of refreshing again`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val refreshes = AtomicInteger()
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> {
                refreshes.incrementAndGet()
                return Response.success(
                    RefreshResponse(
                        ok = true,
                        accessToken = "access-1",
                        accessExpiresIn = 900,
                        refreshToken = "pomp_r1_second",
                        refreshExpiresIn = 2_592_000,
                    )
                )
            }
        }
        val repository = repository(api, store)

        assertEquals("access-1", repository.accessToken().success())
        assertEquals("access-1", repository.accessToken().success())

        assertEquals(1, refreshes.get())
        assertEquals(listOf("pomp_r1_second"), store.savedTokens)
    }

    @Test
    fun `an expiring access token is refreshed early`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val issued = AtomicInteger()
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                Response.success(
                    RefreshResponse(
                        ok = true,
                        accessToken = "access-${issued.incrementAndGet()}",
                        accessExpiresIn = 900,
                        refreshToken = "pomp_r1_${issued.get()}",
                        refreshExpiresIn = 2_592_000,
                    )
                )
        }
        val repository = repository(api, store)

        assertEquals("access-1", repository.accessToken().success())
        // Inside the 30s safety skew before expiry.
        clock += 880_000L
        assertEquals("access-2", repository.accessToken().success())
        assertEquals(2, issued.get())
    }

    /** The update wall replaced the course while its first refresh was in flight, and the learner was signed out. */
    @Test
    fun `a screen that closes during a refresh does not lose the new token`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> {
                assertEquals("pomp_r1_first", body.refreshToken)
                delay(50)
                return Response.success(
                    RefreshResponse(
                        ok = true,
                        accessToken = "access-1",
                        accessExpiresIn = 900,
                        refreshToken = "pomp_r1_second",
                        refreshExpiresIn = 2_592_000,
                    )
                )
            }
        }
        val repository = repository(api, store)

        val screen = launch { repository.accessToken() }
        delay(10)
        screen.cancelAndJoin()

        assertEquals("pomp_r1_second", store.refreshToken())
        // The next screen goes on with the kept pair instead of asking again.
        assertEquals("access-1", repository.accessToken().success())
    }

    @Test
    fun `concurrent callers trigger exactly one refresh`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val refreshes = AtomicInteger()
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> {
                refreshes.incrementAndGet()
                delay(50)
                return Response.success(
                    RefreshResponse(
                        ok = true,
                        accessToken = "access-1",
                        accessExpiresIn = 900,
                        refreshToken = "pomp_r1_second",
                        refreshExpiresIn = 2_592_000,
                    )
                )
            }
        }
        val repository = repository(api, store)

        val results = (1..8).map { async { repository.accessToken() } }.awaitAll()

        assertEquals(1, refreshes.get())
        results.forEach {
            assertEquals("access-1", it.success())
        }
        // Reusing a rotated token would revoke the session server-side, so
        // exactly one rotation must have been persisted.
        assertEquals(listOf("pomp_r1_second"), store.savedTokens)
    }

    @Test
    fun `refresh reuse detection clears the local session`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_replayed")
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                errorResponse(
                    401,
                    """{"ok":false,"error":"desktop_refresh_reuse_detected"}""",
                )
        }

        val repository = repository(api, store)
        val result = repository.accessToken()

        assertEquals(ApiError.SessionExpired, result.failure())
        assertEquals(1, store.clearSessionCalls)
        assertNull(store.storedRefresh)
        assertEquals(AuthState.Unauthenticated, repository.state.value)
    }

    @Test
    fun `bootstrap without a stored token reports unauthenticated`() = runTest {
        val repository = repository(FakeAuthApi(), FakeCredentialStore())

        val result = repository.bootstrap()

        assertEquals(ApiError.SessionExpired, result.failure())
        assertEquals(AuthState.Unauthenticated, repository.state.value)
    }

    @Test
    fun `offline cold start keeps credentials and succeeds when retried`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        var offline = true
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> {
                if (offline) throw java.io.IOException("offline")
                return Response.success(
                    RefreshResponse(
                        ok = true,
                        accessToken = "access-1",
                        accessExpiresIn = 900,
                        refreshToken = "pomp_r1_second",
                        refreshExpiresIn = 2_592_000,
                    )
                )
            }

            override suspend fun bootstrap(
                authorization: String,
                appVersion: String,
            ): Response<BootstrapResponse> = Response.success(
                BootstrapResponse(
                    ok = true,
                    authenticated = true,
                    user = BootstrapUser(name = "Akbar", language = "uz", level = "hsk1"),
                )
            )
        }
        val repository = repository(api, store)

        assertEquals(ApiError.Offline, repository.bootstrap().failure())
        assertEquals(AuthState.BootstrapFailed(ApiError.Offline), repository.state.value)
        assertEquals("pomp_r1_first", store.storedRefresh)

        offline = false
        val account = repository.bootstrap().success()
        assertEquals("Akbar", account.displayName)
        assertEquals(AuthState.Authenticated(account), repository.state.value)
    }

    /** Refresh and bootstrap succeed unless [offline] says the network is gone. */
    private class SwitchableApi(var offline: Boolean = false) : FakeAuthApi() {
        override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> {
            if (offline) throw java.io.IOException("offline")
            return Response.success(
                RefreshResponse(
                    ok = true,
                    accessToken = "access-1",
                    accessExpiresIn = 900,
                    refreshToken = "pomp_r1_next",
                    refreshExpiresIn = 2_592_000,
                )
            )
        }

        override suspend fun bootstrap(
            authorization: String,
            appVersion: String,
        ): Response<BootstrapResponse> = Response.success(
            BootstrapResponse(
                ok = true,
                authenticated = true,
                user = BootstrapUser(
                    name = "Akbar",
                    language = "tj",
                    level = "hsk2",
                    accessState = "active",
                    isPaid = true,
                ),
            )
        )
    }

    @Test
    fun `offline start opens the remembered account and reconnects without a blink`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val api = SwitchableApi()
        val account = repository(api, store).bootstrap().success()

        // A cold start later, in the metro.
        api.offline = true
        val coldStart = repository(api, store)
        assertEquals(ApiError.Offline, coldStart.bootstrap().failure())
        assertEquals(AuthState.Offline(account, ApiError.Offline), coldStart.state.value)
        assertEquals("tj", (coldStart.state.value as AuthState.SignedIn).account.language.backendCode)
        assertEquals("pomp_r1_next", store.storedRefresh)

        // Still offline: the state stays where it was instead of dropping to a retry screen.
        coldStart.bootstrap()
        assertEquals(AuthState.Offline(account, ApiError.Offline), coldStart.state.value)

        api.offline = false
        coldStart.bootstrap().success()
        assertEquals(AuthState.Authenticated(account), coldStart.state.value)
    }

    @Test
    fun `a bootstrap call lost after a good refresh also opens offline`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val online = SwitchableApi()
        val account = repository(online, store).bootstrap().success()
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                online.refresh(body)

            override suspend fun bootstrap(
                authorization: String,
                appVersion: String,
            ): Response<BootstrapResponse> = throw java.net.SocketTimeoutException("slow")
        }
        val repository = repository(api, store)

        assertEquals(ApiError.Timeout, repository.bootstrap().failure())
        assertEquals(AuthState.Offline(account, ApiError.Timeout), repository.state.value)
    }

    @Test
    fun `a server that answers with an error never opens the remembered account`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        repository(SwitchableApi(), store).bootstrap().success()
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                errorResponse(503, """{"ok":false,"error":"android_auth_unavailable"}""")
        }
        val repository = repository(api, store)

        val error = repository.bootstrap().failure()

        assertEquals(AuthState.BootstrapFailed(error), repository.state.value)
    }

    @Test
    fun `a corrupt remembered account falls back to the retry screen`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first", storedAccount = "{not json")
        val repository = repository(SwitchableApi(offline = true), store)

        repository.bootstrap()

        assertEquals(AuthState.BootstrapFailed(ApiError.Offline), repository.state.value)
    }

    @Test
    fun `logout forgets the remembered account`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val api = SwitchableApi()
        val repository = repository(api, store)
        repository.bootstrap().success()
        assertTrue(store.storedAccount != null)

        repository.logout()

        assertNull(store.storedAccount)
        api.offline = true
        repository(api, store).let { next ->
            next.bootstrap()
            assertEquals(AuthState.Unauthenticated, next.state.value)
        }
    }

    @Test
    fun `bootstrap publishes the canonical account`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                Response.success(
                    RefreshResponse(
                        ok = true,
                        accessToken = "access-1",
                        accessExpiresIn = 900,
                        refreshToken = "pomp_r1_second",
                        refreshExpiresIn = 2_592_000,
                    )
                )

            override suspend fun bootstrap(
                authorization: String,
                appVersion: String,
            ): Response<BootstrapResponse> {
                assertEquals("Bearer access-1", authorization)
                return Response.success(
                    BootstrapResponse(
                        ok = true,
                        authenticated = true,
                        user = BootstrapUser(
                            name = "Akbar",
                            language = "tj",
                            level = "hsk4",
                            accessState = "active",
                            isPaid = true,
                        ),
                    )
                )
            }
        }
        val repository = repository(api, store)

        val account = repository.bootstrap().success()

        assertEquals("Akbar", account.displayName)
        assertEquals("hsk4", account.level)
        assertTrue(account.isPaid)
        assertEquals("tj", account.language.backendCode)
        assertEquals(AuthState.Authenticated(account), repository.state.value)
    }

    @Test
    fun `a protected endpoint revocation invalidates the authenticated state`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                Response.success(
                    RefreshResponse(
                        ok = true,
                        accessToken = "access-1",
                        accessExpiresIn = 900,
                        refreshToken = "pomp_r1_second",
                        refreshExpiresIn = 2_592_000,
                    )
                )

            override suspend fun bootstrap(
                authorization: String,
                appVersion: String,
            ): Response<BootstrapResponse> = Response.success(
                BootstrapResponse(
                    ok = true,
                    authenticated = true,
                    user = BootstrapUser(name = "Akbar", language = "uz", level = "hsk1"),
                )
            )
        }
        val repository = repository(api, store)
        repository.bootstrap().success()

        repository.invalidateSession()

        assertEquals(AuthState.Unauthenticated, repository.state.value)
        assertNull(store.storedRefresh)
        assertEquals(1, store.clearSessionCalls)
    }

    @Test
    fun `logout clears credentials even when the server cannot be reached`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                Response.success(
                    RefreshResponse(
                        ok = true,
                        accessToken = "access-1",
                        accessExpiresIn = 900,
                        refreshToken = "pomp_r1_second",
                        refreshExpiresIn = 2_592_000,
                    )
                )

            override suspend fun revoke(
                authorization: String,
                body: RevokeRequest,
            ): Response<RevokeResponse> = throw java.io.IOException("offline")
        }
        val repository = repository(api, store)

        repository.logout()

        assertNull(store.storedRefresh)
        assertEquals(1, store.clearSessionCalls)
        assertEquals(AuthState.Unauthenticated, repository.state.value)
    }

    @Test
    fun `unlink wipes the installation identity too`() = runTest {
        val store = FakeCredentialStore(storedRefresh = "pomp_r1_first")
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                Response.success(
                    RefreshResponse(
                        ok = true,
                        accessToken = "access-1",
                        accessExpiresIn = 900,
                        refreshToken = "pomp_r1_second",
                        refreshExpiresIn = 2_592_000,
                    )
                )
        }
        val repository = repository(api, store)

        repository.logout(unlinkDevice = true)

        assertEquals(1, store.clearEverythingCalls)
        assertEquals(0, store.clearSessionCalls)
        assertEquals(AuthState.Unauthenticated, repository.state.value)
    }

    @Test
    fun `late bootstrap cannot relink the widget after logout`() = runTest {
        val started = kotlinx.coroutines.CompletableDeferred<Unit>()
        val finish = kotlinx.coroutines.CompletableDeferred<Unit>()
        val store = FakeCredentialStore(storedRefresh = "refresh")
        var linkedCalls = 0
        var clearedCalls = 0
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                Response.success(RefreshResponse(ok = true, accessToken = "access", accessExpiresIn = 900, refreshToken = "rotated"))
            override suspend fun bootstrap(authorization: String, appVersion: String): Response<BootstrapResponse> {
                started.complete(Unit)
                finish.await()
                return Response.success(BootstrapResponse(ok = true, authenticated = true, user = BootstrapUser(name = "Old account")))
            }
        }
        val repository = AuthRepository(api, store, "test", now = { clock },
            onAuthenticated = { linkedCalls++ }, onSessionCleared = { clearedCalls++ })
        val bootstrap = async { repository.bootstrap() }
        started.await()
        repository.logout()
        finish.complete(Unit)
        assertTrue(bootstrap.await() is ApiResult.Failure)
        assertEquals(AuthState.Unauthenticated, repository.state.value)
        assertEquals(0, linkedCalls)
        assertEquals(1, clearedCalls)
    }

    @Test
    fun `background refresh rejection clears widget session without an Activity`() = runTest {
        var cleared = 0
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest): Response<RefreshResponse> =
                errorResponse(401, "{}")
        }
        val repository = AuthRepository(api, FakeCredentialStore("refresh"), "test", onSessionCleared = { cleared++ })
        assertTrue(repository.accessToken() is ApiResult.Failure)
        assertEquals(1, cleared)
        assertEquals(AuthState.Unauthenticated, repository.state.value)
    }

    @Test
    fun `late link poll cannot restore the account after logout`() = runTest {
        val started = kotlinx.coroutines.CompletableDeferred<Unit>()
        val finish = kotlinx.coroutines.CompletableDeferred<Unit>()
        val store = FakeCredentialStore()
        val api = object : FakeAuthApi() {
            override suspend fun linkStatus(body: LinkStatusRequest): Response<LinkStatusResponse> {
                started.complete(Unit)
                finish.await()
                return Response.success(LinkStatusResponse(ok = true, status = "linked", refreshToken = "late", accessToken = "late-access", accessExpiresIn = 900))
            }
        }
        val repository = AuthRepository(api, store, "test")
        val poll = async { repository.pollLink(pendingLink()) }
        started.await()
        repository.logout()
        finish.complete(Unit)
        assertEquals(false, poll.await().success())
        assertNull(store.storedRefresh)
        assertEquals(AuthState.Unauthenticated, repository.state.value)
    }

    private val websiteUrl = "https://hskai.app/iphone-pwa/handoff#t=web.L3V6Lw." + "s".repeat(43) + "&lang=uz"

    @Test fun `website transfer uses current bearer and opens only server proof`() = runTest {
        var received: WebsiteHandoffRequest? = null
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest) = Response.success(
                RefreshResponse(true, "native-access", 900, "rotated"))
            override suspend fun websiteHandoff(authorization: String, body: WebsiteHandoffRequest): Response<WebsiteHandoffResponse> {
                assertEquals("Bearer native-access", authorization)
                received = body
                return Response.success(WebsiteHandoffResponse(true, websiteUrl, 120))
            }
        }
        val repo = repository(api, FakeCredentialStore("refresh"))
        val opened = mutableListOf<String>()
        assertTrue(repo.openWebsite("https://hskai.app/uz/?utm_source=android") { opened.add(it) } is ApiResult.Success)
        assertEquals("/uz/?utm_source=android", received!!.destination)
        assertEquals(listOf(websiteUrl), opened)
        assertEquals("native-access", repo.accessToken().success())
    }

    @Test fun `the Google Play limit window asks for the subscription window of the same account`() = runTest {
        var received: WebsiteHandoffRequest? = null
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest) = Response.success(
                RefreshResponse(true, "native-access", 900, "rotated"))
            override suspend fun websiteHandoff(authorization: String, body: WebsiteHandoffRequest): Response<WebsiteHandoffResponse> {
                received = body
                return Response.success(WebsiteHandoffResponse(true, websiteUrl, 120))
            }
        }
        val opened = mutableListOf<String>()
        assertTrue(repository(api, FakeCredentialStore("refresh")).openWebsite(PRO_IN_BROWSER_URL) { opened.add(it) } is ApiResult.Success)
        assertEquals("/iphone-pwa/checkout", received!!.destination)
        assertEquals(listOf(websiteUrl), opened)
    }

    @Test fun `late website transfer cannot open after logout or account replacement`() = runTest {
        for (replace in listOf(false, true)) {
            val started = kotlinx.coroutines.CompletableDeferred<Unit>()
            val finish = kotlinx.coroutines.CompletableDeferred<Unit>()
            val api = object : FakeAuthApi() {
                override suspend fun refresh(body: RefreshRequest) = Response.success(RefreshResponse(true, "old-access", 900, "rotated"))
                override suspend fun websiteHandoff(authorization: String, body: WebsiteHandoffRequest): Response<WebsiteHandoffResponse> {
                    started.complete(Unit); finish.await()
                    return Response.success(WebsiteHandoffResponse(true, websiteUrl, 120))
                }
                override suspend fun linkStatus(body: LinkStatusRequest) = Response.success(LinkStatusResponse(
                    ok = true, status = "linked", accessToken = "new-access", refreshToken = "new-refresh", accessExpiresIn = 900))
            }
            val repo = repository(api, FakeCredentialStore("refresh"))
            var opened = false
            val request = async { repo.openWebsite("https://hskai.app/uz/") { opened = true; true } }
            started.await()
            if (replace) repo.pollLink(pendingLink()) else repo.logout()
            finish.complete(Unit)
            assertTrue(request.await() is ApiResult.Failure)
            assertTrue(!opened)
            if (replace) assertEquals("new-access", repo.accessToken().success())
        }
    }

    @Test fun `website failure or untrusted proof never opens ordinary browser fallback`() = runTest {
        for (url in listOf("https://evil.test/", websiteUrl + "&next=evil", websiteUrl.replace("https:", "http:"))) {
            val api = object : FakeAuthApi() {
                override suspend fun refresh(body: RefreshRequest) = Response.success(RefreshResponse(true, "access", 900, "rotated"))
                override suspend fun websiteHandoff(authorization: String, body: WebsiteHandoffRequest) = Response.success(WebsiteHandoffResponse(true, url, 120))
            }
            val repo = repository(api, FakeCredentialStore("refresh"))
            var opened = false
            assertTrue(repo.openWebsite("https://hskai.app/uz/") { opened = true; true } is ApiResult.Failure)
            assertTrue(!opened)
            assertEquals("access", repo.accessToken().success())
        }
        val api = object : FakeAuthApi() {
            override suspend fun refresh(body: RefreshRequest) = Response.success(RefreshResponse(true, "access", 900, "rotated"))
            override suspend fun websiteHandoff(authorization: String, body: WebsiteHandoffRequest): Response<WebsiteHandoffResponse> = errorResponse(503, "{}")
        }
        var opened = false
        assertTrue(repository(api, FakeCredentialStore("refresh")).openWebsite("https://hskai.app/") { opened = true; true } is ApiResult.Failure)
        assertTrue(!opened)
    }

    @Test fun `only first party public pages receive account transfer`() {
        for (url in listOf("https://hskai.app", "https://hskai.app/", "https://hskai.app/tj/news/", "https://hskai.app/ru/guide/subscription/", "https://hskai.app/knowledge/")) assertTrue(websiteDestination(url) != null)
        for (url in listOf("https://hskai.app.evil/uz/", "https://evil@hskai.app/uz/", "https://hskai.app:444/uz/", "http://hskai.app/uz/", "https://hskai.app/privacy", "https://hskai.app/terms", "https://hskai.app/account-deletion", "https://hskai.app/iphone-pwa/checkout", "https://hskai.app/api/v3/auth", "https://hskai.app/uz/#t=secret")) assertNull(url, websiteDestination(url))
    }

    @Test fun `website proof accepts existing bounded Cyrillic campaign labels`() {
        val encoded = java.net.URLEncoder.encode("ё".repeat(80), "UTF-8")
        val labels = listOf("source", "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content")
        val url = websiteUrl + labels.joinToString("") { "&$it=$encoded" }
        assertTrue(url.length > 1600)
        assertTrue(isWebsiteHandoffUrl(url))
    }

    private fun pendingLink() = PendingLink(
        linkRequestId = "3f2504e0-4f89-11d3-9a0c-0305e82c3301",
        displayCode = "HSK4827X",
        pollingSecret = "s".repeat(43),
        botDeepLink = "https://t.me/darsi_chini_bot?start=desktop_link",
        expiresAtMillis = clock + 600_000L,
    )
}
