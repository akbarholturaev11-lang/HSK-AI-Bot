"""NXT-001 4.5: no open transaction and no row lock while a voice AI call runs.

An upload turn, a pronunciation score and a Live turn evaluation first check
access, then wait on AI for up to 35 s. While they wait, the request's session
must hold no transaction. Otherwise it keeps a pool connection busy, and after
a usage row is written it also locks the learner's user row and AI budget row
against lesson starts, completions and the next voice turn. Usage is still
recorded after the AI answers, and a failed reply still stores no usage.

SQLite runs always. Set PWA_PARITY_TEST_DATABASE_URL to repeat every check on
real PostgreSQL in a disposable schema. There, another connection also takes
the user row and the budget row with FOR UPDATE NOWAIT during each AI call.
"""
import asyncio
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models.ai_usage import AIUsageBudget, AIUsageEvent
from app.db.models.user import User
from app.db.models.voice_practice_session import VoicePracticeSession
from app.services.ai_service import AIService, AIUsageResult
from app.services.voice_practice_service import VoicePracticeError, VoicePracticeService

PG_URL = os.environ.get("PWA_PARITY_TEST_DATABASE_URL", "")
USER_ID = 7
TELEGRAM_ID = 123
BUDGET_ID = 1
ENDED_BUDGET_ID = 2


def _usage(content):
    # gpt-4o-mini is priced, so recording it updates the budget row.
    return AIUsageResult(content=content, model="gpt-4o-mini",
                         prompt_tokens=1000, completion_tokens=50, total_tokens=1050)


REPLY = json.dumps({"chinese_reply": "你好！", "pinyin": "nǐ hǎo", "translation": "Привет",
                    "correction": None, "error_type": "none", "suggestions": []},
                   ensure_ascii=False)


