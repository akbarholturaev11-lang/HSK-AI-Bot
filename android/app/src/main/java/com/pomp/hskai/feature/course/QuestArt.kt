package com.pomp.hskai.feature.course

import android.animation.ValueAnimator
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.wrapContentSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Paint
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskCharacterMood
import com.pomp.hskai.core.design.components.PandaPose
import com.pomp.hskai.core.design.components.PandaStill
import kotlin.math.cos
import kotlin.math.sin

/*
 * The drawings of Quests: the same shapes, in the same units, as in the web
 * module (`course-quests.js`). The Panda is the canonical one; it is never
 * redrawn here, only placed behind the chest or the badge.
 */

internal val QuestMe = Color(0xFFEC6458)
internal val QuestMate: Color get() = if (PompColors.IsDark) Color(0xFFF4C95D) else Color(0xFFE9A916)
internal val PandaInk = Color(0xFF29241F)
private val Brass = Color(0xFFF4B92E)
private val BrassDark = Color(0xFFD9970F)
private val Rivet = Color(0xFFB47A08)
private val Keyhole = Color(0xFFFFE3A0)
private val ChestRed = Color(0xFFC23A32)
private val ChestLid = Color(0xFFDB4C42)
private val ChestDark = Color(0xFF8E2620)
private val ReadyGlow = Color(0x9EFFCE54)

private fun svg(data: String) = lazy(LazyThreadSafetyMode.NONE) { PathParser().parsePathString(data).toPath() }
private val BodyStraps by svg("M12 61a9 9 0 0 1 9 -9h15v72H21a9 9 0 0 1 -9 -9zM124 52h15a9 9 0 0 1 9 9v54a9 9 0 0 1 -9 9h-15z")
private val BodyFeet by svg("M12 112v3a9 9 0 0 0 9 9h15v-12zM124 112v12h15a9 9 0 0 0 9 -9v-3z")
private val LidShape by svg("M12 54V40a32 32 0 0 1 32 -32h72a32 32 0 0 1 32 32v14z")
private val LidStraps by svg("M12 54V40A32 32 0 0 1 36 9v45zM124 54V9a32 32 0 0 1 24 31v14z")
private val KeyholeStem by svg("M78 61h4l1.5 8h-7z")
private val OpenLid by svg("M14 58V34a22 22 0 0 1 22 -22h88a22 22 0 0 1 22 22v24z")
private val OpenInside by svg("M24 58V37a15 15 0 0 1 15 -15h82a15 15 0 0 1 15 15v21z")
private val Head by svg("M50 8c17 0 28 11 28 29v5c4 0 7 3 7 8s-3 8 -8 8c-3 13 -13 21 -27 21s-24 -8 -27 -21c-5 0 -8 -3 -8 -8s3 -8 7 -8v-5C22 19 33 8 50 8z")
private val Shoulders by svg("M40 74h20v13c14 1 23 11 27 29H13c4 -18 13 -28 27 -29z")
private val Sparks by svg("M22 40l3 8 8 3 -8 3 -3 8 -3 -8 -8 -3 8 -3zM182 26l2.4 6.6 6.6 2.4 -6.6 2.4L182 44l-2.4 -6.6 -6.6 -2.4 6.6 -2.4z")
private val HoldingArms by svg("M76 98Q46 106 49 142M124 98Q154 106 151 142")

private fun DrawScope.block(color: Color, x: Float, y: Float, w: Float, h: Float, r: Float = 0f) =
    drawRoundRect(color, Offset(x, y), Size(w, h), CornerRadius(r))

/** Draws in the units of a picture that is [width] units wide. */
private inline fun DrawScope.units(width: Float, crossinline draw: DrawScope.() -> Unit) =
    scale(size.width / width, pivot = Offset.Zero) { draw() }

private fun DrawScope.chestBody() {
    block(ChestRed, 12f, 52f, 136f, 72f, 9f)
    for (y in listOf(78f, 101f)) drawLine(ChestDark, Offset(12f, y), Offset(148f, y), 4f)
    drawPath(BodyStraps, Brass)
    drawPath(BodyFeet, BrassDark)
    for (x in listOf(24f, 136f)) for (y in listOf(72f, 100f)) drawCircle(Rivet, 4f, Offset(x, y))
}

