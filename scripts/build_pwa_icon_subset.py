"""Build or check the learner PWA's Tabler icon subset (NXT-001 task 2.14).

The PWA course and practice pages used to load the whole Tabler Icons 3.30.0
stylesheet and its 870 KB font from cdnjs. Since NXT-019 both web hosts
(Telegram Mini App and PWA) load ``app/static/course_v3_data/hsk-pwa-icons.css``
directly from these pages. The CSS keeps every Tabler
``.ti-*`` rule, so an icon looks exactly as before. Its font holds only the
glyphs that the learner pages use.

- **Used icons.** Every ``ti-<name>`` in the learner pages and the scripts they
  load, plus every quoted Tabler name there, because some pages build the
  class from a string (``'ti-'+icon``).
- **A missing glyph never shows as an empty slot.** The CSS falls back to the
  full cdnjs font as a second family. The browser fetches it only if a page
  draws a character the subset does not hold.

Build (owner-approved download of the pinned 3.30.0 files from
https://cdnjs.cloudflare.com/ajax/libs/tabler-icons/3.30.0/ :
``tabler-icons.min.css`` and ``fonts/tabler-icons.woff2``; needs ``fonttools``,
``brotli`` and the e2e Playwright browsers)::

    .venv/bin/python scripts/build_pwa_icon_subset.py --source-dir <dir>

The build draws every kept character with the source font and with the subset
in Chromium and WebKit, and writes nothing unless the pixels are identical.

Check (CI; no download or fonttools needed)::

    python scripts/build_pwa_icon_subset.py --check

The check fails when a learner page uses a ``ti-<name>`` icon that the subset
lacks, or when the CSS's font token no longer matches the font file.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"
OUT_CSS = STATIC / "course_v3_data" / "hsk-pwa-icons.css"
OUT_FONT = STATIC / "course_v3_data" / "hsk-pwa-icons.woff2"
FONT_URL = "/course_v3_data/hsk-pwa-icons.woff2"
TABLER_VERSION = "3.30.0"
CDN = f"https://cdnjs.cloudflare.com/ajax/libs/tabler-icons/{TABLER_VERSION}"
SOURCE_SHA256 = {
    "tabler-icons.min.css": "3a7f73a3c5e4add2a559472e11744099be3b8f58a6807cc3f952bdb23417f93d",
    "tabler-icons.woff2": "7535eb68398b40eac77001f09dcc2243bd8d810fba7549b5aafbeb66cf6bfe0d",
}
SUBSET_FAMILY = "tabler-icons-pwa"
# The PWA pages that load Tabler: the course and the five practice pages.
PAGES = (
    "course-v3.html", "course_v3_test.html", "course_v3_memorize.html",
    "course_v3_pronunciation.html", "course_v3_recognition.html",
    "course_v3_mistakes.html",
)
# Scripts that are not ours (their strings are not icon names) or that hold
# only lesson content. Their `ti-<name>` uses are still read.
CONTENT_ONLY = {
    "assets/telegram-web-app.js", "course_v3_data/vendor/html2canvas.min.js",
    "hsk-words.js", "course_v3_data/hsk30-words.js", "course_v3_data/memo.js",
    # Scene places draw their own inline SVG icons; "cup", "tree"... are its keys, not Tabler names.
    "assets/characters/hsk-scene-settings.js",
    # Mascot SVG attributes and pose IDs ("transform", "point") are not dynamic icon names.
    "assets/characters/hsk-character-motion.js",
    "assets/characters/hsk-character-pack.js",
    # Moments draw inline SVG only; "point" is a Panda pose, "wheel" a DOM event, "salt" a storage key.
    "course_v3_data/course-moments.js",
    # Friends draws the icons the font lacks as inline SVG; "code" and "search" are its actions.
    "course_v3_data/course-friends.js",
    # Trenirovka draws its signs as inline SVG; "mist" is the card of mistakes.
    "course_v3_data/course-training.js",
    # Its one icon is the speaker's class; "blocks" is a kind of card.
    "assets/characters/hsk-writing-card.js",
    # The streak journey draws inline SVG only; "share" and "calendar" are its buttons and lines.
    "course_v3_data/course-streak.js",
    # The reminder asks draw inline SVG only; "point" is a Panda pose.
    "course_v3_data/iphone-pwa-optin.js",
    # Lenta draws its own inline SVG icons; "star", "wheel"... are its keys and events.
    "course_v3_data/course-stories.js",
}
SCRIPT_REF = re.compile(r"""["'(=](/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.js)""")
ICON_CLASS = re.compile(r"\bti-([a-z0-9]+(?:-[a-z0-9]+)*)")
QUOTED = re.compile(r"""["']([a-z0-9]+(?:-[a-z0-9]+)*)["']""")
RULE = re.compile(r'\.ti-([a-z0-9-]+):before\{content:"\\([0-9a-f]+)"\}')
FONT_TOKEN = re.compile(re.escape(FONT_URL) + r"\?v=([0-9a-f]{12})")
RANGE = re.compile(r"unicode-range:([^;}]+)")


