package com.pomp.hskai.feature.profile

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.*
import androidx.compose.ui.res.stringResource
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskSkeletonBlock
import com.pomp.hskai.core.design.components.HSK_SKELETON_TAG
import com.pomp.hskai.core.design.components.HskSceneSurface
import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.core.time.serverInstant
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

@Composable
fun InboxScreen(
    state: InboxUiState,
    listState: LazyListState,
    onBack: () -> Unit,
    onRetry: () -> Unit,
    onOpenChallenges: () -> Unit,
    onAction: (String) -> Unit,
    externalCheckout: Boolean = BuildConfig.EXTERNAL_CHECKOUT_ENABLED,
) {
    BackHandler(onBack = onBack)
    val rows = remember(state.feed, externalCheckout) { state.feed?.let { inboxRows(it, externalCheckout) }.orEmpty() }
    val density = LocalDensity.current
    var errorHeight by remember { mutableIntStateOf(0) }
    val errorInset = if (state.error != null) with(density) { errorHeight.toDp() } else 0.dp
    HskSceneSurface(modifier = Modifier.fillMaxSize().testTag("inbox-surface")) {
        Column(Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding()) {
            Row(Modifier.fillMaxWidth().padding(horizontal = PompSpacing.Small), verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onBack, modifier = Modifier.size(PompSpacing.XXXLarge)) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.hsk_common_action_back), tint = PompColors.InkSecondary)
                }
                Text(stringResource(R.string.hsk_common_desktopA11y_notifications),
                    style = MaterialTheme.typography.titleLarge, color = PompColors.Ink,
                    modifier = Modifier.weight(1f).semantics { heading() })
                if (state.error == null) {
                    IconButton(onClick = onRetry, enabled = !state.loading, modifier = Modifier.size(PompSpacing.XXXLarge)) {
                        Icon(Icons.Filled.Refresh, stringResource(R.string.hsk_common_common_refresh), tint = PompColors.InkSecondary)
                    }
                } else Spacer(Modifier.size(PompSpacing.XXXLarge))
            }
            Box(Modifier.weight(1f).fillMaxWidth()) {
                LazyColumn(
                    state = listState,
                    modifier = Modifier.fillMaxSize().testTag("inbox-list"),
                    contentPadding = PaddingValues(
                        start = PompSpacing.Large, end = PompSpacing.Large, top = PompSpacing.Large,
                        bottom = PompSpacing.Large + errorInset,
                    ),
                    verticalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
                ) {
                    item(key = "challenges") {
                        Row(
                            modifier = Modifier.fillMaxWidth().heightIn(min = PompSpacing.XXXLarge)
                                .clickable(role = Role.Button, onClick = onOpenChallenges)
                                .padding(vertical = PompSpacing.Medium),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(stringResource(R.string.rating_challenges_bell), color = PompColors.Ink,
                                style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                            Icon(Icons.Filled.ChevronRight, contentDescription = null, tint = PompColors.InkSecondary)
                        }
                    }
                    items(rows, key = { it.id }) { row ->
                        InboxNoticeRow(row, onAction, externalCheckout)
                    }
                    // Retried content stays in place; only the trailing slot is pending.
                    if (state.loading) item(key = "loading") {
                        InboxPendingRows(count = if (rows.isEmpty()) 4 else 1)
                    }
                    if (!state.loading && state.error == null && rows.isEmpty()) item(key = "empty") {
                        Text(stringResource(R.string.hsk_course_pwa_inbox_empty), color = PompColors.InkSecondary)
                    }
                }
                state.error?.let { error ->
                    Snackbar(
                        modifier = Modifier.align(Alignment.BottomCenter)
                            .onSizeChanged { errorHeight = it.height }
                            .padding(PompSpacing.Large)
                            .semantics { liveRegion = LiveRegionMode.Polite },
                        actionOnNewLine = true,
                        action = {
                            TextButton(onClick = onRetry, colors = ButtonDefaults.textButtonColors(
                                contentColor = MaterialTheme.colorScheme.inverseOnSurface,
                            )) { Text(stringResource(R.string.hsk_course_lesson_flow_retry)) }
                        },
                    ) {
                        Text(stringResource(error.messageRes), style = MaterialTheme.typography.bodyLarge)
                    }
                }
            }
        }
    }
}

