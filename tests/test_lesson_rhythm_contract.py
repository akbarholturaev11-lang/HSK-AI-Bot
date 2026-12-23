"""The rhythm of a lesson is one rule set on the web and on Android.

hsk-lesson-rhythm.js is the source. The Kotlin twin (LessonRhythm.kt) has its
own tests; here the numbers and the words of the two are compared, and the
web's rules are run in Node.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "app/static/assets/characters/hsk-lesson-rhythm.js"
KOTLIN = ROOT / "android/app/src/main/java/com/pomp/hskai/feature/lesson/LessonRhythm.kt"
PLACES = {"uz": "values", "ru": "values-ru", "tj": "values-tg"}
NODE = """
const fs = require("fs"), vm = require("vm");
const c = vm.createContext({window: {document: {}}});
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), c);
const R = c.window.HSKLessonRhythm;
console.log(JSON.stringify((%s)(R)));
"""


def web(script: str):
    return json.loads(subprocess.run(["node", "-e", NODE % script, str(WEB)], capture_output=True, text=True, check=True).stdout)


@unittest.skipUnless(shutil.which("node"), "Node.js is required")
class LessonRhythmContractTests(unittest.TestCase):
    def test_a_run_warms_the_bar_and_every_fifth_answer_has_a_beat(self):
        beats, heat, gone = web("""R => { const s = R.start({}), beats = [], heat = [];
          for (let i = 1; i <= 26; i++) { const out = R.answer(s, true); if (out.beat) beats.push(out.beat); if (i <= 11) heat.push(R.level(out.run)); }
          return [beats, heat, R.level(R.answer(s, false).run)]; }""")
        self.assertEqual([5, 10, 15, 20, 25], beats)
        self.assertEqual([0, 0, 1, 1, 2, 2, 2, 2, 2, 3, 3], heat)
        self.assertEqual(0, gone)

    def test_one_extra_line_at_most(self):
        said = web("""R => { const calm = R.start({run: 7, calm: true}), lost = R.start({run: 7}), short = R.start({run: 4});
          return [R.answer(calm, false), R.answer(calm, false), R.answer(lost, false), R.answer(lost, false), R.answer(short, false)].map(o => [o.calm, o.lost]); }""")
        self.assertEqual([[True, 0], [False, 0], [False, 7], [False, 0], [False, 0]], said)

    def test_a_record_comes_once_over_a_long_best(self):
        self.assertEqual([[13], [], []], web("""R => [[11, 12], [8, 9], [0, 0]].map(([run, best]) => { const s = R.start({run, best}), out = [];
          for (let i = 0; i < 6; i++) { const o = R.answer(s, true); if (o.record) out.push(o.beat); } return out; })"""))

    def test_the_middle_the_minutes_and_the_report(self):
        got = web("""R => { const s = R.start({half: 11}), o = {};
          o.due = [5, 6, 7].map(i => R.halfDue(s, i, 11)); o.short = R.start({half: 7}).half; o.end = R.halfDue(R.start({half: 11}), 11, 11);
          o.free = R.minutes(R.start({}), 6); const t = R.start({}); [0, 60, 65, 4065].forEach((at, i) => R.tick(t, i, 1000 + at * 1000)); R.tick(t, 3, 9e9);
          o.own = R.minutes(t, 6); o.last = R.minutes(t, 0);
          const r = R.start({run: 8}); R.answer(r, true); R.answer(r, false); R.answer(r, true); o.report = R.report(r, 3); o.untouched = R.report(R.start({run: 8}), 0); return o; }""")
        self.assertEqual([False, True, False], got["due"])
        self.assertEqual((0, False), (got["short"], got["end"]))
        self.assertEqual((2, 6, 1), (got["free"], got["own"], got["last"]))
        self.assertEqual({"graded": 3, "max": 9, "end": 1}, got["report"])
        # What a lesson with nothing graded says is still what it started with.
        self.assertEqual({"graded": 0, "max": 8, "end": 8}, got["untouched"])

    def test_the_words_are_the_same_in_the_app_and_nothing_is_missing(self):
        copy = web("R => R.locales")
        self.assertEqual(set(PLACES), set(copy))
        shared = [key for key in copy["uz"] if key not in ("stay", "leave")]
        for language, folder in PLACES.items():
            self.assertEqual(set(copy["uz"]), set(copy[language]))
            strings = {node.attrib["name"]: (node.text or "").replace("\\'", "'") for node in
                       ET.parse(ROOT / f"android/app/src/main/res/{folder}/rhythm.xml").getroot()}
            self.assertEqual({f"rhythm_{key}": copy[language][key].replace("{n}", "%1$d") for key in shared}, strings)

    def test_the_numbers_are_the_same_in_the_app(self):
        js, kt = WEB.read_text(encoding="utf-8"), KOTLIN.read_text(encoding="utf-8")
        for name in ("BEAT_EVERY", "LONG_RUN", "RECORD_FROM", "MIN_CARDS"):
            self.assertEqual(re.search(rf"{name} = (\d+)", js)[1], re.search(rf"{name} = (\d+)", kt)[1], name)
        self.assertEqual(re.search(r"BEAT_MS = (\d+)", js)[1], re.search(r"BEAT_MILLIS = (\d+)L", kt)[1])
        self.assertEqual(re.search(r"CARD_SECONDS = (\d+)", js)[1], re.search(r"CARD_SECONDS = (\d+)f", kt)[1])
        steps = int(re.search(r"STEPS = (\d+)", js)[1])
        self.assertEqual([f"RIGHT{n + 1}" for n in range(steps)], re.findall(r"HskMoment\.(RIGHT\d)", kt))
        self.assertEqual(set(re.findall(r'"(run5|run10|record|no)"', js)),
                         {name.lower() for name in re.findall(r"HskMoment\.(RUN5|RUN10|RECORD|NO)\b", kt)})
        warm = [re.search(rf"{name} = (\d+)", js)[1] for name in ("BURNING", "HOT", "WARM")]
        self.assertEqual(warm, re.findall(r"run >= (\d+) ->", kt))


if __name__ == "__main__":
    unittest.main()
