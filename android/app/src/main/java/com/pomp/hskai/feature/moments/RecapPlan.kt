package com.pomp.hskai.feature.moments

import com.pomp.hskai.data.api.CourseMomentDto

/**
 * ALR-20/30: the month's recap as story cards, decided the way
 * `app/static/course_v3_data/course-moments.js` (`storyCards`) decides them
 * for the Telegram Mini App and the iPhone PWA.
 *
 * Owner 2026-12-15: a recap from the 25th to the end of every month but
 * December (December has the year in review); the weekly recap is retired.
 * The facts come with the course home's moment and badge (`course_recap`);
 * a zero is left out, a one-day streak is no streak card, and nothing is
 * estimated on the device.
 */
internal object RecapPlan {
    private val KEY = Regex("""^month:\d{4}-(\d{2})$""")
    private val YEAR_KEY = Regex("""^year:(\d{4})$""")
    private val DAY = Regex("""^\d{4}-\d{2}-\d{2}$""")

    /** The web module's `validRecap()`. */
    fun valid(moment: CourseMomentDto?): Boolean {
        if (moment == null || moment.kind != "recap" || !KEY.matches(moment.key)) return false
        if (moment.period != "month") return false
        return DAY.matches(moment.start.orEmpty()) && DAY.matches(moment.end.orEmpty())
    }

    /** The recap that opens by itself, once. */
    fun offered(moment: CourseMomentDto?, handled: Set<String> = MomentLedger.keys()): CourseMomentDto? =
        moment?.takeIf { valid(it) && it.key !in handled }

    /** The course map badge (`recap_badge`): the year in review or the month's recap. */
    fun badge(moment: CourseMomentDto?): CourseMomentDto? = moment?.takeIf {
        valid(it) || (it.kind == "year" && YEAR_KEY.matches(it.key))
    }

    /** The month's index, 0 for January. */
    fun month(moment: CourseMomentDto): Int =
        (moment.start.orEmpty().split("-").getOrNull(1)?.toIntOrNull() ?: 1).coerceIn(1, 12) - 1

    /** The year a badge or a recap belongs to. */
    fun year(moment: CourseMomentDto): Int =
        YEAR_KEY.find(moment.key)?.groupValues?.get(1)?.toIntOrNull()
            ?: moment.start.orEmpty().take(4).toIntOrNull() ?: 0

    /** Intro, the non-zero facts and the share card. */
    fun cards(moment: CourseMomentDto): List<YearStory> {
        if (!valid(moment)) return emptyList()
        return listOf(YearStory(YearCard.INTRO)) + facts(moment) + YearStory(YearCard.SHARE)
    }

    /** The share card's tiles: the first four facts shown, never the streak. */
    fun tiles(moment: CourseMomentDto): List<YearStory> = facts(moment).filter { it.card != YearCard.STREAK }.take(4)

    private fun facts(moment: CourseMomentDto): List<YearStory> = listOf(
        YearCard.DAYS to moment.days,
        YearCard.LESSONS to moment.lessons,
        YearCard.XP to moment.xp,
        YearCard.WORDS to moment.words,
        YearCard.STREAK to moment.longestStreak,
    ).filter { it.second > 0 && (it.first != YearCard.STREAK || it.second >= 2) }
        .map { YearStory(it.first, number = it.second) }
}
