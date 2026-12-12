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
from typing import get_args

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.services.course_exercise_receipt_service import ReceiptSnapshot
from app.services.course_learning_loop_content import (
    WORD_REVIEW_PATH, review_fingerprints,
    CAST, LEVELS, LOCALES, LocalizedText, PartLearningLoopContent, Setting, canonical_json, content_digest,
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


def checked_locale_copy(values):
    value = LocalizedText.model_validate(values)
    # Capture the observed boraсанmi / мераваm error class, while allowing
    # separate Latin proper names, pinyin and Chinese in Russian/Tajik text.
    mixed = r"[A-Za-z\u00c0-\u024f][\u0400-\u04ff]|[\u0400-\u04ff][A-Za-z\u00c0-\u024f]"
    if any(re.search(mixed, value.at(lang)) for lang in LOCALES):
        raise ValueError("mixed Latin/Cyrillic inside a learning word")
    return value


def speaker_roles(lines):
    names = [line.get("speaker") for line in lines]
    if any(not isinstance(value, str) or not value.strip() or len(value) > 120 for value in names):
        raise ValueError("a reviewed scene needs exactly two source speakers")
    speakers = list(dict.fromkeys(names))
    if len(speakers) != 2:
        raise ValueError("a reviewed scene needs exactly two source speakers")
    if set(speakers) == {"A", "B"}:
        return {value: value for value in speakers}
    # Keep raw names for source matching. Only the private presentation maps
    # the first two exact source actors to the renderer's two stable roles.
    return dict(zip(speakers, ("A", "B")))


def display_lines(row, source_lines):
    """Apply reviewed locale-only corrections after original-source admission.

    Frozen turns, Chinese, pinyin and rubrics remain the identity authority.
    Each changed display map pins its exact original three-locale values.
    """
    lines = [dict(line) for line in source_lines]
    corrections = row.get("display_overrides", [])
    if "display_overrides" in row and (not isinstance(corrections, list) or not 1 <= len(corrections) <= 6):
        raise ValueError("invalid display correction count")
    seen = set()
    for correction in corrections:
        if set(correction) != {"source_line", "original_digest", "values", "reason"}:
            raise ValueError("display correction may change locale text only")
        index = correction["source_line"]
        if (type(index) is not int or index in seen
                or not row["start_line"] <= index < row["start_line"] + len(lines)):
            raise ValueError("display correction outside reviewed window")
        offset = index - row["start_line"]
        original = {lang: source_lines[offset][lang] for lang in LOCALES}
        if correction["original_digest"] != content_digest(original):
            raise ValueError("display correction original values changed")
        values = checked_locale_copy(correction["values"]).model_dump()
        reason = correction["reason"]
        if (values == original or not isinstance(reason, str) or not reason.strip() or len(reason) > 700):
            raise ValueError("display correction needs a real reviewed change")
        lines[offset].update(values)
        seen.add(index)
    return lines


def read_reviews(root, seed_loader):
    source = (root / REVIEW_PATH).read_bytes()
    catalog = json.loads(source)
    if (set(catalog) != {"schema_version", "review_scope", "entries"}
            or type(catalog["schema_version"]) is not int or catalog["schema_version"] != 2):
        raise ValueError("invalid learning-loop review catalog")
    reviews, seen = {}, set()
    from scripts.gen_course_v3_from_seed import loadjson
    for row in catalog["entries"]:
        required = {"id", "level", "source_lesson", "source_block", "start_line", "turn_count",
            "target_turn_index", "statement", "scene", "setting", "mission", "next_question", "mode",
            "status", "reviewed_locales", "qa_note", "context_sha"}
        optional = {"display_overrides"} if "display_overrides" in row else set()
        if set(row) != required | optional | ({"tokens"} if row.get("mode") == "tiles" else {"distractors"}):
            raise ValueError("invalid review fields")
        if (not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,100}", row["id"])
                or row["id"] in seen or row["level"] not in LEVELS or row["status"] != "agent_reviewed"
                or sorted(row["reviewed_locales"]) != sorted(LOCALES) or not row["qa_note"]
                or row["setting"] not in get_args(Setting)):
            raise ValueError("missing/duplicate semantic review")
        if (any(type(row[key]) is not int or row[key] < 0 for key in ("source_lesson", "source_block", "start_line"))
                or not 2 <= row["turn_count"] <= 6 or not 1 <= row["target_turn_index"] < row["turn_count"]):
            raise ValueError("invalid reviewed source window")
        for field in ("statement", "scene", "mission", "next_question"):
            checked_locale_copy(row[field])
        seed = seed_loader(row["level"], row["source_lesson"])
        block = loadjson(seed.get("dialogue_json"), [])[row["source_block"]]
        if source_context(row["level"], row["source_lesson"], seed, block) != row["context_sha"]:
            raise ValueError("reviewed source context changed")
        lines = block.get("dialogue", [])[row["start_line"]:row["start_line"] + row["turn_count"]]
        if len(lines) != row["turn_count"]:
            raise ValueError("reviewed scene has no coherent two-role window")
        speaker_roles(lines)
        for line in lines:
            if not all(type(line.get(key)) is str and line[key].strip() for key in ("zh", "pinyin", *LOCALES)):
                raise ValueError("incomplete original dialogue identity/locales")
        for line in display_lines(row, lines):
            checked_locale_copy({lang: line[lang] for lang in LOCALES})
        answer = lines[row["target_turn_index"]]["zh"]
        if any(answer in row["next_question"][lang] for lang in LOCALES):
            raise ValueError("next question reveals the answer")
        clean = lambda text: re.sub(r"[\s，。！？、；：,.!?;:]", "", text)
        if any(clean(answer) in clean(line["zh"]) for line in lines[:row["target_turn_index"]]):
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
        scene = {lang: block.get("scene_" + lang) for lang in LOCALES}
        reviews.setdefault((row["level"], row["source_lesson"]), []).append((row, lines, scene))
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