def learner_sources() -> list[Path]:
    """The PWA pages and every local script they or the PWA response load."""
    todo = [STATIC / page for page in PAGES]
    # The PWA response adds scripts of its own (inline Pro, install guide...).
    for url in SCRIPT_REF.findall((ROOT / "app/api/pwa_auth.py").read_text(encoding="utf-8")):
        todo.append(STATIC / url.lstrip("/"))
    seen: set[Path] = set()
    while todo:
        path = todo.pop()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        for url in SCRIPT_REF.findall(path.read_text(encoding="utf-8", errors="ignore")):
            todo.append(STATIC / url.lstrip("/"))
    return sorted(seen)


def used_icons(names: set[str]) -> tuple[dict[str, set[str]], set[str]]:
    """(icon -> files using `ti-<icon>`, quoted Tabler names in our own scripts)."""
    classes: dict[str, set[str]] = {}
    quoted: set[str] = set()
    for path in learner_sources():
        text = path.read_text(encoding="utf-8", errors="ignore")
        relative = path.relative_to(STATIC).as_posix()
        for name in ICON_CLASS.findall(text):
            if name in names:
                classes.setdefault(name, set()).add(relative)
        if relative not in CONTENT_ONLY:
            quoted.update(name for name in QUOTED.findall(text) if name in names)
    return classes, quoted


