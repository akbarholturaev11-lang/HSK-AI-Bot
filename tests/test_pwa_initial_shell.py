"""Regression: one canonical static PWA first paint, never a second injected shell.

The authenticated /iphone-pwa/course route owns the cookie gate. This test
covers the pure HTML renderer; browser-level identity checks live elsewhere.
"""
import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

from starlette.requests import Request
from app.api.pwa_auth import _pwa_character_scripts_after_shell, _pwa_inline_html


def _version(url):
    return hashlib.sha256(Path("app/static" + url).read_bytes()).hexdigest()[:12]


def request(path="/iphone-pwa/course", etag=None):
    headers = [] if not etag else [(b"if-none-match", etag.encode("ascii"))]
    return Request({"type": "http", "method": "GET", "path": path,
                    "query_string": b"", "headers": headers})


class PwaInitialShellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canonical = Path("app/static/course-v3.html").read_bytes()
        cls.digest = hashlib.sha256(cls.canonical).hexdigest()

    @classmethod
    def tearDownClass(cls):
        assert hashlib.sha256(Path("app/static/course-v3.html").read_bytes()).hexdigest() == cls.digest

    def test_canonical_shell_is_static_and_does_not_claim_access(self):
        source = self.canonical
        self.assertIn(b'class="pwa-initial-shell"', source)
        # The course shell has the real screen's parts (owner, 2026-11-30):
        # header, plan card, foundation card, lesson bar and path.
        for part in (b'class="pcs-head"', b'class="pcs-plan"', b'pcs-found', b'pcs-uban', b'class="pcs-path"'):
            self.assertIn(part, source)
        self.assertNotIn(b'class="pwa-first-logo"', source)
        self.assertIn(b'PWA_PREBOOT_TAB', source)
        self.assertIn(b'/assets/telegram-web-app.js', source)
        self.assertIn(b'var tg=PWA_COURSE_HOST?null:window.Telegram', source)
        self.assertNotIn(b'hsk-pwa-boot-shell', source)
        shell = source.split(b'<div class="scr on" id="s-course">', 1)[1].split(
            b'<div class="scr" id="s-mashq">', 1
        )[0]
        for private in (b'"is_paid":true', b"localStorage", b"data-lesson", b'"user_id"'):
            self.assertNotIn(private, shell)

    def test_pwa_document_preserves_one_shell_and_private_etag(self):
        path = "app/static/course-v3.html"
        first = _pwa_inline_html(request(), path, {"X-Frame-Options": "DENY"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.headers["Cache-Control"], "private, no-cache")
        self.assertEqual(first.headers["X-Frame-Options"], "DENY")
        self.assertEqual(first.body.count(b'class="pwa-initial-shell"'),
                         self.canonical.count(b'class="pwa-initial-shell"'))
        self.assertNotIn(b"hsk-pwa-boot-shell", first.body)
        self.assertEqual(first.body.count(b'id="hsk-pwa-progressive-sections"'), 1)
        self.assertIn(b".hsk-pwa-section-loading", first.body)
        self.assertIn(b".hsk-pwa-profile-accuracy-loading", first.body)
        self.assertIn(b"prefers-reduced-motion:reduce", first.body)
        self.assertNotIn(b'<script src="/assets/telegram-web-app.js?v=20261019-1"></script>', first.body)
        self.assertIn(b"iphone-pwa-inline-pro.js", first.body)
        second = _pwa_inline_html(request(etag=first.headers["ETag"]), path, {})
        self.assertEqual(second.status_code, 304)
        self.assertEqual(second.headers["ETag"], first.headers["ETag"])

    def test_only_the_course_gets_the_content_versioned_install_guide(self):
        # Existing accounts open the course directly; the guide module decides
        # iOS/browser-mode/once-per-tab itself and lazy-loads its catalog/CSS.
        body = _pwa_inline_html(request(), "app/static/course-v3.html", {}).body
        tag = (
            '<script defer src="/course_v3_data/li-onboarding-install.js?v={}" '
            'data-hsk-install-launch="course" '
            'data-i18n="/course_v3_data/hsk-li-onboarding-i18n.js?v={}" '
            'data-css="/course_v3_data/li-onboarding-install.css?v={}"></script>'
        ).format(*(_version(url) for url in (
            "/course_v3_data/li-onboarding-install.js",
            "/course_v3_data/hsk-li-onboarding-i18n.js",
            "/course_v3_data/li-onboarding-install.css",
        ))).encode()
        # Follow-up modules retain their exact tags in a parser-time guard;
        # a failed main runtime must not initialize their dependent UI.
        wire_tag = json.dumps(tag.decode(), ensure_ascii=True).replace("</", "<\\/").encode()
        self.assertEqual(body.count(wire_tag), 1)
        self.assertLess(body.index(wire_tag), body.index(b"</body>"))
        self.assertNotIn(b"li-onboarding-install", self.canonical)
        for name in ("course_v3_recognition.html", "course_v3_memorize.html"):
            with self.subTest(page=name):
                frame = _pwa_inline_html(request(), "app/static/" + name, {}).body
                self.assertNotIn(b"data-hsk-install-launch", frame)

    def test_other_pages_do_not_receive_course_shell(self):
        with tempfile.NamedTemporaryFile(suffix=".html") as file:
            Path(file.name).write_text("<html><body>Other screen</body></html>", encoding="utf-8")
            page = _pwa_inline_html(request("/iphone-pwa/practice/test"), file.name, {})
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"Other screen", page.body)
            self.assertNotIn(b"pwa-initial-shell", page.body)
            self.assertNotIn(b"hsk-pwa-progressive-sections", page.body)

    def test_inline_checkout_pins_one_canonical_label_catalog_before_its_module(self):
        url = "/course_v3_data/hsk-miniapp-i18n.js"
        expected = (url + "?v=pwa-subscription-" + _version(url)).encode()
        for existing in ("", '<script src="' + url + '?v=old-cached-catalog"></script>'):
            with self.subTest(existing=bool(existing)), tempfile.NamedTemporaryFile(suffix=".html") as file:
                Path(file.name).write_text('<html><body>' + existing + '</body></html>')
                body = _pwa_inline_html(request(), file.name, {}).body
                self.assertEqual(body.count(url.encode()), 1)
                self.assertIn(expected, body)
                self.assertNotIn(b"old-cached-catalog", body)
                self.assertLess(body.index(expected), body.index(b"iphone-pwa-inline-pro.js"))

    def test_character_scripts_leave_the_pwa_head_and_still_run_before_every_caller(self):
        # Task 2.9 (design decision 13): no longer parser-blocking before the
        # shell; same URLs and order, so NXT-011's DEBUG_ASSETS paths hold.
        tag = re.compile(rb'<script src="/assets/characters/hsk-[a-z-]+\.js\?v=[^"]*"></script>\n')
        canonical_head = self.canonical.split(b"</head>", 1)[0]
        block = b"".join(tag.findall(canonical_head))
        self.assertEqual(block.count(b"<script"), 4)
        self.assertIn(block, canonical_head, "Telegram keeps today's order")
        body = _pwa_inline_html(request(), "app/static/course-v3.html", {}).body
        self.assertEqual(tag.findall(body.split(b"</head>", 1)[0]), [])
        self.assertEqual(body.count(block), 1)
        place = body.index(block)
        self.assertEqual(body.index(b'<script src="/voice-live.js?v='), place + len(block))
        self.assertLess(body.index(b'class="pwa-initial-shell"'), place)
        self.assertLess(body.index(b"</nav>"), place)
        before = body[:place]
        # No inline code before the new place calls them...
        self.assertIsNone(re.search(rb"HSKCharacter|HSKStudyPreparing|HSKLessonPresentation", before))
        # ...and neither does any classic (not deferred) script file before it.
        for src in re.findall(rb'<script (?![^>]*\b(?:defer|async)\b)[^>]*src="([^"?]+)', before):
            with self.subTest(script=src):
                code = Path("app/static" + src.decode()).read_bytes()
                self.assertIsNone(re.search(rb"HSKCharacter|HSKStudyPreparing|HSKLessonPresentation", code))

    def test_character_scripts_keep_todays_order_when_the_markup_is_not_the_expected_one(self):
        source = self.canonical
        cases = {
            "no anchor": source.replace(b'<script src="/voice-live.js?v=', b'<script src="/voice.js?v='),
            "a head caller": source.replace(b"</head>", b"<script>HSKCharacters.render()</script></head>", 1),
            "a missing script": re.sub(rb'<script src="/assets/characters/hsk-study-preparing\.js[^\n]*\n', b"", source),
        }
        for name, changed in cases.items():
            with self.subTest(case=name), self.assertLogs("app.api.pwa_auth", "WARNING") as logs:
                self.assertEqual(_pwa_character_scripts_after_shell(changed), changed)
                self.assertIn("pwa_character_scripts_tag_changed", logs.output[0])

    def test_both_web_hosts_draw_icons_from_the_app_subset(self):
        # Task 2.14, NXT-019: the course and the five practice pages, Telegram and PWA.
        cdn = b"https://cdnjs.cloudflare.com/ajax/libs/tabler-icons/3.30.0/tabler-icons.min.css"
        subset = re.compile(rb"/course_v3_data/hsk-pwa-icons\.css\?v=\d{8}-([0-9a-f]{12})")
        css = Path("app/static/course_v3_data/hsk-pwa-icons.css").read_bytes()
        digest = hashlib.sha1(b"blob " + str(len(css)).encode() + b"\0" + css).hexdigest()[:12]
        for name in ("course-v3.html", "course_v3_test.html", "course_v3_memorize.html",
                     "course_v3_pronunciation.html", "course_v3_recognition.html", "course_v3_mistakes.html"):
            with self.subTest(page=name):
                shared = Path("app/static", name).read_bytes()
                self.assertNotIn(cdn, shared, "Telegram draws the same icon subset")
                self.assertEqual([m.group(1).decode() for m in subset.finditer(shared)], [digest])
                body = _pwa_inline_html(request(), "app/static/" + name, {}).body
                self.assertNotIn(cdn, body)
                self.assertEqual([m.group(1).decode() for m in subset.finditer(body)], [digest])

    def test_icon_subset_holds_every_learner_icon_and_keeps_every_tabler_rule(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("build_pwa_icon_subset",
                                                      "scripts/build_pwa_icon_subset.py")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        self.assertEqual(builder.check(), [])
        css = Path("app/static/course_v3_data/hsk-pwa-icons.css").read_text(encoding="utf-8")
        self.assertEqual(len(builder.RULE.findall(css)), 5918, "same .ti-* rules as Tabler 3.30.0")
        self.assertIn('font-family:"tabler-icons-pwa","tabler-icons" !important', css)
        self.assertEqual(css.count("font-display:block"), 2)
        self.assertIn("https://cdnjs.cloudflare.com/ajax/libs/tabler-icons/3.30.0/fonts/tabler-icons.woff2", css)
        self.assertLess(Path("app/static/course_v3_data/hsk-pwa-icons.woff2").stat().st_size, 60_000)

    def test_inline_response_never_modifies_shared_file(self):
        _pwa_inline_html(request(), "app/static/course-v3.html", {})
        self.assertEqual(Path("app/static/course-v3.html").read_bytes(), self.canonical)

    def test_inline_pro_immutable_urls_match_current_asset_bytes(self):
        body = _pwa_inline_html(request(), "app/static/course-v3.html", {}).body.decode()
        for name in ("iphone-pwa-inline-pro.js", "iphone-pwa-inline-pro.css", "iphone-pwa-inline-pro-bridge.js", "hsk-subscription-presentation.js"):
            with self.subTest(asset=name):
                raw = Path("app/static/course_v3_data", name).read_bytes()
                digest = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()[:12]
                self.assertRegex(body, re.escape(name) + r"\?v=\d{8}-" + digest)


if __name__ == "__main__":
    unittest.main()
