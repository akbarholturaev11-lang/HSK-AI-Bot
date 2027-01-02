"""What a series is made of, and what a part needs before a learner may see it.

One file per series in ``app/course_content/stories``. The owner gives a film;
``scripts/story_part.py`` finds its parts, cuts them, hears the lines, adds what
the dictionary knows, checks the part and names its media; the agent that runs it
writes the translations, ready questions and the check. A published file is
complete, so the feed asks no dictionary and no AI for anything.
"""
from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, Field

from app.services.course_v3_vocab import words_for_level
from app.services.course_v3_word_index import level_number, word_position

ROOT = Path(__file__).resolve().parents[1] / "course_content" / "stories"
SOUNDS = Path(__file__).resolve().parents[2] / "offline_audio" / "words"
LANGUAGES = ("uz", "ru", "tj")
LEVELS = ("hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3")
BESIDE = {"hsk1": "hsk2", "nhsk1": "nhsk2", "hsk4": "hsk3"}  # also gets the series of this level (the owner, 2026-12-27)
PARTS = 60
SAME_SCENES = 0.8  # a part whose lines were heard to this share in an older edition of the film is known already
SECONDS = (10, 100)  # usually 60-90 (the owner, 2026-12-27)
WIDTH, HEIGHTS = 720, (404, 608)  # from 16:9 to almost square, so the text always has its half of a phone
LINES = range(2, 41)
WHOLE_SECONDS, WHOLE_LINES = 180, 80  # the most of a clip that is a whole story by itself and is not divided (the owner, 2027-01-02)
READY_QUESTIONS = range(1, 4)
CHECK_WORDS = range(3, 6)
OPTIONS = 3
PUNCTUATION = re.compile(r"[，。！？、：；…“”《》·—]+")
NO_MEDIA = "media: no video, light copy or poster"
_READING = Lock()  # a request right after a start waits for the reading that has begun, it does not begin its own
MEDIA_NAME = re.compile(r"[a-z0-9-]+/\d+-[0-9a-f]{12}\.(mp4|webp)")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(_Model):
    """Empty for the owner's own film. A maker and a licence that must be named are shown to the learner."""

    url: str = ""
    owner: str = ""
    license: str = ""  # «CC BY 4.0»


class Text(_Model):
    """One sentence in the three languages; a gap is reported by ``problems``."""

    uz: str = ""
    ru: str = ""
    tj: str = ""

    def gaps(self) -> list[str]:
        return [lang for lang in LANGUAGES if not getattr(self, lang).strip()]


class Ready(_Model):
    q: Text
    a: Text


class Line(_Model):
    at: float = Field(ge=0)
    to: float = Field(ge=0)
    zh: str
    words: list[str]
    tr: Text
    ask: list[Ready] = []


class Example(Text):
    zh: str
    p: str


class Word(_Model):
    g: Text  # a short meaning, under the word and in the check
    p: str = ""
    m: Text = Text()  # the dictionary's meaning
    rows: list[str] = []  # the dictionary words of a word that has no row of its own
    ex: Example | None = None


class CharPart(Text):
    c: str
    p: str = ""


class Char(_Model):
    parts: list[CharPart] = []
    hint: Text


class Part(_Model):
    n: int = Field(ge=1, le=PARTS)
    hidden: bool = False
    lines: list[Line]
    words: dict[str, Word]
    chars: dict[str, Char] = {}
    check: list[str]  # the first word is asked; the others are the wrong answers
    end: Text = Text()  # the question that makes the next part wanted; the last part needs none
    seconds: float = 0
    height: int = HEIGHTS[1]  # of the picture, which is always 720 wide
    video: str = ""
    light: str = ""  # the same video for a slow connection
    flow: str = ""  # both once more in small pieces: a web page plays them from the first one
    flow_light: str = ""
    poster: str = ""


class Series(_Model):
    id: str = Field(pattern=r"^[a-z0-9-]{3,32}$")
    levels: list[str] = Field(min_length=1, max_length=2)  # one level, in one course or in both
    zh: str
    title: Text
    source: Source = Source()
    hidden: bool = False
    replaced_by: str = ""  # the whole film under another name: nobody gets this shorter copy, its records stay
    keep: bool = False  # stays in the feed however few people like it (`story_interest.taken_out`)
    parts: list[Part]

    @property
    def shown(self) -> list[Part]:
        return [] if self.hidden else [part for part in self.parts if not part.hidden]


def rows(part: Part, word: str) -> list[str]:
    """The dictionary words behind a word of the part: itself, unless it names others."""
    return part.words[word].rows or [word]


@lru_cache(maxsize=1)
def dictionary() -> dict[str, dict]:
    """Every word of both courses: hanzi -> pinyin and three meanings."""
    found: dict[str, dict] = {}
    for level in LEVELS:
        for row in words_for_level(level):
            found.setdefault(row["zh"], row)
    return found