def admitted_window(lesson, lines, *, source_scene=None):
    """Require exact contiguous original Chinese, pinyin and three meanings.

    gate_dialogue_blocks may remove middle turns; such fragments cannot be
    stitched back into a conversation by matching only individual strings.
    """
    signature = lambda line: tuple(line.get(k) for k in ("speaker", "zh", "pinyin"))
    wanted = [signature(line) for line in lines]
    for bi, block in enumerate(lesson.get("dialogues", [])):
        if source_scene is not None and block.get("scene") != source_scene:
            continue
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


def scene_partner(objective_id):
    # Stable per objective (same partner in scene, mission, every locale),
    # spread across the whole canonical cast; no random state.
    return CAST[int(content_digest(["learning_loop_partner_v1", objective_id])[:8], 16) % len(CAST)]


def build_task(row, lines, refs, source_sha, language, family):
    target = lines[row["target_turn_index"]]
    presented = display_lines(row, lines)
    roles = speaker_roles(lines)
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
            "setting": row["setting"], "partner": scene_partner(row["id"]),
            "target_turn_index": row["target_turn_index"], "turns": [
                {"source_ref": ref, "speaker": roles[line["speaker"]], "zh": line["zh"],
                 "pinyin": line["pinyin"], "translation": line[language]}
                for line, ref in zip(presented, refs)]}})


PROBE_WORDS = 4
PROBE_OPTIONS = 4
PROBE_RUBRIC = "probe_word_meaning_v1"


def _meaning_key(text):
    return re.sub(r"\s+", " ", text.strip().lower())


def _senses(text):
    # "sinfdosh, o'rtoq" has two senses; a distractor sharing either one is
    # ambiguous. Qualifiers are dropped for the comparison: "вы (мн. ч.)" and
    # "Вы (уважительная форма)" differ only in a note, so they cannot both be
    # options of one probe.
    senses = set()
    for part in re.split(r"[,;/，；、]", text):
        bare = _meaning_key(re.sub(r"[(（][^)）]*[)）]", " ", part))
        if bare or part.strip():
            senses.add(bare or _meaning_key(part))
    return senses


def _overlap(left, right):
    # Equal senses, or one sense inside another ("tashqari" in "...dan
    # tashqari"), make a meaning option ambiguous. Very short senses
    # ("он"/"она") are compared only for equality.
    return any(a == b or (min(len(a), len(b)) >= 3 and (a in b or b in a)) for a in left for b in right)


