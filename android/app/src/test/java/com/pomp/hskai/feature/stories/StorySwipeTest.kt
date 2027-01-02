package com.pomp.hskai.feature.stories

import androidx.compose.runtime.BroadcastFrameClock
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.snapshots.Snapshot
import com.pomp.hskai.data.api.StoryCardDto
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class StorySwipeTest {
    private val parts = listOf("a", "b", "c").map { StoryStop(StoryCardDto(it, it, 1, listOf(1), emptyList()), 1, null) }

    /** What was drawn beside the page in all frames of a turn. */
    private fun turn(from: Int, step: Int, begin: StorySwipe.() -> Unit = { go(step) }): Set<StoryStop?> {
        val drawn = mutableSetOf<StoryStop?>()
        runTest {
            val clock = BroadcastFrameClock()
            var spot = from // the state, which moves on at once
            val screen = mutableIntStateOf(from) // what the screen shows of it, one frame later
            fun beside(way: Int) = parts.getOrNull(spot + way)
            val swipe = StorySwipe(CoroutineScope(coroutineContext + clock), { screen.intValue }, { true }, ::beside) { spot += it }
            swipe.page = 1_000f
            swipe.begin()
            runCurrent()
            var late = 0
            for (frame in 1L..60L) {
                clock.sendFrame(frame * 16_000_000)
                runCurrent()
                if (swipe.coming != 0) drawn += swipe.brings { beside(swipe.coming) }
                if (spot != from && ++late == 2) {
                    screen.intValue = spot
                    Snapshot.sendApplyNotifications()
                    runCurrent()
                }
            }
            assertEquals("the page is in its place", 0f, swipe.at)
            assertTrue("the state moved on before the page was back", late >= 2)
        }
        return drawn
    }

    @Test
    fun `down brings the part before and nothing older flashes`() = assertEquals(setOf(parts[1]), turn(from = 2, step = -1))

    /** Behind the first part there is nothing, which looks like «no new videos». */
    @Test
    fun `back at the first part the page of nothing new does not flash`() = assertEquals(setOf(parts[0]), turn(from = 1, step = -1))

    @Test
    fun `up brings the next part and not the one behind it`() = assertEquals(setOf(parts[1]), turn(from = 0, step = 1))

    @Test
    fun `a film that is over turns the page without a finger`() = assertEquals(setOf(parts[1]), turn(from = 0, step = 1) { goOn() })
}
