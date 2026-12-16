package com.pomp.hskai.widget

import androidx.annotation.DrawableRes
import androidx.annotation.StringRes
import com.pomp.hskai.R

/**
 * One drawing and one line, chosen together.
 *
 * [image] is the static V1 artwork and doubles as the fallback. [animation]
 * is the slot a moving version will take later: a renderer asks for
 * [drawable], so introducing motion is one field per row and no change to the
 * state engine. The artwork itself carries no words — [text] is a resource,
 * so Uzbek, Russian and Tajik stay complete.
 */
data class WidgetAsset(
    val state: WidgetVisualState,
    val variant: Int,
    @DrawableRes val image: Int,
    @StringRes val text: Int,
    @DrawableRes val animation: Int? = null,
) {
    @DrawableRes fun drawable(): Int = animation ?: image
}

/**
 * The 28 looks, and the only place a state turns into one. ALR-28: every
 * look is a pose of the one canonical Panda (`panda_pose_*`, generated from
 * the web character pack) on its state's own scene, never another panda.
 *
 * Selection ([WidgetVisualResolver]), artwork (here) and layout
 * ([WidgetContent]) stay three separate concerns, so new art is a row in this
 * table and a new rule is a branch in the resolver.
 */
object WidgetArt {
    private val CATALOG: Map<WidgetVisualState, List<WidgetAsset>> = mapOf(
        WidgetVisualState.MORNING to listOf(
            asset(WidgetVisualState.MORNING, 0, R.drawable.panda_pose_wave, R.string.widget_morning_01),
            asset(WidgetVisualState.MORNING, 1, R.drawable.panda_pose_read, R.string.widget_morning_02),
            asset(WidgetVisualState.MORNING, 2, R.drawable.panda_pose_write, R.string.widget_morning_03),
        ),
        WidgetVisualState.DAY to listOf(
            asset(WidgetVisualState.DAY, 0, R.drawable.panda_pose_point, R.string.widget_day_01),
            asset(WidgetVisualState.DAY, 1, R.drawable.panda_pose_write, R.string.widget_day_02),
            asset(WidgetVisualState.DAY, 2, R.drawable.panda_pose_laugh, R.string.widget_day_03),
        ),
        WidgetVisualState.WAITING to listOf(
            asset(WidgetVisualState.WAITING, 0, R.drawable.panda_pose_think, R.string.widget_waiting_01),
            asset(WidgetVisualState.WAITING, 1, R.drawable.panda_pose_idle, R.string.widget_waiting_02),
            asset(WidgetVisualState.WAITING, 2, R.drawable.panda_pose_read, R.string.widget_waiting_03),
            asset(WidgetVisualState.WAITING, 3, R.drawable.panda_pose_surprise, R.string.widget_waiting_04),
        ),
        WidgetVisualState.EVENING to listOf(
            asset(WidgetVisualState.EVENING, 0, R.drawable.panda_pose_hug, R.string.widget_evening_01),
            asset(WidgetVisualState.EVENING, 1, R.drawable.panda_pose_think, R.string.widget_evening_02),
            asset(WidgetVisualState.EVENING, 2, R.drawable.panda_pose_read, R.string.widget_evening_03),
            asset(WidgetVisualState.EVENING, 3, R.drawable.panda_pose_wave, R.string.widget_evening_04),
        ),
        WidgetVisualState.LATE to listOf(
            asset(WidgetVisualState.LATE, 0, R.drawable.panda_pose_surprise, R.string.widget_late_01),
            asset(WidgetVisualState.LATE, 1, R.drawable.panda_pose_point, R.string.widget_late_02),
            asset(WidgetVisualState.LATE, 2, R.drawable.panda_pose_think, R.string.widget_late_03),
            asset(WidgetVisualState.LATE, 3, R.drawable.panda_pose_worried, R.string.widget_late_04),
        ),
        WidgetVisualState.CRITICAL to listOf(
            asset(WidgetVisualState.CRITICAL, 0, R.drawable.panda_pose_worried, R.string.widget_critical_01),
            asset(WidgetVisualState.CRITICAL, 1, R.drawable.panda_pose_surprise, R.string.widget_critical_02),
            asset(WidgetVisualState.CRITICAL, 2, R.drawable.panda_pose_point, R.string.widget_critical_03),
            asset(WidgetVisualState.CRITICAL, 3, R.drawable.panda_pose_think, R.string.widget_critical_04),
            asset(WidgetVisualState.CRITICAL, 4, R.drawable.panda_pose_fist, R.string.widget_critical_05),
        ),
        WidgetVisualState.COMPLETED to listOf(
            asset(WidgetVisualState.COMPLETED, 0, R.drawable.panda_pose_complete, R.string.widget_completed_01),
            asset(WidgetVisualState.COMPLETED, 1, R.drawable.panda_pose_trophy, R.string.widget_completed_02),
            asset(WidgetVisualState.COMPLETED, 2, R.drawable.panda_pose_cheer, R.string.widget_completed_03),
            asset(WidgetVisualState.COMPLETED, 3, R.drawable.panda_pose_fist, R.string.widget_completed_04),
            asset(WidgetVisualState.COMPLETED, 4, R.drawable.panda_pose_gift, R.string.widget_completed_05),
        ),
    )

