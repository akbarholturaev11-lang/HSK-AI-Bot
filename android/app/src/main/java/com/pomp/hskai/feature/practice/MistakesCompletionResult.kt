package com.pomp.hskai.feature.practice

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.LocalCardShell
import com.pomp.hskai.core.navigation.LocalMainBottomInset
import com.pomp.hskai.data.api.MistakeReviewCompleteResponse

/** The ending of a mistakes review: in the shared card shell the same page as a drill or a test. */
@Composable
internal fun MistakesReviewResult(
    result: MistakeReviewCompleteResponse,
    onDone: () -> Unit,
) {
    val outcome = result.toCompletionOutcome()

    // Same order as the lesson and the practice shell: the result, then the
    // flame when this round actually moved the streak.
    var streakStep by rememberSaveable(result.score, result.total, result.remaining) {
        mutableStateOf(false)
    }
    if (streakStep) {
        PracticeStreakStep(outcome = outcome, onDone = onDone)
        return
    }
    val advance: () -> Unit = {
        if (outcome.hasStreakEvent) streakStep = true else onDone()
    }
    // One more screen follows when the streak moved, so the button says so
    // rather than promising to close.
    val primary = stringResource(if (outcome.hasStreakEvent) R.string.hsk_common_action_continue else R.string.mistakes_done)
    val left = if (result.remaining > 0) {
        "${stringResource(R.string.mistakes_result_remaining)}: ${result.remaining}"
    } else {
        stringResource(R.string.mistakes_result_all)
    }

    if (LocalCardShell.current) {
        PracticeResultPage(
            outcome = outcome,
            primary = primary,
            onPrimary = advance,
            title = if (result.cleared > 0) stringResource(R.string.result_fixed) else null,
            text = if (result.cleared > 0) stringResource(R.string.mistakes_result_cleared, result.cleared) + " · " + left else left,
            bottomInset = LocalMainBottomInset.current,
        )
        return
    }

    PracticeCompletionClip(outcome = outcome) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .background(PompColors.Paper),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
                    .padding(horizontal = 24.dp, vertical = 32.dp),
            ) {
                PracticeCompletionHero(outcome = outcome)
                Text(
                    text = stringResource(R.string.mistakes_result_score_label),
                    fontSize = 13.sp,
                    color = PompColors.InkSecondary,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 4.dp),
                )
                if (result.cleared > 0) {
                    // Passed all three exercises this round: these are closed.
                    Surface(
                        color = PompColors.JadeSoft,
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.padding(top = 10.dp),
                    ) {
                        Text(
                            text = stringResource(R.string.mistakes_result_cleared, result.cleared),
                            fontSize = 14.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = PompColors.Jade,
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 5.dp),
                        )
                    }
                }
                Text(
                    text = left,
                    fontSize = 14.sp,
                    color = PompColors.InkSecondary,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 10.dp),
                )
            }

            Button(
                onClick = advance,
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = PompColors.Cinnabar,
                    contentColor = PompColors.Paper,
                ),
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(start = 16.dp, end = 16.dp, top = 10.dp, bottom = 16.dp)
                    .heightIn(min = 54.dp),
            ) {
                Icon(Icons.Filled.Check, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text(
                    text = primary,
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Medium,
                )
            }
        }
    }
}
