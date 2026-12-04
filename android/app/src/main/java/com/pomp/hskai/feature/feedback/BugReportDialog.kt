package com.pomp.hskai.feature.feedback

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.Base64
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Flag
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalPrimaryButton
import com.pomp.hskai.core.design.components.HskModalSecondaryButton
import com.pomp.hskai.core.design.components.HskModalTone
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.repository.FeatureRepository
import java.io.ByteArrayOutputStream
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Screenshot is local until the user explicitly taps Send; never auto-submit. */
internal fun jpegReportScreenshot(bitmap: Bitmap): String? {
    if (bitmap.width <= 0 || bitmap.height <= 0) return null
    val longest = maxOf(bitmap.width, bitmap.height)
    val scaled = if (longest > 900) {
        val ratio = 900f / longest
        Bitmap.createScaledBitmap(
            bitmap,
            (bitmap.width * ratio).toInt().coerceAtLeast(1),
            (bitmap.height * ratio).toInt().coerceAtLeast(1),
            true,
        )
    } else bitmap
    return try {
        val bytes = ByteArrayOutputStream().use { stream ->
            scaled.compress(Bitmap.CompressFormat.JPEG, 60, stream)
            stream.toByteArray()
        }
        if (bytes.isEmpty() || bytes.size > 550 * 1024) null
        else "data:image/jpeg;base64," + Base64.encodeToString(bytes, Base64.NO_WRAP)
    } finally {
        if (scaled !== bitmap) scaled.recycle()
    }
}

/** User-selected screenshot fallback when a device denies direct window capture. */
private fun readScreenshot(context: android.content.Context, uri: Uri): Bitmap? =
    runCatching {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        context.contentResolver.openInputStream(uri)?.use {
            BitmapFactory.decodeStream(it, null, bounds)
        }
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return@runCatching null
        val sample = BitmapFactory.Options().apply {
            var factor = 1
            while (maxOf(bounds.outWidth, bounds.outHeight) / factor > 1500) factor *= 2
            inSampleSize = factor
        }
        context.contentResolver.openInputStream(uri)?.use {
            BitmapFactory.decodeStream(it, null, sample)
        }
    }.getOrNull()