def has_sound(word: str) -> bool:
    return (SOUNDS / ("_".join(str(ord(char)) for char in word) + ".mp3")).is_file()


def fits(series: Series, level: str) -> bool:
    """Whether a learner of this level gets the series: it is of the level, or of the one beside it."""
    return level in series.levels or BESIDE.get(level) in series.levels


def is_new(word: str, level: str) -> bool:
    """Whether the course teaches the word only above this level."""
    place = word_position(word, level)
    return place is None or place[0] > level_number(level)


def new_share(part: Part, level: str) -> float:
    """How much of the part's words the course has not taught by the end of this level."""
    return sum(any(is_new(one, level) for one in rows(part, word)) for word in part.words) / max(1, len(part.words))


def most(series: Series) -> tuple[int, int]:
    """How many seconds and lines a part may have. A clip of one part is its whole story, so it may be longer."""
    return (WHOLE_SECONDS, WHOLE_LINES) if len(series.parts) == 1 else (SECONDS[1], LINES.stop - 1)


def problems(series: Series, part: Part) -> list[str]:
    """Why this part may not be published; each reason names its place."""
    found: list[str] = []

    def translated(place: str, text: Text):
        if text.gaps():
            found.append(f"{place}: no {', '.join(text.gaps())} translation")

    translated("title", series.title)
    if set(series.levels) - set(LEVELS) or len({level.startswith("n") for level in series.levels}) < len(series.levels):
        return [*found, f"levels: {series.levels} is not one level of a course, or the same level of both"]
    seconds, lines = most(series)
    if not LINES.start <= len(part.lines) <= lines:
        found.append(f"lines: {len(part.lines)}, a part has {LINES.start}-{lines}")

    before, used = 0.0, {}
    for number, line in enumerate(part.lines, 1):
        place = f"line {number}"
        if "".join(line.words) != line.zh:
            found.append(f"{place}: its words do not make «{line.zh}»")
        used.update(dict.fromkeys(word for word in line.words if not PUNCTUATION.fullmatch(word)))
        if not before <= line.at < line.to:
            found.append(f"{place}: wrong times {line.at}-{line.to}")
        before = line.to
        translated(place, line.tr)
        if len(line.ask) not in READY_QUESTIONS:
            found.append(f"{place}: {len(line.ask)} ready questions, a line has 1-3")
        for index, ready in enumerate(line.ask, 1):
            translated(f"{place}, question {index}", ready.q)
            translated(f"{place}, answer {index}", ready.a)
    if part.seconds and before > part.seconds:
        found.append(f"line {len(part.lines)}: ends at {before}, the video at {part.seconds}")

    for word in used:
        if word not in part.words:
            found.append(f"word {word}: not described")
    for word, row in part.words.items():
        place = f"word {word}"
        if word not in used:
            found.append(f"{place}: in no line")
        if len(word) > 16:
            found.append(f"{place}: too long")
        if any(one not in dictionary() for one in row.rows):
            found.append(f"{place}: rows that the dictionary does not have")
        if not row.p:
            found.append(f"{place}: no pinyin")
        translated(f"{place}, short meaning", row.g)
        translated(f"{place}, meaning", row.m)
    if len(part.check) not in CHECK_WORDS or len(set(part.check)) != len(part.check):
        found.append(f"check: {CHECK_WORDS.start}-{CHECK_WORDS.stop - 1} different words")
    for word in part.check:
        if word not in part.words:
            found.append(f"check: {word} is not a word of the part")
        elif any(word_position(word, level) is None for level in series.levels):
            found.append(f"check: the course does not teach {word}")
    for lang in LANGUAGES:
        meanings = [getattr(part.words[word].g, lang).strip().casefold() for word in part.check if word in part.words]
        if len(set(meanings)) != len(meanings):
            found.append(f"check: two answers are the same in {lang}")
    if part.n != series.parts[-1].n:
        translated("end", part.end)
    if part.seconds and not SECONDS[0] <= part.seconds <= seconds:
        found.append(f"video: {part.seconds} seconds, a part has {SECONDS[0]}-{seconds}")
    if part.height not in range(HEIGHTS[0], HEIGHTS[1] + 1, 2):
        found.append(f"video: {part.height} high, needs an even {HEIGHTS[0]}-{HEIGHTS[1]}")
    for name in (part.video, part.light, part.flow, part.flow_light, part.poster):
        if name and not MEDIA_NAME.fullmatch(name):
            found.append(f"media: wrong name {name}")
    if not (part.video and part.light and part.poster and part.seconds):
        found.append(NO_MEDIA)
    return found


def load(path: Path) -> Series:
    return Series.model_validate_json(path.read_text(encoding="utf-8"))


def everything() -> list[Series]:
    return [load(path) for path in sorted(ROOT.glob("*.json"))]


