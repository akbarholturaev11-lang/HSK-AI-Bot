package com.pomp.hskai.feature.course

import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.keyframes
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.min
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskCue
import com.pomp.hskai.core.design.components.HskDepthButton
import com.pomp.hskai.core.design.components.hskPlayCue
import kotlinx.coroutines.delay

internal const val QUEST_OPENING_TAG = "quest-opening"
internal const val QUEST_REWARD_TAG = "quest-reward"

private class OpeningLook(val top: Color, val bottom: Color, val ink: Color)

@Composable
private fun openingLook(stage: QuestStage): OpeningLook = when (stage) {
    QuestStage.BADGE -> if (PompColors.IsDark) {
        OpeningLook(Color(0xFF8A2F2F), Color(0xFF4A191C), Color(0xFFFFE3A0))
    } else {
        OpeningLook(Color(0xFFD5483D), Color(0xFFA52C25), Color(0xFFFFF3D6))
    }
    QuestStage.FREEZE -> if (PompColors.IsDark) {
        OpeningLook(Color(0xFF0B4C66), Color(0xFF00304A), Color(0xFF9BDCF7))
    } else {
        OpeningLook(Color(0xFFD6EEFA), Color(0xFF7CC4EC), Color(0xFF0F4263))
    }
    else -> if (PompColors.IsDark) {
        OpeningLook(Color(0xFF0B4C66), Color(0xFF00304A), Color(0xFFF4C95D))
    } else {
        OpeningLook(Color(0xFFFFD873), Color(0xFFF0B12B), Color(0xFF3D2A00))
    }
}

/** Over the tabs, left only through its button or Back once the server has answered. */
@Composable
internal fun QuestOpeningDialog(opening: QuestOpening, onContinue: () -> Unit) {
    Dialog(
        onDismissRequest = {},
        properties = DialogProperties(
            dismissOnBackPress = false,
            dismissOnClickOutside = false,
            usePlatformDefaultWidth = false,
            decorFitsSystemWindows = false,
        ),
    ) { QuestOpeningScreen(opening, onContinue) }
}

/** One press is enough: the closed chest shakes for a moment, opens by itself and shows what was in it. */
@Composable
internal fun QuestOpeningScreen(opening: QuestOpening, onContinue: () -> Unit) {
    val context = LocalContext.current
    var shaken by remember { mutableStateOf(!questMotionOn()) }
    LaunchedEffect(Unit) {
        delay(SHAKE_MILLIS)
        shaken = true
    }
    val rewards = opening.rewards?.takeIf { shaken }
    val stage = when {
        rewards == null -> QuestStage.CLOSED
        opening.showsBadge -> QuestStage.BADGE
        rewards.all { it is QuestReward.Freeze } -> QuestStage.FREEZE
        rewards.any { it is QuestReward.Freeze } -> QuestStage.BOTH
        else -> QuestStage.XP
    }
    val words = when {
        rewards == null -> emptyList()
        opening.showsBadge -> listOf(
            stringResource(R.string.hsk_course_quests_badge).replace("{month}", questMonthName(opening.badge.orEmpty())),
        )
        else -> rewards.map { reward ->
            when (reward) {
                is QuestReward.Xp -> "+${reward.value} XP"
                QuestReward.Freeze -> stringResource(R.string.moments_freeze_earned)
            }
        }
    }
    BackHandler { if (rewards != null) onContinue() }
    val pop = remember { Animatable(1f) }
    LaunchedEffect(stage) {
        if (stage == QuestStage.CLOSED) return@LaunchedEffect
        if (questMotionOn()) {
            pop.snapTo(.6f)
            pop.animateTo(1f, keyframes { durationMillis = 350; 1.08f at 245 })
        }
    }
    LaunchedEffect(stage) { if (stage != QuestStage.CLOSED) hskPlayCue(context, HskCue.LESSON_DONE) }

    val look = openingLook(stage)
    val opens = stringResource(R.string.hsk_course_quests_open)
    BoxWithConstraints(
        Modifier
            .fillMaxSize()
            .background(Brush.verticalGradient(listOf(look.top, look.bottom)))
            .semantics { if (stage == QuestStage.CLOSED) contentDescription = opens }
            .testTag(QUEST_OPENING_TAG),
        contentAlignment = Alignment.Center,
    ) {
        val side = min(min(maxHeight * .48f, 390.dp), maxWidth)
        Rays(Modifier.fillMaxSize())
        Column(
            Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().padding(horizontal = 16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Column(
                Modifier
                    .weight(.34f)
                    .fillMaxWidth()
                    .padding(top = 24.dp, bottom = 12.dp)
                    .graphicsLayer {
                        scaleX = pop.value
                        scaleY = pop.value
                    }
                    .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }
                    .testTag(QUEST_REWARD_TAG),
                verticalArrangement = Arrangement.spacedBy(4.dp, Alignment.Bottom),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                words.forEach { word ->
                    Text(word, color = look.ink, fontSize = 40.sp, lineHeight = 46.sp, fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center)
                }
            }
            QuestStageArt(stage, month = opening.badge.orEmpty(), side = side)
            Column(Modifier.weight(.18f).widthIn(max = 480.dp).fillMaxWidth(), verticalArrangement = Arrangement.Bottom) {
                if (rewards != null) {
                    HskDepthButton(
                        text = stringResource(R.string.hsk_common_action_continue),
                        color = if (stage == QuestStage.BADGE) Color(0xFFF4B92E) else PompColors.Cinnabar,
                        contentColor = if (stage == QuestStage.BADGE) Color(0xFF211D17) else PompColors.OnCinnabar,
                        onClick = onContinue,
                    )
                }
                Spacer(Modifier.height(18.dp))
            }
        }
    }
}

/** Light rays that start behind the chest and fade towards the edges. */
@Composable
private fun Rays(modifier: Modifier) {
    val strength = if (PompColors.IsDark) .07f else .2f
    Canvas(modifier) {
        val centre = Offset(size.width / 2f, size.height * .56f)
        val reach = size.maxDimension * .62f
        val light = Brush.radialGradient(
            0f to Color.White.copy(alpha = strength),
            .36f to Color.White.copy(alpha = strength),
            1f to Color.Transparent,
            center = centre,
            radius = reach,
        )
        for (ray in 0 until 12) {
            drawArc(
                brush = light, startAngle = ray * 30f - 86f, sweepAngle = 11f, useCenter = true,
                topLeft = Offset(centre.x - reach, centre.y - reach), size = Size(reach * 2f, reach * 2f),
            )
        }
    }
}

private const val SHAKE_MILLIS = 900L
