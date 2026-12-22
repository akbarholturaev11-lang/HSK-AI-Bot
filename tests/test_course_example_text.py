"""Every Chinese sentence a lesson teaches or asks about comes with help.

nhsk2 went live with 136 bare Chinese grammar examples: learners saw a sentence
without pinyin or translation, and 48 quizzes asked about an empty «».
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from scripts import gen_course_v3_from_seed as generator
from scripts.course_nhsk2_example_review import (
    blob, build, encode, manifest, original_source_root, reviewed_target_matches,
)
from scripts.i18n_editor_semantic_guard import (
    AMBIGUOUS_PRECIPITATION_EXAMPLE, RUSSIAN_GENDER_PLACEHOLDER, SNOW_REQUIRED, SPECIFIC_WEATHER,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "app/static/course_v3_data"
LEVELS = ("hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3")
LANGS = ("uz", "ru", "tj")


def missing_text(lesson: dict) -> list[str]:
    """Places where the learner would see a sentence or a question without help."""
    found = []

    def need(where: str, pinyin, texts: dict) -> None:
        for name, text in (("pinyin", pinyin), *((lang, texts.get(lang)) for lang in LANGS)):
            if not str(text or "").strip() or "«»" in str(text):
                found.append(f"{where}: {name}")

    for grammar in lesson["grammar"]:
        for example in grammar["examples"]:
            need(f"grammar {example['zh']}", example["pinyin"], example["translation"])
    for section in lesson["sections"]:
        for number, card in enumerate(section["cards"], 1):
            where = f"section {section['section_no']} card {number} {card['type']}"
            if card["type"] == "_grammar":
                for example in card["g"]["examples"]:
                    need(f"{where} {example['zh']}", example["pinyin"], example["translation"])
            for field in ("prompt", "sentence", "translation", "explanation"):
                if isinstance(card.get(field), dict):
                    need(f"{where} {field}", "-", card[field])
    return found


class CourseExampleTextTests(unittest.TestCase):
    def test_no_lesson_shows_an_example_or_asks_a_question_without_text(self):
        for level in LEVELS:
            lessons = sorted((DATA / level).glob("lesson_*.json"))
            self.assertTrue(lessons, level)
            for path in lessons:
                with self.subTest(lesson=f"{level}/{path.name}"):
                    self.assertEqual(missing_text(json.loads(path.read_bytes())), [])

    def test_the_check_finds_the_original_gap(self):
        with original_source_root() as root:
            found = [item for path in (root / "app/static/course_v3_data/nhsk2").glob("lesson_*.json")
                     for item in missing_text(json.loads(path.read_bytes()))]
        self.assertEqual(sum("quick_quiz prompt: uz" in item for item in found), 48)
        self.assertEqual(sum("sentence_builder sentence: uz" in item for item in found), 35)
        self.assertEqual(sum(item.startswith("grammar ") and item.endswith("pinyin") for item in found), 272)

    def test_generator_refuses_a_quiz_without_translation(self):
        def example(zh, **text):
            return {"zh": zh, "pinyin": "nǐ hǎo", "uz": "Salom", "ru": "Привет", "tj": "Салом", **text}

        for field in ("pinyin", *LANGS):
            examples = [example(zh, **{field: ""}) for zh in ("你好。", "再见。", "谢谢。")]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, f"quick_quiz: .* {field}"):
                generator.make_grammar_meaning_card([{"examples": examples}], set())
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, f"grammar example: .* {field}"):
                generator.build_grammar([{"examples": examples}])
        with self.assertRaisesRegex(ValueError, "sentence_builder"):
            generator.make_builder_card("你好", "nǐ hǎo", {"uz": "", "ru": "", "tj": ""}, {"你", "好"}, [])
        card = generator.make_grammar_meaning_card(
            [{"examples": [example("你好。"), example("再见。"), example("谢谢。")]}], set())
        self.assertEqual(card["prompt"]["uz"], "«Salom» — xitoychada qaysi biri?")


class Nhsk2ExampleReviewTests(unittest.TestCase):
    def test_nhsk2_lessons_are_exactly_what_the_seeds_generate(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [sys.executable, str(ROOT / generator.__name__.replace(".", "/")) + ".py",
                 "--track", "hsk30", "--level", "nhsk2"],
                cwd=tmp, check=True, capture_output=True, timeout=60,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
            generated = {path.name: path.read_bytes() for path in Path(tmp).rglob("lesson_*.json")}
        committed = {path.name: path.read_bytes() for path in (DATA / "nhsk2").glob("lesson_*.json")}
        self.assertEqual(len(committed), 73)
        self.assertEqual(generated, committed)

    def test_only_example_text_differs_from_the_frozen_lessons(self):
        review = manifest(ROOT)
        self.assertEqual((len(review["examples"]), len(review["files"])), (136, 48))
        self.assertEqual(build(ROOT), review)

    def test_an_answer_or_card_order_change_is_not_covered_by_the_review(self):
        review = manifest(ROOT)
        relative, note = next(iter(review["files"].items()))
        frozen = note["baseline_git_blob_sha1"]
        raw = (ROOT / relative).read_bytes()
        self.assertTrue(reviewed_target_matches(raw, frozen, note, review["examples"]))

        def quiz(lesson):
            return next(card for section in lesson["sections"] for card in section["cards"]
                        if card["type"] == "quick_quiz")

        def change_answer(lesson):
            quiz(lesson)["correct_index"] += 1

        def change_options(lesson):
            quiz(lesson)["options"].reverse()

        def change_order(lesson):
            lesson["sections"][1]["cards"].reverse()

        for change in (change_answer, change_options, change_order):
            lesson = json.loads(raw)
            change(lesson)
            changed = encode(lesson)
            repinned = {**note, "reviewed_git_blob_sha1": blob(changed)}
            with self.subTest(change=change.__name__):
                self.assertFalse(reviewed_target_matches(changed, frozen, repinned, review["examples"]))

    def test_seed_examples_follow_the_language_rules(self):
        dialogue = {}
        examples = []
        for order in range(1, 16):
            seed = generator.load_seed_lesson("nhsk2", order)
            for block in json.loads(seed["dialogue_json"]):
                for line in block["dialogue"]:
                    dialogue[line["zh"]] = line["pinyin"]
            examples += [ex for grammar in json.loads(seed["grammar_json"]) for ex in grammar["examples"]]
        self.assertEqual(len(examples), 165)
        for ex in examples:
            with self.subTest(zh=ex["zh"]):
                # The same sentence in a dialogue is read the same way.
                self.assertEqual(ex["pinyin"], dialogue.get(ex["zh"], ex["pinyin"]))
                self.assertNotRegex(ex["uz"], r"[А-Яа-яЁё]")
                self.assertNotRegex(ex["ru"] + ex["tj"], r"[A-Za-z]")
                self.assertNotRegex(ex["ru"], RUSSIAN_GENDER_PLACEHOLDER)
                self.assertFalse(re.search(r"[\u4e00-\u9fff«»]", ex["uz"] + ex["ru"] + ex["tj"]))
                # Course names in Tajik: Чэн Тянҷун, Бай Ҷяюэ (not the Russian spelling).
                self.assertNotRegex(ex["tj"], r"Чэнь|Тяньчжун|Цзяюэ")
                for lang in LANGS:
                    if ex["zh"] == AMBIGUOUS_PRECIPITATION_EXAMPLE:
                        self.assertNotRegex(ex[lang], SPECIFIC_WEATHER[lang])
                    if "下雪" in ex["zh"] or "下着雪" in ex["zh"]:
                        self.assertRegex(ex[lang], SNOW_REQUIRED[lang])


if __name__ == "__main__":
    unittest.main()
