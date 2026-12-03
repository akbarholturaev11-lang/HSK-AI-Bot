"""Compile reviewed source material without regenerating frozen course JSON.

One compiler emits private exercise packs and per-part result/curiosity data.
Unreviewed/unsupported parts explicitly fall back. Structural validity never
promotes an unreviewed translation to semantic approval.
"""
from __future__ import annotations

from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.services.course_exercise_receipt_service import ReceiptSnapshot
from app.services.course_learning_loop_content import (
    LEVELS, LOCALES, LocalizedText, PartLearningLoopContent, canonical_json, content_digest,
)
from app.services.course_lesson_plan_service import CARD_SKILL, TRIMMABLE_PURPOSES, _protected
from app.services.course_p3_grammar_localization import apply_native_grammar_locales

REVIEW_PATH = Path("localization/lessons/learning_loop_objectives.json")
P3_PATH = Path("localization/lessons/nhsk2_grammar_uz_ru_tj.tsv")
OUTPUT_PATH = Path("app/course_content/learning_loop")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_context(level, source_lesson, seed, block):
    from scripts.gen_course_v3_from_seed import loadjson
    return content_digest({"level": level, "source_lesson": source_lesson,
        "goal": loadjson(seed.get("goal"), {}), "block": block})


def read_reviews(root, seed_loader):
    source = (root / REVIEW_PATH).read_bytes()
    catalog = json.loads(source)
    if (set(catalog) != {"schema_version", "review_scope", "entries"}
            or type(catalog["schema_version"]) is not int or catalog["schema_version"] != 1):
        raise ValueError("invalid learning-loop review catalog")
    reviews, seen = {}, set()
    from scripts.gen_course_v3_from_seed import loadjson
    for row in catalog["entries"]:
        required = {"id", "level", "source_lesson", "source_block", "start_line", "turn_count",
            "target_turn_index", "statement", "scene", "mission", "next_question", "mode",
            "status", "reviewed_locales", "qa_note", "context_sha"}
        if set(row) != required | ({"tokens"} if row.get("mode") == "tiles" else {"distractors"}):
            raise ValueError("invalid review fields")
        if (not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,100}", row["id"])
                or row["id"] in seen or row["level"] not in LEVELS or row["status"] != "agent_reviewed"
                or sorted(row["reviewed_locales"]) != sorted(LOCALES) or not row["qa_note"]):
            raise ValueError("missing/duplicate semantic review")
        if (any(type(row[key]) is not int or row[key] < 0 for key in ("source_lesson", "source_block", "start_line"))
                or not 2 <= row["turn_count"] <= 6 or not 1 <= row["target_turn_index"] < row["turn_count"]):
            raise ValueError("invalid reviewed source window")
        for field in ("statement", "scene", "mission", "next_question"):
            LocalizedText.model_validate(row[field])
        seed = seed_loader(row["level"], row["source_lesson"])
        block = loadjson(seed.get("dialogue_json"), [])[row["source_block"]]
        if source_context(row["level"], row["source_lesson"], seed, block) != row["context_sha"]:
            raise ValueError("reviewed source context changed")
        lines = block.get("dialogue", [])[row["start_line"]:row["start_line"] + row["turn_count"]]
        if len(lines) != row["turn_count"] or {line.get("speaker") for line in lines} != {"A", "B"}:
            raise ValueError("reviewed scene has no coherent two-role window")
        for line in lines:
            if not all(type(line.get(key)) is str and line[key].strip() for key in ("zh", "pinyin", *LOCALES)):
                raise ValueError("incomplete original dialogue identity/locales")
        answer = lines[row["target_turn_index"]]["zh"]
        if any(answer in row["next_question"][lang] for lang in LOCALES):
            raise ValueError("next question reveals the answer")
        if any(answer == line["zh"] for line in lines[:row["target_turn_index"]]):
            raise ValueError("a visible scene turn exposes the model")
        if row["mode"] == "tiles":
            if (not 2 <= len(row["tokens"]) <= 30
                    or "".join(row["tokens"]) != re.sub(r"[\s，。！？、；：,.!?;:]", "", answer)):
                raise ValueError("tile rubric changes original response")
        elif row["mode"] == "choice":
            if (not 1 <= len(row["distractors"]) <= 7
                    or len(set([answer, *row["distractors"]])) != len(row["distractors"]) + 1):
                raise ValueError("ambiguous/duplicate choice rubric")
        else:
            raise ValueError("unsupported reviewed response mode")
        seen.add(row["id"])
        reviews.setdefault((row["level"], row["source_lesson"]), []).append((row, lines))
    return reviews, sha(source)