    private fun asset(
        state: WidgetVisualState,
        variant: Int,
        @DrawableRes image: Int,
        @StringRes text: Int,
    ) = WidgetAsset(state = state, variant = variant, image = image, text = text)

    /**
     * ALR-22: the order in which streak days unlock drawings. Variant 0 of
     * every state is the base look and is always drawn; MORNING only dresses
     * the access states, so none of its drawings is a reward. The length must
     * be the server's `course_widget_looks.LOOKS_TOTAL` (19). Completed and
     * day looks come first because those are the faces a learner sees on the
     * day of the unlock and the morning after.
     */
    val UNLOCK_ORDER: List<Pair<WidgetVisualState, Int>> = listOf(
        WidgetVisualState.COMPLETED to 1,
        WidgetVisualState.DAY to 1,
        WidgetVisualState.COMPLETED to 2,
        WidgetVisualState.DAY to 2,
        WidgetVisualState.COMPLETED to 3,
        WidgetVisualState.WAITING to 1,
        WidgetVisualState.COMPLETED to 4,
        WidgetVisualState.WAITING to 2,
        WidgetVisualState.EVENING to 1,
        WidgetVisualState.WAITING to 3,
        WidgetVisualState.EVENING to 2,
        WidgetVisualState.LATE to 1,
        WidgetVisualState.EVENING to 3,
        WidgetVisualState.LATE to 2,
        WidgetVisualState.CRITICAL to 1,
        WidgetVisualState.LATE to 3,
        WidgetVisualState.CRITICAL to 2,
        WidgetVisualState.CRITICAL to 3,
        WidgetVisualState.CRITICAL to 4,
    )

    /**
     * The variants a render may pick for [state]. [unlocked] is the server's
     * count; null (an older cache or server) keeps every drawing in play.
     */
    fun unlockedVariants(state: WidgetVisualState, unlocked: Int?): List<Int> {
        if (unlocked == null) return (0 until state.variants).toList()
        val earned = UNLOCK_ORDER.take(unlocked.coerceIn(0, UNLOCK_ORDER.size))
            .filter { it.first == state }.map { it.second }
        return (listOf(0) + earned).distinct().sorted()
    }

    /** The most recently unlocked look, or null before the first one. */
    fun newestLook(unlocked: Int?): Pair<WidgetVisualState, Int>? =
        unlocked?.takeIf { it > 0 }?.let { UNLOCK_ORDER.getOrNull(it.coerceAtMost(UNLOCK_ORDER.size) - 1) }

    /** The unlockable looks in order, for the unlock screen's carousel. */
    fun unlockLooks(): List<WidgetAsset> = UNLOCK_ORDER.map { (state, variant) -> variants(state)[variant] }

