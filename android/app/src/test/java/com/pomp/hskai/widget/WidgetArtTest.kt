package com.pomp.hskai.widget

import com.pomp.hskai.R
import org.junit.Assert.*
import org.junit.Test

/**
 * The 28 looks: all present, all reachable. ALR-28: every look is a pose of
 * the one canonical Panda (`panda_pose_*`), never repeated within a state.
 */
class WidgetArtTest {
    @Test fun `the catalog holds twenty eight assets`() {
        assertEquals(28, WidgetArt.catalog().size)
        assertEquals(28, WidgetVisualState.entries.sumOf { it.variants })
    }

    @Test fun `every state owns exactly as many variants as it declares`() {
        WidgetVisualState.entries.forEach { state ->
            val variants = WidgetArt.variants(state)
            assertEquals(state.name, state.variants, variants.size)
            assertEquals(state.name, (0 until state.variants).toList(), variants.map { it.variant })
            variants.forEach { assertEquals(state, it.state) }
        }
        assertEquals(3, WidgetVisualState.MORNING.variants)
        assertEquals(3, WidgetVisualState.DAY.variants)
        assertEquals(4, WidgetVisualState.WAITING.variants)
        assertEquals(4, WidgetVisualState.EVENING.variants)
        assertEquals(4, WidgetVisualState.LATE.variants)
        assertEquals(5, WidgetVisualState.CRITICAL.variants)
        assertEquals(5, WidgetVisualState.COMPLETED.variants)
    }

    @Test fun `no line is used twice and no pose twice within a state`() {
        val catalog = WidgetArt.catalog()
        assertEquals(28, catalog.map { it.text }.toSet().size)
        WidgetVisualState.entries.forEach { state ->
            val poses = WidgetArt.variants(state).map { it.image }
            assertEquals(state.name, poses.size, poses.toSet().size)
        }
        catalog.forEach {
            assertNotEquals(0, it.image)
            assertNotEquals(0, it.text)
        }
    }

    @Test fun `every look is a pose of the one canonical Panda`() {
        val canonical = setOf(
            R.drawable.panda_pose_idle, R.drawable.panda_pose_complete, R.drawable.panda_pose_trophy,
            R.drawable.panda_pose_gift, R.drawable.panda_pose_fist, R.drawable.panda_pose_surprise,
            R.drawable.panda_pose_laugh, R.drawable.panda_pose_worried, R.drawable.panda_pose_wave,
            R.drawable.panda_pose_point, R.drawable.panda_pose_read, R.drawable.panda_pose_write,
            R.drawable.panda_pose_think, R.drawable.panda_pose_cheer, R.drawable.panda_pose_hug,
        )
        WidgetArt.catalog().forEach { assertTrue(it.image in canonical) }
        WidgetPandaArt.POSE_ART.forEach { assertTrue(it in canonical) }
        assertEquals(36, WidgetPandaArt.POSE_ART.size)
    }

    @Test fun `the drawing is the static art until an animation exists`() {
        WidgetArt.catalog().forEach {
            assertNull(it.animation)
            assertEquals(it.image, it.drawable())
        }
    }

    @Test fun `each state maps onto its own artwork family`() {
        assertEquals(
            listOf(R.drawable.panda_pose_wave, R.drawable.panda_pose_read, R.drawable.panda_pose_write),
            WidgetArt.variants(WidgetVisualState.MORNING).map { it.image },
        )
        assertEquals(
            listOf(R.drawable.panda_pose_point, R.drawable.panda_pose_write, R.drawable.panda_pose_laugh),
            WidgetArt.variants(WidgetVisualState.DAY).map { it.image },
        )
        assertEquals(
            listOf(R.drawable.panda_pose_think, R.drawable.panda_pose_idle, R.drawable.panda_pose_read, R.drawable.panda_pose_surprise),
            WidgetArt.variants(WidgetVisualState.WAITING).map { it.image },
        )
        assertEquals(
            listOf(R.drawable.panda_pose_hug, R.drawable.panda_pose_think, R.drawable.panda_pose_read, R.drawable.panda_pose_wave),
            WidgetArt.variants(WidgetVisualState.EVENING).map { it.image },
        )
        assertEquals(
            listOf(R.drawable.panda_pose_surprise, R.drawable.panda_pose_point, R.drawable.panda_pose_think, R.drawable.panda_pose_worried),
            WidgetArt.variants(WidgetVisualState.LATE).map { it.image },
        )
        assertEquals(
            listOf(R.drawable.panda_pose_worried, R.drawable.panda_pose_surprise, R.drawable.panda_pose_point, R.drawable.panda_pose_think, R.drawable.panda_pose_fist),
            WidgetArt.variants(WidgetVisualState.CRITICAL).map { it.image },
        )
        assertEquals(
            listOf(R.drawable.panda_pose_complete, R.drawable.panda_pose_trophy, R.drawable.panda_pose_cheer, R.drawable.panda_pose_fist, R.drawable.panda_pose_gift),
            WidgetArt.variants(WidgetVisualState.COMPLETED).map { it.image },
        )
    }

