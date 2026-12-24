"""ALR-19/20/30: the year-in-review and month-recap story cards of the shared web
module (Telegram and PWA), run in Node.

Pins the owner's short copy in UZ, RU and TJ (one sentence with the figure
highlighted, one short quip), the period words, the skipped zero cards, the
Russian plural forms, the first-person share line and the card colours chosen
by meaning (owner 2026-12-15).
"""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "app/static/course_v3_data/course-moments.js"
COURSE = ROOT / "app/static/course-v3.html"

YEAR = {"year": 2026, "key": "year:2026", "days": 42, "lessons": 21, "xp": 1350, "words": 7,
        "longest_streak": 14, "level": "HSK 4 上", "top_month": 3, "persona": "streak"}
MONTH = {"kind": "recap", "key": "month:2026-11", "period": "month", "start": "2026-11-01", "end": "2026-11-25",
         "days": 21, "lessons": 22, "xp": 1500, "words": 31, "longest_streak": 11}


def run(lang, kind, data):
    script = r'''
const vm=require("vm"),arg=JSON.parse(require("fs").readFileSync(0,"utf8"));
const window={LANG:arg.lang};
vm.runInNewContext(arg.src,{window,document:{getElementById:()=>null}});
const S=window.HSKMoments._story,list=S.cards(arg.kind,arg.data);
process.stdout.write(JSON.stringify({
  valid:{year:S.valid.year(Object.assign({kind:"year"},arg.data)),recap:S.valid.recap(arg.data)},
  cards:list.map(c=>({card:c.card,big:c.big||"",line:S.line(c),quip:c.quip||"",share:S.share(arg.kind,arg.data,c),
    tiles:(c.tiles||[]).map(t=>t.n+" "+t.label)}))}));
'''
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True,
                            input=json.dumps({"src": MODULE.read_text(encoding="utf-8"), "lang": lang,
                                              "kind": kind, "data": data}))
    return json.loads(result.stdout)


class YearCardTests(unittest.TestCase):
    LINES = {
        "uz": ["Yilingizni ko'rib chiqamiz!", "Bu yil 42 kun o'qidingiz.", "Bu yil 21 ta dars o'tdingiz.",
               "Bu yil 1 350 XP to'pladingiz.", "Bu yil 7 ta yangi so'z o'rgandingiz.", "Eng uzun seriya — 14 kun.",
               "Hozir siz HSK 4 上 darajasidasiz.", "Moment keldi. Natijani ochamizmi?", "Bu yilgi unvoningiz",
               "Yilingizni ulashing!"],
        "ru": ["Посмотрим ваш год!", "В этом году вы занимались 42 дня.", "В этом году вы прошли 21 урок.",
               "В этом году вы набрали 1 350 XP.", "В этом году вы выучили 7 новых слов.",
               "Самая длинная серия — 14 дней.", "Сейчас ваш уровень — HSK 4 上.", "Момент настал. Откроем итог?",
               "Ваше звание года", "Поделитесь итогами года!"],
        "tj": ["Соли шуморо мебинем!", "Имсол 42 рӯз хондед.", "Имсол 21 дарс гузаштед.",
               "Имсол 1 350 XP ҷамъ кардед.", "Имсол 7 калимаи нав омӯхтед.", "Силсилаи дарозтарин — 14 рӯз.",
               "Ҳоло сатҳи шумо — HSK 4 上.", "Лаҳза расид. Натиҷаро мекушоем?", "Унвони шумо дар ин сол",
               "Натиҷаи солро мубодила кунед!"],
    }

    def test_every_card_uses_the_short_copy_in_every_language(self):
        for lang, lines in self.LINES.items():
            with self.subTest(lang=lang):
                out = run(lang, "year", YEAR)
                self.assertEqual([c["card"] for c in out["cards"]],
                                 ["intro", "days", "lessons", "xp", "words", "streak", "level", "reveal", "persona",
                                  "share"])
                self.assertEqual([c["line"].replace(" ", " ") for c in out["cards"]], lines)
                self.assertEqual(out["cards"][0]["big"], "2026")

    def test_the_persona_card_names_the_title_and_comes_after_the_reveal(self):
        out = run("uz", "year", YEAR)
        self.assertEqual(out["cards"][8]["big"], "Olov qo'riqchisi")
        self.assertEqual(out["cards"][8]["share"], "Men — Olov qo'riqchisi!")

    def test_zero_cards_are_skipped_and_numbers_are_the_servers(self):
        sparse = dict(YEAR, xp=0, words=0, longest_streak=1, level=None, persona=None)
        out = run("uz", "year", sparse)
        self.assertEqual([c["card"] for c in out["cards"]], ["intro", "days", "lessons", "share"])
        self.assertEqual(out["cards"][-1]["tiles"], ["42 kun", "21 dars"])

    def test_russian_forms_follow_the_plural_rule(self):
        for n, word in ((1, "день"), (3, "дня"), (11, "дней"), (21, "день"), (25, "дней")):
            out = run("ru", "year", dict(YEAR, days=n))
            self.assertEqual(out["cards"][1]["line"], f"В этом году вы занимались {n} {word}.")

    def test_the_share_line_is_first_person_with_real_numbers(self):
        out = run("uz", "year", YEAR)
        self.assertEqual([c["share"].replace(" ", " ") for c in out["cards"][1:5]],
                         ["Bu yil 42 kun xitoy tilini o'qidim!", "Bu yil 21 ta dars o'tdim!",
                          "Bu yil 1 350 XP to'pladim!", "Bu yil 7 ta xitoycha so'z o'rgandim!"])
        self.assertEqual(run("ru", "year", YEAR)["cards"][-1]["share"], "В этом году: 42 дня китайского!")
        self.assertEqual(run("tj", "year", YEAR)["cards"][-1]["share"], "Имсол 42 рӯз забони чинӣ хондам!")

    def test_the_pwa_reaches_the_review_through_its_own_route(self):
        self.assertIn('"/api/v3/year-review":"/api/v3/pwa/year-review"', COURSE.read_text(encoding="utf-8"))


