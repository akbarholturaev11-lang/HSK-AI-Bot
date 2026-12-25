"""Nine search articles: three questions, answered in three languages.

Facts on them are checked against what the project already verified: the words
against the HSK 3.0 course list, the numbers against the official-syllabus notes.
"""

from pathlib import Path
from types import SimpleNamespace
import json
import re
import unittest

from app.api.public_site import SITEMAP_PATHS, SLASHLESS_PATHS
from app.public_site.content import HSK1_TOPICS, PAGE_TRANSLATIONS, PAGES, RELATED_LINKS
from app.public_site.render import LANGUAGE_CODES, course_words, render_page


GROUPS = ("hsk1-words", "hsk-versions", "bu-mei")
HANZI = re.compile("[\u4e00-\u9fff]")


def pages(group):
    return {lang: PAGES[path] for lang, path in PAGE_TRANSLATIONS[group].items()}


def render(path):
    return render_page(path, SimpleNamespace(PUBLIC_SITE_URL="https://hskai.app"))


def rows(page, index):
    section = page["sections"][index]
    return section[2] if len(section) > 2 else ()


class ArticleTests(unittest.TestCase):
    def test_each_article_exists_in_three_languages_and_is_announced(self):
        for group in GROUPS:
            self.assertEqual(set(PAGE_TRANSLATIONS[group]), {"uz", "ru", "tg"})
            for path in PAGE_TRANSLATIONS[group].values():
                self.assertIn(path, SITEMAP_PATHS)
                self.assertEqual(SLASHLESS_PATHS[path.rstrip("/")], path)

    def test_translations_say_the_same_thing(self):
        """Same sections, same tables, and identical Chinese and numbers."""
        for group in GROUPS:
            uz, ru, tg = (pages(group)[lang] for lang in ("uz", "ru", "tg"))
            for other in (ru, tg):
                self.assertEqual(len(uz["sections"]), len(other["sections"]))
                self.assertEqual([url for _, url in uz["sources"]], [url for _, url in other["sources"]])
                for index in range(len(uz["sections"])):
                    mine, theirs = rows(uz, index), rows(other, index)
                    self.assertEqual(len(mine), len(theirs))
                    if isinstance(mine, str):
                        self.assertEqual(mine, theirs)
                        continue
                    for left, right in zip(mine, theirs):
                        self.assertEqual([c for c in left if HANZI.search(c)], [c for c in right if HANZI.search(c)])
                        self.assertEqual(re.findall(r"\d+", " ".join(left)), re.findall(r"\d+", " ".join(right)))

    def test_word_list_is_the_whole_first_level_without_extras(self):
        source = json.loads(Path("scripts/hsk30/generated/nhsk1/wordlist.json").read_text(encoding="utf-8"))
        expected = [word["zh"] for word in source if not word["beyond_syllabus"]]
        listed = " ".join(words for _, words in HSK1_TOPICS).split()
        self.assertEqual(len(listed), len(set(listed)), "a word is listed twice")
        self.assertEqual(set(listed), set(expected))
        for lang, path in PAGE_TRANSLATIONS["hsk1-words"].items():
            html = render(path)
            self.assertEqual(html.count('<th scope="row" lang="zh-Hans">'), len(expected))
            word = course_words()["朋友"]
            self.assertIn(f'<td>{word["p"]}</td><td>{word["m"][LANGUAGE_CODES[lang]]}</td>', html)

    def test_level_numbers_match_the_official_syllabus_notes(self):
        notes = Path("research/hsk-3.0/README.md").read_text(encoding="utf-8")
        official = dict(re.findall(r"\| (HSK \d) \| \d+ / (\d+) \|", notes))
        self.assertGreaterEqual(len(official), 3)
        for level in range(1, 6):
            detail = Path(f"research/hsk-3.0/levels/HSK{level}/README.md").read_text(encoding="utf-8")
            official[f"HSK {level}"] = re.search(r"Vocabulary: \*\*(\d+) jami", detail)[1]
        for page in pages("hsk-versions").values():
            self.assertEqual({level: new for level, _, new in rows(page, 0)}, official)
            self.assertEqual([old for _, old, _ in rows(page, 0)], ["150", "300", "600", "1200", "2500"])

    def test_negation_examples_follow_the_rule_they_teach(self):
        for page in pages("bu-mei").values():
            for index, wanted in ((1, "不"), (2, "没")):
                self.assertTrue(all(wanted in chinese for chinese, _, _ in rows(page, index)))
            wrong = [first for first, _, _ in rows(page, 3)]
            right = [second for _, second, _ in rows(page, 3)]
            self.assertFalse(set(wrong) & set(right))
            self.assertFalse([text for text in right if "不有" in text or ("没" in text and "了" in text)])

    def test_uzbek_is_latin_and_reads_with_one_kind_of_apostrophe(self):
        for group in GROUPS:
            html = render(PAGE_TRANSLATIONS[group]["uz"])
            main = re.search("<main.*</main>", html, re.S)[0]
            self.assertNotRegex(main, "[А-Яа-яЁё]")
            self.assertNotRegex(main, r"[oOgG]&#x27;")

    def test_articles_are_linked_with_the_pages_around_them(self):
        for lang in ("uz", "ru", "tg"):
            for group in (*GROUPS, "hsk", "learn-chinese"):
                targets = [target for target, _, _ in RELATED_LINKS[group][lang]]
                self.assertEqual(len(targets), len(set(targets)))
                self.assertNotIn(group, targets)
                html = render(PAGE_TRANSLATIONS[group][lang])
                for target in targets:
                    self.assertIn(f'href="{PAGE_TRANSLATIONS[target][lang]}"', html)
        for path in (PAGE_TRANSLATIONS["hsk1-words"].values()):
            html = render(path)
            for anchor in re.findall(r'href="#(section\d+)"', html):
                self.assertIn(f'id="{anchor}"', html)


if __name__ == "__main__":
    unittest.main()
