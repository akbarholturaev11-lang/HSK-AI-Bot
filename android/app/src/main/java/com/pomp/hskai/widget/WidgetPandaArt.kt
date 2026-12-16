package com.pomp.hskai.widget

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import androidx.annotation.DrawableRes
import androidx.core.content.ContextCompat
import androidx.compose.ui.graphics.Color
import com.pomp.hskai.R
import kotlin.math.roundToInt

/**
 * ALR-28 (owner 2026-12-15): one Panda everywhere. The widget draws the
 * canonical model's poses (`panda_pose_*`, generated from the web character
 * pack by `scripts/sync_panda_pose_drawables.mjs`) rendered to bitmaps, as
 * Glance cannot run the Compose rig. No separate sticker or 3D panda.
 */
internal object WidgetPandaArt {
    private val cache = HashMap<Int, Bitmap>()

    /**
     * The canonical pose for each presentation index of [pose]. The indices
     * keep their meaning (state, streak tier, return band); the Panda never
     * cries or scolds (Panda Bible), so worry and urging use calm poses.
     */
    internal val POSE_ART = intArrayOf(
        R.drawable.panda_pose_idle, R.drawable.panda_pose_read, R.drawable.panda_pose_point,
        R.drawable.panda_pose_think, R.drawable.panda_pose_think, R.drawable.panda_pose_wave,
        R.drawable.panda_pose_wave, R.drawable.panda_pose_laugh, R.drawable.panda_pose_surprise,
        R.drawable.panda_pose_idle, R.drawable.panda_pose_surprise, R.drawable.panda_pose_think,
        R.drawable.panda_pose_hug, R.drawable.panda_pose_think, R.drawable.panda_pose_idle,
        R.drawable.panda_pose_read, R.drawable.panda_pose_worried, R.drawable.panda_pose_worried,
        R.drawable.panda_pose_worried, R.drawable.panda_pose_worried, R.drawable.panda_pose_surprise,
        R.drawable.panda_pose_worried, R.drawable.panda_pose_point, R.drawable.panda_pose_point,
        R.drawable.panda_pose_think, R.drawable.panda_pose_idle, R.drawable.panda_pose_surprise,
        R.drawable.panda_pose_worried, R.drawable.panda_pose_worried, R.drawable.panda_pose_cheer,
        R.drawable.panda_pose_complete, R.drawable.panda_pose_laugh, R.drawable.panda_pose_fist,
        R.drawable.panda_pose_cheer, R.drawable.panda_pose_gift, R.drawable.panda_pose_trophy,
    )

    /** One canonical pose drawn into a bitmap [width] pixels wide, cached. */
    @Synchronized
    fun render(context: Context, @DrawableRes art: Int, width: Int = 240): Bitmap {
        val key = art * 31 + width
        cache[key]?.let { return it }
        val drawable = requireNotNull(ContextCompat.getDrawable(context, art)) { "Missing Panda pose $art" }
        val height = (width * drawable.intrinsicHeight / drawable.intrinsicWidth.toFloat()).roundToInt()
        val bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        drawable.setBounds(0, 0, width, height)
        drawable.draw(Canvas(bitmap))
        cache[key] = bitmap
        return bitmap
    }

    /**
     * A state's scene (its widget background, an XML shape) as a bitmap, for
     * Compose screens: `painterResource` cannot load shape drawables.
     */
    @Synchronized
    fun scene(context: Context, state: WidgetVisualState, width: Int = 240, height: Int = 240): Bitmap {
        val key = -(background(state) * 31 + width * 7 + height)
        cache[key]?.let { return it }
        val drawable = requireNotNull(ContextCompat.getDrawable(context, background(state))) { "Missing scene $state" }
        val bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        drawable.setBounds(0, 0, width, height)
        drawable.draw(Canvas(bitmap))
        cache[key] = bitmap
        return bitmap
    }

    /** The install help's large Panda. */
    fun portrait(context: Context): Bitmap = render(context, R.drawable.panda_pose_wave, 360)

    /** Pure presentation selection. No account policy, clock learning or sender. */
    fun pose(access: WidgetAccess, visual: WidgetVisual): Int {
        val variant=visual.variant.coerceIn(0,visual.state.variants-1)
        return when {
        access != WidgetAccess.ACTIVE -> 0
        visual.state == WidgetVisualState.COMPLETED -> when {
            visual.special?.kind == WidgetSpecialKind.MILESTONE -> 35
            visual.streakTier == 1 -> 32
            visual.streakTier == 2 -> 33
            visual.streakTier == 3 -> 34
            else -> 30 + variant % 2
        }
        visual.returnBand == 3 -> 27 + variant % 2
        visual.returnBand == 2 -> 26
        visual.returnBand == 1 -> 24 + variant % 2
        visual.personalPhase !in setOf("before_study", "study_time_reached") -> 0
        visual.streakSecured -> 29
        visual.personalPhase == "before_study" -> when(visual.streakTier) {
            1 -> if(variant % 2 == 0) 0 else 3
            2 -> if(variant % 2 == 0) 1 else 4
            3 -> if(variant % 2 == 0) 2 else 5
            else -> 3
        }
        else -> when(visual.state) {
            WidgetVisualState.WAITING -> 6 + (variant + visual.streakTier*4) % 6
            WidgetVisualState.EVENING -> 12 + variant % 4
            WidgetVisualState.LATE -> 16 + variant % 4
            WidgetVisualState.CRITICAL -> 20 + variant % 4
            else -> 0
        }
    }

    }

