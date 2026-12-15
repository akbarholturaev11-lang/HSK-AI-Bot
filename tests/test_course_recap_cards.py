"""ALR-20: the week's and the month's recap cards in the shared web module (Telegram and PWA).

Runs the shipped course-moments.js in Node to pin the owner's exact strings in
UZ, RU and TJ, the skipped zero cards, the Russian plural forms and the
real-number share text. The browser flow is listed for a local run in the
OpenSpec change's tasks.md.
"""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "app/static/course_v3_data/course-moments.js"

WEEK = {"kind": "recap", "key": "week:2026-12-07", "period": "week", "start": "2026-12-07", "end": "2026-12-13",
        "days": 5, "lessons": 3, "xp": 210, "words": 12, "longest_streak": 4}
MONTH = {"kind": "recap", "key": "month:2026-11", "period": "month", "start": "2026-11-01", "end": "2026-11-30",
         "days": 21, "lessons": 22, "xp": 1500, "words": 31, "longest_streak": 11}


def run(lang, moment):
    script = r'''
const vm=require("vm"),arg=JSON.parse(require("fs").readFileSync(0,"utf8"));
const window={LANG:arg.lang};
vm.runInNewContext(arg.src,{window,document:{}});
const R=window.HSKMoments._recap,list=R.cards(arg.moment);
process.stdout.write(JSON.stringify({valid:R.valid(arg.moment),
  cards:list.map(c=>Object.assign({share:R.shareText(arg.moment,c)},c))}));
'''
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True,
                            input=json.dumps({"src": MODULE.read_text(encoding="utf-8"), "lang": lang,
                                              "moment": moment}))
    return json.loads(result.stdout)


class RecapCardTests(unittest.TestCase):
    WEEK_LINES = {
        "uz": ["O'tgan haftangizga nazar tashlaymiz!", "O'tgan hafta 5 kun o'qidingiz.", "3 ta dars tugatdingiz.",
               "210 XP to'pladingiz.", "12 ta yangi so'z o'rgandingiz.", "4 kun ketma-ket o'qidingiz.",
               "Yangi haftada ham davom etamiz!"],
        "ru": ["Посмотрим на вашу прошлую неделю!", "На прошлой неделе вы занимались 5 дней.", "Вы прошли 3 урока.",
               "Вы заработали 210 XP.", "Вы выучили 12 новых слов.", "4 дня подряд без пропусков.",
               "Продолжаем и на новой неделе!"],
        "tj": ["Ба ҳафтаи гузаштаатон назар мекунем!", "Ҳафтаи гузашта 5 рӯз хондед.", "3 дарс анҷом додед.",
               "210 XP ҷамъ кардед.", "12 калимаи нав омӯхтед.", "4 рӯз пайдарпай хондед.",
               "Дар ҳафтаи нав ҳам идома медиҳем!"],
    }
    MONTH_EDGES = {
        "uz": ("O'tgan oyingizga nazar tashlaymiz!", "O'tgan oy 21 kun o'qidingiz.", "Yangi oyda ham davom etamiz!"),
        "ru": ("Посмотрим на ваш прошлый месяц!", "В прошлом месяце вы занимались 21 день.",
               "Продолжаем и в новом месяце!"),
        "tj": ("Ба моҳи гузаштаатон назар мекунем!", "Моҳи гузашта 21 рӯз хондед.", "Дар моҳи нав ҳам идома медиҳем!"),
    }

    def test_the_week_uses_the_owners_copy_in_every_language(self):
        for lang, lines in self.WEEK_LINES.items():
            with self.subTest(lang=lang):
                out = run(lang, WEEK)
                self.assertTrue(out["valid"])
                self.assertEqual([c["card"] for c in out["cards"]],
                                 ["intro", "days", "lessons", "xp", "words", "streak", "share"])
                self.assertEqual([c["line"] for c in out["cards"]], lines)
                self.assertEqual(out["cards"][0]["big"], "07.12–13.12")

    def test_the_month_uses_the_owners_copy_in_every_language(self):
        for lang, (intro, days, closing) in self.MONTH_EDGES.items():
            with self.subTest(lang=lang):
                out = run(lang, MONTH)["cards"]
                self.assertEqual((out[0]["big"], out[0]["line"], out[1]["line"], out[-1]["line"]),
                                 ("11.2026", intro, days, closing))

    def test_zero_cards_and_a_one_day_streak_are_skipped(self):
        out = run("uz", dict(WEEK, lessons=0, words=0, longest_streak=1))["cards"]
        self.assertEqual([c["card"] for c in out], ["intro", "days", "xp", "share"])
        self.assertEqual([(t["card"], t["n"]) for t in out[-1]["tiles"]], [("days", 5), ("xp", 210)])

    def test_russian_forms_follow_the_plural_rule(self):
        def lines(n):
            return [c["line"] for c in run("ru", dict(WEEK, days=n, longest_streak=n))["cards"]
                    if c["card"] in ("days", "streak")]
        self.assertEqual(lines(2), ["На прошлой неделе вы занимались 2 дня.", "2 дня подряд без пропусков."])
        self.assertEqual(lines(7)[1], "7 дней подряд без пропусков.")
        self.assertEqual(run("ru", dict(MONTH, days=21, longest_streak=21))["cards"][5]["line"],
                         "21 день подряд без пропусков.")

    def test_share_text_carries_only_real_numbers(self):
        out = run("uz", WEEK)["cards"]
        self.assertEqual(out[0]["share"], "Xitoy tili, o'tgan hafta: 07.12–13.12")
        self.assertEqual(out[-1]["share"], "Xitoy tili, o'tgan hafta: 5 kun · 3 dars · 210 XP · 12 so'z")
        self.assertEqual(run("ru", MONTH)["cards"][-1]["share"],
                         "Китайский, прошлый месяц: 21 день · 22 урока · 1500 XP · 31 слово")
        self.assertEqual(run("tj", WEEK)["cards"][1]["share"],
                         "Забони чинӣ, ҳафтаи гузашта: Ҳафтаи гузашта 5 рӯз хондед.")

    def test_a_broken_moment_draws_nothing(self):
        for moment in (
            dict(WEEK, key="week:2026-12"), dict(WEEK, period="month"), dict(WEEK, start="7 Dec"),
            dict(WEEK, kind="year"), {"kind": "recap", "key": "week:2026-12-07"},
        ):
            with self.subTest(moment=moment):
                out = run("uz", moment)
                self.assertFalse(out["valid"])
                self.assertEqual(out["cards"], [])

    def test_the_course_home_offers_the_recap_after_the_year(self):
        src = MODULE.read_text(encoding="utf-8")
        year = src.index("if (validYear(year) && !isHandled(year.key)) loadYear(year);")
        recap = src.index("else if (validRecap(year) && !isHandled(year.key)) renderRecap(year, closeOverlay);")
        self.assertLess(year, recap)


if __name__ == "__main__":
    unittest.main()
