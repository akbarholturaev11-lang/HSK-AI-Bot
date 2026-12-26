package com.pomp.hskai.feature.subscription

import android.content.Context
import android.content.res.Configuration
import android.graphics.Bitmap
import android.util.Base64
import java.io.ByteArrayOutputStream
import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivityResultRegistryOwner
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.onAllNodesWithContentDescription
import android.net.Uri
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.printToString
import androidx.lifecycle.ViewModelProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.navigation.SessionViewModelStoreOwner
import com.pomp.hskai.core.testing.bringActivityToForeground
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidFeatureApi
import com.pomp.hskai.data.api.PaymentDecisionStatusResponse
import com.pomp.hskai.data.api.SubscriptionQrDto
import com.pomp.hskai.data.api.SubscriptionCheckoutEventResponse
import com.pomp.hskai.data.api.SubscriptionCheckoutOverviewDto
import com.pomp.hskai.data.api.SubscriptionPendingDto
import com.pomp.hskai.data.api.SubscriptionPriceDto
import com.pomp.hskai.data.api.SubscriptionQuoteDto
import com.pomp.hskai.data.api.SubscriptionQuoteRequest
import com.pomp.hskai.data.api.SubscriptionQuoteResponse
import com.pomp.hskai.data.api.SubscriptionSubmitRequest
import com.pomp.hskai.data.api.SubscriptionSubmitResponse
import com.pomp.hskai.data.repository.FeatureRepository
import java.io.File
import java.lang.reflect.Proxy
import java.util.Locale
import kotlinx.coroutines.runBlocking
import kotlin.coroutines.Continuation
import kotlin.coroutines.intrinsics.COROUTINE_SUSPENDED
import kotlin.coroutines.resume
import org.junit.After
import org.junit.Before
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import retrofit2.Response

/** Exercises the real host with the same session owner used by MainActivity. */
@RunWith(org.junit.runners.Parameterized::class)
class SheetBackProbe(private val round: Int) {
    companion object {
        @JvmStatic @org.junit.runners.Parameterized.Parameters(name = "{0}") fun rounds() = (1..40).toList()
    }

    @get:Rule
    val compose = createAndroidComposeRule<ComponentActivity>()

    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private var auditLanguage = "uz"
    private var auditFontScale = 1f
    private var auditWallets = false
    private var decisionStatus = "pending"
    private val copy: Context get() = context.createConfigurationContext(
        Configuration(context.resources.configuration).apply { setLocale(Locale.forLanguageTag(auditLanguage)) },
    )
    private val owner = SessionViewModelStoreOwner()
    private val origin = mutableStateOf("profile_subscription")
    private val visible = mutableStateOf(true)
    private val requestedOrigins = mutableListOf<String>()
    private val providerOrigins = mutableListOf<String>()
    private val quoteRequests = mutableListOf<SubscriptionQuoteRequest>()
    private val submitRequests = mutableListOf<SubscriptionSubmitRequest>()
    private var pending: SubscriptionPendingDto? = null
    private var closeCount = 0
    private var deferSubmit = false
    private var allManualPlans = false
    private var regionalCheckout = false
    private var originalPaymentRegion: String? = null
    @Volatile private var submitContinuation: Continuation<Any?>? = null

    @Before
    fun prepareSavedPaymentRegion() {
        // The fake quote is TJS-only. Model a returning customer who has
        // already confirmed Tajikistan so no UZS currency refresh is needed.
        // Region-picking UX is tested separately; these tests exercise the
        // product/quote/receipt and stale-result navigation contracts.
        val settings = (context.applicationContext as HskAiApplication).appSettings
        runBlocking {
            originalPaymentRegion = settings.paymentRegion()
            settings.setPaymentRegion("tj")
        }
    }

