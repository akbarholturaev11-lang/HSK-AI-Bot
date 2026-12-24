package com.pomp.hskai.widget

import android.content.Context
import com.pomp.hskai.R

/**
 * Android adapter for the neutral home presence keys.
 *
 * Explicit tables instead of `getIdentifier`, so resource shrinking keeps
 * every drawing and line, and an unknown key fails a unit test instead of
 * showing an empty card. `HomePresenceResourcesTest` proves every catalog key
 * has an entry.
 */
object HomePresenceResources {
    val POSES: Map<String, Int> = mapOf(
        "idle" to R.drawable.panda_pose_idle,
        "complete" to R.drawable.panda_pose_complete,
        "trophy" to R.drawable.panda_pose_trophy,
        "gift" to R.drawable.panda_pose_gift,
        "fist" to R.drawable.panda_pose_fist,
        "surprise" to R.drawable.panda_pose_surprise,
        "laugh" to R.drawable.panda_pose_laugh,
        "worried" to R.drawable.panda_pose_worried,
        "wave" to R.drawable.panda_pose_wave,
        "point" to R.drawable.panda_pose_point,
        "read" to R.drawable.panda_pose_read,
        "write" to R.drawable.panda_pose_write,
        "think" to R.drawable.panda_pose_think,
        "cheer" to R.drawable.panda_pose_cheer,
        "hug" to R.drawable.panda_pose_hug,
        "clock" to R.drawable.panda_pose_clock,
        "bored" to R.drawable.panda_pose_bored,
        "keep" to R.drawable.panda_pose_keep,
        "alarm" to R.drawable.panda_pose_alarm,
        "protect" to R.drawable.panda_pose_protect,
        "hourglass" to R.drawable.panda_pose_hourglass,
        "plead" to R.drawable.panda_pose_plead,
        "iced" to R.drawable.panda_pose_iced,
        "mend" to R.drawable.panda_pose_mend,
        "sad" to R.drawable.panda_pose_sad,
        "sleep" to R.drawable.panda_pose_sleep,
        "tea" to R.drawable.panda_pose_tea,
        "rain" to R.drawable.panda_pose_rain,
        "knock" to R.drawable.panda_pose_knock,
        "spyglass" to R.drawable.panda_pose_spyglass,
        "peek" to R.drawable.panda_pose_peek,
        "last_hour" to R.drawable.streak_panda_last_hour,
    )

    /** The square widget's palette; six gradients have a deeper copy for small text and one a lighter copy for the panda's ears. */
    val BACKGROUNDS: Map<String, Int> = mapOf(
        "early" to R.drawable.presence_bg_early,
        "ready" to R.drawable.presence_bg_ready,
        "waiting" to R.drawable.presence_bg_waiting,
        "evening" to R.drawable.presence_bg_evening,
        "late" to R.drawable.presence_bg_late,
        "critical" to R.drawable.widget_bg_critical,
        "complete" to R.drawable.widget_bg_complete,
        "sleep" to R.drawable.widget_bg_sleep,
        "away" to R.drawable.presence_bg_away,
        "desert" to R.drawable.presence_bg_desert,
        "last_hour" to R.drawable.presence_bg_last_hour,
    )

    val FLAMES: Map<String, Int> = mapOf(
        "lit" to R.drawable.widget_streak_flame,
        "calm" to R.drawable.widget_streak_flame_calm,
        "risk" to R.drawable.widget_streak_flame_risk,
        "frozen" to R.drawable.presence_flame_frozen,
    )

    val BADGES: Map<String, Int> = mapOf("snow" to R.drawable.presence_snow)

    /** The 2x1 card is covered whole, so its layer leaves the line of text free. */
    val SMALL_BADGES: Map<String, Int> = mapOf("snow" to R.drawable.presence_snow_small)

    /**
     * Calendar mark; today's secured day is the bright one, and [background]
     * only picks a darker studied dot on the light "complete" card and a darker
     * open one on the last hour's dark red.
     */
    fun day(kind: String, today: Boolean, background: String = ""): Int = when (kind) {
        "studied" -> when {
            today -> R.drawable.presence_day_today_done
            background == "complete" -> R.drawable.presence_day_studied_warm
            else -> R.drawable.presence_day_studied
        }
        "freeze" -> R.drawable.presence_day_freeze
        "repair" -> R.drawable.presence_day_repair
        else -> if (background == "last_hour") R.drawable.presence_day_none_night else R.drawable.presence_day_none
    }

