#!/usr/bin/env python3
"""Makes the parts of Lenta from a film the owner gives (`.agents/skills/hsk-ai-lenta-clip/SKILL.md`).

    python3 scripts/story_part.py split   my-series film.mp4
    python3 scripts/story_part.py make    my-series film.mp4 --level hsk2 --level nhsk2 [--crop W:H:X:Y | --whole]
    python3 scripts/story_part.py check   my-series all
    python3 scripts/story_part.py publish my-series all
    python3 scripts/story_part.py show    my-series all

``split`` hears the whole film, finds where the picture changes, and writes a plan: the parts with the most talk,
feeling and movement, each cut between two sentences. The agent reads it and may move a time or take a part out.
``make`` cuts every part of the plan and writes its lines, words and pinyin into
``app/course_content/stories/my-series.json``, hidden. The agent then writes the translations, ready questions and
the check. ``check`` names what is missing. ``publish`` gives the media names with their content hash, uploads them,
reads them back from the public address and saves the file; ``--local`` keeps them in ``output/story-media`` instead.
``show`` opens the parts to learners; until then only the accounts of COURSE_STORIES_ALLOWLIST have them.

One part by hand, with its number in place of ``all``:

    python3 scripts/story_part.py look    film.mp4
    python3 scripts/story_part.py cut     my-series 1 film.mp4 --from 0:12.4 --to 0:48.9 [--crop W:H:X:Y | --whole]
    python3 scripts/story_part.py draft   my-series 1 --level hsk2 --level nhsk2

Hearing needs `pip install sherpa-onnx==2.0.4 numpy pillow` and downloads a free model once; no key, nothing is
sent anywhere. The upload key is a network secret of the environment for api.cloudflare.com: the proxy adds it, so
neither the tool nor the agent sees it. Outside such an environment it is read from STORY_MEDIA_TOKEN.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from app.services import story_content as content  # noqa: E402

NOTES = REPO / "android/app/src/main/assets"
OUT = REPO / "output/story-media"
FPS = 30
MAX_BYTES_A_SECOND, MAX_POSTER_BYTES = 95_000, 40_000
LIGHT_WIDTH, MAX_LIGHT_BYTES_A_SECOND = 480, 24_000  # plays without a stop at 200 kbit/s
LOUDNESS = (-24.0, -12.0)  # LUFS; the word sounds of the app are about -18
CACHE = "public, max-age=31536000, immutable"
API, BUCKET, HOST = "https://api.cloudflare.com/client/v4", "hsk-ai-lenta-media", "https://media.hskai.app"
AGENT = {"User-Agent": "hsk-story-part/1"}  # Cloudflare turns the name of Python's own client away

# SenseVoice (FunASR model licence) and Silero VAD, packed for sherpa-onnx.
MODELS = Path.home() / ".cache/hsk-story"
RELEASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
SPEECH = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
SUMS = {"model.int8.onnx": "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51",
        "tokens.txt": "f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc",
        "silero_vad.onnx": "9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6"}


def _apostrophes(text: str) -> str:
    """The app writes o‘, g‘ and ’ in Uzbek; the older sources write a plain '."""
    return re.sub(r"([oOgG])'", r"\1‘", text).replace("'", "’")


def _say(uz: str, ru: str, tj: str) -> dict:
    return {"uz": _apostrophes(uz), "ru": ru, "tj": tj}


def fill(part: content.Part) -> None:
    """Adds what the app already knows about the words; what the author wrote stays."""
    chars = json.loads((NOTES / "hanzi-parts.json").read_text(encoding="utf-8"))["chars"]
    examples = json.loads((NOTES / "hsk-examples.json").read_text(encoding="utf-8"))
    film = {line.zh for line in part.lines}
    for word, row in part.words.items():
        known = content.dictionary().get(word)
        if known:
            row.p = row.p or known["pinyin"]
            if row.m.gaps():
                row.m = content.Text(**_say(*(known["meaning"][lang] for lang in content.LANGUAGES)))
        if row.ex is None:
            fitting = sorted((examples["sentences"][index] for index in examples["words"].get(word, ())
                              if examples["sentences"][index][0] not in film), key=lambda one: len(one[0]))
            if fitting and len(fitting[0][0]) <= 14:
                zh, pinyin, *said = fitting[0]
                row.ex = content.Example(zh=zh, p=pinyin, **_say(*said))
        for char in word:
            note = chars.get(char)
            if note and char not in part.chars:
                part.chars[char] = content.Char(
                    parts=[content.CharPart(c=one[0], p=one[1], **_say(*one[2:])) for one in note["parts"]],
                    hint=content.Text(**_say(*note["hint"])))


