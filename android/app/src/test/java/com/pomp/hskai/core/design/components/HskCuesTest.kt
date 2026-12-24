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
        Golden(HskMoment.RIGHT1, 13872, listOf(1407.5, 295.4, 30.3, 2.6)),
        Golden(HskMoment.RIGHT2, 14112, listOf(1406.7, 293.3, 30.4, 2.6)),
        Golden(HskMoment.RIGHT3, 14352, listOf(1404.7, 291.6, 30.5, 2.6)),
        Golden(HskMoment.RIGHT4, 14592, listOf(1307.7, 275.1, 29.7, 2.7)),
        Golden(HskMoment.RIGHT5, 14832, listOf(1308.8, 273.3, 29.8, 2.7)),
        Golden(HskMoment.RUN5, 20280, listOf(1299.0, 557.9, 49.7, 4.0)),
        Golden(HskMoment.RUN10, 27960, listOf(1443.2, 1035.9, 178.9, 7.4)),
        Golden(HskMoment.RECORD, 27840, listOf(2049.6, 1241.2, 152.0, 8.1)),
        Golden(HskMoment.FINISH, 36480, listOf(1388.1, 1259.4, 168.6, 9.2)),
        Golden(HskMoment.TILE, 7680, listOf(997.4, 84.7, 11.1, 0.7)),
        Golden(HskMoment.NO, 8880, listOf(776.2, 934.2, 42.9, 1.3)),
        Golden(HskMoment.RATTLE, 5760, listOf(430.6, 271.9, 73.5, 0.0)),
        Golden(HskMoment.OPEN, 21120, listOf(2822.4, 326.6, 37.0, 3.7)),
        Golden(HskMoment.POUR, 26880, listOf(1461.4, 1036.7, 77.2, 5.4)),
        Golden(HskMoment.TREASURE, 36000, listOf(1307.9, 1335.1, 179.9, 8.2)),
        Golden(HskMoment.UNLOCK, 46560, listOf(1140.6, 9.0, 1205.4, 38.6)),
        Golden(HskMoment.NUDGE, 1440, listOf(0.0, 0.0, 0.0, 0.0)),
        Golden(HskMoment.ICE, 33360, listOf(1081.5, 396.7, 44.8, 4.8)),
        Golden(HskMoment.BADGE, 49440, listOf(2689.2, 501.8, 48.1, 6.2)),
        Golden(HskMoment.FILL, 21960, listOf(665.5, 1611.2, 430.0, 8.8)),
        Golden(HskMoment.FULL, 33600, listOf(1017.6, 1494.0, 183.9, 8.1)),
        Golden(HskMoment.GAIN, 10320, listOf(1014.9, 135.3, 17.2, 1.5)),
        Golden(HskMoment.SOAR, 22560, listOf(499.4, 1054.4, 1877.4, 1734.8)),
        Golden(HskMoment.EVOLVE, 48384, listOf(2723.3, 375.1, 124.7, 83.3)),
        Golden(HskMoment.STOKE, 16752, listOf(1055.3, 521.7, 45.0, 3.4)),
        Golden(HskMoment.REGAIN, 41760, listOf(1158.8, 2205.1, 197.8, 8.8)),
        Golden(HskMoment.TWICE, 37200, listOf(450.1, 0.6, 1051.7, 18.6)),
        Golden(HskMoment.ASK, 19920, listOf(502.3, 876.2, 79.1, 4.6)),
        Golden(HskMoment.FRIENDS, 33120, listOf(1195.6, 1092.6, 89.8, 6.2)),
        Golden(HskMoment.FOUND, 16080, listOf(1256.4, 281.4, 31.2, 2.9)),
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
