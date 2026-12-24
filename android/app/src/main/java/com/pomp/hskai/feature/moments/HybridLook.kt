package com.pomp.hskai.feature.moments

import androidx.compose.ui.graphics.Color
import com.pomp.hskai.core.design.components.PandaScene

/**
 * ALR-29 (owner 2026-12-15): every congratulation screen is hybrid. Colour
 * and shine sit on top, the screen is white below, and the canonical Panda
 * stands centred on a pedestal in a pose of its own. The colours are the
 * ALR-30 story palette, chosen by meaning, and match the web's `HY` table in
 * `course-moments.js`: growth jade, reward gold, checkpoint blue, energy
 * flame, steadiness ice and knowledge violet.
 */
internal data class HybridLook(val pal: StoryPal, val scene: PandaScene)

internal object HybridLooks {
    val Ink = Color(0xFF211D17)
    val InkSoft = Color(0xFF665D50)
    val Muted = Color(0xFFA89E8E)
    val Faded = Color(0xFFD9D1C3)
    val Empty = Color(0xFFEDE6DA)
    val Stroke = Color(0xFFE2DACB)
    val ShareInk = Color(0xFF2E86C1)

    /** The lesson result: a checkpoint is blue, a flawless lesson gold, any other lesson jade. */
    fun lesson(accuracy: Int, checkpoint: Boolean): HybridLook = when {
        checkpoint -> HybridLook(StoryLook.BLUE, PandaScene.Wave)
        accuracy >= 100 -> HybridLook(StoryLook.GOLD, PandaScene.Cheer)
        else -> HybridLook(StoryLook.JADE, PandaScene.Celebration)
    }

    /** A lit streak moment. The ignition keeps its own dark Duolingo layout. */
    fun streak(kind: StreakMoment.Kind): HybridLook = when (kind) {
        StreakMoment.Kind.IGNITE, StreakMoment.Kind.DAILY -> HybridLook(StoryLook.FLAME, PandaScene.Celebration)
        StreakMoment.Kind.FREEZE_USED -> HybridLook(StoryLook.ICE, PandaScene.Attention)
        StreakMoment.Kind.GOAL_REACHED -> HybridLook(StoryLook.GOLD, PandaScene.Gift)
        StreakMoment.Kind.RECORD -> HybridLook(StoryLook.VIOLET, PandaScene.Cheer)
        // Drawn by StreakJourneyScenes with the flame behind the Panda.
        StreakMoment.Kind.EARNBACK -> HybridLook(StoryLook.NIGHT, PandaScene.Course)
        StreakMoment.Kind.EARNBACK_DONE -> HybridLook(StoryLook.FLAME, PandaScene.Celebration)
    }
}