private fun DrawScope.chest(lidRaised: Boolean = false) {
    chestBody()
    withTransform({
        if (lidRaised) {
            rotate(-24f, Offset(19.5f, 55f))
            translate(0f, -8f)
        }
    }) {
        drawPath(LidShape, ChestLid)
        drawPath(LidStraps, Brass)
        drawLine(Color.White.copy(alpha = .35f), Offset(42f, 20f), Offset(118f, 20f), 5f, StrokeCap.Round)
        block(Brass, 8f, 48f, 144f, 9f)
        block(BrassDark, 8f, 54f, 144f, 3f)
    }
    block(Brass, 62f, 46f, 36f, 34f, 13f)
    block(ChestDark, 68f, 52f, 24f, 22f, 8f)
    drawCircle(Keyhole, 4f, Offset(80f, 60f))
    drawPath(KeyholeStem, Keyhole)
}

/** The same box with its lid standing behind it and the prize inside. */
private fun DrawScope.openChest(prize: DrawScope.() -> Unit) {
    drawPath(OpenLid, Brass)
    drawPath(OpenInside, ChestDark)
    prize()
    chestBody()
    block(Brass, 8f, 50f, 144f, 9f)
    block(BrassDark, 8f, 56f, 144f, 3f)
    block(Brass, 64f, 53f, 32f, 22f, 9f)
    block(ChestDark, 71f, 58f, 18f, 12f, 5f)
}

/** [size] is in the units of the picture, so the text does not follow the phone's font size. */
private fun DrawScope.word(measurer: TextMeasurer, text: String, x: Float, y: Float, size: Float, color: Color) {
    val laid = measurer.measure(
        text,
        TextStyle(color = color, fontSize = size.toSp(), fontWeight = FontWeight.ExtraBold),
        softWrap = false,
    )
    drawText(laid, topLeft = Offset(x - laid.size.width / 2f, y - laid.size.height / 2f))
}

private fun DrawScope.coin(measurer: TextMeasurer, x: Float, y: Float, r: Float) {
    drawCircle(Color(0xFFC98A0C), r, Offset(x, y + 2f))
    drawCircle(Color(0xFFFFCF4A), r, Offset(x, y))
    drawCircle(Color(0xFFE09E14), r * .76f, Offset(x, y), style = Stroke(2f))
    word(measurer, "XP", x, y, r * .72f, Color(0xFF7A5200))
}

/** A coin of the page's own pixels, for the ones that fly. */
internal fun DrawScope.questCoin(measurer: TextMeasurer, x: Float, y: Float, r: Float, alpha: Float) {
    if (r <= 0f || alpha <= 0f) return
    val unit = r / 18f
    withTransform({
        translate(x, y)
        scale(unit, unit, Offset.Zero)
    }) {
        if (alpha >= 1f) {
            coin(measurer, 0f, 0f, 18f)
        } else {
            drawCircle(Color(0xFFFFCF4A), 18f, Offset.Zero, alpha = alpha)
        }
    }
}

private fun DrawScope.flake(x: Float, y: Float, r: Float) {
    drawCircle(Color(0xFF2380B3), r, Offset(x, y + 2f))
    drawCircle(Color(0xFFBFE6FA), r, Offset(x, y))
    val ink = Color(0xFF1D74A6)
    fun arm(from: Offset, to: Offset) = drawLine(ink, Offset(x, y) + from, Offset(x, y) + to, r * .13f, StrokeCap.Round)
    for (turn in 0 until 6) {
        rotate(turn * 60f, Offset(x, y)) {
            arm(Offset.Zero, Offset(0f, -r * .62f))
            arm(Offset(-r * .19f, -r * .56f), Offset(0f, -r * .37f))
            arm(Offset(r * .19f, -r * .56f), Offset(0f, -r * .37f))
        }
    }
}

private fun DrawScope.paw(x: Float, y: Float, turn: Float) = rotate(turn, Offset(x, y)) {
    drawOval(PandaInk, Offset(x - 11f, y - 8.5f), Size(22f, 17f))
}

