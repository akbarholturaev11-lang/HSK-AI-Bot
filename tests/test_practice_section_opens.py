"""Opened Practice sections (quests hub, Stage 1): writer, routes and reader.

`PracticeUseCases` runs on SQLite here and on PostgreSQL in
`tests/test_practice_section_opens_postgres.py`; `self.sessions` is the factory.
"""
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.db.models  # noqa: F401  (register every table)
from app import main
from app.admin_api.pwa_analytics_course_platform import course_platform_metrics
from app.admin_api.pwa_analytics_freshness import platform_freshness
from app.admin_api.pwa_analytics_learning import learning_metrics, practice_section_use
from app.admin_api.pwa_analytics_platforms import platform_metrics
from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.services.practice_section_opens import ENTRIES, EVENT_NAME, SECTIONS, record_practice_open
from tests.test_android_events_api import AndroidEventsApiTests
from tests.test_miniapp_app_routing_events import FakeRequest

NOW = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)


def ago(*, days=0, hours=0):
    return NOW - timedelta(days=days, hours=hours)


def opened(uid, section, entry, at, client="telegram"):
    return Event(user_id=uid, event_name=EVENT_NAME, source=f"practice_{client}", created_at=at,
                 dedupe_key=uuid4().hex, payload_json=json.dumps({"section": section, "entry": entry}, separators=(",", ":")))


def tagged(uid, name, at, client):
    return Event(user_id=uid, event_name=name, source="course_miniapp", session_id=f"s{uid}", created_at=at,
                 lesson_order=1, level="hsk1", payload_json=json.dumps({"client": client}, separators=(",", ":")))


