#!/usr/bin/env python3
"""Guard the frozen P0 source baseline before changing localized HSK assets.

The baseline records Git blob IDs from an audited main snapshot. The guard
does not rewrite source files, compile locale packs, or make network requests.
A byte change is a REVIEW BLOCKER for this P0 phase, not proof of a bug.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from itertools import count
import json
from pathlib import Path, PurePosixPath
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
BASELINE_FILE = ROOT / "localization/baselines/source_git_blobs.json"
REVIEWED_UI_FILE = ROOT / "localization/baselines/reviewed_ui_changes.json"
UPSTREAM_MAIN_FILE = ROOT / "localization/baselines/reviewed_main_source_changes.json"
VERIFIED_UPSTREAM_MAIN_COMMIT = "66ac3d4e94ead8a3c34d45910ffe60f988bf1cf5"
# Exact editorial migration for PR #405, independently proven by the N1
# regression. Other revisions of this lesson (and every other lesson) remain blocked.
REVIEWED_N1_TEACHER_GREETING = (
    "app/static/course_v3_data/nhsk1/lesson_04.json",
    "a745936a5a904fa47369ead9993414dfe3054496",
    "e3b563ebcde63683f757394593db6c802e9405a9",
)
# Owner, 2026-12-25: the Uzbek of 不客气 and 不谢 said «iltimos» (please). Only these
# three phrases of these files may differ, and undoing them must give the frozen bytes back.
REVIEWED_WELCOME_FILES = frozenset((
    "app/static/course_v3_data/hsk1/lesson_04.json", "app/static/course_v3_data/hsk1/lesson_05.json",
    "app/static/course_content/hsk1/lesson_02.json", "app/static/course_data/hsk1.json",
))
REVIEWED_WELCOME = (  # corrected, original; the longest first
    ("arzimaydi (so'zma-so'z: rahmat aytmang)", "iltimos (so'zma-so'z: rahmat yo'q)"),
    ("Arzimaydi!", "Iltimos (muammo yo'q)!"),
    ("arzimaydi", "iltimos, muammo yo'q"),
)
# Owner, 2026-12-25: wrong or misspelled translations of the old HSK 1 course, one list.
REVIEWED_HSK1_FILE = Path("localization/baselines/reviewed_hsk1_translations.json")
# Owner, 2026-12-26: the same for HSK 2-4 and the remains in HSK 1 and HSK 3.0; newer, so undone first.
REVIEWED_COURSE_FILE = Path("localization/baselines/reviewed_course_translations.json")
LESSON_FILE = re.compile(
    r"^app/static/course_v3_data/(hsk[1-4]|nhsk[1-3])/lesson_(\d+)\.json$"
)
LESSON_COPY = re.compile(
    r"^app/static/(course_v3_data/n?hsk[1-4]/|course_content/hsk1/|course_data/hsk)\w+\.json$"
)
EXPECTED_TRACKS = frozenset(("hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"))
SOURCE_GROUPS = frozenset((
    "lessons", "legacy_content", "ui_catalog_origins", "generators"
))


def git_blob_sha1(raw: bytes) -> str:
    """Compute Git's blob ID without Git or an external dependency."""
    header = b"blob " + str(len(raw)).encode("ascii") + b"\x00"
    return hashlib.sha1(header + raw).hexdigest()


def before_welcome_correction(relative: str, raw: bytes) -> bytes | None:
    """The file with only the corrected phrases undone; None when that is not its story."""
    if relative not in REVIEWED_WELCOME_FILES or any(original.encode() in raw for _, original in REVIEWED_WELCOME):
        return None
    for corrected, original in REVIEWED_WELCOME:
        raw = raw.replace(corrected.encode(), original.encode())
    return raw


