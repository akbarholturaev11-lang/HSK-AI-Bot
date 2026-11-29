package com.pomp.hskai.feature.lesson

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.compositeOver
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskStageInk
import com.pomp.hskai.core.design.components.HskStageInkOn
import com.pomp.hskai.core.design.components.HskStageInkDay
import com.pomp.hskai.core.design.components.HskStageTile
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import org.junit.Assert.assertTrue
import org.junit.Test

class LessonContrastTest {
    private fun luminance(color: Color): Double {
        fun linear(value: Float): Double = if (value <= .04045f) value / 12.92 else ((value + .055) / 1.055).pow(2.4)
        return .2126 * linear(color.red) + .7152 * linear(color.green) + .0722 * linear(color.blue)
    }
    private fun ratio(foreground: Color, background: Color): Double {
        val a = luminance(foreground); val b = luminance(background)
        return (max(a, b) + .05) / (min(a, b) + .05)
    }
    @Test fun lessonTextAndActionPairingsStayReadableInBothThemes() {
        for (dark in listOf(false, true)) {
            val p = PompColors.paletteFor(dark)
            val pairs = mapOf(
                "body" to (p.ink to p.paper),
                "hint" to (p.inkSecondary to p.paper),
                "pinyin" to (p.cinnabarInk to p.paperRaised),
                "replay" to (p.cinnabarInk to p.cinnabarSoft),
                "correct" to (p.jadeInk to p.jadeSoft),
                "wrong" to (p.flameInk to p.flameSoft),
                "primary" to (p.onCinnabar to p.cinnabar),
                "recording microphone" to (p.paper to p.cinnabarInk),
                "continue correct" to (p.onJade to p.jade),
                "continue wrong" to (p.onFlame to p.flame),
                "disabled label" to (p.ink to p.divider),
            )
            pairs.forEach { (role, colors) ->
                val contrast = ratio(colors.first, colors.second)
                assertTrue("dark=$dark $role: $contrast", contrast >= 4.5)
            }
        }
    }

    @Test fun celebrationLabelsAndOwnRankRemainReadableOnTheirActualSurfaces() {
        for (dark in listOf(false, true)) {
            val palette = PompColors.paletteFor(dark)
            val tile = HskStageTile.compositeOver(HskStageInk)
            for (accent in listOf(palette.gold, palette.jade, palette.blue)) {
                val header = accent.copy(alpha = .16f).compositeOver(tile)
                assertTrue("celebration label dark=$dark", ratio(HskStageInkOn, header) >= 4.5)
            }
        }
        assertTrue("own rank", ratio(PompColors.LightOnCinnabar, PompColors.LightCinnabar) >= 4.5)
    }

    @Test fun streakDayMetadataRemainsReadableOnTheFixedDarkStage() {
        assertTrue("upcoming day", ratio(HskStageInkDay.compositeOver(HskStageInk), HskStageInk) >= 4.5)
        assertTrue("studied day", ratio(PompColors.LightGold, HskStageInk) >= 4.5)
    }
}
