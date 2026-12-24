import unittest
from pathlib import Path

from app.services.course_lesson_mistake_material_service import (
    CourseLessonMistakeMaterialError,
    CourseLessonMistakeMaterialService,
)


class CourseLessonMistakeMaterialServiceTests(unittest.TestCase):
    def test_lesson_client_sends_only_reference_and_selected_material(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")

        self.assertIn("function lessonMaterialRef", html)
        self.assertIn("material_ref:String(c._materialRef)", html)
        self.assertIn("selected_tokens:built", html)
        self.assertNotIn("correct_answer:String(correctAnswer", html)
        self.assertNotIn("question:String(prompt", html)

    def test_hsk30_n1_exit_mistake_is_verified_from_server_json(self):
        items = CourseLessonMistakeMaterialService.canonicalize_items(
            level="nhsk1",
            lesson_order=4,
            lang="uz",
            items=[
                {
                    "material_ref": "lesson:nhsk1:4:section:3:card:1",
                    "selected_index": 0,
                    "question": "FORGED QUESTION",
                    "correct_answer": "FORGED ANSWER",
                },
                {
                    "material_ref": "lesson:nhsk1:4:section:3:card:1",
                    "selected_index": 1,  # duplicate ref cannot erase the wrong answer
                },
            ],
        )
        self.assertEqual(len(items), 1)
        wrong = items[0]
        self.assertEqual(wrong["correct_answer"], "老师，您好！")
        self.assertEqual(wrong["selected_answer"], "老师，再见！")
        self.assertEqual(wrong["format"], "quick_quiz")
        self.assertEqual(wrong["material"]["source"]["level"], "nhsk1")
        self.assertNotEqual(wrong["question"], "FORGED QUESTION")

    def test_hsk30_n1_retry_audio_mistake_retains_listening_stimulus(self):
        items = CourseLessonMistakeMaterialService.canonicalize_items(
            level="nhsk1",
            lesson_order=4,
            lang="tj",
            items=[
                {
                    "material_ref": "lesson:nhsk1:4:section:4:card:2",
                    "selected_index": 0,
                }
            ],
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["format"], "listening_choice")
        self.assertEqual(items[0]["material"]["audio_text"], "不客气！")

    def test_hsk30_mismatched_and_forged_material_is_rejected(self):
        items = CourseLessonMistakeMaterialService.canonicalize_items(
            level="nhsk1",
            lesson_order=4,
            lang="uz",
            items=[
                {"material_ref": "lesson:hsk1:4:section:3:card:1", "selected_index": 0},
                {"material_ref": "lesson:nhsk2:4:section:3:card:1", "selected_index": 0},
                {"material_ref": "lesson:nhsk1:4:section:3:card:1", "selected_index": 1},
            ],
        )
        self.assertEqual(items, [])

    def test_choice_uses_canonical_source_and_ignores_client_answer_key(self):
        items = CourseLessonMistakeMaterialService.canonicalize_items(
            level="hsk1",
            lesson_order=1,
            lang="uz",
            items=[
                {
                    "material_ref": "lesson:hsk1:1:section:1:card:3",
                    "selected_index": 0,
                    "selected_answer": "siz (rasmiy/hurmat)",
                    "question": "FORGED PROMPT",
                    "correct_answer": "FORGED ANSWER",
                }
            ],
        )

        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["question"], "你 so'zining ma'nosini tanlang:")
        self.assertEqual(item["selected_answer"], "siz (rasmiy/hurmat)")
        self.assertEqual(item["correct_answer"], "sen (birlik)")
        self.assertEqual(item["format"], "meaning_guess")
        self.assertEqual(item["category"], "word")
        self.assertEqual(item["language"], "uz")
        self.assertEqual(item["material"]["material_version"], 2)
        self.assertEqual(
            item["material"]["source"],
            {
                "kind": "lesson",
                "trusted": False,
                "level": "hsk1",
                "lesson": 1,
                "section": 1,
                "card": 3,
                "material_ref": "lesson:hsk1:1:section:1:card:3",
                "source_schema_version": 2,
            },
        )

    def test_learning_result_is_bounded_and_requires_recorded_evidence(self):
        too_long = {
            "question": "你" * 201,
            "correct_answer": "您好",
            "format": "listening_choice",
        }
        listening = {
            "question": "Что прозвучало?",
            "correct_answer": "Привет",
            "format": "listening_choice",
            "audio_text": "你好",
        }
        items = [too_long, listening]
        self.assertEqual(
            {"review": None},
            CourseLessonMistakeMaterialService.learning_result(items, recorded=0),
        )
        self.assertEqual(
            {"review": None},
            CourseLessonMistakeMaterialService.learning_result(items, recorded=1),
        )
        self.assertEqual(
            {"review": {"prompt": "Что прозвучало? · 你好", "correction": "Привет"}},
            CourseLessonMistakeMaterialService.learning_result(items, recorded=2),
        )

    def test_correct_forged_and_out_of_lesson_answers_are_ignored(self):
        items = CourseLessonMistakeMaterialService.canonicalize_items(
            level="hsk1",
            lesson_order=1,
            lang="uz",
            items=[
                {
                    "material_ref": "lesson:hsk1:1:section:1:card:3",
                    "selected_index": 2,
                    "selected_answer": "sen (birlik)",
                },
                {
                    "material_ref": "lesson:hsk1:1:section:1:card:3",
                    "selected_answer": "not in canonical options",
                },
                {
                    "material_ref": "lesson:hsk1:2:section:1:card:3",
                    "selected_index": 0,
                },
            ],
        )

        self.assertEqual(items, [])

    def test_a_phrase_heard_as_blocks_is_checked_against_the_audio(self):
        def heard(tokens):
            lesson = CourseLessonMistakeMaterialService._load_lesson("hsk1", 2)
            section, card_no = next(
                (i, n) for i, section in enumerate(lesson["sections"], 1) if section["section_purpose"] == "practice"
                for n, card in enumerate(section["cards"], 1) if card["type"] == "listening_choice")
            return CourseLessonMistakeMaterialService.canonicalize_items(
                level="hsk1", lesson_order=2, lang="uz",
                items=[{"material_ref": f"lesson:hsk1:2:section:{section}:card:{card_no}", "selected_tokens": tokens}])

        item, = heard(["没", "系", "关"])
        self.assertEqual((item["selected_answer"], item["correct_answer"], item["format"]),
                         ("没系关", "没关系！", "listening_choice"))
        # The right answer, a wrong length and anything but characters are not mistakes.
        for tokens in (["没", "关", "系"], ["没"], ["没", "关", "系", "不"], ["a", "b", "c"], ["没关", "系系"], [], "没系关", [None] * 3):
            self.assertEqual(heard(tokens), [], tokens)

    def test_builder_validates_tokens_and_derives_chinese_sentence(self):
        items = CourseLessonMistakeMaterialService.canonicalize_items(
            level="hsk1",
            lesson_order=1,
            lang="ru",
            items=[
                {
                    "material_ref": "lesson:hsk1:1:section:3:card:1",
                    "selected_tokens": ["好", "你"],
                },
                {
                    "material_ref": "lesson:hsk1:1:section:3:card:1",
                    "selected_tokens": ["坏", "你"],
                },
            ],
        )

        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["selected_answer"], "好 你")
        self.assertEqual(item["correct_answer"], "你 好")
        self.assertEqual(item["question"], "Привет!")
        self.assertEqual(item["sentence"], "你好")
        self.assertEqual(item["material"]["translation"], "Привет!")
        self.assertEqual(item["material"]["answer_tokens"], ["你", "好"])

    def test_reverse_builder_persists_pinyin_language_and_source(self):
        items = CourseLessonMistakeMaterialService.canonicalize_items(
            level="hsk1",
            lesson_order=1,
            lang="tj",
            items=[
                {
                    "material_ref": "lesson:hsk1:1:section:3:card:3",
                    "selected_tokens": ["ту"],
                }
            ],
        )

        self.assertEqual(len(items), 1)
        material = items[0]["material"]
        self.assertEqual(material["language"], "tj")
        self.assertEqual(material["sentence"], "你好")
        # Pinyin maydoni uchala til uchun bitta — unda til so'zi
        # bo'lmasligi kerak. O'q "yoziladi → o'qiladi" ni so'zsiz aytadi.
        self.assertEqual(material["pinyin"], "nǐ hǎo → ní hǎo")
        self.assertEqual(material["source"]["section"], 3)

    def test_match_pairs_uses_canonical_pair_indexes(self):
        items = CourseLessonMistakeMaterialService.canonicalize_items(
            level="hsk1",
            lesson_order=1,
            lang="uz",
            items=[
                {
                    "material_ref": "lesson:hsk1:1:section:1:card:9",
                    "selected_left_index": 0,
                    "selected_right_index": 1,
                    "selected_answer": "FORGED",
                }
            ],
        )

        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["question"], "你 → ?")
        self.assertEqual(item["selected_answer"], "你 → yaxshi, ajoyib")
        self.assertEqual(item["correct_answer"], "你 → sen (birlik)")
        self.assertEqual(item["format"], "match_pairs")
        self.assertEqual(
            item["material"]["pairs"][0],
            {"left": "你", "right": "sen (birlik)"},
        )

    def test_missing_lesson_material_raises_a_bounded_error(self):
        with self.assertRaises(CourseLessonMistakeMaterialError):
            CourseLessonMistakeMaterialService.canonicalize_items(
                level="hsk1",
                lesson_order=999,
                lang="uz",
                items=[],
            )


if __name__ == "__main__":
    unittest.main()