    @After
    fun tearDown() {
        compose.runOnIdle { owner.clear() }
        val app = context.applicationContext as HskAiApplication
        runBlocking {
            val old = originalPaymentRegion
            if (old == null) app.appSettings.clearPaymentRegion()
            else app.appSettings.setPaymentRegion(old)
        }
        app.paymentDecisionMonitor.clear()
    }

    private fun repository(): FeatureRepository {
        val api = Proxy.newProxyInstance(
            AndroidFeatureApi::class.java.classLoader,
            arrayOf(AndroidFeatureApi::class.java),
        ) { _, method, args ->
            when (method.name) {
                "checkoutOverview" -> {
                    val requestOrigin = args[1] as String
                    // These are actual origins accepted by the backend contract.
                    require(requestOrigin in setOf("profile_subscription", "hsk30_content"))
                    requestedOrigins += requestOrigin
                    val mode = if (requestOrigin == "hsk30_content") "hsk30_unlock" else "subscription"
                    val plan = if (mode == "hsk30_unlock") mode else "1_month"
                    Response.success(SubscriptionCheckoutOverviewDto(
                        ok = true,
                        language = auditLanguage,
                        mode = mode,
                        preferredCurrency = "TJS",
                        displayCurrency = "TJS",
                        attemptId = "android-test-attempt-$requestOrigin",
                        checkoutAllowed = pending == null,
                        pendingPayment = pending,
                        prices = if (regionalCheckout) mapOf(
                            "visa" to mapOf("1_month" to SubscriptionPriceDto(baseAmount = 10, finalAmount = 10, currency = "TJS")),
                            "alipay" to mapOf("1_month" to SubscriptionPriceDto(baseAmount = 20, finalAmount = 20, currency = "CNY")),
                        ) else if (auditWallets) listOf("alipay", "wechat").associateWith {
                            mapOf("1_month" to SubscriptionPriceDto(baseAmount = 10, finalAmount = 10, currency = "CNY"))
                        } else if (pending == null) mapOf("visa" to (if (allManualPlans && mode == "subscription")
                            listOf("1_month", "10_days", "3_months").associateWith {
                                SubscriptionPriceDto(baseAmount = 10, finalAmount = 10, currency = "TJS")
                            }
                        else mapOf(plan to SubscriptionPriceDto(
                            baseAmount = 10, finalAmount = 10, currency = "TJS",
                        )))) else emptyMap(),
                    ))
                }
                "checkoutQuote" -> {
                    quoteRequests += args[1] as SubscriptionQuoteRequest
                    Response.success(SubscriptionQuoteResponse(
                        ok = true,
                        quote = SubscriptionQuoteDto(
                            payAmount = "10", payCurrency = if (auditWallets) "CNY" else "TJS", paymentDetails = "TEST RECEIPT CHECKOUT",
                            qr = if (auditWallets) SubscriptionQrDto(available = true, imageDataUrl = fixtureQr()) else null,
                        ),
                    ))
                }
                "checkoutPaymentStatus" -> Response.success(PaymentDecisionStatusResponse(ok = true,
                    paymentId = 71, status = decisionStatus, planType = pending?.planType ?: "1_month"))
                "checkoutEvent" -> Response.success(SubscriptionCheckoutEventResponse(ok = true))
                "checkoutSubmit" -> {
                    submitRequests += args[1] as SubscriptionSubmitRequest
                    if (deferSubmit) {
                        @Suppress("UNCHECKED_CAST")
                        val continuation = args.last() as Continuation<Any?>
                        submitContinuation = continuation
                        COROUTINE_SUSPENDED
                    } else Response.success(SubscriptionSubmitResponse(
                        ok = true, paymentId = 71, status = "pending", provisionalAccess = true,
                    ))
                }
                else -> error("Unexpected endpoint: ${method.name}")
            }
        } as AndroidFeatureApi
        return FeatureRepository(api, { ApiResult.Success("test-token") })
    }

