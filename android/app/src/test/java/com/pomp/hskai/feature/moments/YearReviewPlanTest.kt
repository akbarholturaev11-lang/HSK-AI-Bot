package com.pomp.hskai.feature.moments

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidStudyPreferencesApi
import com.pomp.hskai.data.api.AndroidYearReviewApi
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.data.api.StudyPreferencesRequestDto
import com.pomp.hskai.data.api.StudyPreferencesResponseDto
import com.pomp.hskai.data.api.YearReviewDto
import com.pomp.hskai.data.api.YearReviewResponseDto
import com.pomp.hskai.data.repository.StudyPreferencesRepository
import com.pomp.hskai.data.repository.YearReviewRepository
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

/**
 * ALR-19/30 on Android: the same story cards as `storyCards` in
 * `app/static/course_v3_data/course-moments.js`, from the server's own numbers.
 */
class YearReviewPlanTest {
    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }

    @Before
    fun setUp() = MomentLedger.clearForTest()

    @After
    fun tearDown() = MomentLedger.clearForTest()

    private fun review(
        days: Int = 41,
        lessons: Int = 17,
        xp: Int = 1230,
        words: Int = 96,
        longest: Int = 12,
        level: String? = "HSK 2",
        persona: String? = "lessons",
    ) = YearReviewDto(
        year = 2026, key = "year:2026", days = days, lessons = lessons, xp = xp, words = words,
        longestStreak = longest, level = level, topMonth = 11, persona = persona,
    )

    @Test
    fun everyCardFollowsTheServersOrder() {
        val cards = YearReviewPlan.cards(review())
        assertEquals(
            listOf("intro", "days", "lessons", "xp", "words", "streak", "level", "reveal", "persona", "share"),
            cards.map { it.card.wire },
        )
        assertEquals(2026, cards.first().number)
        assertEquals(1230, cards.first { it.card == YearCard.XP }.number)
        assertEquals("HSK 2", cards.first { it.card == YearCard.LEVEL }.text)
        assertEquals("lessons", cards.first { it.card == YearCard.PERSONA }.text)
    }

    @Test
    fun aZeroIsNeverShownAndNothingIsMadeUp() {
        val cards = YearReviewPlan.cards(review(lessons = 0, words = 0, longest = 1, level = " ", persona = "wizard"))
        // ALR-30: a one-day streak is no card, and the reveal comes only before a persona.
        assertEquals(listOf("intro", "days", "xp", "share"), cards.map { it.card.wire })
        assertEquals(listOf(YearCard.DAYS, YearCard.XP), YearReviewPlan.tiles(review(lessons = 0, words = 0, longest = 0)).map { it.card })
    }

    @Test
    fun theShareCardHasTheFirstFourFacts() {
        val tiles = YearReviewPlan.tiles(review())
        assertEquals(listOf(YearCard.DAYS, YearCard.LESSONS, YearCard.XP, YearCard.WORDS), tiles.map { it.card })
        assertEquals(listOf(41, 17, 1230, 96), tiles.map { it.number })
    }

    @Test
    fun aMalformedReviewShowsNothing() {
        assertTrue(YearReviewPlan.cards(review().copy(key = "year:26")).isEmpty())
        assertTrue(YearReviewPlan.cards(review().copy(year = 0)).isEmpty())
    }

    @Test
    fun theCourseHomeOffersTheYearOnce() {
        val moment = CourseMomentDto(kind = "year", key = "year:2026", year = 2026)
        assertEquals("year:2026", YearReviewPlan.offered(moment))
        assertNull(YearReviewPlan.offered(moment.copy(kind = "ignite")))
        assertNull(YearReviewPlan.offered(moment.copy(key = "year:twenty")))
        assertNull(YearReviewPlan.offered(null))
        MomentLedger.mark("year:2026")
        assertNull(YearReviewPlan.offered(moment))
    }

    @Test
    fun theServersPayloadParses() {
        val body = """{"ok":true,"review":{"year":2026,"key":"year:2026","days":3,"lessons":3,"xp":60,
            "words":0,"longest_streak":2,"level":"HSK 1","top_month":12,"persona":"lessons"}}"""
        val parsed = json.decodeFromString<YearReviewResponseDto>(body)
        assertTrue(parsed.ok)
        assertEquals(2, parsed.review?.longestStreak)
        assertEquals(60, parsed.review?.xp)
        assertNull(json.decodeFromString<YearReviewResponseDto>("""{"ok":true,"review":null}""").review)
        val moment = json.decodeFromString<CourseMomentDto>("""{"kind":"year","key":"year:2026","year":2026}""")
        assertEquals(2026, moment.year)
    }

    @Test
    fun theRepositoryReturnsTheServersReviewOrNothing() = runTest {
        val api = object : AndroidYearReviewApi {
            override suspend fun yearReview(authorization: String): Response<YearReviewResponseDto> {
                assertEquals("Bearer token", authorization)
                return Response.success(YearReviewResponseDto(ok = true, review = review()))
            }
        }
        val loaded = YearReviewRepository(api = api, accessToken = { ApiResult.Success("token") }).load()
        assertEquals(ApiResult.Success(review()), loaded)

        val refused = object : AndroidYearReviewApi {
            override suspend fun yearReview(authorization: String): Response<YearReviewResponseDto> =
                Response.success(YearReviewResponseDto(ok = false))
        }
        assertFalse(YearReviewRepository(api = refused, accessToken = { ApiResult.Success("token") }).load() is ApiResult.Success)
    }

    @Test
    fun aShareIsReportedWithItsCard() = runTest {
        val sent = mutableListOf<StudyPreferencesRequestDto>()
        val api = object : AndroidStudyPreferencesApi {
            override suspend fun setStudyPreferences(
                authorization: String,
                body: StudyPreferencesRequestDto,
            ): Response<StudyPreferencesResponseDto> {
                sent += body
                return Response.success(StudyPreferencesResponseDto(ok = true))
            }
        }
        val repository = StudyPreferencesRepository(api = api, accessToken = { ApiResult.Success("token") })
        repository.reportMoment("year:2026", "share", card = "xp")
        repository.reportMoment("year:2026", "shown", card = "intro")

        assertEquals("xp", sent[0].moment?.card)
        val body = json.parseToJsonElement(json.encodeToString(sent[0])).jsonObject
        val moment = body.getValue("moment").jsonObject
        assertEquals("year:2026", moment.getValue("key").jsonPrimitive.content)
        assertEquals("share", moment.getValue("action").jsonPrimitive.content)
        assertEquals("xp", moment.getValue("card").jsonPrimitive.content)
        assertNull(sent[1].streakTargetDays)
    }
}
