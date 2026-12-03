package com.pomp.hskai.feature.subscription

import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.unit.Density
import androidx.compose.ui.platform.*
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.lifecycle.*
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.network.ApiResult
import java.io.File
import java.util.Locale
import kotlinx.coroutines.CompletableDeferred
import org.junit.Rule
import org.junit.Test
import org.junit.Assert.*
import retrofit2.Response
import kotlin.math.abs

class NativeLavaCheckoutTest {
    @get:Rule val compose = createComposeRule()
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private class Fake : AndroidLavaApi {
        val reply = CompletableDeferred<Response<LavaOverview>>()
        @Volatile var statusValue = "pending"
        @Volatile var checks = 0
        @Volatile var overviewReads = 0
        var startReply = LavaReply(ok = false)
        var deferredStatus: CompletableDeferred<Response<LavaReply>>? = null
        var deferredCancel: CompletableDeferred<Response<LavaReply>>? = null
        var offer = ExitReply(ok = true)
        @Volatile var starts = 0
        @Volatile var cancels = 0
        var afterCancel: LavaOverview? = null
        var afterFailure: LavaOverview? = null
        override suspend fun providerOverview(auth: String, body: LavaContext): Response<LavaOverview> {
            overviewReads++
            return (afterCancel?.takeIf { cancels > 0 } ?: afterFailure?.takeIf { statusValue == "failed" })
                ?.let { Response.success(it) } ?: reply.await()
        }
        override suspend fun start(auth: String, body: LavaStart): Response<LavaReply> { starts++; return Response.success(startReply) }
        override suspend fun status(auth: String, body: LavaId): Response<LavaReply> {
            checks++
            return deferredStatus?.await() ?: Response.success(LavaReply(ok = true, status = statusValue))
        }
        override suspend fun cancel(auth: String, body: Map<String, String>): Response<LavaReply> { cancels++; return deferredCancel?.await() ?: Response.success(LavaReply(ok = true)) }
        override suspend fun exitOffer(auth: String, body: ExitAction) = Response.success(offer)
    }
    private val plans = listOf(LavaPlan("1_month", 1, 30, "10.00", "USD"),
        LavaPlan("3_months", 3, 90, "27.00", "USD"), LavaPlan("6_months", 6, 180, "50.00", "USD"),
        LavaPlan("12_months", 12, 365, "90.00", "USD"))

