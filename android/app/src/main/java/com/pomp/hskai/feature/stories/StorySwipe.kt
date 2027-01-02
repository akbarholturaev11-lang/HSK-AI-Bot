package com.pomp.hskai.feature.stories

import androidx.compose.animation.core.animate
import androidx.compose.animation.core.tween
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.nestedscroll.NestedScrollConnection
import androidx.compose.ui.input.nestedscroll.NestedScrollSource
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.util.VelocityTracker
import androidx.compose.ui.input.pointer.util.addPointerInputChange
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.unit.Velocity
import androidx.compose.ui.unit.dp
import kotlin.math.abs
import kotlin.math.sign
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/**
 * The finger of Lenta. Up turns the whole page to another series, down to the
 * part that was there before; it follows the finger, as a feed of short films does; sideways leaves.
 *
 * The text scrolls first: only a movement that starts at its edge turns the page.
 */
@Stable
internal class StorySwipe(
    private val scope: CoroutineScope,
    private val shown: () -> Any?,
    private val may: (Int) -> Boolean,
    private val beside: (Int) -> StoryStop?,
    private val other: (Int) -> Unit,
) {
    /** Where the page stands, in pixels. Written at once: a quick flick ends before the next frame. */
    var at by mutableFloatStateOf(0f)
        private set
    var page = 0f
    private var settling: Job? = null
    private var turning by mutableStateOf(false)

    /** The text has moved under this finger, so the page stays. */
    private var scrolled = false

    /** 1: the following series is coming from below, -1: the one before from above. */
    val coming: Int by derivedStateOf { -sign(at).toInt() }

    /** What the page began to turn to. */
    private var held: StoryStop? = null

    /**
     * What is drawn beside the page, as the screen sees it [now]. While the page turns it is what the turn began
     * with: the state has moved on one frame before the page is back in its place.
     */
    fun brings(now: () -> StoryStop?): StoryStop? = if (turning) held else now()

    fun drag(by: Float) {
        if (turning) return
        val to = (at + by).coerceIn(if (may(1)) -page else 0f, if (may(-1)) page else 0f)
        if (to == at) return
        settling?.cancel()
        at = to
    }

    fun release(speed: Float, near: Float, fast: Float) {
        if (turning || at == 0f) return
        val thrown = abs(speed) > fast && sign(speed) == sign(at) && abs(at) > near
        if (thrown || abs(at) > page * TURNS_AT) go(-sign(at).toInt())
        else settling = scope.launch { settle(0f, BACK_MILLIS) }
    }

    private suspend fun settle(to: Float, millis: Int) = animate(at, to, animationSpec = tween(millis)) { now, _ -> at = now }

    /** Turns the page; the old one leaves the screen only when the new one is there. */
    fun go(step: Int) = turn(step, TURN_MILLIS)

    /** The film is over: the same turn without a finger, and slower. */
    fun goOn() = turn(1, ITSELF_MILLIS)

    private fun turn(step: Int, millis: Int) {
        if (turning || !may(step)) return
        held = beside(step)
        turning = true
        settling?.cancel()
        scope.launch {
            try {
                val before = shown()
                settle(-step * page, millis)
                other(step)
                withTimeoutOrNull(WAITS_MILLIS) { snapshotFlow(shown).first { it != before } }
            } finally {
                turning = false
                at = 0f
            }
        }
    }

    /** What the text and the end panel leave of a movement. */
    private val leftover = object : NestedScrollConnection {
        override fun onPreScroll(available: Offset, source: NestedScrollSource): Offset {
            // A page that has begun to turn goes back under the same finger first.
            if (source != NestedScrollSource.UserInput || at == 0f) return Offset.Zero
            drag(available.y)
            return Offset(0f, available.y)
        }

        override fun onPostScroll(consumed: Offset, available: Offset, source: NestedScrollSource): Offset {
            if (source != NestedScrollSource.UserInput) return Offset.Zero
            if (consumed.y != 0f) scrolled = true
            if (scrolled || available.y == 0f || !may(-sign(available.y).toInt())) return Offset.Zero
            drag(available.y)
            return Offset(0f, available.y)
        }

        override suspend fun onPreFling(available: Velocity) = if (at != 0f) available else Velocity.Zero
    }

    fun fingers(leave: () -> Unit): Modifier = Modifier
        .onSizeChanged { page = it.height.toFloat() }
        .pointerInput(this) {
            awaitEachGesture {
                val tracker = VelocityTracker()
                tracker.addPointerInputChange(awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial))
                scrolled = false
                do {
                    val event = awaitPointerEvent(PointerEventPass.Final)
                    event.changes.firstOrNull()?.let(tracker::addPointerInputChange)
                } while (event.changes.any { it.pressed })
                release(tracker.calculateVelocity().y, NEAR.toPx(), FAST.toPx())
            }
        }
        .nestedScroll(leftover)
        .pointerInput(this) {
            var way = Offset.Zero
            var upright: Boolean? = null
            detectDragGestures(
                onDragStart = { way = Offset.Zero; upright = null },
                onDragEnd = { if (upright == false && abs(way.x) > LEAVES_AT.toPx()) leave() },
            ) { change, by ->
                change.consume()
                way += by
                val turns = upright ?: (abs(way.y) > abs(way.x)).also { upright = it }
                if (turns) drag(by.y)
            }
        }

    private companion object {
        const val TURNS_AT = 0.16f
        const val TURN_MILLIS = 230
        const val ITSELF_MILLIS = 420
        const val BACK_MILLIS = 180
        const val WAITS_MILLIS = 600L
        val NEAR = 24.dp
        val FAST = 600.dp
        val LEAVES_AT = 45.dp
    }
}

@Composable
internal fun rememberStorySwipe(state: StoriesUiState, other: (Int) -> Unit): StorySwipe {
    val now by rememberUpdatedState(state)
    val turn by rememberUpdatedState(other)
    val scope = rememberCoroutineScope()
    return remember { StorySwipe(scope, { listOf(now.card?.series, now.part?.part, now.none) }, { now.may(it) }, { now.beside(it) }, { turn(it) }) }
}