def mandatory_teaching_refs(lesson, level, order):
    refs = []
    for si, section in enumerate(lesson.get("sections", []), 1):
        number = section.get("section_no", si)
        for ci, card in enumerate(section.get("cards", []), 1):
            optional = (section.get("section_purpose") in TRIMMABLE_PURPOSES
                and CARD_SKILL.get(card.get("type")) and not _protected(card))
            if not optional:
                refs.append(f"lesson:{level}:{order}:section:{number}:card:{ci}")
    return refs


def admitted_window(lesson, lines):
    """Require exact contiguous original Chinese, pinyin and three meanings.

    gate_dialogue_blocks may remove middle turns; such fragments cannot be
    stitched back into a conversation by matching only individual strings.
    """
    signature = lambda line: tuple(line.get(k) for k in ("speaker", "zh", "pinyin"))
    wanted = [signature(line) for line in lines]
    for bi, block in enumerate(lesson.get("dialogues", [])):
        shown = block.get("dialogue", [])
        for start in range(len(shown) - len(lines) + 1):
            if [signature(line) for line in shown[start:start + len(lines)]] != wanted:
                continue
            if not all((actual.get("text") or {}).get(lang) == original[lang]
                for actual, original in zip(shown[start:start + len(lines)], lines) for lang in LOCALES):
                continue
            return [f"dialogues.{bi}.dialogue.{start+i}" for i in range(len(lines))]
    return None


def shuffled(values, seed):
    # Hash ordering is identical on supported Python versions, including for
    # repeated tiles. No allocation, sales-arm or global random state is used.
    return [value for _, value in sorted(enumerate(values),
        key=lambda pair: content_digest([seed, pair[0], pair[1]]))]


def build_task(row, lines, refs, source_sha, language, family):
    target = lines[row["target_turn_index"]]
    mode = "tiles" if row["mode"] == "tiles" else "recognition_choice"
    question = {"prompt": row["mission"][language] if family == "mission" else row["scene"][language]}
    if mode == "tiles":
        question.update(tokens=shuffled(row["tokens"], row["id"]), answer_tokens=row["tokens"])
    else:
        options = shuffled([target["zh"], *row["distractors"]], row["id"])
        question.update(options=options, answer_index=options.index(target["zh"]))
    return ReceiptSnapshot.model_validate({"version": 1, "item_id": row["id"] + "." + family,
        "exposure_id": row["id"], "purpose": "mission" if family == "mission" else "formative",
        "objective_id": row["id"], "response_mode": mode, "rubric_version": "source_response_v1",
        "key_exposed": family == "scene",  # local formative feedback, never unaided proof
        "source_sha": source_sha, "source_refs": refs, "language": language,
        "question": question, "presentation": {"family": family, "scene_label": row["scene"][language],
            "target_turn_index": row["target_turn_index"], "turns": [
                {"source_ref": ref, "speaker": line["speaker"], "zh": line["zh"],
                 "pinyin": line["pinyin"], "translation": line[language]}
                for line, ref in zip(lines, refs)]}})


