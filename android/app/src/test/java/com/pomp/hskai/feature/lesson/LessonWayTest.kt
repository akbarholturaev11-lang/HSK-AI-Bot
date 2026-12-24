package com.pomp.hskai.feature.lesson

import com.pomp.hskai.data.api.LearningLoopMission
import com.pomp.hskai.domain.model.CourseLesson
import com.pomp.hskai.domain.model.CourseUnit
import com.pomp.hskai.domain.model.LessonAccess
import com.pomp.hskai.domain.model.LessonStatus
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** The progress line under the result, and what the step after it does not repeat. */
class LessonWayTest {
    private fun part(order: Int, status: LessonStatus) = CourseLesson(
        order = order, sourceLesson = 1, part = 1, partCount = 1, isCheckpoint = false, status = status,
        access = LessonAccess.Open, hanziPreview = "", pinyinPreview = "", subtitle = "",
    )

    private val units = listOf(
        CourseUnit(1, "1-dars · 你好", listOf(part(1, LessonStatus.DONE), part(2, LessonStatus.DONE))),
        CourseUnit(2, "2-dars · 谢谢", listOf(part(3, LessonStatus.DONE), part(4, LessonStatus.CURRENT), part(5, LessonStatus.LOCKED))),
        CourseUnit(3, "3-dars", listOf(part(6, LessonStatus.LOCKED))),
    )

    @Test
    fun `a part finished now moves the line of its own lesson by one`() {
        assertEquals(LessonWay("2-dars · 谢谢", done = 2, from = 1, total = 3), LessonWay.of(units, units[1].lessons[1]))
    }

    @Test
    fun `a finished part studied again moves nothing`() {
        assertEquals(LessonWay("1-dars · 你好", done = 2, from = 2, total = 2), LessonWay.of(units, units[0].lessons[0]))
    }

    @Test
    fun `a lesson of one part or one that is not on the map has no line`() {
        assertNull(LessonWay.of(units, units[2].lessons[0]))
        assertNull(LessonWay.of(units, part(9, LessonStatus.CURRENT)))
    }

    @Test
    fun `the sentence is left out when the card below says the same`() {
        fun mission(statement: String, translation: String) =
            LearningLoopMission(statement, demonstrated = false, tiles = false, zh = "本来", pinyin = "běnlái", translation = translation)
        assertEquals("", mission("Я узнаю китайское слово со значением «изначально, вообще-то».", "изначально, вообще-то").sentence())
        assertEquals("Rahmatga javob bera olaman.", mission("Rahmatga javob bera olaman.", "Hechqisi yo'q!").sentence())
        assertEquals("S", mission("S", "").sentence())
    }
}
