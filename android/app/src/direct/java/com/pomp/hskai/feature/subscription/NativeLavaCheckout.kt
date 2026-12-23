package com.pomp.hskai.feature.subscription

import android.content.Intent
import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.background
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.Alignment
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.*
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.WarningAmber
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalDestructiveButton
import com.pomp.hskai.core.design.components.HskModalSecondaryButton
import com.pomp.hskai.core.design.components.HskModalTone
import com.pomp.hskai.core.design.components.HskSceneSurface

internal data class NativeLavaRoute(val ownsSurface: Boolean, val providerEntryId: Int? = null)

/** Returns route ownership plus the committed opening receipt for a manual fallback. No WebView. */
@Composable
internal fun NativeLavaCheckout(owner: ViewModelStoreOwner, origin: String, onClose: () -> Unit,
    repositoryOverride: LavaCheckoutRepository? = null,
    regionOverride: String? = null,
    routeOverride: String? = null,
    onRegionResolved: (String) -> Unit = {},
    onRegionSelected: (String) -> Unit = {},
    onRouteSelected: ((String) -> Unit)? = null,
    onProviderAvailable: (Boolean) -> Unit = {},
    limitOffer: Boolean = false,
    telemetry: ProCheckoutTelemetry? = null,
    allPlansOverride: Boolean? = null,
    onAllPlansChange: ((Boolean) -> Unit)? = null,
    launchPaymentOverride: ((String) -> Boolean)? = null,
    exitOffer: ExitReply? = null,
): NativeLavaRoute {
    // Keep the separate permanent-course product and existing discount entry routes manual.
    if (origin.startsWith("hsk30") || origin.contains("discount")) return NativeLavaRoute(false)
    val context = LocalContext.current
    val app = context.applicationContext as HskAiApplication
    val repository = remember(app, repositoryOverride, origin) { repositoryOverride ?: LavaCheckoutRepository(app.nativeApi(AndroidLavaApi::class.java),
        app.authRepository::accessToken, app.authRepository::invalidateSession, origin) }
    // One provider model per visible host. A reused session model could expose
    // its previous manual fallback before the next provider read starts, mounting
    // and loading the manual host twice on reopen.
    val providerOwner = remember(owner, origin) { object : ViewModelStoreOwner {
        override val viewModelStore = ViewModelStore()
    } }
    DisposableEffect(providerOwner) { onDispose { providerOwner.viewModelStore.clear() } }
    val model: LavaCheckoutViewModel = viewModel(viewModelStoreOwner = providerOwner, key = "lava:$origin",
        factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                LavaCheckoutViewModel(repository, context.resources.configuration.locales[0].language.let {
                    if (it == "tg") "tj" else if (it in setOf("uz", "ru", "tj")) it else "uz"
                }, savedRegion = { if (repositoryOverride == null) app.appSettings.paymentRegion() else null },
                    saveRegion = { if (repositoryOverride == null) app.appSettings.setPaymentRegion(it) },
                    regionHint = { if (repositoryOverride == null) localCheckoutRegion(context.resources.configuration.locales[0].language) else "other" },
                    telemetry = telemetry, exitOffer = exitOffer) as T
        })
    val state by model.state.collectAsStateWithLifecycle()
    var localAllPlans by rememberSaveable(origin) { mutableStateOf(false) }
    val allPlans = allPlansOverride ?: localAllPlans
    val setAllPlans: (Boolean) -> Unit = { if (allPlansOverride == null) localAllPlans = it; onAllPlansChange?.invoke(it) }
    var emailStep by rememberSaveable(origin) { mutableStateOf(false) }
    var emailInvalid by rememberSaveable(origin) { mutableStateOf(false) }
    var awaitingBrowserReturn by rememberSaveable(origin) { mutableStateOf(false) }
    var browserBackgrounded by rememberSaveable(origin) { mutableStateOf(false) }
    var browserReturned by rememberSaveable(origin) { mutableStateOf(false) }
    LaunchedEffect(state.choosingPlans, state.checkoutId) {
        if (state.choosingPlans && state.checkoutId == 0) {
            emailStep = false
            emailInvalid = false
            awaitingBrowserReturn = false
            browserBackgrounded = false
            browserReturned = false
            if (limitOffer && !state.paymentFailed) setAllPlans(true)
        }
    }
    var emailFocused by remember { mutableStateOf(false) }
    var manual by rememberSaveable(origin) { mutableStateOf(false) }
    val block = state.block
    val effectiveRegion = regionOverride ?: state.region
    val regionReady = state.checkoutId > 0 || block?.subscription != null || state.mode != "subscription" || state.region == effectiveRegion
    val canChooseRoute = !state.loading && !state.busy && !state.error && state.mode == "subscription" &&
        state.checkoutId == 0 && !state.uncertainStart && block?.subscription == null && block?.blocked_reason == null
    val canUseManual = canChooseRoute && block?.mode == "both"
    LaunchedEffect(state.region, regionOverride) {
        if (state.region.isNotBlank()) {
            if (regionOverride == null) onRegionResolved(state.region)
            else if (regionOverride != state.region) model.chooseRegion(regionOverride)
        }
    }
    val providerAvailable = canUseManual && block?.providerCurrencies()?.isNotEmpty() == true
    LaunchedEffect(providerAvailable) { onProviderAvailable(providerAvailable) }
    val lifecycle = LocalLifecycleOwner.current
    val close by rememberUpdatedState(onClose)
    LaunchedEffect(model) { model.closeEvents.collect { close() } }
    DisposableEffect(lifecycle, model) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_PAUSE && awaitingBrowserReturn) browserBackgrounded = true
            if (event == Lifecycle.Event.ON_RESUME && awaitingBrowserReturn && browserBackgrounded) {
                awaitingBrowserReturn = false
                browserBackgrounded = false
                browserReturned = true
            }
        }
        lifecycle.lifecycle.addObserver(observer)
        onDispose { lifecycle.lifecycle.removeObserver(observer) }
    }
    LaunchedEffect(browserReturned, state.loading, state.checkoutId) {
        if (browserReturned && !state.loading) {
            browserReturned = false
            model.browserReturned()
        }
    }
    LaunchedEffect(state.launchUrl) {
        state.launchUrl?.let { url ->
            val success = runCatching {
                val allowed = safeLavaPaymentUrl(url) ?: error("invalid_provider_url")
                launchPaymentOverride?.invoke(allowed) ?: run {
                    context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(allowed)))
                    true
                }
            }.getOrDefault(false)
            awaitingBrowserReturn = success
            browserBackgrounded = false
            model.urlOpened(success)
        }
    }
    // Manual receipt recovery is not a new sale. Never hide it behind a blocked provider screen.
    if (state.hasManualPending()) return NativeLavaRoute(false, state.providerEntryId)
    val automaticManual = block?.prefersManual(effectiveRegion) == true
    if ((canUseManual && (routeOverride == "manual" ||
            (routeOverride != "lava" && (manual || automaticManual)))) ||
        (!state.loading && block == null && state.mode == "subscription" && !state.uncertainStart)) return NativeLavaRoute(false, state.providerEntryId)
    if (block?.mode == "manual_only" && block.subscription == null && state.checkoutId == 0 &&
        block.blocked_reason == null && !state.error) return NativeLavaRoute(false, state.providerEntryId)
    var supportOpen by remember { mutableStateOf(false) }
    var cancelConfirm by remember { mutableStateOf(false) }
    val primaryPlans = providerDisplayPlans(state.visiblePlans, limitOffer && !allPlans)
    LaunchedEffect(primaryPlans.map { it.plan_type }, emailStep, state.loading) {
        if (!state.loading && !emailStep && primaryPlans.isNotEmpty() && primaryPlans.none { it.plan_type == state.plan })
            model.chooseProviderPlan(primaryPlans.first().plan_type, userAction = false)
    }
    val terminal = state.checkoutId > 0 || block?.subscription != null
    val firstStep = state.mode == "subscription" && state.offer == null && !terminal && !emailStep && !(limitOffer && allPlans)
    val focus = androidx.compose.ui.platform.LocalFocusManager.current
    val keyboard = androidx.compose.ui.platform.LocalSoftwareKeyboardController.current
    val navigate: () -> Unit = {
        focus.clearFocus()
        keyboard?.hide()
        when {
            state.offer != null -> model.dismissOffer()
            terminal -> model.close()
            emailStep -> emailStep = false
            limitOffer && allPlans -> setAllPlans(false)
            else -> model.requestProviderClose()
        }
    }
    val canNavigate = !state.busy || state.checkoutId > 0
    BackHandler { if (canNavigate) navigate() }
    // A return before the webhook is normal. Keep checking the same invoice,
    // only in the foreground; backgrounding cancels the timer, never starts a sale.
    LaunchedEffect(lifecycle, model, state.checkoutId, state.uncertainStart) {
        lifecycle.lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) {
            if (model.state.value.uncertainStart && !model.state.value.loading) model.load()
            if (model.state.value.checkoutId > 0) {
                repeat(180) {
                    val current = model.state.value
                    if (current.status !in setOf("pending", "")) return@repeatOnLifecycle
                    model.refresh()
                    kotlinx.coroutines.delay(5_000)
                }
            }
        }
    }
    HskSceneSurface(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize().background(com.pomp.hskai.core.design.ProColors.Paper)
            .safeDrawingPadding().imePadding().widthIn(max = 520.dp).padding(horizontal = 16.dp)) {
            CheckoutHeader(firstStep, navigate, { focus.clearFocus(); keyboard?.hide(); supportOpen = true }, enabled = canNavigate)
            if (!limitOffer && !terminal && state.offer == null) CheckoutProgress(if (emailStep) 1 else 0,
                if (block?.email.isNullOrBlank()) 2 else 1)
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(vertical = 16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)) {
                when {
                    state.offer != null -> {
                        CheckoutPanda(Modifier.align(Alignment.CenterHorizontally).size(172.dp), pose = "gift")
                        Text(stringResource(R.string.checkout_exit_title), fontSize = 28.sp,
                            fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center,
                            color = com.pomp.hskai.core.design.ProColors.Ink, modifier = Modifier.fillMaxWidth())
                    }
                    state.loading || !regionReady -> {
                        if (limitOffer && !allPlans) LimitOfferHero(origin)
                        else Text(stringResource(R.string.sub_plans_heading), color = com.pomp.hskai.core.design.ProColors.Ink,
                            fontSize = 16.sp, fontWeight = FontWeight.ExtraBold)
                        ProviderPlanSkeleton(limitOffer && !allPlans)
                    }
                    state.checkoutId > 0 -> {
                        ProviderStatus(state)
                    }
                    block?.subscription != null -> {
                        CheckoutPanda(Modifier.align(Alignment.CenterHorizontally).size(148.dp))
                        Text(stringResource(R.string.checkout_paid_title), fontSize = 28.sp, fontWeight = FontWeight.ExtraBold,
                            color = com.pomp.hskai.core.design.ProColors.Ink, textAlign = TextAlign.Center,
                            modifier = Modifier.fillMaxWidth())
                        val endDate = block.subscription.pro_until?.let { value -> runCatching {
                            java.time.Instant.parse(value).atZone(java.time.ZoneId.systemDefault()).toLocalDate()
                                .format(java.time.format.DateTimeFormatter.ofPattern("dd.MM.yyyy"))
                        }.getOrNull() }
                        if (endDate != null) Text(stringResource(if (block.subscription.auto_renew)
                            R.string.checkout_subscription_active_body else R.string.checkout_subscription_cancelled_body, endDate),
                            color = com.pomp.hskai.core.design.ProColors.Muted)
                        if (block.subscription.auto_renew) TextButton(onClick = { cancelConfirm = true }, enabled = !state.busy) {
                            Text(stringResource(R.string.lava_cancel), color = com.pomp.hskai.core.design.ProColors.CtaDeep)
                        }
                    }
                    block != null && emailStep -> {
                        val plan = state.visiblePlans.firstOrNull { it.plan_type == state.plan }
                        Text(stringResource(R.string.checkout_email), fontSize = 24.sp,
                            fontWeight = FontWeight.ExtraBold, color = com.pomp.hskai.core.design.ProColors.Ink)
                        plan?.let {
                            val term = if (it.months == 12) stringResource(R.string.checkout_year)
                                else stringResource(R.string.lava_months, it.months)
                            Text("$term · ${it.amount.orEmpty()} ${it.currency}",
                                color = com.pomp.hskai.core.design.ProColors.Muted,
                                modifier = Modifier.testTag("provider-email-summary"))
                        }
                        val label = stringResource(R.string.lava_email)
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(label, color = if (emailInvalid && !validCheckoutEmail(state.email)) MaterialTheme.colorScheme.error
                            else com.pomp.hskai.core.design.ProColors.Ink, fontWeight = FontWeight.Medium)
                        OutlinedTextField(value = state.email, onValueChange = model::email,
                            enabled = !state.busy, singleLine = true,
                            isError = emailInvalid && !validCheckoutEmail(state.email),
                            supportingText = if (emailInvalid && !validCheckoutEmail(state.email)) {
                                { Text(stringResource(R.string.checkout_email_invalid)) }
                            } else null,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Done),
                            keyboardActions = KeyboardActions(onDone = {
                                emailInvalid = !validCheckoutEmail(state.email)
                                if (!emailInvalid) model.start()
                            }),
                            shape = RoundedCornerShape(16.dp), modifier = Modifier.fillMaxWidth()
                                .testTag("provider-email").semantics { contentDescription = label }
                                .onFocusChanged {
                                    if (emailFocused && !it.isFocused) emailInvalid = !validCheckoutEmail(state.email)
                                    emailFocused = it.isFocused
                                })
                        }
                    }
                    block != null -> {
                        if (limitOffer && !allPlans) LimitOfferHero(origin)
                        else Text(stringResource(R.string.sub_plans_heading), fontSize = 16.sp,
                            fontWeight = FontWeight.ExtraBold, color = com.pomp.hskai.core.design.ProColors.Ink)
                        if (state.mode == "exit_discount") Text(stringResource(R.string.checkout_exit_body),
                            textAlign = TextAlign.Center, color = com.pomp.hskai.core.design.ProColors.Muted,
                            modifier = Modifier.fillMaxWidth())
                        val plans = providerDisplayPlans(state.visiblePlans, limitOffer && !allPlans)
                        if (plans.isEmpty()) {
                            Text(stringResource(R.string.sub_unavailable), color = com.pomp.hskai.core.design.ProColors.Muted)
                            TextButton(onClick = model::load, enabled = !state.busy) { Text(stringResource(R.string.sub_retry)) }
                        }
                        ProviderPlans(plans, state.plan, !state.busy, limitOffer,
                            { model.chooseProviderPlan(it) })
                        if (state.mode == "subscription") ProviderRegionSelector(effectiveRegion, canChooseRoute) {
                            model.chooseRegion(it); manual = false; onRegionSelected(it)
                        }
                        if (canUseManual && (!limitOffer || allPlans)) {
                            OutlinedButton(onClick = { manual = true; onRouteSelected?.invoke("manual") },
                                enabled = !state.busy, shape = RoundedCornerShape(16.dp),
                                border = androidx.compose.foundation.BorderStroke(1.dp, com.pomp.hskai.core.design.ProColors.Line),
                                modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp)) {
                                Column(Modifier.weight(1f)) {
                                    Text(stringResource(R.string.checkout_manual), color = com.pomp.hskai.core.design.ProColors.Ink)
                                    Text(stringResource(R.string.checkout_manual_hint), color = com.pomp.hskai.core.design.ProColors.Muted,
                                        fontSize = 12.sp)
                                }
                            }
                        }
                        if (block.blocked_reason != null) Text(stringResource(R.string.lava_blocked),
                            color = com.pomp.hskai.core.design.ProColors.Muted)
                    }
                }
                if (state.paymentFailed) Text(stringResource(R.string.sub_pro_rejected_title), color = MaterialTheme.colorScheme.error)
                if (state.uncertainStart && !state.paymentFailed) Text(stringResource(R.string.lava_uncertain), color = com.pomp.hskai.core.design.ProColors.Muted)
                if (state.error) {
                    Text(stringResource(R.string.lava_error), color = MaterialTheme.colorScheme.error)
                    if (state.checkoutId == 0) TextButton(onClick = model::load, enabled = !state.busy) {
                        Text(stringResource(R.string.hsk_course_lesson_flow_retry))
                    }
                }
            }
            Column(Modifier.fillMaxWidth().padding(top = 12.dp, bottom = 16.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)) {
                when {
                    state.offer != null -> {
                        CheckoutPrimary(stringResource(R.string.checkout_exit_accept), busy = state.busy, onClick = model::claim)
                        TextButton(onClick = model::declineOffer, enabled = !state.busy, modifier = Modifier.fillMaxWidth()) {
                            Text(stringResource(R.string.checkout_exit_decline), color = com.pomp.hskai.core.design.ProColors.Muted)
                        }
                    }
                    state.checkoutId > 0 -> {
                        if (state.status == "paid") {
                            CheckoutPrimary(stringResource(R.string.sub_return_app), onClick = onClose)
                        } else {
                            CheckoutPrimary(stringResource(if (state.busy) R.string.sub_payment_checking else R.string.lava_check),
                                busy = state.busy, onClick = model::refresh)
                            TextButton(onClick = model::chooseOtherPlans, enabled = !state.busy,
                                modifier = Modifier.fillMaxWidth().testTag("provider-other-plans")) {
                                Text(stringResource(R.string.lava_other_plans))
                            }
                        }
                    }
                    block?.subscription != null -> CheckoutPrimary(stringResource(R.string.sub_return_app), onClick = onClose)
                    else -> {
                        CheckoutPrimary(stringResource(if (limitOffer && !emailStep) R.string.limit_sheet_get_pro else R.string.lava_pay),
                            busy = state.busy, enabled = !state.loading && !state.uncertainStart &&
                                block?.blocked_reason == null && state.region == effectiveRegion && state.plan.isNotBlank() &&
                                (!emailStep || state.email.isNotBlank())) {
                            telemetry?.record("plan_selected", state.plan, "lava")
                            if (block?.email.isNullOrBlank() && !emailStep) emailStep = true
                            else {
                                emailInvalid = !validCheckoutEmail(state.email)
                                if (!emailInvalid) model.start()
                            }
                        }
                        if (limitOffer && !allPlans && !emailStep) TextButton(onClick = { telemetry?.record("more_opened", state.plan, "lava"); setAllPlans(true) },
                            enabled = !state.loading && !state.busy, modifier = Modifier.fillMaxWidth()) {
                            Text(stringResource(R.string.lava_other_plans), color = com.pomp.hskai.core.design.ProColors.Muted)
                        }
                    }
                }
            }
        }
    }
    if (supportOpen) ProviderSupportSheet(onDismiss = { supportOpen = false })
    if (cancelConfirm) {
        HskCenteredModal(
            onDismissRequest = { cancelConfirm = false },
            title = stringResource(R.string.lava_cancel),
            subtitle = stringResource(R.string.checkout_cancel_confirm),
            icon = Icons.Filled.WarningAmber,
            tone = HskModalTone.DESTRUCTIVE,
            centeredHeader = true,
            containerColor = com.pomp.hskai.core.design.ProColors.Surface,
            borderColor = com.pomp.hskai.core.design.ProColors.Line,
            footer = {
                HskModalDestructiveButton(
                    text = stringResource(R.string.lava_cancel),
                    onClick = {
                        cancelConfirm = false
                        model.cancelRenewal()
                    },
                )
                HskModalSecondaryButton(
                    text = stringResource(R.string.action_back),
                    onClick = { cancelConfirm = false },
                )
            },
        )
    }
    return NativeLavaRoute(true)
}

