package com.pomp.hskai.data.lesson

import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.domain.model.BlocksTask
import com.pomp.hskai.domain.model.HanziBlock
import com.pomp.hskai.domain.model.Lesson
import com.pomp.hskai.domain.model.PictureReviewCard
import com.pomp.hskai.domain.model.TypingTask
import com.pomp.hskai.domain.model.WritingTask
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * UIUX-008 `lesson_plan`: the server says which extra practice to leave out
 * for the learner's lesson length and goal, and where the picture deck goes.
 * The same rules are enforced server-side by
 * `tests/test_course_lesson_plan_service.py` and in the Mini App by
 * `tests/e2e/test_lesson_picture_review.py`.
 */
class LessonPlanTest {

    private val json = Json { ignoreUnknownKeys = true }

    @Test
    fun pacingUsesOriginalRefsAfterOmissionsAndNeverChangesLessonCompletion() {
        val ref = "lesson:hsk1:3:section:3:card:1"
        fun deck(refs: String, version: String = "paced_words_v1") = applied(
            """{"version":1,"omit":[{"section_no":2,"card_no":1}],
            "learning_loop":{"delivery_version":"$version","segment_starts":[$refs]}}"""
        ).second
        val lesson = deck(""""$ref"""")
        assertEquals(listOf(4), lesson.segmentStarts)
        assertEquals(7, lesson.cards.size)
        val state = com.pomp.hskai.feature.lesson.LessonUiState(lesson = lesson, cardIndex = 4)
        assertEquals("2/2 · 1/3", state.studyCounter)
        assertEquals("5 / 7", state.copy(isStale = true).studyCounter)
        assertEquals(4f / 7f, state.progress, 0.0001f)
        for (other in listOf(deck(""""$ref","$ref""""), deck(""""$ref"""", "future"), deck("null"))) {
            assertTrue(other.segmentStarts.isEmpty())
            assertEquals(lesson.cards, other.cards)
        }
    }

    private val choice =
        """{"type":"hanzi_choice","prompt":"?","title":"?","options":["你","好"],"correct_index":0,"explanation":"?"}"""

    private fun payload(plan: String?, practice: String = choice): JsonObject = json.parseToJsonElement(
        """
        {"source_lesson":1,"part_no":1,"part_count":1,"checkpoint":false,"title":"1","subtitle":"1",
         "sections":[
          {"section_no":1,"section_purpose":"grammar","cards":[$choice,$choice]},
          {"section_no":2,"section_purpose":"practice","cards":[$practice,$practice,$practice]},
          {"section_no":3,"section_purpose":"retention_review","cards":[$choice,$choice]},
          {"section_no":4,"section_purpose":"learning_exit_check","cards":[$choice]}
         ]${if (plan == null) "" else ""","lesson_plan":$plan"""}}
        """
    ).jsonObject

    private fun word(zh: String, image: String, meaning: String = """{"uz":"$zh-uz","ru":"$zh-ru","tj":"$zh-tj"}""") =
        """{"zh":"$zh","pinyin":"$zh-py","image":"$image","meaning":$meaning}"""

    private fun plan(
        omit: String = "[]",
        anchor: String = """{"section_no":2,"position":"end"}""",
        words: String = "[${word("苹果", "🍎")},${word("猫", "🐈")}]",
        version: Int = 1,
    ) = """{"version":$version,"daily_minutes":10,"omit":$omit,"picture_review":{"anchor":$anchor,"words":$words}}"""

    private fun applied(
        plan: String?,
        language: AppLanguage = AppLanguage.UZBEK,
        practice: String = choice,
        isDrawable: (String) -> Boolean = { true },
    ): Pair<Lesson, Lesson> {
        val body = payload(plan, practice)
        val parsed = LessonParser.parse(payload = body, level = "hsk1", lessonOrder = 3, language = language)
        return parsed to LessonPlan.apply(parsed, body, language, isDrawable)
    }

    private fun refs(lesson: Lesson) = lesson.cards.map { it.materialRef.substringAfter("lesson:hsk1:3:") }

    @Test
    fun `a lesson without a plan is served as it is`() {
        val (parsed, lesson) = applied(null)
        assertSame(parsed, lesson)
    }

    @Test
    fun `an unknown plan version is ignored`() {
        val (parsed, lesson) = applied(plan(omit = """[{"section_no":2,"card_no":1}]""", version = 2))
        assertSame(parsed, lesson)
    }

    @Test
    fun `only practice and review cards are left out and the rest keep their refs`() {
        val (_, lesson) = applied(
            plan(
                omit = """[{"section_no":1,"card_no":1},{"section_no":2,"card_no":2},
                           {"section_no":3,"card_no":1},{"section_no":4,"card_no":1}]""",
                words = "[]",
            )
        )

        // Grammar (section 1) and the exit check (section 4) cannot be trimmed.
        assertEquals(
            listOf(
                "section:1:card:1", "section:1:card:2",
                "section:2:card:1", "section:2:card:3",
                "section:3:card:2",
                "section:4:card:1",
            ),
            refs(lesson),
        )
        assertTrue(lesson.cards.none { it is PictureReviewCard })
    }

    @Test
    fun `the deck goes to the end or the start of its anchor section`() {
        val (_, atEnd) = applied(plan())
        val endIndex = atEnd.cards.indexOfFirst { it is PictureReviewCard }
        assertEquals(5, endIndex)
        assertEquals("picture_review", refs(atEnd)[endIndex])
        assertEquals("section:3:card:1", refs(atEnd)[endIndex + 1])

        val (_, atStart) = applied(plan(anchor = """{"section_no":3,"position":"start"}"""))
        val startIndex = atStart.cards.indexOfFirst { it is PictureReviewCard }
        assertEquals("section:2:card:3", refs(atStart)[startIndex - 1])
        assertEquals("section:3:card:1", refs(atStart)[startIndex + 1])
        assertEquals(1, atStart.cards.count { it is PictureReviewCard })
    }

    @Test
    fun `the deck never lands in the exit check`() {
        val (_, lesson) = applied(plan(anchor = """{"section_no":4,"position":"start"}"""))
        assertTrue(lesson.cards.none { it is PictureReviewCard })
    }

    @Test
    fun `words this device cannot draw, duplicates and anything past ten are dropped`() {
        val many = (1..14).joinToString(",") { word("字$it", "🟢") }
        val (_, lesson) = applied(
            plan(words = "[${word("猫", "🐈")},${word("猫", "🐱")},${word("书", "📕")},${word("空", "")},$many]"),
            isDrawable = { it != "📕" },
        )
        val deck = lesson.cards.filterIsInstance<PictureReviewCard>().single()

        assertEquals(LessonPlan.MAX_WORDS, deck.words.size)
        assertEquals("猫", deck.words.first().hanzi)
        assertEquals("🐈", deck.words.first().image)
        assertFalse(deck.words.any { it.hanzi == "书" || it.hanzi == "空" })
        assertEquals(deck.words.size, deck.words.map { it.hanzi }.toSet().size)
    }

    @Test
    fun `a deck with no drawable word is not added`() {
        val (_, lesson) = applied(plan(), isDrawable = { false })
        assertTrue(lesson.cards.none { it is PictureReviewCard })
    }

    @Test
    fun `the meaning follows the learner language`() {
        val (_, lesson) = applied(plan(), language = AppLanguage.RUSSIAN)
        val deck = lesson.cards.filterIsInstance<PictureReviewCard>().single()
        assertEquals("苹果-ru", deck.words.first().meaning)
        assertEquals("苹果-py", deck.words.first().pinyin)
    }

    @Test
    fun `a malformed plan leaves the lesson whole`() {
        val (parsed, lesson) = applied("""{"version":1,"omit":"all","picture_review":[]}""")
        assertEquals(refs(parsed), refs(lesson))
        assertNull(lesson.cards.firstOrNull { it is PictureReviewCard })
    }

    /* ---------- Learning Loop (task 3.4) ---------- */

    private fun loopPlan(
        itemId: String = "hsk1.l3.scene.1",
        family: String = "scene",
        afterRef: String = "lesson:hsk1:3:section:2:card:2",
        omit: String = "[]",
    ) = """{"version":1,"omit":$omit,"learning_loop":{"version":1,"items":[{"item_id":"$itemId","family":"$family"}],"anchor":{"after_ref":"$afterRef"}}}"""

    @Test
    fun `a learning loop item is kept with its family purpose and anchor card`() {
        val (_, scene) = applied(loopPlan())
        assertEquals("hsk1.l3.scene.1", scene.learningLoop?.itemId)
        assertEquals("formative", scene.learningLoop?.purpose)
        assertEquals("lesson:hsk1:3:section:2:card:2", scene.learningLoop?.anchorRef)

        val (_, mission) = applied(loopPlan(family = "mission"))
        assertEquals("mission", mission.learningLoop?.purpose)
    }

    @Test
    fun `a learning loop item that this client cannot place keeps the base lesson`() {
        // An older payload, an unknown family, a bad id and a missing anchor.
        assertNull(applied(null).second.learningLoop)
        assertNull(applied(loopPlan(family = "probe")).second.learningLoop)
        assertNull(applied(loopPlan(itemId = "bad id with spaces")).second.learningLoop)
        assertNull(applied(loopPlan(afterRef = "lesson:hsk1:3:section:9:card:1")).second.learningLoop)
        // The anchor card the plan itself leaves out is no anchor either.
        val omitted = applied(loopPlan(omit = """[{"section_no":2,"card_no":2}]""")).second
        assertNull(omitted.learningLoop)
    }

    /* ---------- The common probe (task 4.1) ---------- */

    private fun probeBlock(
        itemId: String = "hsk1.l3.p1.probe.2",
        purpose: String = "probe_immediate",
        ref: String = "probe:$itemId",
        order: String = "3",
        afterRef: String = "lesson:hsk1:3:section:2:card:2",
    ) = """"probe":{"item_id":"$itemId","purpose":"$purpose","level":"hsk1","lesson_order":$order,"ref":"$ref",""" +
        """"policy":"learning_loop_probe_v1","anchor":{"after_ref":"$afterRef"}}"""

    private fun probePlan(probe: String = probeBlock(), items: String = "[]", afterRef: String? = null) =
        """{"version":1,"omit":[],"learning_loop":{"version":1,"items":$items""" +
            (afterRef?.let { ""","anchor":{"after_ref":"$it"}""" } ?: "") + """,$probe}}"""

    @Test
    fun `a common probe is kept with its purpose, part and teaching anchor`() {
        val (_, lesson) = applied(probePlan())
        val probe = lesson.learningLoopProbe!!
        assertEquals("hsk1.l3.p1.probe.2", probe.itemId)
        assertEquals("probe_immediate", probe.purpose)
        assertEquals("hsk1" to 3, probe.level to probe.lessonOrder)
        assertTrue(probe.isProbe)
        assertEquals("lesson:hsk1:3:section:2:card:2", probe.anchorRef)
        assertNull("control: no treatment", lesson.learningLoop)

        // A delayed probe measures an earlier part.
        val delayed = applied(probePlan(probeBlock(purpose = "probe_delayed", order = "1"))).second.learningLoopProbe
        assertEquals("probe_delayed" to 1, delayed?.purpose to delayed?.lessonOrder)
    }

    @Test
    fun `a treatment placed after the probe is kept only with that probe`() {
        val items = """[{"item_id":"hsk1.l3.mission.1","family":"mission"}]"""
        val (_, both) = applied(probePlan(items = items, afterRef = "probe:hsk1.l3.p1.probe.2"))
        assertEquals("probe:hsk1.l3.p1.probe.2", both.learningLoop?.anchorRef)
        assertEquals("mission", both.learningLoop?.purpose)

        val orphan = """{"version":1,"omit":[],"learning_loop":{"version":1,"items":$items,"anchor":{"after_ref":"probe:hsk1.l3.p1.probe.2"}}}"""
        assertNull(applied(orphan).second.learningLoop)
        val other = applied(probePlan(probeBlock(itemId = "hsk1.l3.p1.probe.3"), items, "probe:hsk1.l3.p1.probe.2")).second
        assertNull(other.learningLoop)
        assertEquals("hsk1.l3.p1.probe.3", other.learningLoopProbe?.itemId)
    }

    @Test
    fun `a probe this client cannot place is not taken and is never a card`() {
        assertNull(applied(probePlan(probeBlock(purpose = "mission"))).second.learningLoopProbe)
        assertNull(applied(probePlan(probeBlock(itemId = "hsk1.l3.scene.1"))).second.learningLoopProbe)
        assertNull(applied(probePlan(probeBlock(ref = "probe:hsk1.l3.p1.probe.9"))).second.learningLoopProbe)
        assertNull(applied(probePlan(probeBlock(order = "\"3\""))).second.learningLoopProbe)
        assertNull(applied(probePlan(probeBlock(order = "0"))).second.learningLoopProbe)
        assertNull(applied(probePlan(probeBlock(afterRef = "lesson:hsk1:3:section:9:card:1"))).second.learningLoopProbe)
        val (_, without) = applied("""{"version":1,"omit":[]}""")
        assertEquals(refs(without), refs(applied(probePlan()).second))
    }

    @Test
    fun `the learning loop never changes the cards themselves`() {
        val (_, withLoop) = applied(loopPlan())
        val (_, without) = applied("""{"version":1,"omit":[]}""")
        assertEquals(refs(without), refs(withLoop))
    }

    // ------------------------------------------------------ drawing cards

    private val strokes = """"strokes":["M 1 2 L 3 4 Z","M 5 6 Q 7 8 9 10 Z"],"medians":[[[1,2],[3,4]],[[5,6],[7,8]]]"""

    private fun writing(
        place: String = """"section_no":2,"card_no":3""",
        body: String = strokes,
        char: String = "你",
        given: Int = 0,
        mode: String = "trace",
        version: Int = 1,
    ) = applied(
        """{"version":1,"omit":[{"section_no":2,"card_no":1}],"writing":{"version":$version,"cards":[
            {"mode":"$mode",$place,"char":"$char","zh":"你好","pinyin":"nǐ hǎo","meaning":{"uz":"salom","ru":"привет","tj":"салом"},"given":$given,$body}]}}""",
        language = AppLanguage.RUSSIAN,
    ).second

    @Test
    fun `a drawing stands on an ordinary card and the deck keeps its length`() {
        val lesson = writing()
        val (ref, standIn) = lesson.writing.entries.single()
        val task = standIn as WritingTask
        assertEquals("lesson:hsk1:3:section:2:card:3", ref)
        assertEquals(7, lesson.cards.size)
        assertEquals(1, lesson.cards.count { it.materialRef == ref })
        assertEquals("привет", task.meaning)
        assertEquals(2, task.outlines.size)
        assertEquals(1f to 2f, task.medians[0][0])
        assertFalse(task.recall)
        assertTrue((writing(mode = "recall", given = 1).writing.values.single() as WritingTask).recall)
    }

    @Test
    fun `a drawing with no place or damaged strokes is dropped`() {
        val damaged = listOf(
            writing(place = """"section_no":2,"card_no":1"""), // left out by the plan
            writing(place = """"section_no":1,"card_no":1"""), // teaching is never replaced
            writing(place = """"section_no":4,"card_no":1"""), // nor is a final check
            writing(char = "再"),
            writing(given = 2),
            writing(mode = "free"),
            writing(version = 2),
            writing(body = """"strokes":["M 1 2 L 3 4 Z"],"medians":[]"""),
            writing(body = """"strokes":["<svg>"],"medians":[[[1,2],[3,4]]]"""),
            writing(body = """"strokes":["M 1 2 Z"],"medians":[[[1,"x"],[3,4]]]"""),
        )
        damaged.forEach { lesson ->
            assertTrue(lesson.writing.isEmpty())
            assertEquals(7, lesson.cards.size)
        }
    }

    private fun words(card: String, type: String = "listening_choice") = applied(
        """{"version":1,"omit":[],"writing":{"version":1,"cards":[{"section_no":2,"card_no":2,$card}]}}""",
        practice = """{"type":"$type","prompt":"?","title":"?","audio_text":"没关系！","options":["没关系！","好"],"correct_index":0,"explanation":"?"}""",
    ).second.writing.values.singleOrNull()

    @Test
    fun `a typed word is characters only`() {
        assertEquals(TypingTask("高兴", "gāoxìng"), words(""""mode":"type","zh":"高兴","pinyin":"gāoxìng"""", type = "hanzi_choice"))
        listOf("", "gao", "高 兴", "高兴!").forEach { zh ->
            assertNull(zh, words(""""mode":"type","zh":"$zh","pinyin":"x""""))
        }
    }

    @Test
    fun `blocks stand only on a listening card and can say its phrase`() {
        fun blocks(answer: String = """["没","关","系"]""", bank: String = "关没不系", type: String = "listening_choice") = words(
            """"mode":"blocks","zh":"没关系！","pinyin":"Méi guānxi!","answer":$answer,
            "blocks":[${bank.map { """{"zh":"$it","pinyin":"p"}""" }.joinToString(",")}]""", type,
        )
        assertEquals(
            BlocksTask("没关系！", listOf("没", "关", "系"), "关没不系".map { HanziBlock(it.toString(), "p") }),
            blocks(),
        )
        assertNull("another card is not a listening one", blocks(type = "hanzi_choice"))
        assertNull("a block is missing", blocks(bank = "关不系好"))
        assertNull("nothing to choose from", blocks(bank = "关没系"))
        assertNull("another phrase", blocks(answer = """["没","系","关"]"""))
        assertNull("not characters", blocks(bank = "关没a系"))
        assertNull(blocks(answer = "[]"))
    }
}
