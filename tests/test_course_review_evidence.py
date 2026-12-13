"""SRS review evidence (ALR-01): what each graded review adds, on a real DB.

The schedule rule itself is covered by `test_course_word_mastery_service.py`;
these tests check that the evidence matches it and never changes it.
"""
import ast
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import select, text

from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.course_word_review_daily import (
    REVIEW_EVIDENCE_RETENTION_DAYS,
    CourseWordReviewDaily as Evidence,
)
from app.services import course_review_evidence as evidence
from app.services.course_word_mastery_service import CourseWordMasteryService, local_today
from tests.test_course_word_mastery_service import MasteryTestCase

ROOT = Path(__file__).resolve().parents[1]


class EvidenceTestCase(MasteryTestCase):
    async def _apply(self, results, *, skill="recognition", offset=0, source="practice"):
        async with self.factory() as session:
            written = await CourseWordMasteryService(session).apply_results(
                self.user, skill=skill, results=results,
                timezone_offset_minutes=offset, source=source)
            await session.commit()
            return written

    async def _evidence(self):
        async with self.factory() as session:
            rows = (await session.execute(select(Evidence))).scalars().all()
            return {(r.review_day, r.user_id, r.skill, r.source, r.box_before, r.timing):
                    (r.correct_count, r.wrong_count) for r in rows}

    async def _seed(self, zh, *, box, due_on, skill="recognition"):
        now = datetime.now(timezone.utc)
        await self._add(CourseWordMastery(user_id=1, skill=skill, zh=zh, box=box, due_on=due_on,
            correct_count=0, wrong_count=0, last_result_at=now))

    def key(self, box, timing, *, skill="recognition", source="practice", day=None):
        return (day or self.today, 1, skill, source, box, timing)


class TimingTests(unittest.TestCase):
    def test_timing_buckets_follow_local_days_overdue(self):
        today = date(2026, 12, 13)
        for overdue, timing in ((-3, "early"), (-1, "early"), (0, "due"), (1, "due"), (2, "late"),
                                (6, "late"), (7, "break"), (45, "break")):
            with self.subTest(overdue=overdue):
                self.assertEqual(evidence.review_timing(today - timedelta(days=overdue), today), timing)

    def test_unknown_or_missing_source_is_unspecified(self):
        for value, expected in (("practice", "practice"), ("VOICE", "voice"), ("learning_loop", "learning_loop"),
                                (None, "unspecified"), ("", "unspecified"), ("forged", "unspecified")):
            with self.subTest(value=value):
                self.assertEqual(evidence.normalize_source(value), expected)

    def test_table_stores_only_counts_and_closed_keys(self):
        # No word, answer, question, device or free text can be stored.
        self.assertEqual(set(Evidence.__table__.columns.keys()), {
            "review_day", "user_id", "skill", "source", "box_before", "timing",
            "correct_count", "wrong_count"})
        self.assertEqual(REVIEW_EVIDENCE_RETENTION_DAYS, 90)


class CaptureTests(EvidenceTestCase):
    async def test_first_attempts_are_new_words_with_their_outcome(self):
        self.assertEqual(await self._apply([{"hanzi": "你", "correct": True}, {"hanzi": "好", "correct": False}]), 2)
        self.assertEqual(await self._evidence(), {self.key(0, "new"): (1, 1)})

    async def test_due_review_records_box_before_and_schedule_is_unchanged(self):
        await self._seed("你", box=2, due_on=self.today)
        await self._apply([{"hanzi": "你", "correct": True}])
        self.assertEqual(await self._evidence(), {self.key(2, "due"): (1, 0)})
        row = (await self._rows())["你"]
        self.assertEqual((row.box, row.due_on), (3, self.today + timedelta(days=7)))

    async def test_early_late_and_break_reviews_are_separated(self):
        await self._seed("你", box=1, due_on=self.today + timedelta(days=1))
        await self._seed("好", box=3, due_on=self.today - timedelta(days=3))
        await self._seed("我", box=4, due_on=self.today - timedelta(days=10))
        await self._apply([{"hanzi": "你", "correct": True}, {"hanzi": "好", "correct": False},
                           {"hanzi": "我", "correct": True}])
        self.assertEqual(await self._evidence(), {
            self.key(1, "early"): (1, 0), self.key(3, "late"): (0, 1), self.key(4, "break"): (1, 0)})
        rows = await self._rows()
        # Early correct does not advance; late wrong resets; break correct advances (existing rule).
        self.assertEqual(rows["你"].box, 1)
        self.assertEqual((rows["好"].box, rows["好"].due_on), (0, self.today))
        self.assertEqual(rows["我"].box, 4)

    async def test_one_request_counts_each_word_once_and_wrong_wins(self):
        await self._apply([{"hanzi": "你", "correct": True}, {"hanzi": "你", "correct": False}])
        self.assertEqual(await self._evidence(), {self.key(0, "new"): (0, 1)})

    async def test_unknown_words_leave_no_schedule_and_no_evidence(self):
        self.assertEqual(await self._apply([{"hanzi": "龘", "correct": True}]), 0)
        self.assertEqual(await self._evidence(), {})

    async def test_reports_accumulate_in_the_same_daily_bucket(self):
        await self._seed("你", box=1, due_on=self.today)
        await self._seed("好", box=1, due_on=self.today)
        await self._apply([{"hanzi": "你", "correct": True}])
        await self._apply([{"hanzi": "好", "correct": False}])
        self.assertEqual(await self._evidence(), {self.key(1, "due"): (1, 1)})

    async def test_source_and_skill_are_separate_buckets(self):
        await self._apply([{"hanzi": "你", "correct": True}], source="voice", skill="pronunciation")
        await self._apply([{"hanzi": "你", "correct": True}], source=None)
        self.assertEqual(await self._evidence(), {
            self.key(0, "new", skill="pronunciation", source="voice"): (1, 0),
            self.key(0, "new", source="unspecified"): (1, 0)})

    async def test_review_day_is_the_learners_local_day(self):
        # UTC+14 can already be tomorrow; the schedule and evidence agree.
        await self._apply([{"hanzi": "你", "correct": True}], offset=14 * 60)
        (day, *_), = (await self._evidence()).keys()
        self.assertEqual(day, local_today(14 * 60))
        self.assertEqual((await self._rows())["你"].due_on, day + timedelta(days=1))

    async def test_record_drill_forwards_the_source(self):
        async with self.factory() as session:
            await CourseWordMasteryService(session).record_drill(
                self.user, skill="recognition", results=[{"hanzi": "你", "correct": True}], source="mistake_review")
            await session.commit()
        self.assertEqual(list(await self._evidence()), [self.key(0, "new", source="mistake_review")])


