"""Source contracts of the wide course screen (course-landscape.js).

Browser behaviour: tests/e2e/test_course_landscape_web.py.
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
        for text in (HTML, CSS):
            for path, token in re.findall(r'/((?:assets/landscape|course_v3_data)/(?:course-landscape\.\w+|[a-z-]+\.(?:svg|woff2)))\?v=([\w-]+)', text):
                if "landscape" not in path:
                    continue
                seen.add(Path(path).name)
                self.assertTrue(token.endswith("-" + git_blob_sha1((STATIC / path).read_bytes())[:12]), f"{path} changed: refresh its ?v=")
        painted = {f"{scene}-{look}.svg" for scene in paintings.SCENES for look in paintings.PAL}
        self.assertEqual(seen, painted | {"course-landscape.css", "course-landscape.js", "hsk-brush-titles.woff2"})
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        for name in ("course-landscape.js", "course-landscape.css"):
            self.assertIn(f'"{name}": ', main)
        route = main.split('@app.get("/assets/landscape/{filename}")', 1)[1].split("@app.get(", 1)[0]
        pattern = re.search(r'fullmatch\(r"([^"]+)"', route).group(1)
        self.assertTrue(all(re.fullmatch(pattern, name) for name in painted))
        self.assertIsNone(re.fullmatch(pattern, "../main.py"))
        self.assertIn('"hsk-brush-titles.woff2"', route)

    def test_a_phone_pays_nothing(self):
        """Every rule waits for a wide window, and only the wide script asks for the files."""
        depth, outside = 0, []
        for line in re.sub(r"/\*.*?\*/", "", CSS, flags=re.S).splitlines():
            if depth == 0 and line.strip() and not line.startswith(("@media (min-width:900px)", "@font-face")):
                outside.append(line)
            depth += line.count("{") - line.count("}")
        self.assertEqual((depth, outside), (0, []))
        self.assertEqual(HTML.count("course-landscape.css"), 1)
        loader = next(line for line in HTML.splitlines() if "course-landscape.css" in line)
        self.assertIn('matchMedia("(min-width:900px)")', loader)
        self.assertNotRegex(HTML, r'<(?:link|script)[^>]+course-landscape')

    def test_one_screen_for_both_hosts(self):
        for source in (JS, CSS):
            self.assertNotRegex(source, r"PWA_COURSE_HOST|/iphone-pwa|hsk-pwa-browser|Telegram\.WebApp|initData")

    def test_every_visible_word_comes_from_the_catalog(self):
        words = {match for match in re.findall(r'msg\("([^"]+)"', JS)}
        self.assertTrue(words)
        for locale in ("uz", "ru", "tj"):
            messages = json.loads((ROOT / f"localization/ui/{locale}/course.json").read_text(encoding="utf-8"))["messages"]
            for key in words:
                with self.subTest(locale=locale, key=key):
                    self.assertTrue(messages.get(key))


if __name__ == "__main__":
    unittest.main()
