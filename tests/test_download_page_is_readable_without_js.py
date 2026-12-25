"""The download page must say what it offers before any script runs.

Everything the page shows about versions and links is fetched and written into
the DOM by its JavaScript. Search and AI crawlers run none of that, so the page
as delivered read "Versiya tekshirilmoqda…" and said nothing about what exists
or where to get it.

So the same facts are rendered server-side, as plain markup and as JSON-LD.
What is pinned here is that they are actually in the bytes that leave the
server, and that nothing is claimed about a platform that is not published.
"""

import json
import re
import unittest
from types import SimpleNamespace
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit
from starlette.datastructures import QueryParams

from app.public_site.app_downloads_render import (
    downloads_section,
    download_pwa_href,
    format_size,
    structured_data,
)


ORIGIN = "https://hsk.example"


def _status(**overrides):
    platforms = {
        "macos": {
            "available": True,
            "version": "1.4.2",
            "download": "/downloads/macos",
            "file": "HSK-AI_1.4.2.dmg",
            "size": None,
        },
        "windows": {
            "available": True,
            "version": "1.4.2",
            "download": "/downloads/windows",
            "file": "HSK-AI_1.4.2-setup.exe",
            "size": None,
        },
        "android": {
            "available": True,
            "version": "1.1.1 (3)",
            "download": "/downloads/android",
            "file": "hsk-ai-1.1.1-3-direct-release.apk",
            "size": 3_850_356,
        },
    }
    platforms.update(overrides)
    return {"ok": True, "platforms": platforms, "any": True}


class SizeTests(unittest.TestCase):
    def test_sizes_read_the_way_a_person_reads_them(self):
        self.assertEqual(format_size(3_850_356), "3.7 MB")
        self.assertEqual(format_size(4096), "4 KB")

    def test_a_missing_size_is_simply_absent(self):
        for value in (None, 0, -1, "", "big"):
            with self.subTest(value=value):
                self.assertEqual(format_size(value), "")


class SectionTests(unittest.TestCase):
    def test_every_platform_is_named_with_its_version_and_link(self):
        html = downloads_section(_status(), origin=ORIGIN, language="uz")

        for label in ("iOS (PWA)", "macOS", "Windows", "Android"):
            self.assertIn(label, html)
        self.assertIn("/downloads/android", html)
        self.assertIn('href="/iphone-pwa?lang=uz"', html)
        self.assertIn("1.1.1 (3)", html)
        self.assertIn("3.7 MB", html)

    def test_script_free_pwa_handoff_keeps_only_safe_public_labels(self):
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.urls = []
            def handle_starttag(self, tag, attrs):
                if tag == "a":
                    self.urls.append(dict(attrs).get("href"))
        params = QueryParams("lang=tj&utm_source=instagram&utm_campaign=launch"
                             "&ref=a1b2c3d4&request=private&initData=private"
                             "&utm_content=%22%3E%3Cscript%3E")
        parsed = Links()
        parsed.feed(downloads_section(_status(), origin=ORIGIN, query_params=params))
        pwa = urlsplit(parsed.urls[0])
        self.assertEqual(pwa.path, "/iphone-pwa")
        self.assertEqual(parse_qs(pwa.query), {
            "lang": ["tj"], "utm_source": ["instagram"],
            "utm_campaign": ["launch"], "utm_content": ["script"],
        })
        self.assertEqual(parsed.urls[1:], ["/downloads/macos", "/downloads/windows", "/downloads/android"])
        self.assertEqual(download_pwa_href(QueryParams(
            "lang=ru&lang=uz&utm_source=ig&utm_source=yt&ref=private")), "/iphone-pwa")
        self.assertEqual(download_pwa_href(QueryParams("lang=xx&source=%20%20")), "/iphone-pwa")
        self.assertEqual(download_pwa_href(QueryParams("utm_campaign=" + "a" * 100)),
                         "/iphone-pwa?utm_campaign=" + "a" * 80)
        self.assertEqual(download_pwa_href(None), "/iphone-pwa")

    def test_an_unpublished_platform_is_shown_as_unavailable_not_linked(self):
        html = downloads_section(
            _status(android={"available": False, "version": None, "download": None,
                             "file": None, "size": None}),
            origin=ORIGIN,
            language="uz",
        )

        self.assertIn("Android", html)
        self.assertNotIn("/downloads/android", html)
        self.assertIn("hali chiqarilmagan", html)

    def test_it_speaks_the_readers_language(self):
        for language, heading in (
            ("uz", "Barcha yuklamalar"),
            ("ru", "Все загрузки"),
            ("tj", "Ҳамаи боргириҳо"),
        ):
            with self.subTest(language=language):
                self.assertIn(heading, downloads_section(_status(), origin=ORIGIN, language=language))


class StructuredDataTests(unittest.TestCase):
    def _graph(self, status):
        raw = structured_data(status, origin=ORIGIN, page_url="/download")
        body = re.sub(r"^<script[^>]*>|</script>$", "", raw)
        return json.loads(body.replace("\\u003c", "<"))["@graph"]

    def test_each_published_platform_is_described(self):
        graph = self._graph(_status())

        self.assertEqual(len(graph), 4)
        systems = sorted(node["operatingSystem"] for node in graph)
        self.assertEqual(systems, ["Android", "Windows", "iOS", "macOS"])

    def test_ios_pwa_is_web_app_not_fake_native_download(self):
        ios = next(node for node in self._graph(_status()) if node["operatingSystem"] == "iOS")
        self.assertEqual(ios["@type"], "WebApplication")
        self.assertEqual(ios["installUrl"], ORIGIN + "/iphone-pwa")
        self.assertNotIn("downloadUrl", ios)

    def test_the_android_entry_carries_what_an_assistant_would_quote(self):
        android = next(n for n in self._graph(_status()) if n["operatingSystem"] == "Android")

        self.assertEqual(android["softwareVersion"], "1.1.1 (3)")
        self.assertEqual(android["downloadUrl"], ORIGIN + "/downloads/android")
        self.assertEqual(android["fileSize"], "3.7 MB")
        self.assertEqual(android["offers"]["price"], "0")

    def test_an_unpublished_platform_is_never_described(self):
        """The claim an assistant would repeat to somebody who cannot find it."""

        graph = self._graph(
            _status(android={"available": False, "version": None, "download": None,
                             "file": None, "size": None})
        )

        self.assertEqual(len(graph), 3)
        self.assertNotIn("Android", [node["operatingSystem"] for node in graph])

    def test_no_native_release_still_advertises_the_available_pwa(self):
        empty = {
            name: {"available": False, "version": None, "download": None,
                   "file": None, "size": None}
            for name in ("macos", "windows", "android")
        }
        graph = self._graph({"platforms": empty})
        self.assertEqual(len(graph), 1)
        self.assertEqual(graph[0]["operatingSystem"], "iOS")

    def test_a_closing_script_tag_cannot_escape_the_block(self):
        graph = structured_data(
            _status(android={"available": True, "version": "</script><b>x", "download": "/downloads/android",
                             "file": "a.apk", "size": 10}),
            origin=ORIGIN,
            page_url="/download",
        )
        self.assertNotIn("</script><b>", graph)


class PageMarkerTests(unittest.TestCase):
    def test_the_page_still_carries_the_marker_the_server_fills(self):
        from pathlib import Path

        html = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
        self.assertIn("<!--APP-DOWNLOADS-->", html)


if __name__ == "__main__":
    unittest.main()
