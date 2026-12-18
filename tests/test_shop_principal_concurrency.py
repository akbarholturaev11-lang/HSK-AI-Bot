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
from app.db.models.shared_principal import SharedPrincipal
from app.services.shared_principal_service import SharedPrincipalService, SHOP_PURPOSE, LEARNER_PURPOSE
from tests.test_identity_link_service import _settings, _verified


@unittest.skipUnless(os.environ.get("SHOP_AUTH_TEST_DATABASE_URL"), "requires disposable local PostgreSQL")
class PrincipalConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.schema = "shop_auth_test_" + uuid4().hex
        url = os.environ["SHOP_AUTH_TEST_DATABASE_URL"]
        self.admin = create_async_engine(url)
        async with self.admin.begin() as db:
            await db.execute(text(f"CREATE SCHEMA {self.schema}"))
        self.engine = create_async_engine(url, connect_args={"server_settings": {
            "search_path": self.schema + ",public", "lock_timeout": "5s", "statement_timeout": "15s"}})
        async with self.engine.begin() as db:
            await db.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()
        async with self.admin.begin() as db:
            await db.execute(text(f"DROP SCHEMA {self.schema} CASCADE"))
        await self.admin.dispose()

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
