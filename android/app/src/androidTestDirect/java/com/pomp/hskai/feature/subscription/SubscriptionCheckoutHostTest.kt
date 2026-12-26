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
@RunWith(AndroidJUnit4::class)
class SubscriptionCheckoutHostTest {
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

    @Test fun manualBackReturnsToTheSameProviderMorePage() {
        runBlocking { (context.applicationContext as HskAiApplication).appSettings.setPaymentRegion("other") }
        val plans = listOf(LavaPlan("1_month", 1, 30, "10.00", "USD"),
            LavaPlan("3_months", 3, 90, "27.00", "USD"), LavaPlan("12_months", 12, 365, "90.00", "USD"))
        show(limitOffer = true, providerBlock = LavaBlock(mode = "both", plans = plans))
        compose.onNodeWithText(copy.getString(R.string.lava_other_plans)).performClick()
        compose.onNodeWithText(copy.getString(R.string.checkout_manual)).performClick()
        compose.onNodeWithText(copy.getString(R.string.checkout_limit_title)).assertDoesNotExist()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).performClick()
        compose.onNodeWithText("27.00 USD").assertIsDisplayed()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).performClick()
        compose.onNodeWithText(copy.getString(R.string.checkout_limit_title)).assertIsDisplayed()
        assertEquals(0, closeCount)
    }

    @Test fun changingCountriesAcrossProviderAndManualKeepsTheirOwnPricesWithoutReloading() {
        regionalCheckout = true
        val usd = listOf(LavaPlan("1_month", 1, 30, "10.00", "USD"))
        val rub = usd.map { it.copy(amount = "900.00", currency = "RUB") }
        show(providerBlock = LavaBlock(mode = "both", plans = usd, currency = "USD",
            plans_by_currency = mapOf("USD" to usd, "RUB" to rub)))
        fun selectCountry(previous: String, next: String) {
            fun label(region: String) = "${REGION_FLAGS[region]} ${copy.getString(checkoutCountryLabelId(region))}"
            compose.onNodeWithText(label(previous)).performScrollTo().performClick()
            compose.onAllNodesWithText(label(next)).onLast().performClick()
            compose.waitForIdle()
        }
        selectCountry("other", "ru")
        compose.onNodeWithText("900.00 RUB").assertIsDisplayed()
        selectCountry("ru", "tj")
        compose.onNodeWithText("10 TJS").assertIsDisplayed()
        compose.onNodeWithText("900.00 RUB").assertDoesNotExist()
        selectCountry("tj", "ru")
        compose.onNodeWithText("900.00 RUB").assertIsDisplayed()
        compose.onNodeWithText("10 TJS").assertDoesNotExist()
        selectCountry("ru", "cn")
        compose.onNodeWithText("20 CNY").assertIsDisplayed()
        selectCountry("cn", "ru")
        compose.onNodeWithText("900.00 RUB").assertIsDisplayed()
        assertEquals(1, requestedOrigins.size)
        assertEquals(1, providerOrigins.size)
        assertTrue(quoteRequests.isEmpty())
        assertTrue(submitRequests.isEmpty())
    }

    @Test fun missingManualCountryPricesStayUnavailableInsteadOfShowingAnotherCountry() {
        val plans = listOf(LavaPlan("1_month", 1, 30, "10.00", "USD"))
        show(providerBlock = LavaBlock(mode = "both", plans = plans))
        compose.onNodeWithText(copy.getString(R.string.checkout_manual)).performScrollTo().performClick()
        compose.waitForIdle()
        compose.onNodeWithText(copy.getString(R.string.sub_currency_refresh_failed)).assertIsDisplayed()
        compose.onNodeWithText("10 TJS").assertDoesNotExist()
        compose.onNodeWithText("🌐 ${copy.getString(checkoutCountryLabelId("other"))}").performClick()
        compose.onAllNodesWithText("🇹🇯 ${copy.getString(checkoutCountryLabelId("tj"))}").onLast().performClick()
        compose.onNodeWithText("10 TJS").assertIsDisplayed()
        assertEquals(1, requestedOrigins.size)
        assertTrue(quoteRequests.isEmpty())
    }

    @Test fun limitOpeningManualHandoffAndDismissShareOneAttempt() {
        val events = java.util.Collections.synchronizedList(mutableListOf<String>())
        val telemetry = object : ProCheckoutTelemetry {
            override val attemptId = "same-native-attempt"
            override val source = "course_limit"
            override fun record(event: String, plan: String?, method: String?) { events += event }
        }
        show(limitOffer = true, telemetry = telemetry)
        assertEquals(listOf("opened"), events.toList())
        compose.onNodeWithText(copy.getString(R.string.limit_sheet_get_pro)).performClick()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).performClick()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_close)).performClick()
        compose.waitForIdle()
        assertEquals(listOf("opened", "plan_selected", "method_selected", "dismissed"), events.toList())
        assertEquals(1, closeCount)
    }

    private fun auditScreenshot(name: String) {
        compose.waitForIdle()
        InstrumentationRegistry.getInstrumentation().waitForIdleSync()
        Thread.sleep(300)
        val bitmap = requireNotNull(InstrumentationRegistry.getInstrumentation().uiAutomation.takeScreenshot())
        File(context.getExternalFilesDir(null), "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }
    private fun fixtureQr(): String {
        val image = Bitmap.createBitmap(80, 80, Bitmap.Config.ARGB_8888)
        for (x in 0 until 80) for (y in 0 until 80)
            image.setPixel(x, y, if ((x / 8 + y / 8) % 2 == 0) android.graphics.Color.BLACK else android.graphics.Color.WHITE)
        val bytes = ByteArrayOutputStream(); image.compress(Bitmap.CompressFormat.PNG, 100, bytes); image.recycle()
        return "data:image/png;base64," + Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP)
    }
    @Test fun auditManualRussianStages() = auditManualStages("ru", 1f)
    @Test fun auditManualTajikStages() = auditManualStages("tg", 1f)
    @Test fun auditManualLargeTextStages() = auditManualStages("uz", 2f)
    private fun auditManualStages(language: String, scale: Float) {
        auditLanguage = language; auditFontScale = scale; allManualPlans = true
        show(); expectPlan(R.string.sub_plan_1)
        auditScreenshot("checkout-manual-plans-$language-$scale")
        compose.onNodeWithText(copy.getString(R.string.action_continue)).performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_method)).assertIsDisplayed()
        auditScreenshot("checkout-manual-bank-$language-$scale")
        continueMethodIfPresent()
        compose.onNodeWithText(copy.getString(R.string.sub_submit)).assertIsDisplayed()
        auditScreenshot("checkout-manual-pay-$language-$scale")
    }
    @Test fun auditChinaWalletQrAndPreviewHaveOneBackStep() {
        auditWallets = true
        runBlocking { (context.applicationContext as HskAiApplication).appSettings.setPaymentRegion("cn") }
        show(); expectPlan(R.string.sub_plan_1)
        compose.onNodeWithText(copy.getString(R.string.action_continue)).performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_wechat)).performClick()
        auditScreenshot("checkout-manual-wallet")
        compose.onNodeWithText(copy.getString(R.string.sub_continue_wechat)).performClick()
        compose.waitUntil(5_000) { quoteRequests.isNotEmpty() }
        compose.onNodeWithContentDescription(copy.getString(R.string.sub_qr_title)).performScrollTo().assertIsDisplayed()
        auditScreenshot("checkout-manual-qr")
        compose.onNodeWithContentDescription(copy.getString(R.string.sub_qr_title)).performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_qr_enlarge)).performScrollTo().performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_submit)).assertDoesNotExist()
        val enlarged = compose.onNodeWithContentDescription(copy.getString(R.string.sub_qr_title))
            .fetchSemanticsNode().boundsInRoot
        val header = compose.onNodeWithTag("checkout-header").fetchSemanticsNode().boundsInRoot
        assertTrue(enlarged.height > header.width * 0.8f)
        assertTrue(kotlin.math.abs(enlarged.width - enlarged.height) < 2f)
        auditScreenshot("checkout-manual-qr-preview")
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_submit)).assertIsDisplayed()
        assertEquals("wechat", quoteRequests.single().paymentMethod)
    }
    @Test fun auditManualPendingRejectedAndRetry() {
        pending = SubscriptionPendingDto(id = 71, planType = "1_month")
        show(); compose.onNodeWithText(copy.getString(R.string.sub_pending_title)).assertIsDisplayed()
        auditScreenshot("checkout-manual-pending")
        decisionStatus = "rejected"
        compose.onNodeWithText(copy.getString(R.string.sub_payment_refresh)).performClick()
        compose.waitUntil(5_000) { compose.onAllNodesWithText(copy.getString(R.string.sub_pro_rejected_title)).fetchSemanticsNodes().isNotEmpty() }
        auditScreenshot("checkout-manual-rejected")
        pending = null
        compose.onNodeWithText(copy.getString(R.string.sub_hsk30_retry)).performClick()
        expectPlan(R.string.sub_plan_1)
    }
    @Test fun auditSelectedReceiptIsReadyButNeverPaidUntilReview() {
        show(); readyReceipt()
        compose.onNodeWithText(copy.getString(R.string.sub_submit)).assertIsEnabled()
        auditScreenshot("checkout-manual-receipt-ready")
        assertEquals(0, submitRequests.size)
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

    @Test fun supportSheetReturnsToTheSameManualDraft() {
        show(); expectPlan(R.string.sub_plan_1)
        compose.bringActivityToForeground()
        compose.runOnUiThread { spy("activity", compose.activity.window) }
        note("click"); compose.onNodeWithTag("checkout-support").performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_help_title)).assertIsDisplayed()
        InstrumentationRegistry.getInstrumentation().runOnMainSync {
            android.view.inspector.WindowInspector.getGlobalWindowViews().firstNotNullOfOrNull { provider(it) }?.let { spy("sheet", it) } ?: note("no sheet window")
        }
        compose.waitForIdle(); InstrumentationRegistry.getInstrumentation().waitForIdleSync(); Thread.sleep(300)
        requireNotNull(InstrumentationRegistry.getInstrumentation().uiAutomation.takeScreenshot()).let { shot -> File(context.getExternalFilesDir(null), "checkout-manual-support.png").outputStream().use { shot.compress(Bitmap.CompressFormat.PNG, 100, it) } }
        InstrumentationRegistry.getInstrumentation().waitForIdleSync()
        note("press")
        androidx.test.espresso.Espresso.onView(androidx.test.espresso.matcher.ViewMatchers.isRoot())
            .inRoot(com.pomp.hskai.core.testing.focusedDialogRoot())
            .perform(androidx.test.espresso.action.ViewActions.pressBack())
        note("pressed")
        val closed = runCatching { compose.waitUntil(5_000) { !open() } }.isSuccess
        note("closed $closed")
        if (closed) { android.util.Log.i("SheetProbe", "round 0 ok: ${seen.joinToString("; ")}"); return }
        val report = StringBuilder("round 0 STUCK\n  after: ${windows()} // ${actions()}\n  system: ${focus()}\n")
        InstrumentationRegistry.getInstrumentation().sendKeyDownUpSync(android.view.KeyEvent.KEYCODE_BACK)
        val second = runCatching { compose.waitUntil(5_000) { !open() } }.isSuccess
        note("second press closed $second")
        report.append("  events: ${seen.joinToString("; ")}\n")
        report.append("  log: ${shell("logcat -d -t 400") { l -> listOf("InputDispatcher", "InputMethod", "Dropping", "ViewRootImpl", "WindowOnBack", "CoreBack", "ANR").any { it in l } }}")
        report.toString().chunked(3000).forEach { android.util.Log.e("SheetProbe", it) }
        throw AssertionError(report.toString())
    }


    private fun expectPlan(resource: Int) {
        val text = copy.getString(resource)
        compose.waitUntil(10_000) {
            compose.onAllNodesWithText(text).fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithText(text).assertIsDisplayed()
    }

    private fun reopen(nextOrigin: String) {
        compose.runOnIdle { visible.value = false }
        compose.runOnIdle {
            origin.value = nextOrigin
            visible.value = true
        }
        compose.waitForIdle()
    }

    private fun advanceToPayment() {
        compose.onNodeWithText(copy.getString(R.string.action_continue))
            .assertIsDisplayed().performClick()
        // Ordinary TJ/China follows the actual PWA bank/wallet step. HSK 3.0
        // retains its existing route and can already show payment here.
        continueMethodIfPresent()
    }

    private fun continueMethodIfPresent() {
        val submit = copy.getString(R.string.sub_submit)
        val methodAction = copy.getString(R.string.sub_continue_country)
        compose.waitUntil(10_000) {
            compose.onAllNodesWithText(submit).fetchSemanticsNodes().isNotEmpty() ||
                compose.onAllNodesWithText(methodAction).fetchSemanticsNodes().isNotEmpty()
        }
        if (compose.onAllNodesWithText(submit).fetchSemanticsNodes().isEmpty()) {
            compose.onNodeWithText(methodAction).performClick()
        }
        compose.waitUntil(10_000) { compose.onAllNodesWithText(submit).fetchSemanticsNodes().isNotEmpty() }
        compose.waitForIdle()
    }

    private fun readyReceipt(): SubscriptionCheckoutViewModel {
        advanceToPayment()
        lateinit var model: SubscriptionCheckoutViewModel
        compose.runOnIdle {
            model = ViewModelProvider(owner).get(
                "subscription-checkout:${origin.value}", SubscriptionCheckoutViewModel::class.java,
            )
        }
        val receipt = File(context.cacheDir, "checkout-delayed-test-receipt.png")
        val bitmap = Bitmap.createBitmap(16, 16, Bitmap.Config.ARGB_8888)
        receipt.outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        bitmap.recycle()
        try {
            compose.runOnIdle { model.selectReceipt(context, Uri.fromFile(receipt)) }
            compose.waitUntil(10_000) { model.state.value.receiptBytes > 0 }
        } finally {
            receipt.delete()
        }
        return model
    }

    private fun finishDelayedSubmit() {
        compose.runOnIdle {
            requireNotNull(submitContinuation).resume(Response.success(SubscriptionSubmitResponse(
                ok = true, paymentId = 71, status = "pending", provisionalAccess = true,
            )))
        }
        compose.waitForIdle()
    }

    @Test
    fun manualPlansRemainSelectableWithoutAlternativeOrReferenceCopy() {
        allManualPlans = true
        show()
        expectPlan(R.string.sub_plan_1)
        expectPlan(R.string.sub_plan_10)
        expectPlan(R.string.sub_plan_3)
        compose.onNodeWithText(copy.getString(R.string.lava_other_plans)).assertDoesNotExist()
        compose.onNodeWithText(copy.getString(R.string.lava_reference_price)).assertDoesNotExist()
        compose.onNodeWithText(copy.getString(R.string.sub_plan_3)).performClick()
        compose.onRoot().captureToImage().asAndroidBitmap().let { image ->
            File(context.getExternalFilesDir(null), "checkout-manual-plans.png").outputStream().use {
                image.compress(Bitmap.CompressFormat.PNG, 100, it)
            }
        }
        advanceToPayment()
        compose.onRoot().captureToImage().asAndroidBitmap().let { image ->
            File(context.getExternalFilesDir(null), "checkout-manual-pay.png").outputStream().use {
                image.compress(Bitmap.CompressFormat.PNG, 100, it)
            }
        }
        compose.runOnIdle { assertEquals("3_months", quoteRequests.single().planType) }
    }

    @Test
    fun delayedHskReceiptResponseCannotCloseNewProCheckout() {
        origin.value = "hsk30_content"
        deferSubmit = true
        show()
        readyReceipt()
        compose.onNodeWithText(copy.getString(R.string.sub_submit)).performClick()
        compose.waitUntil(10_000) { submitContinuation != null }
        reopen("profile_subscription")
        expectPlan(R.string.sub_plan_1)

        finishDelayedSubmit()

        expectPlan(R.string.sub_plan_1)
        compose.runOnIdle {
            assertTrue(visible.value)
            assertEquals(0, closeCount)
        }
    }

    @Test
    fun delayedReceiptResponseCannotCloseReopenedHskReview() {
        origin.value = "hsk30_content"
        deferSubmit = true
        show()
        val model = readyReceipt()
        compose.onNodeWithText(copy.getString(R.string.sub_submit)).performClick()
        compose.waitUntil(10_000) { submitContinuation != null }
        pending = SubscriptionPendingDto(id = 71, planType = "hsk30_unlock", provisionalAccess = true)
        reopen("hsk30_content")
        finishDelayedSubmit()
        compose.waitUntil(10_000) { !model.state.value.loading && !model.state.value.submitting }

        compose.onNodeWithText(copy.getString(R.string.sub_hsk30_provisional_title)).assertIsDisplayed()
        compose.runOnIdle {
            assertTrue(visible.value)
            assertEquals(0, closeCount)
            assertEquals(71, model.state.value.pendingPaymentId)
        }
    }

    @Test
    fun pickerResultFromPreviousPaymentStepCannotAttachToNewQuote() {
        origin.value = "hsk30_content"
        show()
        val model = readyReceipt()
        val token = requireNotNull(model.receiptSelectionToken())
        compose.runOnIdle { model.back() }
        advanceToPayment()
        compose.runOnIdle {
            // A picker may return after Back and a new payment quote.
            model.selectReceipt(context, Uri.parse("file:///obsolete-picker-receipt.png"), token)
            assertEquals(0, model.state.value.receiptBytes)
            assertEquals("", model.state.value.receiptName)
            assertEquals(null, model.state.value.receiptNoteRes)
        }
        compose.onNodeWithText(copy.getString(R.string.sub_submit)).assertIsNotEnabled()
    }

    @Test
    fun reopeningProAndHskCheckoutInOneSessionKeepsTheRequestedProduct() {
        show()
        expectPlan(R.string.sub_plan_1)

        reopen("hsk30_content")
        expectPlan(R.string.sub_plan_hsk30)
        compose.onNodeWithText(copy.getString(R.string.sub_plan_1)).assertDoesNotExist()

        reopen("profile_subscription")
        expectPlan(R.string.sub_plan_1)
        compose.onNodeWithText(copy.getString(R.string.sub_plan_hsk30)).assertDoesNotExist()
        assertEquals(listOf("profile_subscription", "hsk30_content", "profile_subscription"), requestedOrigins)
    }

    @Test
    fun changingOriginWhileHostStaysVisibleLoadsTheNewModel() {
        show()
        expectPlan(R.string.sub_plan_1)
        compose.runOnIdle { origin.value = "hsk30_content" }
        compose.waitForIdle()
        expectPlan(R.string.sub_plan_hsk30)
        assertEquals(listOf("profile_subscription", "hsk30_content"), requestedOrigins)
        assertEquals(listOf("profile_subscription"), providerOrigins)
        val settings = (context.applicationContext as HskAiApplication).appSettings
        assertEquals("tj", runBlocking { settings.paymentRegion() })
    }

    @Test
    fun ordinaryPendingPaymentOpenedFromHskHasAWorkingReturnAction() {
        origin.value = "hsk30_content"
        pending = SubscriptionPendingDto(id = 71, planType = "1_month")
        show()

        compose.onNodeWithText(copy.getString(R.string.sub_pending_title)).assertIsDisplayed()
        // Pending payments may be refreshed without losing the way back.
        compose.onNodeWithText(copy.getString(R.string.sub_payment_refresh)).assertIsDisplayed()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).assertIsDisplayed()
        compose.onNodeWithText(copy.getString(R.string.sub_return_app)).assertIsDisplayed().performClick()
        compose.runOnIdle { assertEquals(1, closeCount) }
    }

    @Test
    fun existingHskProvisionalPaymentOpenedFromProfileReturnsToCourse() {
        pending = SubscriptionPendingDto(id = 71, planType = "hsk30_unlock", provisionalAccess = true)
        show()

        compose.onNodeWithText(copy.getString(R.string.sub_hsk30_provisional_title)).assertIsDisplayed()
        compose.onNode(
            hasText(copy.getString(R.string.sub_hsk30_open_course)) and hasClickAction(),
        ).performClick()
        compose.runOnIdle { assertEquals(1, closeCount) }
    }

    @Test
    fun hskReceiptAfterProCheckoutSubmitsUnlockAndReturnsWithProvisionalAccess() {
        show()
        reopen("hsk30_content")
        expectPlan(R.string.sub_plan_hsk30)

        advanceToPayment()
        assertEquals("hsk30_unlock", quoteRequests.single().planType)

        lateinit var model: SubscriptionCheckoutViewModel
        compose.runOnIdle {
            model = ViewModelProvider(owner).get(
                "subscription-checkout:hsk30_content", SubscriptionCheckoutViewModel::class.java,
            )
        }
        val receipt = File(context.cacheDir, "checkout-test-receipt.png")
        val bitmap = Bitmap.createBitmap(16, 16, Bitmap.Config.ARGB_8888)
        receipt.outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        bitmap.recycle()
        try {
            // The platform picker delivers this same URI to the real preparation path.
            compose.runOnIdle { model.selectReceipt(context, Uri.fromFile(receipt)) }
            compose.waitUntil(10_000) { model.state.value.receiptBytes > 0 }
            compose.onNodeWithText(copy.getString(R.string.sub_submit)).assertIsEnabled().performClick()
            compose.waitUntil(10_000) { !visible.value }

            val submitted = submitRequests.single()
            assertEquals("hsk30_unlock", submitted.planType)
            assertEquals("visa", submitted.paymentMethod)
            assertEquals("android-test-attempt-hsk30_content", submitted.attemptId)
            assertTrue(submitted.screenshotDataUrl.startsWith("data:image/"))
            compose.runOnIdle { assertEquals(1, closeCount) }
        } finally {
            receipt.delete()
        }
    }
    @Test
    fun manualLimitUsesTheSameOfferAndStepwiseHeader() {
        allManualPlans = true
        show(limitOffer = true)
        compose.onNodeWithText(copy.getString(R.string.checkout_limit_title)).assertIsDisplayed()
        compose.onNodeWithText(copy.getString(R.string.sub_plan_3)).assertDoesNotExist()
        compose.onNodeWithText(copy.getString(R.string.lava_other_plans)).performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_plan_3)).assertIsDisplayed()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_close)).assertDoesNotExist()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_plan_3)).assertDoesNotExist()
        compose.onNodeWithText(copy.getString(R.string.limit_sheet_get_pro)).performClick()
        // No repeated plan screen: the already selected plan goes to TJ bank.
        compose.onNodeWithText(copy.getString(R.string.sub_method)).assertIsDisplayed()
        compose.onNodeWithText(copy.getString(R.string.sub_plan_3)).assertDoesNotExist()
        continueMethodIfPresent()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).assertIsDisplayed()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_close)).assertDoesNotExist()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).performClick()
        compose.onNodeWithText(copy.getString(R.string.sub_method)).assertIsDisplayed()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).performClick()
        compose.onNodeWithText(copy.getString(R.string.checkout_limit_title)).assertIsDisplayed()
        compose.runOnIdle { assertEquals(0, closeCount); assertEquals(1, quoteRequests.size) }
    }

}