class VoiceAITransactionChecks:
    postgres = False
    engine = None

    async def asyncSetUp(self):
        if self.postgres:
            self.schema = "voice_ai_tx_" + uuid4().hex
            self.engine = create_async_engine(
                PG_URL, connect_args={"server_settings": {"search_path": self.schema}})
            async with self.engine.begin() as connection:
                await connection.execute(text("CREATE SCHEMA " + self.schema))
        else:
            self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        # As in app.db.session: loaded rows stay usable after a commit.
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.seen = []
        now = datetime.now(timezone.utc)
        async with self.sessions() as session:
            session.add(User(id=USER_ID, telegram_id=TELEGRAM_ID, full_name="Voice", language="ru",
                             level="hsk1", status="active", payment_status="approved",
                             end_date=now + timedelta(days=20), created_at=now, last_active_at=now))
            await session.flush()
            budget = dict(user_id=USER_ID, user_telegram_id=TELEGRAM_ID, plan_type="monthly",
                          amount=1, currency="usd", total_budget_usd=10.0,
                          segment_1_budget_usd=5.0, segment_2_budget_usd=5.0,
                          window_started_at=now, status="active")
            session.add(AIUsageBudget(id=BUDGET_ID, starts_at=now - timedelta(days=1),
                                      ends_at=now + timedelta(days=29), created_at=now, **budget))
            # A budget whose period is over. The budget check expires it.
            session.add(AIUsageBudget(id=ENDED_BUDGET_ID, starts_at=now - timedelta(days=40),
                                      ends_at=now - timedelta(days=10),
                                      created_at=now - timedelta(days=40), **budget))
            for session_id, mode in (("turn-1", "turn"), ("live-1", "live")):
                session.add(VoicePracticeSession(
                    id=session_id, user_id=USER_ID, user_telegram_id=TELEGRAM_ID, role="friend",
                    level="hsk1", language="ru", voice="female", mode=mode, started_at=now))
            await session.commit()

    async def asyncTearDown(self):
        if self.engine is None:
            return
        if self.postgres:
            async with self.engine.begin() as connection:
                await connection.execute(text("DROP SCHEMA IF EXISTS " + self.schema + " CASCADE"))
        await self.engine.dispose()

    async def _rows_free(self):
        """On PostgreSQL: can another request lock the user and budget rows now?"""
        if not self.postgres:
            return None
        async with self.engine.connect() as other:
            try:
                for table, row_id in (("users", USER_ID), ("ai_usage_budgets", BUDGET_ID)):
                    await other.execute(
                        text(f"SELECT id FROM {table} WHERE id = :id FOR UPDATE NOWAIT"), {"id": row_id})
            except DBAPIError:
                return False
            finally:
                await other.rollback()
        return True

    def _ai(self, service, *, reply_error=None, reply=None):
        """Patch both AI entry points; each call records what the database held."""
        case = self

        async def transcribe(_ai, **_kwargs):
            case.seen.append(("transcribe", service.session.in_transaction(), await case._rows_free()))
            return _usage("你好")

        async def complete(_ai, **_kwargs):
            case.seen.append(("complete", service.session.in_transaction(), await case._rows_free()))
            if reply_error is not None:
                raise reply_error
            return _usage(json.dumps({**json.loads(REPLY), **(reply or {})}, ensure_ascii=False))

        return (
            patch("app.services.voice_practice_service.settings.OPENAI_API_KEY", "test-key"),
            patch.object(AIService, "transcribe_voice_with_usage", transcribe),
            patch.object(AIService, "complete_messages_with_usage", complete),
        )

    async def _run(self, method, *, reply_error=None, reply=None, **kwargs):
        async with self.sessions() as session:
            service = VoicePracticeService(session)
            actor = await session.get(User, USER_ID)  # PWA routes pass the account row
            first, second, third = self._ai(service, reply_error=reply_error, reply=reply)
            with first, second, third:
                return await getattr(service, method)(actor, **kwargs)

    def _assert_free_during_ai(self, names):
        free = True if self.postgres else None
        self.assertEqual([(name, False, free) for name in names], self.seen)

    async def _stored(self):
        async with self.sessions() as session:
            sources = sorted((await session.execute(select(AIUsageEvent.source))).scalars())
            budgets = {row.id: row for row in (await session.execute(select(AIUsageBudget))).scalars()}
            turns = {row.id: row.turn_count for row in (await session.execute(select(VoicePracticeSession))).scalars()}
        return sources, budgets, turns

    async def test_upload_turn_waits_on_ai_without_a_transaction_and_records_both_calls(self):
        result = await self._run("process_message", session_id="turn-1",
                                 audio_bytes=b"voice", filename="voice.webm")

        self._assert_free_during_ai(["transcribe", "complete"])
        self.assertEqual("你好", result["transcription"])
        self.assertEqual("你好！", result["chinese_reply"])
        sources, budgets, turns = await self._stored()
        self.assertEqual(["voice_practice_reply", "voice_practice_transcribe"], sources)
        self.assertGreater(budgets[BUDGET_ID].current_window_spent_usd, 0)
        self.assertEqual(1, turns["turn-1"])

    async def test_typed_turn_waits_on_ai_without_a_transaction(self):
        await self._run("process_message", session_id="turn-1",
                        audio_bytes=b"", filename="", text="你好")

        self._assert_free_during_ai(["complete"])
        sources, _, turns = await self._stored()
        self.assertEqual(["voice_practice_reply"], sources)
        self.assertEqual(1, turns["turn-1"])

    async def test_a_failed_reply_stores_no_usage_and_no_turn(self):
        with self.assertRaises(VoicePracticeError) as raised:
            await self._run("process_message", reply_error=RuntimeError("provider down"),
                            session_id="turn-1", audio_bytes=b"voice", filename="voice.webm")

        self.assertEqual("AI_FAILED", raised.exception.code)
        self._assert_free_during_ai(["transcribe", "complete"])
        sources, budgets, turns = await self._stored()
        self.assertEqual([], sources)
        self.assertEqual(0, budgets[BUDGET_ID].current_window_spent_usd)
        self.assertEqual(0, turns["turn-1"])
        # The budget check's own correction is kept: that period is over
        # whatever the AI answered.
        self.assertEqual("expired", budgets[ENDED_BUDGET_ID].status)
        self.assertEqual("active", budgets[BUDGET_ID].status)

    async def test_pronunciation_waits_on_ai_without_a_transaction(self):
        result = await self._run("score_pronunciation", target="你好", target_pinyin="nǐ hǎo",
                                 audio_bytes=b"voice", filename="voice.webm",
                                 language="ru", level="hsk1")

        self._assert_free_during_ai(["transcribe"])
        self.assertTrue(result["passed"])
        sources, budgets, _ = await self._stored()
        self.assertEqual(["voice_practice_pronounce"], sources)
        self.assertGreater(budgets[BUDGET_ID].current_window_spent_usd, 0)

    async def test_live_turn_evaluation_waits_on_ai_without_a_transaction(self):
        result = await self._run("process_live_turn", session_id="live-1", transcription="你好",
                                 assistant_text="你好！", provider_usage=_usage(""))

        self._assert_free_during_ai(["complete"])
        self.assertEqual("nǐ hǎo", result["pinyin"])
        sources, budgets, turns = await self._stored()
        self.assertEqual(["voice_live_audio", "voice_live_evaluation"], sources)
        self.assertGreater(budgets[BUDGET_ID].current_window_spent_usd, 0)
        self.assertEqual(1, turns["live-1"])


    async def test_a_mistake_the_partner_corrected_aloud_is_kept_but_not_repeated_in_chat(self):
        fix = {"correction": "我昨天去了。", "error_type": "grammar"}
        spoken = await self._run("process_live_turn", session_id="live-1", transcription="我昨天去",
                                 assistant_text="Нужно «了». 我昨天去了。", provider_usage=_usage(""),
                                 reply={**fix, "partner_corrected": True})
        silent = await self._run("process_live_turn", session_id="live-1", transcription="我昨天去",
                                 assistant_text="你去哪儿？", provider_usage=_usage(""),
                                 reply={**fix, "partner_corrected": False})

        self.assertIsNone(spoken["correction"])
        self.assertEqual("我昨天去了。", silent["correction"])
        async with self.sessions() as session:
            item = await session.get(VoicePracticeSession, "live-1")
        # Mistake review and the result screen read these.
        self.assertEqual(["我昨天去了。"] * 2, item.corrections)
        self.assertEqual([("我昨天去了。", "grammar")] * 2,
                         [(turn["correction"], turn["error_type"]) for turn in item.history])

    async def test_the_result_waits_for_the_relay_to_store_the_last_turn(self):
        async with self.sessions() as session:
            (await session.get(VoicePracticeSession, "live-1")).live_connection_token = "relay"
            await session.commit()

        async def never(*_args, **_kwargs):
            await asyncio.Event().wait()

        async def relay():
            over = asyncio.Event()
            asyncio.get_running_loop().call_later(0.05, over.set)
            async with self.sessions() as session:
                service = VoicePracticeService(session)
                with patch.object(AIService, "complete_messages_with_usage", never):
                    await service.process_live_turn(
                        TELEGRAM_ID, session_id="live-1", transcription="你好", assistant_text="你好！",
                        provider_usage=_usage(""), hurry=over)
                (await session.get(VoicePracticeSession, "live-1")).live_connection_token = None
                await session.commit()

        async def end():
            async with self.sessions() as session:
                return await VoicePracticeService(session).end_session(TELEGRAM_ID, "live-1")

        _, result = await asyncio.wait_for(asyncio.gather(relay(), end()), 4)

        self.assertEqual(1, result["message_count"])
        sources, _, turns = await self._stored()
        self.assertEqual((["voice_live_audio"], 1), (sources, turns["live-1"]))

    async def test_an_abandoned_relay_does_not_hold_the_result(self):
        async with self.sessions() as session:
            item = await session.get(VoicePracticeSession, "live-1")
            item.live_connection_token = "dead"
            await session.commit()
            with patch("app.services.voice_practice_service.LIVE_RELEASE_WAIT_SECONDS", 0.2):
                result = await VoicePracticeService(session).end_session(TELEGRAM_ID, "live-1")
        self.assertEqual(0, result["message_count"])

    async def test_a_live_turn_without_words_costs_money_but_not_the_daily_conversation(self):
        result = await self._run("record_live_usage", session_id="live-1", provider_usage=_usage(""))

        sources, budgets, turns = await self._stored()
        self.assertEqual(["voice_live_audio"], sources)
        self.assertGreater(budgets[BUDGET_ID].current_window_spent_usd, 0)
        self.assertGreater(result["session_cost_usd"], 0)
        self.assertEqual(0, turns["live-1"])


class SQLiteVoiceAITransactionTests(VoiceAITransactionChecks, unittest.IsolatedAsyncioTestCase):
    pass


@unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "PWA_PARITY_TEST_DATABASE_URL not set")
class PostgreSQLVoiceAITransactionTests(VoiceAITransactionChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
