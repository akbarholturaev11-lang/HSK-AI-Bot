package com.pomp.hskai.feature.course

import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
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
import androidx.compose.runtime.derivedStateOf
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
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.text
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.min
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskDepthButton
import com.pomp.hskai.core.design.components.FullScreenDialogInsets
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.hskPlayLoop
import com.pomp.hskai.core.design.components.rememberHskCues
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
internal fun QuestOpeningDialog(opening: QuestOpening, onContinue: () -> Unit, myAvatarKey: String = "") {
    Dialog(
        onDismissRequest = {},
        properties = DialogProperties(
            dismissOnBackPress = false,
            dismissOnClickOutside = false,
            usePlatformDefaultWidth = false,
            decorFitsSystemWindows = false,
        ),
    ) {
        FullScreenDialogInsets()
        QuestOpeningScreen(opening, onContinue, myAvatarKey)
    }
}

/** One press is enough: the closed chest knocks for a moment, opens by itself and pours out what was in it. */
@Composable
internal fun QuestOpeningScreen(opening: QuestOpening, onContinue: () -> Unit, myAvatarKey: String = "") {
    val context = LocalContext.current
    val cues = rememberHskCues()
    val motion = remember { questMotionOn() }
    var knocked by remember { mutableStateOf(!motion) }
    var hard by remember { mutableStateOf(false) }
    var hold by remember { mutableStateOf(false) }
    var open by remember { mutableStateOf(false) }
    val answered = opening.rewards != null
    LaunchedEffect(Unit) {
        delay(QuestMotion.KNOCK_MILLIS / 2)
        hard = true
        delay(QuestMotion.KNOCK_MILLIS / 2)
        knocked = true
    }
    LaunchedEffect(knocked && answered) {
        if (!knocked || !answered) return@LaunchedEffect
        if (motion) {
            // A breath of silence before the lid flies up.
            hold = true
            delay(QuestMotion.HOLD_MILLIS)
        }
        open = true
    }
    LaunchedEffect(hold || open) {
        if (motion && !hold && !open) hskPlayLoop(context, HskMoment.RATTLE, QuestMotion.KNOCK_LOOP_MILLIS)
    }
    val rewards = opening.rewards?.takeIf { open }
    val stage = when {
        rewards == null -> QuestStage.CLOSED
        opening.showsBadge -> QuestStage.BADGE
        rewards.all { it is QuestReward.Freeze } -> QuestStage.FREEZE
        rewards.any { it is QuestReward.Freeze } -> QuestStage.BOTH
        else -> QuestStage.XP
    }
    val xp = rewards?.sumOf { (it as? QuestReward.Xp)?.value ?: 0 } ?: 0
    // A new clock for every stage, so its first frame is already the beginning.
    val clock = remember(stage) { Animatable(if (motion) 0f else QuestMotion.LENGTH_MILLIS.toFloat()) }
    LaunchedEffect(stage) {
        if (stage != QuestStage.CLOSED && motion) {
            clock.animateTo(QuestMotion.LENGTH_MILLIS.toFloat(), tween(QuestMotion.LENGTH_MILLIS, easing = LinearEasing))
        }
    }
    val counted by remember(stage, xp) { derivedStateOf { if (motion) QuestMotion.counted(xp, clock.value) else xp } }
    // What a line shows and what it says: the number climbs, a screen reader hears the whole prize once.
    val words = when {
        rewards == null -> emptyList()
        opening.showsBadge -> listOf(
            stringResource(R.string.hsk_course_quests_badge).replace("{month}", questMonthName(opening.badge.orEmpty())),
        ).map { it to it }
        else -> rewards.map { reward ->
            when (reward) {
                is QuestReward.Xp -> "+$counted XP" to "+${reward.value} XP"
                QuestReward.Freeze -> stringResource(R.string.moments_freeze_earned).let { it to it }
            }
        }
    }
    BackHandler { if (rewards != null) onContinue() }
    LaunchedEffect(stage) {
        if (stage == QuestStage.CLOSED) return@LaunchedEffect
        if (stage == QuestStage.BADGE) {
            if (motion) delay(QuestMotion.STAMP_MILLIS.toLong())
            cues.play(HskMoment.BADGE)
            return@LaunchedEffect
        }
        cues.play(HskMoment.OPEN)
        if (motion) delay(QuestMotion.COIN_MILLIS.toLong())
        if (xp > 0) cues.play(QuestMotion.coinSound(xp))
        if (stage == QuestStage.BOTH) delay(QuestMotion.ICE_AFTER_COINS_MILLIS.toLong())
        if (stage != QuestStage.XP) cues.play(HskMoment.ICE)
    }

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
                    .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }
                    .testTag(QUEST_REWARD_TAG),
                verticalArrangement = Arrangement.spacedBy(4.dp, Alignment.Bottom),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                words.forEach { (shown, said) ->
                    Text(
                        shown, color = look.ink, fontSize = 40.sp, lineHeight = 46.sp, fontWeight = FontWeight.ExtraBold,
                        textAlign = TextAlign.Center,
                        modifier = Modifier
                            .graphicsLayer {
                                scaleX = QuestMotion.word(clock.value)
                                scaleY = scaleX
                                alpha = QuestMotion.wordShown(clock.value)
                            }
                            .clearAndSetSemantics { text = AnnotatedString(said) },
                    )
                }
            }
            Box(contentAlignment = Alignment.Center) {
                QuestStageArt(stage, month = opening.badge.orEmpty(), side = side, at = { clock.value }, hold = hold, hard = hard, friend = opening.friend != null)
                if (motion) {
                    QuestSparkle(stage, if (stage == QuestStage.BADGE) 0 else QuestMotion.coins(xp), { clock.value }, Modifier.matchParentSize())
                }
                opening.friend?.takeIf { stage != QuestStage.BADGE }?.let { QuestPair(it, myAvatarKey, look.ink, Modifier.align(Alignment.BottomCenter)) }
            }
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
