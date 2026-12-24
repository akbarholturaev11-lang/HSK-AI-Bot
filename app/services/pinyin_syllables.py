"""One pinyin syllable for every character, taken from the lesson's own pinyin.

The course writes pinyin the standard way, joined by words ("duìbuqǐ", "Méi
guānxi!"). A block with one character needs its own syllable. Nothing is looked
up and nothing is guessed: when the text does not split into exactly one
syllable per character in exactly one way, the answer is None.
"""

from __future__ import annotations

import re
import unicodedata

HANZI = re.compile(r"[\u4e00-\u9fff]")
# What may stand between the characters of a phrase; a digit or a Latin letter
# is read aloud too, so a phrase with one has no block for it.
_SILENT = re.compile(r"[\s，。！？、；：,.?!;:“”\"‘’'（）()《》…—·\-]")
_BREAK = re.compile(r"[^a-zü\u0300-\u036f]+")
_TONES = "\u0300\u0301\u0304\u030c"
_INITIAL = r"(?:zh|ch|sh|[bpmfdtnlgkhjqxrzcsyw])"
_FINAL = (
    r"(?:iang|iong|uang|ueng|ang|eng|ing|ong|ian|iao|uai|uan|üan|ai|ei|ao|ou|an|en|in|un|ün|"
    r"ia|ie|iu|ua|ui|uo|üe|ue|a|o|e|i|u|ü)"
)
# Without an initial only a, o and e may begin a syllable (yi, wu, yu are spelled out).
_SYLLABLE = re.compile(f"{_INITIAL}{_FINAL}|ang|eng|ai|ei|ao|ou|an|en|er|a|o|e|r")


def toneless(syllable: str) -> str:
    """The syllable without its tone: "hǎo" → "hao"."""
    return _plain(unicodedata.normalize("NFD", str(syllable or "").lower()))[0]


def _plain(text: str) -> tuple[str, list[bool]]:
    """Letters without tone marks, and which of them carry one."""
    letters: list[str] = []
    marked: list[bool] = []
    for char in text:
        if char in _TONES:
            if marked:
                marked[-1] = True
        elif char == "\u0308" and letters and letters[-1] == "u":
            letters[-1] = "ü"
        else:
            letters.append(char)
            marked.append(False)
    return "".join(letters), marked


def _splits(word: str, chars: str) -> list[list[str]]:
    """Every way to read `word` as one syllable per character of `chars`."""
    letters, marked = _plain(unicodedata.normalize("NFD", word))
    if len(letters) != len(marked):
        return []
    found: list[list[str]] = []

    def walk(at: int, index: int, parts: list[tuple[int, int]]) -> None:
        if index == len(chars):
            if at == len(letters):
                found.append([_cut(word, start, end) for start, end in parts])
            return
        for end in range(at + 1, min(at + 6, len(letters)) + 1):
            piece = letters[at:end]
            if not _SYLLABLE.fullmatch(piece) or sum(marked[at:end]) > 1:
                continue
            # "r" alone is only ever the ending 儿 of a word.
            if (piece == "r" and (at == 0 or chars[index] != "儿")) or (chars[index] == "儿" and piece not in ("r", "er")):
                continue
            # Inside a word a syllable that begins with a vowel is written with
            # an apostrophe, and that has already split it.
            if at > 0 and piece[0] in "aoe":
                continue
            walk(end, index + 1, [*parts, (at, end)])

    walk(0, 0, [])
    return found


def _cut(word: str, start: int, end: int) -> str:
    """`word[start:end]` counted in letters, with their marks, composed again."""
    out, at = [], -1
    for char in unicodedata.normalize("NFD", word):
        if not unicodedata.combining(char):
            at += 1
        if start <= at < end:
            out.append(char)
    return unicodedata.normalize("NFC", "".join(out))


def characters(zh: str) -> str:
    """The characters of a phrase without its marks; blank when it holds anything else."""
    chars = _SILENT.sub("", str(zh or ""))
    return chars if all(map(HANZI.fullmatch, chars)) else ""


def syllables(zh: str, pinyin: str) -> list[tuple[str, str]] | None:
    """[(character, syllable)] of a phrase, or None when it is not certain."""
    chars = characters(zh)
    if not chars:
        return None
    text = unicodedata.normalize("NFD", str(pinyin or "").lower().replace("ɡ", "g").replace("ɑ", "a"))
    words = [unicodedata.normalize("NFC", part) for part in _BREAK.split(text) if part]
    ways: list[list[str]] = [[]]
    for word in words:
        longer = []
        for done in ways:
            for size in range(1, len(chars) - len(done) + 1):
                longer += [done + parts for parts in _splits(word, chars[len(done):len(done) + size])]
        # A word reads in the same few ways whatever comes before it.
        ways = [list(way) for way in dict.fromkeys(map(tuple, longer))]
        if not ways or len(ways) > 64:
            return None
    ways = [way for way in ways if len(way) == len(chars)]
    return list(zip(chars, ways[0])) if len(ways) == 1 else None