internal fun providerDisplayPlans(plans: List<LavaPlan>, compact: Boolean): List<LavaPlan> {
    val priced = plans.filter { it.amount != null && it.months in setOf(1, 3, 6, 12) }
    if (!compact) return priced
    return priced.filter { it.plan_type in setOf("1_month", "12_months") }.ifEmpty { priced.take(2) }
}

@Composable
private fun ProviderPlans(plans: List<LavaPlan>, selected: String, enabled: Boolean, compact: Boolean, onSelect: (String) -> Unit) {
    BoxWithConstraints(Modifier.fillMaxWidth().testTag("provider-plans")) {
        val singleColumn = !compact && maxWidth <= 400.dp && plans.size == 2
        val rows = when {
            singleColumn -> plans.map { listOf(it) }
            !compact && maxWidth <= 400.dp && plans.size == 3 -> listOf(plans.take(1), plans.drop(1))
            else -> plans.chunked(2)
        }
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            rows.forEach { row ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    row.forEach { plan ->
                        ProviderPlanCard(plan, selected == plan.plan_type, { onSelect(plan.plan_type) },
                            Modifier.weight(1f).testTag("provider-plan:${plan.plan_type}"), compact, enabled)
                    }
                }
            }
        }
    }
}

@Composable
private fun ProviderPlanCard(plan: LavaPlan, selected: Boolean, onClick: () -> Unit,
    modifier: Modifier = Modifier, compact: Boolean = false, enabled: Boolean = true) {
    CheckoutPlanTile(if (plan.months == 12) stringResource(R.string.checkout_year) else stringResource(R.string.lava_months, plan.months), plan.amount.orEmpty(), plan.currency,
        if ((plan.discount_percent ?: 0) > 0) plan.base_amount else comparisonPrice(plan.amount.orEmpty()),
        selected, onClick, modifier, compact,
        badge = plan.discount_percent?.takeIf { it > 0 }?.let { "−$it%" }, enabled = enabled)
}

