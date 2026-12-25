package com.pomp.hskai.data.api

import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** D8 result frame: read leniently; a bad frame hides only its own lines. */
class LearningLoopResultParseTest {

    private fun parse(text: String?) = parseLearningLoopResult(text?.let(Json::parseToJsonElement))

    @Test
    fun `a full frame gives the mission, the exam goal, new words and the next question`() {
        val result = parse(
            """{"version":1,"mission":{"statement":"S","status":"practised","response_mode":"recognition_choice",
              "example":{"zh":"我要茶。","pinyin":"wǒ yào chá.","translation":"T"}},
              "goal":{"emphasis":"recognition_coverage","recognition_coverage":{"level":"hsk2","exposed_words":400,"vocabulary_words_total":300}},
              "collection":{"change":{"exposed_words":0}},"continue":{"question":"  Q?  "}}"""
        )!!
        assertEquals(LearningLoopMission("S", demonstrated = false, tiles = false, zh = "我要茶。", pinyin = "wǒ yào chá.", translation = "T"), result.mission)
        assertEquals("seen is capped at the total", LearningLoopGoal.Exam("hsk2", 300, 300), result.goal)
        assertEquals(0, result.newWords)
        assertEquals("Q?", result.nextQuestion)
    }

    @Test
    fun `every goal gets the line of words when the server sends it`() {
        val result = parse(
            """{"version":1,"mission":{"statement":"S","example":{"zh":"好"}},
              "goal":{"emphasis":"demonstrated_tasks","demonstrated_by_mode":{"tiles":4},
              "recognition_coverage":{"level":"hsk4","exposed_words":142,"vocabulary_words_total":600}}}"""
        )!!
        assertEquals(LearningLoopGoal.Exam("hsk4", 142, 600), result.goal)
    }

    @Test
    fun `without the words of a level tasks done on your own are counted`() {
        val result = parse(
            """{"version":1,"mission":{"statement":"S","status":"demonstrated_in_task_mode","response_mode":"tiles","example":{"zh":"好"}},
              "goal":{"emphasis":"demonstrated_tasks","demonstrated_by_mode":{"recognition_choice":2,"tiles":1,"listening_choice":-4}}}"""
        )!!
        assertEquals(LearningLoopGoal.Tasks(3), result.goal)
        assertEquals(true, result.mission?.demonstrated)
        assertEquals(true, result.mission?.tiles)
        assertNull("no comparable snapshot, no tile", result.newWords)
    }

    @Test
    fun `an old, unknown or empty frame shows nothing`() {
        assertNull(parse(null))
        assertNull(parse("[]"))
        assertNull(parse("""{"version":2,"mission":{"statement":"S","example":{"zh":"好"}}}"""))
        assertNull(parse("""{"version":1}"""))
        assertNull(parse("""{"version":"1","collection":{"change":{"exposed_words":2}}}"""))
        // A broken mission hides only the mission.
        val partial = parse("""{"version":1,"mission":{"statement":"","example":{"zh":"好"}},"collection":{"change":{"exposed_words":2}}}""")
        assertNull(partial?.mission)
        assertEquals(2, partial?.newWords)
        assertNull(parse("""{"version":1,"collection":{"change":{"exposed_words":-1}}}"""))
    }
}