class _OldLine(BaseModel):
    zh: str


class _OldPart(BaseModel):
    n: int
    lines: list[_OldLine]


class _Name(BaseModel):
    """The few fields that stay known of a file nobody gets any more. The rest of it is never built."""

    id: str
    zh: str
    replaced_by: str = ""
    parts: list[_OldPart] = []


# The parts of a series -> the parts of its older editions with the same scenes, and the share of its lines each has.
Editions = dict[int, dict[tuple[str, int], float]]


class _Library(NamedTuple):
    names: dict[str, str]
    learners: tuple[Series, ...]
    testers: tuple[Series, ...]
    editions: dict[str, Editions]


def _same_scenes(series: Series, copies: list[_Name]) -> Editions:
    """Found by the lines themselves, because an older edition can be cut in other places or hold only some scenes."""
    found: Editions = {}
    for part in series.parts:
        said = Counter(line.zh for line in part.lines)
        shares = {(copy.id, old.n): (said & Counter(line.zh for line in old.lines)).total() / said.total()
                  for copy in copies for old in copy.parts}
        found[part.n] = {key: share for key, share in shares.items() if share}
    return found


@lru_cache(maxsize=1)
def _library(folder: Path) -> _Library:
    """All files, read once for everybody who asks: this is the only copy in memory, and the only cache of it."""
    names, series, copies = {}, [], {}
    for path in sorted(folder.glob("*.json")):
        name = _Name.model_validate_json(path.read_text(encoding="utf-8"))
        names[name.id] = name.zh
        if name.replaced_by:
            copies.setdefault(name.replaced_by, []).append(name)
        else:
            series.append(load(path))
    checked = [one.model_copy(update={"hidden": False, "parts": [
        part.model_copy(update={"hidden": not part.video}) for part in one.parts]}) for one in series]
    return _Library(names, tuple(one for one in series if one.shown), tuple(one for one in checked if one.shown),
                    {one.id: _same_scenes(one, copies[one.id]) for one in series if one.id in copies})


def _read() -> _Library:
    with _READING:
        return _library(ROOT)


def names() -> dict[str, str]:
    """The Chinese name of every series, also of those that nobody gets any more."""
    return _read().names


def published(preview: bool = False) -> tuple[Series, ...]:
    """Every series a learner may see. A file changes only with a release of the server.

    ``preview``: also the hidden parts that have their media, for the accounts that check them on a real phone.
    Both lists hold the same lines and words, which take megabytes: read them, never change them in place.
    """
    return _read().testers if preview else _read().learners


def editions(series_id: str) -> Editions:
    """Which watched parts of an older edition make a part of this series known; empty for a film with one edition."""
    return _read().editions.get(series_id, {})


def spoken(part: Part, word: str) -> list[str]:
    """What to play for a word without a recording of its own: its dictionary words, one after another.

    With neither, the client asks the app's voice, which says a text once and keeps it (`/api/v3/tts`)."""
    found = [] if has_sound(word) else part.words[word].rows
    return found if all(map(has_sound, found)) else []


def ratio(part: Part) -> float:
    return round(WIDTH / part.height, 3)


def credit(series: Series) -> str:
    """The maker and the licence, when they have to be named."""
    return " · ".join(filter(None, (series.source.owner.strip(), series.source.license.strip())))


def films(part: Part, media: str) -> dict:
    """The video and its copy for a slow connection. The client chooses."""
    return {name: f"{media}/{file}" for name in ("video", "light", "flow", "flow_light") if (file := getattr(part, name))}


def layer(series: Series, part: Part, lang: str, media: str, *, closed: bool = False) -> dict:
    """What a client needs to show the part, in one language. No answer of the check is in it.

    ``media`` is the address of the media host. A part that is ``closed`` to this learner has no video.
    """
    def say(text: Text) -> str:
        return getattr(text, lang)

    return {
        "series": series.id, "part": part.n, "seconds": part.seconds, "end": say(part.end),
        "ratio": ratio(part),
        **({"video": None, "light": None} if closed else films(part, media)), "poster": f"{media}/{part.poster}",
        "lines": [{"at": line.at, "to": line.to, "zh": line.zh, "words": line.words, "tr": say(line.tr),
                   "ask": [[say(ready.q), say(ready.a)] for ready in line.ask]} for line in part.lines],
        "words": {word: {"p": row.p, "m": say(row.m), "g": say(row.g),
                         **({"say": spoken(part, word)} if spoken(part, word) else {}),
                         **({"ex": [row.ex.zh, row.ex.p, say(row.ex)]} if row.ex else {})}
                  for word, row in part.words.items()},
        "chars": {char: {"parts": [[one.c, one.p, say(one)] for one in note.parts], "hint": say(note.hint)}
                  for char, note in part.chars.items()},
    }