class PracticeUseCases:
    async def seed(self, *rows, accounts=(1, 2, 3)):
        async with self.sessions() as db:
            db.add_all([User(id=uid, telegram_id=9000 + uid, status="free", created_at=ago(days=60)) for uid in accounts])
            await db.flush()
            db.add_all(rows)
            await db.commit()

    async def use(self, **kwargs):
        async with self.sessions() as db:
            return await practice_section_use(db, since=ago(days=30), now=NOW, **kwargs)

    async def test_no_record_is_no_data_not_zero(self):
        await self.seed(opened(1, "hub", "tab", ago(hours=1)))
        self.assertIsNone(await self.use(platform="android"))
        self.assertIsNotNone(await self.use(platform="telegram"))

    async def test_learners_openings_return_and_hub_share(self):
        await self.seed(
            opened(1, "hub", "tab", ago(days=3)), opened(2, "hub", "tab", ago(days=3)),
            opened(1, "dictionary", "hub", ago(days=3)), opened(1, "dictionary", "hub", ago(days=1)),
            opened(1, "dictionary", "hub", ago(days=1, hours=1)),
            opened(2, "recognition", "course", ago(days=2)),
            opened(3, "dictionary", "hub", ago(hours=2), "android"),
            opened(2, "mistakes", "hub", ago(days=45)),  # before the window
        )
        overall = await self.use()
        rows = {row["key"]: row for row in overall["sections"]}
        self.assertEqual(tuple(rows), SECTIONS)
        self.assertEqual(rows["hub"], {"key": "hub", "learners": 2, "opens": 2, "returned": 0,
                                       "from_hub": None, "hub_percent": None})
        self.assertEqual(rows["dictionary"], {"key": "dictionary", "learners": 2, "opens": 4, "returned": 1,
                                              "from_hub": 2, "hub_percent": 100.0})
        self.assertEqual((rows["recognition"]["from_hub"], rows["recognition"]["hub_percent"]), (0, 0.0))
        self.assertIsNone(rows["voice"]["hub_percent"])  # not a card on the Practice screen
        self.assertEqual(rows["mistakes"]["learners"], 0)
        self.assertEqual(overall["collected_since"], ago(days=45).isoformat())
        android = {row["key"]: row for row in (await self.use(platform="android"))["sections"]}
        self.assertEqual((android["dictionary"]["learners"], android["dictionary"]["opens"]), (1, 1))
        self.assertIsNone(android["dictionary"]["hub_percent"])  # no hub visitor on Android yet

    async def test_the_voice_card_of_trenirovka_gets_a_share_and_its_date(self):
        await self.seed(opened(1, "hub", "tab", ago(days=9)), opened(1, "voice", "tab", ago(days=9)))
        before = await self.use()
        self.assertIsNone(before["training_since"])
        self.assertIsNone({row["key"]: row for row in before["sections"]}["voice"]["hub_percent"])
        await self.seed(opened(4, "hub", "tab", ago(days=2)), opened(4, "voice", "hub", ago(days=2)),
                        opened(4, "voice", "hub", ago(days=1)), accounts=(4,))
        after = await self.use()
        voice = {row["key"]: row for row in after["sections"]}["voice"]
        self.assertEqual(after["training_since"], ago(days=2).isoformat())
        self.assertEqual((voice["learners"], voice["from_hub"], voice["hub_percent"]), (2, 1, 50.0))

    async def metrics(self):
        async with self.sessions() as db:
            values = {"overall": await learning_metrics(db, period="monthly", since=ago(days=30), now=NOW)}
            for platform in ("telegram", "iphone_pwa", "android"):
                values[platform] = await course_platform_metrics(db, platform=platform, since=ago(days=30), now=NOW)
                values[f"{platform}_home"] = await platform_metrics(db, platform=platform, since=ago(days=30), now=NOW)
            freshness = await platform_freshness(db, now=NOW)
        for value in values.values():
            value.pop("practice_sections", None)
        return {**values, "freshness": freshness}

    async def test_existing_numbers_are_the_same_with_the_new_rows(self):
        lessons = [tagged(uid, name, ago(days=day, hours=hour), client)
                   for uid, client in ((1, "telegram"), (2, "iphone_pwa"), (3, "android"))
                   for day, name, hour in ((9, "lesson_started", 1), (9, "lesson_completed", 0), (2, "lesson_completed", 0))]
        await self.seed(*lessons, Event(user_id=1, event_name="miniapp_opened", source="course_miniapp",
                                        session_id="s1", created_at=ago(days=9, hours=1)),
                        accounts=(1, 2, 3, 4, 5, 6))
        before = await self.metrics()
        async with self.sessions() as db:
            db.add_all([opened(uid, section, "hub", ago(days=day), client)
                        for uid, client in ((1, "telegram"), (2, "iphone_pwa"), (3, "android"),
                                            # Learners with nothing but openings: they stay out of every count.
                                            (4, "telegram"), (5, "iphone_pwa"), (6, "android"))
                        for section in SECTIONS for day in (0, 1, 8)])
            await db.commit()
        self.assertEqual(await self.metrics(), before)


