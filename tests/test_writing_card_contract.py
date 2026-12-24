"""Cards to draw, type or assemble are one rule set on the web and on Android.

hsk-writing-card.js and LessonWriting.kt + StrokeMatcher.kt, LessonTyping.kt and
LessonBlocks.kt are two builds of the same cards. Here their numbers and words
are compared, and the web's checks are run in Node on what the server really
sends.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from app.services.course_lesson_plan_service import COURSE_V3_DATA_ROOT, writing_cards
from app.services.course_v3_parts import total_parts
from app.services.pinyin_syllables import characters

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "app/static/assets/characters/hsk-writing-card.js"
CARD = ROOT / "android/app/src/main/java/com/pomp/hskai/feature/lesson/LessonWriting.kt"
MATCHER = ROOT / "android/app/src/main/java/com/pomp/hskai/core/hanzi/StrokeMatcher.kt"
STROKES = ROOT / "android/app/src/main/assets/strokes"
PLACES = {"uz": "values", "ru": "values-ru", "tj": "values-tg"}
NODE = """
const fs = require("fs"), vm = require("vm");
const c = vm.createContext({window: {document: {}}});
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), c);
const W = c.window.HSKWriting, input = JSON.parse(fs.readFileSync(0, "utf8"));
console.log(JSON.stringify((%s)(W, input)));
"""


def web(script: str, data=None):
    return json.loads(subprocess.run(["node", "-e", NODE % script, str(WEB)], input=json.dumps(data),
                                     capture_output=True, text=True, check=True).stdout)


def strings(place: str, file: str) -> dict[str, str]:
    path = ROOT / "android/app/src/main/res" / place / file
    return {node.get("name"): (node.text or "").replace("\\'", "'") for node in ET.parse(path).getroot()}


@unittest.skipUnless(shutil.which("node"), "Node.js is required")
class WritingCardContractTests(unittest.TestCase):
    def test_a_character_s_own_strokes_are_accepted_and_others_are_not(self):
        """Every twentieth of the 1,055 bundled characters; all of them were run on 2026-12-24 (over two minutes)."""
        data = [json.loads(path.read_text(encoding="utf-8"))["medians"] for path in sorted(STROKES.glob("*.json"))[::20]]
        self.assertGreater(len(data), 50)
        result = web("""(W, all) => { let refused = 0, backwards = 0, total = 0, early = 0, pairs = 0;
          all.forEach(m => m.forEach((s, i) => { total++;
            if (!W.match(s, m, i).ok) refused++;
            if (W.match(s.slice().reverse(), m, i).ok) backwards++;
            if (i + 1 < m.length) { pairs++; if (W.match(m[i + 1], m, i).ok) early++; } }));
          return {refused, backwards, total, early, pairs}; }""", data)
        self.assertEqual(0, result["refused"], result)
        self.assertLess(result["backwards"] / result["total"], .02, result)
        self.assertLess(result["early"] / result["pairs"], .05, result)

    def test_thresholds_and_the_three_tries_are_the_same(self):
        js, card, matcher = (path.read_text(encoding="utf-8") for path in (WEB, CARD, MATCHER))
        kotlin = {name: float(value) for name, value in re.findall(r"const val (\w+)(?:: \w+)? = ([\d.]+)[fL]?\b", matcher + card)}
        numbers = {name: float(value) for name, value in re.findall(r"\b([A-Z_]+) = (\.?\d+(?:\.\d+)?)", js)}
        for ours, theirs in (("AVERAGE", "AVERAGE_DISTANCE_THRESHOLD"), ("ENDS", "START_AND_END_DISTANCE_THRESHOLD"),
                             ("FRECHET", "FRECHET_THRESHOLD"), ("SHORTEST", "MIN_LENGTH_THRESHOLD"),
                             ("OUTLINE", "OUTLINE_POINTS"), ("TRIES", "TRIES"), ("REVEAL_MS", "REVEAL_MILLIS"),
                             ("SETTLE_MS", "SETTLE_MILLIS"), ("WORD_MAX", "WORD_MAX")):
            self.assertEqual(numbers[ours], kotlin[theirs], ours)
        self.assertIn("WRITING_BACK=3", (ROOT / "app/static/course-v3.html").read_text(encoding="utf-8"))
        self.assertEqual(3, kotlin["WRITING_BACK"])

    def test_the_words_are_the_same_in_three_languages(self):
        copy = web("W => W.locales")
        self.assertEqual(set(PLACES), set(copy))
        for language, place in PLACES.items():
            native = strings(place, "writing_card.xml")
            backwards = ET.parse(ROOT / "android/app/src/main/res" / place / "strings.xml").getroot()
            native_backwards = next(node.text for node in backwards if node.get("name") == "writing_miss_backwards")
            self.assertEqual(copy[language]["trace"], native["writing_card_trace"].replace("%1$s", "{word}"))
            self.assertEqual(copy[language]["traceShort"], native["writing_card_trace_short"])
            self.assertEqual(copy[language]["recall"], native["writing_card_recall"])
            self.assertEqual(copy[language]["backwards"], native_backwards.replace("\\'", "'"))
            for ours, theirs in (("type", "type"), ("field", "type_field"), ("noKeyboard", "type_no_keyboard"),
                                 ("latin", "type_latin"), ("blocks", "blocks"), ("slow", "blocks_slow")):
                self.assertEqual(copy[language][ours], native[f"writing_card_{theirs}"])

    def test_marks_are_the_same_on_the_server_the_web_and_android(self):
        """What a typed word may lose, and what a phrase has no block for."""
        marks = " \t\u3000，。！？、；：,.?!;:“”\"‘’'（）()《》…—·-"
        self.assertEqual("你好", characters(f"你{marks}好"))
        self.assertEqual("你好", web("(W, t) => W.chars(t)", f"你{marks}好"))
        source = (ROOT / "android/app/src/main/java/com/pomp/hskai/core/hanzi/HanziText.kt").read_text(encoding="utf-8")
        native = re.search(r'Regex\("(.*)"\)', source).group(1).replace('\\"', '"').replace("\\\\", "\\")
        self.assertEqual("你好", re.sub(native, "", f"你{marks}好"))
        for text in ("a", "1", "你", "%"):
            self.assertEqual([text, text], [web("(W, t) => W.chars(t)", text), re.sub(native, "", text)])

    def test_every_card_the_server_sends_is_valid_on_the_web(self):
        cards = []
        for level in ("hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"):
            for order in range(1, total_parts(level) + 1, 3):
                lesson = json.loads((COURSE_V3_DATA_ROOT / level / f"lesson_{order:02d}.json").read_text(encoding="utf-8"))
                cards += writing_cards(lesson, None, level=level, lesson_order=order, minutes=10)
        self.assertEqual({"trace", "recall", "type", "blocks"}, {card["mode"] for card in cards})
        self.assertEqual([], web("(W, all) => all.filter(c => !W.valid(c)).map(c => c.zh)", cards))
        broken = [{**card, **change} for mode, change in (
            ("type", {"zh": "gao"}), ("type", {"zh": ""}), ("blocks", {"answer": ["没"]}), ("blocks", {"blocks": []}),
            ("blocks", {"zh": "别的"}), ("trace", {"strokes": []}), ("trace", {"mode": "free"}),
        ) for card in [next(card for card in cards if card["mode"] == mode)]]
        self.assertEqual(0, web("(W, all) => all.filter(W.valid).length", broken))

    def test_the_heading_names_the_word_only_when_it_is_short(self):
        self.assertEqual(
            ["«salom» belgisini chizing", "Belgini chizing", "Belgini chizing", "Дорисуйте иероглиф"],
            web("""W => [W.heading({mode: "trace"}, "uz", "salom; assalomu alaykum"), W.heading({mode: "trace"}, "uz", ""),
              W.heading({mode: "trace"}, "uz", "juda ham uzun bir ma'no shu yerda"), W.heading({mode: "recall"}, "ru", "да")]"""))


if __name__ == "__main__":
    unittest.main()
