package com.pomp.hskai.data.repository

import com.pomp.hskai.data.api.MistakeReviewKeyDto
import com.pomp.hskai.data.api.MistakeReviewQuestionDto
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.decodeFromJsonElement
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * NXT-001 3.7: the phone grades with the server's exact rule.
 *
 * `local-grading-parity.json` holds verdicts the server itself gave (both
 * graders, every drill format, the whitespace cases), recorded by
 * `android/tools/build_local_grading_fixture.py`. Each case is graded here
 * from what the phone receives and must get the same verdict; `null` means
 * the server rejects the answer, so the phone must not grade it either.
 */
class LocalGradingParityTest {

    private val json = Json { ignoreUnknownKeys = true }

    private fun cases(): JsonArray {
        val text = requireNotNull(javaClass.classLoader?.getResource("local-grading-parity.json")) {
            "run android/tools/build_local_grading_fixture.py"
        }.readText()
        return json.parseToJsonElement(text).jsonObject.getValue("cases").jsonArray
    }

    private fun grade(question: MistakeReviewQuestionDto, answer: JsonElement): Boolean? = when (answer) {
        is JsonArray -> LocalGrading.grade(question, null, answer.map { it.jsonPrimitive.content })
        else -> LocalGrading.grade(question, answer.jsonPrimitive.int, null)
    }?.correct

    @Test
    fun `every recorded server verdict is reproduced on the phone`() {
        val all = cases()
        val formats = mutableSetOf<String>()
        val graders = mutableSetOf<String>()
        val mismatches = all.mapNotNull { element ->
            val case = element.jsonObject
            val question = json.decodeFromJsonElement<MistakeReviewQuestionDto>(case.getValue("question"))
            formats += question.format
            graders += case.getValue("grader").jsonPrimitive.content
            val expected = (case.getValue("verdict") as? JsonPrimitive)?.takeUnless { it is JsonNull }?.booleanOrNull
            val actual = grade(question, case.getValue("answer"))
            if (actual == expected) null else "${question.id} ${case["answer"]}: phone=$actual server=$expected"
        }
        assertEquals(emptyList<String>(), mismatches.take(10))
        assertTrue("both server graders are covered", graders.containsAll(setOf("adaptive", "mistakes")))
        assertTrue("every drill format is covered", formats.containsAll(MISTAKE_REVIEW_FORMATS))
        assertTrue(all.size > 400)
    }

    @Test
    fun `without a key, or for the other answer kind, the phone leaves it to the server`() {
        val choice = MistakeReviewQuestionDto(id = "q", format = "meaning_choice", options = listOf("a", "b", "c"))
        assertNull(LocalGrading.grade(choice, 1, null))
        val keyed = choice.copy(key = MistakeReviewKeyDto(answerIndex = 2, correctAnswer = "c"))
        assertEquals(LocalVerdict(correct = true, correctIndex = 2, correctAnswer = "c", explanation = ""), LocalGrading.grade(keyed, 2, null))
        assertNull(LocalGrading.grade(keyed, 3, null))
        assertNull(LocalGrading.grade(keyed, null, listOf("c")))
        assertNull(LocalGrading.grade(keyed.copy(key = MistakeReviewKeyDto(answerIndex = 5)), 0, null))

        val builder = MistakeReviewQuestionDto(
            id = "b", format = "sentence_builder", tokens = listOf("学生", "是", "我"),
            key = MistakeReviewKeyDto(answerTokens = listOf("我", "是", "学生"), correctAnswer = "我是学生"),
        )
        assertEquals(true, LocalGrading.grade(builder, null, listOf("我", "是", "学生"))?.correct)
        assertEquals(false, LocalGrading.grade(builder, null, listOf("学生", "是", "我"))?.correct)
        assertNull("an incomplete line is rejected", LocalGrading.grade(builder, null, listOf("我", "是")))
        assertNull("a tile not shown is rejected", LocalGrading.grade(builder, null, listOf("我", "是", "老师")))
        assertNull(LocalGrading.grade(builder, 0, null))
    }

    @Test
    fun `a token is trimmed and cut like the server's text helper`() {
        assertEquals("我 是", LocalGrading.token("　 我\t\n是 "))
        assertEquals("我﻿", LocalGrading.token("我﻿"))
        val astral = "𠀀".repeat(201)
        assertEquals("200 code points, not 200 chars", 200, LocalGrading.token(astral).let { it.codePointCount(0, it.length) })
    }
}
