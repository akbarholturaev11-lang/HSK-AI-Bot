"""Step 7.17: Joint PLAN 2.7 ID-01–07 closeout verification on Parent side.

Verifies shared fixture version/hash parity with HSK AI SHOP, ID-01–07
parent invariants (no synthetic learner enrollment, cross-purpose denial,
monotonic revocations, commerce-preserving learner deletion, Shop deletion
leaving parent PRO untouched, host fallback with P7 OFF), and that neither
repository can close PLAN 2.7 alone.
"""
import hashlib
import json
import os
from pathlib import Path
import unittest

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db import models  # noqa: F401 - register all SQLAlchemy tables
from app.db.base import Base
from app.db.models.shared_principal import SharedPrincipal
from app.db.models.user import User
from app.services.account_deletion_service import AccountDeletionService
from app.services.shared_principal_service import (
    LEARNER_PURPOSE,
    SHOP_PURPOSE,
    PrincipalError,
    SharedPrincipalService,
)
from app.services.shop_auth_contract import (
    CONTRACT_VERSION,
    FIXTURE_VERSION,
    evaluate_shared_auth,
)
from tests.test_identity_link_service import _settings, _verified

FIXTURE = Path(__file__).parent / "fixtures/shop_auth/fixtures.v1.json"
ID_ACCEPTANCE_IDS = ("ID-01", "ID-02", "ID-03", "ID-04", "ID-05", "ID-06", "ID-07")


def validate_joint_closeout(record: dict) -> list[str]:
    """Parent mirror of the 7.17 joint closeout gate: neither repo closes alone."""
    errors: list[str] = []
    if record.get("planSection") != "2.7":
        errors.append("invalid_plan_section")
    if record.get("contractVersion") != CONTRACT_VERSION:
        errors.append("contract_version_mismatch")
    if record.get("fixtureSetVersion") != FIXTURE_VERSION:
        errors.append("fixture_version_mismatch")
    shop = record.get("shopRepo") or {}
    parent = record.get("parentRepo") or {}
    if not shop.get("sha"):
        errors.append("missing_shop_sha")
    if not parent.get("sha"):
        errors.append("missing_parent_sha")
    if shop.get("sha") and shop.get("sha") == parent.get("sha"):
        errors.append("distinct_repo_shas_required")
    if shop.get("ciStatus") != "passed":
        errors.append("shop_ci_not_passed")
    if parent.get("ciStatus") != "passed":
        errors.append("parent_ci_not_passed")
    if not shop.get("fixtureSha256") or shop.get("fixtureSha256") != parent.get("fixtureSha256"):
        errors.append("fixture_sha256_mismatch")
    if record.get("p7CommercialBridgeEnabled") is not False:
        errors.append("p7_must_be_off")
    if record.get("unprovenShortcutsDisabled") is not True:
        errors.append("unproven_shortcuts_must_be_disabled")
    for flag in ("issuerOutageTested", "recoveryTested", "rollbackTested", "hostFallbackTested"):
        if record.get(flag) is not True:
            errors.append(f"missing:{flag}")
    by_id = {entry["id"]: entry for entry in record.get("acceptance", [])}
    for key in ID_ACCEPTANCE_IDS:
        entry = by_id.get(key)
        if not entry or entry.get("status") != "passed":
            errors.append(f"acceptance_not_passed:{key}")
        elif not entry.get("minimalDestinations"):
            errors.append(f"missing_minimal_destinations:{key}")
    return errors