def _run(*command: str) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, check=True)


# ---------- the clip ----------

def _seconds(text: str) -> float:
    """12.4, 1:12.4 or 0:01:12.4"""
    total = 0.0
    for piece in text.split(":"):
        total = total * 60 + float(piece)
    return total


def _facts(video: Path) -> tuple[int, int, float]:
    probe = json.loads(_run("ffprobe", "-v", "error", "-of", "json", "-show_streams", "-show_format", str(video)).stdout)
    picture = next(stream for stream in probe["streams"] if stream["codec_type"] == "video")
    turned = any(abs(int(one.get("rotation", 0))) in (90, 270) for one in picture.get("side_data_list", []))
    size = (picture["width"], picture["height"])
    return (*(size[::-1] if turned else size), float(probe["format"]["duration"]))


def sheet(video: Path, folder: Path) -> list[Path]:
    """Frames of the clip with their times, 48 on a picture."""
    from PIL import Image, ImageDraw

    width, height, seconds = _facts(video)
    step, box = max(1.0, seconds / 96), (240, round(240 * height / width))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps=1/{step},scale={box[0]}:{box[1]}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    size, made = box[0] * box[1] * 3, []
    frames = [raw[at:at + size] for at in range(0, len(raw) - size + 1, size)]
    folder.mkdir(parents=True, exist_ok=True)
    for page in range(0, len(frames), 48):
        some = frames[page:page + 48]
        image = Image.new("RGB", (box[0] * 6, (box[1] + 14) * -(-len(some) // 6)))
        for n, frame in enumerate(some):
            at = (n % 6 * box[0], n // 6 * (box[1] + 14))
            image.paste(Image.frombytes("RGB", box, frame), (at[0], at[1] + 14))
            ImageDraw.Draw(image).text((at[0] + 4, at[1] + 1), f"{int((page + n) * step) // 60}:{(page + n) * step % 60:04.1f}")
        made.append(folder / f"{video.stem}-look-{page // 48 + 1}.png")
        image.save(made[-1])
    return made


def picture(width: int, height: int, crop: str | None = None, whole: bool = False) -> tuple[str, int]:
    """The filter that makes any picture 720 wide and 404-608 high, and its height.

    Too wide or too high, it loses its edges; `whole` keeps all of it, on a blurred copy of itself.
    """
    w, h, x, y = map(int, crop.split(":")) if crop else (width, height, 0, 0)
    if min(w, h) < 2 or x < 0 or y < 0 or x + w > width or y + h > height:
        raise SystemExit(f"--crop {crop}: outside of {width}x{height}")
    low, high = content.HEIGHTS
    fits = low <= content.WIDTH * h / w <= high
    if whole and not fits:
        tall = high if h > w else low
        return (f"crop={w}:{h}:{x}:{y},split[a][b];"
                f"[a]scale={content.WIDTH}:{tall}:force_original_aspect_ratio=increase,crop={content.WIDTH}:{tall},gblur=30[c];"
                f"[b]scale={content.WIDTH}:{tall}:force_original_aspect_ratio=decrease:force_divisible_by=2[d];"
                "[c][d]overlay=(W-w)/2:(H-h)/2"), tall
    if content.WIDTH * h / w > high:
        kept = round(w * high / content.WIDTH)
        y, h = y + (h - kept) // 2, kept
    elif not fits:
        kept = round(h * content.WIDTH / low)
        x, w = x + (w - kept) // 2, kept
    tall = min(high, max(low, round(content.WIDTH * h / w / 2) * 2))
    return f"crop={w}:{h}:{x}:{y},scale={content.WIDTH}:{tall}:flags=lanczos", tall


def cut(raw: Path, video: Path, poster: Path, start: float, end: float, *, crop=None, whole=False, poster_at=None) -> None:
    from PIL import Image

    width, height, _ = _facts(raw)
    look, _ = picture(width, height, crop, whole)
    video.parent.mkdir(parents=True, exist_ok=True)
    _run("ffmpeg", "-v", "error", "-y", "-ss", str(start), "-t", str(round(end - start, 3)), "-i", str(raw),
         "-filter_complex", f"[0:v:0]{look},fps={FPS},setsar=1,format=yuv420p[v];"
         "[0:a:0]loudnorm=I=-17:TP=-1.5:LRA=11,aresample=44100[a]", "-map", "[v]", "-map", "[a]", "-map_metadata", "-1",
         "-c:v", "libx264", "-preset", "slow", "-profile:v", "main", "-crf", "26", "-maxrate", "620k", "-bufsize", "1240k",
         "-g", str(FPS * 2), "-c:a", "aac", "-ac", "1", "-b:a", "64k", "-movflags", "+faststart", str(video))
    still = poster.with_suffix(".png")
    _run("ffmpeg", "-v", "error", "-y", "-ss", str((end - start) / 3 if poster_at is None else poster_at), "-i", str(video),
         "-frames:v", "1", str(still))
    with Image.open(still) as image:
        for quality in range(82, 20, -6):
            image.save(poster, "WEBP", quality=quality, method=6)
            if poster.stat().st_size <= MAX_POSTER_BYTES:
                break
    still.unlink()
    lighten(video)


def light_of(video: Path) -> Path:
    return video.with_name(f"{video.stem}-light.mp4")


def lighten(video: Path) -> Path:
    """The same part for a slow connection, about 150 kbit/s."""
    light = light_of(video)
    _run("ffmpeg", "-v", "error", "-y", "-i", str(video), "-map_metadata", "-1",
         "-vf", f"scale={LIGHT_WIDTH}:-2:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-profile:v", "main",
         "-pix_fmt", "yuv420p", "-crf", "32", "-maxrate", "120k", "-bufsize", "240k", "-g", str(FPS * 2),
         "-c:a", "aac", "-ac", "1", "-b:a", "32k", "-movflags", "+faststart", str(light))
    return light


# ---------- what is said ----------

def _model(name: str) -> str:
    """A model file, downloaded once and accepted only with the known sum."""
    target = MODELS / name
    if not target.is_file():
        MODELS.mkdir(parents=True, exist_ok=True)
        single = name == "silero_vad.onnx"
        packed = MODELS / ("vad.part" if single else "speech.part")
        with urllib.request.urlopen(RELEASE + (name if single else SPEECH + ".tar.bz2"), timeout=60) as answer, packed.open("wb") as file:
            shutil.copyfileobj(answer, file)
        if single:
            packed.rename(target)
        else:
            with tarfile.open(packed) as box:
                for one in ("model.int8.onnx", "tokens.txt"):
                    with box.extractfile(f"{SPEECH}/{one}") as source, (MODELS / one).open("wb") as file:
                        shutil.copyfileobj(source, file)
            packed.unlink()
    if hashlib.sha256(target.read_bytes()).hexdigest() != SUMS[name]:
        target.unlink()
        raise SystemExit(f"{name}: not the known model, removed")
    return str(target)


class Heard(NamedTuple):
    at: float
    to: float
    text: str
    mood: str = "neutral"  # happy, sad, angry, surprised, fearful, disgusted
    sound: str = "speech"  # bgm, laughter, applause, cry


def hear(video: Path) -> list[Heard]:
    """The lines with their times: first where somebody speaks, then what is said there and how."""
    try:
        import numpy
        import sherpa_onnx
    except ImportError:
        raise SystemExit("needs: pip install sherpa-onnx==2.0.4 numpy") from None
    rate, pad = 16000, 4000
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-ar", str(rate), "-ac", "1", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    sound = numpy.frombuffer(raw, dtype=numpy.float32)
    config = sherpa_onnx.VadModelConfig()
    config.silero_vad.model, config.sample_rate = _model("silero_vad.onnx"), rate
    config.silero_vad.min_silence_duration, config.silero_vad.min_speech_duration = 0.35, 0.2
    config.silero_vad.max_speech_duration = 10
    pieces = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=len(sound) // rate + 60)
    for at in range(0, len(sound), 512):
        pieces.accept_waveform(sound[at:at + 512])
    pieces.flush()
    ear = sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=_model("model.int8.onnx"), tokens=_model("tokens.txt"), language="zh", use_itn=True, num_threads=4)
    lines = []
    while not pieces.empty():
        piece, first = pieces.front, max(0, pieces.front.start - pad)
        stream = ear.create_stream()
        stream.accept_waveform(rate, sound[first:piece.start + len(piece.samples) + pad])
        ear.decode_stream(stream)
        text = stream.result.text.strip()
        if re.search(r"[\u4e00-\u9fff]", text):
            heard = first / rate + stream.result.timestamps[0]  # a soft first sound is easily missed
            lines.append(Heard(round(min(heard, piece.start / rate), 2), round((piece.start + len(piece.samples)) / rate, 2), text,
                               *(mark.strip("<|>").lower() for mark in (stream.result.emotion, stream.result.event))))
        pieces.pop()
    return lines


def words(line: str) -> list[str]:
    """The longest words the dictionary knows; what it does not know stays together. The agent corrects this."""
    found, at, strange = [], 0, False
    while at < len(line):
        mark = content.PUNCTUATION.match(line, at)
        size = len(mark[0]) if mark else next((n for n in range(min(8, len(line) - at), 0, -1)
                                               if line[at:at + n] in content.dictionary()), 0)
        if size:
            found.append(line[at:at + size])
        elif strange:
            found[-1] += line[at]
        else:
            found.append(line[at])
        strange, at = not size, at + (size or 1)
    return found


# ---------- the parts of a long film ----------

BEST = (25.0, 45.0)     # seconds of a part
ALLOWED = (18.0, 52.0)
DULL = 0.3              # a stretch below it is left out


def scenes(video: Path) -> list[float]:
    """The seconds where the picture changes to another one."""
    said = _run("ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-an", "-vf", "scale=160:-2,select='gt(scene,0.3)',showinfo",
                "-f", "null", "-").stderr
    return [float(one) for one in re.findall(r"pts_time:([\d.]+)", said)]


def _border(low: float, high: float, wanted: float, cuts: list[float]) -> float:
    """A silent moment between two lines: where the picture changes, otherwise as near to `wanted` as the pause allows."""
    inside = [one for one in cuts if low <= one <= high]
    return round(min(inside, key=lambda one: abs(one - wanted)) if inside else min(max(wanted, low), high), 2)


def plan(lines: list[Heard], cuts: list[float], seconds: float, levels: list[str] = ()) -> list[dict]:
    """The best parts of a film, in their order.

    A part is a row of whole lines. It is worth its seconds times its interest: talk that fills it, feelings and
    laughter, questions and exclamations, changes of the picture, and a last line that leaves a question open.
    The parts are chosen together, so a good one is not cut in two for a better neighbour.
    """
    split = [[word for word in words(one.text) if not content.PUNCTUATION.fullmatch(word)] for one in lines]
    lively = [one.mood not in ("neutral", "emo_unknown", "") or one.sound in ("laughter", "applause", "cry") for one in lines]
    asking = [one.text.rstrip("”》").endswith(("？", "！", "…", "?", "!")) for one in lines]

    def part(first: int, last: int) -> dict | None:
        before, after = lines[first - 1].to if first else 0.0, lines[last + 1].at if last + 1 < len(lines) else seconds
        start = _border(max(before + 0.05, lines[first].at - 2.5), max(before + 0.05, lines[first].at - 0.1), lines[first].at - 0.6, cuts)
        end = _border(min(lines[last].to + 0.1, after), min(lines[last].to + 2.5, max(after - 0.1, lines[last].to)), lines[last].to + 0.9, cuts)
        size, inside, count = end - start, range(first, last + 1), last - first + 1
        if not ALLOWED[0] <= size <= ALLOWED[1] or count not in content.LINES:
            return None
        said = {word for n in inside for word in split[n]}
        new = {level: sum(content.is_new(word, level) for word in said) / max(1, len(said)) for level in levels}
        if any(share > content.NEW_SHARE for share in new.values()):
            return None
        talk = min(1.0, sum(lines[n].to - lines[n].at for n in inside) / size / 0.5)
        moves = min(1.0, sum(start < one < end for one in cuts) / (size / 6))
        interest = (0.4 * talk + 0.25 * sum(lively[n] for n in inside) / count + 0.2 * sum(asking[n] for n in inside) / count
                    + 0.15 * moves)
        length = 1.0 if BEST[0] <= size <= BEST[1] else 0.8
        return {"from": start, "to": end, "interest": round(interest, 2), "open_end": asking[last],
                "value": size * (interest - DULL) * length + (4 if asking[last] else 0), "lines": [lines[n].text for n in inside]}

    best: list[tuple[float, list[dict]]] = [(0.0, [])]  # for the first n lines
    for end in range(1, len(lines) + 1):
        found = best[end - 1]
        for start in range(end - 1, -1, -1):
            if lines[end - 1].to - lines[start].at > ALLOWED[1]:
                break
            one = part(start, end - 1)
            if one and best[start][0] + one["value"] > found[0]:
                found = (best[start][0] + one["value"], [*best[start][1], one])
        best.append(found)
    return [{key: value for key, value in one.items() if key != "value"} for one in best[-1][1]]


def tell(chosen: list[dict], lines: list[Heard], seconds: float) -> str:
    """The plan and what it leaves out, for the agent to read."""
    out, at = [], 0.0
    clock = lambda one: f"{int(one // 60)}:{one % 60:04.1f}"  # noqa: E731
    for n, one in enumerate([*chosen, {"from": seconds, "to": seconds}], 1):
        lost = [line.text for line in lines if at <= line.at and line.to <= one["from"]]
        if lost or one["from"] - at > 5:
            out.append(f"   left out {clock(at)}-{clock(one['from'])}: {' '.join(lost) or 'nobody speaks'}")
        if "lines" in one:
            out.append(f"{n}. {clock(one['from'])}-{clock(one['to'])}  {one['to'] - one['from']:.0f} s, interest {one['interest']}"
                       f"{', open end' if one['open_end'] else ''}\n   {' '.join(one['lines'])}")
        at = one["to"]
    return "\n".join(out)


def draft(path: Path, number: int, video: Path, levels: list[str] | None) -> content.Series:
    """The part as far as a machine can write it: lines, times, words and pinyin. Everything stays hidden."""
    if path.is_file():
        series = content.load(path)
    elif levels:
        series = content.Series(id=path.stem, levels=levels, zh="", title=content.Text(), hidden=True, parts=[])
    else:
        raise SystemExit("a new series needs --level (and once more --level for the HSK 3.0 course)")
    if number != len(series.parts) + 1 and not any(one.n == number and one.hidden for one in series.parts):
        raise SystemExit(f"the next part of {series.id} is {len(series.parts) + 1}")
    empty = content.Text()
    lines = [content.Line(at=at, to=to, zh=text, words=words(text), tr=empty, ask=[content.Ready(q=empty, a=empty)])
             for at, to, text, *_ in hear(video)]
    used = dict.fromkeys(word for line in lines for word in line.words if not content.PUNCTUATION.fullmatch(word))
    part = content.Part(n=number, hidden=True, lines=lines, words={word: content.Word(g=empty) for word in used}, check=[])
    fill(part)
    series.parts = sorted([*(one for one in series.parts if one.n != number), part], key=lambda one: one.n)
    # Every empty text is written, so that the agent sees what to fill.
    path.write_text(json.dumps(series.model_dump(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return series


def fit(series: content.Series, part: content.Part) -> str:
    track = "nhsk" if series.levels[0].startswith("n") else "hsk"
    return "new words by level: " + ", ".join(
        f"{level} {content.new_share(part, level):.0%}" for level in content.LEVELS if level.startswith(track))


# ---------- the check ----------

def _fast_start(raw: bytes) -> bool:
    """Whether the index stands before the media, so that playback starts without the whole file."""
    at, order = 0, []
    while at + 8 <= len(raw):
        size, kind = int.from_bytes(raw[at:at + 4], "big"), raw[at + 4:at + 8]
        if size == 1:
            size = int.from_bytes(raw[at + 8:at + 16], "big")
        order.append(kind)
        if size < 8:
            break
        at += size
    return b"moov" in order and b"mdat" in order and order.index(b"moov") < order.index(b"mdat")


def measure(video: Path, poster: Path) -> dict:
    """The facts ``media_problems`` judges."""
    from PIL import Image

    with Image.open(poster) as image:
        shown = {"format": image.format, "size": image.size, "bytes": poster.stat().st_size}
    return {**_measure(video), "light": _measure(light_of(video)), "poster": shown}


def _measure(video: Path) -> dict:
    probe = json.loads(_run("ffprobe", "-v", "error", "-of", "json", "-show_streams", "-show_format", str(video)).stdout)
    streams = {stream["codec_type"]: stream for stream in probe["streams"]}
    picture, sound = streams.get("video", {}), streams.get("audio")
    loudness = None
    if sound:
        report = _run("ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vn",
                      "-af", "loudnorm=print_format=json", "-f", "null", "-").stderr
        loudness = float(json.loads(report[report.rindex("{"):report.rindex("}") + 1])["input_i"])
    top, bottom = map(int, picture.get("avg_frame_rate", "0/1").split("/"))
    return {
        "codec": picture.get("codec_name"), "size": (picture.get("width"), picture.get("height")),
        "pixels": picture.get("pix_fmt"), "fps": round(top / (bottom or 1), 2),
        "sound": (sound["codec_name"], sound["channels"]) if sound else None, "loudness": loudness,
        "seconds": round(float(probe["format"]["duration"]), 2), "bytes": video.stat().st_size,
        "fast_start": _fast_start(video.read_bytes()),
    }


def _film_problems(facts: dict, what: str, width: int, most: int) -> list[str]:
    found = []
    if (facts["codec"], facts["pixels"]) != ("h264", "yuv420p"):
        found.append(f"{what}: {facts['codec']} {facts['pixels']}, needs h264 yuv420p")
    if facts["size"][0] != width:
        found.append(f"{what}: {facts['size'][0]}x{facts['size'][1]}, needs a width of {width}")
    if facts["fps"] != FPS:
        found.append(f"{what}: {facts['fps']} frames a second, needs {FPS}")
    if facts["bytes"] > most * facts["seconds"]:
        found.append(f"{what}: {facts['bytes']} bytes, at most {most} a second")
    if not facts["fast_start"]:
        found.append(f"{what}: not fast start (ffmpeg -movflags +faststart)")
    if facts["sound"] is None:
        found.append(f"{what}: no sound")
    elif facts["sound"] != ("aac", 1):
        found.append(f"{what}: sound {facts['sound'][0]} with {facts['sound'][1]} channels, needs aac mono")
    elif not LOUDNESS[0] <= facts["loudness"] <= LOUDNESS[1]:
        found.append(f"{what}: sound {facts['loudness']} LUFS, needs {LOUDNESS[0]} to {LOUDNESS[1]}")
    return found


def media_problems(facts: dict) -> list[str]:
    light = facts["light"]
    found = [*_film_problems(facts, "video", content.WIDTH, MAX_BYTES_A_SECOND),
             *_film_problems(light, "light copy", LIGHT_WIDTH, MAX_LIGHT_BYTES_A_SECOND)]
    if abs(light["seconds"] - facts["seconds"]) > 0.2:
        found.append(f"light copy: {light['seconds']} seconds, the video has {facts['seconds']}")
    poster = facts["poster"]
    if (poster["format"], tuple(poster["size"])) != ("WEBP", tuple(facts["size"])) or poster["bytes"] > MAX_POSTER_BYTES:
        found.append(f"poster: {poster['format']} {poster['size']} {poster['bytes']} bytes, "
                     f"needs WebP of the video's size and at most {MAX_POSTER_BYTES}")
    return found


def name(series: str, part: int, file: Path) -> str:
    """The content hash in the name lets every cache keep the file for good."""
    return f"{series}/{part}-{hashlib.sha256(file.read_bytes()).hexdigest()[:12]}{file.suffix.lower()}"


def _kind(target: str) -> str:
    return "video/mp4" if target.endswith(".mp4") else "image/webp"


def _ask(method: str, url: str, body: bytes | None = None, **headers: str):
    """One request; the answer with its body read."""
    request = urllib.request.Request(url, data=body, method=method, headers={**AGENT, **{
        key.replace("_", "-"): value for key, value in headers.items()}})
    try:
        with urllib.request.urlopen(request, timeout=120) as answer:
            return answer.status, answer.headers, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


@lru_cache(maxsize=1)
def _account() -> str:
    known = os.environ.get("STORY_MEDIA_ACCOUNT_ID")
    if known:
        return known
    status, _, body = _ask("GET", f"{API}/accounts", Authorization=_key())
    found = json.loads(body).get("result") or [] if status == 200 else []
    if len(found) != 1:
        raise SystemExit(f"Cloudflare answers {status} with {len(found)} accounts: the upload key is missing or not for one account")
    return found[0]["id"]


def _key() -> str:
    # The proxy of the environment puts the real key in place of this word.
    return "Bearer " + os.environ.get("STORY_MEDIA_TOKEN", "added-by-the-proxy")


def upload(files: dict[str, Path]) -> list[str]:
    """Sends the files and reads each one back as a phone does; what is wrong is returned.

    One request per file: a file sent in pieces has no strong ETag, which Safari needs to play it.
    """
    found = []
    for target, file in files.items():
        status, _, body = _ask("PUT", f"{API}/accounts/{_account()}/r2/buckets/{BUCKET}/objects/{target}", file.read_bytes(),
                               Authorization=_key(), Content_Type=_kind(target), Cache_Control=CACHE)
        found += [f"upload: {target}: {status} {body[:200].decode(errors='replace')}"] if status != 200 else served(target, file.stat().st_size)
    return found


def served(target: str, size: int) -> list[str]:
    """Whether the public address gives a piece of the file, as every player asks for it."""
    status, headers, body = _ask("GET", f"{HOST}/{target}", Range="bytes=100-199")
    wrong = []
    if status != 206 or len(body) != 100 or headers.get("Content-Range") != f"bytes 100-199/{size}":
        wrong.append(f"answers {status} with {len(body)} bytes, {headers.get('Content-Range')}")
    if headers.get("Content-Type") != _kind(target):
        wrong.append(f"is {headers.get('Content-Type')}")
    if headers.get("Cache-Control") != CACHE:
        wrong.append(f"is kept by «{headers.get('Cache-Control')}»")
    if not (headers.get("ETag") or "").startswith('"'):
        wrong.append(f"has the ETag {headers.get('ETag')}, Safari needs a strong one")
    return [f"{HOST}/{target}: {one}" for one in wrong]


# ---------- the commands ----------

def _part(text: str) -> int:
    return 0 if text == "all" else int(text)


def _split(args) -> int:
    lines, seconds = hear(args.raw), _facts(args.raw)[2]
    chosen = plan(lines, scenes(args.raw), seconds, args.level or [])
    print(tell(chosen, lines, seconds))
    if not chosen:
        print("no part: too little speech, or too hard for the level")
        return 1
    file = args.out / "work" / args.series / "plan.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(chosen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    texts = "".join(line for one in chosen for line in one["lines"])
    said = {word for word in words(texts) if not content.PUNCTUATION.fullmatch(word)}
    print("new words by level: " + ", ".join(
        f"{level} {sum(content.is_new(word, level) for word in said) / len(said):.0%}" for level in content.LEVELS))
    print(f"{len(chosen)} parts, {sum(one['to'] - one['from'] for one in chosen):.0f} of {seconds:.0f} seconds: {file}")
    return 0


def _make(args) -> int:
    folder, path = args.out / "work" / args.series, content.ROOT / f"{args.series}.json"
    chosen = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    first, wrong = args.first or (len(content.load(path).parts) + 1 if path.is_file() else 1), 0
    for number, one in enumerate(chosen, first):
        video = folder / f"{number}.mp4"
        cut(args.raw, video, video.with_suffix(".webp"), one["from"], one["to"], crop=args.crop, whole=args.whole)
        found = media_problems(measure(video, video.with_suffix(".webp")))
        series = draft(path, number, video, args.level)
        part = next(item for item in series.parts if item.n == number)
        print(f"{number}. {len(part.lines)} lines, {len(part.words)} words, {fit(series, part)}", *found, sep="\n   ")
        wrong += bool(found)
    print(path)
    return 1 if wrong else 0


def _finish(args, number: int) -> int:
    """check, publish or show for one part."""
    path = content.ROOT / f"{args.series}.json"
    video = args.video or args.out / "work" / args.series / f"{number}.mp4"
    poster = args.poster or video.with_suffix(".webp")
    series = content.load(path)
    part = next((one for one in series.parts if one.n == number), None)
    if part is None:
        raise SystemExit(f"{path.name} has no part {number}")
    fill(part)
    found, files = [], {}
    if args.command != "show" and video.is_file() and poster.is_file():
        light = light_of(video)
        if not light.is_file() or light.stat().st_mtime < video.stat().st_mtime:
            lighten(video)
        facts = measure(video, poster)
        found = media_problems(facts)
        files = {name(series.id, part.n, file): file for file in (video, light, poster)}
        part.video, part.light, part.poster = files
        part.seconds, part.height = facts["seconds"], facts["size"][1]
    found = content.problems(series, part) + found
    if args.command == "check" and not part.video:
        found = [one for one in found if one != content.NO_MEDIA]
    if args.command == "publish" and not found:
        if args.local:
            for target, file in files.items():
                (args.out / target).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, args.out / target)
        else:
            found = upload(files)
    for reason in found:
        print(reason)
    if args.command == "check":
        print(fit(series, part))
    if found:
        print(f"{series.id} {part.n}: not ready, {len(found)} reasons")
        return 1
    if args.command == "show":
        part.hidden = series.hidden = False
    if args.command != "check":
        path.write_text(series.model_dump_json(indent=1, exclude_defaults=True) + "\n", encoding="utf-8")
    print(f"{series.id} {part.n}: " + {"publish": "published, only for the accounts that check it",
                                       "show": "open to learners"}.get(args.command, "ready" if part.video else "the text is ready"))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--video", type=Path, help="instead of the file made by cut")
    parser.add_argument("--poster", type=Path, help="instead of the picture made by cut")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("look").add_argument("raw", type=Path)
    for name_ in ("split", "make", "cut", "draft", "check", "publish", "show"):
        one = commands.add_parser(name_)
        one.add_argument("series")
        if name_ in ("cut", "draft"):
            one.add_argument("part", type=int)
        elif name_ in ("check", "publish", "show"):
            one.add_argument("part", type=_part, help="its number, or all")
        if name_ in ("split", "make", "cut"):
            one.add_argument("raw", type=Path)
        if name_ in ("split", "make", "draft"):
            one.add_argument("--level", action="append", choices=content.LEVELS)
        if name_ in ("make", "cut"):
            one.add_argument("--crop", metavar="W:H:X:Y")
            one.add_argument("--whole", action="store_true", help="keep the whole picture, on a blurred copy of itself")
        if name_ == "make":
            one.add_argument("--first", type=int, help="the number of the first part, to make hidden parts again")
        if name_ == "cut":
            one.add_argument("--from", dest="start", type=_seconds, required=True)
            one.add_argument("--to", dest="end", type=_seconds, required=True)
            one.add_argument("--poster-at", type=_seconds, help="second of the part")
        if name_ == "publish":
            one.add_argument("--local", action="store_true", help="upload nothing, keep the named files in --out")
    args = parser.parse_args(argv)

    if args.command == "look":
        print("{}x{}, {:.1f} seconds".format(*_facts(args.raw)), *sheet(args.raw, args.out), sep="\n")
        for line in hear(args.raw):
            print(f"{line.at:7.2f} {line.to:7.2f}  {line.text}")
        return 0
    if args.command == "split":
        return _split(args)
    if args.command == "make":
        return _make(args)
    if args.command in ("check", "publish", "show"):
        path = content.ROOT / f"{args.series}.json"
        numbers = [args.part] if args.part else [one.n for one in content.load(path).parts]
        return max([_finish(args, number) for number in numbers], default=1)
    video = args.video or args.out / "work" / args.series / f"{args.part}.mp4"
    poster = args.poster or video.with_suffix(".webp")
    if args.command == "cut":
        cut(args.raw, video, poster, args.start, args.end, crop=args.crop, whole=args.whole, poster_at=args.poster_at)
        found = media_problems(measure(video, poster))
        print(video, poster, *found, sep="\n")
        return 1 if found else 0
    path = content.ROOT / f"{args.series}.json"
    series = draft(path, args.part, video, args.level)
    part = next(one for one in series.parts if one.n == args.part)
    print(path, f"{len(part.lines)} lines, {len(part.words)} words", fit(series, part), sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
