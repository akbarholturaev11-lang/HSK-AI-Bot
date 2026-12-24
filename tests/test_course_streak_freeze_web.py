"""ALR-05 + ALR-10: the streak freeze in the shared web module (Telegram and PWA).

Runs the shipped course-moments.js in Node to pin the owner's exact strings,
which server moments and repair offers the module accepts, and which days of
the week it draws in ice. The browser flow is listed for a local run in the
OpenSpec change's tasks.md.
"""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "app/static/course_v3_data/course-moments.js"
HOST = ROOT / "app/static/course-v3.html"


def module(arg):
    script = r'''
const vm=require("vm"),arg=JSON.parse(require("fs").readFileSync(0,"utf8"));
const window={LANG:"uz",MAP:arg.map||null};
vm.runInNewContext(arg.src,{window,document:{getElementById:()=>null}});
const M=window.HSKMoments,copy={};
for (const lang of ["uz","ru","tj"]) { const c=M._copy[lang]; copy[lang]=[c.freezeUsed,c.freezeEarned,c.repairLine,c.repair,c.repaired]; }
const out={copy,
  valid:(arg.moments||[]).map(m=>M._freeze.valid(m)),
  repair:(arg.offers||[]).map(o=>M._freeze.repair(o)),
  ice:Object.keys(M._freeze.ice(arg.source||null)).sort(),
  chest:M.freezeEarned()};
process.stdout.write(JSON.stringify(out));
'''
    payload = dict(arg, src=MODULE.read_text(encoding="utf-8"))
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True,
                            input=json.dumps(payload))
    return json.loads(result.stdout)


class FreezeWebTests(unittest.TestCase):
    def test_owner_copy_in_every_language(self):
        copy = module({})["copy"]
        self.assertEqual(copy["uz"][:2], ["Muzlatish seriyangizni saqlab qoldi!", "+1 muzlatish"])
        self.assertEqual(copy["ru"][:2], ["Заморозка спасла ваш ударный режим!", "+1 заморозка"])
        self.assertEqual(copy["tj"][:2], ["Яхкунӣ силсилаи шуморо наҷот дод!", "+1 яхкунӣ"])
        for lang in ("uz", "ru", "tj"):
            self.assertIn("{n}", copy[lang][2], lang)
            self.assertTrue(all(copy[lang]), lang)

    def test_only_the_servers_freeze_moment_is_drawn(self):
        moments = [
            {"kind": "freeze_used", "key": "freeze-used:2026-12-16", "streak": 5, "days": 1},
            {"kind": "freeze_used", "key": "freeze-used:2026-12-16", "streak": 0},
            {"kind": "freeze_used", "key": "freeze-used:2026-12-16x", "streak": 5},
            {"kind": "record", "key": "freeze-used:2026-12-16", "streak": 5},
            {"kind": "freeze_used", "key": "ignite:2026-12-16", "streak": 5},
        ]
        self.assertEqual(module({"moments": moments})["valid"], [True, False, False, False, False])

    def test_repair_offer_needs_a_streak_and_a_day(self):
        offers = [{"streak": 12, "until": "2026-12-20"}, {"streak": 0, "until": "2026-12-20"},
                  {"streak": 12, "until": "soon"}, None]
        self.assertEqual(module({"offers": offers})["repair"], [True, False, False, False])

    def test_ice_days_come_from_the_server_only(self):
        source = {"streak_freezes": {"count": 1, "max": 2, "days": ["2026-12-15", "bad", "2026-12-16"]}}
        self.assertEqual(module({"source": source})["ice"], ["2026-12-15", "2026-12-16"])
        mapped = {"progress": {"streak_freezes": {"days": ["2026-12-14"]}}}
        self.assertEqual(module({"map": mapped})["ice"], ["2026-12-14"])
        self.assertEqual(module({"source": {"streak_freezes": {"days": "2026-12-14"}}})["ice"], [])

    def test_chest_label_is_the_earned_copy(self):
        web = module({})
        self.assertEqual(web["chest"], "+1 muzlatish")
        for lang, values in web["copy"].items():
            catalog = json.loads((ROOT / f"localization/ui/{lang}/miniapp.json").read_text(encoding="utf-8"))
            self.assertEqual(catalog["messages"]["ui.course_v3.chestT.copy1.freeze"], values[1])

    def test_lesson_home_and_chest_paths(self):
        source = MODULE.read_text(encoding="utf-8")
        self.assertIn('earned = gamification && Number(gamification.freeze_earned) === 1 ? 1 : 0;', source)
        self.assertIn("if (kept && Number(kept.streak) === Number(streak.now))", source)
        self.assertIn("if (offer) { renderRepair(offer); return; }", source)
        self.assertIn("{ streak_repair: true }", source)
        host = HOST.read_text(encoding="utf-8")
        self.assertIn("if(MAP&&MAP.progress&&d.streak_freezes)MAP.progress.streak_freezes=d.streak_freezes;", host)
        self.assertIn("App.renderChestOverlay(Number(d.reward_value||0),d);", host)
        self.assertIn("var type=receipt&&receipt.reward_type;", host)
        self.assertIn('type==="freeze"?ct.freeze', host)
        self.assertIn("week_activity_dates:g.week_activity_dates,streak_freezes:g.streak_freezes,journey:streakStep(g)};", host)
        self.assertEqual(host.count('"week_activity_dates","streak_freezes","streak_repair","streak_journey"]'), 2)
        self.assertNotIn('"energy"', host[host.find("renderChestOverlay"):host.find("renderChestOverlay") + 2000])



class FreezeAndroidCopyTests(unittest.TestCase):
    """The Android app ships the same owner strings as the web module."""

    def test_android_strings_match_the_web_copy(self):
        import xml.etree.ElementTree as ET

        res = ROOT / "android/app/src/main/res"
        web = module({})["copy"]
        for lang, folder in (("uz", "values"), ("ru", "values-ru"), ("tj", "values-tg")):
            strings = {
                node.get("name"): (node.text or "").replace("\\'", "'")
                for node in ET.parse(res / folder / "moments.xml").getroot().iter("string")
            }
            used, earned, line, repair, repaired = web[lang]
            self.assertEqual(strings["moments_line_freeze"], used, lang)
            self.assertEqual(strings["moments_freeze_earned"], earned, lang)
            self.assertEqual(strings["moments_repair_line"], line.replace("{n}", "%1$d"), lang)
            self.assertEqual(strings["moments_repair"], repair, lang)
            self.assertEqual(strings["moments_repaired"], repaired, lang)


if __name__ == "__main__":
    unittest.main()
