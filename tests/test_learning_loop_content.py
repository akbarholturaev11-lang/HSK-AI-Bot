"""Compiler/source integrity and honest, answer-safe lesson promises."""
import copy
import hashlib
import json
import re
from pathlib import Path
import shutil
import tempfile
import unittest
from typing import get_args
from unittest.mock import patch, Mock
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO

from app.services import course_exercise_receipt_service as receipts
from app.services.course_learning_loop_content import (
    CAST, LEVELS, LOCALES, PartLearningLoopContent, Setting, content_digest, load_part_content,
)
from scripts import course_learning_loop_content as compiler
from scripts.gen_course_v3_from_seed import load_seed_lesson, loadjson

ROOT = Path(__file__).resolve().parents[1]
PROBES = {"probe_immediate", "probe_delayed"}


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
        self.assertEqual(self.summary["available_parts"], 746)
        self.assertEqual(self.summary["fallback_parts"], {})
        self.assertEqual(self.summary["dialogue_parts"], 215)
        self.assertEqual(self.summary["word_parts"], 531)
        self.assertEqual(self.summary["probe_parts"], 214)
        reviewed_sources = {(row["level"], row["source_lesson"]) for row in reviewed}
        source_parts = [(json.loads(path.read_text())["level"],
                         json.loads(path.read_text())["source_lesson"]) for path in self.before]
        self.assertEqual(reviewed_sources, set(source_parts))
        self.assertEqual(self.summary["fallback_parts"].get("unreviewed", 0),
                         sum(source not in reviewed_sources for source in source_parts))
        for path, digest in self.before.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest, str(path))

    def test_new_missions_have_one_reviewed_word_and_no_common_measurement(self):
        rows, label, statement = compiler.word_reviews(ROOT)
        self.assertEqual(len(rows), 531)
        for part, row in rows.items():
            level, order = part.split("/")
            prefix = f"{level}/lesson_{order}_"
            body = self.outputs[prefix + "sidecar.json"]["content"]
            self.assertEqual(body["source_sha"], row["source_sha"])
            self.assertFalse(body["probe_task_ids"])
            self.assertEqual(body["content_version"], "learning_loop_words_v1")
            model = body["can_do"]["model"]
            keys = set()
            for lang in LOCALES:
                raw, = self.outputs[prefix + lang + ".json"]["tasks"]
                task = receipts.ReceiptSnapshot.model_validate(raw)
                self.assertEqual(task.source_refs, ["active_words." + str(row["index"])])
                self.assertEqual(task.question.prompt, model[lang])
                self.assertEqual(task.question.options[task.question.answer_index], row["zh"])
                self.assertNotIn(row["zh"], task.question.prompt)
                self.assertFalse(task.key_exposed)
                self.assertEqual(task.presentation.before_answer()["turns"], [])
                self.assertEqual(task.presentation.after_answer()["model"]["zh"], row["zh"])
                self.assertEqual(task.presentation.after_answer()["model"]["translation"], model[lang])
                keys.add(task.exposure_key(level, int(order)))
            self.assertEqual(len(keys), 1)
        raw = self.outputs["hsk1/lesson_1_uz.json"]["tasks"][0]
        for field, value in (("purpose", "formative"), ("source_refs", ["active_words.999"]),
                             ("rubric_version", "source_response_v1")):
            with self.assertRaises(ValueError):
                receipts.ReceiptSnapshot.model_validate({**raw, field: value})
        lesson = json.loads((ROOT / "app/static/course_v3_data/hsk1/lesson_01.json").read_bytes())
        row = rows["hsk1/1"]
        for patch in ({"source_sha": "0"*64}, {"index": -1},
                      {"distractors": [row["zh"], row["zh"]]}, {"distractors": ["unseen", "unseen2"]}):
            with self.assertRaises(ValueError):
                compiler.word_mission({**row, **patch}, lesson, [], dict(level="hsk1", lesson_order=1,
                    source_sha=row["source_sha"]), label, statement)

    def test_same_task_in_another_family_part_or_locale_never_becomes_unseen_again(self):
        tasks = [receipts.ReceiptSnapshot.model_validate(task) for path, bundle in self.outputs.items()
                 if path.endswith("_uz.json") for task in bundle["tasks"]]
        self.assertTrue(tasks)
        scene = next(task for task in tasks if task.purpose == "formative")
        mission = next(task for task in tasks if task.purpose == "mission" and task.objective_id == scene.objective_id)
        self.assertNotEqual(scene.item_id, mission.item_id)
        self.assertEqual(scene.exposure_key("hsk1", 2), mission.exposure_key("hsk1", 3))
        legacy = mission.model_copy(update={"exposure_id": None})
        self.assertNotEqual(legacy.exposure_key("hsk1", 2), legacy.exposure_key("hsk1", 3))

    def test_scene_prefix_and_mission_frame_never_include_a_model_or_continuation(self):
        for path, bundle in self.outputs.items():
            if not any(path.endswith(f"_{lang}.json") for lang in LOCALES):
                continue
            for raw in bundle["tasks"]:
                if raw["purpose"] in PROBES:
                    continue  # Probes have no scene; their key rules are tested below.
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
                changed["presentation"]["turns"][task.presentation.target_turn_index]["zh"] += "错"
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
            for relative in (compiler.REVIEW_PATH, compiler.WORD_REVIEW_PATH, compiler.P3_PATH, source.relative_to(ROOT)):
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

    def test_reviewed_display_corrections_preserve_original_source_keys_and_context(self):
        catalog = json.loads((ROOT / compiler.REVIEW_PATH).read_text())
        cases = {
            "hsk1.state_workplace.v1": (1, "uz", "Men maktabda ishlayman."),
            "hsk1.describe_table.v1": (0, "tj", "Болои миз чӣ аст?"),
            "hsk1.state_clock_time.v1": (1, "uz", "Hozir soat o‘ndan o‘n daqiqa o‘tdi."),
            "hsk1.state_arrival_transport.v1": (0, "ru", "Как вы добрались до гостиницы?"),
            "hsk4.correct_prior_work_expectation.v1":
                (1, "ru", "Не напоминай! Казалось, новая работа лучше прежней, а оказалось, что она даже хуже."),
            "nhsk2.invite_listener_up_toward_speaker.v1":
                (1, "uz", "Hali vaqt bor, sen yuqoriga oldimga chiq."),
            "nhsk2.prefer_left_watch_appearance.v1":
                (3, "ru", "Мне тоже кажется, что часы слева красивее тех, что справа."),
            "nhsk3.offer_library_return_help.v1":
                (1, "ru", "После обеда у меня всего два занятия, могу помочь тебе: сходить в библиотеку и вернуть книгу."),
            "nhsk3.describe_cat_care_duration_and_initial_state.v1":
                (1, "ru", "Уже больше года. Когда мы впервые его увидели, он был грязным и маленьким."),
        }
        for item_id, (index, lang, expected) in cases.items():
            row = next(item for item in catalog["entries"] if item["id"] == item_id)
            seed = load_seed_lesson(row["level"], row["source_lesson"])
            block = loadjson(seed["dialogue_json"], [])[row["source_block"]]
            source = block["dialogue"][row["start_line"]:row["start_line"] + row["turn_count"]]
            original = copy.deepcopy(source)
            shown = compiler.display_lines(row, source)
            self.assertEqual(shown[index - row["start_line"]][lang], expected)
            self.assertEqual(source, original)
            self.assertEqual([(v["zh"], v["pinyin"], v["speaker"]) for v in shown],
                             [(v["zh"], v["pinyin"], v["speaker"]) for v in source])
            self.assertEqual(compiler.source_context(row["level"], row["source_lesson"], seed, block), row["context_sha"])
        # 饭店 is ambiguous in isolation; all three original scene labels
        # explicitly locate this exchange outside a hotel.
        hotel = loadjson(load_seed_lesson("hsk1", 15)["dialogue_json"], [])[1]
        for lang, word in (("uz", "mehmonxona"), ("ru", "гостиниц"), ("tj", "меҳмонхона")):
            self.assertIn(word, hotel["scene_" + lang].lower())

    def test_every_task_is_staged_in_its_reviewed_place_with_one_stable_cast_partner(self):
        # 2026-12-07 owner decision: scenes/missions are staged in the reviewed
        # source location with a canonical cast partner (Panda included).
        reviewed = {row["id"]: row["setting"] for row in
                    json.loads((ROOT / compiler.REVIEW_PATH).read_text())["entries"]}
        partners = {}
        for path, bundle in self.outputs.items():
            if not any(path.endswith(f"_{lang}.json") for lang in LOCALES):
                continue
            for raw in bundle["tasks"]:
                if raw["purpose"] in PROBES:
                    continue
                task = receipts.ReceiptSnapshot.model_validate(raw)
                shown = task.presentation.before_answer()
                if task.rubric_version == "word_recognition_v1":
                    self.assertEqual(shown["setting"], "classroom")
                else:
                    self.assertEqual(shown["setting"], reviewed[task.objective_id])
                self.assertIn(shown["partner"], CAST)
                self.assertEqual(partners.setdefault(task.objective_id, shown["partner"]), shown["partner"])
        self.assertEqual(set(partners.values()), set(CAST))
        self.assertTrue(set(reviewed.values()) <= set(get_args(Setting)))
        legacy = copy.deepcopy(next(raw for bundle in self.outputs.values() for raw in bundle.get("tasks", [])))
        for key in ("setting", "partner"):
            del legacy["presentation"][key]
        shown = receipts.ReceiptSnapshot.model_validate(legacy).presentation.before_answer()
        self.assertNotIn("setting", shown)
        self.assertNotIn("partner", shown)
        catalog = json.loads((ROOT / compiler.REVIEW_PATH).read_text())
        for change, message in ((lambda row: row.update(setting="rainy_street"), "semantic review"),
                                (lambda row: row.pop("setting"), "invalid review fields")):
            bad = copy.deepcopy(catalog); change(bad["entries"][0])
            with tempfile.TemporaryDirectory() as tmp, self.subTest(message=message):
                target = Path(tmp) / compiler.REVIEW_PATH
                target.parent.mkdir(parents=True)
                target.write_text(json.dumps(bad, ensure_ascii=False))
                with self.assertRaisesRegex(ValueError, message):
                    compiler.read_reviews(Path(tmp), load_seed_lesson)

    def test_no_backdrop_sign_spells_any_part_of_a_task_staged_in_that_place(self):
        # A backdrop shows the place only. Its few Chinese signs (a menu, a shop
        # name ...) must never write out a word the learner has to produce or
        # pick, or the picture would give the answer away.
        script = (ROOT / "app/static/assets/characters/hsk-scene-settings.js").read_text(encoding="utf-8")
        signs = {}
        for block in re.split(r"\nS\.(?=[a-z]+=function)", script)[1:]:
            place = block.split("=", 1)[0]
            signs[place] = re.findall(r"[\u4e00-\u9fff]+", block)
        self.assertEqual(set(signs), set(get_args(Setting)), "one drawing per reviewed place")
        self.assertTrue(any(signs.values()), "the sign scan found the drawings")

        def chinese(value):
            if isinstance(value, str):
                yield from re.findall(r"[\u4e00-\u9fff]+", value)
            elif isinstance(value, (list, tuple)):
                for item in value:
                    yield from chinese(item)
            elif isinstance(value, dict):
                for item in value.values():
                    yield from chinese(item)

        checked = 0
        for bundle in self.outputs.values():
            for raw in bundle.get("tasks", []):
                if raw["purpose"] in PROBES:
                    continue
                place = raw["presentation"]["setting"]
                text = "".join(chinese(raw))
                for sign in signs[place]:
                    checked += 1
                    with self.subTest(objective=raw["objective_id"], sign=sign):
                        self.assertNotIn(sign, text)
        self.assertGreater(checked, 0)

    def test_display_corrections_reject_drift_foreign_fields_and_unreviewed_copy(self):
        row = next(v for v in json.loads((ROOT / compiler.REVIEW_PATH).read_text())["entries"]
                   if v["id"] == "hsk1.describe_table.v1")
        lines = loadjson(load_seed_lesson("hsk1", 10)["dialogue_json"], [])[0]["dialogue"][:2]
        changes = [lambda v: v["display_overrides"][0].update(original_digest="0"*64),
                   lambda v: v["display_overrides"][0].update(source_line=3),
                   lambda v: v["display_overrides"][0].update(zh="changed"),
                   lambda v: v["display_overrides"][0]["values"].update(answer_index=0),
                   lambda v: v["display_overrides"][0].update(values={lang: lines[1][lang] for lang in LOCALES}),
                   lambda v: v["display_overrides"].append(copy.deepcopy(v["display_overrides"][0]))]
        for index, change in enumerate(changes):
            bad = copy.deepcopy(row); change(bad)
            with self.subTest(change=index), self.assertRaises(ValueError):
                compiler.display_lines(bad, lines)
        with self.assertRaisesRegex(ValueError, "mixed Latin/Cyrillic"):
            compiler.checked_locale_copy(dict(uz="borаman", ru="Работа", tj="Кор"))

    def test_legacy_price_unit_error_is_excluded_from_the_reviewed_fruit_task(self):
        # 三块五 means 3.5 yuan (five jiao). UZ/TJ said five fen until the
        # 2026-12-26 correction of the lesson. The line still has no review of
        # its own, so display QA must not silently approve it.
        block = loadjson(load_seed_lesson("hsk2", 11)["dialogue_json"], [])[2]
        self.assertEqual(block["dialogue"][1]["zh"], "三块五一斤。")
        self.assertEqual(block["dialogue"][1]["uz"], "Bir jini uch yarim yuan.")
        self.assertEqual(block["dialogue"][1]["tj"], "Як ҷин сею ним юан.")
        reviewed = json.loads((ROOT / compiler.REVIEW_PATH).read_text())["entries"]
        rows = [row for row in reviewed if (row["level"], row["source_lesson"]) == ("hsk2", 11)]
        self.assertTrue(rows)
        for row in rows:
            self.assertFalse(row["source_block"] == 2 and
                             row["start_line"] <= 1 < row["start_line"] + row["turn_count"])

    def test_named_source_speakers_keep_identity_while_presentation_uses_two_roles(self):
        row = next(v for v in json.loads((ROOT / compiler.REVIEW_PATH).read_text())["entries"]
                   if v["id"] == "hsk3.present_weekend_plan.v1")
        source = loadjson(load_seed_lesson("hsk3", 1)["dialogue_json"], [])[0]["dialogue"][:2]
        original = copy.deepcopy(source)
        task = compiler.build_task(row, source, ["dialogues.0.dialogue.0", "dialogues.0.dialogue.1"], "1"*64, "ru", "mission")
        self.assertEqual([v.speaker for v in task.presentation.turns], ["A", "B"])
        self.assertEqual([v["speaker"] for v in source], ["小丽", "小刚"])
        self.assertEqual(source, original)
        self.assertEqual(task.presentation.turns[1].zh, original[1]["zh"])
        self.assertEqual(task.presentation.turns[1].pinyin, original[1]["pinyin"])
        self.assertEqual(compiler.speaker_roles(source + source), {"小丽": "A", "小刚": "B"})
        self.assertEqual(compiler.speaker_roles([{"speaker": "B"}, {"speaker": "A"}]), {"B": "B", "A": "A"})
        for invalid in ([{"speaker": "A"}], [{"speaker": v} for v in ("甲", "乙", "丙")],
                        [{"speaker": []}, {"speaker": "B"}]):
            with self.assertRaises(ValueError):
                compiler.speaker_roles(invalid)

    def test_identical_turns_in_a_different_scene_cannot_fulfil_the_reviewed_context(self):
        source = [dict(speaker="A", zh="你在哪儿？", pinyin="Nǐ zài nǎr?", uz="a", ru="a", tj="a"),
                  dict(speaker="B", zh="我在这儿。", pinyin="Wǒ zài zhèr.", uz="b", ru="b", tj="b")]
        original_scene = dict(uz="uy", ru="дом", tj="хона")
        shown = [{"speaker": v["speaker"], "zh": v["zh"], "pinyin": v["pinyin"],
                  "text": {lang: v[lang] for lang in LOCALES}} for v in source]
        lesson = {"dialogues": [{"scene": dict(uz="maktab", ru="школа", tj="мактаб"), "dialogue": shown}]}
        self.assertIsNone(compiler.admitted_window(lesson, source, source_scene=original_scene))
        lesson["dialogues"][0]["scene"] = original_scene
        self.assertIsNotNone(compiler.admitted_window(lesson, source, source_scene=original_scene))

    def test_a_question_cannot_echo_the_model_even_with_extra_words_and_punctuation(self):
        catalog = json.loads((ROOT / compiler.REVIEW_PATH).read_text())
        row = copy.deepcopy(catalog["entries"][0])
        seed = copy.deepcopy(load_seed_lesson(row["level"], row["source_lesson"]))
        blocks = loadjson(seed["dialogue_json"], [])
        block = blocks[row["source_block"]]
        block["dialogue"][0]["zh"] = "你说" + block["dialogue"][1]["zh"].rstrip("！") + "了吗？"
        seed["dialogue_json"] = blocks
        row["context_sha"] = compiler.source_context(row["level"], row["source_lesson"], seed, block)
        catalog["entries"] = [row]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); path = root / compiler.REVIEW_PATH
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(catalog, ensure_ascii=False))
            with self.assertRaisesRegex(ValueError, "exposes the model"):
                compiler.read_reviews(root, lambda *_: seed)

    def test_public_compiler_errors_do_not_dump_private_question_or_model(self):
        captured = StringIO()
        with patch("sys.argv", ["compiler", "--audit"]), \
             patch.object(compiler, "build", side_effect=ValueError("answer_index=private model")), \
             redirect_stderr(captured), self.assertRaises(SystemExit) as raised:
            compiler.main()
        self.assertEqual(raised.exception.code, 1)
        self.assertIn("refused", captured.getvalue())
        self.assertNotIn("answer_index", captured.getvalue())
        self.assertNotIn("private model", captured.getvalue())

    def test_generated_sidecars_are_deterministic_and_never_target_static_assets(self):
        for path, payload in self.outputs.items():
            if path != "manifest.json":
                self.assertEqual(content_digest(payload), self.outputs["manifest.json"]["files"][path])
        with self.assertRaisesRegex(ValueError, "outside static"):
            compiler.build(ROOT, mode="write", output=ROOT / "app/static/not-private")
