package com.pomp.hskai.widget

import org.junit.Assert.*
import org.junit.Test

/** The launcher always has exactly one entry and falls back to the brand icon. */
class LauncherIconsTest {
    private val default = LauncherIcons.VARIANTS.getValue("default")

    @Test fun `every neutral icon has an alias and unknown values are the brand icon`() {
        assertEquals(setOf("default", "waiting", "evening", "at_risk", "frozen", "repair",
            "inactive_1", "inactive_2", "inactive_3"), LauncherIcons.VARIANTS.keys)
        assertEquals("default", LauncherIcons.target(null))
        assertEquals("default", LauncherIcons.target("streak_saver_7"))
        assertEquals("frozen", LauncherIcons.target("frozen"))
    }

    @Test fun `the brand entry keeps the component name every shipped version had`() {
        assertEquals("com.pomp.hskai.MainActivity", LauncherIcons.NAMESPACE + default)
        // The real activity has another name, so disabling the entry never disables the app.
        assertEquals("com.pomp.hskai.AppActivity", com.pomp.hskai.AppActivity::class.java.name)
        assertEquals(LauncherIcons.NAMESPACE, com.pomp.hskai.AppActivity::class.java.`package`?.name)
    }

    @Test fun `the wanted alias is enabled before the old one is disabled`() {
        val plan = LauncherIcons.plan("at_risk", setOf(default))
        assertEquals(listOf(".LauncherAtRisk" to true, default to false), plan)
    }

    @Test fun `nothing changes when the launcher already shows the wanted icon`() {
        assertTrue(LauncherIcons.plan("default", setOf(default)).isEmpty())
        assertTrue(LauncherIcons.plan("waiting", setOf(".LauncherWaiting")).isEmpty())
    }

    @Test fun `a broken state with several or no entries heals to exactly one`() {
        val plan = LauncherIcons.plan("default", setOf(".LauncherWaiting", ".LauncherFrozen"))
        assertEquals(default to true, plan.first())
        assertEquals(setOf(".LauncherWaiting" to false, ".LauncherFrozen" to false), plan.drop(1).toSet())
        assertEquals(listOf(".LauncherRepair" to true), LauncherIcons.plan("repair", emptySet()))
    }
}
