"""The Mini App rating never hands out other learners' Telegram or database ids.

A row carries the signed `challenge_ref` Android already uses, and a challenge
reaches only a learner from the caller's own league or invited friends.
"""
import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.main as main
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models.course_challenge import CourseChallenge
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.db.models.user import User
from app.services.course_challenge_service import CourseChallengeService

ME, RIVAL, NATIVE, OUTSIDER = 1, 2, 3, 4
TELEGRAM = {ME: 71_001, RIVAL: 71_002, NATIVE: None, OUTSIDER: 71_004}
QUESTIONS = [{"q": str(n), "options": ["a", "b"], "answer": 0} for n in range(10)]


class RatingIds(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        end = datetime.now(timezone.utc) + timedelta(days=30)
        async with self.sessions() as session:
            for uid, telegram_id in TELEGRAM.items():
                session.add(User(id=uid, telegram_id=telegram_id, full_name=f"Learner {uid}",
                                 username=f"learner{uid}", language="uz", level="hsk1",
                                 status="active", payment_status="approved", end_date=end))
            await session.flush()
            for uid in TELEGRAM:
                if uid != OUTSIDER:
                    session.add(CourseMiniAppProfile(user_id=uid, xp_total=10 * uid, timezone_offset_minutes=0))
                    session.add(CourseProgress(user_id=uid, level="hsk1", completed_lessons_count=1,
                                               current_step="intro", waiting_for="none"))
            await session.commit()
        self.patches = [
            patch.object(main, "async_session_maker", self.sessions),
            patch.object(main, "extract_verified_webapp_user_id", lambda *_: TELEGRAM[ME]),
            patch.object(main, "bot", None),
            patch.object(main.settings, "DESKTOP_AUTH_SIGNING_SECRET", "test-secret-for-refs"),
            patch.object(CourseChallengeService, "_generate_questions_for", self._questions),
        ]
        for item in self.patches:
            item.start()

    async def asyncTearDown(self):
        for item in self.patches:
            item.stop()
        await self.engine.dispose()

    @staticmethod
    async def _questions(_service, _user):
        return list(QUESTIONS)

    @staticmethod
    def request(body=None):
        async def read():
            return body
        return SimpleNamespace(headers={"X-Telegram-Init-Data": "signed"}, query_params={}, json=read)

    async def league(self):
        return (await main.miniapp_gamification(self.request()))["leaderboard"]

    async def challenge(self, body):
        response = await main.miniapp_challenge_create(self.request(body))
        return response.status_code, json.loads(response.body)

    async def opponents(self):
        async with self.sessions() as session:
            return list((await session.execute(select(CourseChallenge.opponent_user_id))).scalars())

    async def test_rows_carry_a_reference_and_no_ids(self):
        rows = await self.league()
        self.assertGreaterEqual(len(rows), 3)
        for row in rows:
            self.assertFalse({"telegram_id", "user_id"} & set(row))
            self.assertRegex(row["challenge_ref"], r"^[0-9a-f]{32}$")
        self.assertEqual(len({row["challenge_ref"] for row in rows}), len(rows))
        for telegram_id in filter(None, TELEGRAM.values()):
            self.assertNotIn(str(telegram_id), json.dumps(rows))
        # The chat button and the Pro crown are visible features and stay.
        rival = next(row for row in rows if row["name"] == f"Learner {RIVAL}")
        self.assertEqual((rival["username"], rival["is_paid"]), (f"learner{RIVAL}", True))

    async def test_a_reference_challenges_exactly_that_learner(self):
        for uid in (RIVAL, NATIVE):
            row = next(r for r in await self.league() if r["name"] == f"Learner {uid}")
            async with self.sessions() as session:
                for old in (await session.execute(select(CourseChallenge))).scalars():
                    await session.delete(old)
                await session.commit()
            status, result = await self.challenge({"opponent_ref": row["challenge_ref"]})
            self.assertEqual((status, result.get("ok")), (200, True), result)
            self.assertNotIn("telegram_id", json.dumps(result))
            self.assertEqual(await self.opponents(), [uid])

    async def test_a_page_opened_before_the_change_still_works(self):
        status, result = await self.challenge({"opponent_telegram_id": TELEGRAM[RIVAL]})
        self.assertEqual((status, result.get("ok")), (200, True), result)
        self.assertEqual(await self.opponents(), [RIVAL])

    async def test_nobody_outside_the_visible_rows_can_be_reached(self):
        names = {row["name"] for row in await self.league()}
        self.assertNotIn(f"Learner {OUTSIDER}", names)
        outsider_ref = main.challenge_ref(TELEGRAM[OUTSIDER], "test-secret-for-refs")
        for body in (
            {"opponent_ref": outsider_ref}, {"opponent_telegram_id": TELEGRAM[OUTSIDER]},
            {"opponent_ref": "0" * 32}, {"opponent_ref": "я" * 32}, {"opponent_ref": "\ud800"},
        ):
            status, result = await self.challenge(body)
            self.assertEqual((status, result["error"]), (400, "challenge_user_not_found"), body)
        for body, error in (({}, "invalid_challenge_opponent"), ([], "invalid_challenge_payload")):
            status, result = await self.challenge(body)
            self.assertEqual((status, result["error"]), (400, error))
        self.assertEqual(await self.opponents(), [])

    async def test_invited_friends_carry_a_reference_and_no_ids(self):
        friend = {"rank": 1, "name": "Friend", "telegram_id": TELEGRAM[OUTSIDER], "username": "friend"}

        async def friends(_service, _user, **_kwargs):
            return [dict(friend)]

        with patch.object(main.ReferralService, "list_miniapp_referrals", friends):
            response = await main.v3_invite_payload(self.request(), lang="uz")
            row = json.loads(response.body)["referrals"][0]
            self.assertNotIn("telegram_id", row)
            self.assertEqual(row["username"], "friend")
            status, result = await self.challenge({"opponent_ref": row["challenge_ref"]})
        self.assertEqual((status, result.get("ok")), (200, True), result)
        self.assertEqual(await self.opponents(), [OUTSIDER])


if __name__ == "__main__":
    unittest.main()
