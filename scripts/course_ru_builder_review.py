"""Apply and prove exact reviewed Russian reverse-builder edits, locally."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path("localization/baselines/reviewed_ru_reverse_builders.json")
FIELDS = ("translation", "tokens", "answer_tokens")


def encode(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def blob(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def entries(root: Path) -> dict:
    if not (root / MANIFEST).is_file():
        return {}
    data = json.loads((root / MANIFEST).read_bytes())
    if set(data) != {"schema_version", "files"} or data["schema_version"] != 1 or not isinstance(data["files"], dict):
        raise ValueError("invalid Russian builder review manifest")
    return data["files"]


def replace(raw: bytes, path: str, review: dict, *, backwards: bool = False) -> bytes:
    level, lesson = review["level"], review["lesson"]
    if (level not in ("hsk1", "hsk2", "nhsk1")
            or type(lesson) is not int
            or path != f"app/static/course_v3_data/{level}/lesson_{lesson:02d}.json"
            or (level, lesson) == ("nhsk1", 4)
            or not review.get("reason")):
        raise ValueError("Russian builder review outside scope")
    lesson_data = json.loads(raw)
    if (lesson_data.get("level"), lesson_data.get("lesson_id")) != (level, lesson):
        raise ValueError("Russian builder review lesson changed")
    matched = [section for section in lesson_data["sections"] if section["section_no"] == review["section"]]
    if len(matched) != 1 or type(review["card"]) is not int or review["card"] < 1:
        raise ValueError("Russian builder review section changed")
    c = matched[0]["cards"][review["card"] - 1]
    if c.get("type") != "reverse_builder" or c.get("zh") != review["zh"]:
        raise ValueError("Russian builder reviewed card changed")
    before, after = review["before"], review["after"]
    answer, bank = after["answer_tokens"], after["tokens"]
    if (set(before) != set(FIELDS) or set(after) != set(FIELDS)
            or not 2 <= len(answer) <= 9
            or after["translation"] != " ".join(answer)
            or any("(" in w or ")" in w for w in answer + bank)
            or Counter(answer) - Counter(bank)):
        raise ValueError("invalid revised Russian builder answer")
    prior, next_ = (after, before) if backwards else (before, after)
    if {field: c[field]["ru"] for field in FIELDS} != prior:
        raise ValueError("Russian builder review exact values changed")
    for field in FIELDS:
        c[field]["ru"] = next_[field]
    return encode(lesson_data)


def reviewed_target_matches(path: str, raw: bytes, frozen_sha: str, review: dict) -> bool:
    """Undo only the three RU fields, then verify *all* original bytes."""
    if review.get("baseline_git_blob_sha1") != frozen_sha:
        return False
    try:
        original = replace(raw, path, review, backwards=True)
        return blob(original) == frozen_sha and replace(original, path, review) == raw
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        return False


def before_later_corrections(path: str, raw: bytes) -> bytes:
    """The file as it was when these edits were reviewed: the translation corrections of December 2026 are newer."""
    if __package__:
        from . import i18n_baseline_guard as guard
    else:
        import i18n_baseline_guard as guard
    raw = guard.before_course_corrections(path, raw, guard.course_corrections(ROOT))
    raw = guard.before_hsk1_corrections(path, raw, guard.hsk1_corrections(ROOT))
    return guard.before_welcome_correction(path, raw) or raw


def reviewed(path: str, now: bytes, review: dict, *, apply: bool) -> bytes:
    """The lesson with its reviewed edit, proven; a lesson fresh from the generator gets the edit with `apply`."""
    expected = review["baseline_git_blob_sha1"]
    old = before_later_corrections(path, now)
    if reviewed_target_matches(path, old, expected, review):
        return now
    if not apply or blob(old) != expected:
        raise ValueError(f"Russian builder review proof failed: {path}")
    new = replace(now, path, review)
    if not reviewed_target_matches(path, before_later_corrections(path, new), expected, review):
        raise ValueError(f"Russian builder review reversibility failed: {path}")
    return new


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--level", choices=("hsk1", "hsk2", "nhsk1"))
    args = parser.parse_args()
    reviews = entries(ROOT)
    if not reviews:
        raise ValueError("missing Russian builder review manifest")
    pending = []
    checked = 0
    for relative, review in reviews.items():
        if args.level and review["level"] != args.level:
            continue
        path = ROOT / relative
        now = path.read_bytes()
        new = reviewed(relative, now, review, apply=args.apply)
        if new != now:
            pending.append((path, new))
        checked += 1
    for path, new in pending:
        path.write_bytes(new)
    print(f"Verified Russian reverse builders: {checked}; applied: {len(pending)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
