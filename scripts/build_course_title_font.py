#!/usr/bin/env python3
"""Build or check the brush font of the wide course screen's lesson titles.

The vertical titles on the landscape (course-landscape.css, "HSK Brush") use Ma
Shan Zheng, an SIL OFL 1.1 font of about 5 MB. Only the characters that stand in
a lesson title of `course_v3_data/{hsk1..4,nhsk1..3}.json`, and those painted on
the practice tiles (course-wide-tabs.css), are kept. The licence travels with the font (OFL-MaShanZheng.txt).

Build (needs `fonttools` and `brotli`; source: npm @fontsource/ma-shan-zheng
5.3.2, unpacked, the directory that holds LICENSE and files/)::

    python3 scripts/build_course_title_font.py --source-dir <dir>

Check (no download or fonttools needed); fails when a title gains a character
that the font does not hold::

    python3 scripts/build_course_title_font.py --check
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app/static/assets/landscape"
FONT = OUT / "hsk-brush-titles.woff2"
CHARS = OUT / "hsk-brush-titles.txt"
TILES = "字句认声考错级"
LEVELS = ("hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3")


def needed():
    chars = set(TILES)
    for level in LEVELS:
        course = json.loads((ROOT / f"app/static/course_v3_data/{level}.json").read_text(encoding="utf-8"))
        for unit in course["units"]:
            chars |= set(unit["title"]["uz"].split(" · ", 1)[-1])
    return "".join(sorted(c for c in chars if not c.isspace()))


def build(source):
    from fontTools import merge, subset
    from fontTools.ttLib import TTFont

    left, parts = {ord(c) for c in needed()}, []
    for path in sorted((source / "files").glob("*-normal.woff2")):
        font = TTFont(path)
        have = left & set(font.getBestCmap())
        if not have:
            continue
        options = subset.Options(layout_features=[], hinting=False, notdef_outline=True)
        cutter = subset.Subsetter(options)
        cutter.populate(unicodes=have)
        cutter.subset(font)
        part = Path(f"{FONT}.{len(parts)}.part")
        font.flavor = None
        font.save(part)
        parts.append(part)
        left -= have
    try:
        font = merge.Merger().merge([str(p) for p in parts])
    finally:
        for part in parts:
            part.unlink()
    font.flavor = "woff2"
    font.save(FONT)
    held = "".join(sorted(map(chr, font.getBestCmap())))
    CHARS.write_text(held + "\n", encoding="utf-8")
    (OUT / "OFL-MaShanZheng.txt").write_text((source / "LICENSE").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"{FONT.name}: {len(held)} characters, {FONT.stat().st_size} bytes; not in the source: {''.join(map(chr, sorted(left))) or 'none'}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.source_dir:
        build(args.source_dir)
        return 0
    held = set(CHARS.read_text(encoding="utf-8")) if CHARS.is_file() and FONT.is_file() else set()
    missing = re.sub(r"[^\u4e00-\u9fff]", "", "".join(c for c in needed() if c not in held))
    if missing:
        print("The title font lacks:", missing)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
