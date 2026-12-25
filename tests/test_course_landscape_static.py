"""Source contracts of the wide screens: the course landscape and the course-wide-* files.

Browser behaviour: tests/e2e/test_course_landscape_web.py, tests/e2e/test_wide_screens_web.py.
Run: python -m unittest tests.test_course_landscape_static
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

from scripts import build_course_landscapes as paintings
from scripts.i18n_baseline_guard import git_blob_sha1

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app/static"
HTML = (STATIC / "course-v3.html").read_text(encoding="utf-8")
JS = (STATIC / "course_v3_data/course-landscape.js").read_text(encoding="utf-8")
CSS = (STATIC / "course_v3_data/course-landscape.css").read_text(encoding="utf-8")
WIDE = {path.name: path.read_text(encoding="utf-8") for path in sorted((STATIC / "course_v3_data").glob("course-wide-*"))}
SHEETS = {"course-landscape.css": CSS, **{name: text for name, text in WIDE.items() if name.endswith(".css")}}
SCRIPTS = {"course-landscape.js": JS, **{name: text for name, text in WIDE.items() if name.endswith(".js")}}
# The page that asks for each file; the course page asks from a script, the others with a media query.
ENTRY = {"course_v3_li_onboarding.html", "course_v3_onboarding.html", "iphone-pwa-login.html"}
PRACTICE = {"course_v3_recognition.html", "course_v3_pronunciation.html", "course_v3_memorize.html", "course_v3_test.html",
            "course_v3_mistakes.html", "hsk-lugat.html", "hsk-gaplar.html"}
LINKED = {"course-wide-entry.css": ENTRY, "course-wide-practice.css": PRACTICE, "course-wide-voice.css": {"iphone-pwa-voice.html"}}
PAGES = {name: (STATIC / name).read_text(encoding="utf-8") for name in ENTRY | PRACTICE | {"iphone-pwa-voice.html"}}


class CourseLandscapeTests(unittest.TestCase):
    def test_paintings_and_title_font_match_their_builders(self):
        for script in ("build_course_landscapes.py", "build_course_title_font.py"):
            with self.subTest(script=script):
                run = subprocess.run([sys.executable, f"scripts/{script}", "--check"], cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("SIL OPEN FONT LICENSE", (STATIC / "assets/landscape/OFL-MaShanZheng.txt").read_text(encoding="utf-8"))

    def test_the_parts_stand_where_the_road_is_painted(self):
        roads = JS.split("ROADS = {", 1)[1].split("}, SCENES", 1)[0]
        found = {name: [tuple(point) for point in json.loads(points)] for name, points in re.findall(r"(\w+): (\[\[.*?\]\])", roads)}
        self.assertEqual(found, paintings.NODES)

    def test_every_asset_is_content_addressed_and_served(self):
        seen = set()
        for text in (HTML, *SHEETS.values(), *PAGES.values()):
            for path, token in re.findall(r'/((?:assets/landscape/[a-z-]+\.(?:svg|woff2)|course_v3_data/course-(?:landscape|wide-[a-z]+)\.(?:css|js)))(?:\?v=([\w-]+))?', text):
                seen.add(Path(path).name)
                self.assertTrue(token.endswith("-" + git_blob_sha1((STATIC / path).read_bytes())[:12]), f"{path} changed: refresh its ?v=")
        painted = {f"{scene}-{look}.svg" for scene in paintings.SCENES for look in paintings.PAL}
        self.assertEqual(seen, painted | set(SHEETS) | set(SCRIPTS) | {"hsk-brush-titles.woff2"})
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        for name in (*SHEETS, *SCRIPTS):
            self.assertIn(f'"{name}": ', main)
        route = main.split('@app.get("/assets/landscape/{filename}")', 1)[1].split("@app.get(", 1)[0]
        pattern = re.search(r'fullmatch\(r"([^"]+)"', route).group(1)
        self.assertTrue(all(re.fullmatch(pattern, name) for name in painted))
        self.assertIsNone(re.fullmatch(pattern, "../main.py"))
        self.assertIn('"hsk-brush-titles.woff2"', route)

    def test_a_phone_keeps_its_own_look(self):
        """Every rule waits for a wide window, and only the wide script asks for the course's files."""
        for name, css in SHEETS.items():
            depth, outside = 0, []
            for line in re.sub(r"/\*.*?\*/", "", css, flags=re.S).splitlines():
                if depth == 0 and line.strip() and not re.match(r"@media \(min-width:(?:900|1600)px\)|@font-face", line):
                    outside.append(line)
                depth += line.count("{") - line.count("}")
            with self.subTest(sheet=name):
                self.assertEqual((depth, outside), (0, []))
        self.assertEqual(HTML.count("course-landscape.css"), 1)
        loader = next(line for line in HTML.splitlines() if "course-landscape.css" in line)
        self.assertIn('matchMedia("(min-width:900px)")', loader)
        self.assertEqual(set(re.findall(r"course-(?:landscape|wide-\w+)\.\w+", loader)), (set(SHEETS) | set(SCRIPTS)) - set(LINKED) - {"course-wide-entry.js"})
        self.assertNotRegex(HTML, r'<(?:link|script)[^>]+course-(?:landscape|wide)')
        for sheet, pages in LINKED.items():
            self.assertEqual({name for name, text in PAGES.items() if sheet in text}, pages)
            for page in pages:
                with self.subTest(page=page):
                    self.assertRegex(PAGES[page], rf'<link rel="?stylesheet"? media="\(min-width:900px\)[^"]*" href="/course_v3_data/{sheet}\?v=')

    def test_one_screen_for_both_hosts(self):
        for name, source in {**SHEETS, **SCRIPTS}.items():
            with self.subTest(file=name):
                self.assertNotRegex(re.sub(r"/\*.*?\*/", "", source, flags=re.S), r"PWA_COURSE_HOST|/iphone-pwa|hsk-pwa-browser|Telegram\.WebApp|initData")

    def test_every_visible_word_comes_from_the_catalog(self):
        words = {match for match in re.findall(r'msg\("([^"]+)"', JS)}
        self.assertTrue(words)
        for name, source in {**SHEETS, **WIDE}.items():
            code = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
            for text in re.findall(r'content:"([^"]*)"', code):
                self.assertEqual(text, "", f"{name} paints a word that no catalog holds")
        for locale in ("uz", "ru", "tj"):
            messages = json.loads((ROOT / f"localization/ui/{locale}/course.json").read_text(encoding="utf-8"))["messages"]
            for key in words:
                with self.subTest(locale=locale, key=key):
                    self.assertTrue(messages.get(key))


if __name__ == "__main__":
    unittest.main()
