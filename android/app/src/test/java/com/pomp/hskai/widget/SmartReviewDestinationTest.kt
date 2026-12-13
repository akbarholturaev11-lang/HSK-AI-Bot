package com.pomp.hskai.widget

import com.pomp.hskai.core.navigation.AppDestination
import com.pomp.hskai.core.navigation.DeepLinkRouter
import com.pomp.hskai.data.api.SmartStudyMessage
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** D36: only a `review` reminder opens Practice; every other tap keeps its old target. */
class SmartReviewDestinationTest {
    @Test fun onlyReviewCopyOpensPractice() {
        assertTrue(SmartStudyMessage(situation = "review", title = "t", body = "b").opensPractice())
        for (situation in listOf("daily", "streak", "comeback", "long_break", null, "Review")) {
            assertFalse(situation.toString(), SmartStudyMessage(situation = situation, title = "t", body = "b").opensPractice())
        }
    }

    @Test fun anExplicitDestinationWinsAndTheDefaultsAreUnchanged() {
        assertEquals(AppDestination.CurrentLesson, WidgetIntents.target(courseOnly = false, destination = null))
        assertEquals(AppDestination.Course, WidgetIntents.target(courseOnly = true, destination = null))
        assertEquals(AppDestination.Practice(), WidgetIntents.target(courseOnly = false, destination = AppDestination.Practice()))
        assertEquals("${DeepLinkRouter.SCHEME}://practice", DeepLinkRouter.uriFor(WidgetIntents.target(false, AppDestination.Practice())))
        assertEquals(AppDestination.Practice(), DeepLinkRouter.resolve(DeepLinkRouter.uriFor(AppDestination.Practice())))
    }
}
