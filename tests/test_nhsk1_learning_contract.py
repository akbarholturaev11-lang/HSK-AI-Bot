"""Regression tests for HSK 3.0 N1 runtime content quality checks."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "hsk30" / "verify_nhsk1_learning_contract.py"
spec = importlib.util.spec_from_file_location("nhsk1_contract", SCRIPT)
contract = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(contract)


def localized(value: str) -> dict[str, str]:
    return {lang: value for lang in ("uz", "ru", "tj")}


def fixture() -> dict:
    return {
        "schema_version": 2, "level": "nhsk1", "lesson_id": 1,
        "source_lesson": 1, "part_no": 1, "part_count": 1,
        "checkpoint": True, "title": "你好", "subtitle": localized("Salom"),
        "active_words": [{"zh": "你好", "pinyin": "nǐ hǎo", "meaning": localized("Salom")}],
        "grammar": [], "dialogues": [], "sections": [
            {"section_no": 1, "section_title": localized("So‘zlar"),
             "section_purpose": "intro", "cards": [
                 {"type": "active_word", "word": {"zh": "你好", "pinyin": "nǐ hǎo", "meaning": localized("Salom")}},
                 {"type": "meaning_guess", "options": [localized("Salom"), localized("Rahmat")],
                  "correct_index": 0, "explanation": localized("你好 — salom")},
             ]},
        ],
    }


class Nhsk1LearningContractTests(unittest.TestCase):
    def test_minimal_compatible_lesson_passes(self):
        errors, warnings = contract.validate_lesson(fixture(), number=1)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_invalid_choice_answer_fails(self):
        lesson = fixture()
        lesson["sections"][0]["cards"][1]["correct_index"] = 4
        errors, _ = contract.validate_lesson(lesson, number=1)
        self.assertTrue(any("correct_index out of range" in x for x in errors))

    def test_invalid_translation_fails(self):
        lesson = fixture()
        del lesson["active_words"][0]["meaning"]["tj"]
        errors, _ = contract.validate_lesson(lesson, number=1)
        self.assertTrue(any("active_words" in x for x in errors))

    def test_duplicate_answers_warn_without_blocking_migration(self):
        lesson = fixture()
        lesson["sections"][0]["cards"][1]["options"][1] = localized("Salom")
        errors, warnings = contract.validate_lesson(lesson, number=1)
        self.assertEqual(errors, [])
        self.assertTrue(any("duplicate" in x for x in warnings))

    def test_builder_rejects_answer_not_in_bank(self):
        errors, _ = contract.validate_card({
            "type": "sentence_builder", "tokens": ["你", "好"],
            "answer_tokens": ["你", "们"], "explanation": localized("你好"),
        }, "test")
        self.assertTrue(any("absent from bank" in x for x in errors))

    def test_n1_pilot_feedback_present_on_all_four_parts(self):
        from scripts.hsk30.apply_learning_overlays import (
            apply_nhsk1_pilot_feedback, validate_pilot_overlay,
        )
        self.assertEqual(validate_pilot_overlay(), 27)
        for part_no in range(1, 5):
            with self.subTest(part=part_no):
                path = Path("app/static/course_v3_data/nhsk1") / f"lesson_{part_no:02d}.json"
                original = json.loads(path.read_text(encoding="utf-8"))
                # Reapplying is idempotent, preserving all card positions and answers.
                enhanced = apply_nhsk1_pilot_feedback(original)
                self.assertEqual(original, enhanced)
                marked = [card for section in original["sections"]
                          for card in section["cards"]
                          if card.get("learning_feedback") == "n1_context_v1"]
                self.assertTrue(marked)
                for card in marked:
                    self.assertTrue(contract.localized(card["explanation"]))
                    self.assertFalse(re.search(
                        r"[А-Яа-яЁёҚқҒғҲҳҶҷӢӣӮӯЎў]", card["explanation"]["uz"],
                    ), "Uzbek teaching text must stay Latin-script")

    def test_russian_teacher_greeting_tiles_accept_the_source_order(self):
        path = Path("app/static/course_v3_data/nhsk1/lesson_04.json")
        lesson = json.loads(path.read_text(encoding="utf-8"))
        card = next(section for section in lesson["sections"] if section["section_no"] == 1)["cards"][4]
        self.assertEqual(card["type"], "reverse_builder")
        self.assertEqual(card["zh"], "老师，您好！")
        self.assertEqual(card["answer_tokens"]["ru"], ["Преподаватель,", "здравствуйте!"])
        self.assertEqual(card["translation"]["ru"], "Преподаватель, здравствуйте!")
        self.assertCountEqual(card["tokens"]["ru"], ["AI", "здравствуйте!", "Сяоюй", "Преподаватель,"])
        self.assertIn("Здравствуйте, преподаватель!", card["explanation"]["ru"])

    def test_russian_teacher_greeting_is_the_only_frozen_content_edit(self):
        from scripts.i18n_baseline_guard import (
            REVIEWED_N1_TEACHER_GREETING, before_course_corrections, course_corrections, git_blob_sha1,
        )
        filename, baseline_sha, reviewed_sha = REVIEWED_N1_TEACHER_GREETING
        # The translation corrections of 2026-12-26 are newer and have their own proof.
        raw = before_course_corrections(filename, Path(filename).read_bytes(), course_corrections(Path(".").resolve()))
        self.assertEqual(git_blob_sha1(raw), reviewed_sha)
        lesson = json.loads(raw)
        card = next(section for section in lesson["sections"] if section["section_no"] == 1)["cards"][4]
        self.assertEqual((card["type"], card["zh"]), ("reverse_builder", "老师，您好！"))
        card["translation"]["ru"] = "Здравствуйте, преподаватель!"
        card["tokens"]["ru"] = ["AI", "Здравствуйте", "Сяоюй", "преподаватель"]
        card["answer_tokens"]["ru"] = ["Здравствуйте", "преподаватель"]
        card["explanation"]["ru"] = "老师，您好！(Lǎoshī, nín hǎo!) — приветствие учителя. 老师 — обращение, 您 — вежливое «Вы»."
        restored = (json.dumps(lesson, ensure_ascii=False, indent=2) + "\n").encode()
        self.assertEqual(git_blob_sha1(restored), baseline_sha)

    def test_n1_overlay_fails_on_reordered_cards(self):
        from scripts.hsk30.apply_learning_overlays import apply_nhsk1_pilot_feedback
        path = Path("app/static/course_v3_data/nhsk1/lesson_01.json")
        lesson = json.loads(path.read_text(encoding="utf-8"))
        # The existing material_ref is positional: changed card order must
        # never silently attach a teaching explanation to another answer.
        lesson["sections"][0]["cards"][2]["correct_index"] = 0
        with self.assertRaisesRegex(ValueError, "target changed"):
            apply_nhsk1_pilot_feedback(lesson)

    def test_n1_miniapp_renders_explanation_for_wrong_choice(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        self.assertIn('c.learning_feedback==="n1_context_v1"||(MAP&&normalizeLevel(MAP.level)==="nhsk1"&&c.explanation)', html)
        self.assertIn('esc(rightText)+" · "+esc(why)', html)
        self.assertIn('c.learning_feedback==="n1_context_v1"?(esc(ans.join(" "))', html)
        self.assertIn("function skipN1PilotRechecks(index)", html)
        self.assertIn("Flow.pilotFailures[card.learning_objective]=!ok", html)
        self.assertIn('var N1_LESSON_CONTENT_REV="n1-learning-check-20261012-v2"', html)
        # b887fe08 made every signed lesson-content read no-store (a superset
        # of the earlier N1-only rule) and keeps the N1 content revision.
        # Learning Loop 3.3 only adds the course capability header beside the Telegram proof.
        self.assertIn('fetch(lessonDataUrl(lv,n),{headers:Object.assign({"X-Telegram-Init-Data":INIT_DATA},loopHeaders()),cache:"no-store"})', html)
        self.assertIn('return level==="nhsk1"?url+"?content_rev="+N1_LESSON_CONTENT_REV:url;', html)

    def test_n1_exit_check_is_append_only_and_android_compatible(self):
        from scripts.hsk30.apply_learning_overlays import apply_nhsk1_pilot_exit_check
        src = json.loads(Path(
            "app/static/course_v3_data/nhsk1/lesson_04.json"
        ).read_text(encoding="utf-8"))
        enhanced = apply_nhsk1_pilot_exit_check(src)
        self.assertEqual(src, enhanced, "The overlay must be reproducible and idempotent")
        self.assertEqual([sec["section_no"] for sec in src["sections"]], [1, 2, 3, 4])
        self.assertEqual(src["sections"][2]["section_purpose"], "learning_exit_check")
        self.assertEqual(src["sections"][3]["section_purpose"], "learning_repair_bank")
        checks = src["sections"][2]["cards"]
        retries = src["sections"][3]["cards"]
        self.assertEqual(
            [card["type"] for card in checks],
            ["quick_quiz", "listening_choice", "sentence_builder"],
        )
        self.assertEqual(len({c["learning_objective"] for c in checks}), 3)
        self.assertTrue(all(c["learning_check"] == "n1_exit_check_v1" for c in checks))
        self.assertEqual(checks[1]["options"][checks[1]["correct_index"]], checks[1]["audio_text"])
        self.assertEqual(checks[2]["answer_tokens"], ["同学", "们", "再见"])
        self.assertEqual([x["learning_objective"] for x in retries], [x["learning_objective"] for x in checks])
        self.assertEqual([x["type"] for x in retries], [x["type"] for x in checks])
        self.assertEqual(retries[1]["audio_text"], "不客气！")
        # Existing Mini App and Android use these same three standard card
        # types. An appended section keeps every old material_ref unchanged.
        original = src.copy()
        original["sections"] = src["sections"][:2]
        self.assertEqual(original["sections"], enhanced["sections"][:2])

    def test_n1_exit_check_rejects_conflicting_section(self):
        from scripts.hsk30.apply_learning_overlays import apply_nhsk1_pilot_exit_check
        data = json.loads(Path(
            "app/static/course_v3_data/nhsk1/lesson_04.json"
        ).read_text(encoding="utf-8"))
        data["sections"][2]["cards"][0]["correct_index"] = 0
        with self.assertRaisesRegex(ValueError, "modified or collided"):
            apply_nhsk1_pilot_exit_check(data)

    def test_n1_exit_check_has_no_answer_leak_in_prompts(self):
        data = json.loads(Path(
            "app/static/course_v3_data/nhsk1/lesson_04.json"
        ).read_text(encoding="utf-8"))
        for card in data["sections"][2]["cards"]:
            for lang in ("uz", "ru", "tj"):
                prompt = card.get("prompt", card.get("sentence", {}))[lang]
                self.assertNotIn("老师，您好！", prompt)
                self.assertNotIn("谢谢！", prompt)
                self.assertNotIn("同学们，再见！", prompt)

    def test_all_15_checkpoint_assessments_are_source_backed(self):
        from scripts.hsk30.build_nhsk1_source_assessment import apply_nhsk1_source_checks
        checkpoints = []
        for order in range(1, 104):
            path = Path("app/static/course_v3_data/nhsk1") / f"lesson_{order:02d}.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            if not data.get("checkpoint"):
                continue
            checkpoints.append(data)
            with self.subTest(source=data["source_lesson"]):
                self.assertEqual([s["section_no"] for s in data["sections"]][-2:], [3, 4])
                exits = data["sections"][-2]["cards"]
                retries = data["sections"][-1]["cards"]
                required = 3 if data["source_lesson"] == 1 else 2
                self.assertEqual(len(exits), required)
                self.assertEqual(len(retries), required)
                self.assertEqual([c["learning_objective"] for c in exits],
                                 [c["learning_objective"] for c in retries])
                self.assertTrue(all(c["learning_check"] == "n1_exit_check_v1" for c in exits))
                self.assertTrue(all(c["learning_retry"] == "n1_exit_check_v1" for c in retries))
                if data["source_lesson"] == 1:
                    continue
                self.assertEqual(apply_nhsk1_source_checks(data), data)
                audio, meaning = exits
                alt_audio, alt_meaning = retries
                words = {w["zh"] for w in data["active_words"]}
                sentences = {ex["zh"] for g in data["grammar"] for ex in g["examples"]}
                self.assertIn(audio["audio_text"], words)
                self.assertIn(alt_audio["audio_text"], words)
                self.assertNotEqual(audio["audio_text"], alt_audio["audio_text"])
                self.assertTrue(all(x in words for x in audio["options"]))
                self.assertTrue(all(contract.localized(x) for x in meaning["options"]))
                self.assertNotEqual(meaning["prompt"]["uz"], alt_meaning["prompt"]["uz"])
                for question in (meaning, alt_meaning):
                    self.assertTrue(any(sentence in question["prompt"]["uz"]
                                        for sentence in sentences))
                    self.assertNotIn(question["options"][question["correct_index"]]["uz"],
                                     question["prompt"]["uz"])
        self.assertEqual(len(checkpoints), 15)
        self.assertEqual({c["source_lesson"] for c in checkpoints}, set(range(1, 16)))

    def test_runtime_rejects_map_part_mismatch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "nhsk1").mkdir()
            (root / "nhsk1" / "manifest.json").write_text(json.dumps({
                "level": "nhsk1", "lesson_count": 1, "source_lesson_count": 15,
            }), encoding="utf-8")
            (root / "nhsk1" / "lesson_01.json").write_text(json.dumps(fixture()), encoding="utf-8")
            (root / "nhsk1.json").write_text(json.dumps({
                "level": "nhsk1", "units": [{"no": n, "lessons": []} for n in range(1, 16)],
            }), encoding="utf-8")
            errors, _, _ = contract.validate_runtime(root)
            self.assertTrue(any("map/runtime part count mismatch" in x for x in errors))


if __name__ == "__main__":
    unittest.main()
