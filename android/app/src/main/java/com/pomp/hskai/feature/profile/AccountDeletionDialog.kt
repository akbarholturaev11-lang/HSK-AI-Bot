package com.pomp.hskai.feature.profile

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.WarningAmber
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalDestructiveButton
import com.pomp.hskai.core.design.components.HskModalPrimaryButton
import com.pomp.hskai.core.design.components.HskModalSecondaryButton
import com.pomp.hskai.core.design.components.HskModalTertiaryButton
import com.pomp.hskai.core.design.components.HskModalTone
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

@Composable
internal fun AccountDeletionDialog(
    state: AccountDeletionUiState,
    onConfirm: () -> Unit,
    onRetry: () -> Unit,
    onOpenWeb: () -> Unit,
    onDismiss: () -> Unit,
) {
    val receipt = state.receipt
    HskCenteredModal(
        onDismissRequest = { if (!state.isSubmitting) onDismiss() },
        title = stringResource(
            if (receipt == null) R.string.profile_delete_account
            else R.string.account_deletion_received,
        ),
        icon = if (receipt == null) Icons.Filled.WarningAmber else Icons.Filled.CheckCircle,
        tone = if (receipt == null) HskModalTone.DESTRUCTIVE else HskModalTone.SUCCESS,
        dismissOnBackPress = !state.isSubmitting,
        dismissOnClickOutside = !state.isSubmitting,
        body = {
            when {
                receipt != null -> {
                    Text(
                        text = stringResource(R.string.account_deletion_submitted),
                        style = MaterialTheme.typography.bodyMedium,
                        color = PompColors.Ink,
                    )
                    Surface(
                        shape = RoundedCornerShape(14.dp),
                        color = PompColors.Paper,
                        border = BorderStroke(1.dp, PompColors.Divider),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(
                            modifier = Modifier.padding(14.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Text(
                                text = stringResource(R.string.account_deletion_request_id, receipt.requestId),
                                style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.SemiBold),
                                color = PompColors.Ink,
                                modifier = Modifier.testTag("accountDeletionReceipt"),
                            )
                            Text(
                                text = stringResource(R.string.account_deletion_due, deletionDate(receipt.dueAt)),
                                style = MaterialTheme.typography.bodySmall,
                                color = PompColors.InkSecondary,
                            )
                        }
                    }
                    Text(
                        text = stringResource(R.string.account_deletion_retention),
                        style = MaterialTheme.typography.bodySmall,
                        color = PompColors.InkSecondary,
                    )
                }
                state.isPreparing -> {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(20.dp),
                            strokeWidth = 2.dp,
                            color = PompColors.Cinnabar,
                        )
                        Text(
                            text = stringResource(R.string.account_deletion_verifying),
                            style = MaterialTheme.typography.bodyMedium,
                            color = PompColors.InkSecondary,
                        )
                    }
                }
                else -> {
                    state.accountLabel?.let { label ->
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = PompColors.Paper,
                            border = BorderStroke(1.dp, PompColors.Divider),
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Text(
                                text = stringResource(R.string.account_deletion_account, label),
                                style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.SemiBold),
                                color = PompColors.Ink,
                                modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
                            )
                        }
                    }
                    Text(
                        text = stringResource(R.string.account_deletion_scope),
                        style = MaterialTheme.typography.bodyMedium,
                        color = PompColors.Ink,
                    )
                    Text(
                        text = stringResource(R.string.account_deletion_retention),
                        style = MaterialTheme.typography.bodySmall,
                        color = PompColors.InkSecondary,
                    )
                }
            }
            state.error?.let { err ->
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = PompColors.CinnabarSoft,
                    border = BorderStroke(1.dp, PompColors.Cinnabar.copy(alpha = 0.35f)),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(
                        text = stringResource(err.messageRes),
                        style = MaterialTheme.typography.bodySmall,
                        color = PompColors.CinnabarInk,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                    )
                }
            }
            if (state.isSubmitting) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(18.dp),
                        strokeWidth = 2.dp,
                        color = PompColors.CinnabarInk,
                    )
                    Text(
                        text = stringResource(R.string.account_deletion_submitting),
                        style = MaterialTheme.typography.bodySmall,
                        color = PompColors.InkSecondary,
                    )
                }
            }
            HskModalTertiaryButton(
                text = stringResource(R.string.account_deletion_open_web),
                onClick = onOpenWeb,
                enabled = !state.isSubmitting,
            )
        },
        footer = {
            when {
                receipt != null -> {
                    HskModalPrimaryButton(
                        text = stringResource(R.string.hsk_common_action_close),
                        onClick = onDismiss,
                    )
                }
                state.accountLabel == null && state.error != null -> {
                    HskModalPrimaryButton(
                        text = stringResource(R.string.hsk_course_lesson_flow_retry),
                        onClick = onRetry,
                    )
                    HskModalSecondaryButton(
                        text = stringResource(R.string.action_cancel),
                        onClick = onDismiss,
                        enabled = !state.isSubmitting,
                    )
                }
                else -> {
                    HskModalDestructiveButton(
                        text = stringResource(R.string.account_deletion_confirm),
                        onClick = onConfirm,
                        enabled = state.canConfirm,
                        modifier = Modifier.testTag("accountDeletionConfirm"),
                    )
                    HskModalSecondaryButton(
                        text = stringResource(R.string.action_cancel),
                        onClick = onDismiss,
                        enabled = !state.isSubmitting,
                    )
                }
            }
        },
    )
}

private fun deletionDate(raw: String): String = runCatching {
    OffsetDateTime.parse(raw).toLocalDate().format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM))
}.getOrDefault(raw.take(10))
