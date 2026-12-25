"""Talaffuz bahosi: eshitilgan matn tovush, ohang va tartib bo'yicha solishtiriladi."""
import json
import re
import time
import unittest
from pathlib import Path

from app.services.pronunciation_scoring import pronunciation_score
from app.services.voice_practice_service import PRONOUNCE_PASS_SCORE

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"


def course_phrases():
    """Every phrase that a lesson card or the practice section can ask for."""
    found = set()

    def walk(value):
        if isinstance(value, dict):
            if value.get("type") == "pronunciation" and value.get("phrase"):
                found.add((value["phrase"], value.get("pinyin") or ""))
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for path in (STATIC / "course_v3_data").glob("*hsk*/lesson_*.json"):
        walk(json.loads(path.read_text(encoding="utf-8")))
    for name in ("hsk-words.js", "course_v3_data/hsk30-words.js"):
        found.update(re.findall(r'"h":"([^"]+)","p":"([^"]*)"', (STATIC / name).read_text(encoding="utf-8")))
    return sorted(found)


class PronunciationScoreTests(unittest.TestCase):
    def _check(self, cases):
        for target, pinyin, heard, expected in cases:
            with self.subTest(target=target, heard=heard):
                self.assertEqual(expected, pronunciation_score(target, heard, pinyin))

    def test_the_same_sound_is_right_however_it_is_written(self):
        self._check([
            ("她", "tā", "他", 100), ("在", "zài", "再", 100), ("做", "zuò", "作", 100),
            ("看电影", "kàn diànyǐng", "看店影", 100),
            ("买", "mǎi", "買", 100), ("你好吗？", "nǐ hǎo ma", "你好嗎", 100),
            ("他", "tā", "tā", 100), ("他", "tā", "ta", 100), ("你好", "nǐ hǎo", "ni3 hao3", 100),
            ("哪儿", "nǎr", "nǎr", 100), ("T恤", "T xù", "T恤", 100),
            # Tone changes in speech: 你好 is said ní hǎo, 一起 is said yìqǐ.
            ("你好", "nǐ hǎo", "ní hǎo", 100), ("一起", "yīqǐ", "yìqǐ", 100),
        ])

    def test_a_wrong_tone_is_noticed_and_does_not_pass_a_short_word(self):
        self._check([
            ("买", "mǎi", "卖", 50), ("他", "tā", "tà", 50), ("好", "hǎo", "号", 50),
            ("老师", "lǎoshī", "老是", 55), ("爸爸", "bàba", "八八", 55),
        ])
        # One tone of three syllables is a small slip.
        self.assertGreaterEqual(pronunciation_score("图书馆", "图书关", "túshūguǎn"), PRONOUNCE_PASS_SCORE)
        self.assertLess(pronunciation_score("图书馆", "图书关", "túshūguǎn"), 100)

    def test_other_words_and_another_order_are_wrong(self):
        self._check([
            ("是", "shì", "不是", 50), ("喝", "hē", "不想喝水", 25), ("喝", "hē", "很", 0),
            ("喝", "hē", "hen", 0), ("四", "sì", "是", 0), ("你好", "nǐ hǎo", "好你", 50),
            ("苹果", "píngguǒ", "香蕉", 0), ("谢谢", "xièxie", "谢", 50),
        ])

    def test_repeating_the_word_or_a_filler_does_not_spoil_the_answer(self):
        self._check([
            ("你好", "nǐ hǎo", "你好，你好。", 100), ("谢谢", "xièxie", "谢谢谢谢谢谢", 100),
            ("你好", "nǐ hǎo", "嗯，你好。", 100),
        ])

    def test_numbers_are_read_as_they_are_said(self):
        self._check([
            ("二", "èr", "2", 100), ("十", "shí", "10", 100), ("八点", "bā diǎn", "8点", 100),
            ("八点", "bā diǎn", "8:00", 100), ("两点半", "liǎng diǎn bàn", "2:30", 100),
            ("两点", "liǎng diǎn", "2点", 100), ("一百零五", "yìbǎi líng wǔ", "105", 100),
            ("两百", "liǎng bǎi", "200", 100), ("二零二四年", "", "2024年", 100),
            ("今天9月8号。", "Jīntiān jiǔ yuè bā hào.", "今天九月八号", 100),
            ("二", "èr", "3", 0),
        ])

    def test_no_chinese_means_no_verdict(self):
        for heard in ("", "  ", "。！", "Thank you.", "Хуагу", "嗯"):
            with self.subTest(heard=heard):
                self.assertIsNone(pronunciation_score("你好", heard, "nǐ hǎo"))

    def test_every_course_phrase_is_right_as_characters_and_as_pinyin(self):
        phrases = course_phrases()
        self.assertGreater(len(phrases), 1500)
        wrong = [(target, heard) for target, pinyin in phrases for heard in (target, pinyin)
                 if heard and pronunciation_score(target, heard, pinyin) != 100]
        self.assertEqual([], wrong)

    def test_a_long_transcript_does_not_hold_the_server(self):
        started = time.monotonic()
        self.assertLess(pronunciation_score("你" * 120, "你好" * 5000), PRONOUNCE_PASS_SCORE)
        self.assertLess(pronunciation_score("好", "你好" * 5000), PRONOUNCE_PASS_SCORE)
        self.assertLess(time.monotonic() - started, 2)


if __name__ == "__main__":
    unittest.main()