    private fun show(limitOffer: Boolean = false, telemetry: ProCheckoutTelemetry? = null, providerBlock: LavaBlock? = null) {
        val repository = repository()
        // All checkout calls belong to the synthetic authenticated account.
        // The real app auth has no credential in this fixture and would clear
        // its saved payment region, causing a spurious HSK30 country prompt.
        val provider = object : AndroidLavaApi {
            override suspend fun providerOverview(auth: String, body: LavaContext): Response<LavaOverview> {
                check(auth == "Bearer test-token")
                providerOrigins += body.origin
                return Response.success(LavaOverview(ok = true, lava = providerBlock))
            }
            override suspend fun start(auth: String, body: LavaStart): Response<LavaReply> = error("Unexpected Lava start")
            override suspend fun status(auth: String, body: LavaId): Response<LavaReply> = error("Unexpected Lava status")
            override suspend fun cancel(auth: String, body: Map<String, String>): Response<LavaReply> = error("Unexpected Lava cancel")
            override suspend fun exitOffer(auth: String, body: ExitAction): Response<ExitReply> = error("Unexpected Lava offer")
        }
        val providerRepository = LavaCheckoutRepository(provider, { ApiResult.Success("test-token") },
            origin = "profile_subscription")
        compose.setContent {
            val registryOwner = checkNotNull(LocalActivityResultRegistryOwner.current)
            CompositionLocalProvider(LocalActivityResultRegistryOwner provides registryOwner, LocalContext provides copy, LocalConfiguration provides copy.resources.configuration,
                LocalDensity provides Density(LocalDensity.current.density, auditFontScale)) {
            PompHskAiTheme {
                if (visible.value) {
                    DirectSubscriptionCheckoutHost(
                        repository = repository,
                        viewModelStoreOwner = owner,
                        origin = origin.value,
                        providerRepositoryOverride = providerRepository,
                        limitOffer = limitOffer,
                        telemetryOverride = telemetry,
                        onClose = {
                            closeCount++
                            visible.value = false
                        },
                    )
                }
            }
        }
        }
        compose.waitUntil(10_000) { if (providerBlock != null) providerOrigins.isNotEmpty() else requestedOrigins.isNotEmpty() }
        compose.waitForIdle()
    }

