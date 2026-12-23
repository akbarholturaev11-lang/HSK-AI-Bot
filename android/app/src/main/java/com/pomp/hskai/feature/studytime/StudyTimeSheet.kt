package com.pomp.hskai.feature.studytime

import android.app.TimePickerDialog
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.data.api.StudyTimeChangeDto
import com.pomp.hskai.data.api.StudyTimeDto
import kotlinx.coroutines.launch

private val READY_LABELS = listOf(
    R.string.hsk_course_study_time_morning,
    R.string.hsk_course_study_time_noon,
    R.string.hsk_course_study_time_evening,
    R.string.hsk_course_study_time_night,
)

/** The streak screen's dark cards (`.mo-opt`) or the profile's own surfaces. */
private class SheetLook(
    val sheet: Color,
    val ink: Color,
    val muted: Color,
    val edge: Color,
    val card: Color,
    val pickEdge: Color,
    val pickCard: Color,
    val pickInk: Color,
    val error: Color,
)

private val DarkLook = SheetLook(
    sheet = Color(0xFF131F24), ink = Color(0xFFF1F7FB), muted = Color(0xFFAFB8C1), edge = Color(0xFF37464F),
    card = Color(0xFF131F24), pickEdge = Color(0xFF3F8EC0), pickCard = Color(0xFF1B2B33),
    pickInk = Color(0xFF49C0F8), error = Color(0xFFFF7A7A),
)

/**
 * ALR-31: «Qachon o'qigan qulay?» — four ready times, the learner's own one,
 * and «Panda o'zi topsin». The sheet closes only after the server confirms the
 * choice; a failed save leaves it open and says so.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun StudyTimeSheet(
    place: String,
    selected: String?,
    onSaved: (StudyTimeDto) -> Unit,
    onDismiss: () -> Unit,
    dark: Boolean = false,
) {
    val gate = LocalStudyTimeGate.current
    val context = LocalContext.current
    val cues = rememberHskCues()
    val scope = rememberCoroutineScope()
    val look = if (dark) DarkLook else SheetLook(
        sheet = PompColors.PaperRaised, ink = PompColors.Ink, muted = PompColors.InkSecondary,
        edge = PompColors.Divider, card = PompColors.CardSurface, pickEdge = PompColors.Cinnabar,
        pickCard = PompColors.CinnabarSoft, pickInk = PompColors.CinnabarDark, error = PompColors.CinnabarInk,
    )
    var picked by remember { mutableStateOf(selected) }
    var saving by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }

    fun pick(clock: String) {
        cues.tick()
        picked = clock
        failed = false
    }

    fun send(change: StudyTimeChangeDto) {
        if (saving) return
        saving = true
        failed = false
        scope.launch {
            val state = gate?.send(change)
            saving = false
            if (state != null && StudyTimes.saved(change, state)) {
                cues.play(HskMoment.SET)
                onSaved(state)
            } else {
                failed = true
            }
        }
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = look.sheet,
        dragHandle = { if (!dark) BottomSheetDefaults.DragHandle() },
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .verticalScroll(rememberScrollState())
                .padding(start = 20.dp, end = 20.dp, top = if (dark) 22.dp else 0.dp, bottom = 10.dp)
                .testTag("study-time-sheet"),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                text = stringResource(R.string.hsk_course_study_time_title),
                color = look.ink,
                fontSize = 22.sp,
                lineHeight = 28.sp,
                fontWeight = FontWeight.ExtraBold,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(bottom = 16.dp).semantics { heading() },
            )
            Column(
                modifier = Modifier.fillMaxWidth().widthIn(max = 360.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                StudyTimes.READY.forEachIndexed { index, clock ->
                    TimeRow(stringResource(READY_LABELS[index]), clock, picked == clock, !saving, look) { pick(clock) }
                }
                val own = picked?.takeIf { it !in StudyTimes.READY }
                TimeRow(stringResource(R.string.hsk_course_study_time_own), own ?: "--:--", own != null, !saving, look) {
                    val start = picked ?: StudyTimes.READY[2]
                    // The app's own theme is always light, so the clock's is named here.
                    TimePickerDialog(
                        context,
                        if (dark || PompColors.IsDark) android.R.style.Theme_DeviceDefault_Dialog_Alert
                        else android.R.style.Theme_DeviceDefault_Light_Dialog_Alert,
                        { _, hour, minute -> pick(StudyTimes.clock(hour, minute)) },
                        start.take(2).toInt(),
                        start.takeLast(2).toInt(),
                        true,
                    ).show()
                }
            }
            Text(
                text = if (failed) stringResource(R.string.moments_error) else "",
                color = look.error,
                fontSize = 14.sp,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .padding(vertical = 6.dp)
                    .heightIn(min = 20.dp)
                    .semantics { liveRegion = LiveRegionMode.Polite },
            )
            HskPrimaryButton(
                text = stringResource(R.string.hsk_course_study_time_save).let { if (dark) it.uppercase() else it },
                onClick = { picked?.let { send(StudyTimes.fix(it, place)) } },
                enabled = picked != null && !saving,
                loading = saving,
                modifier = Modifier.fillMaxWidth().testTag("study-time-save"),
            )
            TextButton(
                onClick = { send(StudyTimes.auto(place)) },
                enabled = !saving,
                modifier = Modifier.padding(top = 4.dp).testTag("study-time-auto"),
            ) {
                Text(
                    text = stringResource(R.string.hsk_course_study_time_auto),
                    color = look.muted,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
        }
    }
}

@Composable
private fun TimeRow(
    label: String,
    time: String,
    selected: Boolean,
    enabled: Boolean,
    look: SheetLook,
    onClick: () -> Unit,
) {
    val edge = if (selected) look.pickEdge else look.edge
    val shape = RoundedCornerShape(16.dp)
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(edge, shape)
            .padding(bottom = 2.dp)
            .selectable(selected = selected, enabled = enabled, role = Role.RadioButton, onClick = onClick),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 50.dp)
                .background(if (selected) look.pickCard else look.card, shape)
                .border(2.dp, edge, shape)
                .padding(horizontal = 18.dp, vertical = 11.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = label,
                color = if (selected) look.pickInk else look.ink,
                fontSize = 17.sp,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.weight(1f),
            )
            Text(text = time, color = if (selected) look.pickInk else look.muted, fontSize = 16.sp, maxLines = 1)
        }
    }
}
