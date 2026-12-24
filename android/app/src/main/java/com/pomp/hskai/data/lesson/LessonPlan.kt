package com.pomp.hskai.data.lesson

import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.hanzi.isHanzi
import com.pomp.hskai.core.hanzi.phraseCharacters
import com.pomp.hskai.domain.model.LearningLoopPlanItem
import com.pomp.hskai.domain.model.Lesson
import com.pomp.hskai.domain.model.PictureReviewCard
import com.pomp.hskai.domain.model.PictureWord
import com.pomp.hskai.domain.model.BlocksTask
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.HanziBlock
import com.pomp.hskai.domain.model.StandInTask
import com.pomp.hskai.domain.model.TypingTask
import com.pomp.hskai.domain.model.WritingTask
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.floatOrNull
import kotlinx.serialization.json.intOrNull

/**
 * The server's optional `lesson_plan` (UIUX-008), applied after parsing.
 *
 * The server never rewrites the lesson; it says which extra practice cards to
 * leave out for the learner's onboarding lesson length and goal, and where the
 * picture deck goes. It runs AFTER [LessonParser.parse], so every remaining
 * card keeps the `material_ref` of its original position and the envelope's
 * `total_cards` check still counts the lesson the server served.
 *
 * Only `practice` and `retention_review` cards can be left out, whatever the
 * payload says: teaching, grammar, dialogue, N1 checks and the exit ticket
 * always stay. An unknown version or a malformed plan means the lesson as
 * served.
 */
object LessonPlan {
    const val VERSION = 1
    const val MAX_WORDS = 10
    private val TRIMMABLE = setOf("practice", "retention_review")
    private val EXIT = setOf("learning_exit_check", "learning_repair_bank", "exit_ticket")

    fun apply(
        lesson: Lesson,
        payload: JsonObject,
        language: AppLanguage,
        /** Whether this device can draw the emoji; a word it cannot show is dropped. */
        isDrawable: (String) -> Boolean = { true },
    ): Lesson {
        val plan = payload["lesson_plan"] as? JsonObject ?: return lesson
        if ((plan["version"] as? JsonPrimitive)?.intOrNull != VERSION) return lesson

        val omit = (plan["omit"] as? JsonArray).orEmpty().mapNotNull { element ->
            val entry = element as? JsonObject ?: return@mapNotNull null
            val section = entry.int("section_no") ?: return@mapNotNull null
            val card = entry.int("card_no") ?: return@mapNotNull null
            LessonParser.materialRef(lesson.level, lesson.order, section, card)
        }.toSet()

        val review = plan["picture_review"] as? JsonObject
        val anchor = review?.get("anchor") as? JsonObject
        val anchorSection = anchor?.int("section_no")
        val atStart = (anchor?.get("position") as? JsonPrimitive)?.contentOrNull() == "start"
        val words = words(review?.get("words"), language, isDrawable)
        val deck = if (anchorSection != null && words.isNotEmpty()) {
            PictureReviewCard(
                materialRef = "lesson:${lesson.level}:${lesson.order}:picture_review",
                words = words,
            )
        } else {
            null
        }

        var placed = false
        val sections = lesson.sections.map { section ->
            var cards = if (section.purpose in TRIMMABLE) {
                section.cards.filterNot { it.materialRef in omit }
            } else {
                section.cards
            }
            if (deck != null && !placed && section.sectionNo == anchorSection && section.purpose !in EXIT) {
                cards = if (atStart) listOf(deck) + cards else cards + deck
                placed = true
            }
            if (cards === section.cards) section else section.copy(cards = cards)
        }
        val planned = lesson.copy(sections = sections)
        val probe = learningLoopProbe(plan["learning_loop"], planned)
        return planned.copy(
            learningLoop = learningLoop(plan["learning_loop"], planned, probe),
            learningLoopProbe = probe,
            segmentStarts = segmentStarts(plan["learning_loop"], planned),
            writing = writing(plan["writing"], planned, language),
        )
    }

    private const val WRITING_VERSION = 1
    private const val MAX_WRITING = 3
    private const val MAX_STROKES = 32
    private const val MAX_BLOCKS = 16
    private val PATH = Regex("^[MLQCZmlqcz0-9\\s.,-]+$")

