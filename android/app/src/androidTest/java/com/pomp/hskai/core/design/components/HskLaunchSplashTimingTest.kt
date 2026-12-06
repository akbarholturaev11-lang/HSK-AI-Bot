package com.pomp.hskai.core.design.components

import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/**
 * A cold start shows Course only after the launch animation reports that it
 * finished (MainActivity's splash gate), so that report must come at one
 * second, not at the Mini App's 2.92 s.
 */
@RunWith(AndroidJUnit4::class)
class HskLaunchSplashTimingTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun launchAnimationReportsFinishedAtOneSecond() {
        var finished = false
        compose.mainClock.autoAdvance = false
        compose.setContent {
            HskBrandLoader(launch = true, onLaunchAnimationFinished = { finished = true })
        }
        compose.mainClock.advanceTimeBy(900)
        compose.runOnIdle { assertFalse("finished before one second", finished) }
        compose.mainClock.advanceTimeBy(200)
        compose.runOnIdle { assertTrue("still animating after one second", finished) }
    }

    @Test
    fun heldFinalFrameNeverReportsAgain() {
        var finished = false
        compose.mainClock.autoAdvance = false
        compose.setContent {
            HskBrandLoader(launch = true, holdLaunchFrame = true, onLaunchAnimationFinished = { finished = true })
        }
        compose.mainClock.advanceTimeBy(3_000)
        compose.runOnIdle { assertFalse(finished) }
    }
}
