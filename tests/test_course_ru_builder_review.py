from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import unittest

from scripts.course_ru_builder_review import (
    before_later_corrections, blob, encode, entries, replace, reviewed, reviewed_target_matches,
)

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
                # The later translation corrections (December 2026) have their own review and proof.
                raw = before_later_corrections(filename, (ROOT / filename).read_bytes())
                original = replace(raw, filename, review, backwards=True)
                self.assertEqual(blob(original), original_blobs[filename])
                self.assertEqual(replace(original, filename, review), raw)
                answer = review["after"]["answer_tokens"]
                self.assertFalse(Counter(answer) - Counter(review["after"]["tokens"]))
                self.assertNotEqual(answer[::-1], answer)
                self.assertNotEqual(review["before"]["answer_tokens"], answer)

    def test_rejects_non_russian_and_unrelated_changes(self):
        filename, review = next(iter(entries(ROOT).items()))
        raw = before_later_corrections(filename, (ROOT / filename).read_bytes())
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

    def test_the_command_still_proves_every_file(self):
        """It failed for HSK 1 after the 2026-12-25 corrections: it compared the corrected file."""
        done = subprocess.run([sys.executable, "scripts/course_ru_builder_review.py"], cwd=ROOT,
                              capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout), (0, "Verified Russian reverse builders: 15; applied: 0\n"),
                         done.stderr)

    def test_a_lesson_fresh_from_the_generator_gets_its_edit_back(self):
        """HSK 3.0 is regenerated in CI: the seed already has the newer corrections, the tiles do not."""
        for filename, review in entries(ROOT).items():
            if review["level"] != "nhsk1":
                continue
            with self.subTest(filename=filename):
                published = (ROOT / filename).read_bytes()
                fresh = replace(published, filename, review, backwards=True)
                self.assertEqual(reviewed(filename, fresh, review, apply=True), published)
                with self.assertRaises(ValueError):
                    reviewed(filename, fresh, review, apply=False)
                with self.assertRaises(ValueError):
                    reviewed(filename, fresh.replace(b'"uz": "', b'"uz": "x', 1), review, apply=True)

    def test_no_inline_editorial_parentheses_remain_in_russian_builder_answers(self):
        for path in (ROOT / "app/static/course_v3_data").glob("*/lesson_*.json"):
            data = json.loads(path.read_bytes())
            for section in data.get("sections", []):
                for card in section.get("cards", []):
                    if card.get("type") == "reverse_builder":
                        for token in (card.get("answer_tokens") or {}).get("ru", []):
                            self.assertNotRegex(token, r"[()]", str(path))