    /**
     * The cards to draw, type or assemble (`lesson_plan.writing`), each on an
     * ordinary practice or review card that is still in the lesson. Anything
     * malformed or unknown keeps the ordinary card, which stays in the lesson
     * either way.
     */
    private fun writing(element: JsonElement?, lesson: Lesson, language: AppLanguage): Map<String, StandInTask> {
        val block = element as? JsonObject ?: return emptyMap()
        if (block.int("version") != WRITING_VERSION) return emptyMap()
        val places = lesson.sections.filter { it.purpose in TRIMMABLE }.flatMap { it.cards }.associateBy { it.materialRef }
        return (block["cards"] as? JsonArray).orEmpty().take(MAX_WRITING).mapNotNull { item ->
            val card = item as? JsonObject ?: return@mapNotNull null
            val ref = LessonParser.materialRef(
                lesson.level, lesson.order,
                card.int("section_no") ?: return@mapNotNull null,
                card.int("card_no") ?: return@mapNotNull null,
            )
            val ordinary = places[ref] ?: return@mapNotNull null
            val task = when ((card["mode"] as? JsonPrimitive)?.contentOrNull()) {
                "type" -> typingTask(card)
                // Graded and muted as the listening card it stands in for.
                "blocks" -> blocksTask(card).takeIf { (ordinary as? ChoiceCard)?.kind == ChoiceKind.LISTENING }
                else -> writingTask(card, language)
            }
            task?.let { ref to it }
        }.toMap()
    }

    private fun typingTask(card: JsonObject): TypingTask? {
        val hanzi = (card["zh"] as? JsonPrimitive)?.contentOrNull().orEmpty()
        if (hanzi.isEmpty() || !hanzi.all(Char::isHanzi)) return null
        return TypingTask(hanzi, (card["pinyin"] as? JsonPrimitive)?.contentOrNull().orEmpty())
    }

    private fun blocksTask(card: JsonObject): BlocksTask? {
        val hanzi = (card["zh"] as? JsonPrimitive)?.contentOrNull().orEmpty()
        val answer = (card["answer"] as? JsonArray).orEmpty().map { (it as? JsonPrimitive)?.contentOrNull() ?: return null }
        val blocks = (card["blocks"] as? JsonArray).orEmpty().map { item ->
            val block = item as? JsonObject ?: return null
            val char = (block["zh"] as? JsonPrimitive)?.contentOrNull()?.takeIf { it.length == 1 && it[0].isHanzi() } ?: return null
            HanziBlock(char, (block["pinyin"] as? JsonPrimitive)?.contentOrNull().orEmpty())
        }
        if (answer.size < 2 || blocks.size !in answer.size + 1..MAX_BLOCKS || answer.joinToString("") != phraseCharacters(hanzi)) return null
        val bank = blocks.groupingBy { it.hanzi }.eachCount()
        if (answer.groupingBy { it }.eachCount().any { (char, count) -> count > (bank[char] ?: 0) }) return null
        return BlocksTask(hanzi, answer, blocks)
    }

    private fun writingTask(card: JsonObject, language: AppLanguage): WritingTask? {
        fun text(key: String) = (card[key] as? JsonPrimitive)?.contentOrNull().orEmpty()
        val recall = when (text("mode")) { "trace" -> false; "recall" -> true; else -> return null }
        val outlines = (card["strokes"] as? JsonArray).orEmpty().map { stroke ->
            (stroke as? JsonPrimitive)?.contentOrNull()?.takeIf(PATH::matches) ?: return null
        }
        val medians = (card["medians"] as? JsonArray).orEmpty().map { median ->
            (median as? JsonArray).orEmpty().map { point ->
                val xy = (point as? JsonArray)?.map { (it as? JsonPrimitive)?.floatOrNull ?: return null } ?: return null
                if (xy.size != 2) return null
                xy[0] to xy[1]
            }.takeIf { it.size >= 2 } ?: return null
        }
        val given = card.int("given") ?: return null
        val char = text("char")
        val hanzi = text("zh")
        if (outlines.size !in 1..MAX_STROKES || medians.size != outlines.size || given !in outlines.indices) return null
        if (char.isEmpty() || char !in hanzi) return null
        return WritingTask(
            recall = recall, char = char, hanzi = hanzi, pinyin = text("pinyin"),
            meaning = (card["meaning"] as? JsonObject)?.let { pick(it, language) }.orEmpty(),
            given = given, outlines = outlines, medians = medians,
        )
    }

    private fun segmentStarts(element: JsonElement?, lesson: Lesson): List<Int> {
        val loop = element as? JsonObject ?: return emptyList()
        if ((loop["delivery_version"] as? JsonPrimitive)?.contentOrNull() != "paced_words_v1") return emptyList()
        val refs = loop["segment_starts"] as? JsonArray ?: return emptyList()
        if (refs.size !in 1..32) return emptyList()
        val cards = lesson.cards
        val starts = mutableListOf<Int>()
        for (entry in refs) {
            val ref = (entry as? JsonPrimitive)?.contentOrNull() ?: return emptyList()
            if (!ref.startsWith("lesson:${lesson.level}:${lesson.order}:section:")) return emptyList()
            val index = cards.indexOfFirst { it.materialRef == ref }
            if (index <= (starts.lastOrNull() ?: 0)) return emptyList()
            starts.add(index)
        }
        return starts
    }

