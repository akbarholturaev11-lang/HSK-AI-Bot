from collections import Counter
import json
from pathlib import Path
import unittest

from scripts.course_ru_builder_review import blob, encode, entries, replace, reviewed_target_matches
from scripts.i18n_baseline_guard import before_hsk1_corrections, before_welcome_correction, hsk1_corrections

ROOT = Path(__file__).resolve().parents[1]


class RussianBuilderReviewTests(unittest.TestCase):
    def test_exact_fifteen_fixes_are_reproducible_and_preserve_frozen_source(self):
        reviews = entries(ROOT)
        self.assertEqual(len(reviews), 15)
        self.assertNotIn("app/static/course_v3_data/nhsk1/lesson_04.json", reviews)
        baseline = json.loads((ROOT / "localization/baselines/source_git_blobs.json").read_bytes())
        original_blobs = {entry["path"]: entry["git_blob_sha1"] for entry in baseline["sources"]["lessons"]}
        for filename, review in reviews.items():
            with self.subTest(filename=filename):
                # The two later corrections (2026-12-25: HSK 1 and 不客气) have their own review and proof.
                raw = before_hsk1_corrections(filename, (ROOT / filename).read_bytes(), hsk1_corrections(ROOT))
                raw = before_welcome_correction(filename, raw) or raw
                original = replace(raw, filename, review, backwards=True)
                self.assertEqual(blob(original), original_blobs[filename])
                self.assertEqual(replace(original, filename, review), raw)
                answer = review["after"]["answer_tokens"]
                self.assertFalse(Counter(answer) - Counter(review["after"]["tokens"]))
                self.assertNotEqual(answer[::-1], answer)
                self.assertNotEqual(review["before"]["answer_tokens"], answer)

    def test_rejects_non_russian_and_unrelated_changes(self):
        filename, review = next(iter(entries(ROOT).items()))
        raw = (ROOT / filename).read_bytes()
        expected = review["baseline_git_blob_sha1"]
        self.assertTrue(reviewed_target_matches(filename, raw, expected, review))
        lesson = json.loads(raw)
        lesson["title"] += "unexpected"
        self.assertFalse(reviewed_target_matches(filename, encode(lesson), expected, review))
        lesson = json.loads(raw)
        section = next(s for s in lesson["sections"] if s["section_no"] == review["section"])
        section["cards"][review["card"] - 1]["answer_tokens"]["tj"].append("unexpected")
        self.assertFalse(reviewed_target_matches(filename, encode(lesson), expected, review))
        self.assertFalse(reviewed_target_matches(filename, raw, "0" * 40, review))

    def test_no_inline_editorial_parentheses_remain_in_russian_builder_answers(self):
        for path in (ROOT / "app/static/course_v3_data").glob("*/lesson_*.json"):
            data = json.loads(path.read_bytes())
            for section in data.get("sections", []):
                for card in section.get("cards", []):
                    if card.get("type") == "reverse_builder":
                        for token in (card.get("answer_tokens") or {}).get("ru", []):
                            self.assertNotRegex(token, r"[()]", str(path))
