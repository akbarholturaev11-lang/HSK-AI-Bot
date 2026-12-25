"""Uzbek and Tajik download pages exist for search, not only for the browser.

The page file is Russian and its script translates it. Search results are built
from what the server sends, so each language is served translated, at its own
address, and the addresses point at each other.
"""

from html.parser import HTMLParser
from pathlib import Path
import json
import re
import unittest

from starlette.datastructures import QueryParams

from app.api.public_site import (
    PUBLIC_DOWNLOAD_PATHS,
    SITEMAP_PATHS,
    SLASHLESS_PATHS,
)
from app.public_site.content import DOWNLOAD_PAGES
from app.public_site.download_page import render_download_page
from app.public_site.render import LANGUAGE_CODES, download_link


ORIGIN = "https://hskai.app"
FILE = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
SCRIPT = Path("app/static/desktop-download-page.js").read_text(encoding="utf-8")
STATUS = {"platforms": {"android": {
    "available": True, "version": "1.1.1 (3)", "download": "/downloads/android",
    "file": "hsk-ai.apk", "size": 3_850_356,
}}}
ADDRESSES = {"ru": "/download", "uz": "/uz/download/", "tg": "/tj/download/"}


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags, self.words = [], []
        self._skip = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        self._skip = tag == "script"
        self.words += [value for key, value in attrs
                       if value and key in {"aria-label", "title", "alt", "content"}]

    def handle_endtag(self, tag):
        self._skip = False

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.words.append(" ".join(data.split()))

    def find(self, element, **want):
        return [attrs for tag, attrs in self.tags if tag == element
                and all(attrs.get(key.replace("_", "-")) == value for key, value in want.items())]


def render(path, query=""):
    return render_download_page(
        FILE, STATUS, path=path, origin=ORIGIN, query_params=QueryParams(query),
    )


class LocalizedDownloadPageTests(unittest.TestCase):
    def test_each_address_is_served_in_its_own_language(self):
        self.assertEqual({lang: page["path"] for lang, page in DOWNLOAD_PAGES.items()}, ADDRESSES)
        for lang, path in ADDRESSES.items():
            with self.subTest(lang=lang):
                html, copy = render(path), DOWNLOAD_PAGES[lang]
                page = Page(html)
                self.assertEqual(page.find("html")[0]["lang"], lang)
                self.assertIn(f"<title>{copy['title']}</title>", html)
                self.assertEqual(page.find("meta", name="description")[0]["content"], copy["description"])
                self.assertIn(f">{copy['h1']}</h1>", html.replace("&#x27;", "'"))
                self.assertEqual(page.find("link", rel="canonical")[0]["href"], ORIGIN + path)
                self.assertEqual(page.find("meta", property="og:url")[0]["content"], ORIGIN + path)
                graph = json.loads(re.search(r'ld\+json">(.*?)</script>', html)[1])["@graph"]
                self.assertEqual({node["@id"].split("#")[0] for node in graph}, {ORIGIN + path})

    def test_every_version_names_all_the_others(self):
        want = {**{lang: ORIGIN + path for lang, path in ADDRESSES.items()}, "x-default": ORIGIN + "/download"}
        for path in ADDRESSES.values():
            links = {a["hreflang"]: a["href"] for a in Page(render(path)).find("link", rel="alternate") if "hreflang" in a}
            self.assertEqual(links, want)

    def test_no_russian_is_left_on_the_uzbek_page(self):
        """Uzbek is written in Latin here, so any Cyrillic is a missed word."""
        left = [word for word in Page(render(ADDRESSES["uz"])).words
                if re.search("[А-Яа-яЁё]", word) and word not in {"Русский", "Тоҷикӣ"}]
        self.assertEqual(left, [])

    def test_no_russian_is_left_on_the_tajik_page(self):
        russian = set(Page(render(ADDRESSES["ru"])).words)
        shared = {"Меню", "Русский", "Тоҷикӣ"}
        left = [word for word in Page(render(ADDRESSES["tg"])).words
                if re.search("[А-Яа-яЁё]", word) and (word in russian or re.search("[ыщЫЩ]", word))
                and word not in shared]
        self.assertEqual(left, [])

    def test_words_shown_before_the_script_are_the_words_it_writes(self):
        """A step rewritten in one place must not flicker into another text."""
        blocks = dict(zip(("uz", "ru", "tg"), re.findall(r"androidSteps: \[\n(.*?)\n      \],", SCRIPT, re.S)))
        for lang in ("uz", "tg"):
            steps = tuple(tuple(json.loads(line.strip().rstrip(","))) for line in blocks[lang].splitlines())
            self.assertEqual(DOWNLOAD_PAGES[lang]["steps"], steps)

    def test_old_links_with_a_language_still_work_and_point_at_the_page(self):
        for lang, code in LANGUAGE_CODES.items():
            for path in ("/download", "/apps", "/desktop-download"):
                page = Page(render(path, f"lang={code}&platform=ios&ref=a1b2c3d4"))
                self.assertEqual(page.find("html")[0]["lang"], lang)
                self.assertEqual(page.find("link", rel="canonical")[0]["href"], ORIGIN + ADDRESSES[lang])
        for query in ("", "lang=xx", "lang=uz&lang=tj"):
            self.assertEqual(Page(render("/download", query)).find("html")[0]["lang"], "ru")
        # The address wins over a leftover ?lang=.
        self.assertEqual(Page(render("/uz/download/", "lang=ru")).find("html")[0]["lang"], "uz")

    def test_the_iphone_link_keeps_the_language_and_only_public_labels(self):
        page = Page(render("/uz/download/", "utm_source=instagram&ref=a1b2c3d4&request=private"))
        links = [a["href"] for a in page.find("a") if a.get("href", "").startswith("/iphone-pwa?lang")]
        self.assertEqual(links, ["/iphone-pwa?lang=uz&utm_source=instagram"] * 2)
        self.assertNotIn("private", render("/uz/download/", "request=private"))

    def test_the_language_menu_is_made_of_links(self):
        for lang, path in ADDRESSES.items():
            menu = {a["data-language"]: a for a in Page(render(path)).find("a") if "data-language" in a}
            self.assertEqual({code: a["href"] for code, a in menu.items()},
                             {LANGUAGE_CODES[key]: download_link(key) for key in ADDRESSES})
            self.assertEqual([code for code, a in menu.items() if a.get("aria-current") == "page"], [LANGUAGE_CODES[lang]])

    def test_the_addresses_are_announced_and_forgive_a_missing_slash(self):
        for path in ("/uz/download/", "/tj/download/"):
            self.assertIn(path, SITEMAP_PATHS)
            self.assertIn(path, PUBLIC_DOWNLOAD_PATHS)
            self.assertEqual(SLASHLESS_PATHS[path.rstrip("/")], path)
        self.assertEqual(download_link("uz", {"platform": "ios"}), "/uz/download/?platform=ios")
        self.assertEqual(download_link("ru", {"platform": "ios"}), "/download?lang=ru&platform=ios")


if __name__ == "__main__":
    unittest.main()