    private val ITEM_ID = Regex("^[a-zA-Z0-9_.:-]{1,120}$")
    private val PROBE_ID = Regex("^[a-z0-9_]+(\\.[a-z0-9_]+)*\\.probe\\.[0-9]{1,4}$")
    private val PROBE_PURPOSES = setOf("probe_immediate", "probe_delayed")

    /**
     * The server's single planned scene/mission (task 3.4). Only an item whose
     * anchor card is still in the planned lesson is kept; anything else is the
     * lesson as served, never a guess about where the item should go. An item
     * placed after the common probe (4.1) names the probe, and is kept only
     * when that probe is.
     */
    internal fun learningLoop(
        element: JsonElement?,
        lesson: Lesson,
        probe: LearningLoopPlanItem? = learningLoopProbe(element, lesson),
    ): LearningLoopPlanItem? {
        val loop = element as? JsonObject ?: return null
        val item = (loop["items"] as? JsonArray)?.firstOrNull() as? JsonObject ?: return null
        val itemId = (item["item_id"] as? JsonPrimitive)?.contentOrNull().orEmpty()
        val family = (item["family"] as? JsonPrimitive)?.contentOrNull()
        val anchor = ((loop["anchor"] as? JsonObject)?.get("after_ref") as? JsonPrimitive)?.contentOrNull()
        if (!ITEM_ID.matches(itemId) || family !in setOf("scene", "mission") || anchor.isNullOrBlank()) return null
        val placed = if (anchor.startsWith("probe:")) probe?.ref == anchor else lesson.cards.any { it.materialRef == anchor }
        if (!placed) return null
        return LearningLoopPlanItem(itemId = itemId, family = family!!, anchorRef = anchor)
    }

    /**
     * The common probe (task 4.1): identity and place only, the same in both
     * arms. Its key, prompt and options come later from its own receipt.
     */
    internal fun learningLoopProbe(element: JsonElement?, lesson: Lesson): LearningLoopPlanItem? {
        val probe = (element as? JsonObject)?.get("probe") as? JsonObject ?: return null
        val itemId = (probe["item_id"] as? JsonPrimitive)?.contentOrNull().orEmpty()
        val purpose = (probe["purpose"] as? JsonPrimitive)?.contentOrNull()
        val level = (probe["level"] as? JsonPrimitive)?.contentOrNull().orEmpty()
        val order = (probe["lesson_order"] as? JsonPrimitive)?.takeIf { !it.isString }?.content?.toIntOrNull()
        val ref = (probe["ref"] as? JsonPrimitive)?.contentOrNull()
        val anchor = ((probe["anchor"] as? JsonObject)?.get("after_ref") as? JsonPrimitive)?.contentOrNull()
        if (itemId.length > 114 || !PROBE_ID.matches(itemId) || purpose !in PROBE_PURPOSES) return null
        if (level.isBlank() || order == null || order !in 1..999 || ref != "probe:$itemId") return null
        if (anchor.isNullOrBlank() || lesson.cards.none { it.materialRef == anchor }) return null
        return LearningLoopPlanItem(
            itemId = itemId,
            family = "probe",
            anchorRef = anchor,
            probePurpose = purpose,
            level = level,
            lessonOrder = order,
        )
    }

    private fun words(
        element: JsonElement?,
        language: AppLanguage,
        isDrawable: (String) -> Boolean,
    ): List<PictureWord> {
        val seen = mutableSetOf<String>()
        return (element as? JsonArray).orEmpty().mapNotNull { item ->
            val word = item as? JsonObject ?: return@mapNotNull null
            val hanzi = (word["zh"] as? JsonPrimitive)?.contentOrNull()?.trim().orEmpty()
            val image = (word["image"] as? JsonPrimitive)?.contentOrNull()?.trim().orEmpty()
            if (hanzi.isEmpty() || image.isEmpty() || !seen.add(hanzi)) return@mapNotNull null
            if (!runCatching { isDrawable(image) }.getOrDefault(false)) return@mapNotNull null
            val meaning = word["meaning"] as? JsonObject
            PictureWord(
                hanzi = hanzi,
                pinyin = (word["pinyin"] as? JsonPrimitive)?.contentOrNull().orEmpty(),
                meaning = meaning?.let { pick(it, language) }.orEmpty(),
                image = image,
            )
        }.take(MAX_WORDS)
    }

    private fun pick(meaning: JsonObject, language: AppLanguage): String {
        fun text(code: String) = (meaning[code] as? JsonPrimitive)?.contentOrNull()?.takeIf { it.isNotBlank() }
        // Same fallback as LessonParser: learner language, then default, then Uzbek.
        return text(language.backendCode)
            ?: text(AppLanguage.DEFAULT.backendCode)
            ?: text(AppLanguage.UZBEK.backendCode)
            ?: ""
    }

    private fun JsonObject.int(key: String): Int? = (this[key] as? JsonPrimitive)?.intOrNull

    private fun JsonPrimitive.contentOrNull(): String? = if (isString) content else null
}