def probe_words(original, level):
    """Exact frozen vocabulary entries a word probe may assess.

    The receipt word target re-reads the same original bytes, so a probe is
    built only where it can be verified: known level word, all three meanings.
    """
    from app.services.course_v3_word_index import word_position
    words, seen = [], set()
    for index, word in enumerate(original.get("active_words") or []):
        zh = word.get("zh") if isinstance(word, dict) else None
        meaning = word.get("meaning") if isinstance(word, dict) else None
        if (isinstance(zh, str) and 0 < len(zh) <= 16 and zh not in seen and word_position(zh, level)
                and isinstance(meaning, dict)
                and all(isinstance(meaning.get(lang), str) and 0 < len(meaning[lang].strip()) <= 200 for lang in LOCALES)):
            words.append((index, word))
            seen.add(zh)
    return words


def build_probe_tasks(objective_id, words, pool, source_sha):
    """Common word-meaning probes: Hanzi + pinyin, four meanings, key private.

    Distractors come from the same part first, then earlier words of the same
    level, and never share a sense with the answer or each other in any
    locale. The same distractor words and option order serve every locale.
    """
    tasks, ids = [], []
    part_words = [word for _, word in words]
    for index, word in words:
        if len(ids) >= PROBE_WORDS:
            break
        item_id = f"{objective_id}.probe.{index}"
        same = [other for other in part_words if other["zh"] != word["zh"]]
        later = [other for other in pool if other["zh"] not in {w["zh"] for w in part_words}]
        ranked = sorted([(0, other) for other in same] + [(1, other) for other in later],
            key=lambda pair: (pair[0], content_digest(["learning_loop_probe_distractor_v1", item_id, pair[1]["zh"]])))
        taken = {lang: set(_senses(word["meaning"][lang])) for lang in LOCALES}
        picked = []
        for _, other in ranked:
            if any(_overlap(_senses(other["meaning"][lang]), taken[lang]) for lang in LOCALES):
                continue
            picked.append(other)
            for lang in LOCALES:
                taken[lang] |= _senses(other["meaning"][lang])
            if len(picked) == PROBE_OPTIONS - 1:
                break
        if len(picked) < PROBE_OPTIONS - 1:
            continue
        order = shuffled([word["zh"], *[other["zh"] for other in picked]], item_id)
        by_zh = {other["zh"]: other for other in [word, *picked]}
        for lang in LOCALES:
            options = [by_zh[zh]["meaning"][lang] for zh in order]
            for purpose in ("probe_immediate", "probe_delayed"):
                tasks.append(ReceiptSnapshot.model_validate({"version": 1, "item_id": item_id,
                    "purpose": purpose, "objective_id": objective_id, "response_mode": "recognition_choice",
                    "rubric_version": PROBE_RUBRIC, "key_exposed": False, "source_sha": source_sha,
                    "source_refs": [f"active_words.{index}"], "language": lang,
                    "question": {"prompt": word["zh"], "pinyin": str(word.get("pinyin") or "")[:700],
                        "options": options, "answer_index": order.index(word["zh"])}}))
        ids.append(item_id)
    return tasks, ids


def word_reviews(root):
    doc = json.loads((root / WORD_REVIEW_PATH).read_bytes())
    if set(doc) != {"version", "scene", "statement", "entries"} or doc["version"] != 1:
        raise ValueError("invalid word mission review")
    for field in ("scene", "statement"):
        checked_locale_copy(doc[field])
    if any(value.count("{meaning}") != 1 for value in doc["statement"].values()):
        raise ValueError("missing word mission meaning")
    rows = {row["part"]: row for row in doc["entries"]}
    targets = {(row["part"].split("/")[0], row["zh"]) for row in rows.values()}
    if len(rows) != len(doc["entries"]) or len(rows) != len(targets):
        raise ValueError("duplicate word mission review")
    return rows, doc["scene"], doc["statement"]


