package com.pomp.hskai.data.lesson

import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.GrammarCard
import com.pomp.hskai.domain.model.LessonCard
import com.pomp.hskai.domain.model.MatchPairsCard
import com.pomp.hskai.domain.model.NewWordCard
import com.pomp.hskai.domain.model.PronunciationCard
import com.pomp.hskai.domain.model.ReverseBuilderCard
import com.pomp.hskai.domain.model.SentenceBuilderCard
import com.pomp.hskai.domain.model.UnsupportedCard
import java.io.File
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Every shipped lesson through the app's own parser, in all three languages.
 *
 * The app refuses a whole lesson when the server's `total_cards` is not the
 * number of cards it parsed, and a whole skip test when one question is
 * malformed. So one unusual lesson becomes a dead end for a learner: HSK 1
 * part 3, the only one with an `exit_ticket`, did not open until 2026-12-22.
 * `tests/test_android_course_api.py` holds the server's side of the count.
 */
class CourseContentContractTest {
    private val root = sequenceOf("../../", "../", "")
        .map { File("${it}app/static/course_v3_data") }
        .firstOrNull { File(it, "hsk1/lesson_01.json").isFile } ?: error("Missing the checked-in course")

    private class Source(val level: String, val order: Int, val json: JsonObject) {
        val name = "$level/$order"
    }

    private val lessons: List<Source> by lazy {
        root.listFiles { file -> file.isDirectory && file.name.matches(Regex("n?hsk[0-9]")) }.orEmpty().sorted()
            .flatMap { level ->
                level.listFiles { file -> file.name.matches(Regex("lesson_[0-9]+\\.json")) }.orEmpty().sorted().map {
                    Source(level.name, it.name.filter(Char::isDigit).toInt(),
                        Json.parseToJsonElement(it.readText()).jsonObject)
                }
            }
    }

    private fun cards(holder: JsonObject?) = (holder?.get("cards") as? JsonArray).orEmpty()

    private fun eachLesson(check: (Source, AppLanguage, List<LessonCard>) -> Unit) {
        assertTrue("The course is not complete here: ${lessons.size}", lessons.size > 700)
        for (source in lessons) for (language in listOf(AppLanguage.UZBEK, AppLanguage.RUSSIAN, AppLanguage.TAJIK)) {
            check(source, language, LessonParser.parse(source.json, source.level, source.order, language).cards)
        }
    }

    @Test
    fun theParsedCountIsTheServersCount() = eachLesson { source, language, parsed ->
        // android_lesson_card_count: the sections' cards and the closing questions.
        val total = source.json.getValue("sections").jsonArray.sumOf { cards(it.jsonObject).size } +
            cards(source.json["exit_ticket"] as? JsonObject).size
        assertEquals("${source.name} $language", total, parsed.size)
    }

    @Test
    fun everyCardCanBeShownAndAnswered() {
        val broken = mutableListOf<String>()
        eachLesson { source, language, parsed ->
            assertEquals("${source.name}: one reference per card", parsed.size, parsed.map { it.materialRef }.toSet().size)
            for (card in parsed) fault(card)?.let { broken += "${card.materialRef} $language: $it" }
        }
        assertEquals(broken.take(40).joinToString("\n"), 0, broken.size)
    }

    /** 星期日 and 星期天, 跑 and 跑步: the learner cannot tell two equal texts apart, so either is right. */
    @Test
    fun equalTextsAreEquallyRight() {
        var pairs = 0
        var options = 0
        eachLesson { _, _, parsed ->
            for (card in parsed) when (card) {
                is MatchPairsCard -> for (left in card.pairs.indices) for (right in card.pairs.indices) {
                    val same = card.pairs[left].second == card.pairs[right].second
                    assertEquals(card.materialRef, same, card.isPair(left, right))
                    if (same && left != right) pairs++
                }
                is ChoiceCard -> for (index in card.options.indices) {
                    val same = card.options[index] == card.options[card.correctIndex]
                    assertEquals(card.materialRef, same, card.isCorrect(index))
                    assertEquals(card.materialRef, if (same) index else card.correctIndex, card.rightIndex(index))
                    if (same && index != card.correctIndex) options++
                }
                else -> Unit
            }
        }
        assertTrue("The course no longer has such cards; the rule stays", pairs > 0 && options > 0)
    }

    /** What would leave the learner in front of a card without an answer, or null. */
    private fun fault(card: LessonCard): String? = when (card) {
        is UnsupportedCard -> "unknown type ${card.rawType}"
        is ChoiceCard -> when {
            card.options.size < 2 -> "fewer than two options"
            card.correctIndex !in card.options.indices -> "no right option"
            card.options.any(String::isBlank) -> "an empty option"
            card.kind == ChoiceKind.LISTENING && !speakable(card.audioText) -> "nothing to listen to"
            card.kind == ChoiceKind.GAP_FILL && card.sentence?.contains("__") != true -> "no gap"
            card.kind == ChoiceKind.DIALOG_CLOZE && card.lines.none { it.isBlank } -> "no missing line"
            else -> null
        }
        is SentenceBuilderCard -> builder(card.tokens, card.answerTokens)
        is ReverseBuilderCard -> builder(card.tokens, card.answerTokens)
        is MatchPairsCard -> when {
            card.pairs.size < 2 -> "fewer than two pairs"
            card.pairs.map { it.first }.toSet().size != card.pairs.size -> "the same word twice"
            else -> null
        }
        is PronunciationCard -> if (speakable(card.phrase)) null else "nothing to say"
        is NewWordCard -> if (card.hanzi.isBlank() || card.meaning.isBlank()) "an empty word" else null
        is GrammarCard -> if (card.rule.isBlank()) "an empty rule" else null
        else -> null
    }

    private fun builder(tokens: List<String>, answer: List<String>): String? {
        val left = tokens.toMutableList()
        return when {
            answer.isEmpty() -> "no answer"
            answer.any { !left.remove(it) } -> "the answer needs a missing tile"
            else -> null
        }
    }

    /** The limits of `CourseRepository.ttsAudio` and the server's `/tts`. */
    private fun speakable(text: String?): Boolean =
        text != null && text.isNotBlank() && text.trim().length <= 240 && Regex("[\\u4E00-\\u9FFF]").containsMatchIn(text)
}
