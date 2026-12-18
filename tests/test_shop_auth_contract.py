import hashlib
import json
import os
from pathlib import Path
import unittest
from app.services.shop_auth_contract import evaluate_shared_auth, CONTRACT_VERSION, FIXTURE_VERSION

FIXTURE = Path(__file__).parent / "fixtures/shop_auth/fixtures.v1.json"
DATA = json.loads(FIXTURE.read_text())


class ContractParityTests(unittest.TestCase):
    def test_versions_and_every_shared_scenario(self):
        self.assertEqual(DATA["contractVersion"],CONTRACT_VERSION)
        self.assertEqual(DATA["fixtureSetVersion"],FIXTURE_VERSION)
        for case in DATA["cases"]:
            with self.subTest(case=case["id"]):
                self.assertEqual(evaluate_shared_auth(DATA["issuerConfig"],case["assertion"],case["context"]),case["expected"])

    def test_cross_repo_fixture_exact_bytes(self):
        root = Path(os.environ.get("SHOP_AUTH_CONTRACT_ROOT", str(Path.cwd().parent / "HSK AI SHOP")))
        canonical = root / "shared/src/auth/fixtures.v1.json"
        if not canonical.exists():
            self.skipTest("Set SHOP_AUTH_CONTRACT_ROOT for paired-repository verification")
        self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).digest(),hashlib.sha256(canonical.read_bytes()).digest())
