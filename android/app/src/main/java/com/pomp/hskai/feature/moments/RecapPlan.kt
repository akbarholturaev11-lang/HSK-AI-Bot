package com.pomp.hskai.feature.moments

import com.pomp.hskai.data.api.CourseMomentDto

/**
 * ALR-20: the week's and the month's recap as story cards, decided the way
 * `app/static/course_v3_data/course-moments.js` (`recapCards`) decides them
 * for the Telegram Mini App and the iPhone PWA.
 *
 * The facts come with the course home's moment (`course_recap.home_moment`);
 * a zero is left out, a one-day streak is no streak card, and nothing is
 * estimated on the device. The cards reuse the year in review's.
 */
internal object RecapPlan {
    private val KEY = Regex("""^(week:\d{4}-\d{2}-\d{2}|month:\d{4}-\d{2})$""")
    private val DAY = Regex("""^\d{4}-\d{2}-\d{2}$""")

    /** The web module's `validRecap()`. */
    fun valid(moment: CourseMomentDto?): Boolean {
        if (moment == null || moment.kind != "recap" || !KEY.matches(moment.key)) return false
        val period = moment.period
        if ((period != "week" && period != "month") || !moment.key.startsWith("$period:")) return false
        return DAY.matches(moment.start.orEmpty()) && DAY.matches(moment.end.orEmpty())
    }

    /** The recap the course home offers, once. */
    fun offered(moment: CourseMomentDto?, handled: Set<String> = MomentLedger.keys()): CourseMomentDto? =
        moment?.takeIf { valid(it) && it.key !in handled }

    /** «07.12–13.12» for a week, «11.2026» for a month, as on the web. */
    fun label(moment: CourseMomentDto): String {
        val a = moment.start.orEmpty().split("-")
        val b = moment.end.orEmpty().split("-")
        return if (moment.period == "month") "${a[1]}.${a[0]}" else "${a[2]}.${a[1]}–${b[2]}.${b[1]}"
    }

    /** Intro, the non-zero facts and the share card. */
    fun cards(moment: CourseMomentDto): List<YearStory> {
        if (!valid(moment)) return emptyList()
        val cards = mutableListOf(YearStory(YearCard.INTRO, text = label(moment)))
        cards += facts(moment)
        cards += YearStory(YearCard.SHARE)
        return cards
    }

    /** The share card's tiles: the first four facts shown. */
    fun tiles(moment: CourseMomentDto): List<YearStory> = facts(moment).take(4)

    private fun facts(moment: CourseMomentDto): List<YearStory> = listOf(
        YearCard.DAYS to moment.days,
        YearCard.LESSONS to moment.lessons,
        YearCard.XP to moment.xp,
        YearCard.WORDS to moment.words,
        YearCard.STREAK to moment.longestStreak,
    ).filter { it.second > 0 && (it.first != YearCard.STREAK || it.second >= 2) }
        .map { YearStory(it.first, number = it.second) }
}
