"""ALR-21: the HSK level-up moment and the daily goal beat in the shared web module.

Runs the shipped course-moments.js in Node with a small DOM stand-in to pin the
owner's exact strings in UZ, RU and TJ, that the goal beat shows only the
server's numbers and only once a day, and that the host falls back to the old
level card when the module cannot draw. The browser flow (Telegram host and
PWA) is listed for a local run in the OpenSpec change's tasks.md.
"""
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "app/static/course_v3_data/course-moments.js"
HOST = ROOT / "app/static/course-v3.html"

SCRIPT = r'''
const vm=require("vm"),arg=JSON.parse(require("fs").readFileSync(0,"utf8"));
function node(id){return {id,children:[],attrs:{},innerHTML:"",textContent:"",style:{setProperty(){},removeProperty(){}},
  classList:{s:new Set(),add(...a){a.forEach(x=>this.s.add(x))},remove(...a){a.forEach(x=>this.s.delete(x))},contains(x){return this.s.has(x)}},
  setAttribute(k,v){this.attrs[k]=v},removeAttribute(k){delete this.attrs[k]},addEventListener(){},focus(){},
  appendChild(c){this.children.push(c);c.isConnected=true;byId[c.id]=c;return c},remove(){this.isConnected=false;delete byId[this.id]},
  querySelector(){return null},isConnected:true};}
const byId={levelup:node("levelup"),"lu-stage":node("lu-stage"),"lu-cta":node("lu-cta")};
const head=node("head"),body=node("body");
const document={body,head,getElementById(id){return byId[id]||null},createElement(t){return node("")},
  querySelector(){return null},addEventListener(){}};
const calls=[],store={};
const window={LANG:arg.lang,_pendingStreak:arg.streak||null,
  App:{showStreakScreen(){calls.push("streak")},closeLevelUp(){calls.push("close")}},
  sessionStorage:{getItem(k){return store[k]||null},setItem(k,v){store[k]=v}},
  matchMedia(){return {matches:true}},setTimeout(){return 0},clearTimeout(){}};
vm.runInNewContext(arg.src,{window,document,setTimeout(){return 0},clearTimeout(){},console});
const M=window.HSKMoments,out={};
if(arg.level!==undefined){
  out.shown=M.levelUp(arg.level);
  out.stage=byId["lu-stage"].innerHTML;out.cta=byId["lu-cta"].textContent;
  if(out.shown&&byId["lu-cta"].onclick)byId["lu-cta"].onclick({stopPropagation(){}});
  out.calls=calls;
}
if(arg.beats){
  out.beats=arg.beats.map(g=>{M.capture(g);const b=byId["mo-beat"];const r=b?b.innerHTML:null;if(b)b.remove();return r;});
  out.valid=arg.beats.map(g=>M._beat.valid(g.daily_goal_reached));
}
process.stdout.write(JSON.stringify(out));
'''


def run(lang, **arg):
    payload = dict(arg, lang=lang, src=MODULE.read_text(encoding="utf-8"))
    result = subprocess.run(["node", "-e", SCRIPT], capture_output=True, text=True, timeout=30, check=True,
                            input=json.dumps(payload))
    return json.loads(result.stdout)


class LevelUpMomentTests(unittest.TestCase):
    TITLES = {"uz": ("HSK 2 ochildi!", "Davom etish"), "ru": ("Открыт HSK 2!", "Продолжить"),
              "tj": ("HSK 2 кушода шуд!", "Идома")}

    def test_the_moment_uses_the_owners_title_in_every_language(self):
        for lang, (title, cta) in self.TITLES.items():
            with self.subTest(lang=lang):
                out = run(lang, level="HSK 2")
                self.assertTrue(out["shown"])
                self.assertIn(title, out["stage"])
                self.assertIn('data-card="level-up"', out["stage"])
                self.assertEqual(out["cta"], cta)
                self.assertEqual(out["calls"], ["close"])

    def test_an_extended_streak_goes_on_to_the_streak_screen(self):
        out = run("uz", level="HSK 3", streak={"extended": True, "now": 4})
        self.assertEqual(out["calls"], ["streak"])

    def test_no_label_leaves_the_old_level_card(self):
        self.assertFalse(run("uz", level="  ")["shown"])

    def test_the_host_falls_back_to_the_old_card(self):
        html = HOST.read_text(encoding="utf-8")
        self.assertRegex(html, re.escape(
            'if(nxt){if(!(window.HSKMoments&&HSKMoments.levelUp(courseLevelLabel(nxt))))App.showLevelUp("level",d);'))
        self.assertIn('if(pending){App.showLevelUp("level",d);return;}', html)


