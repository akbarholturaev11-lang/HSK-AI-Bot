"""ALR-19: the year-in-review story cards in the shared web module (Telegram and PWA).

Runs the shipped course-moments.js in Node to pin the owner's exact strings,
the skipped zero cards, the Russian plural forms and the real-number share text.
The browser flow is listed for a local run in the OpenSpec change's tasks.md.
"""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "app/static/course_v3_data/course-moments.js"
COURSE = ROOT / "app/static/course-v3.html"

FULL = {"year": 2026, "key": "year:2026", "days": 42, "lessons": 21, "xp": 1350, "words": 7,
        "longest_streak": 14, "level": "HSK 4 上", "top_month": 3, "persona": "streak"}


def cards(lang, review):
    script = r'''
const vm=require("vm"),arg=JSON.parse(require("fs").readFileSync(0,"utf8"));
const window={LANG:arg.lang};
vm.runInNewContext(arg.src,{window,document:{}});
const Y=window.HSKMoments._year,list=Y.cards(arg.review);
process.stdout.write(JSON.stringify({copy:window.HSKMoments._copy[arg.lang].year,
  cards:list.map(c=>Object.assign({share:Y.shareText(arg.review,c)},c))}));
'''
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True,
                            input=json.dumps({"src": MODULE.read_text(encoding="utf-8"), "lang": lang,
                                              "review": review}))
    return json.loads(result.stdout)


class YearReviewCardTests(unittest.TestCase):
    LINES = {
        "uz": ["2026-yil natijalaringizni ko'ring!", "Bu yil 42 kun o'qidingiz.", "21 ta dars tugatdingiz.",
               "1350 XP to'pladingiz.", "7 ta yangi so'z o'rgandingiz.",
               "14 kun — bu yilgi eng uzun seriyangiz. Bundan ham uzoqroq bora olasizmi?",
               "Hozir siz HSK 4 上 darajasidasiz.", "Moment keldi. Natijani ochamizmi?", "",
               "Natijalaringizni ulashing va yangi yilda ham o'qishda davom eting!"],
        "ru": ["Оцените свой прогресс за год!", "В этом году вы занимались 42 дня.", "Вы прошли 21 урок.",
               "Вы заработали 1350 XP.", "Вы выучили 7 новых слов.",
               "14 дней — ваш максимум ударного режима в этом году. Сможете продержаться ещё дольше?",
               "Сейчас ваш уровень — HSK 4 上.", "Момент настал. Готовы к развязке?", "",
               "Поделитесь своими успехами и продолжайте учёбу в новом году!"],
        "tj": ["Натиҷаҳои соли 2026-ро бинед!", "Имсол 42 рӯз хондед.", "21 дарс анҷом додед.",
               "1350 XP ҷамъ кардед.", "7 калимаи нав омӯхтед.",
               "14 рӯз — дарозтарин силсилаи шумо имсол. Боз дуртар рафта метавонед?",
               "Ҳоло сатҳи шумо — HSK 4 上.", "Лаҳза расид. Натиҷаро мекушоем?", "",
               "Бо натиҷаҳоятон мубодила кунед ва дар соли нав ҳам хонданро идома диҳед!"],
    }
    PERSONA = {"uz": ("Dars ustasi", "Mashq chempioni", "Nutq ustasi", "Olov qo'riqchisi"),
               "ru": ("Мастер уроков", "Чемпион практики", "Мастер речи", "Хранитель огня"),
               "tj": ("Устоди дарсҳо", "Қаҳрамони машқ", "Устоди нутқ", "Посбони оташ")}
    START = {"uz": "Boshladik", "ru": "Поехали", "tj": "Оғоз"}

    def test_every_card_uses_the_owners_copy_in_every_language(self):
        for lang, lines in self.LINES.items():
            with self.subTest(lang=lang):
                out = cards(lang, FULL)
                self.assertEqual([c["card"] for c in out["cards"]],
                                 ["intro", "days", "lessons", "xp", "words", "streak", "level", "reveal", "persona",
                                  "share"])
                self.assertEqual([c["line"] for c in out["cards"]], lines)
                self.assertEqual(out["cards"][8]["big"], self.PERSONA[lang][3])
                self.assertEqual(out["copy"]["start"], self.START[lang])
                self.assertEqual(tuple(out["copy"]["persona"][k] for k in ("lessons", "practice", "voice", "streak")),
                                 self.PERSONA[lang])

    def test_zero_cards_are_skipped_and_numbers_are_the_servers(self):
        review = dict(FULL, lessons=0, words=0, level=None, persona=None)
        out = cards("uz", review)["cards"]
        self.assertEqual([c["card"] for c in out], ["intro", "days", "xp", "streak", "reveal", "share"])
        self.assertEqual([c["big"] for c in out[1:4]], ["42", "1350", "14"])
        self.assertEqual([(t["card"], t["n"]) for t in out[-1]["tiles"]], [("days", 42), ("xp", 1350), ("streak", 14)])
        # A broken or empty review draws nothing at all.
        self.assertEqual(cards("uz", {"key": "year:2026"})["cards"], [])

    def test_russian_forms_follow_the_plural_rule(self):
        got = {}
        for n in (1, 2, 5, 11, 21, 22, 25, 111):
            out = cards("ru", dict(FULL, days=n, lessons=n, words=n, longest_streak=n))["cards"]
            got[n] = [c["line"] for c in out[1:6] if c["card"] != "xp"]
        self.assertEqual(got[1][0], "В этом году вы занимались 1 день.")
        self.assertEqual(got[22][1], "Вы прошли 22 урока.")
        self.assertEqual(got[25][2], "Вы выучили 25 новых слов.")
        self.assertEqual(got[21][2], "Вы выучили 21 новое слово.")
        self.assertEqual(got[11][3][:8], "11 дней ")
        self.assertEqual(got[2][3][:6], "2 дня ")

    def test_share_text_carries_only_real_numbers(self):
        out = cards("uz", FULL)["cards"]
        self.assertEqual(out[1]["share"], "Xitoy tili, 2026: Bu yil 42 kun o'qidingiz.")
        self.assertEqual(out[-1]["share"], "Xitoy tili, 2026: 42 kun · 21 dars · 1350 XP · 7 so'z")
        self.assertEqual(cards("ru", FULL)["cards"][-1]["share"],
                         "Китайский, 2026: 42 дня · 21 урок · 1350 XP · 7 слов")

    def test_the_pwa_reaches_the_review_through_its_own_route(self):
        self.assertIn('"/api/v3/year-review":"/api/v3/pwa/year-review"', COURSE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
