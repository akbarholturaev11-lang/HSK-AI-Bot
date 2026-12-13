"""The cached runtime is exact public code; private HTML still revalidates."""
import gzip
import hashlib
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from starlette.datastructures import QueryParams

from app.api import pwa_auth


def request(query=""):
    return SimpleNamespace(headers={}, query_params=QueryParams(query))


class CourseRuntimeTests(unittest.IsolatedAsyncioTestCase):
    def tearDown(self):
        pwa_auth._PWA_RUNTIME_CACHE.clear()
        pwa_auth._PWA_INLINE_CACHE.clear()

    def test_exact_source_bytes_and_script_order_without_a_generated_copy(self):
        path = Path(pwa_auth._PWA_COURSE_HTML)
        original = path.read_bytes()
        block, script, version = pwa_auth._pwa_course_runtime()
        self.assertIn(block, original)
        self.assertEqual(block, b"<script>" + script + b"</script>")
        self.assertEqual(version, hashlib.sha256(script).hexdigest())
        after = pwa_auth._pwa_inline_html(request(), str(path), {})
        with patch.object(pwa_auth, "_pwa_course_runtime", return_value=None):
            pwa_auth._PWA_INLINE_CACHE.clear()
            before = pwa_auth._pwa_inline_html(request(), str(path), {})
        tag = (f'<script src="{pwa_auth._PWA_RUNTIME_URL}?v={version}" '
               'fetchpriority="low" '
               'onload="clearTimeout(window.hskCourseRuntimeTimer);window.hskCourseRuntimeBroken=false" '
               'onerror="clearTimeout(window.hskCourseRuntimeTimer);hskCourseRuntimeFailed()"></script>').encode()
        self.assertIn(tag, after.body)
        hint = (f'<link rel="preload" as="script" fetchpriority="low" '
                f'href="{pwa_auth._PWA_RUNTIME_URL}?v={version}">').encode()
        self.assertEqual(after.body.count(hint), 1)
        self.assertLess(after.body.index(hint), after.body.index(b'/audio/words/index.js'))
        markup = after.body.replace(hint, b"")
        self.assertEqual(markup.split(pwa_auth._PWA_RUNTIME_RECOVERY)[0], before.body.split(block)[0])
        # All non-script markup is identical. Exact script code is checked
        # above; browser tests verify its order and dependent-module recovery.
        strip = lambda body: re.sub(rb'<script\b[^>]*>.*?</script>', b'', body, flags=re.S)
        self.assertEqual(strip(markup), strip(before.body))
        self.assertEqual(after.headers["cache-control"], "private, no-cache")
        self.assertNotEqual(after.headers["etag"], before.headers["etag"])
        self.assertLess(len(gzip.compress(after.body)), len(gzip.compress(before.body)) * .25)
        self.assertEqual(path.read_bytes(), original, "shared Mini App source is untouched")

    async def test_only_the_exact_public_version_is_immutable_and_requires_no_session(self):
        def no_database():
            raise AssertionError("static code must never read a learner session")

        app = FastAPI()
        app.include_router(pwa_auth.create_pwa_auth_router(
            session_factory=no_database, settings_obj=SimpleNamespace()))
        _, script, version = pwa_auth._pwa_course_runtime()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://hsk.test") as client:
            asset = await client.get(pwa_auth._PWA_RUNTIME_URL, params={"v": version})
            self.assertEqual(asset.status_code, 200)
            self.assertEqual(asset.content, script)
            self.assertEqual(asset.headers["cache-control"], "public, max-age=31536000, immutable")
            self.assertEqual(asset.headers["x-content-type-options"], "nosniff")
            self.assertNotIn("set-cookie", asset.headers)
            for query in ("", "v=old", "v=" + version + "&v=" + version):
                wrong = await client.get(pwa_auth._PWA_RUNTIME_URL + "?" + query)
                self.assertEqual(wrong.status_code, 404)
                self.assertEqual(wrong.headers["cache-control"], "no-store")

    def test_source_change_rotates_version_and_bounds_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "course.html"
            path.write_bytes(pwa_auth._PWA_RUNTIME_ANCHOR + b"\nvar sample=1;</script>")
            with patch.object(pwa_auth, "_PWA_COURSE_HTML", str(path)):
                first = pwa_auth._pwa_course_runtime()[2]
                path.write_bytes(pwa_auth._PWA_RUNTIME_ANCHOR + b"\nvar sample=20;</script>")
                second = pwa_auth._pwa_course_runtime()[2]
                self.assertNotEqual(first, second)
                self.assertEqual(len(pwa_auth._PWA_RUNTIME_CACHE), 1)
                self.assertEqual(pwa_auth._pwa_course_runtime_response(request("v=" + first)).status_code, 404)
                self.assertEqual(pwa_auth._pwa_course_runtime_response(request("v=" + second)).status_code, 200)

    def test_changed_anchor_preserves_the_working_inline_fallback(self):
        original = Path(pwa_auth._PWA_COURSE_HTML).read_bytes()
        with patch.object(pwa_auth, "_PWA_RUNTIME_ANCHOR", b"missing-reviewed-anchor"):
            page = pwa_auth._pwa_inline_html(request(), pwa_auth._PWA_COURSE_HTML, {})
        self.assertNotIn(b'hsk-course-runtime.js?v=', page.body)
        self.assertIn(b'var I18N=', page.body)
        self.assertEqual(Path(pwa_auth._PWA_COURSE_HTML).read_bytes(), original)
