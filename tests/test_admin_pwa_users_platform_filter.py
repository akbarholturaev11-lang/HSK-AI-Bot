"""§7.1 Users platform filter: OR inside, AND with segment/search, one row per account."""
from datetime import datetime, timezone
import unittest
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.admin_api.pwa_read import UsersRequest, users
from app.db.base import Base
from app.db.models.desktop import DesktopDevice
from app.db.models.user import User
from app.db.models.user_client_presence import UserClientPresence

NOW = datetime.now(timezone.utc)


class UsersPlatformFilterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:', poolclass=StaticPool)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        # D22 fixtures: A Telegram only, B PWA only, C Android only (two
        # devices), D Telegram + Android, E no platform evidence, F revoked PWA.
        async with self.sessions() as db:
            db.add_all([User(id=1, telegram_id=1001, status='free', full_name='A'),
                        User(id=2, telegram_id=None, status='free', full_name='B'),
                        User(id=3, telegram_id=None, status='blocked', full_name='C'),
                        User(id=4, telegram_id=1004, status='free', full_name='D'),
                        User(id=5, telegram_id=None, status='free', full_name='E'),
                        User(id=6, telegram_id=None, status='free', full_name='F')])
            await db.flush()
            for user_id, platform, revoked in ((2, 'pwa', None), (3, 'android', None), (3, 'android', None),
                                               (4, 'android', None), (6, 'pwa', NOW), (5, 'macos', None)):
                key = str(uuid4())
                db.add(DesktopDevice(id=key, user_id=user_id, platform=platform, installation_key_hash=key,
                                     app_version='1.0', revoked_at=revoked))
            db.add(UserClientPresence(user_id=4, telegram_id=1004, surface='telegram_miniapp', platform='ios',
                                      first_seen_at=NOW, last_seen_at=NOW))
            await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def ids(self, settings=None, **values):
        async with self.sessions() as db:
            result = await users(db, UsersRequest.model_validate(values), settings)
        return [row['user_id'] for row in result['items']]

    async def test_empty_selection_is_every_account(self):
        self.assertEqual(await self.ids(), [6, 5, 4, 3, 2, 1])

    async def test_each_platform_uses_its_linked_evidence_once_per_account(self):
        self.assertEqual(await self.ids(platforms=['pwa']), [2])
        self.assertEqual(await self.ids(platforms=['android']), [4, 3])
        self.assertEqual(await self.ids(platforms=['telegram']), [4, 1])

    async def test_or_inside_and_with_segment_search_and_page(self):
        self.assertEqual(await self.ids(platforms=['telegram', 'pwa']), [4, 2, 1])
        self.assertEqual(await self.ids(platforms=['android', 'pwa', 'telegram']), [4, 3, 2, 1])
        self.assertEqual(await self.ids(platforms=['android'], segment='blocked'), [3])
        self.assertEqual(await self.ids(platforms=['android'], query='D'), [4])
        self.assertEqual(await self.ids(platforms=['android', 'telegram'], limit=1), [4])
        self.assertEqual(await self.ids(platforms=['android', 'telegram'], limit=2, before_id=4), [3, 1])

    async def test_unknown_or_repeated_platform_is_rejected(self):
        for bad in (['desktop'], ['pwa', 'pwa'], ['android_play'], 'pwa'):
            with self.assertRaises(ValidationError):
                UsersRequest.model_validate({'platforms': bad})
        with self.assertRaises(ValidationError):
            UsersRequest.model_validate({'platforms': ['unknown'], 'platform_criterion': 'reachable'})

    async def test_penpot_leaves_telegram_split_and_unknown_source(self):
        self.assertEqual(await self.ids(platforms=['telegram_miniapp']), [4])
        self.assertEqual(await self.ids(platforms=['telegram_bot']), [4, 1])
        # E has only a Desktop device and F only a revoked PWA: no evidence.
        self.assertEqual(await self.ids(platforms=['unknown']), [6, 5])
        self.assertEqual(await self.ids(platforms=['pwa', 'unknown']), [6, 5, 2])

    async def test_reachable_criterion_uses_current_delivery_channels(self):
        from types import SimpleNamespace
        settings = SimpleNamespace(PWA_AUTH_ENABLED=True, PWA_PUSH_ENABLED=True, PWA_PUSH_SEND_ENABLED=True)
        # B has a PWA device but no push subscription, so it is present, not reachable.
        self.assertEqual(await self.ids(settings, platforms=['pwa'], platform_criterion='reachable'), [])
        self.assertEqual(await self.ids(settings, platforms=['telegram'], platform_criterion='reachable'), [4, 1])


if __name__ == '__main__':
    unittest.main()
