package com.pomp.hskai.feature.lesson

import com.pomp.hskai.data.api.CourseGamificationDto

/**
 * ALR-21: the short beat on the lesson result when this lesson took today's XP
 * to the daily goal. It shows only the server's numbers, and nothing for a
 * duplicate completion or a broken payload. The server reports the crossing
 * once a day, so the beat comes at most once a day too.
 */
internal object DailyGoalBeat {
    /** `xp / goal XP`, or null when there is nothing real to show. */
    fun figures(gamification: CourseGamificationDto, duplicate: Boolean): String? {
        if (duplicate || gamification.duplicate) return null
        val beat = gamification.dailyGoalReached ?: return null
        if (beat.goal <= 0 || beat.xp < beat.goal) return null
        return "${beat.xp} / ${beat.goal} XP"
    }
}