def word_mission(row, lesson, pool, data, scene, statement):
    """Review is for an exact teaching part or its cumulative checkpoint.

    Only the meaning and taught Hanzi choices are shown before grading. No new
    common probes, dialogue turns or derived sentence keys are generated.
    """
    level, order = data["level"], data["lesson_order"]
    index = row["index"]
    required = mandatory_teaching_refs(lesson, level, order)
    if (set(row) - {"display"} != {"part", "source_sha", "index", "zh", "distractors"}
            or row["source_sha"] != data["source_sha"] or type(index) is not int
            or row["part"] != f"{level}/{order}" or not 1 <= len(required) <= 24):
        raise ValueError("stale word mission review")
    words = dict(probe_words(lesson, level))
    word = words.get(index)
    if not word or word["zh"] != row["zh"] or not word.get("pinyin"):
        raise ValueError("unverified word mission target")
    taught = {card["word"]["zh"] for s in lesson["sections"] for card in s["cards"]
              if card.get("type") == "active_word" and s["section_purpose"] not in TRIMMABLE_PURPOSES}
    choices = {w["zh"]: w for w in pool}
    if word["zh"] not in taught and (taught or word["zh"] not in choices):
        raise ValueError("missing required word teaching")
    choices.update({w["zh"]: w for w in words.values() if w["zh"] in taught})
    meaning = checked_locale_copy(row.get("display", word["meaning"])).model_dump()
    options = [word["zh"], *row["distractors"]]
    if (not 3 <= len(options) <= 4 or len(set(options)) != len(options)
            or not set(options) <= choices.keys()
            or any(word["zh"] in text for text in meaning.values())
            or any(_overlap(_senses(meaning[lang]), _senses(choices[z]["meaning"][lang]))
                   for lang in LOCALES for z in row["distractors"])):
        raise ValueError("ambiguous or untaught word mission choice")
    objective = f"{level}.word_{order}.v1"
    item = objective + ".mission"
    options = shuffled(options, objective)
    ref = f"active_words.{index}"
    rubric = "word_recognition_v1"
    data.update(content_version="learning_loop_words_v1", fallback_reason=None,
        available_task_ids=[item], can_do={"id": objective, "task_ids": [item],
        "statement": {lang: statement[lang].replace("{meaning}", meaning[lang]) for lang in LOCALES},
        "scene": scene, "required_teaching_refs": required, "response_mode": "recognition_choice",
        "rubric_version": rubric, "model": {"zh": word["zh"], "pinyin": word["pinyin"], **meaning}})
    return [ReceiptSnapshot.model_validate({"version": 1, "item_id": item,
        "exposure_id": "word." + content_digest(["meaning_to_word", word["zh"]]),
        "purpose": "mission", "objective_id": objective, "response_mode": "recognition_choice",
        "rubric_version": rubric, "source_sha": data["source_sha"], "source_refs": [ref],
        "language": lang, "question": {"prompt": meaning[lang], "options": options,
            "answer_index": options.index(word["zh"])},
        "presentation": {"family": "mission", "scene_label": scene[lang], "setting": "classroom",
            "partner": scene_partner(objective), "target_turn_index": 0, "turns": [
                {"source_ref": ref, "speaker": "B", "zh": word["zh"], "pinyin": word["pinyin"],
                 "translation": meaning[lang]}]}}) for lang in LOCALES]


