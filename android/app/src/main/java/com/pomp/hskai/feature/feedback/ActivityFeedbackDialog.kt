package com.pomp.hskai.feature.feedback

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ChatBubbleOutline
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalOptionCard
import com.pomp.hskai.core.design.components.HskModalPrimaryButton
import com.pomp.hskai.core.design.components.HskModalRewardPill
import com.pomp.hskai.core.design.components.HskModalStepDots
import com.pomp.hskai.core.design.components.HskModalTone
import kotlinx.coroutines.delay

private val LEADING_SYMBOL_RE = Regex("^[^\\p{L}\\p{N}]+")

@Composable
fun ActivityFeedbackDialog(
    state: ActivityFeedbackState,
    onAnswer: (String) -> Unit,
    onNext: () -> Unit,
    onBack: () -> Unit,
    onClose: () -> Unit,
) {
    val prompt = state.prompt ?: return
    LaunchedEffect(state.completed) {
        if (state.completed) {
            delay(1200)
            onClose()
        }
    }
    val question = state.question
    val heading = when (question?.heading) {
        "paid" -> R.string.hsk_course_pwa_feedback_paid_q
        "liked" -> R.string.hsk_course_pwa_feedback_liked_q
        "disliked" -> R.string.hsk_course_pwa_feedback_disliked_q
        else -> R.string.hsk_course_pwa_feedback_detail_q
    }
    val questionText = stringResource(heading)
    val commentHeading = stringResource(R.string.hsk_common_bot_releaseFeedback_commentButton)
        .replace(LEADING_SYMBOL_RE, "")
        .trim()
    val titleText = when {
        state.completed -> stringResource(R.string.hsk_common_bot_releaseFeedback_thanks)
        question?.options?.isEmpty() == true && commentHeading.isNotEmpty() -> commentHeading
        else -> questionText
    }
    val dismissLabel = prompt.dismiss_label?.takeIf { it.isNotBlank() }
        ?: stringResource(R.string.hsk_course_later)
    val rewardText = if (!state.completed && !prompt.paid) {
        prompt.reward_hint?.takeIf { it.isNotBlank() }
    } else {
        null
    }
    val showStepDots = !state.completed && state.questions.size > 1
    val showPrimaryFooter = !state.completed && (question?.options?.isEmpty() == true || state.error)

    HskCenteredModal(
        onDismissRequest = { if (!state.busy) onClose() },
        title = titleText,
        icon = if (state.completed) Icons.Filled.CheckCircle else Icons.Filled.ChatBubbleOutline,
        tone = if (state.completed) HskModalTone.SUCCESS else HskModalTone.FEEDBACK,
        centeredHeader = state.completed,
        dismissOnBackPress = !state.busy,
        dismissOnClickOutside = !state.busy,
        onBackClick = if (!state.completed && state.step > 0) onBack else null,
        backContentDescription = stringResource(R.string.hsk_common_action_back),
        backEnabled = !state.busy,
        onCloseClick = if (!state.completed) onClose else null,
        closeContentDescription = dismissLabel,
        closeEnabled = !state.busy,
        headerExtra = if (showStepDots || rewardText != null) {
            {
                if (showStepDots) {
                    HskModalStepDots(
                        currentStep = state.step,
                        totalSteps = state.questions.size,
                    )
                }
                if (showStepDots && rewardText != null) {
                    Spacer(Modifier.height(PompSpacing.Small))
                }
                if (rewardText != null) {
                    HskModalRewardPill(text = rewardText)
                }
            }
        } else {
            null
        },
        body = if (!state.completed && question != null) {
            {
                if (question.options.isEmpty()) {
                    OutlinedTextField(
                        value = state.draft[question.key].orEmpty(),
                        onValueChange = onAnswer,
                        enabled = !state.busy,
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
                        modifier = Modifier
                            .fillMaxWidth()
                            .semantics { contentDescription = questionText },
                    )
                } else {
                    question.options.forEach { option ->
                        HskModalOptionCard(
                            label = option.label,
                            selected = state.draft[question.key] == option.code,
                            enabled = !state.busy,
                            onClick = { onAnswer(option.code) },
                        )
                    }
                }
                if (state.busy) {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth(),
                        color = PompColors.Cinnabar,
                        trackColor = PompColors.Divider,
                    )
                }
                if (state.error) {
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = PompColors.CinnabarSoft,
                        border = BorderStroke(1.dp, PompColors.Cinnabar.copy(alpha = 0.35f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(
                            text = stringResource(R.string.bug_report_failed),
                            style = MaterialTheme.typography.bodyMedium,
                            color = PompColors.CinnabarInk,
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                        )
                    }
                }
            }
        } else {
            null
        },
        footer = if (showPrimaryFooter) {
            {
                HskModalPrimaryButton(
                    text = stringResource(
                        if (state.step == state.questions.lastIndex) R.string.bug_report_send
                        else R.string.hsk_common_action_continue,
                    ),
                    onClick = onNext,
                    enabled = !state.busy && !state.draft[question?.key].isNullOrBlank(),
                    loading = state.busy,
                )
            }
        } else {
            null
        },
    )
}
