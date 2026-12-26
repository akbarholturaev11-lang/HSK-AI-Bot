"""P0 blob baseline and stable lesson identity guard."""
from collections import Counter
import json
from pathlib import Path
import re
import tempfile
import unittest

from scripts.i18n_baseline_guard import (
    BASELINE_FILE, REVIEWED_WELCOME, REVIEWED_WELCOME_FILES, ROOT, VERIFIED_UPSTREAM_MAIN_COMMIT,
    before_course_corrections, before_hsk1_corrections, before_welcome_correction, check_baseline,
    course_corrections, git_blob_sha1, hsk1_corrections,
)


def before_course(relative: str) -> bytes:
    """A file as it was before the newest corrections (2026-12-26)."""
    return before_course_corrections(relative, (ROOT / relative).read_bytes(), course_corrections(ROOT))


def in_language(text: str, lang: str) -> list[str]:
    """Every text of one language in a lesson, dictionary or phrase file."""
    return [json.loads(found) for found in re.findall(
        r'"(?:\w+_)?' + lang + r'"\s*:\s*("(?:[^"\\]|\\.)*")', text)]


def whole_words(phrase: str) -> re.Pattern:
    """A correction changes whole words; * at an end lifts that there."""
    plain = phrase.strip("*")
    return re.compile(("" if phrase.startswith("*") or not plain[0].isalnum() else r"(?<!\w)") + re.escape(plain)
                      + ("" if phrase.endswith("*") or not plain[-1].isalnum() else r"(?!\w)"))


def fixture(path: Path, payload: str, *, track: str = "hsk1") -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    contents = payload.encode("utf-8")
    path.write_bytes(contents)
    return {
        "schema_version": 1,
        "baseline_main_commit": "abcdef123",
        "source_count": 1,
        "track_counts": {k: int(k == track) for k in (
            "hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3")},
        "sources": {
            "lessons": [{
                "path": "app/static/course_v3_data/" + track + "/lesson_01.json",
                "git_blob_sha1": git_blob_sha1(contents), "bytes": len(contents),
            }],
            "legacy_content": [],
            "ui_catalog_origins": [],
            "generators": [],
        },
    }