    val LINES: Map<String, Int> = mapOf(
        "widget_unlinked" to R.string.widget_unlinked,
        "widget_stale" to R.string.widget_stale,
        "widget_foundation" to R.string.widget_foundation,
        "widget_duo_ready" to R.string.widget_duo_ready,
        "widget_duo_lets_practice" to R.string.widget_duo_lets_practice,
        "widget_duo_three_minutes" to R.string.widget_duo_three_minutes,
        "widget_duo_streak_broken" to R.string.widget_duo_streak_broken,
        "widget_duo_practice_time" to R.string.widget_duo_practice_time,
        "widget_duo_time_practice" to R.string.widget_duo_time_practice,
        "widget_duo_practice_now" to R.string.widget_duo_practice_now,
        "widget_duo_save_streak" to R.string.widget_duo_save_streak,
        "widget_duo_getting_late" to R.string.widget_duo_getting_late,
        "widget_duo_dont_break" to R.string.widget_duo_dont_break,
        "widget_duo_last_chance" to R.string.widget_duo_last_chance,
        "widget_duo_please_practice" to R.string.widget_duo_please_practice,
        "widget_duo_great_job" to R.string.widget_duo_great_job,
        "widget_duo_done_today" to R.string.widget_duo_done_today,
        "widget_duo_streak_safe" to R.string.widget_duo_streak_safe,
        "widget_duo_see_tomorrow" to R.string.widget_duo_see_tomorrow,
        "widget_duo_new_user" to R.string.widget_duo_new_user,
        "widget_duo_comeback" to R.string.widget_duo_comeback,
        "widget_duo_milestone" to R.string.widget_duo_milestone,
        "presence_line_hanzi_waiting" to R.string.presence_line_hanzi_waiting,
        "presence_line_one_word" to R.string.presence_line_one_word,
        "presence_line_fresh_start" to R.string.presence_line_fresh_start,
        "presence_line_repair" to R.string.presence_line_repair,
        "moments_line_freeze" to R.string.moments_line_freeze,
        "presence_line_resume" to R.string.presence_line_resume,
        "presence_line_wake_panda" to R.string.presence_line_wake_panda,
        "presence_line_tea_ready" to R.string.presence_line_tea_ready,
        "presence_line_waiting_in_rain" to R.string.presence_line_waiting_in_rain,
        "presence_line_knock" to R.string.presence_line_knock,
        "presence_line_looking_for_you" to R.string.presence_line_looking_for_you,
        "presence_line_still_here" to R.string.presence_line_still_here,
        "presence_line_frozen_short" to R.string.presence_line_frozen_short,
        "presence_line_first_day_short" to R.string.presence_line_first_day_short,
        "streak_countdown_line" to R.string.streak_countdown_line,
    )

    val PLURALS: Map<String, Int> = mapOf("presence_streak_days" to R.plurals.presence_streak_days)

    fun text(context: Context, text: PresenceText): String {
        val args = text.args.toTypedArray<Any>()
        text.quantity?.let { quantity ->
            val plural = PLURALS[text.key] ?: return ""
            return context.resources.getQuantityString(plural, quantity, quantity)
        }
        val id = LINES[text.key] ?: return ""
        return if (args.isEmpty()) context.getString(id) else context.getString(id, *args)
    }

    /** Monday-first two-letter names; [weekday] is ISO (1 = Monday). */
    fun weekday(context: Context, weekday: Int): String =
        context.resources.getStringArray(R.array.presence_weekdays).getOrElse(weekday - 1) { "" }

    fun dayDescription(context: Context, day: PresenceDay): String {
        val name = weekday(context, day.weekday)
        return when {
            day.kind == "studied" -> context.getString(R.string.presence_day_studied, name)
            day.kind == "freeze" -> context.getString(R.string.presence_day_freeze, name)
            day.kind == "repair" -> context.getString(R.string.presence_day_repair, name)
            day.today -> context.getString(R.string.presence_day_today, name)
            else -> context.getString(R.string.presence_day_none, name)
        }
    }
}
