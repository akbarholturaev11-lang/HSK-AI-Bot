"""A character's own syllable is read from the lesson's pinyin or not at all."""
from __future__ import annotations

import json
import unittest
from collections import defaultdict

from app.services.course_lesson_plan_service import COURSE_V3_DATA_ROOT
from app.services.pinyin_syllables import characters, syllables, toneless

# Characters the course really reads in more than one way.
TWO_READINGS = set("的儿了大和觉都得乐长还行便着地差重调")


class PinyinSyllableTests(unittest.TestCase):
    def test_joined_pinyin_is_split_by_character(self):
        for zh, pinyin, expected in (
            ("对不起", "duìbuqǐ", "duì bu qǐ"),
            ("没关系！", "Méi guānxi!", "méi guān xi"),
            ("去年", "qùnián", "qù nián"),
            ("参观", "cānguān", "cān guān"),
            ("女儿", "nǚ'ér", "nǚ ér"),
            ("有空儿", "yǒu kòngr", "yǒu kòng r"),
            ("旅游", "lǚyóu", "lǚ yóu"),
            ("耳朵", "ěrduo", "ěr duo"),
            ("不但……而且……", "bùdàn... érqiě...", "bù dàn ér qiě"),
        ):
            self.assertEqual(" ".join(syllable for _, syllable in syllables(zh, pinyin)), expected)

    def test_a_doubtful_text_is_refused(self):
        for zh, pinyin in (("谁", "shéi/shuí"), ("28块。", "Èrshíbā kuài."), ("AI小语", "AI Xiǎoyǔ"), ("你好", ""),
                           ("你好", None), ("你好", "nǐ"), ("你", "nǐ hǎo"), ("", ""), ("你好", "hello"), ("聊天(儿)", "liáo tiān(r)")):
            self.assertIsNone(syllables(zh, pinyin), (zh, pinyin))

    def test_toneless_and_characters(self):
        self.assertEqual([toneless(text) for text in ("hǎo", "nǚ", "Méi", "bu", "")], ["hao", "nü", "mei", "bu", ""])
        self.assertEqual([characters(text) for text in ("没关系！", "A你", None, "你 好")], ["没关系", "", "", "你好"])

    def test_every_word_of_the_course_reads_the_way_its_characters_do(self):
        """No split invents a reading: one sound per character over seven courses, but for the real exceptions."""
        readings, refused, total = defaultdict(set), [], 0
        for path in sorted(COURSE_V3_DATA_ROOT.glob("*/lesson_*.json")):
            for word in json.loads(path.read_text(encoding="utf-8")).get("active_words") or []:
                total += 1
                pairs = syllables(word["zh"], word["pinyin"])
                if pairs is None:
                    refused.append(word["zh"])
                for char, syllable in pairs or ():
                    readings[char].add(toneless(syllable))
        self.assertGreater(total, 2_000)
        self.assertLessEqual(set(refused), {"谁", "边", "聊天(儿)"})
        self.assertLessEqual({char for char, sounds in readings.items() if len(sounds) > 1}, TWO_READINGS)


if __name__ == "__main__":
    unittest.main()
