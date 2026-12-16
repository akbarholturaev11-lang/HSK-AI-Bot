package com.pomp.hskai.feature.moments

import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.YearReviewDto

/**
 * ALR-19/30: the year in review's story cards, decided the way
 * `app/static/course_v3_data/course-moments.js` (`storyCards`) decides them for
 * the Telegram Mini App and the iPhone PWA.
 *
 * Every number is the server's (`course_year_review.build`); a card whose
 * value is zero is left out, a one-day streak is no streak card, the reveal
 * comes only before a persona, and nothing is estimated on the device.
 */
internal enum class YearCard(val wire: String) {
    INTRO("intro"), DAYS("days"), LESSONS("lessons"), XP("xp"), WORDS("words"), STREAK("streak"),
    LEVEL("level"), REVEAL("reveal"), PERSONA("persona"), SHARE("share"),
}

/** One story card: [number] for a fact card, [text] for the level label or the persona key. */
internal data class YearStory(val card: YearCard, val number: Int = 0, val text: String? = null)

internal object YearReviewPlan {
    private val KEY = Regex("""^year:(\d{4})$""")
    val PERSONAS = setOf("lessons", "practice", "voice", "streak")

    /** The web module's `validYear()`: the key the course home opens by itself, once. */
    fun offered(moment: CourseMomentDto?, handled: Set<String> = MomentLedger.keys()): String? =
        moment?.takeIf { it.kind == "year" && KEY.matches(it.key) && it.key !in handled }?.key

    /** Intro, the non-zero facts, the level, the reveal and persona, and the share card. */
    fun cards(review: YearReviewDto): List<YearStory> {
        if (review.year <= 0 || !KEY.matches(review.key)) return emptyList()
        val cards = mutableListOf(YearStory(YearCard.INTRO, number = review.year))
        cards += facts(review)
        review.level?.trim()?.takeIf { it.isNotEmpty() }?.let { cards += YearStory(YearCard.LEVEL, text = it) }
        review.persona?.takeIf { it in PERSONAS }?.let {
            cards += YearStory(YearCard.REVEAL)
            cards += YearStory(YearCard.PERSONA, text = it)
        }
        cards += YearStory(YearCard.SHARE)
        return cards
    }

    /** The four tiles of the share card: the first four non-zero facts, never the streak. */
    fun tiles(review: YearReviewDto): List<YearStory> = facts(review).filter { it.card != YearCard.STREAK }.take(4)

    private fun facts(review: YearReviewDto): List<YearStory> = listOf(
        YearCard.DAYS to review.days,
        YearCard.LESSONS to review.lessons,
        YearCard.XP to review.xp,
        YearCard.WORDS to review.words,
        YearCard.STREAK to review.longestStreak,
    ).filter { it.second > 0 && (it.first != YearCard.STREAK || it.second >= 2) }
        .map { YearStory(it.first, number = it.second) }
}