def compile_contents(root: Path, *, seed_loader=None):
    from scripts.gen_course_v3_from_seed import load_seed_lesson, segment_zh
    from app.services.course_v3_parts import total_parts
    from scripts.i18n_canonical_grammar_catalog import audit_canonical_grammar
    audit_canonical_grammar(root)  # fresh strict P3 source/locale/mirror proof
    seed_loader = seed_loader or load_seed_lesson
    reviews, review_sha = read_reviews(root, seed_loader)
    vocabulary, label, statement = word_reviews(root)
    word_sha, _ = review_fingerprints(root, words=True)
    word_count = len(vocabulary)
    p3_sha = sha((root / P3_PATH).read_bytes())
    outputs, materials, questions, chosen = {}, {}, {}, {}
    reasons = Counter()
    replaced = Counter()
    known = {"hsk20": set(), "hsk30": set()}
    probe_parts = 0
    for level in LEVELS:
        track = "hsk30" if level.startswith("nhsk") else "hsk20"
        pool, pooled = [], set()  # earlier words of this level, for probe distractors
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
            tasks = []
            candidates = reviews.get((level, lesson.get("source_lesson")), [])
            for row, lines, source_scene in candidates:
                refs = admitted_window(lesson, lines, source_scene=source_scene)
                if refs is None:
                    data["fallback_reason"] = "no_coherent_scene"
                    continue
                required = mandatory_teaching_refs(lesson, level, order)
                if not 1 <= len(required) <= 24:
                    data["fallback_reason"] = "teaching_unavailable"
                    continue
                target = lines[row["target_turn_index"]]
                displayed_target = display_lines(row, lines)[row["target_turn_index"]]
                phrases = [target["zh"], *row.get("distractors", [])]
                if any(segment_zh(phrase, available_words) is None for phrase in phrases):
                    data["fallback_reason"] = "teaching_unavailable"
                    continue
                if row["mode"] == "tiles" and any(token not in available_words for token in row["tokens"]):
                    data["fallback_reason"] = "unsupported_task"
                    continue
                tasks = [build_task(row, lines, refs, source_sha, lang, family)
                    for lang in LOCALES for family in ("scene", "mission")]
                probes, probe_ids = build_probe_tasks(row["id"], probe_words(original, level), pool, source_sha)
                tasks += probes
                probe_parts += bool(probe_ids)
                data.update(fallback_reason=None, available_task_ids=[row["id"] + ".scene", row["id"] + ".mission"],
                    probe_task_ids=probe_ids,
                    can_do={"id": row["id"], "statement": row["statement"],
                    "scene": row["scene"], "task_ids": [row["id"] + ".mission"], "required_teaching_refs": required,
                    "response_mode": tasks[0].response_mode, "rubric_version": tasks[0].rubric_version,
                    "model": {key: displayed_target[key] for key in ("zh", "pinyin", *LOCALES)}})
                questions[(level, order)] = row["next_question"]
                chosen[(level, order)] = row["id"] + ".mission"
                break
            fingerprint = review_sha
            if data["fallback_reason"]:
                row = vocabulary.pop(f"{level}/{order}", None)
                if row is not None:
                    replaced[data["fallback_reason"]] += 1
                    tasks = word_mission(row, lesson, pool, data, label, statement)
                    fingerprint = word_sha
                else:
                    reasons[data["fallback_reason"]] += 1
            if tasks:
                for lang in LOCALES:
                    payload = {"version": 2, "source_sha": source_sha, "review_sha": fingerprint, "p3_sha": p3_sha,
                        "tasks": [task.model_dump(mode="json") for task in tasks if task.language == lang]}
                    payload["digest"] = content_digest(payload)
                    outputs[f"{level}/lesson_{order}_{lang}.json"] = payload
            materials[(level, order)] = data
            known[track].update(words)
            for _, word in probe_words(original, level):
                if word["zh"] not in pooled:
                    pooled.add(word["zh"])
                    pool.append(word)
    if vocabulary:
        raise ValueError("word review outside source gaps")
    for (level, order), data in materials.items():
        nxt = materials.get((level, order + 1))
        if nxt and (level, order+1) in chosen:
            data.update(next_question=questions[(level, order+1)], next_task_id=chosen[(level, order+1)],
                        next_source_sha=nxt["source_sha"])
        material = PartLearningLoopContent.model_validate(data)
        body = material.model_dump(mode="json")
        outputs[f"{level}/lesson_{order}_sidecar.json"] = {
            "content": body, "digest": content_digest(body),
            "review_sha": word_sha if material.content_version == "learning_loop_words_v1" else review_sha, "p3_sha": p3_sha}
    manifest = {"version": 1, "parts": len(materials), "reviewed_objectives": sum(map(len, reviews.values())),
        "available_parts": len(chosen) + word_count, "dialogue_parts": len(chosen), "word_parts": word_count,
        "word_review_sha": word_sha, "replaced_gaps": dict(sorted(replaced.items())),
        "probe_parts": probe_parts, "fallback_parts": dict(sorted(reasons.items())),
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
    try:
        result = build(REPO_ROOT, mode=args.mode)
    except (ValueError, KeyError, IndexError, TypeError):
        # Validation errors can include the private question/model as Pydantic
        # input_value. Public CI gets a content-free refusal, never that dump.
        parser.exit(1, "Learning Loop compiler refused invalid or stale material.\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
