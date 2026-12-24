"""ALR-16b: the daily streak moment's copy, line rotation and plural label.

The browser flow is covered in tests/e2e/test_lesson_streak_celebration.py;
this runs the shipped module in Node to pin the owner's exact strings.
"""
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "app/static/course_v3_data/course-moments.js"
COURSE = ROOT / "app/static/course-v3.html"
ANDROID = ROOT / "android/app/src/main/java/com/pomp/hskai/feature/moments/StreakMoments.kt"
RU_PLURAL = {"streakDisplay.one": "день в ударе!", "streakDisplay.few": "дня в ударе!",
             "streakDisplay.many": "дней в ударе!"}


def run_module(lang, counts):
    script = r'''
const vm=require("vm"),arg=JSON.parse(require("fs").readFileSync(0,"utf8"));
const window={LANG:arg.lang,courseMessage:(k,f)=>arg.lang==="ru"&&arg.ru[k]||f};
vm.runInNewContext(arg.src,{window,document:{getElementById:()=>null}});
const M=window.HSKMoments;
process.stdout.write(JSON.stringify({copy:M._copy[arg.lang],
  rows:arg.counts.map(n=>({n,line:M._daily.line(n),label:M._daily.label(n)}))}));
'''
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True,
                            input=json.dumps({"src": MODULE.read_text(encoding="utf-8"), "lang": lang,
                                              "counts": counts, "ru": RU_PLURAL}))
    return json.loads(result.stdout)


class DailyStreakMomentTests(unittest.TestCase):
    LINES = {
        "uz": {1: "Kuniga bitta dars yetadi!", 2: "Qaytishingizni bilardim! Ertaga ham kutaman.",
               3: "Zo'r ketyapsiz! Ertaga ham shunday.", 4: "Olov kuchayyapti!",
               5: "Har kuni bir qadam — ana natija!", 6: "Sizdan faxrlanaman!"},
        "ru": {1: "Хватит одного урока в день!", 2: "Я знал, что вы вернётесь! Жду вас и завтра.",
               3: "Отличный темп! Завтра так же.", 4: "Огонь разгорается!",
               5: "Шаг за шагом — вот результат!", 6: "Горжусь вами!"},
        "tj": {1: "Рӯзе як дарс кифоя!", 2: "Медонистам, ки бармегардед! Фардо ҳам интизорам.",
               3: "Олӣ меравед! Фардо ҳам ҳамин тавр.", 4: "Оташ қавитар мешавад!",
               5: "Ҳар рӯз як қадам — ана натиҷа!", 6: "Аз шумо фахр мекунам!"},
    }
    BUTTONS = {"uz": ("Ertagacha!", "Qaytaman!"), "ru": ("До завтра!", "Я вернусь!"),
               "tj": ("То фардо!", "Бармегардам!")}

    def test_lines_rotate_by_day_in_every_language(self):
        for lang, lines in self.LINES.items():
            out = run_module(lang, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
            got = {row["n"]: row["line"] for row in out["rows"]}
            with self.subTest(lang=lang):
                for n, text in lines.items():
                    self.assertEqual(got[n], text)
                # From day 3 the four lines repeat by n % 4.
                self.assertEqual([got[n] for n in (7, 8, 9, 10)], [got[n] for n in (3, 4, 5, 6)])
                first, back = self.BUTTONS[lang]
                self.assertEqual(out["copy"]["tomorrow"], first)
                self.assertEqual(out["copy"]["back"], back)

    def test_russian_label_follows_the_course_plural_rule(self):
        out = run_module("ru", [1, 2, 5, 6, 11, 12, 21, 22, 25, 101, 111, 112])
        got = {row["n"]: row["label"] for row in out["rows"]}
        self.assertEqual(got, {1: "день в ударе!", 2: "дня в ударе!", 5: "дней в ударе!", 6: "дней в ударе!",
                               11: "дней в ударе!", 12: "дней в ударе!", 21: "день в ударе!",
                               22: "дня в ударе!", 25: "дней в ударе!", 101: "день в ударе!",
                               111: "дней в ударе!", 112: "дней в ударе!"})

    def test_share_text_names_only_the_real_count(self):
        for lang in ("uz", "ru", "tj"):
            with self.subTest(lang=lang):
                self.assertEqual(re.findall(r"\{(\w+)\}", run_module(lang, [])["copy"]["shareDay"]), ["n", "label"])

    def test_course_hook_and_fallback_copy(self):
        source = COURSE.read_text(encoding="utf-8")
        self.assertIn("HSKMoments.takeOver(next,ps)||HSKMoments.daily(next,ps)", source)
        for text in ("Uch kun ketma-ket!", "Три дня подряд!", "Се рӯз пайдарпай!",
                     "Ikki hafta ketma-ket!", "Две недели подряд!", "Ду ҳафта пайдарпай!"):
            self.assertIn(text, source)
        # The unprovable claims are gone from the fallback.
        for text in ("har o'ninchi", "один из десяти", "аз даҳ нафар", "Большинство сходит"):
            self.assertNotIn(text, source)

    def test_android_keeps_the_swipe_words_at_the_web_height(self):
        web, android = MODULE.read_text(encoding="utf-8"), ANDROID.read_text(encoding="utf-8")
        waits = re.search(r"\.mo-hero\{[^}]*translateY\((\d+)px\)", web).group(1)
        gap = re.search(r"\.mo-hint\{margin-top:(\d+)px", web).group(1)
        self.assertGreater(int(gap), int(waits), "the words would lie on the flame")
        self.assertIn(f"val heroRest = if (lit) 0.dp else {waits}.dp", android)
        self.assertIn(f"Spacer(Modifier.weight(1f, fill = false).height({gap}.dp))", android)


if __name__ == "__main__":
    unittest.main()
