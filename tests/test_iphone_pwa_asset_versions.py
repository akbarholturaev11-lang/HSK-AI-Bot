"""The learner PWA worker serves `?v=` assets Cache First.

A PWA asset whose bytes change while its `?v=` token stays the same would be
served stale from the worker cache indefinitely. Every reference to an
`iphone-pwa-*` asset must therefore carry its own content hash.
Run: python -m unittest tests.test_iphone_pwa_asset_versions
"""
import ast
import re
import unittest
from pathlib import Path

from scripts.i18n_baseline_guard import git_blob_sha1

STATIC = Path("app/static")


class IphonePwaAssetVersionTests(unittest.TestCase):
    def test_every_pwa_asset_reference_is_content_addressed(self):
        assets = sorted(p for p in (STATIC / "course_v3_data").glob("iphone-pwa-*")
                        if p.suffix in {".js", ".css"})
        assets += [STATIC / name for name in (
            "course_v3_data/hsk-diagnostics.js", "course_v3_data/li-onboarding-runtime.js", "voice-live.js",
            # Shared lesson moments must also refresh in installed PWA caches.
            "course_v3_data/course-moments.js",
            # Lazy Learning Loop scene art: the worker caches it by ?v= too.
            "assets/characters/hsk-scene-settings.js",
            # The shared card shell, on the course and the practice pages.
            "assets/characters/hsk-lesson-shell.css", "assets/characters/hsk-lesson-shell.js",
            "assets/characters/hsk-lesson-rhythm.js",
            "assets/characters/hsk-panda-scenes.js", "assets/characters/hsk-practice-coach.js",
            "assets/characters/hsk-panda-results.js", "assets/characters/hsk-result.js",
            "assets/characters/hsk-writing-card.css", "assets/characters/hsk-writing-card.js")]
        self.assertTrue(assets)
        pages = {page: page.read_text(encoding="utf-8") for page in STATIC.rglob("*.html")}
        for asset in assets:
            rel = asset.relative_to(STATIC).as_posix()
            digest = git_blob_sha1(asset.read_bytes())[:12]
            pattern = re.compile(r'["\']/?' + re.escape(rel) + r'(\?v=[A-Za-z0-9_.\-]+)?["\']')
            for page, text in pages.items():
                for match in pattern.finditer(text):
                    with self.subTest(asset=rel, page=page.name):
                        token = match.group(1) or ""
                        self.assertTrue(token.endswith("-" + digest),
                                        f"{rel} changed: refresh ?v= to <date>-{digest}")

    def test_canonical_panda_pack_uses_one_version_across_course_and_pro_entry_points(self):
        rel = "assets/characters/hsk-character-pack.js"
        digest = git_blob_sha1((STATIC / rel).read_bytes())[:12]
        explicit_pages = [
            "course-v3.html", "character-lab.html", "course_v3_onboarding.html",
            "course_v3_li_onboarding.html",
            *("course_v3_" + practice + ".html" for practice in (
                "test", "mistakes", "pronunciation", "recognition", "memorize"
            )),
        ]
        for name in explicit_pages:
            with self.subTest(page=name):
                html = (STATIC / name).read_text()
                match = re.search(re.escape(rel) + r'\?v=([a-zA-Z0-9_.-]+)', html)
                self.assertIsNotNone(match)
                self.assertTrue(match.group(1).endswith("-" + digest))

    def test_pro_assets_use_identical_bytes_in_shared_and_pwa_checkout(self):
        course = (STATIC / "course-v3.html").read_text()
        response = Path("app/api/pwa_auth.py").read_text()
        for directory, stem in (("assets/characters", "hsk-pro-panda"),
                                ("course_v3_data", "iphone-pwa-inline-pro")):
            for extension in ("css", "js"):
                rel = f"{directory}/{stem}.{extension}"
                digest = git_blob_sha1((STATIC / rel).read_bytes())[:12]
                pattern = re.escape(rel) + r"\?v=([a-zA-Z0-9_.-]+)"
                with self.subTest(asset=rel):
                    raw = re.findall(pattern, course)
                    self.assertEqual(raw, re.findall(pattern, response))
                    self.assertEqual(len(raw), 1)
                    self.assertTrue(raw[0].endswith("-" + digest))

    def test_every_pwa_asset_is_served_by_the_app_route(self):
        # Inspect the route's actual allowlist, including dict.fromkeys. The
        # old grep-based check misclassified bundled JS files as unserved.
        tree = ast.parse(Path("app/main.py").read_text(encoding="utf-8"))
        route = next(
            n for n in tree.body
            if isinstance(n, ast.AsyncFunctionDef) and n.name == "course_v3_data_file"
        )
        mapping = next(
            n.value for n in route.body if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "public_assets" for t in n.targets)
        )
        self.assertIsInstance(mapping, ast.Dict)
        allowed = {}
        for key, value in zip(mapping.keys, mapping.values):
            if key is not None:
                allowed[ast.literal_eval(key)] = ast.literal_eval(value)
                continue
            # The only supported unpack form is dict.fromkeys(tuple, MIME).
            self.assertIsInstance(value, ast.Call)
            self.assertIsInstance(value.func, ast.Attribute)
            self.assertIsInstance(value.func.value, ast.Name)
            self.assertEqual((value.func.value.id, value.func.attr), ("dict", "fromkeys"))
            keys, media_type = (ast.literal_eval(arg) for arg in value.args)
            allowed.update(dict.fromkeys(keys, media_type))
        for asset in sorted((STATIC / "course_v3_data").glob("iphone-pwa-*")) + [STATIC / "course_v3_data/hsk-diagnostics.js"]:
            if asset.suffix in {".js", ".css"}:
                with self.subTest(asset=asset.name):
                    self.assertEqual(
                        allowed.get(asset.name),
                        "application/javascript" if asset.suffix == ".js" else "text/css",
                    )

    def test_ios_launch_images_exist_for_every_declared_size(self):
        login = (STATIC / "iphone-pwa-login.html").read_text(encoding="utf-8")
        refs = re.findall(r'apple-touch-startup-image" media="[^"]+" href="/assets/startup/([^"]+)"', login)
        self.assertEqual(len(refs), 11)
        for name in refs:
            with self.subTest(image=name):
                self.assertTrue((STATIC / "assets/startup" / name).is_file())
                self.assertRegex(name, r"^hsk-startup-[0-9]{3,4}x[0-9]{4}\.png$")

    def test_worker_caches_only_versioned_same_origin_assets(self):
        worker = (STATIC / "iphone-pwa-sw.js").read_text(encoding="utf-8")
        self.assertIn('url.searchParams.has("v")', worker)
        self.assertIn("url.origin === self.location.origin", worker)
        self.assertIn('url.pathname.indexOf("/api/") !== 0', worker)
        self.assertIn('url.pathname.indexOf("/iphone-pwa") !== 0', worker)
        self.assertIn("return fetch(request);", worker)

    def test_diagnostic_pages_within_worker_warm_budget(self):
        worker = (STATIC / "iphone-pwa-sw.js").read_text(encoding="utf-8")
        cap = int(re.search(r"WARM_MAX_ASSETS_PER_PAGE = (\d+)", worker)[1])
        ref = re.compile(r"""["']((?:/|\.{1,2}/)?[\w./-]+\.(?:js|css)\?v=[\w.-]+)["']""")
        warm_pages = worker.split("var WARM_PAGES = [", 1)[1].split("];", 1)[0]
        self.assertNotIn('"/iphone-pwa/course', warm_pages, "course is already loaded before warming")
        for page in STATIC.glob("*.html"):
            html = page.read_text(encoding="utf-8")
            # 2026-12-06 (Learning Loop 3.3): course-v3.html is asserted above
            # to stay out of WARM_PAGES, so its asset count never reaches the
            # warm loop; the budget applies to the pages that are warmed.
            if "hsk-diagnostics.js" not in html or page.name == "course-v3.html":
                continue
            assets = {path for path in ref.findall(html) if not path.startswith("/iphone-pwa")}
            # The already-loaded course is not warmed. Checkout can gain
            # three inline assets in the authenticated response.
            self.assertLessEqual(len(assets) + (3 if page.name == "subscription.html" else 0), cap, page.name)


if __name__ == "__main__":
    unittest.main()
