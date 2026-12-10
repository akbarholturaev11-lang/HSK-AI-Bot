"""Apply authored, guarded pedagogical feedback to HSK 3.0 Course V3 data.

Runtime JSON is generated from textbook seeds. Keep editorial feedback in a
separate, reproducible layer so rerunning the generator cannot erase it.

Explanations and explicitly guarded localized wording overrides are applied.
Card order, section IDs, and material_ref positions remain unchanged.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PILOT_PATH = HERE / "learning_overlays" / "nhsk1_lesson_01.json"
LANGUAGES = ("uz", "ru", "tj")


def _answer(card: dict) -> str:
    if card.get("type") == "reverse_builder":
        return str(card.get("zh") or "")
    if card.get("type") in {"sentence_builder", "word_order"}:
        return " ".join(card.get("answer_tokens") or [])
    options = card.get("options")
    index = card.get("correct_index")
    if isinstance(options, list) and type(index) is int and 0 <= index < len(options):
        value = options[index]
        return str(value.get("uz") or "") if isinstance(value, dict) else str(value)
    raise ValueError("overlay cannot establish a stable answer")


def apply_nhsk1_pilot_feedback(payload: dict, path: Path = PILOT_PATH) -> dict:
    """Return a copy with validated localized teaching edits applied.

    Strict match protects against silently attaching an old hint to a new
    exercise after generated card order changes.
    """
    if payload.get("level") != "nhsk1" or payload.get("source_lesson") != 1:
        return payload
    overlay = json.loads(path.read_text(encoding="utf-8"))
    if (
        overlay.get("schema_version") != 1
        or overlay.get("level") != "nhsk1"
        or overlay.get("source_lesson") != 1
        or overlay.get("feedback_version") != "n1_context_v1"
    ):
        raise ValueError("N1 learning overlay metadata is invalid")
    part = payload.get("part_no")
    sections = {
        s.get("section_no"): s.get("cards")
        for s in payload.get("sections", [])
        if isinstance(s, dict)
    }
    result = deepcopy(payload)
    output_sections = {
        s.get("section_no"): s.get("cards")
        for s in result.get("sections", [])
        if isinstance(s, dict)
    }
    seen: set[tuple[int, int, int]] = set()
    applied = 0
    for item in overlay.get("cards", []):
        key = (item["part_no"], item["section_no"], item["card_no"])
        if key in seen:
            raise ValueError(f"duplicate N1 feedback overlay reference: {key}")
        seen.add(key)
        if item["part_no"] != part:
            continue
        sn, cn = item["section_no"], item["card_no"]
        cards = sections.get(sn)
        if not isinstance(cards, list) or type(cn) is not int or not (1 <= cn <= len(cards)):
            raise ValueError(f"N1 feedback overlay card position changed: {key}")
        card = cards[cn - 1]
        if card.get("type") != item["type"] or _answer(card) != item["expected_answer"]:
            raise ValueError(
                f"N1 feedback overlay target changed: {key} "
                f"expected {item['type']}/{item['expected_answer']!r}; "
                f"found {card.get('type')}/{_answer(card)!r}"
            )
        translations = item.get("explanation")
        if not isinstance(translations, dict) or any(
            not isinstance(translations.get(lang), str) or not translations[lang].strip()
            for lang in LANGUAGES
        ):
            raise ValueError(f"N1 feedback overlay translation missing: {key}")
        updated = output_sections[sn][cn - 1]
        if "ru_reverse_builder" in item:
            if card["type"] != "reverse_builder":
                raise ValueError(f"N1 Russian reverse builder target changed: {key}")
            override = item["ru_reverse_builder"]
            previous = override["expected_answer_tokens"]
            answer = override["answer_tokens"]
            current = card["answer_tokens"]["ru"]
            bank = card["tokens"]["ru"]
            by_word = {token.rstrip(",.!?").casefold(): token for token in answer}
            if (len(previous) != len(answer) or len(answer) != len(by_word)
                    or {token.casefold() for token in previous} != set(by_word)
                    or current not in (previous, answer)
                    or any(bank.count(token) != 1 for token in current)):
                raise ValueError(f"N1 Russian reverse builder target changed: {key}")
            # Keep bank positions and distractors; the amended tiles carry punctuation.
            replacement = {token: by_word[token.casefold()] for token in previous} if current == previous else {}
            updated["tokens"]["ru"] = [replacement.get(token, token) for token in bank]
            updated["answer_tokens"]["ru"] = list(answer)
            updated["translation"]["ru"] = " ".join(answer)
        updated["explanation"] = dict(translations)
        updated["learning_feedback"] = overlay["feedback_version"]
        applied += 1
    if part in (1, 2, 3, 4) and not applied:
        raise ValueError(f"N1 feedback missing for pilot part {part}")
    return result


def validate_pilot_overlay(path: Path = PILOT_PATH) -> int:
    """Static checks used by CI; no runtime files are changed."""
    data = json.loads(path.read_text(encoding="utf-8"))
    cards = data["cards"]
    if not cards or len({(r["part_no"], r["section_no"], r["card_no"]) for r in cards}) != len(cards):
        raise ValueError("duplicate or empty pilot feedback entries")
    if set(r["part_no"] for r in cards) != {1, 2, 3, 4}:
        raise ValueError("pilot feedback must cover all four parts")
    if any(not isinstance(r.get("expected_answer"), str) or not r["expected_answer"] for r in cards):
        raise ValueError("pilot answer guard missing")
    return len(cards)


if __name__ == "__main__":
    print(f"Validated {validate_pilot_overlay()} N1 pedagogical feedback entries")

EXIT_CHECK_PATH = HERE / "learning_overlays" / "nhsk1_lesson_01_exit.json"


def apply_nhsk1_pilot_exit_check(payload: dict, path: Path = EXIT_CHECK_PATH) -> dict:
    """Append independent checks only AFTER the original checkpoint sections.

    This preserves every pre-existing section/card index and graded material_ref,
    and remains idempotent across repeated generator runs. Standard Course V3
    card types are deliberately used: Mini App and Android can already render
    and grade them, and the native API card count includes the new section.
    """
    if payload.get("level") != "nhsk1" or payload.get("source_lesson") != 1:
        return payload
    if payload.get("part_no") != 4:
        return payload
    if payload.get("lesson_id") != 4 or not payload.get("checkpoint"):
        raise ValueError("N1 pilot final lesson identity/checkpoint changed")

    overlay = json.loads(path.read_text(encoding="utf-8"))
    if any(overlay.get(k) != v for k, v in {
        "schema_version": 1, "level": "nhsk1", "source_lesson": 1,
        "checkpoint_lesson_id": 4, "check_version": "n1_exit_check_v1",
        "section_no": 3,
    }.items()):
        raise ValueError("N1 exit-check edition or metadata mismatch")
    checks = overlay.get("cards")
    if not isinstance(checks, list) or len(checks) != 3:
        raise ValueError("N1 exit check must contain three objectives")
    objectives = set()
    for card in checks:
        obj = card.get("learning_objective")
        if not isinstance(obj, str) or not obj or obj in objectives:
            raise ValueError("N1 exit check objectives must be unique")
        objectives.add(obj)
        if card.get("learning_check") != overlay["check_version"]:
            raise ValueError(f"N1 check version missing for {obj}")
        ex = card.get("explanation")
        if not isinstance(ex, dict) or any(
            not isinstance(ex.get(lang), str) or not ex[lang].strip()
            for lang in LANGUAGES
        ):
            raise ValueError(f"N1 exit check explanation translation missing: {obj}")

    retry_cards = overlay.get("retry_cards")
    if overlay.get("retry_section_no") != 4 or not isinstance(retry_cards, list) or len(retry_cards) != 3:
        raise ValueError("N1 retry bank requires three alternate scenarios in section 4")
    if [c.get("learning_objective") for c in retry_cards] != [c.get("learning_objective") for c in checks]:
        raise ValueError("N1 retry scenarios must match independent exit objectives by position")
    for c in retry_cards:
        if c.get("learning_retry") != overlay["check_version"] or c.get("learning_feedback") != "n1_context_v1":
            raise ValueError("N1 retry card version invalid")
        if not isinstance(c.get("explanation"), dict) or any(not c["explanation"].get(lang) for lang in LANGUAGES):
            raise ValueError("N1 retry card translations missing")

    sections = payload.get("sections")
    if not isinstance(sections, list):
        raise ValueError("N1 checkpoint sections missing")
    expected_sections = [{
        "section_no": overlay["section_no"],
        "section_title": deepcopy(overlay["section_title"]),
        "section_purpose": "learning_exit_check",
        "cards": deepcopy(checks),
    }, {
        "section_no": overlay["retry_section_no"],
        "section_title": deepcopy(overlay["retry_section_title"]),
        "section_purpose": "learning_repair_bank",
        "cards": deepcopy(retry_cards),
    }]
    if [s.get("section_no") for s in sections if isinstance(s, dict)] == [1, 2, 3, 4]:
        if sections[2:] != expected_sections:
            raise ValueError("N1 exit-check/retry sections were modified or collided")
        return payload
    # Preserve all existing material references: append two sections, never
    # insert or reorder the first 12 cards in sections 1 and 2.
    if [s.get("section_no") for s in sections if isinstance(s, dict)] != [1, 2]:
        raise ValueError("N1 base checkpoint section order changed")
    result = deepcopy(payload)
    result["sections"].extend(expected_sections)
    return result