def git_blob(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def codepoints(ranges: str) -> set[int]:
    out: set[int] = set()
    for part in ranges.split(","):
        start, _, end = part.strip().removeprefix("U+").partition("-")
        out.update(range(int(start, 16), int(end or start, 16) + 1))
    return out


def unicode_range(points: set[int]) -> str:
    spans, ordered = [], sorted(points)
    start = prev = ordered[0]
    for point in ordered[1:] + [None]:
        if point is not None and point == prev + 1:
            prev = point
            continue
        spans.append(f"U+{start:x}" if start == prev else f"U+{start:x}-{prev:x}")
        if point is not None:
            start = prev = point
    return ",".join(spans)


DRAW_BOTH = """async ([source, subset, points]) => {
  const add = async (family, b64) => {
    const face = new FontFace(family, Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer);
    await face.load(); document.fonts.add(face); };
  await add('source', source); await add('subset', subset);
  const draw = (family, text) => {
    const canvas = document.createElement('canvas'); canvas.width = 240; canvas.height = 200;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, 240, 200); ctx.fillStyle = '#000';
    ctx.font = '100px ' + family; ctx.fillText(text, 40, 140);
    return [ctx.getImageData(0, 0, 240, 200).data, ctx.measureText(text).width]; };
  return points.map(point => {
    const text = String.fromCodePoint(point);
    const [a, aw] = draw('source', text), [b, bw] = draw('subset', text);
    let differ = 0;
    for (let i = 0; i < a.length; i += 4) if (a[i] !== b[i]) differ++;
    return [point, differ, aw, bw]; }); }"""


def rendering_differences(source: bytes, subset_font: bytes, points: set[int]) -> list[str]:
    """Draw each kept code point with both fonts in Chromium and WebKit; list any difference."""
    import base64
    from playwright.sync_api import sync_playwright

    args = [base64.b64encode(source).decode(), base64.b64encode(subset_font).decode(), sorted(points)]
    problems = []
    with sync_playwright() as playwright:
        for engine in ("chromium", "webkit"):
            browser = getattr(playwright, engine).launch()
            try:
                page = browser.new_page()
                page.set_content("<!doctype html><title>icons</title>")
                for point, differ, width, subset_width in page.evaluate(DRAW_BOTH, args):
                    if differ or width != subset_width:
                        problems.append(f"{engine} U+{point:x}: {differ} pixels differ, "
                                        f"width {width} vs {subset_width}")
            finally:
                browser.close()
    return problems


def build(source_dir: Path) -> None:
    from fontTools import subset
    from fontTools.ttLib import TTFont

    files = {}
    for name, digest in SOURCE_SHA256.items():
        data = (source_dir / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"{name}: not the pinned Tabler {TABLER_VERSION} file ({CDN})")
        files[name] = data
    css = files["tabler-icons.min.css"].decode("utf-8")
    rules = dict(RULE.findall(css))
    classes, quoted = used_icons(set(rules))
    keep = set(classes) | quoted
    points = {int(rules[name], 16) for name in keep}

    font = TTFont(io.BytesIO(files["tabler-icons.woff2"]), lazy=True)
    # GSUB holds only name ligatures; the CSS draws every icon by code point.
    # Dropped unread: fontTools cannot parse this font's GSUB.
    del font["GSUB"]
    # The font's few text characters (0-9, _, a-z) stay too, so text inside a
    # `.ti` element draws as before and never reaches the fallback font.
    points |= {point for point in font.getBestCmap() if point < 0xE000}
    icons = sorted(int(value, 16) for value in rules.values())
    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = []
    options.name_IDs = ["*"]  # keep the copyright and licence records
    options.notdef_outline = True
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=points)
    subsetter.subset(font)
    # The source's head flag bit 1 says each glyph's left side bearing equals
    # its xMin, but its hmtx says 0, and browsers draw the outline where it
    # is. On save, fontTools would clear that flag, and browsers would then
    # shift each icon left by its xMin. Setting each bearing to its xMin
    # keeps the flag true, so every icon draws where the source draws it.
    glyf, hmtx = font["glyf"], font["hmtx"]
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.numberOfContours:
            glyph.recalcBounds(glyf)
            hmtx[name] = (hmtx[name][0], glyph.xMin)
    out = io.BytesIO()
    font.flavor = "woff2"
    font.save(out)
    data = out.getvalue()
    problems = rendering_differences(files["tabler-icons.woff2"], data, points)
    if problems:
        raise SystemExit("the subset does not draw like the source:\n" + "\n".join(problems))
    OUT_FONT.write_bytes(data)

    header, _, body = css.partition("*/")
    face = re.search(r"@font-face\{[^}]*\}", body)
    if not face or not body[face.end():].startswith(".ti{"):
        raise SystemExit("the Tabler stylesheet layout changed")
    rest = re.sub(r"/\*# sourceMappingURL=[^*]*\*/", "", body[face.end():]).replace(
        'font-family:"tabler-icons" !important',
        f'font-family:"{SUBSET_FAMILY}","tabler-icons" !important', 1)
    OUT_CSS.write_text(
        f"/* Tabler Icons {TABLER_VERSION} (MIT, https://tabler.io), subset for the learner PWA.\n"
        f" * Generated by scripts/build_pwa_icon_subset.py; do not edit. {len(keep)} icons.\n"
        " * An icon outside the subset falls back to the full cdnjs font, which covers\n"
        " * only the icon code points, so other text never downloads it. */\n"
        f'@font-face{{font-family:"{SUBSET_FAMILY}";font-style:normal;font-weight:400;font-display:block;'
        f'src:url("{FONT_URL}?v={git_blob(data)[:12]}") format("woff2");'
        f"unicode-range:{unicode_range(points)}}}\n"
        '@font-face{font-family:"tabler-icons";font-style:normal;font-weight:400;font-display:block;'
        f'src:url("{CDN}/fonts/tabler-icons.woff2?v{TABLER_VERSION}") format("woff2");'
        f"unicode-range:U+{icons[0]:x}-{icons[-1]:x}}}\n"
        + rest.strip() + "\n",
        encoding="utf-8")
    print(f"{len(keep)} icons ({len(classes)} as ti- classes), font {len(data)} bytes")
    print(f"css blob {git_blob(OUT_CSS.read_bytes())[:12]}")


def check() -> list[str]:
    css = OUT_CSS.read_text(encoding="utf-8")
    rules = dict(RULE.findall(css))
    problems = []
    token = FONT_TOKEN.search(css)
    if not token or token.group(1) != git_blob(OUT_FONT.read_bytes())[:12]:
        problems.append(f"{OUT_CSS.name}: the font URL token does not match {OUT_FONT.name}; rebuild")
    ranges = RANGE.search(css)
    held = codepoints(ranges.group(1)) if ranges else set()
    classes, _ = used_icons(set(rules))
    for name, files in sorted(classes.items()):
        if int(rules[name], 16) not in held:
            problems.append(f"ti-{name} ({', '.join(sorted(files))}) is not in the PWA icon subset; "
                            "rebuild with scripts/build_pwa_icon_subset.py")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-dir", type=Path, help="folder with the pinned Tabler files")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        problems = check()
        for problem in problems:
            print(problem, file=sys.stderr)
        if not problems:
            print("PWA icon subset holds every learner ti- icon")
        return 1 if problems else 0
    build(args.source_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
