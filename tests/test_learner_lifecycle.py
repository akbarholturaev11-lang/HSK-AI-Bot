"""Learner lifecycle and D14/D30 cross-app return (ALR-02).

`LifecycleCases` runs on SQLite here and on PostgreSQL in
`tests/test_learner_lifecycle_postgres.py`; `self.sessions` is the factory.
"""
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.db.models  # noqa: F401  (register every table)
from app.admin_api.pwa_analytics_learning import (
    LIFECYCLE_STATES, learner_lifecycle, learner_lifecycle_for, retention, return_retention,
)
from app.db.base import Base
from app.db.models.ai_usage import AIUsageEvent
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.db.models.voice_practice_session import VoicePracticeSession as Voice

NOW = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)
DAY = timedelta(days=1)


def ago(*, days=0, hours=0, seconds=0):
    return NOW - timedelta(days=days, hours=hours, seconds=seconds)


def account(uid, created, telegram_id=None):
    return User(id=uid, telegram_id=telegram_id or 9000 + uid, status="free", created_at=created)


def use(uid, at, name="miniapp_opened", **fields):
    return Event(user_id=uid, event_name=name, source="course_miniapp", created_at=at, **fields)


def voice_turn(at, **owner):
    return AIUsageEvent(source="voice_practice_reply", model="fixture", created_at=at, **owner)


def voice_session(uid, started, ended, turns):
    return Voice(id=str(uuid4()), user_id=uid, role="friend", level="hsk1", language="uz", voice="female",
                 status="completed", turn_count=turns, started_at=started, ended_at=ended)