    /** The carousel's exact resource, only for an earned variant in its own mood.
     * Keep the existing atlas for access states, special poses and old caches. */
    internal fun rewardImage(access: WidgetAccess, visual: WidgetVisual): Int? {
        val count = visual.looksUnlocked ?: return null
        if (access != WidgetAccess.ACTIVE || count !in 1..WidgetArt.UNLOCK_ORDER.size ||
            visual.special != null || visual.returnBand != 0 || visual.variant <= 0 ||
            visual.personalPhase !in setOf("before_study", "study_time_reached", "completed") ||
            (visual.streakSecured && visual.state != WidgetVisualState.COMPLETED)) return null
        val index = WidgetArt.UNLOCK_ORDER.indexOf(visual.state to visual.variant)
        if (index !in 0 until count) return null
        return WidgetArt.variants(visual.state)[visual.variant].image
    }

    /** The widget's Panda: 176 px wide keeps one bitmap under RemoteViews' 256 x 160 budget. */
    fun bitmap(context: Context, access: WidgetAccess, visual: WidgetVisual): Bitmap =
        render(context, rewardImage(access, visual) ?: POSE_ART[pose(access, visual)], WIDGET_WIDTH)

    const val WIDGET_WIDTH = 176

    /** The scene a look is unlocked on: its state's own widget background. */
    fun background(state: WidgetVisualState): Int = when (state) {
        WidgetVisualState.MORNING -> R.drawable.widget_bg_early
        WidgetVisualState.DAY -> R.drawable.widget_bg_ready
        WidgetVisualState.WAITING -> R.drawable.widget_bg_waiting
        WidgetVisualState.EVENING -> R.drawable.widget_bg_evening
        WidgetVisualState.LATE -> R.drawable.widget_bg_late
        WidgetVisualState.CRITICAL -> R.drawable.widget_bg_critical
        WidgetVisualState.COMPLETED -> R.drawable.widget_bg_complete
    }

    data class Palette(val background: Int,val counter: Color,val caption: Color,val outlined: Boolean,
                       val warning: Boolean = false)

    @Suppress("UNUSED_PARAMETER")
    fun palette(dark: Boolean,visual: WidgetVisual): Palette = when {
        visual.streakSecured -> Palette(R.drawable.widget_bg_complete,Color.White,Color(0xFF875100),true)
        visual.returnBand >= 2 -> Palette(when {
            visual.returnBand==2 -> R.drawable.widget_bg_away
            visual.variant%2==1 -> R.drawable.widget_bg_evening
            else -> R.drawable.widget_bg_desert
        },if(visual.variant%2==1) Color.White else Color(0xFFD4D4D4),Color.White,false)
        visual.returnBand == 1 -> Palette(if(visual.variant%2==1) R.drawable.widget_bg_away else R.drawable.widget_bg_sleep,
            Color(0xFFD8DEFF),Color.White,false)
        visual.personalPhase == "before_study" -> Palette(
            if(visual.variant%3==0) R.drawable.widget_bg_early else R.drawable.widget_bg_ready,
            Color.White,Color(0xFFF0FFFC),false)
        visual.personalPhase !in setOf("before_study","study_time_reached") ->
            Palette(R.drawable.widget_bg_early,Color.White,Color(0xFFF0FFFC),false)
        visual.state == WidgetVisualState.COMPLETED -> Palette(R.drawable.widget_bg_complete,Color.White,Color(0xFF875100),true)
        else -> when(visual.state) {
            WidgetVisualState.CRITICAL -> Palette(R.drawable.widget_bg_critical,Color(0xFFFFB6B8),Color(0xFFFFDADD),false,visual.streakAtRisk)
            WidgetVisualState.LATE -> Palette(R.drawable.widget_bg_late,Color(0xFFFFCAC9),Color.White,false,visual.streakAtRisk)
            WidgetVisualState.EVENING -> Palette(R.drawable.widget_bg_evening,Color(0xFFFFC5F0),Color.White,false,visual.streakAtRisk)
            WidgetVisualState.WAITING -> Palette(R.drawable.widget_bg_waiting,Color(0xFFE9DEFF),Color.White,false)
            else -> Palette(R.drawable.widget_bg_ready,Color.White,Color(0xFFF0FFFC),false)
        }
    }
}
