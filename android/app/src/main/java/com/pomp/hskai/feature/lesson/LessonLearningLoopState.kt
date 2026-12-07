package com.pomp.hskai.feature.lesson

import com.pomp.hskai.data.api.LoopReceiptDto
import com.pomp.hskai.data.api.LoopTurnDto
import com.pomp.hskai.data.api.MistakeReviewKeyDto
import com.pomp.hskai.data.api.MistakeReviewQuestionDto
import com.pomp.hskai.data.repository.LocalGrading
import com.pomp.hskai.data.repository.LocalVerdict

/**
 * A Learning Loop scene or mission on screen (task 3.4), the native twin of
 * the Mini App's `Loop.card`.
 *
 * Like the personal review it stands in front of the base card and has its own
 * answer and Continue. Nothing here moves the lesson's index, score, hearts,
 * answer streak, resume or completion.
 */
data class LearningLoopCardState(
    val receipt: LoopReceiptDto,
    val family: String,
    val purpose: String,
    /** Waiting for the server's verdict (a mission, or a scene the phone could not grade). */
    val checking: Boolean = false,
    val selectedIndex: Int? = null,
    val selectedTokens: List<String>? = null,
    /** The verdict once known; null while open, checking or unchecked. */
    val correct: Boolean? = null,
    val correctIndex: Int? = null,
    /** The answer could not be checked this time; the lesson goes on. */
    val unchecked: Boolean = false,
    /** The model line that fills the gap, once disclosed. */
    val model: LoopTurnDto? = null,
    /** The model came from the server and has its own role-voice clip. */
    val modelVoiced: Boolean = false,
    /** The rest of the talk, disclosed only after the first accepted answer. */
    val continuation: List<LoopTurnDto> = emptyList(),
) {
    val isScene: Boolean get() = family == FAMILY_SCENE

    /** The common probe (4.1): a plain word question, the same in both arms. */
    val isProbe: Boolean get() = family == FAMILY_PROBE
    val answered: Boolean get() = correct != null || unchecked
    val locked: Boolean get() = checking || answered || selectedIndex != null || selectedTokens != null
    val learnerSpeaker: String get() = if (receipt.presentation?.learnerSpeaker == "A") "A" else "B"

    /** The opening talk: at most five lines, as the Mini App shows. */
    val turns: List<LoopTurnDto> get() = receipt.presentation?.turns.orEmpty().take(MAX_TURNS)

    /** The partner's last opening line, which speaks by itself; -1 when there is none. */
    val lastPartnerTurn: Int get() = turns.indexOfLast { it.speaker != learnerSpeaker }

    companion object {
        const val FAMILY_SCENE = "scene"
        const val FAMILY_MISSION = "mission"
        const val FAMILY_PROBE = "probe"
        val PROBE_PURPOSES = setOf("probe_immediate", "probe_delayed")
        const val MAX_TURNS = 5
        const val MAX_CONTINUATION = 4
    }
}

/**
 * The receipt this client can draw: the family and purpose it asked for, a
 * scene with its key exposed and a mission without, and a question it has a
 * control for. Anything else keeps the lesson as planned.
 */
internal fun LoopReceiptDto.isDrawableFor(family: String, purpose: String): Boolean {
    if (family == LearningLoopCardState.FAMILY_PROBE) {
        // A probe carries no scene, no key and no hint: the word and its options.
        val options = question.options ?: return false
        return this.purpose == purpose && purpose in LearningLoopCardState.PROBE_PURPOSES && !keyExposed &&
            presentation == null && question.prompt.isNotBlank() && options.size in 2..8 &&
            question.tokens == null && question.answerIndex == null && question.answerTokens == null
    }
    val presentation = presentation ?: return false
    if (presentation.family != family || this.purpose != purpose) return false
    val scene = family == LearningLoopCardState.FAMILY_SCENE
    if (scene) {
        if (!keyExposed || presentation.turns.isEmpty()) return false
        if (question.answerTokens == null && question.answerIndex == null) return false
    } else if (keyExposed) {
        return false
    }
    val tokens = question.tokens
    if (tokens != null) return tokens.size in 2..30
    val options = question.options ?: return false
    return options.size in 2..8
}

/**
 * A scene's verdict on the phone, with the same rule the personal review uses
 * (NXT-001 3.7). Null for a mission, whose key stays on the server until its
 * verdict, and for an answer the server would reject.
 */
internal fun LearningLoopCardState.localVerdict(selectedIndex: Int?, selectedTokens: List<String>?): LocalVerdict? {
    if (!isScene || !receipt.keyExposed) return null
    val question = receipt.question
    val tokens = question.answerTokens
    val options = question.options.orEmpty()
    val correctAnswer = when {
        tokens != null -> tokens.joinToString("")
        else -> question.answerIndex?.let(options::getOrNull).orEmpty()
    }
    val review = MistakeReviewQuestionDto(
        options = options,
        tokens = question.tokens.orEmpty(),
        key = MistakeReviewKeyDto(
            answerIndex = question.answerIndex,
            answerTokens = tokens,
            correctAnswer = correctAnswer,
        ),
    )
    return LocalGrading.grade(review, selectedIndex, selectedTokens)
}
