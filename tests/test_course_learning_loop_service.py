"""Allocation is canonical, immutable, passive and never an item permission."""
import json
import re
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import app.db.models  # noqa: F401
from pydantic import ValidationError
from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.repositories.user_repo import UserRepository
from app.services.course_learning_loop_service import (
    ASSIGNED_EVENT, ASSIGNMENT_KEY, CAPABILITY_HEADER, EVENT_NAMES, EXPERIMENT_ID, RUN_SOURCE, RECEIPT_EVENT_NAMES,
    FALLBACK_EVENT, SETTINGS_KEY, SHADOW_EVENT, CourseLearningLoopService,
    Assignment, LearningLoopSettings, ModeUpdate, allocation_counts, assignment_bucket, has_capability,
)
from app.services.course_miniapp_analytics_service import (
    CourseMiniAppAnalyticsService, PASSIVE_SERVER_EVENT_NAMES,
)

STAMP = datetime(2026, 12, 2, 8, tzinfo=timezone.utc)
# 4.2: the empty observation aggregate (no plan, exit, audio or fallback facts).
EMPTY_DELIVERY = {
    "plans": {
        "treatment": {"facts": 0, "accounts": 0, "probe": {"placed": 0, "not_placed": 0, "none": 0},
                      "delivery": {"placed": 0, "no_budget": 0, "reservation_budget": 0, "no_retrieval": 0,
                                   "unavailable": 0, "reserved_slots": 0, "no_plan": 0}},
        "control": {"facts": 0, "accounts": 0, "probe": {"placed": 0, "not_placed": 0, "none": 0}}},
    "observations": {
        "exit": {"facts": 0, "accounts": 0, "reasons": {"lesson_closed": 0, "app_closed": 0}},
        "audio": {"facts": 0, "accounts": 0, "reasons": {"role": 0, "plain": 0}},
        "fallback": {"facts": 0, "accounts": 0, "reasons": {"start_expired": 0, "start_failed": 0,
                                                             "render_failed": 0, "answer_unavailable": 0}}},
    "late_observations": 0, "unrecognized_facts": 0, "time_basis": "server_accepted"}



class LearningLoopSettingsTests(unittest.TestCase):
    def test_calendar_window_is_derived_from_original_t0_without_mutating_storage(self):
        config = LearningLoopSettings(mode="ab", activated_at=STAMP)
        self.assertEqual(config.for_time(STAMP-timedelta(microseconds=1)).mode, "off")
        self.assertEqual(config.for_time(STAMP).mode, "ab")
        self.assertEqual(config.for_time(STAMP+timedelta(days=28, microseconds=-1)).mode, "ab")
        for days in (28, 45, 90):
            self.assertEqual(config.for_time(STAMP+timedelta(days=days)).mode, "off")
        self.assertEqual(config.mode, "ab")
        self.assertEqual(config.activated_at, STAMP)
        self.assertEqual(LearningLoopSettings(mode="shadow").for_time(STAMP).mode, "shadow")

    def test_legacy_settings_are_readable_but_cannot_claim_the_new_activation_policy(self):
        raw = dict(mode="ab", veto=False, revision=1, activated_at=STAMP.isoformat())
        value = LearningLoopSettings.from_raw(json.dumps(raw))
        self.assertIsNotNone(value)
        self.assertIsNone(value.policy_version)
        self.assertEqual(value.for_time(STAMP).mode, "off")
        for version in (True, "1", 2):
            self.assertIsNone(LearningLoopSettings.from_raw(json.dumps({**raw, "policy_version": version})))

    def test_strict_storage_and_command_validation(self):
        self.assertEqual(LearningLoopSettings.from_raw(None).mode, "off")
        for value in ("", "{}", "[]", "null", '{"mode":"ab"}',
                      '{"mode":"off","veto":0,"revision":1,"activated_at":null}',
                      '{"mode":"off","veto":false,"revision":"1","activated_at":null}',
                      '{"mode":"ab","veto":false,"revision":1,"activated_at":null}'):
            self.assertIsNone(LearningLoopSettings.from_raw(value), value)
        for mode, veto in (("treatment", False), ("AB", False), ("ab", 0), ("ab", "false")):
            with self.assertRaises(ValidationError):
                ModeUpdate(mode=mode, veto=veto)

    def test_independent_stable_balanced_account_seed_and_exact_capability(self):
        buckets = [assignment_bucket(uid) for uid in range(1, 10001)]
        self.assertTrue(4700 < sum(n < 50 for n in buckets) < 5300)
        self.assertEqual(buckets[76], assignment_bucket(77))
        self.assertNotEqual(buckets, [assignment_bucket(uid, shadow=True) for uid in range(1, 10001)])
        self.assertTrue(has_capability(EXPERIMENT_ID))
        for raw in (None, "", "true", "Learning_loop_v1", "learning_loop_v1,other", " learning_loop_v1"):
            self.assertFalse(has_capability(raw))


class LearningLoopTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as db:
            db.add_all([User(id=uid, telegram_id=None if uid != 1 else 7001,
                            full_name="Synthetic learner", level="hsk1", status="free",
                            created_at=STAMP - timedelta(days=uid), last_active_at=STAMP - timedelta(days=uid))
                        for uid in range(1, 5)])
            await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def mode(self, mode, *, veto=False, now=STAMP):
        async with self.sessions() as db:
            config = await CourseLearningLoopService(db).save_settings(mode=mode, veto=veto, now=now)
            await db.commit()
            return config

    async def resolve(self, uid=1, *, client="telegram", capability=EXPERIMENT_ID, now=STAMP):
        async with self.sessions() as db:
            result = await CourseLearningLoopService(db).resolve_map(await db.get(User, uid),
                client=client, capability=capability, now=now)
            await db.commit()
            return result

    async def test_closed_pilot_keeps_buckets_but_starts_a_clean_window_once(self):
        launch = STAMP + timedelta(minutes=10)
        async with self.sessions() as db:
            pilot = LearningLoopSettings(mode="off", activated_at=STAMP, revision=3)
            await BotSettingRepository(db).set("course_learning_loop_v1", pilot.model_dump_json())
            for uid, bucket in enumerate((99, 43, 2, 86), 1):
                old = Assignment(arm="treatment" if bucket < 50 else "control", bucket=bucket,
                    cohort="existing", ab_enrolled_at=STAMP, activated_at=STAMP, client="android",
                    access_state="free").model_dump(mode="json")
                old["content_version"] = "6d3b0a86a640a27791c0920c63f0bc807531811b"
                db.add(Event(user_id=uid, source="learning_loop_v1", event_name=ASSIGNED_EVENT,
                    dedupe_key="learning_loop_v1:assigned:v1", created_at=STAMP, payload_json=json.dumps(old)))
            await db.commit()
            self.assertIsNone((await CourseLearningLoopService(db).get_settings()).activated_at)
            self.assertEqual((await allocation_counts(db, since=STAMP, now=launch))["assigned_accounts"], 0)
        self.assertIsNone(await self.resolve())
        self.assertEqual((await self.mode("ab", now=launch)).activated_at, launch)
        # Frozen pilot vectors guard both the original salt and the 50/50 cut.
        for uid, bucket in enumerate((99, 43, 2, 86), 1):
            self.assertEqual(assignment_bucket(uid), bucket)
            current = await self.resolve(uid, now=launch)
            self.assertEqual(current["arm"], "treatment" if bucket < 50 else "control")
            self.assertEqual(current["ab_enrolled_at"], launch.isoformat())
        await self.mode("off", now=launch + timedelta(minutes=1))
        resume = await self.mode("ab", now=launch + timedelta(days=1))
        self.assertEqual(resume.activated_at, launch)
        async with self.sessions() as db:
            counts = await allocation_counts(db, since=STAMP, now=launch + timedelta(days=1))
            self.assertEqual((counts["assigned_accounts"], counts["assignment_facts"]), (4, 4))
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event)
                .where(Event.event_name == ASSIGNED_EVENT)), 8)

    async def test_off_repair_cannot_restart_existing_enrollment_after_losing_t0(self):
        await self.mode('ab')
        self.assertIsNotNone(await self.resolve())
        async with self.sessions() as db:
            await BotSettingRepository(db).set(SETTINGS_KEY,'corrupt-setting')
            await db.commit()
        await self.mode('off',veto=True)
        with self.assertRaises(ValueError):
            await self.mode('ab',now=STAMP+timedelta(days=29))
        self.assertEqual(len(await self.facts()),1)

    async def test_all_capable_cohorts_enroll_until_exact_calendar_end_and_never_renew(self):
        await self.mode("ab")
        last = STAMP+timedelta(days=28, microseconds=-1)
        async with self.sessions() as db:
            db.add(User(id=99, full_name="Synthetic new learner", level="hsk1", status="free", created_at=last))
            await db.commit()
        old = await self.resolve(1, client="android", now=last)
        new = await self.resolve(99, client="iphone_pwa", now=last)
        self.assertIsNotNone(old)
        self.assertIsNotNone(new)
        async with self.sessions() as db:
            a, _ = await CourseLearningLoopService(db)._assignment(99)
            self.assertEqual(a.cohort, "new")
        for client in ("telegram", "iphone_pwa", "android"):
            self.assertIsNone(await self.resolve(2, client=client, now=STAMP+timedelta(days=28)))
        self.assertIsNone(await self.resolve(1, now=STAMP+timedelta(days=28)))
        off = await self.mode("off", now=STAMP+timedelta(days=28))
        self.assertEqual(off.activated_at, STAMP)
        with self.assertRaises(ValueError):
            await self.mode("ab", now=STAMP+timedelta(days=29))
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.event_name==ASSIGNED_EVENT)),2)
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseXpEvent)),0)

    async def facts(self, name=ASSIGNED_EVENT):
        async with self.sessions() as db:
            return (await db.scalars(select(Event).where(Event.event_name == name))).all()

    async def test_off_does_not_create_defaults_or_facts_and_costs_one_indexed_read(self):
        queries = []
        def capture(conn, cursor, statement, params, context, many):
            if statement.lower().startswith("select"):
                queries.append(statement)
        async with self.sessions() as db:
            user = await db.get(User, 1)
            event.listen(self.engine.sync_engine, "before_cursor_execute", capture)
            try:
                self.assertIsNone(await CourseLearningLoopService(db).resolve_map(user, client="telegram"))
            finally:
                event.remove(self.engine.sync_engine, "before_cursor_execute", capture)
            self.assertEqual(len(queries), 1)
            self.assertIn("bot_settings.key =", queries[0].replace('"', ''))
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event)), 0)
            self.assertIsNone(await BotSettingRepository(db).get(SETTINGS_KEY))

    async def test_shadow_then_ab_enrolls_afresh_without_shadow_clocks(self):
        shadow = await self.mode("shadow")
        self.assertIsNone(shadow.activated_at)
        for _ in range(2):
            self.assertIsNone(await self.resolve())
        self.assertEqual(len(await self.facts(SHADOW_EVENT)), 1)
        self.assertEqual(await self.facts(), [])
        shadow_data = json.loads((await self.facts(SHADOW_EVENT))[0].payload_json)
        self.assertIn("shadow_seen_at", shadow_data)
        self.assertNotIn("ab_enrolled_at", shadow_data)
        self.assertNotIn("cohort", shadow_data)
        activated = STAMP + timedelta(days=3)
        await self.mode("ab", now=activated)
        enrolled = activated + timedelta(hours=5)
        result = await self.resolve(now=enrolled)
        self.assertEqual(result["ab_enrolled_at"], enrolled.isoformat())
        self.assertFalse(result["treatment_available"])
        self.assertEqual(len(await self.facts()), 1)

    async def test_account_identity_client_switch_and_late_delivery_never_reroll(self):
        await self.mode("ab")
        first = await self.resolve(2, client="iphone_pwa")  # no Telegram identity
        async with self.sessions() as db:
            (await db.get(User, 2)).telegram_id = 8002
            await db.commit()
        again = await self.resolve(2, client="android", now=STAMP + timedelta(days=9))
        self.assertEqual(first, again)
        row = (await self.facts())[0]
        self.assertEqual(row.user_id, 2)
        self.assertIsNone(row.telegram_id)
        self.assertEqual(json.loads(row.payload_json)["client"], "iphone_pwa")
        self.assertEqual(json.loads(row.payload_json)["purchase_eligibility"], "eligible")
        self.assertEqual(json.loads(row.payload_json)["business"]["history"], "retained_ledger")

    async def test_capability_gate_is_symmetric_and_cohort_uses_t0(self):
        await self.mode("ab")
        for uid in range(1, 5):
            self.assertIsNone(await self.resolve(uid, capability=None))
        self.assertEqual(await self.facts(), [])
        async with self.sessions() as db:
            (await db.get(User, 4)).created_at = STAMP
            await db.commit()
        for uid in range(1, 5):
            self.assertIsNotNone(await self.resolve(uid, client="android"))
        rows = await self.facts()
        self.assertEqual(len(rows), 4)
        cohorts = {row.user_id: json.loads(row.payload_json)["cohort"] for row in rows}
        self.assertEqual(cohorts, {1: "existing", 2: "existing", 3: "existing", 4: "new"})

    async def test_off_veto_restart_and_incapable_fallback_preserve_membership(self):
        await self.mode("ab")
        first = await self.resolve()
        await self.mode("off", now=STAMP + timedelta(days=1))
        self.assertIsNone(await self.resolve())
        await self.mode("ab", veto=True, now=STAMP + timedelta(days=2))
        self.assertIsNone(await self.resolve(2))
        resumed = await self.mode("ab", now=STAMP + timedelta(days=3))
        self.assertEqual(resumed.activated_at, STAMP)
        self.assertEqual(resumed.revision, 4)
        self.assertIsNone(await self.resolve(capability=None))
        self.assertIsNone(await self.resolve(capability=None))
        self.assertEqual(len(await self.facts(FALLBACK_EVENT)), 1)
        again = await self.resolve(now=STAMP + timedelta(days=4))
        self.assertEqual(first["arm"], again["arm"])
        self.assertEqual(first["ab_enrolled_at"], again["ab_enrolled_at"])
        self.assertEqual(len(await self.facts()), 1)

    async def test_invalid_or_conflicting_evidence_fails_closed_without_repair(self):
        await self.mode("ab")
        await self.resolve()
        async with self.sessions() as db:
            row = await db.scalar(select(Event).where(Event.event_name == ASSIGNED_EVENT))
            original = json.loads(row.payload_json)
            broken = {**original, "arm": "treatment" if original["arm"] == "control" else "control"}
            row.payload_json = json.dumps(broken)
            await db.commit()
        self.assertIsNone(await self.resolve())
        self.assertEqual(json.loads((await self.facts())[0].payload_json), broken)
        for broken_payload in ({k:v for k,v in original.items() if k != "seed"},
                               {**original, "bucket": str(original["bucket"])}, {**original, "version": 3}):
            async with self.sessions() as db:
                row = await db.scalar(select(Event).where(Event.event_name == ASSIGNED_EVENT))
                row.payload_json = json.dumps(broken_payload)
                await db.commit()
            self.assertIsNone(await self.resolve())
        async with self.sessions() as db:
            row = await db.scalar(select(Event).where(Event.event_name == ASSIGNED_EVENT))
            row.payload_json = json.dumps(original)
            db.add(Event(user_id=1, event_name=ASSIGNED_EVENT, source=RUN_SOURCE,
                         dedupe_key="conflicting-version", payload_json=row.payload_json, created_at=STAMP))
            await db.commit()
        self.assertIsNone(await self.resolve())
        self.assertEqual(len(await self.facts()), 2)

    async def test_blocked_unknown_client_and_future_activation_do_not_enroll(self):
        await self.mode("ab", now=STAMP + timedelta(days=1))
        self.assertIsNone(await self.resolve())
        self.assertIsNone(await self.resolve(client="desktop"))
        async with self.sessions() as db:
            (await db.get(User, 1)).status = "blocked"
            await db.commit()
        self.assertIsNone(await self.resolve(now=STAMP + timedelta(days=2)))
        self.assertEqual(await self.facts(), [])

    async def test_assignment_names_are_server_only_passive_and_award_nothing(self):
        await self.mode("ab")
        await self.resolve()
        self.assertTrue(set(EVENT_NAMES + RECEIPT_EVENT_NAMES) <= PASSIVE_SERVER_EVENT_NAMES)
        async with self.sessions() as db:
            for name in EVENT_NAMES + RECEIPT_EVENT_NAMES:
                result = await CourseMiniAppAnalyticsService(db).record_client_event(
                    event_name=name, user_id=1, telegram_id=7001, payload={"arm": "treatment"})
                self.assertFalse(result["ok"])
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseXpEvent)), 0)
            self.assertEqual((await db.get(User, 1)).last_active_at,
                             (STAMP - timedelta(days=1)).replace(tzinfo=None))

    async def test_failed_allocation_does_not_block_base_study(self):
        await self.mode("ab")
        async with self.sessions() as db:
            service = CourseLearningLoopService(db)
            with patch.object(service, "_assignment", side_effect=RuntimeError("private failure")):
                self.assertIsNone(await service.resolve_map(await db.get(User, 1), client="telegram",
                                                           capability=EXPERIMENT_ID, now=STAMP))
            await db.commit()
        self.assertEqual(await self.facts(), [])

    async def test_aggregate_is_bounded_content_free_and_not_outcome_evidence(self):
        await self.mode("ab")
        await self.resolve()
        await self.mode("shadow")
        await self.resolve(2)
        async with self.sessions() as db:
            result = await allocation_counts(db, since=STAMP - timedelta(days=60), now=STAMP + timedelta(days=1))
            self.assertEqual(result, {"assignment_facts": 1, "assigned_accounts": 1,
                "shadow_observations": 1, "fallback_facts": 0, "outcomes": None, "treatment_delivery": EMPTY_DELIVERY,
                "receipts": dict(issued=0, started=0, shown=0, revealed=0, answered=0),
                "result_evidence": dict(demonstration_facts=0, demonstrated_accounts=0, baseline_facts=0)})
        self.assertNotIn("ab_enrolled_at", json.dumps(result))

    async def test_coverage_counts_exceed_detail_cap_without_loading_payloads(self):
        async with self.sessions() as db:
            await db.execute(Event.__table__.insert(), [dict(user_id=1, event_name=SHADOW_EVENT,
                source=RUN_SOURCE, dedupe_key=f"synthetic:{i}", created_at=STAMP,
                payload_json='{"private":"never-read"}') for i in range(6001)])
            await db.commit()
            statements = []
            def capture(conn, cursor, statement, params, context, many):
                statements.append(statement.lower())
            event.listen(self.engine.sync_engine, "before_cursor_execute", capture)
            try:
                result = await allocation_counts(db, since=STAMP - timedelta(days=60), now=STAMP + timedelta(days=1))
            finally:
                event.remove(self.engine.sync_engine, "before_cursor_execute", capture)
            self.assertEqual(result["shadow_observations"], 6001)
            # The allocation counts plus the four 4.2 delivery aggregates: all
            # grouped in SQL. Only the delivery ones look inside a payload, and
            # only to extract one closed word in SQL; no payload row is loaded.
            self.assertEqual(len(statements), 5)
            self.assertTrue(all("group by" in statement for statement in statements))
            self.assertNotIn("payload_json", statements[0])
            for statement in statements[1:]:
                inside = re.sub(r"json_(valid|type|extract)\(course_miniapp_events\.payload_json", "", statement)
                self.assertNotIn("payload_json", inside)

    async def test_purge_removes_canonical_assignment_and_leaves_other_owner(self):
        await self.mode("ab")
        await self.resolve(1)
        await self.resolve(2, client="iphone_pwa")
        async with self.sessions() as db:
            self.assertTrue(await UserRepository(db).delete_by_user_id(2))
            await db.commit()
        self.assertEqual([row.user_id for row in await self.facts()], [1])


if __name__ == "__main__":
    unittest.main()
