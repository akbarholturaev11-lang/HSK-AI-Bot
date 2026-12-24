#!/usr/bin/env python3
"""Render the home presence gallery: every golden frame in the real widget layouts.

The 2x1 and 4x2 widgets are RemoteViews layouts. This renders each shared golden
case (app/src/test/resources/home_presence_v1.json) and every other look of the
catalog through those layouts with layoutlib, the engine of Android Studio's
preview, in Uzbek, Russian and Tajik, plus the launcher icons. It also reports every text that is clipped,
ellipsized, split inside a word, outside its card or under the panda, on the reference card and on the cell
sizes other launchers and phones give, at font scales 1.0, 1.3 and 2.0.

The app build is never changed. The project is copied to a temporary folder,
and Paparazzi is added there. Paparazzi 2.0.0-alpha02 needs AGP 8.10, so the
copy also bumps AGP. Then `tools/presence_gallery/PresenceGalleryTest.kt` runs.

A layoutlib render is not a launcher screenshot: it proves layout, text fit and
art, not a launcher's cell size, corner mask or icon migration.

Usage:  python3 tools/render_presence_gallery.py [--out DIR] [--keep]
Needs:  ANDROID_HOME (or android/local.properties), network to Maven, Pillow
        for the contact sheets.
Exit code 1 when a text does not fit or the render fails.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ANDROID = Path(__file__).resolve().parent.parent
REPO = ANDROID.parent
TEST = ANDROID / "tools" / "presence_gallery" / "PresenceGalleryTest.kt"
DEFAULT_OUT = REPO / "docs" / "smart-reminders" / "panda-widgets-icons" / "gallery"
PAPARAZZI = "2.0.0-alpha02"
AGP_FOR_PAPARAZZI = "8.10.1"
LOCALES = ("uz", "ru", "tg")
SKIP = {"build", ".gradle", ".kotlin"}


def copy_project(work: Path) -> Path:
    target = work / "android"

    def ignore(directory: str, names: list[str]) -> set[str]:
        return {name for name in names if name in SKIP}

    shutil.copytree(ANDROID, target, ignore=ignore)
    return target


def patch(project: Path) -> None:
    versions = project / "gradle" / "libs.versions.toml"
    text = versions.read_text(encoding="utf-8")
    text, count = re.subn(r'^agp = "[^"]+"', f'agp = "{AGP_FOR_PAPARAZZI}"', text, flags=re.M)
    if count != 1:
        raise SystemExit("libs.versions.toml: no agp version to patch")
    versions.write_text(text, encoding="utf-8")

    root = project / "build.gradle.kts"
    text = root.read_text(encoding="utf-8")
    text = text.replace("    alias(libs.plugins.ksp) apply false\n}",
                        f'    alias(libs.plugins.ksp) apply false\n    id("app.cash.paparazzi") version "{PAPARAZZI}" apply false\n}}', 1)
    root.write_text(text, encoding="utf-8")

    app = project / "app" / "build.gradle.kts"
    text = app.read_text(encoding="utf-8")
    text = text.replace("    alias(libs.plugins.ksp)\n}", '    alias(libs.plugins.ksp)\n    id("app.cash.paparazzi")\n}', 1)
    app.write_text(text, encoding="utf-8")
    if 'id("app.cash.paparazzi")' not in app.read_text(encoding="utf-8"):
        raise SystemExit("app/build.gradle.kts: plugins block changed, update this script")

    destination = project / "app" / "src" / "test" / "java" / "com" / "pomp" / "hskai" / "widget"
    shutil.copy(TEST, destination / TEST.name)


def render(project: Path) -> None:
    env = dict(os.environ)
    command = ["./gradlew", "--no-daemon", "-q", ":app:recordPaparazziPlayDebug",
               "--tests", "com.pomp.hskai.widget.PresenceGalleryTest",
               "--tests", "com.pomp.hskai.widget.PresenceSizesTest"]
    result = subprocess.run(command, cwd=project, env=env)
    if result.returncode != 0:
        raise SystemExit("gallery render failed")


def contact_sheets(images: Path, out: Path) -> list[Path]:
    try:
        from PIL import Image
    except ImportError:
        print("Pillow is missing: copying single images only", file=sys.stderr)
        return []
    sheets = []
    for locale in LOCALES:
        files = sorted(images.glob(f"*gallery[[]{locale}[]]_*.png"))
        if not files:
            continue
        tiles = [Image.open(path).convert("RGB") for path in files]
        scale = 0.5
        width = int(max(tile.width for tile in tiles) * scale)
        height = int(max(tile.height for tile in tiles) * scale)
        columns = 4
        rows = (len(tiles) + columns - 1) // columns
        sheet = Image.new("RGB", (columns * width, rows * height), (43, 58, 74))
        for index, tile in enumerate(tiles):
            tile = tile.resize((int(tile.width * scale), int(tile.height * scale)), Image.LANCZOS)
            sheet.paste(tile, ((index % columns) * width, (index // columns) * height))
        target = out / f"home_presence_{locale}.png"
        # Full colour on purpose: a 256-colour palette merges the translucent
        # calendar dots with the card behind them and hides what is really drawn.
        sheet.save(target, optimize=True)
        sheets.append(target)
    # The countdown card and the square widget's last hour, one language beside the other.
    files = [next(images.glob(f"*countdown[[]{locale}[]]_countdown_{part}.png"), None)
             for part in ("card", "old") for locale in LOCALES]
    if all(files):
        tiles = [Image.open(path).convert("RGB") for path in files]
        width, columns = max(tile.width for tile in tiles), len(LOCALES)
        top, bottom = (max(tile.height for tile in part) for part in (tiles[:columns], tiles[columns:]))
        sheet = Image.new("RGB", (width * columns, top + bottom), (43, 58, 74))
        for index, tile in enumerate(tiles):
            sheet.paste(tile, (index % columns * width, index // columns * top))
        target = out / "streak_countdown.png"
        sheet.save(target, optimize=True)
        sheets.append(target)
    icon = next(images.glob("*launcher_icons.png"), None)
    if icon:
        target = out / "home_presence_icons.png"
        Image.open(icon).convert("RGB").save(target, optimize=True)
        sheets.append(target)
    return sheets


def size_sheet(build: Path, out: Path) -> list[Path]:
    """Six looks on every cell size, in the language with the longest words, at the usual font size."""
    try:
        from PIL import Image
    except ImportError:
        return []
    parts = [Image.open(build / f"gallery-sizes-ru-1.0-{screen}.png").convert("RGB") for screen in (411, 320)]
    width = 1600
    parts = [part.resize((width, round(part.height * width / part.width)), Image.LANCZOS) for part in parts]
    sheet = Image.new("RGB", (width, sum(part.height for part in parts)))
    y = 0
    for part in parts:
        sheet.paste(part, (0, y))
        y += part.height
    target = out / "home_presence_sizes.png"
    sheet.save(target, optimize=True)
    return [target]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--keep", action="store_true", help="keep the temporary project and single images")
    args = parser.parse_args()

    work = Path(tempfile.mkdtemp(prefix="presence-gallery-"))
    try:
        project = copy_project(work)
        patch(project)
        render(project)
        images = project / "app" / "src" / "test" / "snapshots" / "images"
        args.out.mkdir(parents=True, exist_ok=True)
        rows = []
        for locale in LOCALES:
            for name in ("report", "countdown"):
                report = project / "app" / "build" / f"gallery-{name}-{locale}.tsv"
                with report.open(encoding="utf-8") as handle:
                    rows += list(csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))
        (args.out / "home_presence_text_fit.tsv").write_text(
            "locale\tcase\tsize\tview\tlines\tsp\ttext\tresult\n" + "".join("\t".join(row) + "\n" for row in rows),
            encoding="utf-8")
        # The other cell sizes: many rows, so only what does not fit is told.
        build = project / "app" / "build"
        sizes = []
        for report in sorted(build.glob("gallery-sizes-*.tsv")):
            with report.open(encoding="utf-8") as handle:
                sizes += list(csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))
        if not sizes:
            raise SystemExit("no cell size was checked")
        bad = [row for row in rows + sizes if row[-1] != "ok"]
        sheets = contact_sheets(images, args.out) + size_sheet(build, args.out)
        print(f"Home presence gallery: {len(list(images.glob('*.png')))} renders, {len(rows)} texts and marks, "
              f"{len(sizes)} on other cell and font sizes, {len(bad)} not fitting; "
              f"sheets: {', '.join(path.name for path in sheets) or 'none'}")
        for row in bad:
            print("  " + " | ".join(row), file=sys.stderr)
        if args.keep:
            print(f"Kept: {work}")
        return 1 if bad else 0
    finally:
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
