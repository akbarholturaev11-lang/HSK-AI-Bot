"""The endings of the shared card shell: one design, two clients.

The web (hsk-result.js, hsk-panda-results.js) is the source. Android replays
scenes sampled from it and holds the same lines, colours and rules; this fails
when one side is changed alone.
"""
import json
import re
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHARACTERS = ROOT / "app/static/assets/characters"
ANDROID = ROOT / "android/app/src/main"
RESULT = ANDROID / "java/com/pomp/hskai/feature/moments/ResultScreen.kt"

NODE = r"""
const fs = require("fs"), vm = require("vm"), store = {};
const window = {localStorage: {getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; }}};
const c = vm.createContext({window});
for (const f of ["hsk-panda-scenes.js", "hsk-panda-results.js", "hsk-result.js"]) vm.runInContext(fs.readFileSync(process.argv[1] + "/" + f, "utf8"), c);
const R = window.HSKResult, P = window.HSKPandaResults;
const runs = {};
for (const g of Object.keys(R.groups)) runs[g] = Array.from({length: 12}, () => R.pick(g));
const frames = {};
for (const n of P.names) frames[n] = [0, .5, 1.2, P.rest(n), 6.9].map(t => P.frame(n, t));
console.log(JSON.stringify({locales: R.locales, groups: R.groups, looks: R.looks, palettes: R.palettes, names: P.names, runs, frames,
  group: [[12,12,100,13],[5,5,100],[4,4,100],[6,10,100],[7,10,181],[8,10],[0,0]].map(([correct, graded, seconds, record]) => R.group({correct, graded, seconds, record})),
  acc: [100,99,90,89,70,69].map(R.accuracyBand), time: [180,181,360,361,600,601].map(R.timeBand),
  lesson: R.lesson({lang: "uz", correct: 11, graded: 12, seconds: 334, xp: 37, names: {xp: "TAJRIBA", acc: "ANIQLIK", time: "VAQT"}}),
  repeat: R.lesson({lang: "uz", correct: 11, graded: 12, seconds: 334, xp: 0}),
  hostile: R.lesson({lang: "uz", correct: 11, graded: 12, xp: 5, tile: ["<b>1</b>", "\"x"]})}));
"""


def strings(folder):
    root = ET.parse(ANDROID / "res" / folder / "result.xml").getroot()
    return {node.get("name"): node.text.replace("\\'", "'") for node in root.findall("string")}


def snake(key):
    return re.sub(r"([a-z])([A-Z])", r"\1_\2", key).lower()


class ResultScenesContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", "-e", NODE, str(CHARACTERS)], capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stderr
        cls.web = json.loads(done.stdout)
        cls.kotlin = RESULT.read_text(encoding="utf-8")

    def test_android_scenes_are_sampled_from_the_web_ones(self):
        done = subprocess.run(["node", "scripts/build_panda_result_scenes.mjs", "--check"], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_both_clients_say_the_same_in_three_languages(self):
        keys = {lang: set(copy) for lang, copy in self.web["locales"].items()}
        self.assertEqual(keys["uz"], keys["ru"])
        self.assertEqual(keys["uz"], keys["tj"])
        for lang, folder in (("uz", "values"), ("ru", "values-ru"), ("tj", "values-tg")):
            expected = {}
            for key, value in self.web["locales"][lang].items():
                for suffix, text in ([("", value)] if isinstance(value, str) else [(f"_{i}", v) for i, v in enumerate(value)]):
                    expected[f"result_{snake(key)}{suffix}"] = text.replace("{n}", "%1$d")
            with self.subTest(lang):
                self.assertEqual(strings(folder), expected)
                # One short headline: it has to fit two lines at 320 px.
                self.assertLessEqual(max(len(text) for text in expected.values()), 30)

    def test_groups_colours_and_rules_match(self):
        for group, scenes in self.web["groups"].items():
            listed = re.search(rf"\b{group.upper()}\(((?:ResultScene\.\w+(?:, )?)+)\)", self.kotlin).group(1)
            self.assertEqual([name.lower() for name in re.findall(r"ResultScene\.(\w+)", listed)], scenes)
        looks = dict(re.findall(r"(?m)^    (\w+)\(StoryLook\.(\w+),", self.kotlin))
        self.assertEqual({k.lower(): v.lower() for k, v in looks.items()}, self.web["looks"])
        story = (ANDROID / "java/com/pomp/hskai/feature/moments/StoryScreen.kt").read_text(encoding="utf-8")
        for name, colours in self.web["palettes"].items():
            row = re.search(rf"val {name.upper()} = StoryPal\((.+?)\)\n", story).group(1)
            self.assertEqual(["#" + c for c in re.findall(r"0xFF([0-9A-F]{6})", row)][:5], colours, name)
        # ResultRulesTest.kt asserts the same rows.
        self.assertEqual(self.web["group"], ["record", "perfect", "fast", "hard", "good", "good", "good"])
        self.assertEqual(self.web["acc"], [0, 1, 1, 2, 2, 3])
        self.assertEqual(self.web["time"], [0, 1, 1, 2, 2, 3])

    def test_a_scene_waits_until_the_others_of_its_group_were_shown(self):
        for group, scenes in self.web["groups"].items():
            seen = self.web["runs"][group]
            for i in range(len(seen) - len(scenes) + 1):
                self.assertEqual(set(seen[i:i + len(scenes)]), set(scenes), (group, seen))

    def test_every_scene_is_the_canonical_panda(self):
        pack = (CHARACTERS / "hsk-character-pack.js").read_text(encoding="utf-8")
        numbers = lambda text: re.findall(r"-?\d+(?:\.\d+)?", text)
        # `half` and `stay` belong to the middle of a lesson and to leaving it.
        self.assertEqual(sorted(set(self.web["names"]) - {"half", "stay"}), sorted(self.web["looks"]))
        # Body shadow, body, head shadow and nose, written with SVG's shorter commands.
        canonical = ("M31 96 q-6 -28 9 -39 h22 q16 10 9 39 q-20 9 -40 0z", "M28 94 q-4 -26 9 -35 h26 q13 9 9 35 q-22 8 -44 0z",
                     "M62 14 q17 13 16 28 q-2 18 -19 25 q12 -18 3 -53z", "M46 49 q4 -3 8 0 q-2 4 -4 4 q-2 0 -4 -4z")
        parts = ('cx="50" cy="40" r="29"', 'cx="28" cy="18" r="12"', 'cx="72" cy="18" r="12"', 'cx="50" cy="53" rx="11" ry="8"')
        for shape in canonical + parts:
            self.assertIn(shape, pack)
        for name, frames in self.web["frames"].items():
            for frame in frames:
                drawn = [numbers(d) for d in re.findall(r'd="(M[^"]+)"', frame)]
                for shape in canonical:
                    self.assertIn(numbers(shape), drawn, name)
                for part in parts:
                    self.assertIn(part, frame, name)
        for name, frames in self.web["frames"].items():
            self.assertNotIn("NaN", "".join(frames), name)
            self.assertNotIn("undefined", "".join(frames), name)

    def test_a_result_states_only_what_it_was_given(self):
        lesson = self.web["lesson"]
        self.assertEqual(lesson["claim"], "XP olish")
        for said in ("TAJRIBA: 37, XP", "ANIQLIK: 92%, Ajoyib", "VAQT: 5:34, Tez"):
            self.assertIn(f'aria-label="{said}"', lesson["cards"])
        # A completion that credits nothing offers nothing and shows no "0 XP" either.
        self.assertEqual(self.web["repeat"]["claim"], "")
        self.assertNotIn(">0<", self.web["repeat"]["cards"])
        self.assertNotIn("rs-g", self.web["repeat"]["cards"])
        self.assertNotIn("<b>1</b>", self.web["hostile"]["cards"])
        self.assertIn("&lt;b&gt;1&lt;/b&gt;", self.web["hostile"]["cards"])


if __name__ == "__main__":
    unittest.main()
