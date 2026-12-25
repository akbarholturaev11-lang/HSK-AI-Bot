"""Compares what speech recognition heard with what the learner had to say.

The comparison is by sound and in order: 他 for 她 is right, 卖 for 买 is a
wrong tone, 不是 for 是 is a wrong answer. It judges the transcript, not the
recording: a tone that recognition did not write down cannot be noticed here.
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

READINGS_PATH = Path(__file__).with_name("data") / "hanzi_readings.json"
TONE_MARKS = {"\u0304": 1, "\u0301": 2, "\u030c": 3, "\u0300": 4}
NEUTRAL = 5
# Written by recognition for a pause, not a part of the answer.
FILLERS = frozenset("嗯啊呃哦唉额诶噢")
# These two change their tone before another word.
SANDHI = {"一": (1, 2, 4), "不": (2, 4)}
DIGITS = "零一二三四五六七八九"
WRONG_TONE_CREDIT = 0.5
# A word is not passed when half of its syllables or more have a wrong tone.
WRONG_TONE_MAX_SCORE = 55
MAX_REPEATED_SYLLABLES = 60


class Sound(NamedTuple):
    """One syllable: its character, if there is one, and how it may be read.

    A tone of None means that the text does not say which tone it was.
    """

    char: str
    readings: frozenset  # of (syllable, tone)


@lru_cache(maxsize=1)
def _table() -> tuple[dict[str, frozenset], frozenset]:
    """Hanzi -> readings, and every syllable; see scripts/build_hanzi_readings.py."""
    readings: dict[str, set] = {}
    syllables = set()
    for reading, chars in json.loads(READINGS_PATH.read_text(encoding="utf-8")).items():
        syllable, tone = reading[:-1], int(reading[-1])
        syllables.add(syllable)
        for char in chars:
            readings.setdefault(char, set()).update((syllable, each) for each in SANDHI.get(char, (tone,)))
    return {char: frozenset(values) for char, values in readings.items()}, frozenset(syllables)


def _is_hanzi(char: str) -> bool:
    return "\u4e00" <= char <= "\u9fff"


def _cardinal(number: int, inner: bool = False) -> str:
    """58 -> 五十八, 105 -> 一百零五."""
    if number < 10:
        return DIGITS[number]
    for unit, value in (("万", 10_000), ("千", 1_000), ("百", 100), ("十", 10)):
        if number >= value:
            head, rest = divmod(number, value)
            text = ("" if value == 10 and head == 1 and not inner else _cardinal(head, True)) + unit
            if rest:
                text += ("零" if rest < value // 10 else "") + _cardinal(rest, True)
            return text
    raise ValueError(number)


def _spoken(text: str) -> list[str]:
    """Every way to say the numbers in the text: 2 is 二 or 两, 2:30 is 点半 or 点三十."""
    text = unicodedata.normalize("NFKC", str(text or ""))
    # hao3 is hǎo, not hao and a number.
    marks = {str(tone): mark for mark, tone in TONE_MARKS.items()}
    text = re.sub(r"(?<=[A-Za-züÜ])[1-5](?!\d)", lambda m: marks.get(m[0], ""), text)
    clock = re.compile(r"(?<!\d)(\d{1,2}):([0-5]\d)(?!\d)")
    spoken = []
    for half in ("半", "30"):
        timed = clock.sub(lambda m: m[1] + "点" + {"00": "", "30": half}.get(m[2], m[2]), text)
        plain = re.sub(r"\d+", lambda m: _cardinal(int(m[0])) if len(m[0]) < 9 else m[0], timed)
        pair = re.sub(r"(?<!\d)2(?!\d)", "两", timed)
        pair = re.sub(r"\d+", lambda m: _cardinal(int(m[0])) if len(m[0]) < 9 else m[0], pair)
        spoken += [plain, re.sub(r"二(?=[百千万])", "两", pair)]
        # A year or a telephone number is said digit by digit.
        spoken.append(re.sub(r"\d", lambda m: DIGITS[int(m[0])], timed))
    return list(dict.fromkeys(spoken))


def _letters(word: str) -> tuple[str, list[int | None]]:
    """The word without tone marks, and the tone written on each letter."""
    letters, tones = "", []
    for char in unicodedata.normalize("NFD", word.lower().replace("v", "ü")):
        if char in TONE_MARKS and tones:
            tones[-1] = TONE_MARKS[char]
        elif char == "\u0308" and letters:
            letters = letters[:-1] + "ü"
        elif "a" <= char <= "z":
            letters += char
            tones.append(None)
    return letters, tones


def _split_syllables(letters: str) -> list[str] | None:
    """The fewest pinyin syllables that make up the letters, or None."""
    syllables = _table()[1]
    best: list[list[str] | None] = [[]] + [None] * len(letters)
    for end in range(1, len(letters) + 1):
        for start in range(max(0, end - 6), end):
            if best[start] is not None and letters[start:end] in syllables:
                if best[end] is None or len(best[start]) + 1 < len(best[end]):
                    best[end] = [*best[start], letters[start:end]]
    return best[-1]


def _split_like(letters: str, sounds: list[Sound]) -> list[str] | None:
    """The letters divided so that every part is a reading of its character."""
    reached: dict[int, list[str]] = {0: []}  # position in the letters -> the parts before it
    for sound in sounds:
        allowed = {syllable for syllable, _ in sound.readings}
        if sound.char == "儿":
            allowed.add("r")  # 哪儿 is written nǎr
        reached = {
            start + len(syllable): [*parts, syllable]
            for start, parts in reached.items()
            for syllable in allowed if letters.startswith(syllable, start)
        }
    return reached.get(len(letters))


def _written_tones(parts: list[str], tones: list[int | None]) -> list[int | None]:
    """The tone of each part; without a mark it is neutral, unless no part has one."""
    marked = any(tones)
    result, start = [], 0
    for part in parts:
        mark = next((tone for tone in tones[start:start + len(part)] if tone), None)
        result.append(mark or (NEUTRAL if marked else None))
        start += len(part)
    return result


def _hanzi_sounds(text: str) -> list[Sound]:
    readings = _table()[0]
    return [Sound(char, readings.get(char, frozenset())) for char in text if _is_hanzi(char)]


def _target_sounds(target: str, target_pinyin: str) -> list[Sound]:
    """The lesson's own pinyin decides between the readings of a character."""
    sounds = _hanzi_sounds(_spoken(target)[0])
    letters, tones = _letters(target_pinyin)
    parts = _split_like(letters, sounds)
    if parts is None:
        return sounds
    result = []
    for sound, part, tone in zip(sounds, parts, _written_tones(parts, tones)):
        same = frozenset(reading for reading in sound.readings if reading[0] == part)
        if part == "r":
            same = frozenset({("er", None)})
        elif tone == NEUTRAL:
            same = frozenset({(part, None)})  # an unstressed syllable has no tone to judge
        elif tone and sound.char not in SANDHI and (part, tone) in same:
            same = frozenset({(part, tone)})
        result.append(Sound(sound.char, same or sound.readings))
    for index in range(len(result) - 1):
        # 你好 is said ní hǎo: a third tone rises before another one.
        rising = {(syllable, 2) for syllable, tone in result[index].readings if tone == 3}
        if rising and any(tone == 3 for _, tone in result[index + 1].readings):
            result[index] = Sound(result[index].char, result[index].readings | rising)
    return result