/* ---------- pictures ---------- */

/** The chest; a ready one glows and rocks now and then, an opened one stands open and pale. */
@Composable
internal fun QuestChestArt(modifier: Modifier, ready: Boolean = false, opened: Boolean = false, glow: Dp = 16.dp) {
    val swing = if (ready && questMotionOn()) readySwing() else null
    Box(modifier) {
        if (ready) {
            Canvas(Modifier.fillMaxSize()) {
                val radius = size.maxDimension / 2f + glow.toPx()
                drawCircle(Brush.radialGradient(listOf(ReadyGlow, Color.Transparent), center, radius), radius, center)
            }
        }
        Canvas(
            Modifier.fillMaxSize().graphicsLayer {
                rotationZ = swing?.value ?: 0f
                transformOrigin = TransformOrigin(.5f, .65f)
            },
        ) {
            if (!opened) {
                units(160f) { chest() }
            } else {
                // Pale as one picture; the raised lid stands out of the box, so the layer is larger than it.
                drawIntoCanvas { canvas ->
                    val room = Rect(-size.width * .2f, -size.height * .6f, size.width * 1.2f, size.height * 1.1f)
                    canvas.saveLayer(room, Paint().apply { alpha = .55f })
                    units(160f) { chest(lidRaised = true) }
                    canvas.restore()
                }
            }
        }
    }
}

@Composable
private fun readySwing() = rememberInfiniteTransition(label = "quest-ready").animateFloat(
    initialValue = 0f,
    targetValue = 0f,
    animationSpec = infiniteRepeatable(
        keyframes {
            durationMillis = 1_800
            0f at 990 using LinearEasing
            -7f at 1_116
            6f at 1_260
            -4f at 1_404
            2f at 1_548
        },
    ),
    label = "quest-ready-swing",
)

internal fun questMotionOn(): Boolean = ValueAnimator.areAnimatorsEnabled()

/** `2026-12` is 十二月. */
internal fun questMonthHan(month: String): String {
    val number = month.substringAfter('-', "").toIntOrNull()?.takeIf { it in 1..12 } ?: return "月"
    val ones = "一二三四五六七八九"
    return when {
        number < 10 -> "${ones[number - 1]}月"
        number == 10 -> "十月"
        else -> "十${ones[number - 11]}月"
    }
}

/** The month badge: a plum-blossom medal in a picture of 120 units, grey until it is earned. */
private fun DrawScope.medal(measurer: TextMeasurer, month: String, petals: Color, rim: Color, face: Color, ink: Color) {
    for (index in 0 until 5) {
        val turn = Math.toRadians(index * 72.0 - 90.0)
        drawCircle(petals, 27f, Offset(60f + 30f * cos(turn).toFloat(), 60f + 30f * sin(turn).toFloat()))
    }
    drawCircle(face, 38f, Offset(60f, 60f))
    drawCircle(rim, 38f, Offset(60f, 60f), style = Stroke(4f))
    val han = questMonthHan(month)
    word(measurer, han, 60f, 60f, if (han.length > 2) 23f else 28f, ink)
}

private fun DrawScope.earnedMedal(measurer: TextMeasurer, month: String) =
    medal(measurer, month, petals = Brass, rim = BrassDark, face = ChestRed, ink = Keyhole)

@Composable
internal fun QuestMedal(month: String, earned: Boolean, modifier: Modifier) {
    val measurer = rememberTextMeasurer()
    val empty = PompColors.Divider
    val muted = PompColors.InkDisabled
    val paper = PompColors.Paper
    Canvas(modifier) {
        units(120f) {
            if (earned) earnedMedal(measurer, month) else medal(measurer, month, petals = empty, rim = muted, face = paper, ink = muted)
        }
    }
}

/** A learner without an avatar: a plain silhouette in their own colour, cut at the bottom like the Panda. */
@Composable
internal fun LearnerBust(modifier: Modifier) {
    Canvas(modifier) {
        units(100f) {
            drawPath(Head, QuestMe)
            drawPath(Shoulders, QuestMe)
        }
    }
}

