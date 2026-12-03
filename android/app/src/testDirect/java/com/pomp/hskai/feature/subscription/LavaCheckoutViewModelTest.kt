package com.pomp.hskai.feature.subscription

import com.pomp.hskai.core.network.ApiResult
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.*
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.*
import org.junit.Assert.*
import retrofit2.Response

@OptIn(ExperimentalCoroutinesApi::class)
class LavaCheckoutViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    @Before fun setup() = Dispatchers.setMain(dispatcher)
    @After fun teardown() = Dispatchers.resetMain()
    private class Fake : AndroidLavaApi {
        val plans = listOf(LavaPlan("1_month", 1, 30, "10.00", "USD"), LavaPlan("12_months", 12, 365, "90.00", "USD"))
        var overview = LavaOverview(true, LavaBlock(mode = "both", plans = plans))
        var startReply = CompletableDeferred<Response<LavaReply>>()
        var statusReply = LavaReply(ok = true, checkout_id = 7, status = "pending")
        var deferredStatus: CompletableDeferred<Response<LavaReply>>? = null
        var offer = ExitReply(true, true, false, 20, "2026-11-12T00:00:00Z")
        var starts = 0
        var overviewReads = 0
        var overviewFailure = false
        var lastStart: LavaStart? = null
        var checks = 0
        var claims = 0
        override suspend fun providerOverview(auth: String, body: LavaContext): Response<LavaOverview> {
            overviewReads++
            return if (overviewFailure) Response.error(503, "{}".toResponseBody()) else Response.success(overview)
        }
        override suspend fun start(auth: String, body: LavaStart): Response<LavaReply> { starts++; lastStart = body; return startReply.await() }
        override suspend fun status(auth: String, body: LavaId): Response<LavaReply> { checks++; return deferredStatus?.await() ?: Response.success(statusReply) }
        override suspend fun cancel(auth: String, body: Map<String, String>) = Response.success(LavaReply(ok = true))
        override suspend fun exitOffer(auth: String, body: ExitAction): Response<ExitReply> {
            if (body.action == "claim") claims++
            return Response.success(offer)
        }
        fun model(telemetry: ProCheckoutTelemetry? = null) = LavaCheckoutViewModel(LavaCheckoutRepository(this, { ApiResult.Success("token") }), "tj", telemetry = telemetry)
    }
    @Test fun uiStagesAndInvoiceAttributionStayOnTheOpeningBearer() = runTest(dispatcher) {
        for ((sameOwner, supported) in listOf(true to true, false to true, true to false)) {
            val events = mutableListOf<String>()
            val telemetry = object : ProCheckoutTelemetry {
                override val attemptId = "native-attempt"
                override val source = "course_limit"
                override fun ownsSession(token: String) = sameOwner && token == "token"
                override fun record(event: String, plan: String?, method: String?) { events += event }
            }
            val fake = Fake()
            fake.overview = fake.overview.copy(pro_analytics_version = if (supported) 1 else 0)
            fake.startReply.complete(Response.success(LavaReply(true, 7, "https://pay.lava.top/verified")))
            val vm = fake.model(telemetry); runCurrent()
            assertTrue(events.isEmpty()) // loading/default selection is not a user choice
            vm.chooseProviderPlan("12_months"); vm.email("learner@example.com"); vm.start(); runCurrent()
            assertEquals(listOf("plan_selected"), events)
            assertEquals(if (sameOwner && supported) "native-attempt" else null, fake.lastStart?.attempt_id)
            assertEquals(if (sameOwner && supported) "course_limit" else null, fake.lastStart?.ui_source)
            fake.statusReply = LavaReply(ok = true, checkout_id = 7, status = "paid")
            vm.urlOpened(true); vm.refresh(); runCurrent()
            assertFalse(events.any { it in setOf("checkout_started", "checkout_paid") })
        }
    }

    @Test fun startsWithTheServerPrefilledEmailWithoutTyping() = runTest(dispatcher) {
        val fake = Fake()
        fake.overview = fake.overview.copy(lava = fake.overview.lava!!.copy(email = "learner@example.com"))
        fake.startReply.complete(Response.success(LavaReply(true, 7, "https://pay.lava.top/verified")))
        val vm = fake.model()
        runCurrent()
        vm.start()
        runCurrent()
        assertEquals("learner@example.com", fake.lastStart?.email)
        assertEquals(1, fake.starts)
    }

    @Test fun duplicateStartAndBrowserReturnNeverGrantAccess() = runTest(dispatcher) {
        val fake = Fake(); val vm = fake.model(); runCurrent()
        vm.email("a@b.co"); vm.start(); vm.start(); runCurrent()
        assertEquals(1, fake.starts)
        fake.startReply.complete(Response.success(LavaReply(true, 7, "https://pay.lava.top/verified")))
        runCurrent()
        assertEquals("pending", vm.state.value.status)
        vm.urlOpened(true); vm.refresh(); runCurrent()
        assertEquals("pending", vm.state.value.status)
        fake.statusReply = LavaReply(ok = true, checkout_id = 7, status = "paid")
        vm.refresh(); runCurrent()
        assertEquals("paid", vm.state.value.status)
        vm.start(); runCurrent(); assertEquals(1, fake.starts)
    }
    @Test fun lostStartReplyRequiresCanonicalPendingReadBeforeAnotherStart() = runTest(dispatcher) {
        val fake = Fake(); val vm = fake.model(); runCurrent()
        vm.email("a@b.co"); vm.start(); runCurrent()
        fake.startReply.complete(Response.error(503, "{}".toResponseBody())); runCurrent()
        assertTrue(vm.state.value.uncertainStart)
        vm.start(); runCurrent(); assertEquals(1, fake.starts)
        fake.overview = fake.overview.copy(lava = fake.overview.lava!!.copy(pending_checkout_id = 9))
        vm.load(); runCurrent()
        assertEquals(9, vm.state.value.checkoutId)
        vm.start(); runCurrent(); assertEquals(1, fake.starts)
    }
    @Test fun browserReturnChecksTheSameInvoiceAndLeavesForBothPaidAndUnpaidOutcomes() = runTest(dispatcher) {
        for (status in listOf("pending", "paid", "cancelled", "failed", "expired")) {
            val fake = Fake()
            val events = mutableListOf<String>()
            val telemetry = object : ProCheckoutTelemetry {
                override val attemptId = "browser-return-attempt"
                override val source = "course_limit"
                override fun record(event: String, plan: String?, method: String?) { events += event }
            }
            fake.overview = fake.overview.copy(lava = fake.overview.lava!!.copy(pending_checkout_id = 7))
            val vm = fake.model(telemetry); runCurrent()
            fake.statusReply = LavaReply(ok = true, checkout_id = 7, status = status)
            vm.browserReturned(); runCurrent()
            assertTrue(status, vm.state.value.closeRequested)
            assertEquals(status, vm.state.value.status)
            assertEquals(7, vm.state.value.checkoutId)
            assertEquals(1, fake.checks)
            assertEquals(0, fake.starts)
            assertEquals(if (status in setOf("failed", "cancelled", "expired")) listOf("checkout_failed") else emptyList<String>(), events)
        }
    }
    @Test fun browserReturnJoinsAnExistingStatusReadAndUnknownResultsStayRecoverable() = runTest(dispatcher) {
        val fake = Fake()
        fake.overview = fake.overview.copy(lava = fake.overview.lava!!.copy(pending_checkout_id = 7))
        fake.deferredStatus = CompletableDeferred()
        val vm = fake.model(); runCurrent()
        vm.refresh(); runCurrent()
        vm.browserReturned(); runCurrent()
        assertEquals(1, fake.checks)
        fake.deferredStatus!!.complete(Response.success(LavaReply(ok = false, status = "paid")))
        runCurrent()
        assertFalse(vm.state.value.closeRequested)
        assertEquals("pending", vm.state.value.status)
        assertFalse(vm.state.value.busy)
        assertTrue(vm.state.value.error)
        fake.deferredStatus = null
        vm.refresh(); runCurrent()
        assertTrue(vm.state.value.closeRequested)
        assertEquals("pending", vm.state.value.status)
        assertEquals(0, fake.starts)
    }
    @Test fun serverBlockedAndUnpricedPlansCannotStart() = runTest(dispatcher) {
        val fake = Fake()
        fake.overview = fake.overview.copy(lava = LavaBlock(mode = "lava_only", plans = listOf(LavaPlan("12_months",12)), blocked_reason = "checkout_needs_review"))
        val vm = fake.model(); runCurrent(); vm.email("a@b.co"); vm.chooseProviderPlan("1_month"); vm.start(); runCurrent()
        assertEquals(0, fake.starts)
        assertEquals("", vm.state.value.plan)
    }
    @Test fun unacceptedClaimCannotChangeCheckoutMode() = runTest(dispatcher) {
        val fake = Fake(); val vm = fake.model(); runCurrent()
        vm.requestProviderClose(); runCurrent(); assertNotNull(vm.state.value.offer)
        vm.claim(); runCurrent()
        assertEquals("subscription", vm.state.value.mode)
        assertTrue(vm.state.value.error)
        fake.offer = fake.offer.copy(accepted = true)
        vm.claim(); runCurrent()
        assertEquals("exit_discount", vm.state.value.mode)
        assertNull(vm.state.value.offer)
    }
    @Test fun missingPromoClosesWithoutInventedOffer() = runTest(dispatcher) {
        val fake = Fake(); fake.offer = ExitReply(ok = true)
        val vm = fake.model(); runCurrent(); vm.requestProviderClose(); runCurrent()
        assertTrue(vm.state.value.closeRequested)
        assertNull(vm.state.value.offer)
    }
    @Test fun retiredExitPromoDoesNotSilentlyBecomeFullPrice() = runTest(dispatcher) {
        val fake = Fake(); val vm = fake.model(); runCurrent()
        vm.requestProviderClose(); runCurrent()
        fake.offer = fake.offer.copy(accepted = true)
        fake.overview = LavaOverview(ok = true)
        vm.claim(); runCurrent()
        assertEquals("exit_discount", vm.state.value.mode)
        assertTrue(vm.state.value.error)
        assertNull(vm.state.value.block)
        vm.start(); runCurrent(); assertEquals(0, fake.starts)
    }
    @Test fun regionChangeUsesServerPriceWithoutReloadAndPassesInvoiceCurrency() = runTest(dispatcher) {
        val fake = Fake()
        val rub = fake.plans.map { it.copy(currency = "RUB", amount = "900.00") }
        fake.overview = LavaOverview(true, LavaBlock(mode = "both", plans = fake.plans,
            currency = "USD", plans_by_currency = mapOf("USD" to fake.plans, "RUB" to rub)))
        val vm = fake.model(); runCurrent()
        assertEquals("USD", vm.state.value.currency)
        vm.chooseRegion("ru"); runCurrent()
        assertEquals("RUB", vm.state.value.currency)
        assertEquals("900.00", vm.state.value.visiblePlans.first().amount)
        assertEquals(1, fake.overviewReads)
        assertTrue(fake.overview.lava!!.prefersManual("tj"))
        assertTrue(fake.overview.lava!!.prefersManual("cn"))
        assertFalse(fake.overview.lava!!.prefersManual("ru"))
        vm.email("a@b.co"); vm.start(); runCurrent()
        assertEquals("RUB", fake.lastStart?.currency)
        fake.startReply.complete(Response.success(LavaReply(true, 7, "https://pay.lava.top/verified")))
        runCurrent()
        vm.chooseRegion("uz"); runCurrent()
        assertEquals("RUB", vm.state.value.currency)
        assertEquals(1, fake.overviewReads)
    }
    @Test fun onlyAcknowledgedProviderOpeningCanBePassedToManualCheckout() = runTest(dispatcher) {
        val fake = Fake()
        val vm = fake.model(); runCurrent()
        assertNull(vm.state.value.providerEntryId)
        fake.overview = fake.overview.copy(provider_entry_id = 42)
        vm.load(); runCurrent()
        assertEquals(42, vm.state.value.providerEntryId)
        vm.chooseRegion("cn"); runCurrent()
        assertEquals(42, vm.state.value.providerEntryId)
        assertEquals(2, fake.overviewReads)
    }
    @Test fun manualPendingCanRecoverWithoutOverridingProviderRecovery() {
        val pending = NativeLavaState(loading = false, block = LavaBlock(mode = "both", blocked_reason = "payment_pending"))
        assertTrue(pending.hasManualPending())
        assertTrue(pending.copy(block = pending.block!!.copy(mode = "lava_only")).hasManualPending())
        assertFalse(pending.copy(checkoutId = 7).hasManualPending())
        assertFalse(pending.copy(uncertainStart = true).hasManualPending())
        assertFalse(pending.copy(block = pending.block!!.copy(pending_checkout_id = 7)).hasManualPending())
        assertFalse(pending.copy(block = pending.block!!.copy(blocked_reason = "chargeback_open")).hasManualPending())
    }
    @Test fun providerUrlsAreHttpsAndExactHostOnly() {
        assertNotNull(safeLavaPaymentUrl("https://pay.lava.top/123"))
        listOf("http://pay.lava.top/a", "https://pay.lava.top.evil.example/a", "https://evil@pay.lava.top/a",
            "https://pay.lava.top:8443/a", "javascript:alert(1)", "https://example.com").forEach { assertNull(it, safeLavaPaymentUrl(it)) }
    }
    @Test fun delayedWebhookRefreshUpdatesSameInvoiceWithoutAnotherStart() = runTest(dispatcher) {
        val fake = Fake(); val vm = fake.model(); runCurrent()
        vm.email("a@b.co"); vm.start(); runCurrent()
        fake.startReply.complete(Response.success(LavaReply(true, 7, "https://pay.lava.top/verified")))
        runCurrent(); vm.urlOpened(true)
        repeat(3) { vm.refresh(); runCurrent(); assertEquals("pending", vm.state.value.status) }
        fake.statusReply = LavaReply(ok = true, checkout_id = 7, status = "paid")
        vm.refresh(); runCurrent()
        assertEquals("paid", vm.state.value.status)
        assertEquals(1, fake.starts)
        assertEquals(4, fake.checks)
    }
    @Test fun unacknowledgedPaidResponseCannotGrantPro() = runTest(dispatcher) {
        val fake = Fake()
        fake.overview = fake.overview.copy(lava = fake.overview.lava!!.copy(pending_checkout_id = 7))
        val vm = fake.model(); runCurrent()
        fake.statusReply = LavaReply(ok = false, status = "paid")
        vm.refresh(); runCurrent()
        assertEquals("pending", vm.state.value.status)
        assertTrue(vm.state.value.error)
        assertEquals(0, fake.starts)
    }
    @Test fun verifiedFailureReturnsToCanonicalPlansAndRetriesWithinTheSameAttempt() = runTest(dispatcher) {
        for (status in listOf("failed", "cancelled", "expired")) {
            val events = mutableListOf<String>()
            val telemetry = object : ProCheckoutTelemetry {
                override val attemptId = "opening-attempt"
                override val source = "course_limit"
                override fun ownsSession(token: String) = token == "token"
                override fun record(event: String, plan: String?, method: String?) { events += event }
            }
            val fake = Fake()
            fake.overview = fake.overview.copy(pro_analytics_version = 1)
            fake.startReply.complete(Response.success(LavaReply(true, 7, "https://pay.lava.top/old")))
            val vm = fake.model(telemetry); runCurrent()
            vm.chooseProviderPlan("12_months"); vm.email("learner@example.com"); vm.start(); runCurrent()
            fake.statusReply = LavaReply(ok = true, checkout_id = 7, status = status)
            vm.refresh(); runCurrent()
            assertEquals(2, fake.overviewReads)
            assertEquals(1, fake.starts)
            assertEquals(0, vm.state.value.checkoutId)
            assertEquals("", vm.state.value.status)
            assertNull(vm.state.value.paymentUrl)
            assertNull(vm.state.value.launchUrl)
            assertTrue(vm.state.value.paymentFailed)
            assertFalse(vm.state.value.uncertainStart)
            assertEquals("12_months", vm.state.value.plan)
            assertEquals("learner@example.com", vm.state.value.email)
            vm.refresh(); runCurrent()
            assertEquals(1, fake.checks)
            assertEquals(1, events.count { it == "checkout_failed" })
            fake.startReply = CompletableDeferred(Response.success(LavaReply(true, 8, "https://pay.lava.top/new")))
            vm.start(); vm.start(); runCurrent()
            assertEquals(2, fake.starts)
            assertEquals(8, vm.state.value.checkoutId)
            assertEquals("opening-attempt", fake.lastStart?.attempt_id)
            assertFalse(vm.state.value.paymentFailed)
        }
    }
    @Test fun failedPaymentRequiresAnAcknowledgedOverviewBeforeAnotherStart() = runTest(dispatcher) {
        val fake = Fake(); val vm = fake.model(); runCurrent()
        vm.email("a@b.co"); vm.start(); runCurrent()
        fake.startReply.complete(Response.success(LavaReply(true, 7, "https://pay.lava.top/old"))); runCurrent()
        fake.overviewFailure = true
        fake.statusReply = LavaReply(ok = true, checkout_id = 7, status = "failed")
        vm.refresh(); runCurrent(); vm.start(); runCurrent()
        assertTrue(vm.state.value.uncertainStart)
        assertTrue(vm.state.value.error)
        assertEquals(1, fake.starts)
        fake.overviewFailure = false
        fake.overview = fake.overview.copy(ok = false)
        vm.load(); runCurrent(); vm.start(); runCurrent()
        assertTrue(vm.state.value.uncertainStart)
        assertEquals(1, fake.starts)
        fake.overview = fake.overview.copy(ok = true)
        vm.load(); runCurrent()
        assertFalse(vm.state.value.uncertainStart)
        assertEquals(1, fake.starts)
    }
    @Test fun explicitPendingRecoveryReturnsToPlansWithoutRestoringOrStartingTheOldInvoice() = runTest(dispatcher) {
        val events = mutableListOf<String>()
        val telemetry = object : ProCheckoutTelemetry {
            override val attemptId = "pending-recovery-attempt"
            override val source = "course_limit"
            override fun ownsSession(token: String) = token == "token"
            override fun record(event: String, plan: String?, method: String?) { events += event }
        }
        val fake = Fake()
        fake.overview = fake.overview.copy(pro_analytics_version = 1,
            lava = fake.overview.lava!!.copy(pending_checkout_id = 7))
        val vm = fake.model(telemetry); runCurrent()
        vm.chooseProviderPlan("12_months"); vm.email("learner@example.com")
        vm.chooseOtherPlans(); vm.chooseOtherPlans(); runCurrent()
        assertEquals(1, fake.checks)
        assertEquals(2, fake.overviewReads)
        assertEquals(0, fake.starts)
        assertEquals(0, vm.state.value.checkoutId)
        assertNull(vm.state.value.block?.pending_checkout_id)
        assertEquals("", vm.state.value.status)
        assertNull(vm.state.value.paymentUrl)
        assertNull(vm.state.value.launchUrl)
        assertFalse(vm.state.value.paymentFailed)
        assertFalse(vm.state.value.uncertainStart)
        assertTrue(vm.state.value.choosingPlans)
        assertEquals("12_months", vm.state.value.plan)
        assertEquals("learner@example.com", vm.state.value.email)
        assertFalse(events.contains("checkout_failed"))
        vm.load(); runCurrent()
        assertEquals(0, vm.state.value.checkoutId)
        fake.startReply.complete(Response.success(LavaReply(true, 8, "https://pay.lava.top/new")))
        vm.start(); vm.start(); runCurrent()
        assertEquals(1, fake.starts)
        assertEquals(8, vm.state.value.checkoutId)
        assertEquals("pending-recovery-attempt", fake.lastStart?.attempt_id)
        assertFalse(vm.state.value.choosingPlans)
    }
    @Test fun pendingRecoveryJoinsStatusReadAndPaidOrUnknownCannotOpenANewCheckout() = runTest(dispatcher) {
        val fake = Fake()
        fake.overview = fake.overview.copy(lava = fake.overview.lava!!.copy(pending_checkout_id = 7))
        fake.deferredStatus = CompletableDeferred()
        val vm = fake.model(); runCurrent()
        vm.refresh(); runCurrent(); vm.chooseOtherPlans(); runCurrent()
        assertEquals(1, fake.checks)
        fake.deferredStatus!!.complete(Response.success(LavaReply(ok = false, status = "pending")))
        runCurrent(); vm.start(); runCurrent()
        assertEquals(7, vm.state.value.checkoutId)
        assertTrue(vm.state.value.error)
        assertEquals(1, fake.overviewReads)
        assertEquals(0, fake.starts)
        fake.deferredStatus = CompletableDeferred(Response.error(503, "{}".toResponseBody()))
        vm.chooseOtherPlans(); runCurrent(); vm.start(); runCurrent()
        assertEquals(7, vm.state.value.checkoutId)
        assertTrue(vm.state.value.error)
        assertEquals(0, fake.starts)
        fake.deferredStatus = null
        fake.statusReply = LavaReply(ok = true, checkout_id = 7, status = "unknown")
        vm.chooseOtherPlans(); runCurrent(); vm.start(); runCurrent()
        assertEquals("pending", vm.state.value.status)
        assertEquals(1, fake.overviewReads)
        assertTrue(vm.state.value.error)
        assertEquals(0, fake.starts)
        fake.statusReply = LavaReply(ok = true, checkout_id = 7, status = "paid")
        vm.chooseOtherPlans(); runCurrent(); vm.start(); runCurrent()
        assertEquals("paid", vm.state.value.status)
        assertEquals(7, vm.state.value.checkoutId)
        assertFalse(vm.state.value.choosingPlans)
        assertEquals(0, fake.starts)
    }
    @Test fun pendingRecoveryKeepsUncertaintyAndAnotherCanonicalPendingInvoiceFenced() = runTest(dispatcher) {
        val fake = Fake()
        fake.overview = fake.overview.copy(lava = fake.overview.lava!!.copy(pending_checkout_id = 7))
        val vm = fake.model(); runCurrent(); vm.email("learner@example.com")
        fake.overviewFailure = true
        vm.chooseOtherPlans(); runCurrent(); vm.start(); runCurrent()
        assertTrue(vm.state.value.uncertainStart)
        assertTrue(vm.state.value.error)
        assertEquals(0, fake.starts)
        fake.overviewFailure = false
        fake.overview = fake.overview.copy(ok = false)
        vm.load(); runCurrent(); vm.start(); runCurrent()
        assertTrue(vm.state.value.uncertainStart)
        assertEquals(0, fake.starts)
        fake.overview = fake.overview.copy(ok = true,
            lava = fake.overview.lava!!.copy(pending_checkout_id = 9))
        vm.load(); runCurrent(); vm.start(); runCurrent()
        assertEquals(9, vm.state.value.checkoutId)
        assertEquals("pending", vm.state.value.status)
        assertEquals(0, fake.starts)
    }
    @Test fun unacknowledgedFailureCannotDiscardPendingAndPaidCannotBeDowngraded() = runTest(dispatcher) {
        val fake = Fake()
        fake.overview = fake.overview.copy(lava = fake.overview.lava!!.copy(pending_checkout_id = 7))
        val vm = fake.model(); runCurrent()
        for (reply in listOf(LavaReply(ok = false, status = "failed"), LavaReply(ok = true, status = "unknown"))) {
            fake.statusReply = reply; vm.refresh(); runCurrent()
            assertEquals(7, vm.state.value.checkoutId)
            assertEquals("pending", vm.state.value.status)
            assertFalse(vm.state.value.paymentFailed)
            assertEquals(1, fake.overviewReads)
        }
        fake.statusReply = LavaReply(ok = true, status = "paid"); vm.refresh(); runCurrent()
        fake.statusReply = LavaReply(ok = true, status = "failed"); vm.refresh(); runCurrent()
        assertEquals("paid", vm.state.value.status)
        assertFalse(vm.state.value.paymentFailed)
        assertEquals(3, fake.checks)
    }
    @Test fun offerBackPreservesCheckoutAndFirstStepXExits() = runTest(dispatcher) {
        val fake = Fake(); val vm = fake.model(); runCurrent()
        vm.chooseProviderPlan("12_months"); vm.email("a@b.co")
        vm.requestProviderClose(); runCurrent(); assertNotNull(vm.state.value.offer)
        vm.dismissOffer()
        assertFalse(vm.state.value.closeRequested)
        assertNull(vm.state.value.offer)
        assertEquals("12_months", vm.state.value.plan)
        assertEquals("a@b.co", vm.state.value.email)
        vm.requestProviderClose(); runCurrent()
        assertTrue(vm.state.value.closeRequested)
        assertEquals(0, fake.claims)
    }
    @Test fun explicitOfferDeclineClosesWithoutClaimOrPayment() = runTest(dispatcher) {
        val fake = Fake(); val vm = fake.model(); runCurrent()
        vm.requestProviderClose(); runCurrent(); vm.declineOffer()
        assertTrue(vm.state.value.closeRequested)
        assertNull(vm.state.value.offer)
        assertEquals(0, fake.claims)
        assertEquals(0, fake.starts)
    }
    @Test fun emailValidationBlocksInvalidInvoiceBeforeSending() = runTest(dispatcher) {
        val fake = Fake(); val vm = fake.model(); runCurrent()
        listOf("", "a@", "a b@c.co", "a@b", "a@b.co\nno").forEach {
            vm.email(it); vm.start(); runCurrent()
        }
        assertEquals(0, fake.starts)
        assertTrue(validCheckoutEmail(" learner@example.com "))
    }

}