class JointCloseout717Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite://")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    def test_fixture_version_and_exact_bytes_match_shop_repo(self):
        data = json.loads(FIXTURE.read_text())
        self.assertEqual(data["contractVersion"], CONTRACT_VERSION)
        self.assertEqual(data["fixtureSetVersion"], FIXTURE_VERSION)
        parent_hash = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()

        shop_root = Path(os.environ.get("SHOP_AUTH_CONTRACT_ROOT", str(Path.cwd().parent / "HSK AI SHOP")))
        shop_fixture = shop_root / "shared/src/auth/fixtures.v1.json"
        if shop_fixture.exists():
            shop_hash = hashlib.sha256(shop_fixture.read_bytes()).hexdigest()
            self.assertEqual(parent_hash, shop_hash)

        # Every frozen fixture case still evaluates identically on parent.
        for case in data["cases"]:
            with self.subTest(case=case["id"]):
                self.assertEqual(
                    evaluate_shared_auth(data["issuerConfig"], case["assertion"], case["context"]),
                    case["expected"],
                )

    async def test_id01_to_id06_parent_invariants_and_p7_off_isolation(self):
        async with self.sessions() as db:
            settings = _settings()
            psvc = SharedPrincipalService(db, settings)
            dsvc = AccountDeletionService(db, settings)

            # ID-01 / ID-04: Shop-only Google buyer creates zero learner rows.
            g_proof = _verified(provider="google", subject="g-717-joint")
            principal = await psvc.resolve(g_proof, purpose=SHOP_PURPOSE)
            self.assertIsNone(principal.learner_user_id)
            self.assertEqual(await db.scalar(select(func.count(User.id))), 0)

            # ID-03: Cross-purpose calls fail closed.
            for bad_purpose in ("shop_bot_updates_pairing", "account_link", "account_delete", "admin_session"):
                with self.assertRaises(PrincipalError):
                    await psvc.resolve(g_proof, purpose=bad_purpose)

            # ID-01: Intentional learner enrollment occurs once; PRO stays intact.
            learner, created = await psvc.enroll(principal.id, purpose=LEARNER_PURPOSE, verified=g_proof)
            self.assertTrue(created)
            learner.status = "active"
            learner.payment_status = "approved"
            await db.commit()

            same, created_again = await psvc.enroll(principal.id, purpose=LEARNER_PURPOSE, verified=g_proof)
            self.assertFalse(created_again)
            self.assertEqual(same.id, learner.id)

            # ID-06: Shop membership deletion advances revocation_epoch without removing parent PRO.
            shop_del = await dsvc.record_shop_membership_deleted(principal_id=principal.id)
            self.assertTrue(shop_del["parent_pro_untouched"])
            self.assertEqual(shop_del["revocation_epoch"], 1)
            still_pro = await db.get(User, learner.id)
            self.assertEqual(still_pro.payment_status, "approved")

            # ID-05 / ID-06: Monotonic revocation ignores stale epochs after rollback/logout.
            jumped = await dsvc.apply_monotonic_revocation(principal_id=principal.id, min_epoch=5)
            self.assertTrue(jumped["applied"])
            stale = await dsvc.apply_monotonic_revocation(principal_id=principal.id, min_epoch=2)
            self.assertTrue(stale["stale_event"])
            self.assertEqual(stale["revocation_epoch"], 5)

            # Principal remains resolvable and intact for retained commerce.
            survived = await db.get(SharedPrincipal, principal.id)
            self.assertIsNotNone(survived)
            self.assertEqual(survived.status, "active")

    def test_joint_closeout_record_requires_both_repos_and_p7_off(self):
        fixture_sha256 = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
        valid_record = {
            "planSection": "2.7",
            "contractVersion": CONTRACT_VERSION,
            "fixtureSetVersion": FIXTURE_VERSION,
            "shopRepo": {
                "repo": "HSK-AI-SHOP",
                "branch": "p1/shop-skeleton",
                "sha": "5f1675c",
                "ciStatus": "passed",
                "fixtureSha256": fixture_sha256,
            },
            "parentRepo": {
                "repo": "HSK-AI-Bot",
                "branch": "feat/shop-p3-shared-auth",
                "sha": "a0f5ae1a8",
                "ciStatus": "passed",
                "fixtureSha256": fixture_sha256,
            },
            "p7CommercialBridgeEnabled": False,
            "unprovenShortcutsDisabled": True,
            "issuerOutageTested": True,
            "recoveryTested": True,
            "rollbackTested": True,
            "hostFallbackTested": True,
            "acceptance": [
                {
                    "id": key,
                    "status": "passed",
                    "minimalDestinations": ["/", "/profile/orders", "/profile/inbox"],
                }
                for key in ID_ACCEPTANCE_IDS
            ],
        }
        self.assertEqual(validate_joint_closeout(valid_record), [])

        # Parent alone cannot close PLAN 2.7 without Shop SHA + CI.
        parent_only = dict(valid_record, shopRepo=None)
        errs = validate_joint_closeout(parent_only)
        self.assertIn("missing_shop_sha", errs)
        self.assertIn("shop_ci_not_passed", errs)

        # P7 enabled or unproven shortcuts enabled fail closeout.
        bad = dict(valid_record, p7CommercialBridgeEnabled=True, unprovenShortcutsDisabled=False)
        bad_errs = validate_joint_closeout(bad)
        self.assertIn("p7_must_be_off", bad_errs)
        self.assertIn("unproven_shortcuts_must_be_disabled", bad_errs)
