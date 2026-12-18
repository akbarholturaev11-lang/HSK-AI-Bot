"""Typed first-party settings: bounded reads, raw CAS, exact proof and audit."""
import json
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import event, func, select

from app.admin_api import pwa_settings as api
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
from app.admin_api.pwa_step_up import begin_step_up, operation_digest, verify_step_up
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.api.admin_entitlements import create_admin_entitlements_router
from app.db.models.bot_setting import BotSetting
from app.db.models.course_ad import CourseAdView
from app.db.models.course_track_state import CourseTrackState
from app.db.models.payment import Payment
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.ad_placement_service import (
    AD_PLACEMENTS_KEY, MAX_DAILY_CAP, SETTINGS_VERSION, AdPlacementService, default_settings,
)
from app.services.ai_provider import ACTIVE_GEMINI_MODEL_KEY, GEMINI_MODEL_OPTIONS
from app.services.subscription_miniapp_service import PAYMENT_DETAILS_KEY, PAYMENT_DETAILS_ALIF_KEY
from app.services.support_contact_service import ADMIN_CONTACT_KEY
from app.services.android_update_policy_service import ANDROID_UPDATE_ALLOWED_VERSIONS_KEY
from tests import test_admin_pwa_payment_review as fixtures
from tests.test_admin_pwa_webauthn_crypto_vectors import CRED_ID, make_assertion


class AdminPwaSettingsTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = fixtures.AdminPwaPaymentReviewTests.asyncTearDown

    async def test_ad_placements_read_is_opt_in_and_preserves_unknown_view_attribution(self):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add(BotSetting(key=AD_PLACEMENTS_KEY, value=json.dumps({
                "version": 1, "placements": {
                    "lesson_end": {"clients": ["miniapp", "desktop"]},
                },
            })))
            db.add_all(CourseAdView(
                user_id=101, user_telegram_id=98765432101, level="hsk1", lesson_order=1,
                placement="lesson_end", client=client, completed=completed, created_at=now-age,
            ) for client, completed, age in (
                ("pwa", True, timedelta(days=1)),
                ("android", False, timedelta(days=2)),
                (None, False, timedelta(days=1)),
                ("unmapped", True, timedelta(days=3)),
                ("pwa", True, timedelta(days=8)),
            ))
            await db.commit()
        statements = []

        def observe(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement.lower())

        event.listen(self.engine.sync_engine, "before_cursor_execute", observe)
        try:
            ordinary = await self.post("read", {})
            self.assertEqual(ordinary.status_code, 200, ordinary.text)
            self.assertNotIn("ad_placements", ordinary.json()["settings"])
            self.assertFalse(any("course_ad_views" in query for query in statements))
            statements.clear()
            response = await self.post("read", {"kind": "ad_placements"})
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", observe)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("no-store", response.headers["cache-control"])
        self.assertNotIn("98765432101", response.text)
        payload = response.json()
        self.assertEqual(set(payload["settings"]), {"ad_placements"})
        config = payload["settings"]["ad_placements"]
        self.assertEqual(config["version"], SETTINGS_VERSION)
        self.assertEqual(config["placements"]["lesson_end"]["clients"], ["miniapp", "desktop", "pwa"])
        self.assertEqual(payload["stats"]["days"], 7)
        self.assertEqual(payload["stats"]["placements"]["lesson_end"], {
            "miniapp": {"views": 0, "completed": 0},
            "pwa": {"views": 1, "completed": 1},
            "android": {"views": 1, "completed": 0},
            "desktop": {"views": 0, "completed": 0},
            "unknown": {"views": 2, "completed": 1},
        })
        self.assertEqual(sum("course_ad_views" in sql for sql in statements), 1)
        self.assertEqual(sum("bot_settings" in sql for sql in statements), 1)
        self.assertEqual((await self.post("read", {"kind": "ad_placements", "days": 30})).status_code, 400)
        self.assertEqual((await self.post("read", {"kind": "ad_placements"}, cookie=None)).status_code, 401)

    async def test_ad_placement_signed_save_touches_one_rule_and_audits_only_bound_payload(self):
        baseline = default_settings().public_payload()["placements"]
        proposed = deepcopy(baseline)
        proposed["lesson_end"].update(enabled=False, daily_cap=2)
        command = await self.prepare({"kind": "ad_placements", "version": 2, "placements": proposed})
        self.assertEqual(command.operation()["target"], "ad-placements")
        step_id = await self.proof(command, signed=True)
        payload = {**command.model_dump(), "step_up_id": step_id}
        altered = deepcopy(payload)
        altered["change"]["placements"]["lesson_end"]["daily_cap"] = 3
        self.assertEqual((await self.post("save", altered)).status_code, 403)
        reply = await self.post("save", payload)
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(reply.json()["setting"]["placements"], proposed)
        self.assertEqual((await self.post("save", payload)).status_code, 403)
        async with self.sessions() as db:
            stored = await AdPlacementService(db).get_settings()
            self.assertEqual(stored.public_payload()["placements"]["screen_center"], baseline["screen_center"])
            self.assertFalse(stored.rule("lesson_end").enabled)
            self.assertEqual(stored.updated_by_telegram_id, (await db.get(User, 101)).telegram_id)
            rows = (await db.scalars(select(BotSetting.key))).all()
            self.assertEqual(rows, [AD_PLACEMENTS_KEY])
            audit = (await db.scalars(select(AdminPwaCommandAudit))).one()
            self.assertEqual((audit.action, audit.target, audit.step_up_id),
                             ("settings.update", "ad-placements", step_id))
            self.assertEqual(audit.payload_hash, operation_digest(**command.operation()))
            self.assertEqual(set(json.loads(audit.result_json)),
                             {"kind", "previous_hash", "result_hash"})

    async def test_ad_placements_reject_unsafe_scope_desktop_and_multi_placement_changes(self):
        baseline = default_settings().public_payload()["placements"]
        invalid_changes = []
        for changes in (
            {"clients": []}, {"enabled": False, "clients": []}, {"clients": ["future_platform"]},
            {"clients": ["pwa", "pwa", "desktop"]}, {"clients": ["pwa"]},
            {"enabled": "false"}, {"daily_cap": MAX_DAILY_CAP + 1}, {"skip_after_seconds": -1},
            {"ad_types": ["odiy"]},
        ):
            proposed = deepcopy(baseline)
            proposed["lesson_end"].update(changes)
            invalid_changes.append({"kind": "ad_placements", "version": 2, "placements": proposed})
        invalid_changes += [
            {"kind": "ad_placements", "version": 1, "placements": baseline},
            {"kind": "ad_placements", "version": 2, "placements": {"screen_center": baseline["screen_center"]}},
            {"kind": "ad_placements", "version": 2, "placements": baseline},
        ]
        proposed = {key: {**rule, "daily_cap": 2} for key, rule in baseline.items()}
        invalid_changes.append({"kind": "ad_placements", "version": 2, "placements": proposed})
        for change in invalid_changes:
            with self.subTest(change=change):
                self.assertEqual((await self.post("prepare", {"change": change})).status_code, 400)

        # A valid, bound proof cannot bypass the desktop rule at execution.
        alternate = deepcopy(baseline)
        alternate["lesson_end"]["daily_cap"] = 2
        command = await self.prepare({"kind": "ad_placements", "version": 2, "placements": alternate})
        alternate["lesson_end"]["clients"].remove("desktop")
        rejected = api.SettingsCommand(
            change=api.AdPlacementsSetting.model_validate({
                "kind": "ad_placements", "version": 2, "placements": alternate,
            }),
            expected_hash=command.expected_hash,
        )
        step_id = await self.proof(rejected, signed=True)
        response = await self.post("save", {**rejected.model_dump(), "step_up_id": step_id})
        self.assertEqual(response.status_code, 400)
        async with self.sessions() as db:
            self.assertIsNone(await db.get(BotSetting, AD_PLACEMENTS_KEY))
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 0)
            self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "verified")

    async def test_desktop_alone_cannot_authorize_a_signed_placement_change(self):
        baseline = default_settings().public_payload()["placements"]
        active = deepcopy(baseline)
        active["lesson_end"]["daily_cap"] = 2
        command = await self.prepare({"kind": "ad_placements", "version": 2, "placements": active})

        cases = ({"clients": ["desktop"], "daily_cap": 7}, {"clients": ["desktop"], "enabled": False})
        for sign_count, fields in enumerate(cases, start=1):
            with self.subTest(fields=fields):
                proposed = deepcopy(baseline)
                proposed["lesson_end"].update(fields)
                change = {"kind": "ad_placements", "version": 2, "placements": proposed}
                self.assertEqual((await self.post("prepare", {"change": change})).status_code, 400)
                # A correctly bound older proof still cannot authorize this payload.
                invalid_command = api.SettingsCommand(change=api.AdPlacementsSetting.model_validate(change),
                                                       expected_hash=command.expected_hash)
                step_id = await self.proof(invalid_command, signed=True, sign_count=sign_count)
                response = await self.post("save", {**invalid_command.model_dump(), "step_up_id": step_id})
                self.assertEqual(response.status_code, 400)
                async with self.sessions() as db:
                    self.assertIsNone(await db.get(BotSetting, AD_PLACEMENTS_KEY))
                    self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 0)
                    self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "verified")

        step_id = await self.proof(command, signed=True, sign_count=3)
        proposed["lesson_end"]["clients"] = []
        empty = {"kind": "ad_placements", "version": 2, "placements": proposed}
        self.assertEqual((await self.post("prepare", {"change": empty})).status_code, 400)
        self.assertEqual((await self.post("save", {
            "change": empty, "expected_hash": command.expected_hash, "step_up_id": step_id,
        })).status_code, 400)
        async with self.sessions() as db:
            self.assertIsNone(await db.get(BotSetting, AD_PLACEMENTS_KEY))
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 0)
            self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "verified")

    async def test_historical_desktop_membership_survives_global_off_and_active_save(self):
        baseline = default_settings().public_payload()
        for rule in baseline["placements"].values():
            rule["clients"] = ["desktop"]
        async with self.sessions() as db:
            await AdPlacementService(db).save_settings(baseline)
            await db.commit()

        proposed = deepcopy(baseline["placements"])
        proposed["lesson_end"]["daily_cap"] = 7
        change = {"kind": "ad_placements", "version": 2, "placements": proposed}
        self.assertEqual((await self.post("prepare", {"change": change})).status_code, 400)
        proposed["lesson_end"]["enabled"] = False
        self.assertEqual((await self.post("prepare", {"change": change})).status_code, 400)
        proposed["lesson_end"]["daily_cap"] = baseline["placements"]["lesson_end"]["daily_cap"]
        command = await self.prepare(change)
        step = await self.proof(command, signed=True)
        saved = await self.post("save", {**command.model_dump(), "step_up_id": step})
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json()["setting"]["placements"], proposed)

        proposed["lesson_end"]["enabled"] = True
        self.assertEqual((await self.post("prepare", {"change": change})).status_code, 400)
        proposed["lesson_end"]["clients"].append("pwa")
        proposed["lesson_end"]["daily_cap"] = 2
        command = await self.prepare(change)
        step = await self.proof(command, signed=True, sign_count=2)
        saved = await self.post("save", {**command.model_dump(), "step_up_id": step})
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json()["setting"]["placements"], proposed)
        self.assertEqual(proposed["screen_center"], baseline["placements"]["screen_center"])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 2)

    async def test_after_legacy_ad_placement_save_the_same_signed_command_is_stale(self):
        baseline = default_settings().public_payload()["placements"]
        proposed = deepcopy(baseline)
        proposed["lesson_end"]["daily_cap"] = 2
        command = await self.prepare({"kind": "ad_placements", "version": 2, "placements": proposed})
        step_id = await self.proof(command, signed=True)
        legacy_choice = deepcopy(baseline)
        legacy_choice["screen_center"]["skip_after_seconds"] = 11
        app = FastAPI()
        app.include_router(create_admin_entitlements_router(
            session_factory=self.sessions, admin_guard=lambda request: (1001, None),
        ))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://hskai.app") as client:
            saved = await client.post("/api/admin-miniapp/ad-placements/save", json={
                "version": 2, "placements": legacy_choice,
            })
        self.assertEqual(saved.status_code, 200, saved.text)
        response = await self.post("save", {**command.model_dump(), "step_up_id": step_id})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()["error"], "confirmation_changed")
        async with self.sessions() as db:
            self.assertEqual((await AdPlacementService(db).get_settings()).public_payload()["placements"],
                             legacy_choice)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 0)
            self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "verified")

    async def test_learning_loop_mode_and_veto_require_exact_signed_cas_command(self):
        from app.services.course_learning_loop_service import CourseLearningLoopService
        first = await self.prepare({"kind": "learning_loop", "mode": "shadow", "veto": False})
        step_id = await self.proof(first, signed=True)
        self.assertEqual(first.operation()["target"], "learning-loop")
        await self.execute(first, step_id)
        async with self.sessions() as db:
            state = await CourseLearningLoopService(db).get_settings()
            self.assertEqual(state.mode, "shadow")
            self.assertIsNone(state.activated_at)
        activate = await self.prepare({"kind": "learning_loop", "mode": "ab", "veto": False})
        stop = await self.prepare({"kind": "learning_loop", "mode": "off", "veto": True})
        activate_id = await self.proof(activate)
        stop_id = await self.proof(stop)
        await self.execute(stop, stop_id)
        with self.assertRaises(api.CommandError) as changed:
            await self.execute(activate, activate_id)
        self.assertEqual(changed.exception.status, 409)
        async with self.sessions() as db:
            state = await CourseLearningLoopService(db).get_settings()
            self.assertEqual((state.mode, state.veto, state.revision), ("off", True, 2))
            self.assertIsNone(state.activated_at)

    async def test_expired_ab_is_read_only_off_and_signed_veto_still_works_without_renewal(self):
        from app.services.course_learning_loop_service import CourseLearningLoopService
        t0=datetime.now(timezone.utc)-timedelta(days=29)
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode='ab',veto=False,now=t0)
            await db.commit()
        async with self.sessions() as db:
            result=await api.read_settings(db,session_cookie=fixtures.COOKIE,settings_obj=self.settings)
            value=result['settings']['learning_loop']
            self.assertEqual((value['mode'],value['effective_mode']),('ab','off'))
        command=await self.prepare({'kind':'learning_loop','mode':'ab','veto':True})
        await self.execute(command,await self.proof(command,signed=True))
        async with self.sessions() as db:
            saved=await CourseLearningLoopService(db).get_settings()
            self.assertEqual(saved.activated_at,t0)
            self.assertTrue(saved.veto)
        renewal=await self.prepare({'kind':'learning_loop','mode':'ab','veto':False})
        with self.assertRaises(api.CommandError) as changed:
            await self.execute(renewal,await self.proof(renewal))
        self.assertEqual(changed.exception.status,409)

    async def test_learning_loop_setting_has_no_arm_seed_time_or_coercion_input(self):
        change = {"kind": "learning_loop", "mode": "ab", "veto": False}
        for bad in ({"mode": "treatment"}, {"veto": 1}, {"veto": "false"},
                    {"revision": 0}, {"arm": "treatment"}, {"activated_at": "2026-01-01"}):
            with self.assertRaises(ValidationError):
                api.PrepareSettings.model_validate({"change": {**change, **bad}})

    async def test_corrupt_learning_loop_settings_require_signed_off_repair(self):
        from app.services.course_learning_loop_service import SETTINGS_KEY, CourseLearningLoopService
        async with self.sessions() as db:
            await BotSettingRepository(db).set(SETTINGS_KEY, "invalid-state")
            await db.commit()
        activate = await self.prepare({"kind": "learning_loop", "mode": "ab", "veto": False})
        with self.assertRaises(api.CommandError) as changed:
            await self.execute(activate, await self.proof(activate))
        self.assertEqual(changed.exception.status, 409)
        async with self.sessions() as db:
            self.assertIsNone(await CourseLearningLoopService(db).get_settings())
        stop = await self.prepare({"kind": "learning_loop", "mode": "off", "veto": True})
        await self.execute(stop, await self.proof(stop, signed=True))
        async with self.sessions() as db:
            state = await CourseLearningLoopService(db).get_settings()
            self.assertEqual((state.mode, state.veto), ("off", True))
            self.assertIsNone(state.activated_at)

    async def prepare(self, change):
        async with self.sessions() as db:
            result = await api.prepare_settings(db, session_cookie=fixtures.COOKIE,
                request=api.PrepareSettings.model_validate({"change": change}), settings_obj=self.settings)
        return api.SettingsCommand.model_validate(result["operation"]["payload"])

    async def proof(self, command, *, signed=False, sign_count=1):
        if signed:
            async with self.sessions() as db:
                started = await begin_step_up(db, session_cookie=fixtures.COOKIE,
                    settings_obj=self.settings, **command.operation())
            self.assertIsNotNone(started)
            async with self.sessions() as db:
                challenge = bytes((await db.get(AdminPwaStepUp, started.step_up_id)).challenge)
            async with self.sessions() as db:
                self.assertTrue(await verify_step_up(db, session_cookie=fixtures.COOKIE,
                    step_up_id=started.step_up_id, settings_obj=self.settings,
                    credential=make_assertion(self.key, challenge=challenge, sign_count=sign_count)))
            return started.step_up_id
        now, step_id = datetime.now(timezone.utc), str(uuid4())
        operation = command.operation()
        async with self.sessions() as db:
            db.add(AdminPwaStepUp(id=step_id, session_id=self.session_id, user_id=101,
                action=operation["action"], target=operation["target"],
                payload_hash=operation_digest(**operation), challenge=b"S"*32,
                status="verified", credential_id=CRED_ID, verified_at=now,
                created_at=now, expires_at=now+timedelta(seconds=50)))
            await db.commit()
        return step_id

    async def execute(self, command, step_id):
        async with self.sessions() as db:
            return await api.execute_settings(db, session_cookie=fixtures.COOKIE,
                request=api.ExecuteSettings(**command.model_dump(), step_up_id=step_id),
                settings_obj=self.settings)

    async def post(self, path, body, *, cookie=fixtures.COOKIE, origin="https://hskai.app", raw=False):
        app = FastAPI()
        app.include_router(api.create_admin_pwa_settings_router(
            settings_obj=self.settings, session_factory=self.sessions))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://hskai.app",
                headers={"origin": origin}, cookies={ADMIN_PWA_COOKIE_NAME: cookie} if cookie else {}) as client:
            return await client.post("/api/admin/v1/settings/"+path,
                **({"content": body, "headers": {"content-type": "application/json"}} if raw else {"json": body}))

    async def test_read_uses_one_fixed_key_query_never_reads_secrets_or_creates_defaults(self):
        self.settings.PAYMENT_DETAILS = "Environment bank fallback"
        async with self.sessions() as db:
            db.add_all([BotSetting(key="provider_secret", value="DO_NOT_READ"),
                        BotSetting(key=PAYMENT_DETAILS_KEY, value="   "),
                        BotSetting(key="help_video_course_hsk_uz", value="https://example.invalid/old-tutorial")])
            await db.commit()
        statements = []
        def collect(conn, cursor, statement, parameters, context, executemany):
            if "bot_settings" in statement.lower():
                statements.append((statement.lower(), parameters))
        event.listen(self.engine.sync_engine, "before_cursor_execute", collect)
        try:
            response = await self.post("read", {})
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", collect)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["settings"]["payment_details"], {"dc_city": "Environment bank fallback", "alif": ""})
        self.assertEqual(data["settings"]["help_videos"], [])
        self.assertEqual(data["options"]["help_video_keys"], [])
        self.assertNotIn("old-tutorial", response.text)
        self.assertEqual(data["options"]["ai_models"], GEMINI_MODEL_OPTIONS)
        self.assertEqual(data["options"]["android_update_allowed_versions"], [1, 2, 3, 4])
        self.assertEqual(data["settings"]["android_update"], {"allowed_versions": 4})
        self.assertNotIn("DO_NOT_READ", response.text)
        self.assertEqual(len(statements), 1, statements)
        self.assertTrue(statements[0][0].lstrip().startswith("select "))
        self.assertNotIn("provider_secret", str(statements))
        self.assertNotIn("help_video", str(statements))
        self.assertEqual(set(statements[0][1][:-2]), set(api._ALL_KEYS))
        self.assertIn("no-store", response.headers["cache-control"])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(BotSetting)), 3)

    async def test_retired_tutorial_cannot_prepare_or_save_even_with_old_verified_proof(self):
        key = "help_video_course_hsk_uz"
        original = "https://example.invalid/retained-tutorial"
        change = {"kind": "help_video", "key": "course_hsk", "lang": "uz",
                  "value": "https://example.invalid/new-tutorial"}
        async with self.sessions() as db:
            db.add(BotSetting(key=key, value=original))
            await db.commit()
            expected_hash = api._revision(await api._rows(db, (key,)), (key,))
        command = {"change": change, "expected_hash": expected_hash}
        proof = await self.proof(SimpleNamespace(operation=lambda: {
            "action": "settings.update", "target": "help-video-course-hsk-uz",
            "payload": command,
        }), signed=True)
        self.assertEqual((await self.post("prepare", {"change": change})).status_code, 400)
        self.assertEqual((await self.post("save", {**command, "step_up_id": proof})).status_code, 400)
        async with self.sessions() as db:
            self.assertEqual((await db.get(BotSetting, key)).value, original)
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "verified")
            self.assertIsNone(await db.scalar(select(AdminPwaCommandAudit)))

    async def test_each_typed_kind_updates_only_its_setting_with_private_hash_audit(self):
        changes = [
            ({"kind": "payment_details", "bank": "dc_city", "value": " PRIVATE city bank\nAccount 123 "}, PAYMENT_DETAILS_KEY, "PRIVATE city bank\nAccount 123"),
            ({"kind": "payment_details", "bank": "alif", "value": "PRIVATE alif bank"}, PAYMENT_DETAILS_ALIF_KEY, "PRIVATE alif bank"),
            ({"kind": "ai_model", "model": GEMINI_MODEL_OPTIONS[1]}, ACTIVE_GEMINI_MODEL_KEY, GEMINI_MODEL_OPTIONS[1]),
            ({"kind": "help_contact", "value": " @private_support "}, ADMIN_CONTACT_KEY, "@private_support"),
            ({"kind": "android_update", "allowed_versions": 2}, ANDROID_UPDATE_ALLOWED_VERSIONS_KEY, "2"),
        ]
        async with self.sessions() as db:
            before_payments = await db.scalar(select(func.count()).select_from(Payment))
            learner = await db.get(User, 1)
            before_access = (learner.status, learner.payment_status, learner.start_date, learner.end_date)
        for index, (change, key, expected) in enumerate(changes):
            command = await self.prepare(change)
            step_id = await self.proof(command, signed=index == 0)
            result = await self.execute(command, step_id)
            self.assertEqual(result["setting"]["kind"], change["kind"])
            self.assertEqual(len(result["revision_hash"]), 64)
            async with self.sessions() as db:
                self.assertEqual((await db.get(BotSetting, key)).value, expected)
                self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "consumed")
                audit = await db.get(AdminPwaCommandAudit, result["command_id"])
                self.assertEqual(audit.payload_hash, operation_digest(**command.operation()))
                self.assertEqual(audit.action, "settings.update")
                self.assertIsNone(audit.target_user_id)
                self.assertEqual(set(json.loads(audit.result_json)), {"kind", "previous_hash", "result_hash"})
                self.assertNotIn("PRIVATE", audit.result_json)
                self.assertNotIn("private_support", audit.result_json)
            with self.assertRaises(api.CommandError):
                await self.execute(command, step_id)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Payment)), before_payments)
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseTrackState)), 0)
            learner = await db.get(User, 1)
            self.assertEqual((learner.status, learner.payment_status, learner.start_date, learner.end_date), before_access)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), len(changes))


    async def test_android_update_setting_rejects_outside_four_choices(self):
        for wrong in (0, 5, -2, 1.2, '2', None, True):
            with self.subTest(wrong=wrong):
                with self.assertRaises(ValidationError):
                    api.PrepareSettings.model_validate({
                        "change": {"kind": "android_update", "allowed_versions": wrong}
                    })

    async def test_value_or_kind_target_tampering_does_not_consume_proof(self):
        command = await self.prepare({"kind": "payment_details", "bank": "dc_city", "value": "PRIVATE original"})
        step_id = await self.proof(command)
        for altered in ({"kind": "payment_details", "bank": "dc_city", "value": "PRIVATE tampered"},
                        {"kind": "payment_details", "bank": "alif", "value": "PRIVATE original"},
                        {"kind": "help_contact", "value": "@support_qa"}):
            changed = api.SettingsCommand(change=altered, expected_hash=command.expected_hash)
            with self.assertRaises(api.CommandError) as denied:
                await self.execute(changed, step_id)
            self.assertEqual(denied.exception.status, 403)
        async with self.sessions() as db:
            self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "verified")
            self.assertEqual(await db.scalar(select(func.count()).select_from(BotSetting)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit)), 0)

    async def test_same_display_value_with_changed_raw_timestamp_fails_cas(self):
        async with self.sessions() as db:
            db.add(BotSetting(key=ADMIN_CONTACT_KEY, value="@support_qa"))
            await db.commit()
        command = await self.prepare({"kind": "help_contact", "value": "@other_support"})
        step_id = await self.proof(command)
        async with self.sessions() as db:
            row = await db.get(BotSetting, ADMIN_CONTACT_KEY)
            row.updated_at = datetime.now(timezone.utc)+timedelta(seconds=1)
            await db.commit()
        with self.assertRaises(api.CommandError) as stale:
            await self.execute(command, step_id)
        self.assertEqual(stale.exception.status, 409)
        async with self.sessions() as db:
            self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "verified")
            self.assertEqual((await db.get(BotSetting, ADMIN_CONTACT_KEY)).value, "@support_qa")

    async def test_absent_to_empty_stored_state_is_not_hidden_by_display_default(self):
        command = await self.prepare({"kind": "help_contact", "value": "@support_qa"})
        step_id = await self.proof(command)
        async with self.sessions() as db:
            db.add(BotSetting(key=ADMIN_CONTACT_KEY, value=""))
            await db.commit()
        with self.assertRaises(api.CommandError) as stale:
            await self.execute(command, step_id)
        self.assertEqual(stale.exception.status, 409)

    async def test_flag_and_expired_proof_are_rechecked_after_setting_lock(self):
        command = await self.prepare({"kind": "help_contact", "value": "@support_qa"})
        step_id = await self.proof(command)
        original_lock = BotSettingRepository.lock_key
        async def disable_after_lock(repo, key):
            await original_lock(repo, key)
            self.settings.ADMIN_PWA_ENABLED = False
        try:
            with patch.object(BotSettingRepository, "lock_key", disable_after_lock):
                with self.assertRaises(api.CommandError) as denied:
                    await self.execute(command, step_id)
            self.assertEqual(denied.exception.status, 403)
        finally:
            self.settings.ADMIN_PWA_ENABLED = True
        future = datetime.now(timezone.utc)+timedelta(minutes=2)
        class AfterWaitDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return future.astimezone(tz) if tz else future.replace(tzinfo=None)
        with patch.object(api, "datetime", AfterWaitDateTime):
            with self.assertRaises(api.CommandError) as expired:
                await self.execute(command, step_id)
        self.assertEqual(expired.exception.status, 403)
        async with self.sessions() as db:
            self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "verified")
            self.assertIsNone(await db.get(BotSetting, ADMIN_CONTACT_KEY))

    async def test_ai_cache_changes_only_after_successful_commit(self):
        command = await self.prepare({"kind": "ai_model", "model": GEMINI_MODEL_OPTIONS[1]})
        step_id = await self.proof(command)
        async with self.sessions() as db:
            def committed(model):
                self.assertFalse(db.in_transaction())
                self.assertEqual(model, GEMINI_MODEL_OPTIONS[1])
            with patch.object(api, "set_active_gemini_model_cache", side_effect=committed) as cache:
                await api.execute_settings(db, session_cookie=fixtures.COOKIE,
                    request=api.ExecuteSettings(**command.model_dump(), step_up_id=step_id), settings_obj=self.settings)
                cache.assert_called_once()
        command = await self.prepare({"kind": "ai_model", "model": GEMINI_MODEL_OPTIONS[0]})
        step_id = await self.proof(command)
        async with self.sessions() as db:
            row = await db.get(BotSetting, ACTIVE_GEMINI_MODEL_KEY)
            row.updated_at = datetime.now(timezone.utc)+timedelta(seconds=1)
            await db.commit()
        with patch.object(api, "set_active_gemini_model_cache") as cache:
            with self.assertRaises(api.CommandError):
                await self.execute(command, step_id)
            cache.assert_not_called()

    async def test_routes_reject_wrong_auth_origin_flags_body_and_oversize_proof_before_passkey(self):
        for cookie, origin, expected in ((None,"https://hskai.app",401),
                ("X"*64,"https://hskai.app",401),(fixtures.COOKIE,"https://evil.invalid",403)):
            self.assertEqual((await self.post("read", {}, cookie=cookie, origin=origin)).status_code, expected)
        for body in ({"key":"provider_secret"}, {"kind":"hsk30"}, []):
            self.assertEqual((await self.post("read", body)).status_code, 400)
        self.assertEqual((await self.post("read", "{bad json", raw=True)).status_code, 400)
        self.assertEqual((await self.post("read", " "*(16*1024+1), raw=True)).status_code, 400)
        self.assertEqual((await self.post("prepare", {"change": {"kind":"payment_details",
            "bank":"dc_city", "value":"漢"*1500}})).status_code, 400)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(AdminPwaStepUp)), 0)
            (await db.get(User, 101)).status = "blocked"
            await db.commit()
        self.assertEqual((await self.post("read", {})).status_code, 401)
        self.settings.ADMIN_PWA_ENABLED = False
        self.assertEqual((await self.post("read", {})).status_code, 404)

    def test_strict_kinds_and_value_bounds_preserve_fixed_setting_ownership(self):
        bad = [
            {"kind":"hsk30","enabled":True}, {"kind":"provider_secret","value":"secret"},
            {"kind":"payment_details","bank":"visa","value":"a"},
            {"kind":"payment_details","bank":"alif","value":" "},
            {"kind":"payment_details","bank":"alif","value":123},
            {"kind":"payment_details","bank":"alif","value":"x"*1501},
            {"kind":"ai_model","model":"unreviewed-provider-model"},
            {"kind":"help_contact","value":"javascript:alert(1)"},
            {"kind":"help_contact","value":"https://example.invalid/\nsecret"},
            {"kind":"help_video","key":"course_hsk","lang":"uz","value":"https://example.invalid/retired"},
            {"kind":"help_contact","value":"@support_qa","key":"api_secret"},
        ]
        for change in bad:
            with self.assertRaises(ValidationError, msg=str(change)):
                api.PrepareSettings.model_validate({"change": change})