    @Test fun `each state maps onto its own lines`() {
        assertEquals(
            listOf(R.string.widget_morning_01, R.string.widget_morning_02, R.string.widget_morning_03),
            WidgetArt.variants(WidgetVisualState.MORNING).map { it.text },
        )
        assertEquals(
            listOf(R.string.widget_critical_01, R.string.widget_critical_02, R.string.widget_critical_03, R.string.widget_critical_04, R.string.widget_critical_05),
            WidgetArt.variants(WidgetVisualState.CRITICAL).map { it.text },
        )
        assertEquals(
            listOf(R.string.widget_completed_01, R.string.widget_completed_02, R.string.widget_completed_03, R.string.widget_completed_04, R.string.widget_completed_05),
            WidgetArt.variants(WidgetVisualState.COMPLETED).map { it.text },
        )
    }

    @Test fun `operational states keep their own wording and borrow a calm face`() {
        val visual = WidgetVisual(WidgetVisualState.CRITICAL, 4)
        assertEquals(R.string.widget_unlinked, WidgetArt.assetFor(WidgetAccess.UNLINKED, visual).text)
        assertEquals(R.string.widget_stale, WidgetArt.assetFor(WidgetAccess.STALE, visual).text)
        assertEquals(R.string.widget_foundation, WidgetArt.assetFor(WidgetAccess.FOUNDATION, visual).text)
        // An access state never borrows the dramatic face the clock asked for.
        listOf(WidgetAccess.UNLINKED, WidgetAccess.STALE, WidgetAccess.FOUNDATION).forEach {
            val borrowed = WidgetArt.assetFor(it, visual)
            assertTrue(borrowed.state.urgency <= WidgetVisualState.DAY.urgency)
            assertTrue(borrowed.image in WidgetArt.catalog().map { asset -> asset.image })
        }
    }

    @Test fun `an active widget draws what the resolver chose`() {
        val visual = WidgetVisual(WidgetVisualState.WAITING, 2)
        val asset = WidgetArt.assetFor(WidgetAccess.ACTIVE, visual)
        assertEquals(R.drawable.panda_pose_read, asset.image)
        assertEquals(R.string.widget_waiting_03, asset.text)
    }

    @Test fun `a milestone keeps the celebrating face and says what was reached`() {
        val visual = WidgetVisual(WidgetVisualState.COMPLETED, 1, WidgetSpecialState(WidgetSpecialKind.MILESTONE, 30))
        val asset = WidgetArt.assetFor(WidgetAccess.ACTIVE, visual)
        assertEquals(R.drawable.panda_pose_trophy, asset.image)
        assertEquals(R.string.widget_duo_milestone, asset.text)
    }

    @Test fun `an out of range variant cannot crash a home screen`() {
        assertEquals(
            R.drawable.panda_pose_wave,
            WidgetArt.assetFor(WidgetAccess.ACTIVE, WidgetVisual(WidgetVisualState.MORNING, -1)).image,
        )
        assertEquals(
            R.drawable.panda_pose_write,
            WidgetArt.assetFor(WidgetAccess.ACTIVE, WidgetVisual(WidgetVisualState.MORNING, 9)).image,
        )
    }

    @Test fun `every drawing in the catalog is reachable from the resolver`() {
        val reached = mutableSetOf<Int>()
        WidgetVisualState.entries.forEach { state ->
            (1..400).forEach { offset ->
                val date = java.time.LocalDate.of(2026, 1, 1).plusDays(offset.toLong()).toString()
                listOf("a", "b", "c", "uninitialized").forEach { candidate ->
                    val variant = WidgetVisualResolver.variantFor(state, candidate, date)
                    reached += WidgetArt.variants(state)[variant].image
                }
            }
        }
        assertEquals(WidgetArt.catalog().map { it.image }.toSet(), reached)
    }
}
