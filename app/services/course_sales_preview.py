"""Shared fixed, public-safe course sample; no account or database dependencies."""
from __future__ import annotations

import json
from pathlib import Path

COURSE_DATA_ROOT = Path(__file__).resolve().parents[1] / "static" / "course_v3_data"


def read_course_lesson(root: Path, level: str, lesson_order: int) -> dict | None:
    path = root / level / f"lesson_{lesson_order:02d}.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if (
        not isinstance(value, dict)
        or str(value.get("level") or "").strip().lower() != level
        or value.get("lesson_id") != lesson_order
    ):
        return None
    return value


def sales_value_projection(lesson: dict) -> dict | None:
    """Expose only the fixed, authored marketing examples from HSK1 lesson 3."""
    def example(value):
        if not isinstance(value, dict):
            return None
        projected = {key: value[key] for key in ("zh", "pinyin", "translation") if key in value}
        translation = projected.get("translation")
        if (
            not projected.get("zh")
            or not projected.get("pinyin")
            or not all(
                isinstance(translation, dict)
                and isinstance(translation.get(lang), str)
                and translation.get(lang)
                for lang in ("uz", "ru", "tj")
            )
        ):
            return None
        projected["translation"] = {lang: translation[lang] for lang in ("uz", "ru", "tj")}
        return projected

    outcome = lesson.get("outcome")
    next_outcome = lesson.get("next_outcome_preview")
    if not isinstance(outcome, dict) or not isinstance(next_outcome, dict):
        return None
    can_do = outcome.get("can_do")
    if not isinstance(can_do, list) or len(can_do) != 3:
        return None
    examples = [example(item) for item in can_do]
    next_example = example(next_outcome.get("example"))
    title = outcome.get("title")
    next_title = next_outcome.get("title")
    if (not all(examples) or not next_example
            or not all(isinstance(title, dict) and title.get(lang) for lang in ("uz", "ru", "tj"))
            or not all(isinstance(next_title, dict) and next_title.get(lang) for lang in ("uz", "ru", "tj"))):
        return None
    return {
        "outcome": {
            **({"id": outcome["id"]} if isinstance(outcome.get("id"), str) else {}),
            "title": {lang: title[lang] for lang in ("uz", "ru", "tj")},
            "can_do": examples,
        },
        "next_outcome_preview": {
            **({"id": next_outcome["id"]} if isinstance(next_outcome.get("id"), str) else {}),
            "title": {lang: next_title[lang] for lang in ("uz", "ru", "tj")},
            "example": next_example,
        },
    }


def public_sales_preview() -> dict | None:
    """Read only the same HSK1 lesson 3 marketing projection as sales-preview."""
    lesson = read_course_lesson(COURSE_DATA_ROOT, "hsk1", 3)
    return sales_value_projection(lesson) if lesson else None
