"""PWA limits: numeric windows, exact passkey proof, CAS and trial integrity."""
import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import select

from app.admin_api.pwa_limits import (
    CommandError, LimitsUpdateInput, LimitsCommand, ExecuteLimits,
    create_admin_pwa_limits_router, read_limits, prepare_limits, save_limits,
)
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
from app.admin_api.pwa_step_up import begin_step_up, operation_digest, verify_step_up
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.bot_setting import BotSetting
from app.db.models.trial_risk_event import TrialRiskEvent
from app.db.models.user import User
from app.services.entitlements.limits_config import ENTITLEMENT_LIMITS_KEY, LimitConfigService
from app.services.entitlements.state import has_active_pro_trial
from app.services.pro_trial_service import ProTrialService
from app.services.trial_risk_service import TrialRiskService
from tests import test_admin_pwa_payment_review as fixtures
from tests.test_admin_pwa_webauthn_crypto_vectors import CRED_ID, make_assertion


class PwaLimitsTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = fixtures.AdminPwaPaymentReviewTests.asyncTearDown

    async def prepare(self, **changes):
        async with self.sessions() as db:
            result = await prepare_limits(db, session_cookie=fixtures.COOKIE,
                request=LimitsUpdateInput(**changes), settings_obj=self.settings)
        return LimitsCommand.model_validate(result["operation"]["payload"])

    async def proof(self, command, *, signed=False):
        operation = command.operation()
        if signed:
            async with self.sessions() as db:
                step = await begin_step_up(db, session_cookie=fixtures.COOKIE, settings_obj=self.settings,
                                           **operation)
            self.assertIsNotNone(step)
            async with self.sessions() as db:
                challenge = bytes((await db.get(AdminPwaStepUp, step.step_up_id)).challenge)
            async with self.sessions() as db:
                self.assertTrue(await verify_step_up(db, session_cookie=fixtures.COOKIE,
                    step_up_id=step.step_up_id, settings_obj=self.settings,
                    credential=make_assertion(self.key, challenge=challenge)))
            return step.step_up_id
        stamp = datetime.now(timezone.utc)
        step_id = str(uuid4())
        async with self.sessions() as db:
            db.add(AdminPwaStepUp(id=step_id, session_id=self.session_id, user_id=101,
                action=operation["action"], target=operation["target"],
                payload_hash=operation_digest(**command.operation()),
                challenge=b"L"*32, status="verified", credential_id=CRED_ID,
                verified_at=stamp, created_at=stamp,
                expires_at=stamp+timedelta(seconds=40)))
            await db.commit()
        return step_id

    async def execute(self, command, step_id):
        async with self.sessions() as db:
            return await save_limits(db, session_cookie=fixtures.COOKIE,
                request=ExecuteLimits(**command.model_dump(), step_up_id=step_id),
                settings_obj=self.settings)

    async def defaults(self):
        async with self.sessions() as db:
            return await read_limits(db, session_cookie=fixtures.COOKIE,
                settings_obj=self.settings)

    async def post(self, path, data, *, cookie=fixtures.COOKIE):
        app = FastAPI()
        app.include_router(create_admin_pwa_limits_router(settings_obj=self.settings, session_factory=self.sessions))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://hskai.app",
                headers={"origin": "https://hskai.app"},
                cookies={ADMIN_PWA_COOKIE_NAME: cookie} if cookie else {}) as client:
            return await client.post("/api/admin/v1/limits/" + path, json=data)

    async def seed_trial(self, user_id, *, expired=False, paid=False):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add(User(id=user_id, telegram_id=None, language="uz", trial_used=True,
                        pro_trial_started_at=now-timedelta(days=2),
                        pro_trial_ends_at=now+timedelta(days=-1 if expired else 5),
                        status="active" if paid else "free",
                        payment_status="approved" if paid else None,
                        start_date=now-timedelta(days=2) if paid else None,
                        end_date=now+timedelta(days=20) if paid else None))
            await db.commit()

    async def test_trial_risk_read_uses_canonical_targets_and_hides_signal_hashes(self):
        await self.seed_trial(180)
        await self.seed_trial(181, expired=True)
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add_all(TrialRiskEvent(
                user_id=user_id, telegram_id=9000001 + user_id, client="pwa", source="qa",
                account_age_minutes=9, prior_device_trial_users=1, ip_hash="b"*64,
                installation_key_hash="a"*64, created_at=now-age,
            ) for user_id, age in ((180, timedelta(hours=1)), (181, timedelta(days=2)),
                                  (180, timedelta(days=8))))
            await db.commit()
        data = {"kind": "trial_risk", "days": 7, "limit": 2}
        self.assertEqual((await self.post("read", data, cookie=None)).status_code, 401)
        for body in ({"days": 7}, {**data, "days": 31}, {**data, "limit": 51}, {**data, "days": "7"}):
            self.assertEqual((await self.post("read", body)).status_code, 400)
        self.assertNotIn("risk", (await self.post("read", {})).json())
        response = await self.post("read", data)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("no-store", response.headers["cache-control"])
        risk = response.json()["risk"]
        self.assertEqual(risk["summary"]["trial_starts"], 2)
        self.assertEqual(risk["clients"], {"pwa": 2})
        self.assertEqual([(item["user_id"], item["trial_active"]) for item in risk["examples"]],
                         [(180, True), (181, False)])
        self.assertEqual(risk["examples"][0]["reasons"], ["device_reuse", "account_under_1h"])
        self.assertTrue(risk["examples"][0]["device_identifier_present"])
        self.assertEqual(risk["examples"][0]["prior_ip_trial_users_7d"], 0)
        self.assertNotIn("telegram_id", response.text)
        for forbidden in ("installation_key_hash", '"ip_hash"', "a"*64, "b"*64, "9000181"):
            self.assertNotIn(forbidden, response.text)
        async with self.sessions() as db:
            old_report = await TrialRiskService(db).report(days=7, limit=1)
        self.assertEqual(old_report["examples"][0]["telegram_id"], 9000181)
        self.assertNotIn("user_id", old_report["examples"][0])
        self.assertNotIn("reasons", old_report["examples"][0])
        self.assertNotIn("device_identifier_present", old_report["examples"][0])

    async def test_revoke_requires_exact_signed_canonical_target_and_preserves_paid_access(self):
        await self.seed_trial(182, paid=True)
        await self.seed_trial(183)
        reason = "Owner reviewed a repeated trial-use signal."
        response = await self.post("prepare", {"kind": "trial_revoke", "user_id": 182, "reason": reason})
        self.assertEqual(response.status_code, 200, response.text)
        prepared = response.json()
        self.assertEqual(prepared["operation"]["target"], "trial-user-182")
        self.assertEqual(prepared["current"]["user_id"], 182)
        self.assertTrue(prepared["current"]["trial_active"])
        command = LimitsCommand.model_validate(prepared["operation"]["payload"])
        step_id = await self.proof(command, signed=True)
        payload = {**command.model_dump(exclude_none=True), "step_up_id": step_id}
        for substituted in ({"user_id": 183}, {"reason": "Different reason"}):
            reply = await self.post("save", {**payload, **substituted})
            self.assertEqual(reply.status_code, 403)
        async with self.sessions() as db:
            before_paid = (await db.get(User, 182)).end_date
        saved = await self.post("save", payload)
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()["trial"], {"user_id": 182, "trial_active": False})
        self.assertEqual((await self.post("save", payload)).status_code, 403)
        async with self.sessions() as db:
            account = await db.get(User, 182)
            self.assertTrue(account.trial_used)
            self.assertFalse(has_active_pro_trial(account))
            self.assertEqual(account.end_date, before_paid)
            self.assertEqual((account.status, account.payment_status), ("active", "approved"))
            self.assertTrue(has_active_pro_trial(await db.get(User, 183)))
            audit = (await db.scalars(select(AdminPwaCommandAudit))).one()
            self.assertEqual((audit.actor_user_id, audit.target_user_id, audit.target),
                             (101, 182, "trial-user-182"))
            self.assertNotIn(reason, audit.result_json)
            self.assertEqual(audit.payload_hash, operation_digest(**command.operation()))
            self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "consumed")

    async def test_trial_revoke_refuses_expired_and_rejects_a_changed_trial_window(self):
        await self.seed_trial(184)
        await self.seed_trial(185, expired=True)
        base = {"kind": "trial_revoke", "reason": "Known signal"}
        bad = await self.post("prepare", {**base, "user_id": 185})
        self.assertEqual(bad.status_code, 409)
        self.assertEqual(bad.json()["error"], "no_active_trial")
        command = await self.prepare(**base, user_id=184)
        step_id = await self.proof(command, signed=True)
        async with self.sessions() as db:
            user = await db.get(User, 184)
            user.pro_trial_ends_at = user.pro_trial_ends_at + timedelta(days=1)
            await db.commit()
        with self.assertRaises(CommandError) as stale:
            await self.execute(command, step_id)
        self.assertEqual((stale.exception.status, str(stale.exception)), (409, "confirmation_changed"))
        async with self.sessions() as db:
            user = await db.get(User, 184)
            self.assertTrue(has_active_pro_trial(user))
            await ProTrialService(db).revoke(user, admin_telegram_id=1001, reason="Existing admin path")
            await db.commit()
        with self.assertRaises(CommandError) as inactive:
            await self.execute(command, step_id)
        self.assertEqual((inactive.exception.status, str(inactive.exception)), (409, "no_active_trial"))
        async with self.sessions() as db:
            self.assertIsNone((await db.get(User, 185)).pro_trial_revoked_at)
            self.assertEqual((await db.get(AdminPwaStepUp, step_id)).status, "verified")
            self.assertEqual((await db.scalars(select(AdminPwaCommandAudit))).all(), [])

    def test_trial_revoke_payload_rejects_aliases_mixed_editors_and_missing_reason(self):
        good = {"kind": "trial_revoke", "user_id": 182, "reason": "Reviewed"}
        for changes in ({"user_id": True}, {"user_id": "182"}, {"user_id": 0},
                        {"reason": "  "}, {"reason": "x"*201}, {"reason": "One\nTwo"},
                        {"telegram_id": 123}, {"trial": {"enabled": True, "days": 7}}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                LimitsUpdateInput.model_validate({**good, **changes})
        self.assertEqual(LimitsUpdateInput.model_validate(good).model_dump(exclude_none=True), good)

    async def test_update_only_one_plan_and_preserve_trial_and_other_plans(self):
        before = (await self.defaults())["limits"]
        rules = dict(before["plans"]["FREE"])
        rules["ai.text"] = {"limit": 6, "window": "lifetime"}
        command = await self.prepare(plan="FREE", rules=rules)
        step_id = await self.proof(command)
        result = await self.execute(command, step_id)
        self.assertEqual(result["limits"]["plans"]["FREE"]["ai.text"],
                         {"limit": 6, "window": "lifetime"})
        self.assertEqual(result["limits"]["plans"]["TRIAL_ACTIVE"],
                         before["plans"]["TRIAL_ACTIVE"])
        self.assertEqual(result["limits"]["trial"]["ai_budget_usd"],
                         before["trial"]["ai_budget_usd"])
        async with self.sessions() as db:
            saved = await LimitConfigService(db).get_payload()
            self.assertEqual(saved["plans"]["FREE"]["ai.text"]["window"], "lifetime")
            self.assertEqual((await db.get(AdminPwaCommandAudit, result["command_id"])).action,
                             "limits.update")
            self.assertEqual((await db.get(AdminPwaStepUp,step_id)).status,"consumed")
        with self.assertRaises(CommandError):
            await self.execute(command,step_id)

    async def test_reject_changed_payload_and_stale_revision(self):
        before = (await self.defaults())["limits"]
        command = await self.prepare(plan="FREE",rules=before["plans"]["FREE"])
        proof = await self.proof(command)
        tampered = LimitsCommand(**{**command.model_dump(),
            "rules":{**command.rules, "ai.text":{"limit":99,"window":"daily"}}})
        with self.assertRaises(CommandError) as failure:
            await self.execute(tampered, proof)
        self.assertEqual(failure.exception.status,403)
        async with self.sessions() as db:
            db.add(BotSetting(key=ENTITLEMENT_LIMITS_KEY,value='{"other":"admin update"}'))
            await db.commit()
        with self.assertRaises(CommandError) as changed:
            await self.execute(command,proof)
        self.assertEqual(changed.exception.status,409)

    async def test_trial_settings_reuse_same_protected_path(self):
        previous = (await self.defaults())["limits"]
        command = await self.prepare(trial={"enabled":False,"days":5,"disabled_reason":"Scheduled"})
        result = await self.execute(command, await self.proof(command))
        self.assertFalse(result["limits"]["trial"]["enabled"])
        self.assertEqual(result["limits"]["trial"]["days"],5)
        self.assertEqual(result["limits"]["plans"]["FREE"],previous["plans"]["FREE"])

    async def test_only_daily_or_lifetime_are_accepted(self):
        before = (await self.defaults())["limits"]
        rules = dict(before["plans"]["FREE"])
        for rule in ({"limit":1,"window":"none"},{"limit":-1,"window":"daily"},
                     {"limit":10001,"window":"lifetime"},{"limit":"4","window":"daily"}):
            with self.subTest(rule=rule),self.assertRaises(ValidationError):
                LimitsUpdateInput(plan="FREE",rules={**rules,"ai.text":rule})
        for props in ({"plan":"FREE","rules":{}},{"trial":{"enabled":True,"days":100}},
                      {"plan":"FREE","rules":rules,"trial":{"enabled":True,"days":7}}):
            with self.subTest(props=props),self.assertRaises(ValidationError):
                LimitsUpdateInput(**props)
        with self.assertRaises(CommandError) as missing:
            await self.prepare(plan="FREE", rules={"ai.text":{"limit":5,"window":"daily"}})
        self.assertEqual(missing.exception.status,400)
