"""Compiler/source integrity and honest, answer-safe lesson promises."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch, Mock
from contextlib import redirect_stdout
from io import StringIO

from app.services import course_exercise_receipt_service as receipts
from app.services.course_learning_loop_content import (
    LEVELS, LOCALES, PartLearningLoopContent, content_digest, load_part_content,
)
from scripts import course_learning_loop_content as compiler
from scripts.gen_course_v3_from_seed import load_seed_lesson

ROOT = Path(__file__).resolve().parents[1]


class LearningLoopContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = {path: hashlib.sha256(path.read_bytes()).hexdigest()
                      for level in LEVELS for path in (ROOT / f"app/static/course_v3_data/{level}").glob("lesson_*.json")}
        cls.outputs, cls.summary = compiler.compile_contents(ROOT)

    def test_all_746_parts_have_explicit_coverage_without_promoting_unreviewed_content(self):
        self.assertEqual(self.summary["parts"], 746)
        self.assertEqual(len([path for path in self.outputs if path.endswith("_sidecar.json")]), 746)
        self.assertEqual(self.summary["available_parts"] + sum(self.summary["fallback_parts"].values()), 746)
        reviewed = json.loads((ROOT / compiler.REVIEW_PATH).read_text())["entries"]
        self.assertEqual(self.summary["reviewed_objectives"], len(reviewed))
        self.assertTrue(0 < self.summary["available_parts"] < 746)
        self.assertGreater(self.summary["fallback_parts"]["unreviewed"], 0)
        for path, digest in self.before.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest, str(path))

    def test_same_task_in_another_family_part_or_locale_never_becomes_unseen_again(self):
        tasks = [receipts.ReceiptSnapshot.model_validate(task) for path, bundle in self.outputs.items()
                 if path.endswith("_uz.json") for task in bundle["tasks"]]
        self.assertTrue(tasks)
        scene, mission = tasks[:2]
        self.assertNotEqual(scene.item_id, mission.item_id)
        self.assertEqual(scene.exposure_key("hsk1", 2), mission.exposure_key("hsk1", 3))
        legacy = mission.model_copy(update={"exposure_id": None})
        self.assertNotEqual(legacy.exposure_key("hsk1", 2), legacy.exposure_key("hsk1", 3))

    def test_scene_prefix_and_mission_frame_never_include_a_model_or_continuation(self):
        for path, bundle in self.outputs.items():
            if not any(path.endswith(f"_{lang}.json") for lang in LOCALES):
                continue
            for raw in bundle["tasks"]:
                task = receipts.ReceiptSnapshot.model_validate(raw)
                shown = task.presentation.before_answer()
                target = task.presentation.turns[task.presentation.target_turn_index]
                self.assertNotIn("model", shown)
                self.assertNotIn("continuation", shown)
                self.assertNotIn(target.pinyin, json.dumps(shown, ensure_ascii=False))
                self.assertEqual(len(shown["turns"]), 1 if shown["family"] == "scene" else 0)
                revealed = task.presentation.after_answer()["model"]
                self.assertEqual((revealed["zh"], revealed["pinyin"], revealed["translation"]),
                                 (target.zh, target.pinyin, target.translation))
                changed = copy.deepcopy(raw)
                changed["presentation"]["turns"][1]["zh"] = "错误"
                with self.assertRaises(ValueError):
                    receipts.ReceiptSnapshot.model_validate(changed)

    def test_scene_only_zero_slot_source_or_teaching_change_cannot_fulfil_a_mission_promise(self):
        raw = next(item["content"] for path, item in self.outputs.items()
                   if path.endswith("_sidecar.json") and item["content"]["can_do"])
        part = PartLearningLoopContent.model_validate(raw)
        args = dict(level=part.level, lesson_order=part.lesson_order, source_sha=part.source_sha,
                    task_ids=part.can_do.task_ids, teaching_refs=part.can_do.required_teaching_refs, language="uz")
        result = part.for_admitted_plan(**args)
        self.assertEqual(result["id"], part.can_do.id)
        self.assertNotIn("model", result)
        for changed in (dict(task_ids=[]), dict(task_ids=[part.can_do.id + ".scene"]), dict(teaching_refs=[]),
                        dict(source_sha="0"*64), dict(level="hsk2"), dict(lesson_order=part.lesson_order+1)):
            self.assertIsNone(part.for_admitted_plan(**{**args, **changed}))

    def test_next_question_requires_exact_next_admitted_mission_and_contains_no_answer(self):
        for path, value in self.outputs.items():
            if not path.endswith("_sidecar.json"):
                continue
            part = PartLearningLoopContent.model_validate(value["content"])
            if not part.next_question:
                continue
            nxt = PartLearningLoopContent.model_validate(self.outputs[
                f"{part.level}/lesson_{part.lesson_order+1}_sidecar.json"]["content"])
            for lang in LOCALES:
                self.assertNotIn(nxt.can_do.model["zh"], part.next_question.at(lang))
                args = dict(next_content=nxt, task_ids=nxt.can_do.task_ids,
                            teaching_refs=nxt.can_do.required_teaching_refs, language=lang)
                self.assertEqual(part.next_for_admitted_plan(**args), part.next_question.at(lang))
                self.assertIsNone(part.next_for_admitted_plan(**{**args, "task_ids": []}))
                changed = nxt.model_copy(update={"source_sha": "0"*64})
                self.assertIsNone(part.next_for_admitted_plan(**{**args, "next_content": changed}))

    def test_a_filtered_gap_cannot_be_stitched_into_a_source_scene(self):
        lines = [dict(speaker="A", zh="甲", pinyin="jiǎ", uz="a", ru="a", tj="a"),
                 dict(speaker="B", zh="乙", pinyin="yǐ", uz="b", ru="b", tj="b")]
        shown = lambda line: {"speaker": line["speaker"], "zh": line["zh"], "pinyin": line["pinyin"],
                              "text": {lang: line[lang] for lang in LOCALES}}
        lesson = {"dialogues": [{"dialogue": [shown(lines[0]), shown(lines[1])]}]}
        self.assertIsNotNone(compiler.admitted_window(lesson, lines))
        # A reviewed adjacent pair never matches separated/gapped material.
        lesson["dialogues"][0]["dialogue"].insert(1, shown({**lines[0], "zh": "丙"}))
        self.assertIsNone(compiler.admitted_window(lesson, lines))
        lesson["dialogues"][0]["dialogue"].pop(1)
        lesson["dialogues"][0]["dialogue"][1]["pinyin"] = "changed"
        self.assertIsNone(compiler.admitted_window(lesson, lines))

    def test_source_pins_locale_review_and_next_answer_embargo_are_not_structural_approval(self):
        original = json.loads((ROOT / compiler.REVIEW_PATH).read_text())
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / compiler.REVIEW_PATH
            path.parent.mkdir(parents=True)
            for change in (lambda value: value["entries"][0].update(context_sha="0"*64),
                           lambda value: value["entries"][0].update(reviewed_locales=["uz", "ru"]),
                           lambda value: value["entries"][0].update(status="unreviewed"),
                           lambda value: value["entries"][0]["next_question"].update(uz="没关系！")):
                value = copy.deepcopy(original); change(value)
                path.write_text(json.dumps(value, ensure_ascii=False))
                with self.assertRaises(ValueError):
                    compiler.read_reviews(root, load_seed_lesson)

    def test_private_artifact_loader_checks_source_review_p3_digest_and_task_membership(self):
        name = next(path for path in self.outputs if path.endswith("_uz.json"))
        level, filename = name.split("/"); order = int(filename.split("_")[1])
        source = ROOT / f"app/static/course_v3_data/{level}/lesson_{order:02d}.json"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            private = root / compiler.OUTPUT_PATH
            for relative in (compiler.REVIEW_PATH, compiler.P3_PATH, source.relative_to(ROOT)):
                target = root / relative; target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            for relative in (name, f"{level}/lesson_{order}_sidecar.json"):
                target = private / relative; target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(self.outputs[relative], ensure_ascii=False))
            self.assertIsNotNone(load_part_content(level=level, lesson_order=order, root=root))
            raw = self.outputs[name]["tasks"][0]
            with patch.object(receipts, "ROOT", root / "app"), patch.object(receipts, "PRIVATE_CONTENT", private), \
                 patch.object(receipts, "COURSE_CONTENT", root / "app/static/course_v3_data"):
                args = dict(level=level, lesson_order=order, language="uz", item_id=raw["item_id"], purpose=raw["purpose"])
                self.assertIsNotNone(receipts.load_receipt_snapshot(**args))
                self.assertIsNone(receipts.load_receipt_snapshot(**{**args, "item_id": "unknown"}))
                broken = copy.deepcopy(self.outputs[name])
                broken["tasks"][0]["presentation"]["turns"][0]["pinyin"] = "changed"
                (private / name).write_text(json.dumps(broken, ensure_ascii=False))
                with self.assertRaisesRegex(ValueError, "digest changed"):
                    receipts.load_receipt_snapshot(**args)
                (private / name).write_text(json.dumps(self.outputs[name], ensure_ascii=False))
                (root / compiler.REVIEW_PATH).write_text("{}")
                self.assertIsNone(receipts.load_receipt_snapshot(**args))
                self.assertIsNone(load_part_content(level=level, lesson_order=order, root=root))

    def test_companion_cli_never_enters_frozen_legacy_source_generation(self):
        from scripts import gen_course_v3_from_seed as generator
        build = Mock(return_value={"parts": 746})
        with patch("sys.argv", ["compiler", "--audit"]), \
             patch.object(compiler, "build", build), \
             patch.object(generator, "build_split_plan", side_effect=AssertionError("frozen generator entered")), \
             redirect_stdout(StringIO()):
            compiler.main()
        build.assert_called_once_with(compiler.REPO_ROOT, mode="audit")
        with patch("sys.argv", ["compiler", "--write", "--check"]), \
             patch.object(compiler, "build", side_effect=AssertionError("mixed generation")), \
             redirect_stdout(StringIO()), self.assertRaises(SystemExit):
            compiler.main()

    def test_generated_sidecars_are_deterministic_and_never_target_static_assets(self):
        for path, payload in self.outputs.items():
            if path != "manifest.json":
                self.assertEqual(content_digest(payload), self.outputs["manifest.json"]["files"][path])
        with self.assertRaisesRegex(ValueError, "outside static"):
            compiler.build(ROOT, mode="write", output=ROOT / "app/static/not-private")
