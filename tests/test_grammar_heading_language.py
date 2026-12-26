"""A grammar heading speaks the learner's language: in HSK 1 `title_zh` also has Uzbek words."""
import json
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
LESSONS = ROOT / "app/static/course_v3_data"


def grammars(track: str) -> list[dict]:
    found = []

    def walk(value):
        if isinstance(value, dict):
            if value.get("title_zh") and isinstance(value.get("title"), dict):
                found.append(value)
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for path in sorted((LESSONS / track).glob("lesson_*.json")):
        walk(json.loads(path.read_text(encoding="utf-8")))
    return found


class GrammarHeadingLanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        page = (ROOT / "app/static/course-v3.html").read_text(encoding="utf-8")
        cls.page = page
        cls.code = next(line for line in page.splitlines() if "function grammarHeading(" in line)

    def headings(self, pairs: list[tuple[str, str]]) -> list[str]:
        script = self.code + ";process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map(p=>grammarHeading(p[0],p[1]))))"
        done = subprocess.run(["node", "-e", script, json.dumps(pairs)], capture_output=True, text=True, check=True)
        return [re.sub(r"<[^>]+>", "", html) for html in json.loads(done.stdout)]

    def test_hsk1_headings_have_no_uzbek_words_for_russian_and_tajik_learners(self):
        rows = [row for row in grammars("hsk1") if " — " in row["title_zh"]]
        self.assertGreaterEqual(len({row["title_zh"] for row in rows}), 20)
        for lang in ("uz", "ru", "tj"):
            shown = self.headings([(row["title_zh"], row["title"][lang]) for row in rows])
            for row, heading in zip(rows, shown):
                uzbek = row["title_zh"].split(" — ", 1)[1]
                self.assertTrue(heading.endswith(row["title"][lang]), heading)
                if lang != "uz":
                    self.assertNotIn(uzbek, heading)
                    self.assertNotRegex(heading.replace("vs", ""), r"[A-Za-z]{2,}")
                chinese = row["title_zh"].split(" — ", 1)[0]
                self.assertEqual(heading.count(chinese), 1, heading)

    def test_chinese_patterns_stay_beside_the_learners_title(self):
        self.assertEqual(self.headings([
            ("存在句：处所+V着+数量+N", "Предложение существования"),
            ("了 — holat o'zgarishi yuklamasi", "了 — частица изменения состояния"),
            ("100 gacha raqamlar", "Числа до 100"),
            ("四声", ""), ("", "Тоны"),
        ]), ["存在句：处所+V着+数量+N Предложение существования", "了 — частица изменения состояния",
             "Числа до 100", "四声", "Тоны"])

    def test_both_places_of_the_page_use_the_one_rule(self):
        self.assertEqual(self.page.count("'<div class=\"gtitle\">'+grammarHeading("), 2)
        self.assertEqual(self.page.count("class=\"gtitle\""), 2)


if __name__ == "__main__":
    unittest.main()
