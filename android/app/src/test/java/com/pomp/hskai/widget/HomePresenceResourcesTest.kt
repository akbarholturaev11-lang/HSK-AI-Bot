package com.pomp.hskai.widget

import org.junit.Assert.*
import org.junit.Test

/** Every neutral key the projection can emit has an Android resource; none fall back to an empty card. */
class HomePresenceResourcesTest {
    @Test fun `every catalog pose line and background is mapped`() {
        for ((state, looks) in HomePresence.CATALOG) for (look in looks) {
            assertTrue("$state pose ${look.pose}", look.pose in HomePresenceResources.POSES)
            assertTrue("$state line ${look.line}", look.line in HomePresenceResources.LINES)
            look.short?.let { assertTrue("$state short $it", it in HomePresenceResources.LINES) }
        }
        for ((state, background) in HomePresence.BACKGROUND) {
            assertTrue("$state $background", background in HomePresenceResources.BACKGROUNDS)
        }
        assertTrue("presence_streak_days" in HomePresenceResources.PLURALS)
        assertEquals(setOf("lit", "calm", "risk", "frozen"), HomePresenceResources.FLAMES.keys)
        assertEquals(setOf("snow"), HomePresenceResources.BADGES.keys)
        assertEquals(HomePresenceResources.BADGES.keys, HomePresenceResources.SMALL_BADGES.keys)
    }

    @Test fun `calendar kinds have their own circles and only today secured is bright`() {
        val studied = HomePresenceResources.day("studied", today = false)
        val today = HomePresenceResources.day("studied", today = true)
        assertNotEquals(studied, today)
        assertNotEquals(HomePresenceResources.day("freeze", false), studied)
        assertNotEquals(HomePresenceResources.day("repair", false), studied)
        assertEquals(HomePresenceResources.day("none", true), HomePresenceResources.day("unknown", false))
        // On the light secured card an earlier studied day stays visible; today keeps its own mark.
        assertNotEquals(HomePresenceResources.day("studied", false, "complete"), studied)
        assertEquals(HomePresenceResources.day("studied", true, "complete"), today)
        // On the last hour's dark red an open day needs a darker mark.
        assertNotEquals(HomePresenceResources.day("none", true, "last_hour"), HomePresenceResources.day("none", true))
    }

    @Test fun `semantic actions open the existing authenticated routes`() {
        assertEquals(com.pomp.hskai.core.navigation.AppDestination.Course, HomePresenceViews.destination("open_course"))
        assertEquals(com.pomp.hskai.core.navigation.AppDestination.Course, HomePresenceViews.destination("sign_in"))
        for (action in listOf("open_lesson", "resume_lesson", "start_foundation")) {
            assertEquals(action, com.pomp.hskai.core.navigation.AppDestination.CurrentLesson,
                HomePresenceViews.destination(action))
        }
    }
}
