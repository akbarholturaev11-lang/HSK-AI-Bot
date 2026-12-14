package com.pomp.hskai.feature.lesson

import com.pomp.hskai.core.design.components.PandaGesture
import com.pomp.hskai.core.design.components.PandaPose
import com.pomp.hskai.core.design.components.poseAt
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.GrammarCard
import com.pomp.hskai.domain.model.MatchPairsCard
import com.pomp.hskai.domain.model.NewWordCard
import com.pomp.hskai.domain.model.PronunciationCard
import com.pomp.hskai.domain.model.ReverseBuilderCard
import com.pomp.hskai.domain.model.SentenceBuilderCard
import com.pomp.hskai.domain.model.UnsupportedCard
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LessonCharacterParityTest {

    @Test
    fun card_roles_match_the_mini_app_cast() {
        assertEquals(
            LessonCharacter.Crane,
            lessonCharacterFor(
                GrammarCard(
                    materialRef = "grammar",
                    number = 1,
                    title = "Grammar",
                    titleZh = "语法",
                    rule = "rule",
                    examples = emptyList(),
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Monkey,
            lessonCharacterFor(
                SentenceBuilderCard(
                    materialRef = "builder",
                    promptSentence = "prompt",
                    tokens = listOf("我", "好"),
                    answerTokens = listOf("我", "好"),
                    explanation = "",
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Monkey,
            lessonCharacterFor(
                ReverseBuilderCard(
                    materialRef = "reverse",
                    hanzi = "你好",
                    pinyin = "nǐ hǎo",
                    translation = "salom",
                    tokens = listOf("salom"),
                    answerTokens = listOf("salom"),
                    explanation = "",
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Monkey,
            lessonCharacterFor(
                MatchPairsCard(
                    materialRef = "match",
                    pairs = listOf("你" to "sen"),
                    explanation = "",
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Panda,
            lessonCharacterFor(
                ChoiceCard(
                    materialRef = "choice",
                    kind = ChoiceKind.MEANING,
                    title = "Choose",
                    prompt = "你",
                    options = listOf("sen", "men"),
                    correctIndex = 0,
                    explanation = "",
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Crane,
            lessonCharacterFor(
                ChoiceCard(
                    materialRef = "gap",
                    kind = ChoiceKind.GAP_FILL,
                    title = "Fill",
                    prompt = "我____学生",
                    options = listOf("是", "有"),
                    correctIndex = 0,
                    explanation = "",
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Monkey,
            lessonCharacterFor(
                ChoiceCard(
                    materialRef = "dialog",
                    kind = ChoiceKind.DIALOG_CLOZE,
                    title = "Dialog",
                    prompt = "你好",
                    options = listOf("你好", "再见"),
                    correctIndex = 0,
                    explanation = "",
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Rabbit,
            lessonCharacterFor(
                ChoiceCard(
                    materialRef = "review",
                    kind = ChoiceKind.MEANING,
                    title = "Review",
                    prompt = "学",
                    options = listOf("o‘rganmoq", "yemoq"),
                    correctIndex = 0,
                    explanation = "",
                    reviewOrigin = "previous",
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Panda,
            lessonCharacterFor(
                NewWordCard(
                    materialRef = "word",
                    number = 1,
                    hanzi = "胖",
                    pinyin = "pàng",
                    partOfSpeech = "adj.",
                    meaning = "semiz",
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Panda,
            lessonCharacterFor(
                PronunciationCard(
                    materialRef = "pronunciation",
                    phrase = "胖",
                    pinyin = "pàng",
                    translation = "semiz",
                ),
            ),
        )
        assertEquals(
            LessonCharacter.Panda,
            lessonCharacterFor(
                UnsupportedCard(
                    materialRef = "future",
                    rawType = "future_card",
                ),
            ),
        )
    }

    @Test
    fun feedback_reactions_match_the_mini_app_heart_rules() {
        assertEquals(LessonCharacterReaction.Jump, lessonReactionFor(correct = true, hearts = 5, streak = 3))
        assertEquals(LessonCharacterReaction.Celebrate, lessonReactionFor(correct = true, hearts = 5, streak = 4))
        assertEquals(LessonCharacterReaction.Wrong, lessonReactionFor(correct = false, hearts = 4, streak = 0))
        assertEquals(LessonCharacterReaction.OneHeart, lessonReactionFor(correct = false, hearts = 1, streak = 0))
        assertEquals(LessonCharacterReaction.Wrong, lessonReactionFor(correct = false, hearts = 0, streak = 0))
    }

    private val choice = ChoiceCard("choice", ChoiceKind.MEANING, "Choose", "你", listOf("sen", "men"), 0, "")
    private val spoken = PronunciationCard("speak", "胖", "pàng", "semiz")
    private fun checked(count: Int) = LessonUiState(
        answer = AnswerState.Checked(true, ""),
        correctCount = count,
        gradedAnswered = count,
        answerStreak = count,
    )

    @Test
    fun only_a_new_graded_fourth_hit_gets_the_streak() {
        val gestures = (1..5).map { lessonPandaGesture(LessonCharacter.Panda, choice, checked(it), false) }
        assertEquals(
            listOf(PandaGesture.Nod, PandaGesture.Hop, PandaGesture.Nod, PandaGesture.Streak, PandaGesture.Nod),
            gestures,
        )
        val before = checked(4)
        assertEquals(PandaGesture.Nod, lessonPandaGesture(LessonCharacter.Panda, spoken, before, false))
        val next = before.copy(answer = AnswerState.Unanswered, cardIndex = 4)
        assertEquals(PandaGesture.LookRight, lessonPandaGesture(LessonCharacter.Panda, choice, next, false))
        assertEquals(PandaGesture.Still, lessonPandaGesture(LessonCharacter.Panda, choice, before, true))
        assertNull(lessonPandaGesture(LessonCharacter.Rabbit, choice, before, false))
        assertNull(lessonPandaGesture(LessonCharacter.Monkey, choice, before, false))
    }

    @Test
    fun speech_cannot_override_a_verdict_or_create_one() {
        val recording = LessonUiState(isPronunciationRecording = true)
        val scoring = LessonUiState(isPronunciationScoring = true)
        assertEquals(PandaGesture.Listen, lessonPandaGesture(LessonCharacter.Panda, spoken, recording, false))
        assertEquals(PandaGesture.Think, lessonPandaGesture(LessonCharacter.Panda, spoken, scoring, false))
        val wrong = scoring.copy(answer = AnswerState.Checked(false, ""), gradedAnswered = 1)
        assertEquals(PandaGesture.EncourageRight, lessonPandaGesture(LessonCharacter.Panda, choice, wrong, false))
        assertEquals(
            PandaGesture.EncourageLeft,
            lessonPandaGesture(LessonCharacter.Panda, choice, wrong.copy(gradedAnswered = 2), false),
        )
        assertNull(lessonPandaGesture(LessonCharacter.Rabbit, choice, wrong.copy(hearts = 1), false))
        assertEquals(PandaGesture.Still, lessonPandaGesture(LessonCharacter.Panda, spoken, recording, true))
    }

    @Test
    fun rig_is_bounded_and_settles_for_every_gesture() {
        for (gesture in PandaGesture.entries) {
            assertEquals(PandaPose(), gesture.poseAt(Float.NaN))
            assertEquals(PandaPose(), gesture.poseAt(-1f))
            assertEquals(PandaPose(), gesture.poseAt(gesture.durationMs.toFloat()))
            assertEquals(PandaPose(), gesture.poseAt(Float.POSITIVE_INFINITY))
            for (ms in 0..gesture.durationMs step 10) {
                val frame = gesture.poseAt(ms.toFloat())
                assertTrue(frame.width in .96f..1.06f && frame.height in .90f..1.03f)
                assertTrue(frame.lid in .07f..1f && frame.shadow in .67f..1.13f)
                assertTrue(frame.tilt in -14.1f..10f && frame.earY in -2.5f..2.1f)
                assertTrue(frame.leftArm in -121f..55f && frame.rightArm in -43f..133f)
                assertTrue(frame.bodyY in -12.1f..0f)
                assertTrue(frame.jaw in .17f..1.14f && frame.rightScale in .75f..1.07f)
            }
        }
    }

    @Test
    fun anticipation_precedes_lift_and_wrong_answer_paws_never_jump() {
        val prep = PandaGesture.Hop.poseAt(115f)
        val air = PandaGesture.Hop.poseAt(230f)
        val landing = PandaGesture.Hop.poseAt(460f)
        assertTrue(prep.height < 1f && prep.bodyY == 0f)
        assertTrue(air.bodyY <= -8.9f && air.shadow < 1f)
        assertTrue(PandaGesture.Hop.poseAt(155f).leftArm < -119f && air.rightArm > 20f)
        val pump = PandaGesture.Nod.poseAt(256f)
        assertTrue(PandaGesture.Nod.poseAt(128f).lean < -6f)
        assertTrue(pump.rightArm < -9f && pump.tilt < -10f && pump.bodyY < -3f)
        assertTrue(landing.width > 1f && landing.shadow > 1f)
        assertTrue(PandaGesture.Streak.poseAt(253f).bodyY < air.bodyY)
        val right = PandaGesture.EncourageRight.poseAt(425f)
        val left = PandaGesture.EncourageLeft.poseAt(425f)
        assertTrue(right.rightArm < -40f && right.leftArm == 0f && right.bodyY == 0f)
        assertTrue(left.leftArm > 40f && left.rightArm == 0f && left.bodyY == 0f)
        assertTrue(PandaGesture.LookRight.poseAt(1581f).lid < .1f)
    }
}
