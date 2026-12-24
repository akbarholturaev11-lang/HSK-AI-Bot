package com.pomp.hskai.domain.model

/**
 * A parsed Course v3 mini-lesson.
 *
 * Card content is already resolved to the learner's language; the renderer
 * never has to know about the `{uz, ru, tj}` payload shape.
 */
data class Lesson(
    val level: String,
    val order: Int,
    val sourceLesson: Int,
    val part: Int,
    val partCount: Int,
    val isCheckpoint: Boolean,
    val title: String,
    val subtitle: String,
    val sections: List<LessonSection>,
    /** Learning Loop (3.4): at most one server-planned scene/mission after its anchor card. */
    val learningLoop: LearningLoopPlanItem? = null,
    /** Learning Loop (4.1): the common probe both arms get, after its teaching card. */
    val learningLoopProbe: LearningLoopPlanItem? = null,
    /** Local deck offsets after the first group. Never course-map positions. */
    val segmentStarts: List<Int> = emptyList(),
    /** Cards to draw, type or assemble, by the `material_ref` of the card each stands in for. */
    val writing: Map<String, StandInTask> = emptyMap(),
) {
    val cards: List<LessonCard> get() = sections.flatMap { it.cards }

    /** Cards that have a right answer and therefore count toward accuracy. */
    val gradedCards: List<LessonCard> get() = cards.filter { it.isGraded }
}

/**
 * What the learner draws, types or puts together in the place of an ordinary
 * card (openspec/changes/course-lesson-formats). It comes with the lesson plan;
 * a lesson opened from the phone's own copy has none and shows its ordinary
 * cards.
 */
sealed interface StandInTask

/** A new word for the phone's own pinyin keyboard. Never graded. */
data class TypingTask(val hanzi: String, val pinyin: String) : StandInTask

/** A listening card answered with syllables, and graded as that card. */
data class BlocksTask(
    val hanzi: String,
    /** The characters in the order they are said. */
    val answer: List<String>,
    val blocks: List<HanziBlock>,
) : StandInTask

data class HanziBlock(val hanzi: String, val pinyin: String)

/** A character to draw, with its strokes. Never graded, like the picture deck. */
data class WritingTask(
    /** `false`: follow every stroke; `true`: add the strokes that are missing. */
    val recall: Boolean,
    /** The one character of [hanzi] that is drawn. */
    val char: String,
    val hanzi: String,
    val pinyin: String,
    /** In the learner's language. */
    val meaning: String,
    /** Strokes that are already there when the card opens. */
    val given: Int,
    val outlines: List<String>,
    /** The centre line of each stroke as x, y pairs on hanzi-writer's grid. */
    val medians: List<List<Pair<Float, Float>>>,
) : StandInTask

data class LessonSection(
    /** Server-assigned, used to build `material_ref`. */
    val sectionNo: Int,
    val title: String,
    /** `practice`, `dialog`, `retention_review`, … There is no `type` field. */
    val purpose: String,
    val cards: List<LessonCard>,
)

sealed interface LessonCard {
    /**
     * `lesson:<level>:<order>:section:<section_no>:card:<1-based index>`.
     *
     * The only thing the client reports about a mistake. The server rebuilds
     * the prompt, the options and the right answer from this reference, so a
     * tampered client cannot forge material.
     */
    val materialRef: String

    /** Whether a wrong choice here should be recorded as a mistake. */
    val isGraded: Boolean get() = false
}

/** Which stimulus a multiple-choice card presents. */
enum class ChoiceKind {
    MEANING,
    TRANSLATION,
    HANZI,
    PINYIN,
    QUICK_QUIZ,
    GAP_FILL,
    LISTENING,
    DIALOG_CLOZE,
}

data class DialogLine(
    val speaker: String,
    val text: String,
    val isBlank: Boolean,
)

/**
 * Every multiple-choice card. They grade identically and differ only in what
 * they show above the options, so the difference is [kind] plus the optional
 * stimulus fields rather than eight near-identical classes.
 */
data class ChoiceCard(
    override val materialRef: String,
    val kind: ChoiceKind,
    val title: String,
    val prompt: String,
    val options: List<String>,
    val correctIndex: Int,
    val explanation: String,
    /** `gap_fill`: the sentence containing `____`. */
    val sentence: String? = null,
    /** `listening_choice`: the phrase to speak, and its pinyin. */
    val audioText: String? = null,
    val audioPinyin: String? = null,
    /** `dialog_cloze`: the dialogue with one line left blank. */
    val lines: List<DialogLine> = emptyList(),
    /** Retention review deck: `previous` or `current`. */
    val reviewOrigin: String? = null,
) : LessonCard {
    override val isGraded: Boolean get() = true

    val isReviewCard: Boolean get() = reviewOrigin != null

    /** Two options may read the same («давидан» for 跑 and 跑步); either is right, as on the server. */
    fun isCorrect(selectedIndex: Int): Boolean = selectedIndex == correctIndex ||
        options.getOrNull(selectedIndex).let { it != null && it == options.getOrNull(correctIndex) }

    /** The option to mark as right once answered: the learner's own when it is right. */
    fun rightIndex(selectedIndex: Int?): Int =
        selectedIndex?.takeIf(::isCorrect) ?: correctIndex
}

