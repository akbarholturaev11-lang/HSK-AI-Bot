package com.pomp.hskai.widget

import com.pomp.hskai.R
import com.pomp.hskai.data.api.WidgetLooksDto
import java.time.LocalDate
import org.junit.Assert.*
import org.junit.Test

/** ALR-22: the daily panda unlock and the server's special states. */
class WidgetLooksTest {
    private val day: LocalDate = PersonalFixtures.now().toLocalDate()

    @Test fun `the unlock order has the server total and only real reward drawings`() {
        // The server's course_widget_looks.LOOKS_TOTAL.
        assertEquals(19, WidgetArt.UNLOCK_ORDER.size)
        assertEquals(19, WidgetArt.UNLOCK_ORDER.toSet().size)
        WidgetArt.UNLOCK_ORDER.forEach { (state, variant) ->
            assertNotEquals(WidgetVisualState.MORNING, state)
            assertTrue(variant in 1 until state.variants)
        }
        // Every non-base drawing of the six day states is a reward.
        assertEquals(WidgetVisualState.entries.filter { it != WidgetVisualState.MORNING }.sumOf { it.variants - 1 },
            WidgetArt.UNLOCK_ORDER.size)
        assertEquals(19, WidgetArt.unlockLooks().size)
    }

    @Test fun `only unlocked variants are in play and an old cache keeps them all`() {
        assertEquals(listOf(0, 1, 2, 3, 4), WidgetArt.unlockedVariants(WidgetVisualState.COMPLETED, null))
        assertEquals(listOf(0), WidgetArt.unlockedVariants(WidgetVisualState.COMPLETED, 0))
        assertEquals(listOf(0, 1), WidgetArt.unlockedVariants(WidgetVisualState.COMPLETED, 2))
        assertEquals(listOf(0, 1), WidgetArt.unlockedVariants(WidgetVisualState.DAY, 2))
        assertEquals(listOf(0), WidgetArt.unlockedVariants(WidgetVisualState.CRITICAL, 2))
        assertEquals(listOf(0, 1, 2, 3, 4), WidgetArt.unlockedVariants(WidgetVisualState.CRITICAL, 400))
        assertNull(WidgetArt.newestLook(0))
        assertEquals(WidgetVisualState.COMPLETED to 1, WidgetArt.newestLook(1))
        assertEquals(WidgetVisualState.CRITICAL to 4, WidgetArt.newestLook(19))
    }

    @Test fun `without the server count the look is the hashed variant as before`() {
        val snapshot = PersonalFixtures.snapshot()
        WidgetVisualState.entries.forEach { state ->
            (0..30L).forEach { offset ->
                val date = day.plusDays(offset)
                assertEquals(WidgetVisualResolver.variantFor(state, PersonalFixtures.EPOCH, date.toString()),
                    WidgetVisualResolver.lookFor(state, PersonalFixtures.EPOCH, date, snapshot))
            }
        }
    }

    @Test fun `the newest look is featured that day and the next, then rotates`() {
        val snapshot = PersonalFixtures.snapshot().copy(looksUnlocked = 1, newestLookDay = day.toString())
        assertEquals(1, WidgetVisualResolver.lookFor(WidgetVisualState.COMPLETED, PersonalFixtures.EPOCH, day, snapshot))
        assertEquals(1, WidgetVisualResolver.lookFor(WidgetVisualState.COMPLETED, PersonalFixtures.EPOCH,
            day.plusDays(1), snapshot))
        // Another state keeps its base look; later days pick among the unlocked ones.
        assertEquals(0, WidgetVisualResolver.lookFor(WidgetVisualState.DAY, PersonalFixtures.EPOCH, day, snapshot))
        (2..40L).forEach { offset ->
            assertTrue(WidgetVisualResolver.lookFor(WidgetVisualState.COMPLETED, PersonalFixtures.EPOCH,
                day.plusDays(offset), snapshot) in listOf(0, 1))
        }
        val none = snapshot.copy(looksUnlocked = 0, newestLookDay = null)
        assertEquals(0, WidgetVisualResolver.lookFor(WidgetVisualState.COMPLETED, PersonalFixtures.EPOCH, day, none))
    }

