package com.pomp.hskai.feature.moments

import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.data.api.CourseProgressDto
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The server's own answers, written by tests/test_streak_journey_contract.py, through the app's own reading and rules. */
class StreakJourneyContractTest {
    private val json = Json { ignoreUnknownKeys = true }
    private val answers: Map<String, JsonElement> = checkNotNull(javaClass.classLoader?.getResource("streak_journey_awards.json"))
        .readText().let { json.parseToJsonElement(it) as JsonObject }

    private fun moment(name: String) = checkNotNull(
        StreakMoments.afterCompletion(json.decodeFromJsonElement(CourseGamificationDto.serializer(), answers.getValue(name)), false, emptySet()),
    )

    @Test
    fun `the first lesson after a break shows the ignition and then the way back`() {
        val first = moment("back")
        assertEquals(StreakMoment.Kind.IGNITE to false, first.kind to first.askGoal)
        assertEquals(StreakMoment.Kind.EARNBACK, first.after?.kind)
        assertEquals(12 to 1, first.after?.earnback?.lost to first.after?.earnback?.done)
        assertNull(first.after?.after)
    }

    @Test
    fun `the third lesson brings the streak back`() {
        val won = moment("won")
        assertEquals(StreakMoment.Kind.EARNBACK_DONE, won.kind)
        assertEquals(1 to 14, won.from to won.to)
    }

    @Test
    fun `fifty days renew the flame and offer three more goals`() {
        val fifty = moment("fifty")
        assertEquals(StreakMoment.Kind.GOAL_REACHED, fifty.kind)
        assertTrue(fifty.journey && fifty.askGoal)
        assertEquals(listOf(75, 100, 150), fifty.goalChoices)
        assertEquals(mapOf(75 to 525, 100 to 700, 150 to 1050), fifty.goalXp)
    }

    @Test
    fun `a return is greeted before its first lesson and counts the ten minutes after it`() {
        val home = json.decodeFromJsonElement(CourseProgressDto.serializer(), answers.getValue("home"))
        assertTrue(StreakMoments.validComeback(home.moment, home.streakJourney))
        val back = json.decodeFromJsonElement(CourseGamificationDto.serializer(), answers.getValue("return"))
        assertEquals(600, back.streakJourney?.boost?.secondsLeft)
        assertEquals(20 to false, back.doubleXp?.xp to back.doubleXp?.tomorrow)
    }
}