/** A new word being introduced. Celebration card, not a question. */
data class NewWordCard(
    override val materialRef: String,
    val number: Int,
    val hanzi: String,
    val pinyin: String,
    val partOfSpeech: String,
    val meaning: String,
) : LessonCard

data class GrammarExample(
    val hanzi: String,
    val pinyin: String,
    val translation: String,
)

data class GrammarCard(
    override val materialRef: String,
    val number: Int,
    val title: String,
    val titleZh: String,
    val rule: String,
    val examples: List<GrammarExample>,
) : LessonCard

/**
 * Speak-after-the-teacher card.
 *
 * Never graded and always skippable: the existing course deliberately does not
 * let pronunciation soft-lock a learner who cannot speak right now.
 */
data class PronunciationCard(
    override val materialRef: String,
    val phrase: String,
    val pinyin: String,
    val translation: String,
) : LessonCard

/** A word the learner has already met, asked for through its picture (UIUX-008). */
data class PictureWord(
    val hanzi: String,
    val pinyin: String,
    /** In the learner's language. */
    val meaning: String,
    /** One emoji that unambiguously means this word. */
    val image: String,
)

/**
 * Picture pronunciation review: one lesson step that holds up to ten words
 * learned in earlier parts, shown as a stacked deck.
 *
 * Never graded, like [PronunciationCard]: hearts, accuracy and mistakes do not
 * move. Each try is scored by the server's existing pronunciation endpoint.
 * The answer (hanzi, pinyin, meaning) is drawn only after a scored try.
 */
data class PictureReviewCard(
    override val materialRef: String,
    val words: List<PictureWord>,
) : LessonCard

data class MatchPairsCard(
    override val materialRef: String,
    /** Hanzi to meaning, already localized. */
    val pairs: List<Pair<String, String>>,
    val explanation: String,
) : LessonCard {
    override val isGraded: Boolean get() = true

    /** 星期日 and 星期天 both mean «yakshanba»: either cell is right for either word. */
    fun isPair(left: Int, right: Int): Boolean =
        left == right || pairs.getOrNull(left).let { it != null && it.second == pairs.getOrNull(right)?.second }
}

/** Build the Chinese sentence from Hanzi tiles. */
data class SentenceBuilderCard(
    override val materialRef: String,
    /** The meaning to express, in the learner's language. */
    val promptSentence: String,
    val tokens: List<String>,
    val answerTokens: List<String>,
    val explanation: String,
) : LessonCard {
    override val isGraded: Boolean get() = true

    fun isCorrect(built: List<String>): Boolean = built == answerTokens
}

/** Hear the Chinese, build the translation from native-language tiles. */
data class ReverseBuilderCard(
    override val materialRef: String,
    val hanzi: String,
    val pinyin: String,
    val translation: String,
    val tokens: List<String>,
    val answerTokens: List<String>,
    val explanation: String,
) : LessonCard {
    override val isGraded: Boolean get() = true

    fun isCorrect(built: List<String>): Boolean = built == answerTokens
}

/**
 * A card type this build does not know how to render.
 *
 * It is shown as a recoverable "not supported" state and is never graded, so
 * new server-side content can never be silently skipped or auto-marked
 * correct by an older client.
 */
data class UnsupportedCard(
    override val materialRef: String,
    val rawType: String,
) : LessonCard


/**
 * One planned Learning Loop item. It is not a lesson card: it never enters the
 * card list, score, hearts, XP or resume index, and its question comes from a
 * private receipt issued only when [anchorRef]'s card is on screen.
 */
data class LearningLoopPlanItem(
    val itemId: String,
    /**
     * `scene` (formative, key exposed), `mission` (key private until the
     * verdict) or `probe` (common measurement in both arms, key private).
     */
    val family: String,
    /** A lesson card's material ref, or `probe:<id>` for a treatment that follows the probe. */
    val anchorRef: String,
    /** A probe's own purpose, `probe_immediate` or `probe_delayed`. */
    val probePurpose: String? = null,
    /** The part a probe measures; a delayed probe names an earlier part. */
    val level: String? = null,
    val lessonOrder: Int? = null,
) {
    val purpose: String
        get() = probePurpose ?: if (family == "scene") "formative" else "mission"
    val isProbe: Boolean get() = family == "probe"

    /** The place a treatment names when it follows this probe. */
    val ref: String get() = "probe:$itemId"
}
