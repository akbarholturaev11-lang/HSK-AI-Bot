"""NXT-001 2.11: the device grades with the server's exact rule.

The in-lesson personal review and the PWA Mistakes review grade an answer on
the device from the question's `key` (one serializer,
`mistake_drill_factory.public_question(..., local_grading=True)`). The same
`localGrade` function sits in both pages. For every question format the drill
factory produces, this test grades the same answers with both server graders
(adaptive `_grade` and the Mistakes review's `answer_review_question`) and with
the page function, and requires the same verdict.
"""

import asyncio
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.services import mistake_drill_bank as bank
from app.services import mistake_drill_factory as drills
from app.services.course_adaptive_lesson_service import _grade
from app.services.course_mistake_service import CourseMistakeService
from app.services.mistake_target_resolver import _sentence_target, _word_target

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("app/static/course-v3.html", "app/static/course_v3_mistakes.html")
GRADER = re.compile(r"/\* NXT-001 2\.11 local-grade:.*?/\* local-grade:end \*/", re.S)
SESSION = "mistake-review:7:v1:parity"
NODE = """
const fs = require("fs");
const [source, casesPath] = process.argv.slice(1);
const localGrade = new Function(fs.readFileSync(source, "utf8") + "; return localGrade;")();
const out = JSON.parse(fs.readFileSync(casesPath, "utf8")).map(([question, answer]) => {
  const graded = localGrade(question, answer);
  return graded === null ? null : graded.correct;
});
process.stdout.write(JSON.stringify(out));
"""


def grader_source() -> str:
    copies = [GRADER.findall((ROOT / page).read_text(encoding="utf-8")) for page in PAGES]
    for page, found in zip(PAGES, copies):
        if len(found) != 1:
            raise AssertionError(f"{page}: expected one localGrade block, found {len(found)}")
    if copies[0][0] != copies[1][0]:
        raise AssertionError("the two pages must carry the same localGrade")
    return copies[0][0]


def questions() -> list[dict]:
    """Every format the factory builds, over words, sentences and replays."""
    result = []
    for index, zh in enumerate(list(bank.lexicon())[::5]):
        for category in ("word", "character", "pronunciation"):
            target = _word_target(bank.lookup_word(zh))
            target.update(id=index + 1, category=category)
            language = bank.LANGUAGES[index % len(bank.LANGUAGES)]
            result += drills.available_questions(
                target, language=language, seed="parity", client_formats=drills.ALL_FORMATS
            )
    for level in bank.LEVELS:
        for index, entry in enumerate(bank.sentence_pool(level)):
            target = _sentence_target(entry["zh"], level=level, language="uz")
            if target["kind"] != "sentence":
                continue
            target.update(id=10000 + index, category="grammar")
            language = bank.LANGUAGES[index % len(bank.LANGUAGES)]
            result += drills.available_questions(
                target, language=language, seed="parity", client_formats=drills.ALL_FORMATS
            )
    authored = (
        ("你好！", {"gap": {"sentence": "____好！", "options": ["你", "们", "关", "不"], "answer_index": 0}}),
        ("我是学生。", {"wrong": "我是学生吗",
                       "dialog": {"sentence": "A：你是学生吗？ B：____", "options": ["我是学生。", "我不好。", "他是老师。"],
                                  "answer_index": 0}}),
        ("他是老师。", {"wrong": "他老师是", "gap": {"sentence": "他是____。", "options": ["老师", "学生", "医生"],
                                                 "answer_index": 0}}),
    )
    for index, (zh, extra) in enumerate(authored):
        for language in bank.LANGUAGES:
            target = _sentence_target(zh, level="hsk1", language=language, **extra)
            target.update(id=20000 + index, category="grammar")
            result += drills.available_questions(
                target, language=language, seed="parity", client_formats=drills.ALL_FORMATS
            )
    for fmt, stored in (
        ("word_choice", {"format": "word_choice", "prompt": "Tanlang", "options": ["对", "错", "好"],
                         "answer_index": 0, "explanation": "  izoh \n bor "}),
        ("word_order", {"format": "word_order", "prompt": "Tuzing", "tokens": ["学生", "是", "我"],
                        "answer_tokens": ["我", "是", "学生"], "correct_answer": "我是学生"}),
    ):
        target = {"id": 90000 + len(fmt), "category": "grammar", "kind": "replay",
                  "payload": {"question": stored}}
        question = drills.build_question(target, "replay", language="uz", seed="parity")
        if question is None:
            raise AssertionError(f"replay {fmt} must build")
        result.append(question)
    return result


def answers(public: dict) -> list:
    tokens = public.get("tokens")
    if isinstance(tokens, list) and tokens:
        key = public["key"]["answer_tokens"]
        shown = list(tokens)
        return [list(key), shown, list(reversed(shown)), shown[:-1]]
    return list(range(len(public["options"])))