def compile_contents(root: Path, *, seed_loader=None):
    from scripts.gen_course_v3_from_seed import load_seed_lesson, segment_zh
    from app.services.course_v3_parts import total_parts
    from scripts.i18n_canonical_grammar_catalog import audit_canonical_grammar
    audit_canonical_grammar(root)  # fresh strict P3 source/locale/mirror proof
    seed_loader = seed_loader or load_seed_lesson
    reviews, review_sha = read_reviews(root, seed_loader)
    p3_sha = sha((root / P3_PATH).read_bytes())
    outputs, materials, questions, chosen = {}, {}, {}, {}
    reasons = Counter()
    known = {"hsk20": set(), "hsk30": set()}
    for level in LEVELS:
        track = "hsk30" if level.startswith("nhsk") else "hsk20"
        for order in range(1, total_parts(level) + 1):
            path = root / f"app/static/course_v3_data/{level}/lesson_{order:02d}.json"
            raw = path.read_bytes(); original = json.loads(raw)
            if (original.get("level"), original.get("lesson_id")) != (level, order):
                raise ValueError("course part identity mismatch")
            # Authenticated clients resolve P3 after access. Offline compilation
            # applies the same source-checked local overlay, never a new draft.
            lesson = apply_native_grammar_locales(original, level=level, lesson_order=order,
                course_data_root=root / "app/static/course_v3_data")
            words = {word["zh"] for word in lesson.get("active_words", []) if word.get("zh")}
            available_words = known[track] | words
            source_sha = sha(raw)
            data = {"version": 1, "content_version": "learning_loop_content_v1", "level": level,
                "track": track, "lesson_order": order, "source_sha": source_sha, "fallback_reason": "unreviewed"}
            candidates = reviews.get((level, lesson.get("source_lesson")), [])
            for row, lines in candidates:
                refs = admitted_window(lesson, lines)
                if refs is None:
                    data["fallback_reason"] = "no_coherent_scene"
                    continue
                required = mandatory_teaching_refs(lesson, level, order)
                if not 1 <= len(required) <= 24:
                    data["fallback_reason"] = "teaching_unavailable"
                    continue
                target = lines[row["target_turn_index"]]
                phrases = [target["zh"], *row.get("distractors", [])]
                if any(segment_zh(phrase, available_words) is None for phrase in phrases):
                    data["fallback_reason"] = "teaching_unavailable"
                    continue
                if row["mode"] == "tiles" and any(token not in available_words for token in row["tokens"]):
                    data["fallback_reason"] = "unsupported_task"
                    continue
                tasks = [build_task(row, lines, refs, source_sha, lang, family)
                    for lang in LOCALES for family in ("scene", "mission")]
                for lang in LOCALES:
                    payload = {"version": 2, "source_sha": source_sha, "review_sha": review_sha, "p3_sha": p3_sha,
                        "tasks": [task.model_dump(mode="json") for task in tasks if task.language == lang]}
                    payload["digest"] = content_digest(payload)
                    outputs[f"{level}/lesson_{order}_{lang}.json"] = payload
                data.update(fallback_reason=None, available_task_ids=[row["id"] + ".scene", row["id"] + ".mission"],
                    can_do={"id": row["id"], "statement": row["statement"],
                    "scene": row["scene"], "task_ids": [row["id"] + ".mission"], "required_teaching_refs": required,
                    "response_mode": tasks[0].response_mode, "rubric_version": tasks[0].rubric_version,
                    "model": {key: target[key] for key in ("zh", "pinyin", *LOCALES)}})
                questions[(level, order)] = row["next_question"]
                chosen[(level, order)] = row["id"] + ".mission"
                break
            if data["fallback_reason"]:
                reasons[data["fallback_reason"]] += 1
            materials[(level, order)] = data
            known[track].update(words)
    for (level, order), data in materials.items():
        nxt = materials.get((level, order + 1))
        if nxt and nxt.get("can_do"):
            data.update(next_question=questions[(level, order+1)], next_task_id=chosen[(level, order+1)],
                        next_source_sha=nxt["source_sha"])
        material = PartLearningLoopContent.model_validate(data)
        body = material.model_dump(mode="json")
        outputs[f"{level}/lesson_{order}_sidecar.json"] = {
            "content": body, "digest": content_digest(body), "review_sha": review_sha, "p3_sha": p3_sha}
    manifest = {"version": 1, "parts": len(materials), "reviewed_objectives": sum(map(len, reviews.values())),
        "available_parts": len(chosen), "fallback_parts": dict(sorted(reasons.items())),
        "review_sha": review_sha, "p3_sha": p3_sha,
        "files": {path: content_digest(value) for path, value in sorted(outputs.items())}}
    outputs["manifest.json"] = manifest
    return outputs, {key: value for key, value in manifest.items() if key != "files"}


def build(root: Path, *, mode: str, output: Path | None = None):
    output = output or root / OUTPUT_PATH
    # Private generated content may never be directed into anonymous assets.
    if output.resolve().is_relative_to((root / "app/static").resolve()):
        raise ValueError("learning-loop content must remain outside static assets")
    values, summary = compile_contents(root)
    stale = []
    for relative, value in values.items():
        path = output / relative
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        if not path.is_file() or path.read_text(encoding="utf-8") != encoded:
            stale.append(relative)
    if mode == "check" and stale:
        raise ValueError(f"stale learning-loop artifacts: {len(stale)}")
    if mode == "write":
        # Validate the complete source/review set first. Each file is replaced
        # atomically; the hash manifest is published last, without deleting
        # an unknown/user-owned file or touching a frozen source.
        for relative in [name for name in sorted(values) if name != "manifest.json"] + ["manifest.json"]:
            path = output / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(path.suffix + ".tmp")
            temporary.write_text(json.dumps(values[relative], ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            temporary.replace(path)
    return {**summary, "artifacts": len(values), "stale": len(stale)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("audit", "check", "write"):
        modes.add_argument("--" + mode, action="store_const", const=mode, dest="mode")
    args = parser.parse_args()
    print(json.dumps(build(REPO_ROOT, mode=args.mode), sort_keys=True))


if __name__ == "__main__":
    main()