    private fun fixtureQr(): String {
        val image = Bitmap.createBitmap(80, 80, Bitmap.Config.ARGB_8888)
        for (x in 0 until 80) for (y in 0 until 80)
            image.setPixel(x, y, if ((x / 8 + y / 8) % 2 == 0) android.graphics.Color.BLACK else android.graphics.Color.WHITE)
        val bytes = ByteArrayOutputStream(); image.compress(Bitmap.CompressFormat.PNG, 100, bytes); image.recycle()
        return "data:image/png;base64," + Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP)
    }
    private fun expectPlan(resource: Int) {
        val text = copy.getString(resource)
        compose.waitUntil(10_000) {
            compose.onAllNodesWithText(text).fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithText(text).assertIsDisplayed()
    }

    private val seen = java.util.Collections.synchronizedList(mutableListOf<String>())
    private val t0 = android.os.SystemClock.uptimeMillis()
    private fun note(what: String) { seen += "+${android.os.SystemClock.uptimeMillis() - t0} $what" }
    private fun shell(command: String, keep: (String) -> Boolean): String =
        android.os.ParcelFileDescriptor.AutoCloseInputStream(InstrumentationRegistry.getInstrumentation().uiAutomation
            .executeShellCommand(command)).bufferedReader().readLines().filter(keep).takeLast(14).joinToString(" | ") { it.trim() }
    private fun focus() = shell("dumpsys window displays") { "mCurrentFocus" in it || "mFocusedApp" in it || "mInputMethodTarget" in it || "imeLayeringTarget" in it }
    private fun provider(view: android.view.View): android.view.Window? = when {
        view is androidx.compose.ui.window.DialogWindowProvider -> view.window
        view is android.view.ViewGroup -> (0 until view.childCount).firstNotNullOfOrNull { provider(view.getChildAt(it)) }
        else -> null
    }
    private fun spy(name: String, window: android.view.Window) {
        val real = window.callback ?: return
        window.callback = object : android.view.Window.Callback by real {
            override fun dispatchKeyEvent(event: android.view.KeyEvent): Boolean {
                val used = real.dispatchKeyEvent(event)
                note("$name key ${event.action} code ${event.keyCode} canceled ${event.isCanceled} tracking ${event.isTracking} used $used")
                return used
            }
            override fun onWindowFocusChanged(hasFocus: Boolean) { note("$name focus $hasFocus"); real.onWindowFocusChanged(hasFocus) }
        }
    }
    private fun windows(): String {
        var text = ""
        InstrumentationRegistry.getInstrumentation().runOnMainSync {
            text = android.view.inspector.WindowInspector.getGlobalWindowViews().joinToString { "${it.javaClass.simpleName}(focus=${it.hasWindowFocus()}, sheet=${provider(it) != null}, shown=${it.isShown})" }
        }
        return text
    }
    private fun actions() = runCatching { compose.onAllNodes(androidx.compose.ui.test.isRoot()).printToString(maxDepth = 40).lines()
        .filter { "Actions" in it || "PaneTitle" in it || "Text = '[${copy.getString(R.string.sub_help_title)}" in it }.joinToString(" | ") { it.trim() } }.getOrElse { it.toString() }
    private fun open() = compose.onAllNodesWithText(copy.getString(R.string.sub_help_title)).fetchSemanticsNodes().isNotEmpty()

    @Test fun supportSheetBack() {
        show(); expectPlan(R.string.sub_plan_1)
        compose.bringActivityToForeground()
        compose.runOnUiThread { spy("activity", compose.activity.window) }
        note("click"); compose.onNodeWithTag("checkout-support").performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_help_title)).assertIsDisplayed()
        InstrumentationRegistry.getInstrumentation().runOnMainSync {
            android.view.inspector.WindowInspector.getGlobalWindowViews().firstNotNullOfOrNull { provider(it) }?.let { spy("sheet", it) } ?: note("no sheet window")
        }
        compose.waitForIdle(); InstrumentationRegistry.getInstrumentation().waitForIdleSync(); Thread.sleep(300)
        requireNotNull(InstrumentationRegistry.getInstrumentation().uiAutomation.takeScreenshot())
        InstrumentationRegistry.getInstrumentation().waitForIdleSync()
        val before = "${windows()} // ${actions()}"
        note("press")
        androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.isRoot())
            .inRoot(com.pomp.hskai.core.testing.focusedDialogRoot())
            .perform(androidx.test.espresso.action.ViewActions.pressBack())
        note("pressed")
        val closed = runCatching { compose.waitUntil(5_000) { !open() } }.isSuccess
        note("closed $closed")
        if (closed) { android.util.Log.i("SheetProbe", "round $round ok: ${seen.joinToString("; ")}"); return }
        val report = StringBuilder("round $round STUCK\n  before: $before\n  after: ${windows()} // ${actions()}\n  system: ${focus()}\n")
        InstrumentationRegistry.getInstrumentation().sendKeyDownUpSync(android.view.KeyEvent.KEYCODE_BACK)
        val second = runCatching { compose.waitUntil(5_000) { !open() } }.isSuccess
        note("second press closed $second")
        report.append("  events: ${seen.joinToString("; ")}\n")
        report.append("  log: ${shell("logcat -d -t 400") { l -> listOf("InputDispatcher", "InputMethod", "Dropping", "ViewRootImpl", "WindowOnBack", "CoreBack", "ANR").any { it in l } }}")
        report.toString().chunked(3000).forEach { android.util.Log.e("SheetProbe", it) }
        throw AssertionError(report.toString())
    }

}
