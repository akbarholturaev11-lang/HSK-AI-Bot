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


READER_NOW = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)


class KnowledgeRetentionReaderCases:
    """The Admin reader on fixed evidence. Mixed into SQLite and PostgreSQL
    cases; `self.factory` is the session factory of either."""

    async def _evidence_rows(self, *rows):
        from app.db.models.user import User
        from tests.test_course_word_mastery_service import learner

        async with self.factory() as session:
            for uid in {row[1] for row in rows}:
                if await session.get(User, uid) is None:
                    session.add(learner(uid))
            await session.flush()
            for days_ago, uid, skill, source, box, timing, correct, wrong in rows:
                session.add(Evidence(review_day=(READER_NOW - timedelta(days=days_ago)).date(), user_id=uid,
                                     skill=skill, source=source, box_before=box, timing=timing,
                                     correct_count=correct, wrong_count=wrong))
            await session.commit()

    async def _read(self, since=READER_NOW - timedelta(days=30)):
        from app.admin_api.pwa_analytics_learning import knowledge_retention

        async with self.factory() as session:
            return await knowledge_retention(session, since=since, now=READER_NOW)

    async def test_reader_reports_recall_by_interval_learner_and_source(self):
        await self._evidence_rows(
            (1, 1, "recognition", "practice", 1, "due", 4, 1),
            (2, 1, "recognition", "practice", 3, "due", 2, 0),
            (1, 1, "pronunciation", "practice", 1, "due", 1, 0),
            (3, 2, "recognition", "voice", 1, "due", 1, 1),
            (3, 2, "recognition", "practice", 0, "new", 3, 2),
            (4, 1, "recognition", "practice", 2, "late", 1, 1),
            (4, 2, "recognition", "mistake_review", 4, "break", 0, 1),
            (20, 1, "recognition", "practice", 2, "early", 2, 0),
            # Outside the 30-day window: before it and after `now`.
            (40, 3, "recognition", "practice", 1, "due", 5, 0),
            (-1, 3, "recognition", "practice", 1, "due", 5, 0),
        )
        value = await self._read()

        self.assertEqual(value["on_time"], {"reviews": 10, "correct": 8, "percent": 80.0, "learners": 2})
        # Learner 2 has two on-time reviews: below the minimum of five.
        self.assertEqual(value["learner_mean"], {"learners": 1, "min_reviews": 5, "percent": 87.5})
        self.assertEqual(value["by_interval"], [
            {"reviews": 8, "correct": 6, "percent": 75.0, "box": 1, "days": 1, "learners": 2},
            {"reviews": 0, "correct": 0, "percent": None, "box": 2, "days": 3, "learners": 0},
            {"reviews": 2, "correct": 2, "percent": 100.0, "box": 3, "days": 7, "learners": 1},
            {"reviews": 0, "correct": 0, "percent": None, "box": 4, "days": 21, "learners": 0},
        ])
        self.assertEqual(value["late_return"], {"reviews": 3, "correct": 1, "percent": 33.33})
        self.assertEqual(value["new_words"], {"reviews": 5, "correct": 3, "percent": 60.0})
        self.assertEqual(value["early_share"], {"early": 2, "known_reviews": 15, "percent": 13.33})
        self.assertEqual(value["by_source"], [
            {"reviews": 0, "correct": 0, "percent": None, "source": "mistake_review", "graded_by": "server"},
            {"reviews": 8, "correct": 7, "percent": 87.5, "source": "practice", "graded_by": "client"},
            {"reviews": 2, "correct": 1, "percent": 50.0, "source": "voice", "graded_by": "server"},
        ])
        self.assertEqual(value["learners"], 2)
        # Collection start is the first retained day of the whole table.
        self.assertEqual(value["collected_since"], (READER_NOW - timedelta(days=40)).date().isoformat())
        self.assertEqual(value["retention_days"], REVIEW_EVIDENCE_RETENTION_DAYS)

        all_time = await self._read(since=None)
        self.assertEqual(all_time["on_time"]["reviews"], 15)
        self.assertEqual(all_time["learners"], 3)

    async def test_reader_has_no_data_instead_of_zero(self):
        self.assertIsNone(await self._read())
        await self._evidence_rows((40, 1, "recognition", "practice", 1, "due", 1, 0))
        self.assertIsNone(await self._read())
        # Only new words: evidence exists, but no on-time recall to report.
        await self._evidence_rows((1, 1, "recognition", "practice", 0, "new", 0, 2))
        value = await self._read()
        self.assertEqual(value["on_time"], {"reviews": 0, "correct": 0, "percent": None, "learners": 0})
        self.assertEqual(value["learner_mean"], {"learners": 0, "min_reviews": 5, "percent": None})
        self.assertEqual(value["early_share"], {"early": 0, "known_reviews": 0, "percent": None})

    async def test_course_projection_states_are_overall_only(self):
        from app.admin_api.pwa_analytics_states import metric_states

        await self._evidence_rows((1, 1, "recognition", "practice", 1, "due", 1, 0))
        value = await self._read()
        self.assertEqual(metric_states("course", "overall", {"knowledge_retention": value})["knowledge_retention"],
                         {"state": "available", "reason": None})
        self.assertEqual(metric_states("course", "overall", {"knowledge_retention": None})["knowledge_retention"],
                         {"state": "unavailable", "reason": "no_data"})
        for platform in ("android", "telegram", "iphone_pwa", "macos", "windows"):
            self.assertEqual(metric_states("course", platform, {"knowledge_retention": value})["knowledge_retention"],
                             {"state": "unavailable", "reason": "not_instrumented"}, platform)


class KnowledgeRetentionReaderTests(KnowledgeRetentionReaderCases, MasteryTestCase):
    async def test_learning_metrics_carries_the_reader(self):
        from app.admin_api import pwa_analytics_learning as learning

        await self._evidence_rows((1, 1, "recognition", "practice", 1, "due", 3, 1))
        async with self.factory() as session:
            with patch.object(learning, "knowledge_retention", wraps=learning.knowledge_retention) as reader:
                metrics = await learning.learning_metrics(session, period="monthly",
                                                         since=READER_NOW - timedelta(days=30), now=READER_NOW)
        reader.assert_awaited_once()
        self.assertEqual(metrics["knowledge_retention"]["on_time"]["percent"], 75.0)