class LifecycleCases:
    async def seed(self, *rows):
        async with self.sessions() as db:
            db.add_all([row for row in rows if isinstance(row, User)])
            await db.flush()
            db.add_all([row for row in rows if not isinstance(row, User)])
            await db.commit()

    async def lifecycle(self):
        async with self.sessions() as db:
            return await learner_lifecycle(db, now=NOW)

    async def test_states_partition_every_account_at_their_boundaries(self):
        old = ago(days=60)
        await self.seed(
            account(1, ago(days=2)), use(1, ago(hours=1)),                       # new, used today
            account(2, ago(days=3)),                                              # new, no use yet
            account(3, old), use(3, ago(hours=2)), use(3, ago(days=2, hours=1), "lesson_completed"),
            use(3, ago(days=8)), use(3, ago(days=15)),                             # current, kept
            account(4, old), use(4, ago(days=1, hours=2)),
            use(4, ago(days=7, hours=1)), use(4, ago(days=9)), use(4, ago(days=10)),  # declining 1 < 3
            account(5, old), use(5, ago(days=3)), use(5, ago(days=20)),           # reactivated
            account(6, old), use(6, ago(days=10)), use(6, ago(days=16)),          # at risk, was current
            account(7, old), use(7, ago(days=35)),                                # dormant (use before window)
            account(8, ago(days=20)),                                             # dormant, never used
            # Legacy Telegram row (no user_id) today and a spoken Voice turn last week.
            account(9, old, telegram_id=7009), Event(user_id=None, telegram_id=7009, event_name="miniapp_opened",
                                                     source="course_miniapp", created_at=ago(hours=3)),
            voice_turn(ago(days=12), user_id=9),
            # Passive rows only: a card view and a Voice session without a turn.
            account(10, old), use(10, ago(hours=1), "lesson_card_viewed"),
            voice_session(10, ago(days=2), ago(days=2) + timedelta(minutes=3), 0),
            account(11, old), voice_session(11, ago(days=5), ago(days=5) + timedelta(minutes=4), 2),  # reactivated
            account(12, old), use(12, ago(days=7)),                               # exactly 7 days: week 0
            account(13, old), use(13, ago(days=7, seconds=1)),                    # just past: week 1, at risk
            account(14, old), use(14, ago(days=30)),                              # exactly 30 days: inside
            account(15, old), use(15, ago(days=30, seconds=1)),                   # just past: dormant
            account(16, old), use(16, NOW + timedelta(hours=1)),                  # after now: dormant
            account(17, ago(days=7)),                                             # registered 7 days ago: not new
        )
        value = await self.lifecycle()

        self.assertEqual(value["accounts"], 17)
        self.assertEqual({key: value["states"][key]["accounts"] for key in LIFECYCLE_STATES},
                         {"new": 2, "current": 3, "reactivated": 3, "at_risk": 3, "dormant": 6})
        self.assertEqual(sum(value["states"][key]["accounts"] for key in LIFECYCLE_STATES), value["accounts"])
        expected={
            1:'new', 2:'new', 3:'current', 4:'current', 5:'reactivated', 6:'at_risk',
            7:'dormant', 8:'dormant', 9:'current', 10:'dormant', 11:'reactivated',
            12:'reactivated', 13:'at_risk', 14:'at_risk', 15:'dormant', 16:'dormant', 17:'dormant',
        }
        async with self.sessions() as db:
            per_user={uid:await learner_lifecycle_for(db,uid,NOW) for uid in expected}
            self.assertIsNone(await learner_lifecycle_for(db,99999,NOW))
        self.assertEqual(per_user,expected)
        self.assertEqual(Counter(per_user.values()),
                         {key:value["states"][key]["accounts"] for key in LIFECYCLE_STATES})
        self.assertEqual(value["states"]["dormant"], {"accounts": 6, "percent": 35.29})
        self.assertEqual(value["declining"], {"accounts": 1, "percent": 33.33})
        self.assertEqual(value["active"], {"dau": 3, "wau": 7, "mau": 10, "dau_mau_percent": 30.0})
        # Registered 14+ days ago and active in weeks 1 and 2: accounts 3 and 6; 3 stayed.
        self.assertEqual(value["current_retention"], {"eligible": 2, "retained": 1, "percent": 50.0})
        # Registered 14+ days ago without use in week 1: 5, 7, 8, 10, 11, 12, 14, 15, 16; 5, 11, 12 returned.
        self.assertEqual(value["reactivation"], {"eligible": 9, "returned": 3, "percent": 33.33})
        self.assertEqual((value["window_days"], value["as_of"]), (30, NOW.isoformat()))

    async def test_single_user_scope_rejects_foreign_rows_future_registration_and_passive_use(self):
        await self.seed(
            account(1,ago(days=48)),account(2,ago(days=60)),account(3,NOW+DAY),
            # Real explicit owner wins over a different Telegram transport.
            use(2,ago(hours=1),telegram_id=9001),
            use(1,ago(hours=2),"lesson_card_viewed"),
            use(3,ago(hours=2)),
        )
        async with self.sessions() as db:
            self.assertEqual(await learner_lifecycle_for(db,1,NOW),'dormant')
            self.assertEqual(await learner_lifecycle_for(db,2,NOW),'reactivated')
            self.assertIsNone(await learner_lifecycle_for(db,3,NOW))

    async def test_empty_base_reports_counts_without_percentages(self):
        value = await self.lifecycle()
        self.assertEqual(value["accounts"], 0)
        self.assertEqual(value["states"]["new"], {"accounts": 0, "percent": None})
        self.assertEqual(value["active"]["dau_mau_percent"], None)
        self.assertEqual(value["current_retention"]["percent"], None)
        self.assertEqual(value["reactivation"]["percent"], None)

    async def test_d14_and_d30_follow_the_matured_cohort_and_legacy_series_keep_two_windows(self):
        await self.seed(
            # D14 window of account 1: 336-360 h after registration.
            account(1, ago(days=40)), use(1, ago(days=40) + timedelta(hours=340)),
            # D30 window of account 2: 720-744 h after registration.
            account(2, ago(days=40)), use(2, ago(days=40) + timedelta(hours=730)),
            # Back one hour before its D30 window opens: not a D30 return.
            account(3, ago(days=40)), use(3, ago(days=40) + timedelta(hours=719)),
            # Registered 20 days ago: in the D14 cohort, too young for D30.
            account(4, ago(days=20)), use(4, ago(days=20) + timedelta(hours=350)),
        )
        async with self.sessions() as db:
            returns = await return_retention(db, since=None, now=NOW)
            legacy = await retention(db, since=None, now=NOW)
        self.assertEqual(set(returns), {"d1", "d7", "d14", "d30"})
        self.assertEqual((returns["d14"]["eligible"], returns["d14"]["returned"]), (4, 2))
        self.assertEqual((returns["d30"]["eligible"], returns["d30"]["returned"]), (3, 1))
        self.assertEqual(returns["d30"]["percent"], 33.33)
        self.assertEqual(returns["d30"]["cohort_end"], (NOW - timedelta(days=31)).isoformat())
        self.assertEqual(set(legacy), {"d1", "d7"})


class LifecycleSqliteTests(LifecycleCases, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:",
                                          connect_args={"check_same_thread": False}, poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_learning_metrics_and_states_carry_the_lifecycle(self):
        from app.admin_api.pwa_analytics_learning import learning_metrics
        from app.admin_api.pwa_analytics_states import metric_states

        await self.seed(account(1, ago(days=2)), use(1, ago(hours=1)))
        async with self.sessions() as db:
            metrics = await learning_metrics(db, period="weekly", since=NOW - timedelta(days=7), now=NOW)
        self.assertEqual(metrics["lifecycle"]["states"]["new"]["accounts"], 1)
        self.assertEqual(set(metrics["return_retention"]), {"d1", "d7", "d14", "d30"})
        self.assertEqual(metric_states("course", "overall", metrics)["lifecycle"], {"state": "available", "reason": None})
        for platform in ("android", "telegram", "iphone_pwa", "macos", "windows"):
            self.assertEqual(metric_states("course", platform, metrics)["lifecycle"],
                             {"state": "unavailable", "reason": "not_instrumented"}, platform)


if __name__ == "__main__":
    unittest.main()
