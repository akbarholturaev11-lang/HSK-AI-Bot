package com.pomp.hskai.feature.limit

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.ViewModelStoreOwner
import com.pomp.hskai.data.repository.FeatureRepository

/** The APK opens a native checkout; access is always refreshed from the server. */
@Composable
fun rememberLimitGate(
    repository: FeatureRepository,
    viewModelStoreOwner: ViewModelStoreOwner,
    supportUrl: String,
    isRefreshing: Boolean,
    onRefreshAccess: () -> Unit,
    onOpenSubscription: (String) -> Unit = {},
    trialEligible: Boolean = false,
    trialStarting: Boolean = false,
    trialError: String = "",
    onStartTrial: (String) -> Unit = {},
    onLimitPresented: () -> Unit = {},
    onLimitDismissed: () -> Unit = {},
    accessActive: Boolean = false,
    accessUntil: String? = null,
    // Google Play only; this build has its own checkout.
    proInBrowser: Boolean = false,
    onOpenProInBrowser: () -> Unit = {},
): LimitGate {
    val context = LocalContext.current
    var recheckAsked by remember { mutableStateOf(false) }
    var recheckFoundNothing by remember { mutableStateOf(false) }
    LaunchedEffect(isRefreshing) {
        if (isRefreshing) {
            if (recheckAsked) recheckFoundNothing = false
        } else if (recheckAsked) {
            recheckAsked = false
            recheckFoundNothing = true
        }
    }
    return LimitGate(
        state = LimitGateState(
            isBusy = isRefreshing,
            supportUrl = supportUrl,
            recheckFoundNothing = recheckFoundNothing,
            trialEligible = trialEligible,
            trialStarting = trialStarting,
            trialError = trialError,
            canSubscribe = true,
            accessActive = accessActive,
            accessUntil = accessUntil,
        ),
        actions = LimitGateActions(
            onPresented = onLimitPresented,
            onDismissed = onLimitDismissed,
            onUnlock = onOpenSubscription,
            onRecheck = {
                recheckAsked = true
                recheckFoundNothing = false
                onRefreshAccess()
            },
            onSupport = {
                if (supportUrl.isNotBlank()) {
                    try {
                        context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(supportUrl)))
                    } catch (_: ActivityNotFoundException) { }
                }
            },
            onStartTrial = onStartTrial,
        ),
    )
}

/** The PWA limit offer and its payment steps share one native full-screen task. */
@Composable
fun ChannelLimitCheckout(sourceKey: String, limit: LimitGate, onClose: () -> Unit,
    modifier: androidx.compose.ui.Modifier, offer: com.pomp.hskai.data.api.ProOfferDto? = null,
    onPractice: () -> Unit = {}, onOpened: () -> Unit = {}, onRestored: () -> Unit = {}): Boolean {
    if (!limit.state.canSubscribe) return false
    var discount by remember(sourceKey) { mutableStateOf<com.pomp.hskai.feature.subscription.ExitReply?>(null) }
    if (offer != null && !proOfferDecided(offer, sourceKey, limit, onClose, onPractice, onOpened, onRestored) { discount = it }) return true
    val parentContext = LocalContext.current
    val parentConfiguration = androidx.compose.ui.platform.LocalConfiguration.current
    val parentDensity = androidx.compose.ui.platform.LocalDensity.current
    val app = parentContext.applicationContext as com.pomp.hskai.HskAiApplication
    val owner = remember(sourceKey) { object : ViewModelStoreOwner {
        override val viewModelStore = androidx.lifecycle.ViewModelStore()
    } }
    androidx.compose.runtime.DisposableEffect(owner) { onDispose { owner.viewModelStore.clear() } }
    androidx.compose.ui.window.Dialog(onDismissRequest = onClose,
        properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false,
            decorFitsSystemWindows = false, dismissOnBackPress = false)) {
        androidx.compose.runtime.CompositionLocalProvider(
            LocalContext provides parentContext,
            androidx.compose.ui.platform.LocalConfiguration provides parentConfiguration,
            androidx.compose.ui.platform.LocalDensity provides parentDensity,
        ) {
        com.pomp.hskai.core.design.components.FullScreenDialogInsets()
        androidx.compose.foundation.layout.Box(modifier) {
            com.pomp.hskai.feature.subscription.DirectSubscriptionCheckoutHost(
                repository = app.featureRepository, viewModelStoreOwner = owner,
                origin = sourceKey, providerRepositoryOverride = null, limitOffer = true, exitOffer = discount,
                onClose = { limit.actions.onRecheck(); onClose() },
            )
        }
        }
    }
    return true
}
