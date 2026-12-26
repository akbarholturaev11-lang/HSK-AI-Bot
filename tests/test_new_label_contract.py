"""«Yangi» beside every new entry (owner, 2026-12-23): the same entries, times and word on the web and Android.

A new learner entry adds its key here together with `newTag("<key>")` on the web and `HskNewLabel("<key>")`
on Android; the rule is in .agents/skills/hsk-ai-ui/SKILL.md.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = [ROOT / "app/static/course-v3.html", *sorted((ROOT / "app/static/course_v3_data").glob("course-*.js"))]
ANDROID = ROOT / "android/app/src/main/java/com/pomp/hskai"
MODULE = ROOT / "app/static/course_v3_data/course-moments.js"
LABEL = ANDROID / "core/design/components/HskNewLabel.kt"

# key: the clients that have the entry
ENTRIES = {
    "quests": {"web", "android"},
    "friends": {"web", "android"},
    "study-time": {"web", "android"},
    # The two new tabs, web first (openspec/changes/story-series-training-hub, stage 4 is Android).
    "stories": {"web"},
    "training": {"web"},
    # Home screen widgets exist only on Android.
    "widgets": {"android"},
}


class NewLabelContractTests(unittest.TestCase):
    def test_every_client_marks_the_same_new_entries(self):
        web = "\n".join(path.read_text(encoding="utf-8") for path in WEB)
        kotlin = "\n".join(path.read_text(encoding="utf-8") for path in ANDROID.rglob("*.kt"))
        found = {
            # A settings row passes the key as its last argument.
            "web": set(re.findall(r"""newTag\("([\w-]+)\"""", web))
                   | set(re.findall(r"""pwaSettingsRow\([^\n]*?,"","([\w-]+)"\)""", web)),
            "android": set(re.findall(r"""HskNewLabel\(\s*"([\w-]+)\"""", kotlin))
                       | set(re.findall(r"""\bnew = "([\w-]+)\"""", kotlin)),
        }
        for client, keys in found.items():
            self.assertEqual(keys, {key for key, clients in ENTRIES.items() if client in clients}, client)

    def test_the_rule_and_the_times_are_the_same(self):
        js, kt = MODULE.read_text(encoding="utf-8"), LABEL.read_text(encoding="utf-8")
        fresh = dict(re.findall(r"(\w+): (\d+)", re.search(r"FRESH = \{([^}]*)}", js)[1]))
        number = lambda name: int(re.search(rf"{name} = (\d+)", kt)[1])
        self.assertEqual(int(fresh["times"]), number("TIMES"))
        self.assertEqual(int(fresh["wait"]), number("WAIT_MILLIS"))
        self.assertEqual(int(fresh["seen"]), number("OUT_MILLIS") + number("SEEN_MILLIS"))
        self.assertEqual(int(fresh["hold"]), number("OUT_MILLIS") + number("SEEN_MILLIS") + number("STAY_MILLIS"))

    def test_the_word_is_short_in_every_language(self):
        for locale in ("uz", "ru", "tj"):
            messages = json.loads((ROOT / f"localization/ui/{locale}/course.json").read_text(encoding="utf-8"))["messages"]
            self.assertTrue(0 < len(messages["newLabel"]) <= 6, locale)

    def test_the_label_shares_its_class_name_with_nothing(self):
        # As `.nw` it once took over the lesson's new-word card and hid the character.
        page = WEB[0].read_text(encoding="utf-8").split("\n")
        self.assertEqual(sum("hsk-ntag" in line for line in page), 1, "only the label's own rule in the page")
        self.assertIn('<i class="hsk-ntag', MODULE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