def node_verdicts(source: str, cases: list) -> list:
    with tempfile.TemporaryDirectory() as folder:
        source_path, cases_path = Path(folder, "grader.js"), Path(folder, "cases.json")
        source_path.write_text(source, encoding="utf-8")
        cases_path.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
        done = subprocess.run(
            ["node", "-e", NODE, str(source_path), str(cases_path)],
            check=True, capture_output=True, text=True, timeout=120,
        )
    return json.loads(done.stdout)


def mismatches(cases: list, device: list, server: list) -> list:
    """The first disagreements, short enough to read (a full list diff is slow)."""
    if len(device) != len(server):
        return [("count", len(device), len(server))]
    return [
        (case[0].get("id"), case[1], on_device, on_server)
        for case, on_device, on_server in zip(cases, device, server)
        if on_device != on_server
    ][:10]


async def mistakes_verdict(snapshot: dict, answer):
    session = SimpleNamespace(commit=AsyncMock(), flush=AsyncMock())
    started = SimpleNamespace(payload_json=json.dumps({"questions": [snapshot]}, ensure_ascii=False))
    session.execute = AsyncMock(side_effect=[
        SimpleNamespace(scalar_one_or_none=lambda: 7),
        SimpleNamespace(scalar_one_or_none=lambda: started),
        SimpleNamespace(scalar_one_or_none=lambda: None),
        SimpleNamespace(scalar_one_or_none=lambda: None),
    ])
    service = CourseMistakeService(session)
    user = SimpleNamespace(id=7, telegram_id=123)
    service.user_repo = SimpleNamespace(get_by_telegram_id=AsyncMock(return_value=user))
    result = await service.answer_review_question(
        123, session_id=SESSION, question_id=snapshot["id"], selected_index=answer
    )
    return bool(result["correct"]) if result.get("ok") else None


@unittest.skipUnless(shutil.which("node"), "node is required for the page grader")
class LocalGradingParityTests(unittest.TestCase):
    def test_the_page_grader_matches_both_server_graders_for_every_format(self):
        source = grader_source()
        built = questions()
        self.assertEqual(
            {question["format"] for question in built} - {"replay", "word_order"},
            set(drills.ALL_FORMATS),
            "every factory format is covered",
        )
        adaptive_cases, adaptive_server = [], []
        mistakes_cases, mistakes_snapshots = [], []
        for question in built:
            public = drills.public_question(question, local_grading=True)
            self.assertIn("key", public, question["id"])
            for answer in answers(public):
                adaptive_cases.append([public, answer])
                graded = _grade(question, answer)
                adaptive_server.append(None if graded is None else graded[0])
            snapshot = CourseMistakeService._review_v3_snapshot_question(question)
            public = drills.public_question(snapshot, local_grading=True)
            for answer in answers(public):
                mistakes_cases.append([public, answer])
                mistakes_snapshots.append((snapshot, answer))

        analytics = SimpleNamespace(record_server_event=AsyncMock(return_value={"ok": True}))

        async def grade_all():
            with patch("app.services.course_mistake_service.CourseMiniAppAnalyticsService",
                       return_value=analytics):
                return [await mistakes_verdict(snapshot, answer) for snapshot, answer in mistakes_snapshots]

        mistakes_server = asyncio.run(grade_all())
        self.assertEqual(mismatches(adaptive_cases, node_verdicts(source, adaptive_cases), adaptive_server), [])
        self.assertEqual(mismatches(mistakes_cases, node_verdicts(source, mistakes_cases), mistakes_server), [])
        # Every answer a learner can give is graded on the device; only an
        # incomplete builder line is left to the server, which rejects it too.
        self.assertTrue(any(verdict is True for verdict in adaptive_server))
        self.assertTrue(any(verdict is False for verdict in mistakes_server))
        self.assertGreater(len(adaptive_cases), 5000)

    def test_whitespace_is_normalised_exactly_as_on_the_server(self):
        source = grader_source()
        spaces = "\t\n\v\f\r\x1c\x1d\x1e\x1f \x85\xa0        　"
        question = {
            "id": "ws", "format": "sentence_builder", "prompt": "Tuzing", "options": [],
            "tokens": [f"{spaces}我{spaces}", "是", "学 生"],
            "answer_tokens": ["我", "是", "学 生"], "correct_answer": "我是学生",
        }
        public = drills.public_question(question, local_grading=True)
        cases = [
            ["我", "是", "学 生"],
            [f"{spaces}我{spaces}", "是", "学 生"],
            ["我﻿", "是", "学 生"],
        ]
        server = [None if _grade(question, case) is None else _grade(question, case)[0] for case in cases]
        self.assertEqual(server, [True, True, None])
        self.assertEqual(node_verdicts(source, [[public, case] for case in cases]), server)

    def test_an_old_request_gets_no_key(self):
        question = drills.build_question(
            dict(_word_target(bank.lookup_word("你")), id=1, category="word"),
            "meaning_choice", language="uz", seed="old",
        )
        self.assertNotIn("key", drills.public_question(question))
        self.assertEqual(
            drills.public_question(question, local_grading=True)["key"],
            {"answer_index": question["answer_index"],
             "correct_answer": question["options"][question["answer_index"]],
             "explanation": question["explanation"]},
        )


if __name__ == "__main__":
    unittest.main()
