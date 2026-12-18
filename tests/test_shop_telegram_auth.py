import inspect
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock,MagicMock,patch
from urllib.parse import parse_qs,urlsplit
from sqlalchemy import func,select

from app.db.models.shop_customer_auth import CustomerLoginAttempt,CustomerAccountSession
from app.db.models.user import User
from app.services.desktop_auth_service import DesktopAuthService
from app.services.pwa_auth_service import ShopCustomerIssuer,PwaAuthError,SHOP_LOGIN_COOKIE,SHOP_ACCOUNT_COOKIE,_now
from tests.test_shop_customer_issuer import CustomerIssuerTests as _IssuerBase,authorization


class ShopTelegramTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = _IssuerBase.asyncSetUp
    asyncTearDown = _IssuerBase.asyncTearDown

    async def start(self):
        self.client.cookies.clear()
        response = await self.client.get("/oauth/authorize",params=authorization(self.settings)|{"method_hint":"telegram"})
        self.assertEqual(response.status_code,303,response.text)
        payload = parse_qs(urlsplit(response.headers["location"]).query)["start"][0]
        return payload[len("shop_signin_"):],self.client.cookies.get(SHOP_LOGIN_COOKIE)

    async def approve(self,attempt,**overrides):
        values = dict(attempt_id=attempt,telegram_id=9001,chat_id=9001,private=True,approve=True)|overrides
        async with self.sessions() as db:
            destination = await DesktopAuthService(db,self.settings).shop_telegram_challenge(**values)
            await db.commit()
            return parse_qs(urlsplit(destination).fragment)["proof"][0]

    async def finish(self,attempt,proof):
        return await self.client.post("/oauth/telegram/return",json={"attempt":attempt,"proof":proof},
            headers={"Origin":self.settings.SHOP_CUSTOMER_ISSUER})

    async def test_forwarded_challenge_cannot_authorize_initiator_by_approval_or_poll(self):
        attempt,browser = await self.start()
        proof = await self.approve(attempt)
        # Initiator A never receives the bot proof via polling or Start.
        self.assertEqual((await self.finish(attempt,"guess")).status_code,400)
        self.client.cookies.clear()
        self.assertEqual((await self.finish(attempt,proof)).status_code,400)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(User.id))),0)
            self.assertEqual(await db.scalar(select(func.count(CustomerAccountSession.token_hash))),1)
        self.client.cookies.set(SHOP_LOGIN_COOKIE,browser)
        result = await self.finish(attempt,proof)
        self.assertEqual(result.status_code,200,result.text)
        self.assertIsNotNone(self.client.cookies.get(SHOP_ACCOUNT_COOKIE))
        self.client.cookies.set(SHOP_LOGIN_COOKIE,browser)
        self.assertEqual((await self.finish(attempt,proof)).status_code,400)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(User.id))),0)

    async def test_private_sender_context_expiry_and_replay(self):
        attempt,_ = await self.start()
        for overrides in ({"chat_id":-1},{"private":False},{"forwarded":True}):
            with self.assertRaises(PwaAuthError):
                await self.approve(attempt,**overrides)
        await self.approve(attempt)
        with self.assertRaises(PwaAuthError):
            await self.approve(attempt,telegram_id=9002,chat_id=9002)
        with self.assertRaises(PwaAuthError):
            await self.approve(attempt)
        async with self.sessions() as db:
            row = await db.get(CustomerLoginAttempt,attempt)
            row.expires_at=_now()-timedelta(seconds=1)
            await db.commit()
        with self.assertRaises(PwaAuthError):
            await self.approve(attempt)

    async def test_other_active_account_cannot_be_replaced_on_return(self):
        attempt,_ = await self.start()
        proof = await self.approve(attempt)
        self.client.cookies.set(SHOP_ACCOUNT_COOKIE,self.account)
        response = await self.finish(attempt,proof)
        self.assertEqual(response.status_code,409,response.text)
        self.assertEqual(response.json()["error"],"owner_mismatch")

    async def test_provider_purpose_cannot_be_swapped(self):
        attempt,browser = await self.start()
        async with self.sessions() as db:
            row = await db.get(CustomerLoginAttempt,attempt)
            row.provider="google"
            await db.commit()
        with self.assertRaises(PwaAuthError):
            await self.approve(attempt)
        self.assertEqual((await self.finish(attempt,"fake")).status_code,400)


class ShopBotDispatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_plain_start_does_not_enroll_or_pair(self):
        from app.bot.handlers import start
        message = SimpleNamespace(from_user=SimpleNamespace(id=9001),chat=SimpleNamespace(id=9001,type="private"),
            answer=AsyncMock(return_value=SimpleNamespace(message_id=1)))
        state = SimpleNamespace(update_data=AsyncMock(),set_state=AsyncMock())
        with patch.object(start,"UserRepository") as users,patch.object(start,"OnboardingService") as onboarding:
            users.return_value.get_by_telegram_id=AsyncMock(return_value=None)
            await start.cmd_start(message,state,MagicMock(),SimpleNamespace(args=None))
            onboarding.assert_not_called()
            message.answer.assert_awaited_once()

    def test_shop_dispatch_precedes_start_and_no_plain_start_fallthrough(self):
        from pathlib import Path
        source = Path("app/bot/create_bot.py").read_text()
        self.assertLess(source.index("dp.include_router(shop_auth_router)"),source.index("dp.include_router(start_router)"))