def hsk1_corrections(root: Path) -> dict | None:
    path = root / REVIEWED_HSK1_FILE
    if not path.is_file():
        return None
    review = json.loads(path.read_text(encoding="utf-8"))
    rows = review.get("corrections")
    if (review.get("schema_version") != 1 or not isinstance(rows, list) or not rows
            or not all(isinstance(name, str) and name.startswith("app/static/") for name in review.get("files", [None]))
            or not all(isinstance(row, dict) and set(row) == {"lang", "zh", "from", "to", "kind"}
                       and all(isinstance(value, str) and value for value in row.values())
                       and row["lang"] in ("uz", "ru", "tj") and row["from"] != row["to"] for row in rows)):
        raise ValueError("invalid HSK 1 translation review")
    return review


def before_hsk1_corrections(relative: str, raw: bytes, review: dict | None) -> bytes:
    """The file with only the reviewed corrections undone, last first; other files as they are."""
    if review and relative.startswith(tuple(review["files"])):
        for row in reversed(review["corrections"]):
            raw = raw.replace(row["to"].encode(), row["from"].encode())
    return raw


def course_corrections(root: Path) -> dict | None:
    path = root / REVIEWED_COURSE_FILE
    if not path.is_file():
        return None
    review = json.loads(path.read_text(encoding="utf-8"))
    if review.get("schema_version") != 1 or not review.get("courses"):
        raise ValueError("invalid course translation review")
    for course in review["courses"]:
        rows = course["corrections"]
        if (not all(set(row) == {"lang", "zh", "from", "to"} and all(row.values())
                    and row["lang"] in ("uz", "ru", "tj") and row["from"] != row["to"] for row in rows)
                or not all(LESSON_COPY.match(name) and applied
                           and all(int(number) < len(rows) for number in applied)
                           for name, applied in course["applied"].items())):
            raise ValueError("invalid course translation review")
    if not all(LESSON_COPY.match(tile["file"]) and tile["lang"] in ("uz", "ru", "tj")
               and set(tile["from"]) == set(tile["to"]) == {"answer_tokens", "tokens"} for tile in review["tiles"]):
        raise ValueError("invalid course translation review")
    return review


def _in_language(value, lang: str, edit, inside: bool = False):
    """The same tree, with edit() on every text of one language, in file order."""
    if isinstance(value, dict):
        return {key: _in_language(item, lang, edit, _is_language(key, lang, inside)) for key, item in value.items()}
    if isinstance(value, list):
        return [_in_language(item, lang, edit, inside) for item in value]
    return edit(value) if inside and isinstance(value, str) else value


def _is_language(key: str, lang: str, inside: bool) -> bool:
    for name in ("uz", "ru", "tj"):
        if key == name or key.endswith("_" + name):
            return name == lang
    return inside


def before_course_corrections(relative: str, raw: bytes, review: dict | None) -> bytes:
    """The file with only the reviewed course corrections undone: the tiles, then the rows, last first."""
    courses = [course for course in (review or {}).get("courses", ()) if relative in course["applied"]]
    if not courses:
        return raw
    try:
        data = json.loads(raw)
        for tile in review["tiles"]:
            if tile["file"] == relative:
                card = data
                for step in tile["path"]:
                    card = card[step]
                for field, words in tile["from"].items():
                    if card[field][tile["lang"]] != tile["to"][field]:
                        return raw
                    card[field][tile["lang"]] = words
    except (ValueError, TypeError, KeyError, IndexError):
        return raw
    for course in courses:
        for number, before in sorted(((int(key), value) for key, value in course["applied"][relative].items()), reverse=True):
            row = course["corrections"][number]
            right, wrong, right_before, seen = row["to"].strip("*"), row["from"].strip("*"), set(before), count()

            def undo(text: str) -> str:
                first, *rest = text.split(right)
                return first + "".join((right if next(seen) in right_before else wrong) + part for part in rest)

            data = _in_language(data, row["lang"], undo)
    layout = {"indent": 2} if raw.startswith(b"{\n") else {"separators": (",", ":")}
    return (json.dumps(data, ensure_ascii=False, **layout) + "\n").encode()


def _safe_relative_path(path: object) -> bool:
    if not isinstance(path, str) or not path:
        return False
    posix = PurePosixPath(path)
    return not posix.is_absolute() and ".." not in posix.parts and "\\" not in path


