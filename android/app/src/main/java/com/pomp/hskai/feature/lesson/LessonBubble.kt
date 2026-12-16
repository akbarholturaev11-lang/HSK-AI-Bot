package com.pomp.hskai.feature.lesson

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.PandaGesture
import com.pomp.hskai.core.design.components.PandaLessonStage
import androidx.compose.ui.unit.Dp

/*
 * The lesson's own pieces of the stage layout: the ready answer after a wrong
 * one and the questions the learner can take to the AI chat. The bubble, the
 * coach and actions use the lesson's compact PWA-based composition. Practice
 * retains its independent stage components in `core/design/components/HskStage.kt`.
 */

/**
 * The ready answer after a wrong one, said by the AI tutor's avatar. It is the
 * card's own explanation, already in the lesson data: no model is asked, so
 * showing it costs nothing.
 */
@Composable
internal fun ReadyAnswer(text: String, modifier: Modifier = Modifier) {
    Row(
        modifier = modifier.fillMaxWidth(),
        verticalAlignment = Alignment.Top,
        horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
    ) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier.sizeIn(minWidth = 28.dp, minHeight = 28.dp)
                .clip(RoundedCornerShape(50)).background(PompColors.Cinnabar),
        ) {
            // The same mark the AI chat uses for its own messages.
            Text("AI", color = PompColors.OnCinnabar, style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.Bold, modifier = Modifier.padding(PompSpacing.XSmall))
        }
        Surface(
            color = PompColors.PaperRaised,
            shape = RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp, bottomEnd = 20.dp, bottomStart = 6.dp),
            border = androidx.compose.foundation.BorderStroke(1.dp, PompColors.Divider),
        ) {
            Text(
                text = text,
                fontSize = 16.sp,
                lineHeight = 24.sp,
                color = PompColors.Ink,
                modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium),
            )
        }
    }
}

/** One question the learner can hand to the AI chat with this card as context. */
@Composable
internal fun AskChip(text: String, onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(999.dp),
        color = PompColors.PaperRaised,
        border = androidx.compose.foundation.BorderStroke(1.dp, PompColors.Divider),
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelLarge,
            color = PompColors.Ink,
            modifier = Modifier.heightIn(min = 48.dp).padding(horizontal = PompSpacing.Medium, vertical = PompSpacing.Medium),
        )
    }
}

/** The official character and one instruction, using the PWA's compact dock. */
@Composable
internal fun LessonCoach(
    character: LessonCharacter,
    mood: LessonCharacterMood,
    reaction: LessonCharacterReaction?,
    reactionKey: Any?,
    showCharacter: Boolean = true,
    showBubble: Boolean = true,
    characterSize: Dp = 72.dp,
    pandaGesture: PandaGesture? = null,
    bubble: @Composable ColumnScope.() -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
    ) {
        val stage = Modifier.size(characterSize, characterSize * 1.1f)
        when {
            !showCharacter -> Spacer(stage)
            pandaGesture != null -> PandaLessonStage(pandaGesture, mood, reactionKey, stage)
            else -> LessonCharacterStage(character, mood, reaction, reactionKey, stage)
        }
        if (showBubble) {
            Surface(
                modifier = Modifier.weight(1f),
                color = PompColors.PaperRaised,
                border = androidx.compose.foundation.BorderStroke(1.dp, PompColors.Divider),
                shape = RoundedCornerShape(topStart = 4.dp, topEnd = 16.dp, bottomEnd = 16.dp, bottomStart = 16.dp),
            ) {
                Column(Modifier.padding(PompSpacing.Medium), content = bubble)
            }
        }
    }
}