@Composable
fun BugReportDialog(
    repository: FeatureRepository,
    screenshot: Bitmap?,
    screen: String,
    onDismiss: () -> Unit,
    initialDescription: String = "",
) {
    var description by remember(initialDescription) { mutableStateOf(initialDescription.take(2000)) }
    // Preserve the existing bug-report default (screenshot ON, with a picker
    // fallback if capture failed). Only explicit AI-content reports are text-first.
    val aiContentReport = screen == "ai_assistant" || screen == "ai_voice"
    var attachScreenshot by remember(screen) { mutableStateOf(!aiContentReport) }
    var preview by remember(screenshot) { mutableStateOf(screenshot) }
    var busy by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var missingScreenshot by remember { mutableStateOf(false) }
    var sent by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val focusManager = LocalFocusManager.current
    val keyboardController = LocalSoftwareKeyboardController.current
    LaunchedEffect(sent) {
        if (sent) {
            focusManager.clearFocus(force = true)
            keyboardController?.hide()
            delay(1200)
            onDismiss()
        }
    }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) {
            preview = readScreenshot(context, uri)
            missingScreenshot = preview == null
        }
    }

    if (sent) {
        HskCenteredModal(
            onDismissRequest = onDismiss,
            title = stringResource(R.string.bug_report_thanks_title),
            icon = Icons.Filled.CheckCircle,
            tone = HskModalTone.SUCCESS,
            centeredHeader = true,
        )
        return
    }

    HskCenteredModal(
        onDismissRequest = { if (!busy) onDismiss() },
        title = stringResource(
            if (aiContentReport) R.string.assistant_report_answer
            else R.string.bug_report_title,
        ),
        icon = Icons.Default.Flag,
        tone = if (aiContentReport) HskModalTone.WARNING else HskModalTone.FEEDBACK,
        adjustResize = true,
        maxWidth = 408.dp,
        dismissOnBackPress = !busy,
        dismissOnClickOutside = !busy,
        onCloseClick = onDismiss,
        closeContentDescription = stringResource(R.string.hsk_common_action_close),
        closeEnabled = !busy,
        body = {
            Text(
                text = stringResource(R.string.bug_report_question),
                style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = PompColors.Ink,
            )
            OutlinedTextField(
                value = description,
                onValueChange = {
                    description = it.take(2000)
                    failed = false
                },
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text(stringResource(R.string.bug_report_hint)) },
                minLines = 3,
                maxLines = 6,
                shape = RoundedCornerShape(14.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = PompColors.Cinnabar,
                    unfocusedBorderColor = PompColors.Divider,
                    focusedContainerColor = PompColors.Paper,
                    unfocusedContainerColor = PompColors.Paper,
                    focusedTextColor = PompColors.Ink,
                    unfocusedTextColor = PompColors.Ink,
                ),
                supportingText = {
                    Text(
                        text = "${description.length} / 2000",
                        color = PompColors.InkSecondary,
                    )
                },
                enabled = !busy,
            )
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = PompColors.Paper,
                border = BorderStroke(1.dp, PompColors.Divider),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        Text(
                            text = stringResource(R.string.bug_report_screenshot),
                            style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.SemiBold),
                            color = PompColors.Ink,
                            modifier = Modifier.weight(1f),
                        )
                        Switch(
                            checked = attachScreenshot,
                            onCheckedChange = {
                                attachScreenshot = it
                                missingScreenshot = false
                            },
                            enabled = !busy,
                            colors = SwitchDefaults.colors(
                                checkedThumbColor = PompColors.PaperRaised,
                                checkedTrackColor = PompColors.Cinnabar,
                            ),
                        )
                    }
                    if (attachScreenshot) {
                        if (preview != null) {
                            Image(
                                bitmap = preview!!.asImageBitmap(),
                                contentDescription = stringResource(R.string.bug_report_screenshot),
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .height(124.dp)
                                    .clip(RoundedCornerShape(10.dp)),
                                contentScale = ContentScale.Fit,
                            )
                        } else {
                            Text(
                                text = stringResource(R.string.bug_report_no_screenshot),
                                style = MaterialTheme.typography.bodySmall,
                                color = PompColors.InkSecondary,
                            )
                            HskModalSecondaryButton(
                                text = stringResource(R.string.bug_report_pick_screenshot),
                                onClick = { picker.launch("image/*") },
                                enabled = !busy,
                            )
                        }
                        Text(
                            text = stringResource(R.string.bug_report_privacy),
                            style = MaterialTheme.typography.bodySmall,
                            color = PompColors.InkSecondary,
                        )
                    }
                }
            }
            if (missingScreenshot) {
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = PompColors.CinnabarSoft,
                    border = BorderStroke(1.dp, PompColors.Cinnabar.copy(alpha = 0.35f)),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(
                        text = stringResource(R.string.bug_report_screenshot_required),
                        style = MaterialTheme.typography.bodySmall,
                        color = PompColors.CinnabarInk,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                    )
                }
            }
            if (failed) {
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = PompColors.CinnabarSoft,
                    border = BorderStroke(1.dp, PompColors.Cinnabar.copy(alpha = 0.35f)),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(
                        text = stringResource(R.string.bug_report_failed),
                        style = MaterialTheme.typography.bodySmall,
                        color = PompColors.CinnabarInk,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                    )
                }
            }
        },
        footer = {
            HskModalPrimaryButton(
                text = stringResource(R.string.bug_report_send),
                enabled = description.trim().length >= 5 && !busy,
                loading = busy,
                onClick = {
                    if (busy || sent) return@HskModalPrimaryButton
                    if (attachScreenshot && preview == null) {
                        missingScreenshot = true
                        return@HskModalPrimaryButton
                    }
                    busy = true
                    failed = false
                    scope.launch {
                        val encoded = if (attachScreenshot && preview != null) {
                            withContext(Dispatchers.Default) { jpegReportScreenshot(preview!!) }
                        } else ""
                        if (attachScreenshot && encoded == null) {
                            busy = false
                            failed = true
                            return@launch
                        }
                        val response = repository.sendBugReport(
                            description = description.trim(),
                            screenshotDataUrl = encoded.orEmpty(),
                            screen = screen,
                        )
                        sent = response is ApiResult.Success && response.value.ok
                        failed = !sent
                        busy = false
                    }
                },
            )
        },
    )
}
