package com.pomp.hskai.data.repository

import com.pomp.hskai.data.api.MistakeReviewQuestionDto

/** The verdict shown at once for an answer graded on the phone. */
data class LocalVerdict(
    val correct: Boolean,
    /** -1 for a built sentence. */
    val correctIndex: Int,
    val correctAnswer: String,
    val explanation: String,
)

/**
 * NXT-001 3.7 (design decision 15): the in-lesson personal review and the
 * Mistakes review grade an answer on the phone, from the question's `key`,
 * with the server's exact rule (`mistake_drill_factory.grading_key` and the two
 * server graders). The server still re-grades every recorded answer against
 * its own snapshot and awards nothing from this verdict.
 *
 * Null means "this phone cannot grade it": no key (an older server, or a
 * question the server keeps to itself), or an answer the server would reject.
 * The caller then waits for the server, as before.
 *
 * The same rule is the PWA's `localGrade`; `LocalGradingParityTest` checks this
 * one against verdicts the server itself recorded for every drill format.
 */
object LocalGrading {
    // Python's `\s` (and the PWA's copy of it): the separators `str.isspace` knows.
    private val SPACE = Regex("[\\t-\\r\\u001c-\\u0020\\u0085\\u00a0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]+")
    private const val TOKEN_LIMIT = 200
    private const val TOKENS_MAX = 30

    fun grade(question: MistakeReviewQuestionDto, selectedIndex: Int?, selectedTokens: List<String>?): LocalVerdict? {
        val key = question.key ?: return null
        val expected = key.answerTokens
        if (expected != null) {
            val answer = selectedTokens ?: return null
            if (selectedIndex != null || answer.isEmpty() || question.tokens.isEmpty()) return null
            val selected = answer.take(TOKENS_MAX).map(::token)
            val shown = question.tokens.take(TOKENS_MAX).map(::token)
            val wanted = expected.take(TOKENS_MAX).map(::token)
            if (selected.any { it.isEmpty() } || selected.size != shown.size || selected.sorted() != shown.sorted()) {
                return null
            }
            return LocalVerdict(
                correct = selected == wanted,
                correctIndex = -1,
                correctAnswer = key.correctAnswer,
                explanation = key.explanation,
            )
        }
        val index = selectedIndex ?: return null
        val correct = key.answerIndex ?: return null
        val count = question.options.size
        if (selectedTokens != null || index !in 0 until count || correct !in 0 until count) return null
        return LocalVerdict(
            correct = index == correct,
            correctIndex = correct,
            correctAnswer = key.correctAnswer,
            explanation = key.explanation,
        )
    }

    /** The server's `re.sub(r"\s+", " ", value).strip()[:200]`, in code points. */
    internal fun token(value: String): String {
        val text = SPACE.replace(value, " ").removePrefix(" ").removeSuffix(" ")
        val points = text.codePointCount(0, text.length)
        return if (points <= TOKEN_LIMIT) text else text.substring(0, text.offsetByCodePoints(0, TOKEN_LIMIT))
    }
}