class PracticeUseSqliteTests(PracticeUseCases, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_writer_stores_the_route_client_and_leaves_activity_alone(self):
        await self.seed()
        async with self.sessions() as db:
            user = await db.get(User, 1)
            user.last_active_at = ago(days=5)
            await db.commit()
            first = await record_practice_open(db, user=user, client="iphone_pwa", section="phrases", entry="hub", opening_id="open-0001")
            again = await record_practice_open(db, user=user, client="iphone_pwa", section="phrases", entry="hub", opening_id="open-0001")
            await db.commit()
        self.assertEqual((first["recorded"], again["duplicate"]), (True, True))
        async with self.sessions() as db:
            row = (await db.execute(select(Event))).scalar_one()
            active = (await db.get(User, 1)).last_active_at
        self.assertEqual((row.source, row.session_id, row.payload_json), ("practice_iphone_pwa", None, '{"section":"phrases","entry":"hub"}'))
        self.assertEqual(active.replace(tzinfo=timezone.utc), ago(days=5))

    async def test_quests_friends_and_lenta_are_counted_beside_the_practice_sections(self):
        await self.seed()
        async with self.sessions() as db:
            user = await db.get(User, 1)
            for client, section, entry in (("telegram", "quests", "course"), ("android", "quests", "course"),
                                           ("iphone_pwa", "friends", "profile"), ("iphone_pwa", "stories", "tab")):
                await record_practice_open(db, user=user, client=client, section=section, entry=entry,
                                           opening_id=f"{client}-{section}")
            await db.commit()
            found = await practice_section_use(db, since=ago(days=7), now=datetime.now(timezone.utc))
        rows = {row["key"]: row for row in found["sections"]}
        self.assertEqual([(rows[key]["learners"], rows[key]["opens"]) for key in ("quests", "friends", "stories", "hub")],
                         [(1, 2), (1, 1), (1, 1), (0, 0)])
        # They are not cards of the Practice screen, so they have no share of its visitors.
        self.assertEqual([rows[key]["hub_percent"] for key in ("quests", "friends", "stories")], [None] * 3)

    async def test_writer_refuses_unknown_values(self):
        await self.seed()
        async with self.sessions() as db:
            user = await db.get(User, 1)
            good = {"user": user, "client": "telegram", "section": "tests", "entry": "hub", "opening_id": "open-0001"}
            for change in ({"section": "lesson"}, {"section": ["tests"]}, {"entry": ""}, {"entry": None}, {"opening_id": "x"},
                           {"opening_id": "no spaces here"}, {"opening_id": 12345678}, {"user": None}):
                self.assertEqual((await record_practice_open(db, **{**good, **change}))["error"], "practice_open_invalid")
            self.assertEqual((await db.execute(select(Event))).all(), [])

    async def test_miniapp_route_ignores_a_claimed_platform(self):
        await self.seed()
        payload = {"event": EVENT_NAME, "section": "dictionary", "entry": "hub", "event_id": "open-0001", "client": "android",
                   "source": "practice_android", "level": "hsk6", "session_id": "s1", "word": "secret"}
        with patch.object(main, "async_session_maker", self.sessions), \
                patch.object(main, "extract_verified_webapp_user_id", lambda *_: 9001):
            self.assertTrue((await main.miniapp_event(FakeRequest(dict(payload))))["recorded"])
            self.assertEqual((await main.miniapp_event(FakeRequest({**payload, "section": "secret"})))["error"], "practice_open_invalid")
        async with self.sessions() as db:
            row = (await db.execute(select(Event))).scalar_one()
        self.assertEqual((row.user_id, row.source, row.session_id, row.payload_json),
                         (1, "practice_telegram", None, '{"section":"dictionary","entry":"hub"}'))


class PracticeOpenAndroidRouteTests(AndroidEventsApiTests):
    """The Android route, with its real bearer auth and strict body."""

    async def test_android_open_is_stored_once_and_strictly(self):
        token = await self.token()
        body = {"event_name": EVENT_NAME, "event_id": str(uuid4()), "section": "mistakes", "entry": "profile"}
        self.assertTrue((await self.post(token, body)).json()["recorded"])
        self.assertTrue((await self.post(token, body)).json()["duplicate"])
        for change in ({"section": "secret"}, {"entry": "secret"}, {"section": None}, {"entry": None}, {"client": "telegram"}):
            self.assertEqual((await self.post(token, {**body, "event_id": str(uuid4()), **change})).status_code, 422)
        widget = {"event_name": "android_widget_opened", "event_id": str(uuid4()), "section": "hub", "entry": "tab"}
        self.assertEqual((await self.post(token, widget)).status_code, 422)
        async with self.sessions() as db:
            row = (await db.execute(select(Event).where(Event.event_name == EVENT_NAME))).scalar_one()
        self.assertEqual((row.source, row.payload_json), ("practice_android", '{"section":"mistakes","entry":"profile"}'))


del AndroidEventsApiTests  # its own cases run in tests/test_android_events_api.py


class ContractTests(unittest.TestCase):
    def test_android_body_lists_the_shared_sections_and_entries(self):
        from typing import get_args

        from app.api.android_events import AndroidEventRequest
        fields = AndroidEventRequest.model_fields
        literal = lambda name: set(get_args(get_args(fields[name].annotation)[0]))  # noqa: E731
        self.assertEqual(literal("section"), set(SECTIONS) - {"memorize"})  # Android has no memorize screen
        self.assertEqual(literal("entry"), set(ENTRIES))