@Composable
private fun ProviderStatus(state: NativeLavaState) {
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(16.dp)) {
        CheckoutPanda(Modifier.size(148.dp), pose = if (state.status == "paid") "celebrate" else "read")
        Text(stringResource(when (state.status) {
            "paid" -> R.string.checkout_paid_title
            "pending", "" -> R.string.checkout_pending_title
            else -> R.string.sub_pro_rejected_title
        }), color = com.pomp.hskai.core.design.ProColors.Ink, fontSize = 24.sp,
            lineHeight = 30.sp, fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center)
        Text(stringResource(when (state.status) {
            "paid" -> R.string.sub_pro_approved_body
            "pending", "" -> R.string.lava_pending
            else -> R.string.lava_failed
        }),
            color = com.pomp.hskai.core.design.ProColors.Muted, textAlign = TextAlign.Center)
        if (state.busy) CircularProgressIndicator(Modifier.size(24.dp),
            color = com.pomp.hskai.core.design.ProColors.Cta, strokeWidth = 2.dp)
    }
}

@Composable
private fun ProviderPlanSkeleton(compact: Boolean) {
    Column(Modifier.fillMaxWidth().testTag("provider-plans"), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        repeat(if (compact) 1 else 2) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                repeat(2) {
                    com.pomp.hskai.core.design.components.HskContentSkeleton(rows = 2, leadingCircle = false,
                        modifier = Modifier.weight(1f).height(if (compact) 112.dp else 130.dp))
                }
            }
        }
    }
}