    private fun show(api: Fake, limit: Boolean = false, language: String = "uz", lifecycle: LifecycleOwner? = null, fontScale: Float = 1f, telemetry: ProCheckoutTelemetry? = null,
        onClose: () -> Unit = {}, launchPayment: ((String) -> Boolean)? = null) {
        val owner = object : ViewModelStoreOwner { override val viewModelStore = ViewModelStore() }
        val repository = LavaCheckoutRepository(api, { ApiResult.Success("synthetic") })
        compose.setContent {
            val copy = context.createConfigurationContext(Configuration(context.resources.configuration).apply {
                setLocale(Locale.forLanguageTag(language))
            })
            CompositionLocalProvider(LocalContext provides copy, LocalConfiguration provides copy.resources.configuration,
                LocalDensity provides Density(LocalDensity.current.density, fontScale)) {
                val currentLifecycle = lifecycle ?: LocalLifecycleOwner.current
                CompositionLocalProvider(LocalLifecycleOwner provides currentLifecycle) {
                    PompHskAiTheme {
                        if (!NativeLavaCheckout(owner, "course_limit", onClose, repository, limitOffer = limit, telemetry = telemetry,
                                launchPaymentOverride = launchPayment).ownsSurface)
                            androidx.compose.material3.Text("Manual fallback")
                    }
                }
            }
        }
    }
    private fun ready(api: Fake, email: String? = null, rows: List<LavaPlan> = plans, pending: Int? = null) {
        api.reply.complete(Response.success(LavaOverview(true, LavaBlock(mode = "both", plans = rows,
            email = email, pending_checkout_id = pending))))
        compose.waitUntil(5_000) { compose.onAllNodesWithText(if (pending == null) "10.00 USD" else context.getString(R.string.checkout_pending_title))
            .fetchSemanticsNodes().isNotEmpty() }
    }
    private fun screenshot(name: String) {
        compose.waitForIdle()
        InstrumentationRegistry.getInstrumentation().waitForIdleSync()
        Thread.sleep(300)
        requireNotNull(InstrumentationRegistry.getInstrumentation().uiAutomation.takeScreenshot()).let { bitmap ->
            File(context.getExternalFilesDir(null), "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
    }

    @Test fun providerUsesTheSharedCenteredHeaderAndEmailIsASingleBackStep() {
        val api = Fake(); show(api); ready(api)
        compose.onNodeWithText(context.getString(R.string.lava_terms)).assertDoesNotExist()
        val header = compose.onNodeWithTag("checkout-header").fetchSemanticsNode().boundsInRoot
        val title = compose.onNodeWithTag("checkout-title").fetchSemanticsNode().boundsInRoot
        assertTrue(abs(header.center.x - title.center.x) < 2f)
        compose.onNodeWithTag("checkout-support").assertIsDisplayed()
        compose.onNodeWithContentDescription(context.getString(R.string.action_close)).assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.lava_pay)).performClick()
        compose.onNodeWithTag("provider-email").assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.lava_terms)).assertDoesNotExist()
        screenshot("checkout-email")
        compose.onNodeWithTag("provider-email").performTextInput("learner@example.com")
        screenshot("checkout-email-filled")
        compose.onNodeWithContentDescription(context.getString(R.string.action_close)).assertDoesNotExist()
        compose.onNodeWithContentDescription(context.getString(R.string.action_back)).performClick()
        compose.onNodeWithTag("provider-plan:1_month").assertIsSelected()
        compose.onNodeWithTag("provider-email").assertDoesNotExist()
        screenshot("checkout-provider-plans")
    }

    @Test fun limitStartsWithPrimaryTermsAndMoreReturnsInOneStep() {
        val api = Fake(); show(api, limit = true); ready(api)
        compose.onNodeWithTag("limit-panda").assertExists()
        compose.onNodeWithTag("provider-plan:1_month").assertExists()
        compose.onNodeWithTag("provider-plan:12_months").assertExists()
        compose.onNodeWithTag("provider-plan:3_months").assertDoesNotExist()
        compose.onNodeWithText(context.getString(R.string.lava_terms)).assertDoesNotExist()
        screenshot("checkout-limit-primary")
        compose.onNodeWithText(context.getString(R.string.lava_other_plans)).performClick()
        compose.onNodeWithTag("provider-plan:3_months").assertExists()
        screenshot("checkout-limit-more")
        compose.onNodeWithContentDescription(context.getString(R.string.action_close)).assertDoesNotExist()
        compose.onNodeWithContentDescription(context.getString(R.string.action_back)).performClick()
        compose.onNodeWithTag("provider-plan:3_months").assertDoesNotExist()
    }

    @Test fun realPlanMoreAndEmailActionsEmitUiStagesWithoutClaimingPayment() {
        val events = java.util.Collections.synchronizedList(mutableListOf<String>())
        val telemetry = object : ProCheckoutTelemetry {
            override val attemptId = "native-attempt"
            override val source = "course_limit"
            override fun record(event: String, plan: String?, method: String?) { events += event }
        }
        val api = Fake(); show(api, limit = true, telemetry = telemetry); ready(api)
        assertTrue(events.isEmpty())
        compose.onNodeWithTag("provider-plan:12_months").performClick()
        compose.onNodeWithText(context.getString(R.string.lava_other_plans)).performClick()
        compose.onNodeWithContentDescription(context.getString(R.string.action_back)).performClick()
        compose.onNodeWithText(context.getString(R.string.limit_sheet_get_pro)).performClick()
        compose.onNodeWithTag("provider-email").assertIsDisplayed()
        assertEquals(listOf("plan_selected", "more_opened", "plan_selected"), events.toList())
        assertFalse(events.any { it in setOf("checkout_started", "checkout_paid", "dismissed") })
    }

    /** NXT-001 3.7: the limit offer shows its panda, title and plan placeholders at once, no spinner. */
    @Test fun limitLoadingShowsTheOfferAtOnceWithoutASpinner() {
        val api = Fake(); show(api, limit = true)
        compose.onNodeWithTag("limit-panda").assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.checkout_limit_title)).assertIsDisplayed()
        compose.onAllNodesWithTag(com.pomp.hskai.core.design.components.HSK_SKELETON_TAG, useUnmergedTree = true)
            .onFirst().assertExists()
        compose.onAllNodes(SemanticsMatcher.expectValue(androidx.compose.ui.semantics.SemanticsProperties.ProgressBarRangeInfo,
            androidx.compose.ui.semantics.ProgressBarRangeInfo.Indeterminate))
            .assertCountEquals(0)
        ready(api)
        compose.onNodeWithTag("limit-panda").assertIsDisplayed()
    }

    @Test fun limitLoadingKeepsThePrimaryGridAnchor() {
        val api = Fake(); show(api, limit = true)
        val loading = compose.onNodeWithTag("provider-plans").fetchSemanticsNode().boundsInRoot
        ready(api)
        val loaded = compose.onNodeWithTag("provider-plans").fetchSemanticsNode().boundsInRoot
        assertTrue(abs(loading.top - loaded.top) < 2f)
        assertTrue(abs(loading.height - loaded.height) < 2f)
    }

    @Test fun invalidEmailShowsASpecificErrorWithoutStartingAnInvoice() {
        val api = Fake(); show(api); ready(api)
        compose.onNodeWithText(context.getString(R.string.lava_pay)).performClick()
        compose.onNodeWithTag("provider-email").performTextInput("broken-email")
        compose.onNodeWithTag("provider-email").performImeAction()
        compose.onNodeWithText(context.getString(R.string.checkout_email_invalid)).assertIsDisplayed()
        assertEquals(0, api.starts)
        screenshot("checkout-email-error")
    }

    @Test fun activeRenewalRequiresPwaConfirmationAndRetainsPaidTerm() {
        val api = Fake(); show(api)
        val active = LavaBlock(mode = "both", plans = plans,
            subscription = LavaSubscription("active", true, "2026-12-31T00:00:00Z"))
        api.reply.complete(Response.success(LavaOverview(true, active)))
        api.afterCancel = LavaOverview(true, active.copy(subscription = active.subscription!!.copy(auto_renew = false)))
        compose.waitUntil(5_000) { compose.onAllNodesWithText(context.getString(R.string.lava_cancel)).fetchSemanticsNodes().isNotEmpty() }
        screenshot("checkout-renewal-active")
        compose.onNodeWithText(context.getString(R.string.lava_cancel)).performClick()
        compose.onNodeWithText(context.getString(R.string.checkout_cancel_confirm)).assertIsDisplayed()
        assertEquals(0, api.cancels)
        screenshot("checkout-renewal-confirm")
        compose.onNodeWithText(context.getString(R.string.action_back)).performClick()
        assertEquals(0, api.cancels)
        compose.onNodeWithText(context.getString(R.string.lava_cancel)).performClick()
        compose.onAllNodesWithText(context.getString(R.string.lava_cancel)).onLast().performClick()
        compose.waitUntil(5_000) { api.cancels == 1 }
        compose.onNodeWithText(context.getString(R.string.checkout_subscription_cancelled_body, "31.12.2026")).assertIsDisplayed()
        screenshot("checkout-renewal-cancelled")
    }

    @Test fun providerFailureStaysRecoverableWithoutInventedSuccess() {
        val api = Fake(); show(api); ready(api, email = "learner@example.com", pending = 7)
        compose.waitUntil(5_000) { api.checks >= 1 }
        api.afterFailure = LavaOverview(true, LavaBlock(mode = "both", plans = plans, email = "learner@example.com"))
        api.statusValue = "failed"
        compose.onNodeWithText(context.getString(R.string.lava_check)).performClick()
        compose.waitUntil(5_000) { compose.onAllNodesWithText(context.getString(R.string.sub_pro_rejected_title)).fetchSemanticsNodes().isNotEmpty() }
        screenshot("checkout-provider-failed")
        compose.onNodeWithText(context.getString(R.string.lava_terms)).assertDoesNotExist()
        compose.onNodeWithText("10.00 USD").assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.lava_check)).assertDoesNotExist()
        assertEquals(0, api.starts)
        compose.onNodeWithTag("checkout-support").assertIsDisplayed()
        compose.onNodeWithContentDescription(context.getString(R.string.action_close)).assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.lava_pay)).performClick()
        compose.waitUntil(5_000) { api.starts == 1 }
    }

    @Test fun renewalMutationRetainsItsExistingNavigationFence() {
        val api = Fake()
        api.deferredCancel = CompletableDeferred()
        show(api)
        val active = LavaBlock(mode = "both", plans = plans,
            subscription = LavaSubscription("active", true, "2026-12-31T00:00:00Z"))
        api.reply.complete(Response.success(LavaOverview(true, active)))
        api.afterCancel = LavaOverview(true, active.copy(subscription = active.subscription!!.copy(auto_renew = false)))
        compose.onNodeWithText(context.getString(R.string.lava_cancel)).performClick()
        compose.onAllNodesWithText(context.getString(R.string.lava_cancel)).onLast().performClick()
        compose.waitUntil(5_000) { api.cancels == 1 }
        compose.onNodeWithTag("checkout-navigation").assertIsNotEnabled()
        api.deferredCancel!!.complete(Response.success(LavaReply(ok = true)))
        compose.waitForIdle()
        compose.onNodeWithTag("checkout-navigation").assertIsEnabled()
    }

    @Test fun knownEmailSkipsTheEmailStep() {
        val api = Fake(); show(api); ready(api, email = "learner@example.com")
        compose.onNodeWithTag("provider-email").assertDoesNotExist()
        compose.onNodeWithText(context.getString(R.string.lava_pay)).assertIsEnabled()
    }

    @Test fun pendingPollStopsInBackgroundAndRefreshesImmediatelyOnReturn() {
        val lifecycle = object : LifecycleOwner {
            val registry = LifecycleRegistry(this)
            override val lifecycle: Lifecycle get() = registry
        }
        val api = Fake()
        compose.runOnUiThread { lifecycle.registry.currentState = Lifecycle.State.RESUMED }
        show(api, lifecycle = lifecycle)
        ready(api, pending = 7)
        compose.waitUntil(5_000) { api.checks >= 1 }
        compose.runOnUiThread { lifecycle.registry.currentState = Lifecycle.State.CREATED }
        val before = api.checks
        screenshot("checkout-provider-pending")
        Thread.sleep(5_200)
        assertEquals(before, api.checks)
        api.statusValue = "paid"
        compose.runOnUiThread { lifecycle.registry.currentState = Lifecycle.State.RESUMED }
        compose.waitUntil(5_000) { api.checks > before }
        compose.onNodeWithText(context.getString(R.string.checkout_paid_title)).assertIsDisplayed()
        screenshot("checkout-provider-paid")
    }

    @Test fun delayedWebhookIsObservedWithoutLeavingThePendingScreen() {
        val api = Fake(); show(api); ready(api, pending = 7)
        compose.waitUntil(5_000) { api.checks >= 1 }
        api.statusValue = "paid"
        compose.waitUntil(7_000) { compose.onAllNodesWithText(context.getString(R.string.checkout_paid_title)).fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithText(context.getString(R.string.sub_return_app)).assertIsDisplayed()
    }

    @Test fun unpaidBrowserReturnLeavesCheckoutWithoutStartingAnotherInvoice() {
        val lifecycle = object : LifecycleOwner {
            val registry = LifecycleRegistry(this)
            override val lifecycle: Lifecycle get() = registry
        }
        compose.runOnUiThread { lifecycle.registry.currentState = Lifecycle.State.RESUMED }
        val api = Fake()
        api.startReply = LavaReply(ok = true, checkout_id = 7, payment_url = "https://pay.lava.top/synthetic")
        var launches = 0
        var closes = 0
        show(api, lifecycle = lifecycle, onClose = { closes++ }, launchPayment = { launches++; true })
        ready(api)
        compose.onNodeWithText(context.getString(R.string.lava_pay)).performClick()
        compose.onNodeWithTag("provider-email").performTextInput("learner@example.com")
        compose.onNodeWithTag("provider-email").performImeAction()
        compose.waitUntil(5_000) { launches == 1 }
        compose.runOnUiThread { lifecycle.registry.currentState = Lifecycle.State.CREATED }
        val before = api.checks
        compose.runOnUiThread { lifecycle.registry.currentState = Lifecycle.State.RESUMED }
        compose.waitUntil(5_000) { closes == 1 }
        assertTrue(api.checks > before)
        assertEquals(1, api.starts)
        compose.onNodeWithText(context.getString(R.string.checkout_paid_title)).assertDoesNotExist()
    }

    @Test fun pendingStatusReadDoesNotBlockReturningToTheApp() {
        val api = Fake()
        api.deferredStatus = CompletableDeferred()
        var closes = 0
        show(api, onClose = { closes++ })
        ready(api, pending = 7)
        compose.waitUntil(5_000) { api.checks == 1 }
        compose.onNodeWithTag("checkout-navigation").assertIsEnabled()
        compose.onNodeWithText(context.getString(R.string.sub_return_app)).assertIsEnabled().performClick()
        assertEquals(1, closes)
        assertEquals(0, api.starts)
        api.deferredStatus!!.complete(Response.success(LavaReply(ok = true, status = "pending")))
    }

    @Test fun restoredPendingCanChoosePlansInUzbek() = recoverPending("uz")
    @Test fun restoredPendingCanChoosePlansInRussian() = recoverPending("ru")
    @Test fun restoredPendingCanChoosePlansInTajik() = recoverPending("tg")
    @Test fun restoredPendingCanChoosePlansWithLargeText() = recoverPending("ru", 2f)
    @Test fun restoredPendingFromLimitCanChooseAllTerms() = recoverPending("uz", limit = true)
    private fun recoverPending(language: String, fontScale: Float = 1f, limit: Boolean = false) {
        val api = Fake()
        show(api, language = language, fontScale = fontScale, limit = limit)
        api.reply.complete(Response.success(LavaOverview(true, LavaBlock(mode = "both", plans = plans,
            email = "learner@example.com", pending_checkout_id = 7))))
        compose.waitUntil(5_000) { compose.onAllNodesWithTag("provider-other-plans").fetchSemanticsNodes().isNotEmpty() }
        compose.waitUntil(5_000) { api.checks > 0 }
        screenshot("checkout-restored-pending-$language-$fontScale")
        compose.onNodeWithTag("provider-other-plans").assertIsDisplayed().assertIsEnabled().performClick()
        compose.waitUntil(5_000) { compose.onAllNodesWithTag("provider-plan:1_month").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithTag("provider-plan:1_month").assertIsSelected()
        compose.onNodeWithTag("provider-plan:3_months").assertExists()
        compose.onNodeWithTag("provider-email").assertDoesNotExist()
        compose.onNodeWithTag("provider-other-plans").assertDoesNotExist()
        assertEquals(0, api.starts)
        assertEquals(0, api.cancels)
        assertEquals(2, api.overviewReads)
        screenshot("checkout-pending-recovered-$language-$fontScale")
    }

    @Test fun pendingPlansActionReturnsFromEmailAndDropsTheOldPaymentUrl() {
        val api = Fake()
        api.startReply = LavaReply(ok = true, checkout_id = 7, payment_url = "https://pay.lava.top/synthetic")
        show(api, launchPayment = { false }); ready(api)
        compose.onNodeWithText(context.getString(R.string.lava_pay)).performClick()
        compose.onNodeWithTag("provider-email").performTextInput("learner@example.com")
        compose.onNodeWithTag("provider-email").performImeAction()
        compose.waitUntil(5_000) { api.starts == 1 }
        compose.onNodeWithTag("provider-other-plans").assertIsDisplayed().performClick()
        compose.waitUntil(5_000) { compose.onAllNodesWithTag("provider-plan:1_month").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithTag("provider-email").assertDoesNotExist()
        compose.onNodeWithText(context.getString(R.string.lava_open)).assertDoesNotExist()
        assertEquals(1, api.starts)
        assertEquals(0, api.cancels)
    }

    @Test fun pendingInvoiceBackLeavesInOneStepAfterTheEmailForm() {
        val api = Fake()
        api.startReply = LavaReply(ok = true, checkout_id = 7, payment_url = "https://pay.lava.top/synthetic")
        var closes = 0
        show(api, onClose = { closes++ }, launchPayment = { false })
        ready(api)
        compose.onNodeWithText(context.getString(R.string.lava_pay)).performClick()
        compose.onNodeWithTag("provider-email").performTextInput("learner@example.com")
        compose.onNodeWithTag("provider-email").performImeAction()
        compose.waitUntil(5_000) { api.starts == 1 }
        compose.onNodeWithTag("checkout-navigation").performClick()
        assertEquals(1, closes)
        assertEquals(1, api.starts)
    }

    @Test fun disabledProviderKeepsExistingNativeManualCheckout() {
        val api = Fake(); show(api)
        api.reply.complete(Response.success(LavaOverview(ok = true)))
        compose.waitUntil(5_000) { compose.onAllNodesWithText("Manual fallback").fetchSemanticsNodes().isNotEmpty() }
    }
    @Test fun russianLimitRemainsReadable() = localizedLimit("ru")
    @Test fun tajikLimitRemainsReadable() = localizedLimit("tg")
    private fun localizedLimit(locale: String) {
        val api = Fake(); show(api, limit = true, language = locale); ready(api)
        val copy = context.createConfigurationContext(Configuration(context.resources.configuration).apply {
            setLocale(Locale.forLanguageTag(locale))
        })
        compose.onNodeWithTag("checkout-header").assertIsDisplayed()
        compose.onNodeWithText(copy.getString(R.string.checkout_limit_title)).assertIsDisplayed()
        compose.onNodeWithText(copy.getString(R.string.limit_sheet_get_pro)).assertIsDisplayed()
        screenshot("checkout-limit-$locale")
    }
    @Test fun exitOfferKeepsSharedHeaderAndBackWithoutAnotherX() = exitOffer("uz", 1f)
    @Test fun exitOfferRussianMarketingAndActionsRemainReadable() = exitOffer("ru", 1f)
    @Test fun exitOfferTajikMarketingAndActionsRemainReadable() = exitOffer("tg", 1f)
    @Test fun exitOfferLargeTextKeepsClaimAndBackReachable() = exitOffer("uz", 2f)
    private fun exitOffer(language: String, fontScale: Float) {
        val copy = context.createConfigurationContext(Configuration(context.resources.configuration).apply {
            setLocale(Locale.forLanguageTag(language))
        })
        val api = Fake(); api.offer = ExitReply(ok = true, available = true, percent = 20)
        show(api, limit = true, language = language, fontScale = fontScale); ready(api)
        compose.onNodeWithContentDescription(copy.getString(R.string.action_close)).performClick()
        compose.onNodeWithText(copy.getString(R.string.checkout_exit_title)).assertIsDisplayed()
        compose.onNodeWithTag("checkout-support").assertIsDisplayed()
        compose.onNodeWithContentDescription(copy.getString(R.string.action_close)).assertDoesNotExist()
        compose.onNodeWithText(copy.getString(R.string.checkout_exit_accept)).assertIsDisplayed()
        compose.onNodeWithText(copy.getString(R.string.checkout_exit_renewal)).assertDoesNotExist()
        screenshot("checkout-exit-offer-$language-$fontScale")
        compose.onNodeWithContentDescription(copy.getString(R.string.action_back)).performClick()
        compose.onNodeWithTag("provider-plan:1_month").assertIsSelected()
        compose.onNodeWithText(copy.getString(R.string.checkout_limit_title)).assertIsDisplayed()
    }

    @Test fun largeTextKeepsLimitActionsAndHeaderReachable() {
        val api = Fake(); show(api, limit = true, fontScale = 2f); ready(api)
        compose.onNodeWithText(context.getString(R.string.limit_sheet_get_pro)).assertIsDisplayed()
        compose.onNodeWithContentDescription(context.getString(R.string.action_close)).assertIsDisplayed()
        compose.onNodeWithTag("provider-plan:12_months").performScrollTo().assertIsDisplayed()
        screenshot("checkout-limit-large-text")
    }

    @Test fun countryMatchesPwaLabelsAndRetainsMoreUntilBack() {
        val api = Fake(); show(api, limit = true); ready(api)
        compose.onNodeWithText(context.getString(R.string.lava_other_plans)).performClick()
        compose.onNodeWithTag("checkout-country").onChildren().filter(hasClickAction()).onFirst().performClick()
        screenshot("checkout-country-menu")
        compose.onNodeWithText("🇺🇿 " + context.getString(R.string.checkout_country_uz)).performClick()
        compose.onNodeWithTag("provider-plan:3_months").assertExists()
        compose.onNodeWithContentDescription(context.getString(R.string.action_back)).performClick()
        compose.onNodeWithTag("provider-plan:3_months").assertDoesNotExist()
        compose.onNodeWithText(context.getString(R.string.lava_terms)).assertDoesNotExist()
        compose.onNodeWithText("🇺🇿 " + context.getString(R.string.checkout_country_uz)).assertIsDisplayed()
        screenshot("checkout-country-pwa-parity")
    }

}
