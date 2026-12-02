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
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskContentSkeleton
import com.pomp.hskai.core.design.components.HskSceneSurface
import java.time.Instant
import java.time.ZoneId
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
    HskSceneSurface(modifier = Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding()) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.hsk_common_action_back))
                }
                Text(stringResource(R.string.hsk_common_desktopA11y_notifications),
                    style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                IconButton(onClick = onRetry, enabled = !state.loading) {
                    Icon(Icons.Filled.Refresh, stringResource(R.string.hsk_common_common_refresh))
                }
            }
            LazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize().testTag("inbox-list"),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                item(key = "challenges") {
                    TextButton(onClick = onOpenChallenges, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(R.string.rating_challenges_bell))
                    }
                }
                items(rows, key = { it.id }) { row ->
                    InboxNoticeRow(row, onAction, externalCheckout)
                }
                // Retried content stays in place; only the trailing slot is pending.
                if (state.loading) item(key = "loading") {
                    HskContentSkeleton(rows = if (rows.isEmpty()) 4 else 1, compact = true, modifier = Modifier.fillMaxWidth())
                }
                state.error?.let { error ->
                    item(key = "error") {
                        Column {
                            Text(stringResource(error.messageRes), color = PompColors.InkSecondary)
                            TextButton(onClick = onRetry) { Text(stringResource(R.string.action_retry)) }
                        }
                    }
                }
                if (!state.loading && state.error == null && rows.isEmpty()) item(key = "empty") {
                    Text(stringResource(R.string.hsk_course_pwa_inbox_empty), color = PompColors.InkSecondary)
                }
            }
        }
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
    Column(Modifier.fillMaxWidth()
        .clickable(enabled = row.action in setOf("course", "rating", "profile", "subscription", "hsk30_subscription") &&
            (externalCheckout || row.action !in setOf("subscription", "hsk30_subscription"))) { onAction(row.action) }
        .padding(vertical = 12.dp).heightIn(min = 48.dp)) {
        Text(title, style = MaterialTheme.typography.titleMedium, color = PompColors.Ink)
        if (body.isNotBlank() && body != title) Text(body, color = PompColors.InkSecondary)
        val stamp = remember(row.createdAt) {
            runCatching { DateTimeFormatter.ofLocalizedDateTime(FormatStyle.SHORT)
                .format(Instant.parse(row.createdAt).atZone(ZoneId.systemDefault())) }.getOrDefault("")
        }
        val meta = listOfNotNull(payment?.let { "№${it.paymentId} · ${it.amount} ${it.currency}" }, stamp.takeIf { it.isNotBlank() }).joinToString(" · ")
        if (meta.isNotBlank()) Text(meta, style = MaterialTheme.typography.bodySmall, color = PompColors.InkSecondary)
        if (row.action in setOf("subscription", "hsk30_subscription") && payment != null && externalCheckout) {
            Text(stringResource(R.string.hsk_course_subscription_page_retry_payment), color = PompColors.CinnabarDark)
        }
        HorizontalDivider(modifier = Modifier.padding(top = 12.dp), color = PompColors.Divider)
    }
}