@Composable
private fun ProviderRegionSelector(region: String, enabled: Boolean, onSelect: (String) -> Unit) {
    CheckoutCountrySelector(region, CHECKOUT_REGIONS, onSelect, enabled)

}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ProviderSupportSheet(onDismiss: () -> Unit) {
    val context = LocalContext.current
    val app = context.applicationContext as HskAiApplication
    var url by remember { mutableStateOf("") }
    var loading by remember { mutableStateOf(true) }
    var attempt by remember { mutableIntStateOf(0) }
    LaunchedEffect(attempt) {
        loading = true
        val result = app.featureRepository.profile()
        if (result is com.pomp.hskai.core.network.ApiResult.Success) url = result.value.supportUrl
        loading = false
    }
    ModalBottomSheet(onDismissRequest = onDismiss, containerColor = com.pomp.hskai.core.design.ProColors.Surface) {
        Column(Modifier.fillMaxWidth().padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(stringResource(R.string.sub_help_title), fontSize = 22.sp, fontWeight = FontWeight.Bold)
            Text(stringResource(R.string.sub_help_body))
            CheckoutPrimary(stringResource(if (url.isNotBlank()) R.string.sub_help_button else R.string.sub_retry), busy = loading) {
                if (url.isNotBlank()) runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
                else attempt++
            }
        }
    }
}