def _heard_sounds(text: str, target: str, sounds: list[Sound]) -> list[Sound] | None:
    """The syllables that were heard, or None if there was no Chinese in them."""
    text = "".join(char for char in text if char not in FILLERS or char in target)
    chinese = any(map(_is_hanzi, text))
    if not chinese:
        letters, tones = _letters(text)
        parts = _split_like(letters, sounds) if letters else None
        if parts is not None:
            return [Sound("", frozenset({("er" if part == "r" else part, tone)}))
                    for part, tone in zip(parts, _written_tones(parts, tones))]
    heard: list[Sound] = []
    for word in re.findall(r"[\u4e00-\u9fff]+|[^\W\d_\u4e00-\u9fff]+(?:[\u0300-\u036f]+[^\W\d_\u4e00-\u9fff]*)*", text):
        if _is_hanzi(word[0]):
            heard.extend(_hanzi_sounds(word))
            continue
        if word.lower() in target.lower():
            continue  # T恤: only the characters are compared
        letters, tones = _letters(word)
        parts = _split_syllables(letters) if letters else None
        if parts is None:
            if not chinese:
                return None
            heard.append(Sound("", frozenset()))
            continue
        heard.extend(Sound("", frozenset({(part, tone)}))
                     for part, tone in zip(parts, _written_tones(parts, tones)))
    return heard or None


def _credit(wanted: Sound, heard: Sound) -> tuple[float, int]:
    """(credit, wrong tones) of one syllable said for another."""
    if wanted.char and wanted.char == heard.char:
        return 1, 0
    credit = (0.0, 0)
    for syllable, tone in wanted.readings:
        for other, other_tone in heard.readings:
            if syllable == other:
                if tone is None or other_tone is None or tone == other_tone:
                    return 1, 0
                credit = (WRONG_TONE_CREDIT, 1)
    return credit


def _compare(wanted: list[Sound], heard: list[Sound]) -> int:
    # Saying the word several times is still the right answer.
    wanted = wanted * max(1, min(len(heard), MAX_REPEATED_SYLLABLES) // len(wanted))
    said, heard = len(heard), heard[:2 * len(wanted)]  # more than that cannot pass
    # Best credit for the first i wanted and j heard syllables, in order.
    row = [(0.0, 0)] * (len(heard) + 1)
    for want in wanted:
        previous, row = row, [(0.0, 0)]
        for index, sound in enumerate(heard):
            credit, wrong = _credit(want, sound)
            total, tones = previous[index]
            row.append(max(previous[index + 1], row[index], (total + credit, tones - wrong)))
    credit, wrong_tones = row[-1]
    score = round(100 * credit / max(len(wanted), said))
    return min(score, WRONG_TONE_MAX_SCORE) if -wrong_tones * 2 >= len(wanted) else score


def pronunciation_score(target: str, heard: str, target_pinyin: str = "") -> int | None:
    """0-100, or None when nothing Chinese was heard, which is not a mistake."""
    wanted = _target_sounds(target, target_pinyin)
    if not wanted:
        return None
    said = [sounds for text in _spoken(heard) if (sounds := _heard_sounds(text, target, wanted))]
    return max((_compare(wanted, sounds) for sounds in said), default=None)
