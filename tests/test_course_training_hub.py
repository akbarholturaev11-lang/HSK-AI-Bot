"""Trenirovka on the server: who gets the new tabs and what the cards count."""
import unittest
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import Settings
from app.db.models.course_mistake_target import CourseMistakeTarget
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.user import User
from app.services import course_training_hub as hub

TODAY = date(2026, 12, 25)


def settings(enabled=False, allowlist=""):
    return SimpleNamespace(COURSE_STORIES_ENABLED=enabled, COURSE_STORIES_ALLOWLIST=allowlist)


def learner(uid=1, status="free", level="hsk1"):
    return SimpleNamespace(id=uid, telegram_id=1000 + uid, status=status, level=level, end_date=None,
                           learning_mode="course")


class SwitchTests(unittest.TestCase):
    def test_it_is_closed_until_the_owner_opens_it(self):
        fields = Settings.model_fields
        self.assertIs(fields["COURSE_STORIES_ENABLED"].default, False)
        self.assertEqual(fields["COURSE_STORIES_ALLOWLIST"].default, "")

    def test_closed_listed_open_and_blocked(self):
        self.assertFalse(hub.is_open(settings(), learner()))
        self.assertTrue(hub.is_open(settings(allowlist="7, 1"), learner(1)))
        self.assertFalse(hub.is_open(settings(allowlist="11"), learner(1)))
        self.assertTrue(hub.is_open(settings(enabled=True), learner()))
        self.assertFalse(hub.is_open(settings(enabled=True, allowlist="1"), learner(1, status="blocked")))

    def test_how_many_series_there_are(self):
        """Without one the clients say so and never load Lenta's code."""
        def count(media="https://media.example.test", **switch):
            closed = settings(**switch)
            closed.COURSE_STORIES_MEDIA_URL = media
            return hub.series(closed, learner(1))

        with patch.object(hub.story_content, "published", side_effect=lambda hidden_too: ("a", "b") if hidden_too else ("a",)):
            self.assertEqual(count(enabled=True), 1)
            self.assertEqual(count(allowlist="1"), 2, "who checks a clip sees it before the learners")
            self.assertEqual(count(media="", enabled=True), 0)
        self.assertEqual(hub.series(settings(enabled=True), learner(1)), 0)


class WaitingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as connection:
            for model in (User, CourseWordMastery, CourseMistakeTarget):
                await connection.run_sync(model.__table__.create)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.statements = []
        event.listen(self.engine.sync_engine, "before_cursor_execute",
                     lambda c, cur, sql, *rest: self.statements.append(sql) if sql.startswith("SELECT") else None)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def payload(self, user):
        async with self.sessions() as db:
            return await hub.payload(db, user, local_date=TODAY.isoformat(), site="v3_course_map")

    async def test_only_what_is_due_today_and_open_on_this_track_counts(self):
        def word(uid, char, skill, days):
            return CourseWordMastery(user_id=uid, zh=char, skill=skill, box=1, due_on=TODAY + timedelta(days=days),
                                     last_result_at=datetime(2026, 12, 1), created_at=datetime(2026, 12, 1))

        async with self.sessions() as db:
            db.add_all([word(1, "你", "recognition", -3), word(1, "好", "recognition", 0), word(1, "我", "recognition", 1),
                        word(1, "你", "pronunciation", 0), word(2, "他", "recognition", 0)])
            await db.commit()
        self.assertEqual(await self.payload(learner(1)), {"recognition": 2, "pronunciation": 1, "mistakes": 0})
        self.assertEqual(await self.payload(learner(3)), {"recognition": 0, "pronunciation": 0, "mistakes": 0})

    async def test_two_reads_and_the_mistakes_of_the_learners_track(self):
        for level, track in (("hsk2", "hsk20"), ("nhsk1", "hsk30")):
            with patch.object(hub.CourseMistakeTargetStore, "counts", autospec=True,
                              return_value={"words": 4, "grammar": 1}) as counts:
                self.assertEqual((await self.payload(learner(1, level=level)))["mistakes"], 5)
                self.assertEqual(counts.call_args.kwargs, {"track": track})
        self.statements.clear()
        await self.payload(learner(1))
        self.assertEqual(len(self.statements), 2)

    async def test_a_failure_costs_the_numbers_and_never_the_tabs(self):
        with patch.object(hub, "waiting", side_effect=RuntimeError("boom")), \
                patch.object(hub, "report_server_failure") as report, self.assertLogs(hub.logger, "ERROR"):
            self.assertEqual(await self.payload(learner(1)), {})
        report.assert_called_once_with("practice", "server_exception", "v3_course_map")


if __name__ == "__main__":
    unittest.main()