    @Test fun `the actual renderer gets only fresh eligible unlocks, never a legacy hash`() {
        val raw = PersonalFixtures.raw("server_plan_complete")
        val now = PersonalFixtures.now(raw)
        val base = PersonalFixtures.session(raw)
        val fresh = base.copy(snapshot = base.snapshot!!.copy(streak = 3, looksUnlocked = 3,
            newestLookDay = now.toLocalDate().toString()))
        val visual = WidgetVisualResolver.resolve(fresh, now)
        fun image(v: WidgetVisual) = WidgetPandaArt.rewardImage(WidgetAccess.ACTIVE, v)
        assertEquals(WidgetArt.unlockLooks()[2].image, image(visual))
        assertNull(image(visual.copy(variant = 0)))
        assertNull(image(visual.copy(looksUnlocked = 1)))
        assertNull(image(visual.copy(looksUnlocked = null)))
        assertNull(image(visual.copy(looksUnlocked = 20)))
        assertNull(image(visual.copy(personalPhase = "quiet")))
        assertNull(image(visual.copy(returnBand = 2)))
        assertNull(image(WidgetVisualResolver.resolve(fresh.copy(contextBinding = null), now)))
        for (special in WidgetSpecialKind.entries) {
            assertNull(image(visual.copy(special = WidgetSpecialState(special))))
        }
        for (access in WidgetAccess.entries.filterNot { it == WidgetAccess.ACTIVE }) {
            assertNull(WidgetPandaArt.rewardImage(access, visual))
        }
    }

    @Test fun `a first day and a comeback speak once the day is secured`() {
        val raw = PersonalFixtures.raw("server_plan_complete")
        val base = PersonalFixtures.session(raw)
        val first = base.copy(snapshot = base.snapshot!!.copy(streak = 1, special = "new_user", specialStreak = 1))
        val visual = WidgetVisualResolver.resolve(first, PersonalFixtures.now(raw))
        assertEquals(WidgetSpecialState(WidgetSpecialKind.NEW_USER, 1), visual.special)
        assertEquals(R.string.widget_duo_new_user, WidgetArt.assetFor(WidgetAccess.ACTIVE, visual).text)
        val back = base.copy(snapshot = base.snapshot!!.copy(streak = 1, special = "comeback", specialStreak = 1))
        val comeback = WidgetVisualResolver.resolve(back, PersonalFixtures.now(raw))
        assertEquals(R.string.widget_duo_comeback, WidgetArt.assetFor(WidgetAccess.ACTIVE, comeback).text)
        // A lost streak is never drawn over a secured day.
        val stale = base.copy(snapshot = base.snapshot!!.copy(streak = 1, special = "streak_broken"))
        assertNull(WidgetVisualResolver.resolve(stale, PersonalFixtures.now(raw)).special)
    }

    @Test fun `a lost streak speaks before the next lesson only`() {
        val raw = PersonalFixtures.raw("saved_before")
        val base = PersonalFixtures.session(raw)
        val broken = base.copy(snapshot = base.snapshot!!.copy(streak = 0, special = "streak_broken", specialStreak = 6))
        val visual = WidgetVisualResolver.resolve(broken, PersonalFixtures.now(raw))
        assertEquals(WidgetSpecialState(WidgetSpecialKind.STREAK_BROKEN, 6), visual.special)
        assertEquals(R.string.widget_duo_streak_broken, WidgetArt.assetFor(WidgetAccess.ACTIVE, visual).text)
        val unknown = base.copy(snapshot = base.snapshot!!.copy(special = "seasonal"))
        assertNull(WidgetVisualResolver.resolve(unknown, PersonalFixtures.now(raw)).special)
    }

    @Test fun `the unlock screen needs a valid key and the widget's own total`() {
        val looks = WidgetLooksDto(unlocked = 3, total = 19, newestDay = "2026-12-16",
            momentKey = "widget-look:2026-12-16")
        assertTrue(WidgetLookUnlockPlan.valid(looks))
        assertFalse(WidgetLookUnlockPlan.valid(looks.copy(momentKey = null)))
        assertFalse(WidgetLookUnlockPlan.valid(looks.copy(momentKey = "ignite:2026-12-16")))
        assertFalse(WidgetLookUnlockPlan.valid(looks.copy(total = 20)))
        assertFalse(WidgetLookUnlockPlan.valid(looks.copy(unlocked = 0)))
        assertFalse(WidgetLookUnlockPlan.valid(null))
    }
}
