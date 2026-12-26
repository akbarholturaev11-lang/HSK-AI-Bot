#!/usr/bin/env python3
"""Prove that filling the nhsk2 grammar examples changed nothing but their text.

nhsk2 source lessons 4-15 went live with 136 grammar examples that had only
Chinese. Pinyin and UZ/RU/TJ now live in scripts/hsk30/seed_nhsk2_lesson_*.py.
Taking exactly those texts out of a generated lesson must give back the frozen
original bytes, so lesson ids, card order, options and answers are unchanged.

The manifest also pins the two generators changed with it: one refuses untranslated
examples, the other keeps the published dictionary examples.

After editing a translation in a seed: regenerate nhsk2, then run --write.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path("localization/baselines/reviewed_nhsk2_grammar_examples.json")
BASELINE = Path("localization/baselines/source_git_blobs.json")
LESSONS = Path("app/static/course_v3_data/nhsk2")
GENERATORS = ("scripts/gen_course_v3_from_seed.py", "scripts/hsk30/build_dictionary_assets.py")
NO_TEXT = {"uz": "", "ru": "", "tj": ""}
EMPTY_QUESTION = {
    "uz": "«» — xitoychada qaysi biri?",
    "ru": "«» — какое предложение по-китайски?",
    "tj": "«» — кадом ҷумла ба хитоӣ аст?",
}


def blob(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def encode(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def manifest(root: Path) -> dict:
    if not (root / MANIFEST).is_file():
        return {"examples": [], "generators": {}, "files": {}}
    data = json.loads((root / MANIFEST).read_bytes())
    if (set(data) != {"schema_version", "reason", "examples", "generators", "files"} or data["schema_version"] != 1
            or not data["reason"] or len(set(data["examples"])) != len(data["examples"])):
        raise ValueError("invalid nhsk2 example review manifest")
    return data


def without_text(raw: bytes, examples: list[str]) -> bytes:
    """Return the lesson as it was before the examples got pinyin and translations."""
    lesson = json.loads(raw)
    known = set(examples)

    def clear(grammar: dict) -> None:
        for example in grammar["examples"]:
            if example["zh"] in known:
                example.update(pinyin="", translation=dict(NO_TEXT))

    for grammar in lesson["grammar"]:
        clear(grammar)
    for section in lesson["sections"]:
        for card in section["cards"]:
            if card["type"] == "_grammar":
                clear(card["g"])
            elif card["type"] in ("sentence_builder", "quick_quiz"):
                zh = card["explanation"]["uz"].split(" — ")[0]
                if zh not in known:
                    continue
                if card["type"] == "sentence_builder":
                    card["sentence"] = dict(NO_TEXT)
                    card["explanation"] = dict.fromkeys(NO_TEXT, zh)
                else:
                    card["prompt"] = dict(EMPTY_QUESTION)
                    card["explanation"] = dict.fromkeys(NO_TEXT, f"{zh} — ")
    return encode(lesson)


def reviewed_target_matches(raw: bytes, frozen_sha: str, note: dict, examples: list[str]) -> bool:
    """Accept only the reviewed bytes, and only if they differ by example text."""
    if note != {"baseline_git_blob_sha1": frozen_sha, "reviewed_git_blob_sha1": blob(raw)}:
        return False
    try:
        return blob(without_text(raw, examples)) == frozen_sha
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        return False


def before_newer_corrections(root: Path, relative: str) -> bytes:
    """The lesson without the translation corrections of 2026-12-26, which have their own review and proof."""
    if __package__:
        from .i18n_baseline_guard import before_course_corrections, course_corrections
    else:
        from i18n_baseline_guard import before_course_corrections, course_corrections
    return before_course_corrections(relative, (root / relative).read_bytes(), course_corrections(root))


@contextmanager
def original_source_root(root: Path = ROOT):
    """A temporary checkout view with the nhsk2 lessons as the baseline froze them.

    The P3 catalog localization/lessons/nhsk2_grammar_uz_ru_tj.tsv and its editor
    tools are pinned to those bytes, so they are checked against this view.
    """
    review = manifest(root)
    with tempfile.TemporaryDirectory(prefix="nhsk2-original-") as tmp:
        view = Path(tmp).resolve()
        for name in ("lessons", "reviews"):
            shutil.copytree(root / "localization" / name, view / "localization" / name)
        (view / LESSONS).mkdir(parents=True)
        for track in (root / LESSONS).parent.iterdir():
            if track.is_dir() and track.name != LESSONS.name:
                (view / LESSONS.parent / track.name).symlink_to(track, target_is_directory=True)
        for path in (root / LESSONS).glob("lesson_*.json"):
            relative = path.relative_to(root)
            raw = before_newer_corrections(root, relative.as_posix())
            note = review["files"].get(relative.as_posix())
            if note:
                if not reviewed_target_matches(raw, note["baseline_git_blob_sha1"], note, review["examples"]):
                    raise ValueError(f"cannot restore the original {relative}")
                raw = without_text(raw, review["examples"])
            (view / relative).write_bytes(raw)
        yield view


def build(root: Path) -> dict:
    """Recompute the reviewed hashes; refuses any change beyond example text."""
    examples = manifest(root)["examples"]
    sources = json.loads((root / BASELINE).read_bytes())["sources"]
    frozen = {row["path"]: row["git_blob_sha1"] for row in sources["lessons"] + sources["generators"]}
    files = {}
    for path in sorted((root / LESSONS).glob("lesson_*.json")):
        relative = path.relative_to(root).as_posix()
        raw = before_newer_corrections(root, relative)
        if blob(raw) == frozen[relative]:
            continue
        note = {"baseline_git_blob_sha1": frozen[relative], "reviewed_git_blob_sha1": blob(raw)}
        if not reviewed_target_matches(raw, frozen[relative], note, examples):
            raise ValueError(f"{relative} changed more than its grammar example text")
        files[relative] = note
    generators = {path: {"baseline_git_blob_sha1": frozen[path],
                         "reviewed_git_blob_sha1": blob((root / path).read_bytes())} for path in GENERATORS}
    return {**manifest(root), "generators": generators, "files": files}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="record the current lessons as reviewed")
    args = parser.parse_args()
    current = build(ROOT)
    if args.write:
        (ROOT / MANIFEST).write_bytes(encode(current))
    elif current != manifest(ROOT):
        raise ValueError("nhsk2 lessons or a generator changed since the last review; "
                         "read the change, then run --write")
    print(f"nhsk2 lessons that differ from the baseline only by example text: {len(current['files'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
