"""Real PostgreSQL membership races; never use a production database."""
import asyncio
import os
import unittest
from uuid import uuid4

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.db.base import Base
from app.db import models
from app.db.models.user import User
from app.db.models.shared_principal import PrincipalProvider, SharedPrincipal
from app.services.identity_link_service import IdentityLinkError, IdentityLinkService
from app.services.shared_principal_service import SharedPrincipalService, SHOP_PURPOSE, LEARNER_PURPOSE
from tests.test_identity_link_service import _settings, _user, _verified


@unittest.skipUnless((os.environ.get("SHOP_AUTH_TEST_DATABASE_URL") or os.environ.get("NATIVE_ACCOUNT_TEST_DATABASE_URL")), "requires disposable local PostgreSQL")
class PrincipalConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.schema = "shop_auth_test_" + uuid4().hex
        url = os.environ.get("SHOP_AUTH_TEST_DATABASE_URL") or os.environ["NATIVE_ACCOUNT_TEST_DATABASE_URL"]
        self.admin = create_async_engine(url)
        self.addAsyncCleanup(self.admin.dispose)
        async with self.admin.begin() as db:
            await db.execute(text(f"CREATE SCHEMA {self.schema}"))
        self.addAsyncCleanup(self._drop_schema)
        self.engine = create_async_engine(url, connect_args={"server_settings": {
            # Do not let SQLAlchemy checkfirst discover tables owned by a
            # preceding test in public. The whole fixture is self-contained.
            "search_path": self.schema, "lock_timeout": "5s", "statement_timeout": "15s"}})
        self.addAsyncCleanup(self.engine.dispose)
        async with self.engine.begin() as db:
            await db.run_sync(Base.metadata.create_all)
            self.assertEqual(await db.scalar(text("SELECT current_schema()")), self.schema)
            for table in ("users", "shared_principals", "principal_providers",
                          "customer_account_sessions", "customer_authorization_codes"):
                schema = await db.scalar(text(
                    "SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE c.oid = to_regclass(:table)"
                ), {"table": table})
                self.assertEqual(schema, self.schema)
            sequence = await db.scalar(text("SELECT pg_get_serial_sequence('users', 'id')"))
            self.assertTrue(sequence and sequence.startswith(self.schema + "."))
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def _drop_schema(self):
        async with self.admin.begin() as db:
            await db.execute(text(f"DROP SCHEMA {self.schema} CASCADE"))

    async def test_two_intentional_enrollments_one_learner(self):
        proof = _verified(subject="concurrent-buyer")
        async with self.sessions() as db:
            principal = await SharedPrincipalService(db, _settings()).resolve(proof, purpose=SHOP_PURPOSE)
            pid = principal.id
            await db.commit()
        barrier = asyncio.Barrier(2)
        async def enroll():
            async with self.sessions() as db:
                await barrier.wait()
                user, created = await SharedPrincipalService(db, _settings()).enroll(
                    pid, purpose=LEARNER_PURPOSE, verified=proof)
                await db.commit()
                return user.id, created
        results = await asyncio.wait_for(asyncio.gather(enroll(),enroll()), timeout=20)
        self.assertEqual(len({uid for uid,_ in results}),1)
        self.assertEqual(sum(created for _,created in results),1)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(User.id))),1)

    async def test_shop_and_learning_signup_share_one_principal(self):
        proof = _verified(subject="parallel-provider")
        barrier = asyncio.Barrier(2)
        async def signup(purpose):
            async with self.sessions() as db:
                await barrier.wait()
                svc = SharedPrincipalService(db, _settings())
                principal = await svc.resolve(proof, purpose=purpose)
                if purpose == LEARNER_PURPOSE:
                    await svc.enroll(principal.id, purpose=purpose, verified=proof)
                await db.commit()
                return principal.id
        result = await asyncio.wait_for(asyncio.gather(signup(SHOP_PURPOSE),signup(LEARNER_PURPOSE)), timeout=20)
        self.assertEqual(result[0],result[1])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(User.id))),1)
            self.assertEqual(await db.scalar(select(func.count(SharedPrincipal.id))),1)

    async def test_concurrent_unlink_preserves_one_signin_method_and_revokes_once(self):
        settings = _settings()
        async with self.sessions() as db:
            db.add(_user(1, None, "Two sign-in methods"))
            await db.flush()
            svc = IdentityLinkService(db, settings)
            methods = [
                await svc.link_to_user(_verified(provider=provider), user_id=1)
                for provider in ("google", "apple")
            ]
            for provider in ("google", "apple"):
                await SharedPrincipalService(db, settings).resolve(
                    _verified(provider=provider), purpose=LEARNER_PURPOSE
                )
            ids = [item.id for item in methods]
            await db.commit()

        barrier = asyncio.Barrier(2)

        async def unlink(identity_id):
            async with self.sessions() as db:
                await barrier.wait()
                try:
                    await IdentityLinkService(db, settings).unlink(identity_id, user_id=1)
                except IdentityLinkError as exc:
                    return exc.code
                await db.commit()
                return "removed"

        results = await asyncio.wait_for(asyncio.gather(*(unlink(value) for value in ids)), 20)
        self.assertCountEqual(results, ["removed", "oauth_last_identity"])
        async with self.sessions() as db:
            methods = await IdentityLinkService(db, settings).list_identities(1)
            self.assertEqual(len(methods), 1)
            bindings = (await db.scalars(select(PrincipalProvider))).all()
            self.assertEqual({binding.status for binding in bindings}, {"active", "revoked"})
            self.assertEqual(
                next(binding.provider for binding in bindings if binding.status == "active"),
                methods[0]["provider"],
            )
            principal = (await db.scalars(select(SharedPrincipal))).one()
            self.assertEqual(principal.learner_user_id, 1)
            self.assertEqual(principal.revocation_epoch, 1)

    async def test_two_concurrent_customer_code_exchanges_only_one_succeeds(self):
        from urllib.parse import parse_qs,urlsplit
        from app.services.pwa_auth_service import PwaAuthError
        from app.services.shop_customer_auth_service import ShopCustomerIssuer
        from tests.test_shop_customer_issuer import issuer_settings,authorization
        settings = issuer_settings()
        values = authorization(settings)
        async with self.sessions() as db:
            svc = ShopCustomerIssuer(db,settings)
            principal = await svc.principals.resolve(_verified(),purpose=SHOP_PURPOSE)
            account = await svc.mint_account_session(principal.id,method="google")
            location = await svc.authorize(values,account)
            code = parse_qs(urlsplit(location).query)["code"][0]
            await db.commit()
        body = dict(grant_type="authorization_code",client_id=settings.SHOP_CUSTOMER_CLIENT_ID,
            redirect_uri=values["redirect_uri"],code=code,code_verifier="v"*43,state=values["state"])
        barrier = asyncio.Barrier(2)
        async def exchange():
            async with self.sessions() as db:
                await barrier.wait()
                try:
                    await ShopCustomerIssuer(db,settings).exchange(body,settings.SHOP_CUSTOMER_CLIENT_CREDENTIAL)
                    await db.commit()
                    return True
                except PwaAuthError:
                    return False
        result = await asyncio.wait_for(asyncio.gather(exchange(),exchange()),timeout=20)
        self.assertEqual(sum(result),1)
