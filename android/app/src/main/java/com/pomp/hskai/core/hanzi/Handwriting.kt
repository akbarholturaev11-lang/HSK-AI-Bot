package com.pomp.hskai.core.hanzi

import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.pointer.pointerInput

/**
 * One finger writing strokes on a square: the dictionary's writing screen and
 * a lesson's drawing card collect them in the same way.
 *
 * Every touch is consumed, so nothing behind the square scrolls or goes back.
 * [onLine] is the line under the finger, in the square's pixels, empty once it
 * is lifted; [onStroke] is the finished one with the square's side.
 */
@Composable
internal fun Modifier.handwriting(
    enabled: Boolean,
    onLine: (List<Offset>) -> Unit,
    onStroke: (points: List<Offset>, side: Float) -> Unit,
): Modifier {
    val line by rememberUpdatedState(onLine)
    val stroke by rememberUpdatedState(onStroke)
    return pointerInput(enabled) {
        if (!enabled) return@pointerInput
        awaitEachGesture {
            val down = awaitFirstDown()
            down.consume()
            val points = mutableListOf(down.position)
            line(points.toList())
            while (true) {
                val event = awaitPointerEvent()
                val change = event.changes.firstOrNull { it.id == down.id } ?: break
                if (!change.pressed) break
                points += change.position
                line(points.toList())
                change.consume()
            }
            line(emptyList())
            stroke(points.toList(), minOf(size.width, size.height).toFloat())
        }
    }
}