class MonthCardTests(unittest.TestCase):
    EDGES = {
        "uz": ("Noyabr", "Oyingizni ko'rib chiqamiz!", "Noyabrda 21 kun o'qidingiz.", "Oyingizni ulashing!",
               "Noyabrda 22 ta dars o'tdim!"),
        "ru": ("Ноябрь", "Посмотрим ваш месяц!", "В ноябре вы занимались 21 день.", "Поделитесь итогами месяца!",
               "В ноябре: 22 урока китайского!"),
        "tj": ("Ноябр", "Моҳи шуморо мебинем!", "Дар ноябр 21 рӯз хондед.", "Натиҷаи моҳро мубодила кунед!",
               "Дар ноябр 22 дарс гузаштам!"),
    }

    def test_the_month_uses_its_name_and_the_short_copy_in_every_language(self):
        for lang, (name, intro, days, summary, share) in self.EDGES.items():
            with self.subTest(lang=lang):
                out = run(lang, "month", MONTH)
                self.assertTrue(out["valid"]["recap"])
                self.assertEqual([c["card"] for c in out["cards"]],
                                 ["intro", "days", "lessons", "xp", "words", "streak", "share"])
                self.assertEqual((out["cards"][0]["big"], out["cards"][0]["line"]), (name, intro))
                self.assertEqual(out["cards"][1]["line"], days)
                self.assertEqual(out["cards"][-1]["line"], summary)
                self.assertEqual(out["cards"][2]["share"], share)

    def test_a_one_day_streak_and_zero_cards_are_skipped(self):
        out = run("uz", "month", dict(MONTH, words=0, longest_streak=1))
        self.assertEqual([c["card"] for c in out["cards"]], ["intro", "days", "lessons", "xp", "share"])

    def test_a_week_or_broken_moment_draws_nothing(self):
        for moment in (
            dict(MONTH, key="week:2026-12-07", period="week"), dict(MONTH, key="month:2026-11-01"),
            dict(MONTH, period="week"), dict(MONTH, start="1 Nov"), dict(MONTH, kind="year"),
        ):
            with self.subTest(moment=moment):
                out = run("uz", "month", moment)
                self.assertFalse(out["valid"]["recap"])
                self.assertEqual(out["cards"], [])


class StoryDesignTests(unittest.TestCase):
    SRC = MODULE.read_text(encoding="utf-8")

    def test_cards_change_by_vertical_swipe_without_a_next_button(self):
        self.assertIn("storyStep(dy < 0 ? 1 : -1)", self.SRC)
        self.assertIn('ov.classList.add("mo-mode", "mo-nocta", "mo-st-on")', self.SRC)
        self.assertIn("#levelup.mo-st-on #lu-cta{display:none}", self.SRC)

    def test_colours_follow_meaning_and_no_card_background_is_red(self):
        expected = {"intro": "blue", "days": "ice", "lessons": "jade", "xp": "gold", "words": "violet",
                    "streak": "flame", "level": "indigo", "reveal": "night"}
        for card, pal in expected.items():
            self.assertIn(f'{card}: ["{pal}"', self.SRC)
        self.assertNotIn("#E04A40", self.SRC[self.SRC.index("var ST_PAL"):self.SRC.index("var ST_CARD")])

    def test_the_panda_is_the_canonical_model(self):
        self.assertIn('H.pandaWardrobe("guide", spec[2], false)', self.SRC)
        self.assertIn("H.pandaRig(rig[0], rig[1])", self.SRC)

    def test_the_course_home_opens_the_story_once_and_the_map_keeps_the_badge(self):
        year = self.SRC.index("if (validYear(year) && !isHandled(year.key)) loadYear(year);")
        recap = self.SRC.index('else if (validRecap(year) && !isHandled(year.key)) renderStory("month", year, closeOverlay);')
        self.assertLess(year, recap)
        self.assertIn("HSKMoments.badgeHtml?HSKMoments.badgeHtml()", COURSE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