/** The part of the canonical Panda (100 x 110 units) from [left] and [top], [wide] units wide. */
@Composable
internal fun PandaPart(width: Dp, height: Dp, left: Float, top: Float, wide: Float, modifier: Modifier = Modifier, pose: PandaPose = PandaPose()) {
    val unit = width / wide
    Box(modifier.size(width, height).clipToBounds()) {
        PandaStill(
            mood = HskCharacterMood.Idle,
            pose = pose,
            modifier = Modifier
                .wrapContentSize(Alignment.TopStart, unbounded = true)
                .offset(x = unit * -left, y = unit * -top)
                .requiredSize(unit * 100f, unit * 110f),
        )
    }
}

internal enum class QuestStage { CLOSED, XP, FREEZE, BOTH, BADGE }

/**
 * The opening: the Panda behind the chest, or holding the month badge. [at] is
 * the time in ms since this stage began; [hold] presses the closed lid down.
 */
@Composable
internal fun QuestStageArt(
    stage: QuestStage,
    month: String,
    side: Dp,
    at: () -> Float,
    modifier: Modifier = Modifier,
    hold: Boolean = false,
    hard: Boolean = false,
) {
    val unit = side / 216f
    val measurer = rememberTextMeasurer()
    val rock = if (stage == QuestStage.CLOSED && !hold && questMotionOn()) questKnocking() else null
    val panda = Modifier.offset(x = unit * 36f, y = unit * 8f).size(unit * 128f, unit * 140.8f)
        .graphicsLayer { if (stage != QuestStage.CLOSED && stage != QuestStage.BADGE) translationY = unit.toPx() * QuestMotion.joyY(at()) }
    Box(modifier.size(unit * 200f, side)) {
        Canvas(Modifier.fillMaxSize()) {
            units(200f) {
                if (stage != QuestStage.BADGE) drawOval(Color.Black.copy(alpha = .14f), Offset(14f, 200f), Size(172f, 16f))
                if (stage != QuestStage.CLOSED) drawPath(Sparks, Color.White.copy(alpha = .9f))
            }
        }
        when (stage) {
            QuestStage.CLOSED -> PandaStill(HskCharacterMood.Idle, panda, PandaPose(gazeY = 1.8f))
            QuestStage.BADGE -> PandaStill(HskCharacterMood.Proud, panda, pose = null)
            else -> PandaStill(HskCharacterMood.Celebrate, panda)
        }
        if (stage == QuestStage.BADGE) {
            Canvas(Modifier.fillMaxSize()) {
                units(200f) {
                    drawPath(HoldingArms, PandaInk, style = Stroke(13f, cap = StrokeCap.Round))
                    val shown = QuestMotion.stampShown(at())
                    if (shown > 0f) scale(QuestMotion.stamp(at()), Offset(100f, 152f)) {
                        translate(43f, 95f) { scale(.95f, Offset.Zero) { earnedMedal(measurer, month) } }
                    }
                    paw(50f, 147f, 70f)
                    paw(150f, 147f, -70f)
                }
            }
            return@Box
        }
        Canvas(
            Modifier.fillMaxSize().graphicsLayer {
                transformOrigin = TransformOrigin(.5f, 208f / 216f)
                if (stage == QuestStage.CLOSED) {
                    rotationZ = rock?.let { questRock(it(), hard) } ?: 0f
                    if (hold) { scaleX = 1.05f; scaleY = .92f }
                } else {
                    scaleX = QuestMotion.lidX(at())
                    scaleY = QuestMotion.lidY(at())
                }
            },
        ) {
            units(200f) {
                if (stage == QuestStage.CLOSED) {
                    translate(20f, 84f) { chest() }
                    paw(58f, 95f, -8f)
                    paw(142f, 95f, 8f)
                } else {
                    translate(20f, 84f) {
                        openChest {
                            when (stage) {
                                QuestStage.FREEZE -> flake(80f, 31f, 24f)
                                QuestStage.BOTH -> {
                                    coin(measurer, 55f, 35f, 21f)
                                    flake(106f, 35f, 21f)
                                }
                                else -> {
                                    coin(measurer, 48f, 40f, 15f)
                                    coin(measurer, 113f, 40f, 15f)
                                    coin(measurer, 80f, 32f, 22f)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
