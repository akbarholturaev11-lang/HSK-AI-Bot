package com.pomp.hskai.widget

import com.pomp.hskai.R
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseProgressDto
import com.pomp.hskai.data.api.WidgetLooksDto
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.feature.optin.WidgetOffer
import java.time.LocalDate
import kotlinx.serialization.json.Json
import org.junit.Assert.*
import org.junit.Test

/** ALR-22: the widget's Panda collection and the server's special states. */
class WidgetLooksTest {
    private val day: LocalDate = PersonalFixtures.now().toLocalDate()

    private fun snapshot(vararg scenes: Int, newest: Int? = null, on: LocalDate? = null) = PersonalFixtures.snapshot()
        .copy(scenes = scenes.toList(), newestScene = newest, newestSceneDay = on?.toString())

    @Test fun `twenty drawn scenes, each its own`() {
        // The server's course_widget_looks.LOOKS_TOTAL and its numbers.
        assertEquals((1..20).toList(), WidgetScenes.ART.keys.toList())
        assertEquals(20, WidgetScenes.ART.values.toSet().size)
    }

    @Test fun `a new scene keeps its own day and all of them take turns afterwards`() {
        val fresh = snapshot(1, 4, 5, 6, 7, newest = 1, on = day)
        assertEquals(1, WidgetScenes.of(day, fresh))
        val later = (1..10L).map { WidgetScenes.of(day.plusDays(it), fresh) }
        // Five open scenes: each once in five days, always in the same order.
        assertEquals(setOf(1, 4, 5, 6, 7), later.take(5).toSet())
        assertEquals(later.take(5), later.drop(5))
        // The same day never changes its picture, whichever launcher asks again.
        assertEquals(WidgetScenes.of(day.plusDays(3), fresh), WidgetScenes.of(day.plusDays(3), fresh.copy(xp = 900)))
    }

    @Test fun `the add window repeats the promised picture until the widget can speak for itself`() {
        for (offer in WidgetOffer.entries) {
            assertTrue(offer.sample.visual.scene in WidgetScenes.ART)
            assertEquals(offer.days, offer.sample.session.snapshot!!.streak)
            assertTrue(offer.sample.visual.streakSecured)
        }
        val promised = WidgetOffer.DAY_1.sample
        // Nobody signed in, as in the onboarding, or a card that only asks to refresh.
        val guest = WidgetStateResolver.resolve(WidgetSession(), PersonalFixtures.now())
        assertEquals(WidgetAccess.UNLINKED, guest)
        assertTrue(promised.replaces(guest)); assertTrue(promised.replaces(WidgetAccess.STALE))
        // A learner's own card is shown as it is.
        val own = WidgetStateResolver.resolve(PersonalFixtures.session(), PersonalFixtures.now())
        assertEquals(WidgetAccess.ACTIVE, own)
        assertFalse(promised.replaces(own)); assertFalse(promised.replaces(WidgetAccess.FOUNDATION))
    }

    @Test fun `nothing is drawn that is not open or not known`() {
        assertNull(WidgetScenes.of(day, null))
        assertNull(WidgetScenes.of(day, snapshot()))
        assertNull(WidgetScenes.of(day, snapshot(21, newest = 21, on = day)))
        // A scene this version cannot draw leaves the day to the known ones.
        assertEquals(4, WidgetScenes.of(day, snapshot(4, 21, newest = 21, on = day)))
        assertEquals(4, WidgetScenes.of(day, snapshot(4, newest = 9, on = day)))
        assertNotNull(WidgetScenes.of(LocalDate.of(1969, 12, 1), snapshot(4, 5, 6)))
    }

    @Test fun `the widget draws a scene once today's lesson is done and never before`() {
        val done = PersonalFixtures.raw("server_plan_complete")
        val now = PersonalFixtures.now(done)
        fun session(raw: kotlinx.serialization.json.JsonObject, streak: Int = 3) = PersonalFixtures.session(raw).let {
            it.copy(snapshot = it.snapshot!!.copy(streak = streak, scenes = listOf(4, 5, 6), newestScene = 6,
                newestSceneDay = PersonalFixtures.now(raw).toLocalDate().toString()))
        }
        assertEquals(6, WidgetVisualResolver.resolve(session(done), now).scene)
        // One lesson is enough: the day is kept before the goal is met.
        val before = PersonalFixtures.raw("saved_before")
        val morning = PersonalFixtures.now(before)
        assertNull(WidgetVisualResolver.resolve(session(before), morning).scene)
        val studied = session(before).let { it.copy(snapshot = it.snapshot!!.copy(streakRecordedToday = true)) }
        assertEquals(6, WidgetVisualResolver.resolve(studied, morning).scene)
        // The server's streak calendar needs no personal times beside it.
        assertEquals(6, WidgetVisualResolver.resolve(studied.copy(contextBinding = null), morning).scene)
        // An old or foreign cache draws no reward.
        assertNull(WidgetVisualResolver.resolve(studied, morning.plusDays(1)).scene)
        assertNull(WidgetVisualResolver.resolve(studied.copy(linked = false), morning).scene)
    }

