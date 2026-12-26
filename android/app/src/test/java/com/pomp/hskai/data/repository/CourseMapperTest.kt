package com.pomp.hskai.data.repository

import com.pomp.hskai.data.api.CourseLessonDto
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseQuestsDto
import com.pomp.hskai.data.api.CourseUnitDto
import com.pomp.hskai.data.api.CourseUserDto
import com.pomp.hskai.data.api.LocalizedText
import com.pomp.hskai.data.api.QuestChestDto
import com.pomp.hskai.data.api.QuestMonthDto
import com.pomp.hskai.data.api.QuestWeekDto
import com.pomp.hskai.domain.model.LessonAccess
import com.pomp.hskai.domain.model.LessonStatus
import com.pomp.hskai.domain.model.QuestChest
import com.pomp.hskai.domain.model.QuestChestState
import com.pomp.hskai.domain.model.QuestMonth
import com.pomp.hskai.domain.model.QuestWeek
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class CourseMapperTest {

    /**
     * The four server states a lesson can be in. The important pair is
     * NotReached vs PremiumLocked: only the second may show a paywall.
     */
    @Test
    fun onlyFirstLockedPartOffersSkipTestAndZeroRemainingBlocksNewLesson() {
        val first = com.pomp.hskai.domain.model.CourseLesson(
            order = 4, sourceLesson = 2, part = 1, partCount = 2, isCheckpoint = false,
            status = LessonStatus.LOCKED, access = LessonAccess.NotReached,
            hanziPreview = "", pinyinPreview = "", subtitle = "",
        )
        assertTrue(first.canOfferSkipTest)
        assertFalse(first.copy(part = 2, isCheckpoint = true).canOfferSkipTest)
        assertFalse(first.copy(status = LessonStatus.CURRENT, access = LessonAccess.Open).canOfferSkipTest)
        assertFalse(first.copy(access = LessonAccess.PremiumLocked).canOfferSkipTest)
        assertTrue(com.pomp.hskai.domain.model.CourseLessonLimit(true, null, null, 0).blocksNewLesson)
        assertFalse(com.pomp.hskai.domain.model.CourseLessonLimit(true, null, null, null).blocksNewLesson)
        assertFalse(com.pomp.hskai.domain.model.CourseLessonLimit(true, null, null, 1).blocksNewLesson)
    }

    @Test
    fun `server access flags map to the four domain states`() {
        val open = lesson(order = 1, status = "current", completionAllowed = true)
        val notReached = lesson(
            order = 2,
            status = "locked",
            completionError = "course_lesson_not_unlocked",
        )
        val preview = lesson(
            order = 3,
            status = "current",
            previewHalf = true,
            completionError = "free_feature_limit_reached",
        )
        val premium = lesson(
            order = 4,
            status = "locked",
            lockedPremium = true,
            completionError = "free_feature_limit_reached",
        )

        val lessons = CourseMapper.toDomain(map(open, notReached, preview, premium)).lessons

        assertEquals(LessonAccess.Open, lessons[0].access)
        assertEquals(LessonAccess.NotReached, lessons[1].access)
        assertEquals(LessonAccess.HalfPreview, lessons[2].access)
        assertEquals(LessonAccess.PremiumLocked, lessons[3].access)
    }

    @Test
    fun `the Pro offer and the browser button come only from the server`() {
        val json = Json { ignoreUnknownKeys = true }
        val offered = CourseMapper.toDomain(json.decodeFromString<CourseMapDto>("""{"ok":true,"pro_in_browser":true,
            "lesson_limit":{"allowed":false,"offer":{"door":"lesson_limit","offer":"trial","practice":true,"back_to":"lesson"}}}"""))
        assertTrue(offered.proInBrowser)
        assertTrue(offered.lessonLimit!!.offer!!.isTrial && offered.lessonLimit!!.offer!!.practice)
        val today = CourseMapper.toDomain(json.decodeFromString<CourseMapDto>("""{"ok":true,"lesson_limit":{"allowed":false}}"""))
        assertFalse(today.proInBrowser)
        assertNull(today.lessonLimit!!.offer)
        assertFalse(today.lessonLimit!!.icon)
        val crown = CourseMapper.toDomain(json.decodeFromString<CourseMapDto>("""{"ok":true,"lesson_limit":{"allowed":true,
            "remaining":1,"icon":true,"offer":{"door":"lesson_icon","offer":"price","opens_at":null,"left":1}}}""")).lessonLimit!!
        assertTrue(crown.icon && crown.offer!!.isCurrent())
    }

    /** Off is an absent field; a version this app does not know keeps the old look. */
    @Test
    fun `only the known card shell version changes the look of the cards`() {
        val json = Json { ignoreUnknownKeys = true }
        fun shellOf(raw: String) = CourseMapper.toDomain(json.decodeFromString<CourseMapDto>(raw)).cardShell

        assertFalse(shellOf("""{"ok":true,"level":"hsk1"}"""))
        assertFalse(shellOf("""{"ok":true,"level":"hsk1","card_shell":null}"""))
        assertFalse(shellOf("""{"ok":true,"level":"hsk1","card_shell":3}"""))
        assertTrue(shellOf("""{"ok":true,"level":"hsk1","card_shell":2}"""))
    }

    @Test
    fun `only premium states offer a paywall`() {
        assertFalse(LessonAccess.Open.showsPaywall)
        // A free lesson further down the path is not a sales opportunity.
        assertFalse(LessonAccess.NotReached.showsPaywall)
        assertTrue(LessonAccess.HalfPreview.showsPaywall)
        assertTrue(LessonAccess.PremiumLocked.showsPaywall)
    }

    @Test
    fun `completion_allowed wins over every other flag`() {
        // A paid user can have completion_allowed on a lesson the free tier
        // would call premium. The server's yes is final.
        val paid = lesson(
            order = 9,
            status = "current",
            completionAllowed = true,
            lockedPremium = false,
        )
        val lessons = CourseMapper.toDomain(map(paid)).lessons
        assertEquals(LessonAccess.Open, lessons[0].access)
        assertFalse(lessons[0].access.showsPaywall)
    }

    @Test
    fun `status strings map to the domain enum and unknown falls back to locked`() {
        val lessons = CourseMapper.toDomain(
            map(
                lesson(1, status = "done", completionAllowed = true),
                lesson(2, status = "CURRENT", completionAllowed = true),
                lesson(3, status = "something-new"),
            )
        ).lessons

        assertEquals(LessonStatus.DONE, lessons[0].status)
        assertEquals(LessonStatus.CURRENT, lessons[1].status)
        assertEquals(LessonStatus.LOCKED, lessons[2].status)
    }

    @Test
    fun `localized text follows the user language and falls back to russian`() {
        val tajik = CourseMapper.toDomain(
            map(lesson(1, status = "current", completionAllowed = true), language = "tj")
        )
        assertEquals("Дарси 1", tajik.units[0].title)

        val uzbek = CourseMapper.toDomain(
            map(lesson(1, status = "current", completionAllowed = true), language = "uz")
        )
        assertEquals("1-dars", uzbek.units[0].title)

        // An unknown backend language falls back the way the server does.
        val unknown = CourseMapper.toDomain(
            map(lesson(1, status = "current", completionAllowed = true), language = "en")
        )
        assertEquals("Урок 1", unknown.units[0].title)
    }

    @Test
    fun `total lessons come from the payload and are never assumed`() {
        val many = (1..63).map { lesson(it, status = if (it == 1) "current" else "locked") }
        val domain = CourseMapper.toDomain(map(*many.toTypedArray()))
        assertEquals(63, domain.totalLessons)
    }

    @Test
    fun `current lesson is the server's current node even when it is a preview`() {
        val domain = CourseMapper.toDomain(
            map(
                lesson(1, status = "done", completionAllowed = true),
                lesson(2, status = "done", completionAllowed = true),
                lesson(3, status = "current", previewHalf = true),
                lesson(4, status = "locked", lockedPremium = true),
            )
        )
        val current = domain.currentLesson
        assertEquals(3, current?.order)
        assertEquals(LessonAccess.HalfPreview, current?.access)
    }

    @Test
    fun `spent allowance keeps the checkpoint current and routes taps to the paywall`() {
        val checkpoint = lesson(
            order = 3,
            status = "current",
            lockedPremium = true,
            completionError = "free_feature_limit_reached",
        ).copy(checkpoint = true)
        val domain = CourseMapper.toDomain(
            map(
                lesson(1, status = "done", completionAllowed = true),
                lesson(2, status = "done", completionAllowed = true),
                checkpoint,
                lesson(4, completionError = "course_lesson_not_unlocked"),
            )
        )
        assertEquals(3, domain.currentLesson?.order)
        assertTrue(domain.lessons[2].isCurrent)
        assertTrue(domain.lessons[2].isCheckpoint)
        assertEquals(LessonAccess.PremiumLocked, domain.lessons[2].access)
        assertTrue(domain.lessons[2].access.showsPaywall)
        assertEquals(LessonStatus.LOCKED, domain.lessons[3].status)
        assertEquals(LessonAccess.NotReached, domain.lessons[3].access)
    }

    private fun lesson(
        order: Int,
        status: String = "locked",
        completionAllowed: Boolean = false,
        completionError: String? = null,
        previewHalf: Boolean = false,
        lockedPremium: Boolean = false,
    ) = CourseLessonDto(
        order = order,
        sourceLesson = 1,
        part = order,
        partCount = 3,
        checkpoint = false,
        status = status,
        hanzi = "你 · 好",
        pinyin = "nǐ · hǎo",
        subtitle = LocalizedText(uz = "1-qism", ru = "Часть 1", tj = "Қисми 1"),
        completionAllowed = completionAllowed,
        completionError = completionError,
        previewHalf = previewHalf,
        lockedPremium = lockedPremium,
    )

    /** The week and the month come as the server counted them; an unknown chest state stays closed. */
    @Test
    fun `quests map as sent and are absent when the server sends none`() {
        assertNull(CourseMapper.toDomain(map()).quests)
        val quests = CourseMapper.toDomain(map().copy(quests = CourseQuestsDto(
            localDay = "2026-12-22",
            chest = QuestChestDto(day = "2026-12-21", chest = "all", yesterday = true),
            week = QuestWeekDto(start = "2026-12-21", goal = 390, me = 165, panda = 100, pace = 20, chest = "ready"),
            month = QuestMonthDto(month = "2026-12", opened = 12, goal = 20),
        ))).quests!!
        assertEquals(QuestChest(day = "2026-12-21", kind = "all", yesterday = true), quests.chest)
        assertEquals(QuestWeek("2026-12-21", 390, 165, 100, 20, QuestChestState.READY), quests.week)
        assertEquals(QuestMonth("2026-12", opened = 12, goal = 20), quests.month)
        val unknown = CourseMapper.quests(CourseQuestsDto(chest = QuestChestDto(), week = QuestWeekDto(chest = "melted")))
        assertNull(unknown.chest)
        assertEquals(QuestChestState.LOCKED, unknown.week.chest)
    }

    private fun map(
        vararg lessons: CourseLessonDto,
        language: String = "uz",
    ) = CourseMapDto(
        ok = true,
        level = "hsk1",
        units = listOf(
            CourseUnitDto(
                number = 1,
                title = LocalizedText(uz = "1-dars", ru = "Урок 1", tj = "Дарси 1"),
                lessons = lessons.toList(),
            )
        ),
        user = CourseUserDto(name = "Akbar", language = language),
    )
}