/** Match the flat notice anatomy; no avatar, trailing metric or raised card is pending. */
@Composable
private fun InboxPendingRows(count: Int) {
    val loading = stringResource(R.string.hsk_common_state_loading)
    val density = LocalDensity.current
    val titleHeight = with(density) { MaterialTheme.typography.titleMedium.lineHeight.toDp() }
    val bodyHeight = with(density) { MaterialTheme.typography.bodyLarge.lineHeight.toDp() }
    val metaHeight = with(density) { MaterialTheme.typography.bodyMedium.lineHeight.toDp() }
    Column(Modifier.fillMaxWidth().testTag(HSK_SKELETON_TAG).semantics {
        contentDescription = loading
        progressBarRangeInfo = ProgressBarRangeInfo.Indeterminate
    }, verticalArrangement = Arrangement.spacedBy(PompSpacing.Medium)) {
        repeat(count) {
            Column(Modifier.fillMaxWidth().padding(vertical = PompSpacing.Medium)) {
                InboxPendingLine(.56f, titleHeight)
                InboxPendingLine(.92f, bodyHeight)
                InboxPendingLine(.72f, bodyHeight)
                InboxPendingLine(.36f, metaHeight)
                HorizontalDivider(Modifier.padding(top = PompSpacing.Medium), color = PompColors.Divider)
            }
        }
    }
}

@Composable
private fun InboxPendingLine(width: Float, lineHeight: Dp) {
    Box(Modifier.fillMaxWidth().height(lineHeight), contentAlignment = Alignment.CenterStart) {
        HskSkeletonBlock(Modifier.fillMaxWidth(width).height(lineHeight / 2))
    }
}

@Composable
private fun InboxNoticeRow(row: InboxRow, onAction: (String) -> Unit, externalCheckout: Boolean) {
    val payment = row.payment
    val approved = payment?.status == "approved"
    val hsk30 = payment?.planType == "hsk30_unlock"
    val title = row.notice?.title ?: stringResource(when {
        hsk30 && approved -> R.string.hsk_course_subscription_page_payment_approved_title
        hsk30 -> R.string.hsk_course_subscription_page_payment_rejected_title
        approved -> R.string.hsk_course_subscription_page_pro_approved_title
        else -> R.string.hsk_course_subscription_page_pro_rejected_title
    })
    val body = row.notice?.body ?: if (approved) stringResource(
        if (hsk30) R.string.hsk_course_subscription_page_payment_approved_text
        else R.string.hsk_course_subscription_page_pro_approved_text
    ) else payment?.reason.orEmpty()
    val actionable = row.action in setOf("course", "rating", "friends", "quests", "profile", "subscription", "hsk30_subscription") &&
        (externalCheckout || row.action !in setOf("subscription", "hsk30_subscription"))
    Column(Modifier.fillMaxWidth()
        .then(if (actionable) Modifier.clickable(role = Role.Button) { onAction(row.action) } else Modifier)
        .padding(vertical = PompSpacing.Medium).heightIn(min = PompSpacing.XXXLarge)) {
        Text(title, style = MaterialTheme.typography.titleMedium, color = PompColors.Ink)
        if (body.isNotBlank() && body != title) Text(body, color = PompColors.InkSecondary, style = MaterialTheme.typography.bodyLarge)
        val locale = LocalConfiguration.current.locales[0]
        val stamp = remember(row.createdAt, locale) {
            runCatching { DateTimeFormatter.ofLocalizedDateTime(FormatStyle.SHORT).withLocale(locale)
                .format(serverInstant(row.createdAt).atZone(LearnerZone.current())) }.getOrDefault("")
        }
        val meta = listOfNotNull(payment?.let { "№${it.paymentId} · ${it.amount} ${it.currency}" }, stamp.takeIf { it.isNotBlank() }).joinToString(" · ")
        if (meta.isNotBlank()) Text(meta, style = MaterialTheme.typography.bodyMedium, color = PompColors.InkSecondary)
        if (row.action in setOf("subscription", "hsk30_subscription") && payment != null && externalCheckout) {
            Text(stringResource(R.string.hsk_course_subscription_page_retry_payment), color = PompColors.CinnabarDark)
        }
        HorizontalDivider(modifier = Modifier.padding(top = PompSpacing.Medium), color = PompColors.Divider)
    }
}