    @Test fun `every other drawing of the widget is open to everybody`() {
        val snapshot = PersonalFixtures.snapshot()
        assertEquals(emptyList<Int>(), snapshot.scenes)
        fun visual(state: WidgetVisualState, variant: Int, phase: String) = WidgetVisual(state, variant, personalPhase = phase)
        for (state in WidgetVisualState.entries) for (variant in 1 until state.variants) {
            val phase = when (state) {
                WidgetVisualState.COMPLETED -> "completed"
                WidgetVisualState.MORNING, WidgetVisualState.DAY -> "before_study"
                else -> "study_time_reached"
            }
            val drawn = visual(state, variant, phase)
            assertEquals(WidgetArt.variants(state)[variant].image, WidgetPandaArt.stateImage(WidgetAccess.ACTIVE, drawn))
            assertNull(WidgetPandaArt.stateImage(WidgetAccess.ACTIVE, drawn.copy(personalPhase = "quiet")))
            assertNull(WidgetPandaArt.stateImage(WidgetAccess.ACTIVE, drawn.copy(returnBand = 2)))
            assertNull(WidgetPandaArt.stateImage(WidgetAccess.STALE, drawn))
        }
        assertNull(WidgetPandaArt.stateImage(WidgetAccess.ACTIVE, visual(WidgetVisualState.DAY, 0, "before_study")))
    }

    @Test fun `the server's answer is read as it is, an older one opens nothing`() {
        val json = Json { ignoreUnknownKeys = true }
        val looks = json.decodeFromString<WidgetLooksDto>("""{"unlocked":3,"total":20,"open":{"1":"2026-12-16","4":null,
            "5":"2026-12-15","33":"2026-12-16"},"newest":1,"newest_day":"2026-12-16","moment_key":"widget-look:2026-12-16:1"}""")
        assertEquals(listOf(1, 4, 5), WidgetScenes.open(looks))
        assertTrue(WidgetScenes.known(looks))
        assertEquals(1, WidgetScenes.new(looks))
        assertEquals(LocalDate.of(2026, 12, 15), WidgetScenes.openedOn(looks, 5))
        assertNull(WidgetScenes.openedOn(looks, 4))
        val old = json.decodeFromString<WidgetLooksDto>(
            """{"unlocked":3,"total":19,"newest_day":"2026-12-16","moment_key":"widget-look:2026-12-16"}""")
        assertFalse(WidgetScenes.known(old) || WidgetScenes.known(null))
        assertEquals(emptyList<Int>(), WidgetScenes.open(old))
        assertNull(WidgetScenes.new(old))
        assertNull(WidgetScenes.new(null))
        for (wrong in listOf(looks.copy(momentKey = null), looks.copy(momentKey = "ignite:2026-12-16"),
            looks.copy(momentKey = "widget-look:2026-12-16"), looks.copy(newest = 7), looks.copy(newest = 33))) {
            assertNull(WidgetScenes.new(wrong))
        }
        // The map's answer reaches the widget's own store.
        val map = CourseMapper.toDomain(CourseMapDto(progress = CourseProgressDto(widgetLooks = looks)))
        val kept = widgetSnapshot(map, 1L, "Asia/Tashkent")
        assertEquals(Triple(listOf(1, 4, 5), 1, "2026-12-16"), Triple(kept.scenes, kept.newestScene, kept.newestSceneDay))
    }

    @Test fun `a cache of the version before still opens`() {
        val old = """{"fetchedAtMillis":1,"localDay":"2026-12-16","zoneId":"UTC","level":"hsk1","lessonOrder":2,"xp":5,"streak":3,
            "dayComplete":true,"foundationRequired":false,"looksUnlocked":3,"newestLookDay":"2026-12-16"}"""
        val read = Json { ignoreUnknownKeys = true }.decodeFromString<WidgetSnapshot>(old)
        assertEquals(3, read.streak)
        assertEquals(emptyList<Int>(), read.scenes)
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
}
