package com.pomp.hskai.feature.moments

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.LocalFireDepartment
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskGlassButton
import com.pomp.hskai.core.design.components.HskGlassSurface
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.data.api.StreakRepairDto
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

/**
 * ALR-05: the Pro learner's monthly repair, offered by the server on the
 * course home within 48 hours of a break. Nothing changes until the learner
 * presses Repair; the server alone decides whether the repair is allowed, and
 * the streak shown is the one it would restore.
 */
@Composable
internal fun StreakRepairDialog(
    offer: StreakRepairDto,
    onRepair: suspend () -> Boolean,
    onDone: (repaired: Boolean) -> Unit,
) {
    val scope = rememberCoroutineScope()
    var saving by remember(offer) { mutableStateOf(false) }
    var failed by remember(offer) { mutableStateOf(false) }
    var repaired by remember(offer) { mutableStateOf(false) }

    fun repair() {
        if (saving || repaired) return
        saving = true
        failed = false
        scope.launch {
            val ok = try {
                onRepair()
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                false
            }
            saving = false
            if (ok) repaired = true else failed = true
        }
    }

    androidx.compose.ui.window.Dialog(
        onDismissRequest = { if (!saving) onDone(repaired) },
        properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(
            color = PompColors.Overlay.copy(alpha = 0.56f),
            modifier = Modifier.fillMaxSize().testTag("streak-repair"),
        ) {
            Box(contentAlignment = Alignment.Center) {
                HskGlassSurface(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 28.dp),
                    shape = RoundedCornerShape(22.dp),
                    shadowElevation = 16.dp,
                ) {
                    Column(
                        modifier = Modifier.padding(horizontal = 22.dp, vertical = 24.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Filled.LocalFireDepartment,
                            contentDescription = null,
                            tint = if (repaired) PompColors.Flame else PompColors.InkDisabled,
                            modifier = Modifier.size(56.dp),
                        )
                        Text(
                            text = offer.streak.toString(),
                            style = MaterialTheme.typography.headlineMedium,
                            color = if (repaired) PompColors.Flame else PompColors.InkSecondary,
                            fontWeight = FontWeight.Black,
                        )
                        Text(
                            text = if (repaired) {
                                stringResource(R.string.moments_repaired)
                            } else {
                                stringResource(R.string.moments_repair_line, offer.streak)
                            },
                            style = MaterialTheme.typography.bodyLarge,
                            color = PompColors.Ink,
                            textAlign = TextAlign.Center,
                        )
                        if (failed) {
                            Text(
                                text = stringResource(R.string.moments_error),
                                style = MaterialTheme.typography.bodyMedium,
                                color = PompColors.Cinnabar,
                                textAlign = TextAlign.Center,
                                modifier = Modifier.testTag("streak-repair-error"),
                            )
                        }
                        Spacer(Modifier.height(4.dp))
                        if (repaired) {
                            HskPrimaryButton(
                                text = stringResource(R.string.moments_back),
                                onClick = { onDone(true) },
                                modifier = Modifier.fillMaxWidth(),
                            )
                        } else {
                            HskPrimaryButton(
                                text = stringResource(R.string.moments_repair),
                                onClick = { repair() },
                                enabled = !saving,
                                loading = saving,
                                modifier = Modifier.fillMaxWidth().testTag("streak-repair-confirm"),
                            )
                            HskGlassButton(
                                text = stringResource(R.string.moments_later),
                                onClick = { onDone(false) },
                                enabled = !saving,
                                modifier = Modifier.fillMaxWidth(),
                            )
                        }
                    }
                }
            }
        }
    }
}
