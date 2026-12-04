"""Course v3 dars fayllaridagi `active_words` o'quvchisi.

`app/static/course_v3_data/<level>/lesson_*.json` ichida har bir dars uchun
`active_words` ro'yxati bor: xitoycha yozuv, pinyin va uch tilda ma'no.
Bu tayyor lug'at QA rejimining kirish savoli uchun manba bo'ladi — ilgari
qattiq yozilgan 3 ta so'z ishlatilardi va savollar tez takrorlanardi.

Fayllar faqat deploy bilan o'zgaradi, shuning uchun `course_v3_parts.py`
kabi bir marta o'qib keshda saqlaymiz.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.services.course_levels import content_level, legacy_content_levels


_DATA_DIR = Path("app/static/course_v3_data")
_LEVELS = legacy_content_levels() + ("nhsk1", "nhsk2", "nhsk3")

# Dialoglardagi personaj ismlari ham `active_words` ichida keladi
# (王方 "Wang Fang", 花花 "Huahua"). "Bu so'z nima degani?" degan savol
# ular uchun ma'nosiz, shuning uchun chiqarib tashlanadi.
_PROPER_POS = {"proper noun", "proper n.", "name", "place"}
# `pn.` aralash: 中国 "Xitoy" ham, 李月 "Li Yue (ism)" ham shu belgida.
# Faqat qavs ichida ism deb izohlanganlarini filtrlaymiz.
_NAME_HINT = re.compile(r"\(\s*(ism|имя|ном)|familiya|фамилия|насаб", re.IGNORECASE)

# Level normalization course registry bilan bitta manbadan olinadi.
# HSK 3.0 uchun nbeginner -> nhsk1, legacy beginner -> hsk1.

_cache: dict[str, list[dict]] | None = None
_part_words: dict[tuple[str, int], frozenset[str]] = {}


def _is_proper_name(item: dict) -> bool:
    pos = (item.get("pos") or "").strip().lower()
    if pos in _PROPER_POS:
        return True
    if pos == "pn.":
        meaning = item.get("meaning") or {}
        text = " ".join(str(meaning.get(k, "")) for k in ("uz", "ru", "tj"))
        return bool(_NAME_HINT.search(text))
    return False


def _normalize_level(level: str | None) -> str:
    normalized = content_level(level, default="hsk1")
    return normalized if normalized in _LEVELS else "hsk1"


def _load() -> dict[str, list[dict]]:
    """level -> [{"zh", "pinyin", "meaning": {"uz","ru","tj"}}]"""
    global _cache
    if _cache is not None:
        return _cache

    data: dict[str, list[dict]] = {}
    _part_words.clear()
    for level in _LEVELS:
        words: list[dict] = []
        seen: set[str] = set()
        try:
            files = sorted((_DATA_DIR / level).glob("lesson_*.json"))
        except Exception:  # noqa: BLE001 — papka yo'q bo'lsa bo'sh qoladi
            files = []
        for path in files:
            try:
                lesson = json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001 — buzuq fayl butun bazani yiqitmasin
                continue
            part_words = set()
            for item in lesson.get("active_words") or []:
                zh = (item.get("zh") or "").strip()
                pinyin = (item.get("pinyin") or "").strip()
                meaning = item.get("meaning") or {}
                if not zh or not pinyin or not isinstance(meaning, dict):
                    continue
                if not all(meaning.get(k) for k in ("uz", "ru", "tj")):
                    continue
                if _is_proper_name(item):
                    continue
                part_words.add(zh)
                if zh in seen:
                    continue
                seen.add(zh)
                words.append({"zh": zh, "pinyin": pinyin, "meaning": meaning})
            match = re.fullmatch(r"lesson_([0-9]+)", path.stem)
            if match:
                _part_words[(level, int(match[1]))] = frozenset(part_words)
        data[level] = words

    _cache = data
    return _cache


def words_for_level(level: str | None) -> list[dict]:
    """Darajaga mos so'zlar. Fayl topilmasa quyi darajaga tushadi."""
    normalized = _normalize_level(level)
    data = _load()

    words = data.get(normalized) or []
    if words:
        return words

    # Fayllar yetishmasa faqat SHU track ichidagi past darajalarni
    # sinaymiz. HSK 3.0 dan legacy HSK 2.0 lug'atiga tushib ketmasin.
    same_track = [
        item
        for item in _LEVELS
        if item.startswith("nhsk") == normalized.startswith("nhsk")
    ]
    if normalized in same_track:
        for fallback in reversed(same_track[: same_track.index(normalized)]):
            if data.get(fallback):
                return data[fallback]
    return []


def level_word_counts() -> dict[str, int]:
    """Diagnostika uchun: daraja bo'yicha so'zlar soni."""
    return {level: len(words) for level, words in _load().items()}


def word_keys_for_part(level: str, lesson_order: int) -> frozenset[str]:
    """Exact current part, without earlier-band inference or a fallback pool."""
    _load()
    return _part_words.get((level, lesson_order), frozenset())


def words_for_exact_level(level: str) -> list[dict]:
    """Evidence projections cannot relabel a fallback as the current band."""
    return _load().get(level, [])