def check_baseline(root: Path, baseline: dict, reviewed_ui: dict | None = None,
                   upstream_main: dict | None = None) -> dict:
    """Compare recorded source *bytes* and basic lesson identity, read-only."""
    if baseline.get("schema_version") != 1:
        raise ValueError("unsupported source baseline schema version")
    if not baseline.get("baseline_main_commit"):
        raise ValueError("baseline has no source commit")
    groups = baseline.get("sources")
    if not isinstance(groups, dict) or set(groups) != SOURCE_GROUPS:
        raise ValueError("baseline source groups missing or unexpected")
    rows = []
    approved_count = 0
    upstream_count = 0
    # Exact editorial patch proof; this is not a blanket hash refresh.
    if __package__:
        from .course_ru_builder_review import entries, reviewed_target_matches
        from . import course_nhsk2_example_review as nhsk2_review
    else:
        from course_ru_builder_review import entries, reviewed_target_matches
        import course_nhsk2_example_review as nhsk2_review
    ru_reviews = entries(root)
    ru_reviewed_count = 0
    nhsk2_reviews = nhsk2_review.manifest(root)
    nhsk2_reviewed_count = 0
    reviewed_n1_greeting_count = 0
    welcome_count = 0
    hsk1_review = hsk1_corrections(root)
    hsk1_count = 0
    course_review = course_corrections(root)
    course_count = 0
    approved = {}
    upstream = {}
    if reviewed_ui is not None:
        if (reviewed_ui.get("schema_version") != 1
                or reviewed_ui.get("baseline_main_commit") != baseline["baseline_main_commit"]
                or not isinstance(reviewed_ui.get("files"), dict)):
            raise ValueError("invalid reviewed UI migration manifest")
        approved = reviewed_ui["files"]
        for rel, note in approved.items():
            if (not _safe_relative_path(rel) or not isinstance(note, dict)
                    or not re.fullmatch(r"[0-9a-f]{40}", str(note.get("baseline_sha1", "")))
                    or not re.fullmatch(r"[0-9a-f]{40}", str(note.get("reviewed_sha1", "")))
                    or not str(note.get("reason", "")).strip()):
                raise ValueError("malformed reviewed UI migration entry")
    if upstream_main is not None:
        if (set(upstream_main) != {
                "schema_version", "baseline_main_commit", "upstream_main_commit",
                "status", "purpose", "files"
            } or upstream_main["schema_version"] != 1
                or upstream_main["baseline_main_commit"] != baseline["baseline_main_commit"]
                or upstream_main["upstream_main_commit"] != VERIFIED_UPSTREAM_MAIN_COMMIT
                or upstream_main["status"] !=
                "VERIFIED_MAIN_BLOB_PROVENANCE_ONLY_NOT_ASSESSMENT_CERTIFICATION"
                or not isinstance(upstream_main["files"], dict)
                or not upstream_main["files"]):
            raise ValueError("invalid verified upstream main source manifest")
        upstream = upstream_main["files"]
        if set(upstream) & set(approved):
            raise ValueError("upstream main and UI review grants overlap")
        for rel, note in upstream.items():
            if (not _safe_relative_path(rel) or not isinstance(note, dict)
                    or set(note) != {
                        "baseline_sha1", "upstream_main_sha1", "group", "reason"
                    } or note.get("group") not in SOURCE_GROUPS
                    or not re.fullmatch(r"[0-9a-f]{40}", str(note.get("baseline_sha1", "")))
                    or not re.fullmatch(r"[0-9a-f]{40}", str(note.get("upstream_main_sha1", "")))
                    or note["baseline_sha1"] == note["upstream_main_sha1"]
                    or not str(note.get("reason", "")).strip()):
                raise ValueError("invalid verified upstream source entry")
    seen = set()
    group_counts = Counter()
    lesson_tracks = Counter()
    for group, entries in groups.items():
        if not isinstance(entries, list):
            raise ValueError("baseline entries must be arrays")
        for item in entries:
            if not isinstance(item, dict):
                raise ValueError("baseline row must be object")
            relative = item.get("path")
            if not _safe_relative_path(relative):
                raise ValueError("unsafe source baseline path")
            if relative in seen:
                raise ValueError("duplicate source baseline path: " + relative)
            seen.add(relative)
            group_counts[group] += 1
            expected = item.get("git_blob_sha1")
            if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{40}", expected):
                raise ValueError("invalid baseline Git blob for " + relative)
            if not isinstance(item.get("bytes"), int) or item["bytes"] < 0:
                raise ValueError("invalid baseline file size for " + relative)
            lesson_match = LESSON_FILE.match(relative)
            # Track counts describe the *recorded baseline*, not only files
            # still present on disk. A missing file must remain a review
            # finding rather than turning into a misleading schema error.
            if lesson_match:
                lesson_tracks[lesson_match.group(1)] += 1
            path = root / relative
            issue = None
            if not path.is_file():
                issue = "source_missing"
            else:
                try:
                    raw = path.read_bytes()
                    # Everything below judges the file as it was before these corrections.
                    newest = before_course_corrections(relative, raw, course_review)
                    course_count += newest != raw
                    undone = before_hsk1_corrections(relative, newest, hsk1_review)
                    hsk1_count += undone != newest
                    raw = undone
                    if len(raw) != item["bytes"]:
                        issue = "byte_size_changed"
                    current_blob = git_blob_sha1(raw)
                    if current_blob != expected:
                        waiver = approved.get(relative)
                        if (waiver and group == "ui_catalog_origins"
                                and waiver["baseline_sha1"] == expected
                                and waiver["reviewed_sha1"] == current_blob):
                            approved_count += 1
                            issue = None
                        else:
                            upstream_note = upstream.get(relative)
                            if (upstream_note and upstream_note["group"] == group
                                    and upstream_note["baseline_sha1"] == expected
                                    and upstream_note["upstream_main_sha1"] == current_blob):
                                upstream_count += 1
                                issue = None
                            elif (group == "lessons" and relative in ru_reviews
                                  and reviewed_target_matches(relative, raw, expected, ru_reviews[relative])):
                                ru_reviewed_count += 1
                                issue = None
                            elif (group == "lessons" and relative in nhsk2_reviews["files"]
                                  and nhsk2_review.reviewed_target_matches(
                                      raw, expected, nhsk2_reviews["files"][relative],
                                      nhsk2_reviews["examples"])):
                                nhsk2_reviewed_count += 1
                                issue = None
                            elif (group == "generators"
                                  and nhsk2_reviews["generators"].get(relative) == {
                                      "baseline_git_blob_sha1": expected,
                                      "reviewed_git_blob_sha1": current_blob}):
                                issue = None
                            elif (group == "lessons"
                                  and (relative, expected, current_blob) == REVIEWED_N1_TEACHER_GREETING):
                                reviewed_n1_greeting_count += 1
                                issue = None
                            elif ((before := before_welcome_correction(relative, raw)) is not None
                                  and (git_blob_sha1(before) == expected
                                       or group == "lessons" and relative in ru_reviews
                                       and reviewed_target_matches(relative, before, expected, ru_reviews[relative]))):
                                welcome_count += 1
                                issue = None
                            else:
                                issue = "source_bytes_changed"
                    if lesson_match:
                        try:
                            lesson = json.loads(raw.decode("utf-8"))
                        except (UnicodeError, json.JSONDecodeError):
                            if issue is None:
                                issue = "invalid_lesson_json"
                        else:
                            if not isinstance(lesson, dict):
                                if issue is None:
                                    issue = "invalid_lesson_shape"
                            elif (lesson.get("level") != lesson_match.group(1)
                                  or lesson.get("lesson_id") != int(lesson_match.group(2))):
                                if issue is None:
                                    issue = "lesson_identity_mismatch"
                except OSError:
                    issue = "source_unreadable"
            if issue:
                rows.append({"path": relative, "group": group, "issue": issue})

    if set(ru_reviews) - seen:
        raise ValueError("reviewed Russian lesson contains unknown frozen source")
    if set(nhsk2_reviews["files"]) - seen:
        raise ValueError("reviewed nhsk2 lesson contains unknown frozen source")
    if set(approved) - seen:
        raise ValueError("reviewed UI migration contains unknown frozen source")
    if set(upstream) - seen:
        raise ValueError("reviewed main migration contains unknown frozen source")
    if any(note["group"] != next(group for group, entries in groups.items()
                                  if any(item["path"] == rel for item in entries))
           for rel, note in upstream.items()):
        raise ValueError("reviewed main entry has wrong baseline source group")
    for group, entries in groups.items():
        for entry in entries:
            note = upstream.get(entry["path"])
            if note and entry["git_blob_sha1"] != note["baseline_sha1"]:
                raise ValueError("reviewed main source has wrong frozen original SHA")
    if any(
        row["path"] in approved and row["group"] != "ui_catalog_origins"
        for row in rows
    ):
        raise ValueError("reviewed UI migration attempts to waive non-UI source")
    source_count = baseline.get("source_count")
    if not isinstance(source_count, int) or source_count != len(seen):
        raise ValueError("baseline source count disagrees with entries")
    declared_tracks = baseline.get("track_counts")
    if not isinstance(declared_tracks, dict) or set(declared_tracks) != EXPECTED_TRACKS:
        raise ValueError("baseline track counts incomplete")
    # Counter omits keys with zero observations; the manifest lists all
    # seven tracks explicitly, including empty tracks in minimal test data.
    if {track: lesson_tracks[track] for track in EXPECTED_TRACKS} != declared_tracks:
        raise ValueError("baseline lesson file counts disagree with track counts")
    return {
        "schema_version": 1,
        "baseline_main_commit": baseline["baseline_main_commit"],
        "source_files_checked": len(seen),
        "groups": dict(sorted(group_counts.items())),
        "lesson_tracks": dict(sorted(lesson_tracks.items())),
        "review_blockers": len(rows),
        "reviewed_ui_changes": approved_count,
        "reviewed_russian_card_changes": ru_reviewed_count,
        "reviewed_n1_greeting_changes": reviewed_n1_greeting_count,
        "reviewed_welcome_corrections": welcome_count,
        "reviewed_hsk1_translation_files": hsk1_count,
        "reviewed_course_translation_files": course_count,
        "reviewed_nhsk2_example_changes": nhsk2_reviewed_count,
        "verified_upstream_main_changes": upstream_count,
        "status": ("review_required" if rows else
                   "verified_main_snapshot_with_reviewed_ui" if upstream_count else
                   "byte_baseline_intact_with_reviewed_ui" if approved_count else
                   "byte_baseline_intact"),
        "findings": rows,
        "note": "Byte equality proves neither translation quality nor live lesson access security.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=BASELINE_FILE)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--reviewed-ui", type=Path, default=REVIEWED_UI_FILE)
    parser.add_argument("--upstream-main", type=Path, default=UPSTREAM_MAIN_FILE)
    parser.add_argument("--output", type=Path, help="optional JSON report path")
    args = parser.parse_args()
    try:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        reviewed = (json.loads(args.reviewed_ui.read_text(encoding="utf-8"))
                    if args.reviewed_ui.exists() else None)
        upstream = (json.loads(args.upstream_main.read_text(encoding="utf-8"))
                    if args.upstream_main.exists() else None)
        report = check_baseline(args.root, baseline, reviewed_ui=reviewed,
                                upstream_main=upstream)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print("Invalid or unreadable baseline:", exc, file=sys.stderr)
        return 1
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
    print("Frozen sources:", report["source_files_checked"],
          "| Lessons:", report["groups"].get("lessons", 0),
          "| Verified main revisions:", report["verified_upstream_main_changes"],
          "| Review blockers:", report["review_blockers"])
    for row in report["findings"][:20]:
        print("REVIEW:", row["issue"], row["path"])
    return 1 if report["review_blockers"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
