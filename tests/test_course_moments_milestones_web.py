"""ALR-18: goal reached and record in the shared web module (Telegram and PWA).

Runs the shipped course-moments.js in Node to pin the owner's exact strings and
which server moments the module accepts. The browser flow is listed for a
local run in the OpenSpec change's tasks.md.
"""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "app/static/course_v3_data/course-moments.js"


def module(moments):
    script = r'''
const vm=require("vm"),arg=JSON.parse(require("fs").readFileSync(0,"utf8"));
const window={LANG:"uz"};
vm.runInNewContext(arg.src,{window,document:{getElementById:()=>null}});
const M=window.HSKMoments,copy={};
for (const lang of ["uz","ru","tj"]) { const c=M._copy[lang]; copy[lang]=[c.reached,c.nextGoal,c.record]; }
process.stdout.write(JSON.stringify({copy, valid:arg.moments.map(m=>M._milestone.valid(m))}));
'''
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True,
                            input=json.dumps({"src": MODULE.read_text(encoding="utf-8"), "moments": moments}))
    return json.loads(result.stdout)


class MilestoneWebTests(unittest.TestCase):
    def test_owner_copy_in_every_language(self):
        self.assertEqual(module([])["copy"], {
            "uz": ["Maqsadga yetdingiz!", "Keyingi maqsad", "Yangi rekord: {n} kun!"],
            "ru": ["Цель достигнута!", "Следующая цель", "Новый рекорд: {n} дн.!"],
            "tj": ["Ба мақсад расидед!", "Мақсади навбатӣ", "Рекорди нав: {n} рӯз!"],
        })

    def test_only_the_servers_milestone_moments_are_drawn(self):
        moments = [
            {"kind": "goal_reached", "key": "goal-reached:2026-12-09:7", "streak": 7, "xp": 35},
            {"kind": "record", "key": "record:2026-12-15:9", "streak": 9},
            {"kind": "record", "key": "record:2026-12-15", "streak": 9},
            {"kind": "goal_reached", "key": "goal-reached:2026-12-09:7", "streak": 0},
            {"kind": "ignite", "key": "ignite:2026-12-15"},
            {"kind": "record", "key": "goal-reached:2026-12-09:7x", "streak": 7},
        ]
        self.assertEqual(module(moments)["valid"], [True, True, False, False, False, False])

    def test_the_lesson_and_home_paths_draw_it(self):
        source = MODULE.read_text(encoding="utf-8")
        self.assertIn("pending = valid(moment) || validMilestone(moment) || validFreeze(moment) || validWon(moment) ? moment : null;", source)
        self.assertIn("if (reached && Number(reached.streak) === Number(streak.now))", source)
        self.assertIn("if (reached) { renderMilestone(reached, { source: root.MAP && root.MAP.progress, done: closeOverlay }); return; }", source)


class MilestoneAndroidCopyTests(unittest.TestCase):
    """The Android app ships the same owner strings as the web module."""

    def test_android_strings_match_the_web_copy(self):
        import xml.etree.ElementTree as ET

        res = ROOT / "android/app/src/main/res"
        web = module([])["copy"]
        for lang, folder in (("uz", "values"), ("ru", "values-ru"), ("tj", "values-tg")):
            strings = {
                node.get("name"): (node.text or "").replace("\\'", "'")
                for node in ET.parse(res / folder / "moments.xml").getroot().iter("string")
            }
            reached, next_goal, record = web[lang]
            self.assertEqual(strings["moments_line_reached"], reached, lang)
            self.assertEqual(strings["moments_next_goal"], next_goal, lang)
            self.assertEqual(strings["moments_line_record"], record.replace("{n}", "%1$d"), lang)


if __name__ == "__main__":
    unittest.main()