class FailureIsolationTests(EvidenceTestCase):
    async def test_evidence_failure_keeps_the_schedule_result_and_reports_without_content(self):
        async with self.factory() as session:
            await session.execute(text("DROP TABLE course_word_review_daily"))
            await session.commit()
        with patch.object(evidence, "report_server_failure") as report, \
             self.assertLogs(evidence.logger, level="WARNING") as logs:
            self.assertEqual(await self._apply([{"hanzi": "你", "correct": True}]), 1)
        report.assert_called_once_with("lessons", "server_exception", "srs_review_evidence")
        self.assertNotIn("你", " ".join(logs.output))
        row = (await self._rows())["你"]
        self.assertEqual((row.box, row.due_on), (1, self.today + timedelta(days=1)))

    async def test_session_without_a_real_bind_skips_evidence_silently(self):
        class Double:
            def begin_nested(self):  # pragma: no cover - must not be reached
                raise AssertionError("no evidence write on a test double")

            def get_bind(self):
                raise RuntimeError("no bind")

        with patch.object(evidence, "report_server_failure") as report:
            self.assertFalse(await evidence.record_review_evidence(Double(), user_id=1, review_day=self.today,
                skill="recognition", source="practice", buckets={(0, "new"): [1, 0]}))
        report.assert_not_called()


class RetentionTests(EvidenceTestCase):
    async def _evidence_on(self, *days):
        await self._add(*[Evidence(review_day=day, user_id=1, skill="recognition", source="practice",
                                   box_before=1, timing="due", correct_count=1, wrong_count=0) for day in days])

    async def test_purge_removes_at_most_three_oldest_expired_days_per_pass(self):
        now = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)
        cutoff = evidence.retention_cutoff(now)
        self.assertEqual(cutoff, date(2026, 9, 14))
        expired = [cutoff - timedelta(days=n) for n in (1, 2, 3, 4, 30)]
        await self._evidence_on(*expired, cutoff, cutoff + timedelta(days=5))
        self.assertEqual(await evidence.cleanup_review_evidence_retention(self.factory, now=now), 3)
        remaining = sorted(key[0] for key in await self._evidence())
        self.assertEqual(remaining, sorted([cutoff - timedelta(days=1), cutoff - timedelta(days=2),
                                            cutoff, cutoff + timedelta(days=5)]))
        self.assertEqual(await evidence.cleanup_review_evidence_retention(self.factory, now=now), 2)
        self.assertEqual(await evidence.cleanup_review_evidence_retention(self.factory, now=now), 0)
        self.assertEqual(sorted(key[0] for key in await self._evidence()), [cutoff, cutoff + timedelta(days=5)])

    async def test_retention_failure_is_unknown_and_reported(self):
        def broken():
            raise RuntimeError("private")

        with patch.object(evidence, "report_server_failure") as report, \
             self.assertLogs(evidence.logger, level="WARNING") as logs:
            self.assertIsNone(await evidence.cleanup_review_evidence_retention(broken))
        report.assert_called_once_with("lessons", "server_exception", "srs_review_evidence")
        self.assertNotIn("private", " ".join(logs.output))


class ProvenanceGuardTests(unittest.TestCase):
    """Every production SRS writer declares who graded the answer."""

    def test_every_production_writer_passes_a_grading_source(self):
        calls = []
        for path in sorted((ROOT / "app").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr in {"apply_results", "record_drill"}):
                    calls.append((path.relative_to(ROOT).as_posix(), node.lineno,
                                  {kw.arg for kw in node.keywords}))
        self.assertGreaterEqual(len(calls), 7)
        missing = [(path, line) for path, line, keywords in calls if "source" not in keywords]
        self.assertEqual(missing, [])
