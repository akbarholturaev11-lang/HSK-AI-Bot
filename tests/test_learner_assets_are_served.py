"""Every script, style and picture a learner page names is really given out by the server.

The routes serve only listed names, and the browser tests answer from the folder
themselves, so a file left out of the list is seen only in production (hsk-cues.js, 2026-12-23).
"""
import asyncio
import re
import unittest
from pathlib import Path

import app.main as main

STATIC = Path(__file__).resolve().parents[1] / "app/static"
NAMED = re.compile(r"""["'(]/(course_v3_data|assets/characters)/([\w.-]+\.(?:js|css|json|woff2|svg|webp|png))(?=[?"')])""")
ROUTES = {"course_v3_data": "/course_v3_data/{filename}", "assets/characters": "/assets/characters/{filename}"}


def named():
    """(folder, file) -> the first page or script that asks for it."""
    found = {}
    for source in sorted(STATIC.glob("*.html")) + sorted(STATIC.glob("course_v3_data/*.js")) \
            + sorted(STATIC.glob("assets/characters/*.js")):
        for folder, name in NAMED.findall(source.read_text(encoding="utf-8")):
            found.setdefault((folder, name), source.name)
    return found


class LearnerAssetsAreServedTests(unittest.TestCase):
    def test_every_named_file_exists_and_has_its_route(self):
        fixed = {route.path for route in main.app.routes}
        handlers = {route.path: route.endpoint for route in main.app.routes if route.path in ROUTES.values()}
        files = named()
        self.assertIn(("course_v3_data", "hsk-cues.js"), files)
        self.assertGreater(len(files), 40)
        for (folder, name), source in files.items():
            with self.subTest(file=name, asked_by=source):
                self.assertTrue((STATIC / folder / name).is_file())
                if f"/{folder}/{name}" in fixed:
                    continue
                answer = asyncio.run(handlers[ROUTES[folder]](name))
                self.assertEqual(answer.status_code, 200)


if __name__ == "__main__":
    unittest.main()