    /** Every drawing the widget owns. Nothing is drawn that is not in here. */
    fun catalog(): List<WidgetAsset> = CATALOG.values.flatten()

    fun variants(state: WidgetVisualState): List<WidgetAsset> = CATALOG.getValue(state)

    /**
     * The drawing and the line for one render.
     *
     * The three operational states borrow a calm face and keep their own
     * wording: they are about access, not about how the day is going, so they
     * must not look like an opinion on the learner's progress.
     */
    fun assetFor(access: WidgetAccess, visual: WidgetVisual): WidgetAsset = when (access) {
        WidgetAccess.UNLINKED -> borrow(WidgetVisualState.MORNING, 0, R.string.widget_unlinked)
        WidgetAccess.STALE -> borrow(WidgetVisualState.DAY, 0, R.string.widget_stale)
        WidgetAccess.FOUNDATION -> borrow(WidgetVisualState.MORNING, 1, R.string.widget_foundation)
        WidgetAccess.ACTIVE -> active(visual)
    }

    private fun active(visual: WidgetVisual): WidgetAsset {
        val variant = visual.variant.coerceIn(0,visual.state.variants-1)
        val drawn = variants(visual.state)[visual.variant.coerceIn(0, visual.state.variants - 1)]
        val invitations = listOf(R.string.widget_duo_practice_time,R.string.widget_duo_time_practice,
            R.string.widget_duo_ready,R.string.widget_duo_keep_going,R.string.widget_duo_three_minutes)
        val copy = when (visual.personalPhase) {
            "before_study" -> if(visual.streakSecured) R.string.widget_duo_keep_going
                else invitations[variant % invitations.size]
            "study_time_reached" -> when {
                visual.returnBand > 0 -> R.string.widget_duo_time_practice
                visual.streakSecured -> R.string.widget_duo_keep_going
                visual.streakAtRisk && visual.state == WidgetVisualState.CRITICAL ->
                    if(variant % 2 == 0) R.string.widget_duo_last_chance else R.string.widget_duo_save_streak
                visual.streakAtRisk && visual.state == WidgetVisualState.LATE ->
                    if(variant % 2 == 0) R.string.widget_duo_getting_late else R.string.widget_duo_dont_break
                else -> listOf(R.string.widget_duo_practice_now,R.string.widget_duo_lets_practice,
                    R.string.widget_duo_please_practice,R.string.widget_duo_three_minutes)[variant % 4]
            }
            "completed" -> when (visual.completionReason) {
                "course_completed" -> R.string.widget_personal_course_completed
                else -> when(variant % 4) {
                    0 -> R.string.widget_duo_great_job
                    1 -> R.string.widget_duo_done_today
                    2 -> if(visual.streakTier > 0 && visual.streakSecured) R.string.widget_duo_streak_safe
                        else R.string.widget_duo_great_job
                    else -> R.string.widget_duo_see_tomorrow
                }
            }
            "neutral", "paused", "quiet", "unavailable" -> R.string.widget_duo_ready
            else -> drawn.text
        }
        val personal = drawn.copy(text = copy)
        val special = visual.special ?: return personal
        // A milestone keeps the celebrating face and says what was reached.
        // ALR-22: the server reports the first streak day, a comeback after a
        // long break and a lost streak; each keeps its day's drawing and says
        // what happened. SEASONAL still has no producer.
        return when (special.kind) {
            WidgetSpecialKind.MILESTONE -> personal.copy(text = R.string.widget_duo_milestone)
            WidgetSpecialKind.NEW_USER -> personal.copy(text = R.string.widget_duo_new_user)
            WidgetSpecialKind.COMEBACK -> personal.copy(text = R.string.widget_duo_comeback)
            WidgetSpecialKind.STREAK_BROKEN -> personal.copy(text = R.string.widget_duo_streak_broken)
            WidgetSpecialKind.SEASONAL -> personal
        }
    }

    private fun borrow(state: WidgetVisualState, variant: Int, @StringRes text: Int): WidgetAsset =
        variants(state)[variant].copy(text = text)
}