class GoalBeatTests(unittest.TestCase):
    LINES = {"uz": "Bugungi maqsad bajarildi!", "ru": "Цель на сегодня выполнена!", "tj": "Мақсади имрӯза иҷро шуд!"}

    def test_the_beat_shows_the_server_numbers_once_a_day(self):
        for lang, line in self.LINES.items():
            with self.subTest(lang=lang):
                reached = {"local_date": "2026-12-16", "daily_goal_reached": {"goal": 30, "xp": 40}}
                again = {"local_date": "2026-12-16", "daily_goal_reached": {"goal": 30, "xp": 60}}
                tomorrow = {"local_date": "2026-12-17", "daily_goal_reached": {"goal": 30, "xp": 30}}
                out = run(lang, beats=[reached, again, tomorrow])
                self.assertIn(line, out["beats"][0])
                self.assertIn("40 / 30 XP", out["beats"][0])
                self.assertIsNone(out["beats"][1])
                self.assertIn("30 / 30 XP", out["beats"][2])

    def test_shared_tab_scopes_history_by_host_and_learner_without_storing_ids(self):
        # Reuse the host scope and expose only the private ledger in this test VM.
        host = re.search(r"function localUserScope\(\)\{.*?\n\}", HOST.read_text(), re.S).group(0)
        src = MODULE.read_text().replace("root.HSKMoments = {",
            "root.testLedger = {ledger,isHandled,markHandled}; root.HSKMoments = {")
        script = r"""
const vm = require("vm"), assert = require("assert").strict;
const {host, src} = JSON.parse(require("fs").readFileSync(0, "utf8"));
const store = new Map([["hsk_moments_handled_v1",'["year:2026"]']]);
function openTab(pwa, id, storage=true) {
  const w = {PWA_COURSE_HOST:pwa, PWA_COURSE_USER_ID:id, tg:{initDataUnsafe:{user:{id}}},
    document:{getElementById:()=>null}, TextEncoder, crypto:require("crypto").webcrypto,
    sessionStorage:storage?{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)}:null};
  w.window=w;
  vm.runInNewContext(host+"\n"+src,w);
  return w;
}
(async()=>{
  for (const storage of [true,false]) {
    const w=openTab(true,825531121,storage), l=w.testLedger, k="year:2026";
    assert.equal(l.isHandled(k),false);
    l.markHandled(k);
    await l.ledger().ready;
    assert.equal(l.isHandled(k),true);
    w.PWA_COURSE_USER_ID=825531122;
    await l.ledger().ready;
    assert.equal(l.isHandled(k),false);
    w.PWA_COURSE_USER_ID=825531121;
    assert.equal(l.isHandled(k),true);
    if(storage) {
      const reload=openTab(true,825531121).testLedger;
      await reload.ledger().ready;
      assert.equal(reload.isHandled(k),true);
      const tg=openTab(false,825531121).testLedger;
      await tg.ledger().ready;
      assert.equal(tg.isHandled(k),false);
      tg.markHandled(k);
      assert.equal(tg.isHandled(k),true);
    }
  }
  assert.ok(!JSON.stringify([...store]).includes("82553112"));
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        subprocess.run(["node", "-e", script], input=json.dumps({"src": src, "host": host}),
                       text=True, timeout=30, check=True)

    def test_nothing_without_real_numbers(self):
        cases = [{"local_date": "2026-12-16", "daily_goal_reached": None},
                 {"local_date": "2026-12-16", "daily_goal_reached": {"goal": 0, "xp": 10}},
                 {"local_date": "2026-12-16", "daily_goal_reached": {"goal": 30, "xp": 20}},
                 {"local_date": "2026-12-16"}]
        out = run("uz", beats=cases)
        self.assertEqual(out["beats"], [None] * 4)
        self.assertEqual(out["valid"], [False] * 4)


if __name__ == "__main__":
    unittest.main()
