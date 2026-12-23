package com.pomp.hskai.feature.practice

import com.pomp.hskai.widget.AndroidWidgetEvent
import java.io.File
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PracticeOpensTest {
    /** The settings of the app's Retrofit encoder (`HskAiApplication`). */
    private val wire = Json { ignoreUnknownKeys = true; explicitNulls = false }

    @Test
    fun `an opening carries only its name, id, section and entry`() {
        val body = wire.encodeToString(practiceOpenEvent(PracticeSection.MISTAKES, PracticeEntry.PROFILE))
        val fields = wire.parseToJsonElement(body).jsonObject
        assertEquals(setOf("event_name", "event_id", "section", "entry"), fields.keys)
        assertEquals("practice_section_opened", fields.getValue("event_name").jsonPrimitive.content)
        assertEquals("mistakes", fields.getValue("section").jsonPrimitive.content)
        assertEquals("profile", fields.getValue("entry").jsonPrimitive.content)
    }

    @Test
    fun `other events keep their old body, so an older server still accepts them`() {
        val body = wire.encodeToString(AndroidWidgetEvent("android_widget_opened"))
        assertEquals(setOf("event_name", "event_id"), wire.parseToJsonElement(body).jsonObject.keys)
    }

    @Test
    fun `every key is one the server route accepts`() {
        val route = generateSequence(File("").absoluteFile) { it.parentFile }
            .map { File(it, "app/api/android_events.py") }.first { it.isFile }.readText()
        (PracticeSection.entries.map { it.key } + PracticeEntry.entries.map { it.key } + PRACTICE_OPEN_EVENT)
            .forEach { assertTrue("$it is not accepted by the server", route.contains("\"$it\"")) }
    }

    @Test
    fun `both drills map to their own section`() {
        assertEquals(PracticeSection.RECOGNITION, DrillMode.RECOGNITION.section)
        assertEquals(PracticeSection.PRONUNCIATION, DrillMode.PRONUNCIATION.section)
    }
}
