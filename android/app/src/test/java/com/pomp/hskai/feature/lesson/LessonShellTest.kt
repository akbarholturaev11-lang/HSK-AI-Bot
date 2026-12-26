package com.pomp.hskai.feature.lesson

import androidx.compose.ui.unit.dp
import com.pomp.hskai.core.design.components.ShellShort
import com.pomp.hskai.core.design.components.shellHeight
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import java.io.File
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The shared card shell's text rules, checked against every real lesson. */
class LessonShellTest {
    @Test
    fun `a short phone is measured without its bars on every Android`() {
        // The same 360 x 640 phone: Android 9 leaves the bars out of the number, Android 15 counts them in.
        assertEquals(568.dp, shellHeight(screenHeightDp = 568, barsDp = 72f, sdk = 28))
        assertEquals(568.dp, shellHeight(screenHeightDp = 640, barsDp = 72f, sdk = 35))
        assertTrue(shellHeight(731, 72f, 35) < ShellShort)
        assertFalse(shellHeight(914, 48f, 36) < ShellShort)
        assertFalse(shellHeight(800, 72f, 36) < ShellShort)
    }

    private val kinds = mapOf(
        "meaning_guess" to ChoiceKind.MEANING,
        "pinyin_choice" to ChoiceKind.PINYIN,
        "translation_choice" to ChoiceKind.TRANSLATION,
        "hanzi_choice" to ChoiceKind.HANZI,
    )

    private fun lessons(): List<File> {
        val root = listOf(File("../app/static/course_v3_data"), File("../../app/static/course_v3_data")).first { it.isDirectory }
        return root.walk().filter { it.name.startsWith("lesson_") && it.extension == "json" }.toList()
    }

    private fun walk(element: JsonElement, visit: (JsonObject) -> Unit) {
        when (element) {
            is JsonObject -> { visit(element); element.values.forEach { walk(it, visit) } }
            is JsonArray -> element.forEach { walk(it, visit) }
            else -> Unit
        }
    }

    private fun JsonObject.text(key: String, language: String): String =
        ((this[key] as? JsonObject)?.get(language) as? JsonPrimitive)?.contentOrNull.orEmpty()

    @Test
    fun `every real question keeps its subject and drops the instruction in three languages`() {
        val instructions = listOf(
            "ma'nosini", "talaffuzini", "xitoycha qaysi", "qaysi ieroglif",
            "по-китайски?", "Какой иероглиф", "Выберите", "ба хитоӣ", "кадом иероглиф", "интихоб кунед",
        )
        var checked = 0
        lessons().forEach { file ->
            walk(Json.parseToJsonElement(file.readText())) { card ->
                val kind = kinds[(card["type"] as? JsonPrimitive)?.contentOrNull] ?: return@walk
                listOf("uz", "ru", "tj").forEach { language ->
                    val prompt = card.text("prompt", language)
                    if (prompt.isBlank()) return@forEach
                    val focus = cardFocus(kind, prompt)
                    assertTrue("$file $prompt", focus.text.isNotBlank() && prompt.contains(focus.text))
                    instructions.forEach { assertFalse("$file: «$prompt» → «${focus.text}»", focus.text.contains(it)) }
                    if (kind == ChoiceKind.MEANING || kind == ChoiceKind.PINYIN) assertTrue(prompt, focus.hanzi)
                    if (kind == ChoiceKind.HANZI) assertFalse("the answer must not be shown: $prompt", focus.hanzi)
                    checked++
                }
            }
        }
        assertTrue("only $checked prompts were read", checked > 10_000)
    }

    @Test
    fun `an unknown question is shown whole`() {
        val prompt = "Dialog oxirida A nima deydi?"
        assertEquals(CardFocus(prompt), cardFocus(ChoiceKind.QUICK_QUIZ, prompt))
        assertEquals("«» — xitoychada qaysi biri?", cardFocus(ChoiceKind.QUICK_QUIZ, "«» — xitoychada qaysi biri?").text)
        assertEquals("好人", cardFocus(ChoiceKind.HANZI, "好人").text)
    }

    @Test
    fun `a grammar title never repeats itself or leaks the Uzbek one`() {
        assertEquals("吗 — so'roq yuklamasi", grammarHeading("吗 — so'roq yuklamasi", "吗 — so'roq gapi"))
        assertEquals("Конструкция 是……的 — выделение времени", grammarHeading("Конструкция 是……的 — выделение времени", "是……的 — Vaqt, joy va usulni ta'kidlash"))
        assertEquals("四声 Чор садо", grammarHeading("Чор садо", "四声"))
        assertEquals("四声", grammarHeading("", "四声"))
    }

    @Test
    fun `a grammar rule is split into the same parts as on the web`() {
        val parts = grammarParts("Gap oxiriga 吗 qo'ysangiz, savol bo'ladi.\nTuzilma: Gap + 吗？\nInkor: 不……吗？\nEslatma.\nMisol:\n你好吗？")
        assertEquals(GrammarParts("Gap oxiriga 吗 qo'ysangiz, savol bo'ladi.", "Gap + 吗？", "不……吗？", listOf("Eslatma.")), parts)
    }

    @Test
    fun `the listening card waits with a listening pose and long text gets smaller type`() {
        val card = ChoiceCard("ref", ChoiceKind.LISTENING, "", "", listOf("a"), 0, "")
        assertEquals(ShellListens, shellPose(card))
        assertEquals(ShellThinks, shellPose(card.copy(kind = ChoiceKind.MEANING)))
        assertTrue(shellTextSize("你").value > shellTextSize("王老师是北京人，李文也是北京人。").value)
        assertTrue(shellTextSize("王老师是北京人，李文也是北京人。").value > shellTextSize("好".repeat(60)).value)
    }
}