class BaselineGuardTests(unittest.TestCase):
    def test_git_blob_sha_matches_documented_git_empty_blob(self):
        self.assertEqual(git_blob_sha1(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")

    def test_untouched_source_and_lesson_identity_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "app/static/course_v3_data/hsk1/lesson_01.json"
            baseline = fixture(path, '{"level":"hsk1","lesson_id":1,"title":"你好"}')
            report = check_baseline(root, baseline)
            self.assertEqual(report["review_blockers"], 0)
            self.assertEqual(report["status"], "byte_baseline_intact")
            self.assertEqual(report["lesson_tracks"]["hsk1"], 1)

    def test_changed_bytes_rejected_even_when_json_still_valid(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "app/static/course_v3_data/hsk1/lesson_01.json"
            baseline = fixture(path, '{"level":"hsk1","lesson_id":1}')
            path.write_text('{"level":"hsk1","lesson_id":1,"subtitle":"changed"}')
            findings = check_baseline(root, baseline)["findings"]
            self.assertEqual(findings[0]["issue"], "source_bytes_changed")

    def test_you_are_welcome_is_the_only_difference_of_its_files(self):
        """Owner, 2026-12-25: 不客气 and 不谢 were «iltimos» (please) in Uzbek."""
        frozen = {row["path"]: row["git_blob_sha1"] for rows in json.loads(
            BASELINE_FILE.read_text(encoding="utf-8"))["sources"].values() for row in rows}
        for relative in sorted(REVIEWED_WELCOME_FILES):
            with self.subTest(file=relative):
                raw = before_hsk1_corrections(relative, before_course(relative), hsk1_corrections(ROOT))
                before = before_welcome_correction(relative, raw)
                self.assertNotEqual(before, raw)
                if not relative.endswith("lesson_05.json"):  # that one also has a reviewed Russian card
                    self.assertEqual(git_blob_sha1(before), frozen[relative])
                # Any other edit, or a phrase left behind, is still a blocker.
                self.assertNotEqual(git_blob_sha1(before_welcome_correction(relative, raw + b" ")), frozen[relative])
                self.assertIsNone(before_welcome_correction(relative, raw + REVIEWED_WELCOME[2][1].encode()))
        self.assertIsNone(before_welcome_correction("app/static/course_v3_data/hsk1/lesson_06.json", b"arzimaydi"))

    def test_hsk1_corrections_are_the_only_other_difference_of_the_course(self):
        """Owner, 2026-12-25: wrong and misspelled translations of the old HSK 1 course."""
        review = hsk1_corrections(ROOT)
        lesson = "app/static/course_v3_data/hsk1/lesson_16.json"
        raw = before_course(lesson)
        frozen = {row["path"]: row["git_blob_sha1"] for rows in json.loads(
            BASELINE_FILE.read_text(encoding="utf-8"))["sources"].values() for row in rows}
        ru_reviewed = json.loads((ROOT / "localization/baselines/reviewed_ru_reverse_builders.json").read_text(
            encoding="utf-8"))["files"]
        # Lessons 1-3 were already reviewed on main in another form than the first snapshot.
        frozen.update({path: row["upstream_main_sha1"] for path, row in json.loads((
            ROOT / "localization/baselines/reviewed_main_source_changes.json").read_text(encoding="utf-8"))["files"].items()})
        proven = 0
        for relative, expected in frozen.items():
            if not relative.startswith(tuple(review["files"])):
                self.assertEqual(before_hsk1_corrections(relative, b"\xd0\xbc\xd0\xb8\xd0\xb7", review), b"\xd0\xbc\xd0\xb8\xd0\xb7")
                continue
            if relative in ru_reviewed or relative in REVIEWED_WELCOME_FILES:
                continue  # check_baseline undoes those reviews after this one
            now = before_course(relative)
            self.assertEqual(git_blob_sha1(before_hsk1_corrections(relative, now, review)), expected, relative)
            proven += 1
        self.assertGreater(proven, 50)
        self.assertNotEqual(git_blob_sha1(before_hsk1_corrections(lesson, raw + b" ", review)), frozen[lesson])

    def test_no_corrected_mistake_is_left_where_learners_read_it(self):
        review = hsk1_corrections(ROOT)
        lessons = [path for name in review["files"] for path in (
            sorted((ROOT / name).glob("*.json")) if name.endswith("/") else [ROOT / name])]
        words = [ROOT / name for name in ("app/static/hsk-words.js", "app/static/hsk-data.js",
                 "android/app/src/main/assets/hsk-words.js", "desktop/ui/data/vocabulary.js",
                 "app/static/course_v3_data/ready-phrases-v1.json", "android/app/src/main/assets/hsk-examples.json")]
        seeds = sorted((ROOT / "scripts").glob("seed_hsk1_lesson_*.py"))
        # Right where no scene says which: 饭店 is also a restaurant.
        depends_on_scene = {row["from"] for row in review["corrections"] if row["zh"].startswith("饭店")}
        for path in (*lessons, *words, *seeds):
            text = path.read_text(encoding="utf-8").replace("yumshatuvchi yuklama", "")
            for row in review["corrections"]:
                if row["from"] in depends_on_scene and path not in lessons and path not in seeds:
                    continue
                if row["from"].startswith('"') and path not in lessons:
                    continue
                with self.subTest(file=path.name, phrase=row["to"]):
                    self.assertNotIn(row["from"], text)

    def test_course_corrections_are_the_only_new_difference_of_the_lessons(self):
        """Owner, 2026-12-26: wrong and misspelled translations of HSK 2-4 and what was left in HSK 1 and HSK 3.0."""
        review = course_corrections(ROOT)
        files = {name for course in review["courses"] for name in course["applied"]}
        frozen = {row["path"]: row["git_blob_sha1"] for rows in json.loads(
            BASELINE_FILE.read_text(encoding="utf-8"))["sources"].values() for row in rows}

        def outside(value):
            """Chinese, pinyin, ids, answer numbers: everything that is not a text in uz, ru or tj."""
            if isinstance(value, dict):
                return {key: outside(item) for key, item in value.items()
                        if not re.fullmatch(r"(?:\w+_)?(?:uz|ru|tj)", key)}
            return [outside(item) for item in value] if isinstance(value, list) else value

        for relative in sorted(files):
            now, before = (ROOT / relative).read_bytes(), before_course(relative)
            self.assertNotEqual(now, before, relative)
            self.assertEqual(outside(json.loads(now)), outside(json.loads(before)), relative)
            if re.search(r"/hsk[34]", relative):  # the other courses have older reviews, undone after this one
                self.assertEqual(git_blob_sha1(before), frozen[relative], relative)
                # Any other edit is still a blocker, also inside a corrected file.
                spoiled = json.loads(now)
                spoiled["extra"] = {"tj": "x"}
                layout = {"indent": 2} if now.startswith(b"{\n") else {"separators": (",", ":")}
                stray = (json.dumps(spoiled, ensure_ascii=False, **layout) + "\n").encode()
                self.assertNotEqual(git_blob_sha1(before_course_corrections(relative, stray, review)), frozen[relative])
        self.assertGreater(len(files), 340)
        untouched = "app/static/course_v3_data/hsk1/lesson_02.json"
        self.assertNotIn(untouched, files)
        self.assertEqual(before_course(untouched), (ROOT / untouched).read_bytes())

    def test_no_mistake_corrected_in_a_course_is_left_where_learners_read_it(self):
        review = course_corrections(ROOT)
        content = ROOT / "app/static/course_v3_data"
        read = lambda paths: [path.read_text(encoding="utf-8") for path in paths]
        words = read(ROOT / name for name in (
            "app/static/hsk-words.js", "app/static/hsk-data.js", "app/static/hsk-extra.js",
            "app/static/course_v3_data/hsk30-words.js", "app/static/course_v3_data/hsk30-dictionary-examples.js",
            "app/static/course_v3_data/ready-phrases-v1.json", "desktop/ui/data/vocabulary.js",
            "android/app/src/main/assets/hsk-words.js", "scripts/ready_phrases/phrases.json"))
        examples = (ROOT / "android/app/src/main/assets/hsk-examples.json").read_text(encoding="utf-8")
        memory = (content / "memo.js").read_text(encoding="utf-8")
        # Right in another scene: 对面 is «face to face», 越来越 is not.
        only_there = {"рӯ ба рӯ", "Марк", "Марка"}
        for course in review["courses"]:
            name = course["course"]
            lessons = read(path for folder in (("nhsk1", "nhsk2", "nhsk3") if name == "nhsk" else (name,))
                           for path in sorted((content / folder).glob("lesson_*.json")))
            seeds = [] if name == "nhsk" else read(sorted((ROOT / "scripts").glob(f"seed_{name}_*.py")))
            for lang in ("uz", "ru", "tj"):
                here = {text for source in (*lessons, *seeds) for text in in_language(source, lang)}
                shared = {text for source in words for text in in_language(source, lang)}
                for row in course["corrections"]:
                    if row["lang"] != lang:
                        continue
                    wrong, plain = whole_words(row["from"]), row["from"].strip("*")
                    texts = here if row["from"] in only_there else here | shared
                    left = [text for text in texts if plain in text and wrong.search(text)]
                    self.assertEqual(left, [], (name, lang, row["to"]))
                    if len(plain) > 12 and row["from"] not in only_there:
                        self.assertNotIn(plain, examples)
                        self.assertNotIn(plain, memory)

    def test_homework_asks_for_the_learners_own_language(self):
        for path in sorted((ROOT / "scripts").glob("seed_hsk*_lesson_*.py")):
            text = path.read_text(encoding="utf-8")
            for lang, other in (("ru", "узбекск"), ("tj", "ӯзбекӣ"), ("tj", "ӯзбекии")):
                self.assertEqual([line for line in in_language(text, lang) if other in line], [], path.name)

    def test_course_words_use_one_alphabet_and_tiles_spell_their_sentence(self):
        mixed = re.compile("[\u0600-\u06ff]|[A-Za-z][\u0400-\u04ff]|[\u0400-\u04ff][A-Za-z]")
        squeeze = lambda text: re.sub(r"[\s.,!?()—;:«»“”]", "", text)

        def walk(value):
            if isinstance(value, dict):
                if isinstance(value.get("tj"), str) and isinstance(value.get("uz"), str):
                    yield value
                for item in value.values():
                    yield from walk(item)
            elif isinstance(value, list):
                for item in value:
                    yield from walk(item)

        for path in sorted((ROOT / "app/static/course_v3_data").glob("hsk[1-4]/lesson_*.json")):
            lesson = json.loads(path.read_text(encoding="utf-8"))
            for text in walk(lesson):
                for lang in ("uz", "ru", "tj"):
                    self.assertIsNone(mixed.search(text.get(lang) or ""), (path.name, text.get(lang)))
            for card in (card for section in lesson["sections"] for card in section["cards"]):
                if card.get("type") != "reverse_builder":
                    continue
                for lang, answer in card["answer_tokens"].items():
                    self.assertEqual(squeeze("".join(answer)), squeeze(card["translation"][lang]), (path.name, lang))
                    self.assertFalse(Counter(answer) - Counter(card["tokens"][lang]), (path.name, lang))

    def test_missing_file_is_review_blocker(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "app/static/course_v3_data/hsk1/lesson_01.json"
            baseline = fixture(path, '{"level":"hsk1","lesson_id":1}')
            path.unlink()
            result = check_baseline(root, baseline)
            self.assertEqual(result["findings"][0]["issue"], "source_missing")

    def test_identity_mismatch_detected_without_hash_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "app/static/course_v3_data/hsk1/lesson_01.json"
            baseline = fixture(path, '{"level":"hsk1","lesson_id":2}')
            result = check_baseline(root, baseline)
            self.assertEqual(result["findings"][0]["issue"], "lesson_identity_mismatch")

    def test_only_exact_reviewed_ui_new_blob_can_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lesson = root / "app/static/course_v3_data/hsk1/lesson_01.json"
            baseline = fixture(lesson, '{"level":"hsk1","lesson_id":1}')
            ui = root / "desktop/ui/js/i18n.js"
            ui.parent.mkdir(parents=True)
            original = b"old catalog source"
            updated = b"new catalog source"
            ui.write_bytes(original)
            old_blob = git_blob_sha1(original)
            new_blob = git_blob_sha1(updated)
            baseline["sources"]["ui_catalog_origins"].append({
                "path": "desktop/ui/js/i18n.js",
                "git_blob_sha1": old_blob,
                "bytes": len(original),
            })
            baseline["source_count"] = 2
            reviewed = {
                "schema_version": 1,
                "baseline_main_commit": baseline["baseline_main_commit"],
                "files": {
                    "desktop/ui/js/i18n.js": {
                        "baseline_sha1": old_blob,
                        "reviewed_sha1": new_blob,
                        "reason": "Reviewed common-message migration",
                    },
                },
            }
            ui.write_bytes(updated)
            self.assertEqual(check_baseline(root, baseline)["review_blockers"], 1)
            report = check_baseline(root, baseline, reviewed)
            self.assertEqual(report["review_blockers"], 0)
            self.assertEqual(report["reviewed_ui_changes"], 1)
            self.assertEqual(report["status"],
                             "byte_baseline_intact_with_reviewed_ui")
            ui.write_bytes(b"unreviewed third edit")
            self.assertEqual(check_baseline(root, baseline, reviewed)["review_blockers"], 1)

    def test_reviewed_ui_manifest_cannot_hide_changed_lesson_blob(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lesson = root / "app/static/course_v3_data/hsk1/lesson_01.json"
            baseline = fixture(lesson, '{"level":"hsk1","lesson_id":1}')
            original = baseline["sources"]["lessons"][0]["git_blob_sha1"]
            new_bytes = b'{"level":"hsk1","lesson_id":2}'
            lesson.write_bytes(new_bytes)
            reviewed = {
                "schema_version": 1,
                "baseline_main_commit": baseline["baseline_main_commit"],
                "files": {
                    "app/static/course_v3_data/hsk1/lesson_01.json": {
                        "baseline_sha1": original,
                        "reviewed_sha1": git_blob_sha1(new_bytes),
                        "reason": "Attempt to waive lesson changes",
                    },
                },
            }
            with self.assertRaisesRegex(ValueError, "non-UI"):
                check_baseline(root, baseline, reviewed)

    def test_unsafe_paths_and_duplicate_records_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "app/static/course_v3_data/hsk1/lesson_01.json"
            baseline = fixture(path, '{"level":"hsk1","lesson_id":1}')
            row = baseline["sources"]["lessons"][0]
            row["path"] = "../secret.env"
            with self.assertRaisesRegex(ValueError, "unsafe"):
                check_baseline(root, baseline)
            row["path"] = "app/static/course_v3_data/hsk1/lesson_01.json"
            baseline["sources"]["lessons"].append(dict(row))
            baseline["source_count"] = 2
            with self.assertRaisesRegex(ValueError, "duplicate"):
                check_baseline(root, baseline)


    def test_pinned_upstream_main_source_and_unapproved_content_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            relative = "app/static/course_v3_data/hsk1/lesson_01.json"
            path = root / relative
            before = '{"level":"hsk1","lesson_id":1,"score":1}'
            baseline = fixture(path, before)
            current = b'{"level":"hsk1","lesson_id":1,"score":2}'
            path.write_bytes(current)
            record = {
                "baseline_sha1": baseline["sources"]["lessons"][0]["git_blob_sha1"],
                "upstream_main_sha1": git_blob_sha1(current),
                "group": "lessons",
                "reason": "Verified exact main source, not approval for new edits",
            }
            manifest = {
                "schema_version": 1,
                "baseline_main_commit": baseline["baseline_main_commit"],
                "upstream_main_commit": VERIFIED_UPSTREAM_MAIN_COMMIT,
                "status": "VERIFIED_MAIN_BLOB_PROVENANCE_ONLY_NOT_ASSESSMENT_CERTIFICATION",
                "purpose": "Testing pinned main source",
                "files": {relative: record},
            }
            self.assertEqual(check_baseline(root, baseline)["review_blockers"], 1)
            report = check_baseline(root, baseline, upstream_main=manifest)
            self.assertEqual(report["review_blockers"], 0)
            self.assertEqual(report["verified_upstream_main_changes"], 1)
            self.assertEqual(report["status"], "verified_main_snapshot_with_reviewed_ui")
            path.write_bytes(current.replace(b'"score":2', b'"score":3'))
            self.assertEqual(check_baseline(root, baseline, upstream_main=manifest)["review_blockers"], 1)
            path.write_bytes(current)
            altered = json.loads(json.dumps(manifest))
            altered["upstream_main_commit"] = "0" * 40
            with self.assertRaisesRegex(ValueError, "invalid verified upstream"):
                check_baseline(root, baseline, upstream_main=altered)
            altered = json.loads(json.dumps(manifest))
            altered["files"][relative]["baseline_sha1"] = "0" * 40
            with self.assertRaisesRegex(ValueError, "wrong frozen original"):
                check_baseline(root, baseline, upstream_main=altered)
            altered = json.loads(json.dumps(manifest))
            altered["files"][relative]["group"] = "ui_catalog_origins"
            with self.assertRaisesRegex(ValueError, "wrong baseline source group"):
                check_baseline(root, baseline, upstream_main=altered)
            altered = json.loads(json.dumps(manifest))
            altered["files"]["untracked/new.json"] = altered["files"].pop(relative)
            with self.assertRaisesRegex(ValueError, "unknown frozen source"):
                check_baseline(root, baseline, upstream_main=altered)

if __name__ == "__main__":
    unittest.main()
