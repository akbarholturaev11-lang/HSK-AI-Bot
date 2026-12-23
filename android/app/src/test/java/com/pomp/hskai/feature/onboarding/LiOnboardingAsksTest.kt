package com.pomp.hskai.feature.onboarding

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The four scenes of E2 take turns, two seconds each, and the first is there from the start. */
class LiOnboardingAsksTest {
    @Test
    fun theScenesTakeTurnsWithoutAGap() {
        assertEquals(1f to 1f, sceneAt(0f, 0))
        for (index in 1..3) assertEquals(0f, sceneAt(0f, index).first, 0f)
        for (index in 0..3) assertEquals(1f to 1f, sceneAt(index * 2f + 1f, index))
        // One scene comes while the one before it goes, so the frame is never empty.
        for (step in 0 until 800) {
            val seen = (0..3).sumOf { sceneAt(step / 100f, it).first.toDouble() }
            assertEquals("at ${step / 100f}", 1.0, seen, 0.001)
        }
        assertTrue((0 until 800).all { step -> (0..3).all { sceneAt(step / 100f, it).second in 0.93f..1.04f } })
    }
}
