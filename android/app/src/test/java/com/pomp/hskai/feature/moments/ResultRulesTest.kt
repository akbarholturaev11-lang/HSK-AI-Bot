package com.pomp.hskai.feature.moments

import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.feature.practice.PracticeCompletionKind
import com.pomp.hskai.feature.practice.PracticeCompletionOutcome
import com.pomp.hskai.feature.practice.drillCompletionOutcome
import com.pomp.hskai.feature.practice.resultGroup
import kotlin.random.Random
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The same rules as `hsk-result.js` (tests/test_result_scenes_contract.py runs those). */
class ResultRulesTest {
    @Test fun `the first matching outcome wins`() {
        assertEquals(ResultGroup.RECORD, ResultRules.group(12, 12, 100, record = 13))
        assertEquals(ResultGroup.PERFECT, ResultRules.group(5, 5, 100))
        // Four right answers of four are not a flawless lesson yet.
        assertEquals(ResultGroup.FAST, ResultRules.group(4, 4, 100))
        assertEquals(ResultGroup.HARD, ResultRules.group(6, 10, 100))
        assertEquals(ResultGroup.GOOD, ResultRules.group(7, 10, 181))
        assertEquals(ResultGroup.GOOD, ResultRules.group(8, 10))
        assertEquals(ResultGroup.GOOD, ResultRules.group(0, 0))
    }

    @Test fun `verdicts follow the bands`() {
        assertEquals(listOf(0, 1, 1, 2, 2, 3), listOf(100, 99, 90, 89, 70, 69).map(ResultRules::accuracyBand))
        assertEquals(listOf(0, 1, 1, 2, 2, 3), listOf(180, 181, 360, 361, 600, 601).map(ResultRules::timeBand))
        assertEquals(-1, ResultRules.accuracy(0, 0))
        assertEquals(100, ResultRules.accuracy(9, 8))
        assertEquals(92, ResultRules.accuracy(11, 12))
    }

    @Test fun `a scene waits until the others of its group were shown`() {
        for (seed in 0..40) for (group in ResultGroup.entries.filter { it.scenes.size > 1 }) {
            val random = Random(seed)
            var shown = emptyList<ResultScene>()
            val seen = List(group.scenes.size * 4) {
                ResultRules.next(group, shown, random).also { scene -> shown = shown - scene + scene }
            }
            seen.windowed(group.scenes.size).forEach { window -> assertEquals("$group $seen", group.scenes.toSet(), window.toSet()) }
        }
    }

    @Test fun `another group's scenes do not change whose turn it is`() {
        val shown = listOf(ResultScene.DANCE, ResultScene.ROCKET, ResultScene.DRUM, ResultScene.BAMBOO, ResultScene.SKATE)
        assertEquals(ResultScene.DANCE, ResultRules.next(ResultGroup.GOOD, shown))
        assertEquals(ResultScene.ROCKET, ResultRules.next(ResultGroup.FAST, shown))
    }

    @Test fun `a test that did not pass is encouraged and never celebrated`() {
        fun exam(passed: Boolean, percent: Int) = PracticeCompletionOutcome(PracticeCompletionKind.HSK_EXAM, percent, 100, percent, passed = passed)
        assertEquals(ResultGroup.CALM, exam(false, 55).resultGroup())
        assertEquals(ResultGroup.GOOD, exam(true, 62).resultGroup())
        assertEquals(ResultGroup.PERFECT, exam(true, 100).resultGroup())
        // A placement names a level; two of six is no failure.
        assertEquals(ResultGroup.GOOD, PracticeCompletionOutcome(PracticeCompletionKind.PLACEMENT, 2, 6, 33).resultGroup())
        assertEquals(ResultGroup.HARD, drillCompletionOutcome(PracticeCompletionKind.RECOGNITION, 5, 10).resultGroup())
        assertEquals(listOf(ResultScene.ENCOURAGE), ResultGroup.CALM.scenes.toList())
        ResultGroup.entries.filter { it != ResultGroup.CALM }.forEach { assertTrue(ResultScene.ENCOURAGE !in it.scenes) }
    }

    @Test fun `a repeated answer never shows its reward again`() {
        val outcome = PracticeCompletionOutcome(PracticeCompletionKind.HSK_EXAM, 8, 10, 80, passed = true,
            gamification = CourseGamificationDto(awardedXp = 10), duplicate = true)
        assertEquals(0, outcome.awardedXp)
        assertNotEquals(ResultGroup.CALM, outcome.resultGroup())
    }
}
