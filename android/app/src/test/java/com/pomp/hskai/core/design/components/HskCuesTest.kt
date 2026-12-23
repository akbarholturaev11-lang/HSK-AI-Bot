package com.pomp.hskai.core.design.components

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test
import kotlin.math.abs

class HskCuesTest {

    /** The mean size of a sample in each quarter of a sound, as the web module makes it. */
    private class Golden(val moment: HskMoment, val samples: Int, val quarters: List<Double>)

    // tests/e2e/test_study_time.py reads these rows and asks the page for the same numbers.
    private val golden = listOf(
        Golden(HskMoment.TICK, 2064, listOf(176.4, 0.8, 0.0, 0.0)),
        Golden(HskMoment.SET, 19440, listOf(36.0, 998.8, 222.5, 6.4)),
        Golden(HskMoment.KINDLE, 10080, listOf(435.1, 1007.5, 1670.6, 605.4)),
        Golden(HskMoment.BLAZE, 29520, listOf(2949.6, 639.4, 70.2, 5.0)),
        Golden(HskMoment.TODAY, 16560, listOf(1342.1, 294.1, 32.3, 3.0)),
        Golden(HskMoment.NO, 8880, listOf(776.2, 934.2, 42.9, 1.3)),
    )

    @Test
    fun `every moment sounds as on the web`() {
        assertEquals(HskMoment.entries.toSet(), golden.map { it.moment }.toSet())
        golden.forEach { expected ->
            val pcm = expected.moment.pcm()
            assertEquals(expected.moment.name, expected.samples, pcm.size)
            val sums = DoubleArray(4)
            pcm.forEachIndexed { i, sample -> sums[minOf(3, i * 4 / pcm.size)] += abs(sample.toDouble()) }
            expected.quarters.forEachIndexed { quarter, size ->
                assertEquals("${expected.moment.name} $quarter", size, sums[quarter] / (pcm.size / 4.0), size * .02 + 1.5)
            }
        }
    }

    @Test
    fun `pulses become one pattern with their pauses`() {
        val (timings, strengths) = listOf(HskBuzz(0, 15, 90), HskBuzz(120, 15, 90), HskBuzz(135, 40, 200)).waveform()
        assertArrayEquals(longArrayOf(15, 105, 15, 40), timings)
        assertArrayEquals(intArrayOf(90, 0, 90, 200), strengths)
    }
}
