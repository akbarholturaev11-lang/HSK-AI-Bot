package com.pomp.hskai.feature.moments

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.sp

/* The small drawings of the streak window, the same shapes as in course-streak.js. */

private val Orange = Color(0xFFFF9600)

private fun DrawScope.inBox(width: Float, height: Float, draw: DrawScope.() -> Unit) =
    withTransform({ scale(size.width / width, size.height / height, Offset.Zero) }) { draw() }

/** A day that a freeze kept: a drop of ice. */
@Composable
internal fun IceDrop(modifier: Modifier) = Canvas(modifier) {
    inBox(38f, 44f) {
        val edge = Color(0xFF2E9BE6)
        drawCircle(edge, 18f, Offset(19f, 19f))
        listOf(Triple(6.5f, 24f, 15f), Triple(15f, 26f, 18f), Triple(23.5f, 24f, 14f)).forEach { (x, y, high) ->
            drawRoundRect(edge, Offset(x, y), Size(8f, high), CornerRadius(4f))
        }
        drawCircle(Color(0xFF4DB2F0), 13.5f, Offset(19f, 19f))
        drawPath(
            Path().apply { moveTo(9.5f, 16f); quadraticTo(10.5f, 11.5f, 15.5f, 9.5f) },
            Color.White, alpha = 0.7f, style = Stroke(2.6f, cap = StrokeCap.Round),
        )
    }
}

/** A tear-off calendar: a tick for today's side of the bar, the goal's number on the other. */
@Composable
internal fun GoalLeaf(days: Int?, modifier: Modifier) {
    val measurer = rememberTextMeasurer()
    val text = remember(days) { days?.toString() }
    Canvas(modifier) {
        inBox(42f, 44f) {
            listOf(12f, 30f).forEach { drawLine(Color(0xFFC96F00), Offset(it, 3f), Offset(it, 10f), 4f, StrokeCap.Round) }
            drawRoundRect(Orange, Offset(0.8f, 5.3f), Size(40.4f, 37.4f), CornerRadius(10.7f))
            if (text == null) {
                drawPath(
                    Path().apply { moveTo(13f, 25f); lineTo(19f, 31f); lineTo(30f, 19f) },
                    Color.White, style = Stroke(4f, cap = StrokeCap.Round, join = StrokeJoin.Round),
                )
            } else {
                drawRoundRect(Color.White, Offset(4.2f, 8.7f), Size(33.6f, 30.6f), CornerRadius(7.3f))
                drawRoundRect(Color(0xFFE04A40), Offset(4f, 8.6f), Size(34f, 9f), CornerRadius(4f))
            }
        }
        if (text != null) {
            // The number stays inside its leaf at every letter size.
            val laid = measurer.measure(
                text, TextStyle(color = Color(0xFF7A3300), fontWeight = FontWeight.Black, fontSize = (size.height * (if (text.length > 2) 0.29f else 0.37f)).toSp(), letterSpacing = 0.sp),
            )
            drawText(laid, topLeft = Offset((size.width - laid.size.width) / 2f, size.height * 0.66f - laid.size.height / 2f))
        }
    }
}

/** Today is studied, or its lesson still waits. */
@Composable
internal fun TodayMark(done: Boolean, modifier: Modifier) = Canvas(modifier) {
    inBox(48f, 48f) {
        if (done) {
            drawCircle(Orange, 22f, Offset(24f, 24f))
            drawPath(
                Path().apply { moveTo(14f, 25f); lineTo(21f, 32f); lineTo(34f, 17f) },
                Color.White, style = Stroke(5.5f, cap = StrokeCap.Round, join = StrokeJoin.Round),
            )
        } else {
            drawCircle(Orange, 19f, Offset(24f, 24f), style = Stroke(7f))
            drawLine(Orange, Offset(24f, 25f), Offset(15f, 17f), 6f, StrokeCap.Round)
        }
    }
}
