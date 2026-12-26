#!/usr/bin/env python3
"""Checks one part of a series and publishes it (openspec/changes/story-series-training-hub).

    python3 scripts/story_part.py check   fire-mountain 1
    python3 scripts/story_part.py check   fire-mountain 1 --video part.mp4 --poster part.webp
    python3 scripts/story_part.py publish fire-mountain 1 --video part.mp4 --poster part.webp --bucket NAME

The author writes the lines, translations, ready questions, short meanings and the
check in ``app/course_content/stories/<series>.json``. Both commands add the
dictionary rows, character notes and one example per word. ``publish`` also gives
the media names with their content hash, uploads them and saves the file; the
series is shown once ``hidden`` is removed from it. Without ``--bucket`` nothing
is uploaded and the named copies stay in ``--out``.

The R2 keys come from STORY_MEDIA_R2_ACCOUNT_ID, STORY_MEDIA_R2_ACCESS_KEY_ID and
STORY_MEDIA_R2_SECRET_ACCESS_KEY.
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
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from app.services import story_content as content  # noqa: E402

NOTES = REPO / "android/app/src/main/assets"
SIZE, FPS = (720, 608), 30
MAX_VIDEO_BYTES, MAX_POSTER_BYTES = 1_500_000, 30_000
LOUDNESS = (-24.0, -12.0)  # LUFS; the word sounds of the app are about -18
CACHE = "public, max-age=31536000, immutable"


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

    probe = json.loads(_run("ffprobe", "-v", "error", "-of", "json", "-show_streams", "-show_format", str(video)).stdout)
    streams = {stream["codec_type"]: stream for stream in probe["streams"]}
    picture, sound = streams.get("video", {}), streams.get("audio")
    loudness = None
    if sound:
        report = _run("ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vn",
                      "-af", "loudnorm=print_format=json", "-f", "null", "-").stderr
        loudness = float(json.loads(report[report.rindex("{"):report.rindex("}") + 1])["input_i"])
    top, bottom = map(int, picture.get("avg_frame_rate", "0/1").split("/"))
    with Image.open(poster) as image:
        shown = {"format": image.format, "size": image.size, "bytes": poster.stat().st_size}
    return {
        "codec": picture.get("codec_name"), "size": (picture.get("width"), picture.get("height")),
        "pixels": picture.get("pix_fmt"), "fps": round(top / (bottom or 1), 2),
        "sound": (sound["codec_name"], sound["channels"]) if sound else None, "loudness": loudness,
        "seconds": round(float(probe["format"]["duration"]), 2), "bytes": video.stat().st_size,
        "fast_start": _fast_start(video.read_bytes()), "poster": shown,
    }


def media_problems(facts: dict) -> list[str]:
    found = []
    if (facts["codec"], facts["pixels"]) != ("h264", "yuv420p"):
        found.append(f"video: {facts['codec']} {facts['pixels']}, needs h264 yuv420p")
    if facts["size"] != SIZE:
        found.append(f"video: {facts['size'][0]}x{facts['size'][1]}, needs {SIZE[0]}x{SIZE[1]}")
    if facts["fps"] != FPS:
        found.append(f"video: {facts['fps']} frames a second, needs {FPS}")
    if facts["bytes"] > MAX_VIDEO_BYTES:
        found.append(f"video: {facts['bytes']} bytes, at most {MAX_VIDEO_BYTES}")
    if not facts["fast_start"]:
        found.append("video: not fast start (ffmpeg -movflags +faststart)")
    if facts["sound"] is None:
        found.append("sound: none")
    elif facts["sound"] != ("aac", 1):
        found.append(f"sound: {facts['sound'][0]} with {facts['sound'][1]} channels, needs aac mono")
    elif not LOUDNESS[0] <= facts["loudness"] <= LOUDNESS[1]:
        found.append(f"sound: {facts['loudness']} LUFS, needs {LOUDNESS[0]} to {LOUDNESS[1]}")
    poster = facts["poster"]
    if (poster["format"], tuple(poster["size"])) != ("WEBP", SIZE) or poster["bytes"] > MAX_POSTER_BYTES:
        found.append(f"poster: {poster['format']} {poster['size']} {poster['bytes']} bytes, "
                     f"needs WebP {SIZE[0]}x{SIZE[1]} of at most {MAX_POSTER_BYTES}")
    return found


def name(series: str, part: int, file: Path) -> str:
    """The content hash in the name lets every cache keep the file for good."""
    return f"{series}/{part}-{hashlib.sha256(file.read_bytes()).hexdigest()[:12]}{file.suffix.lower()}"


def upload(files: dict[str, Path], bucket: str, client=None) -> None:
    if client is None:
        import boto3

        key = {field: os.environ[f"STORY_MEDIA_R2_{field}"] for field in ("ACCOUNT_ID", "ACCESS_KEY_ID", "SECRET_ACCESS_KEY")}
        client = boto3.client("s3", region_name="auto", aws_access_key_id=key["ACCESS_KEY_ID"],
                              aws_secret_access_key=key["SECRET_ACCESS_KEY"],
                              endpoint_url=f"https://{key['ACCOUNT_ID']}.r2.cloudflarestorage.com")
    for target, file in files.items():
        # One request per file: a multipart upload has no strong ETag, which Safari needs.
        client.put_object(Bucket=bucket, Key=target, Body=file.read_bytes(), CacheControl=CACHE,
                          ContentType="video/mp4" if target.endswith(".mp4") else "image/webp")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("command", choices=("check", "publish"))
    parser.add_argument("series")
    parser.add_argument("part", type=int)
    parser.add_argument("--video", type=Path)
    parser.add_argument("--poster", type=Path)
    parser.add_argument("--bucket")
    parser.add_argument("--out", type=Path, default=REPO / "build/story-media")
    args = parser.parse_args(argv)
    path = content.ROOT / f"{args.series}.json"
    series = content.load(path)
    part = next((one for one in series.parts if one.n == args.part), None)
    if part is None:
        parser.error(f"{path.name} has no part {args.part}")
    if args.command == "publish" and not (args.video and args.poster):
        parser.error("publish needs --video and --poster")
    fill(part)
    found, files = [], {}
    if args.video and args.poster:
        facts = measure(args.video, args.poster)
        found = media_problems(facts)
        files = {name(series.id, part.n, file): file for file in (args.video, args.poster)}
        part.video, part.poster = files
        part.seconds = facts["seconds"]
    found = content.problems(series, part) + found
    if not files and not part.video:
        found = [one for one in found if one != content.NO_MEDIA]
    for reason in found:
        print(reason)
    if found:
        print(f"{series.id} {part.n}: not ready, {len(found)} reasons")
        return 1
    if args.command == "publish":
        if args.bucket:
            upload(files, args.bucket)
        else:
            for target, file in files.items():
                (args.out / target).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, args.out / target)
        path.write_text(series.model_dump_json(indent=1, exclude_defaults=True) + "\n", encoding="utf-8")
    print(f"{series.id} {part.n}: " + ("published" if args.command == "publish" else "ready" if part.video else "the text is ready"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
