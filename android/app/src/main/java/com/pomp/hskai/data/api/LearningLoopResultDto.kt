package com.pomp.hskai.data.api

import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.intOrNull

/**
 * The Learning Loop part of a lesson result (design D8), read leniently: the
 * completion is already saved, so a malformed or unknown frame only hides
 * these extra lines and never the celebration itself.
 */
data class LearningLoopResult(
    val mission: LearningLoopMission?,
    val goal: LearningLoopGoal?,
    /** Words newly met in this part; null when no comparable snapshot exists. */
    val newWords: Int?,
    /** What the next part teaches, as one question; blank when the server has none. */
    val nextQuestion: String,
)

data class LearningLoopMission(
    val statement: String,
    /** The server verified a first unaided answer in this task's mode. */
    val demonstrated: Boolean,
    val tiles: Boolean,
    val zh: String,
    val pinyin: String,
    val translation: String,
)

sealed interface LearningLoopGoal {
    /** Words met of this level's list (observed lower bound). */
    data class Exam(val level: String, val seen: Int, val total: Int) : LearningLoopGoal

    /** Without that list: tasks done on your own so far. */
    data class Tasks(val count: Int) : LearningLoopGoal
}

internal fun parseLearningLoopResult(payload: JsonElement?): LearningLoopResult? {
    val frame = payload as? JsonObject ?: return null
    if (frame.int("version") != 1) return null
    val result = LearningLoopResult(
        mission = (frame["mission"] as? JsonObject)?.let(::parseMission),
        goal = (frame["goal"] as? JsonObject)?.let(::parseGoal),
        newWords = ((frame["collection"] as? JsonObject)?.get("change") as? JsonObject)
            ?.int("exposed_words")?.takeIf { it >= 0 },
        nextQuestion = ((frame["continue"] as? JsonObject)?.text("question")).orEmpty().trim().take(200),
    )
    return result.takeIf { it.mission != null || it.newWords != null || it.nextQuestion.isNotEmpty() }
}

private fun parseMission(mission: JsonObject): LearningLoopMission? {
    val statement = mission.text("statement")?.takeIf { it.isNotBlank() } ?: return null
    val example = mission["example"] as? JsonObject ?: return null
    val zh = example.text("zh")?.takeIf { it.isNotBlank() } ?: return null
    return LearningLoopMission(
        statement = statement,
        demonstrated = mission.text("status") == "demonstrated_in_task_mode",
        tiles = mission.text("response_mode") == "tiles",
        zh = zh,
        pinyin = example.text("pinyin").orEmpty(),
        translation = example.text("translation").orEmpty(),
    )
}

private fun parseGoal(goal: JsonObject): LearningLoopGoal? {
    // The words of the level, a line that grows, for every goal (owner, 2026-12-25).
    val coverage = goal["recognition_coverage"] as? JsonObject
    val total = coverage?.int("vocabulary_words_total") ?: 0
    if (coverage != null && total > 0) {
        val seen = (coverage.int("exposed_words") ?: 0).coerceIn(0, total)
        return LearningLoopGoal.Exam(level = coverage.text("level").orEmpty(), seen = seen, total = total)
    }
    val counts = goal["demonstrated_by_mode"] as? JsonObject ?: return null
    val count = counts.values.sumOf { ((it as? JsonPrimitive)?.intOrNull ?: 0).coerceAtLeast(0) }
    return if (count > 0) LearningLoopGoal.Tasks(count) else null
}

private fun JsonObject.text(key: String): String? =
    (get(key) as? JsonPrimitive)?.takeIf { it.isString }?.content

private fun JsonObject.int(key: String): Int? =
    (get(key) as? JsonPrimitive)?.takeIf { !it.isString }?.intOrNull
