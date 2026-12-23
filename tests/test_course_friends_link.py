"""The ways into "add friend" from outside: the short link, the bot and the rating rows."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.friend_link import app_link_fingerprints, create_friend_link_router
from app.bot.handlers import start
from app.services.course_friends_service import add_rating_refs
from app.services.learner_ref import challenge_ref
from app.services.pwa_auth_service import PWA_KNOWN_COOKIE, PWA_SESSION_COOKIE, PwaAuthError, PwaAuthService

CODE = "7f3a9c21"
INVITE = f"/apps?ref={CODE}&mode=trial"
SHA = ":".join(["AB"] * 32)


def settings(**kwargs):
    return SimpleNamespace(**{"COURSE_FRIENDS_ENABLED": True, "COURSE_FRIENDS_ALLOWLIST": "",
                              "DESKTOP_AUTH_SIGNING_SECRET": "link-secret", "ANDROID_APP_LINK_SHA256": "", **kwargs})


def learner(uid=1, **kwargs):
    return SimpleNamespace(**{"id": uid, "telegram_id": 1000 + uid, "status": "free", "language": "uz", "level": "hsk1",
                              "learning_mode": "course", "end_date": None, **kwargs})


class FriendLinkTests(unittest.TestCase):
    def client(self, settings_obj):
        session = MagicMock()
        session.return_value.__aenter__ = AsyncMock(return_value=SimpleNamespace())
        session.return_value.__aexit__ = AsyncMock(return_value=False)
        app = FastAPI()
        app.include_router(create_friend_link_router(session_factory=session, settings_obj=settings_obj))
        self.sessions = session
        return TestClient(app, follow_redirects=False)

    def goes(self, settings_obj, path, *, method="GET", actor=None, known=False):
        client = self.client(settings_obj)
        if known:
            client.cookies.set(PWA_KNOWN_COOKIE, "1")
        if actor is not None:
            client.cookies.set(PWA_SESSION_COOKIE, "c" * 43)
        result = {"side_effect": actor} if isinstance(actor, Exception) else {"return_value": (actor, None)}
        with patch.object(PwaAuthService, "actor", AsyncMock(**result)):
            response = client.request(method, path)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.headers["location"]

    def test_where_the_link_leads(self):
        opened, closed = settings(), settings(COURSE_FRIENDS_ENABLED=False)
        testers = settings(COURSE_FRIENDS_ENABLED=False, COURSE_FRIENDS_ALLOWLIST="1")
        add, invite = f"/iphone-pwa/course?friend={CODE}", INVITE + "&friend=1"
        for name, settings_obj, actor, target in (
            ("signed in here", opened, learner(), add),
            ("nobody signed in", opened, None, invite),
            ("an old session", opened, PwaAuthError("pwa_session_required"), invite),
            ("a failed read", opened, RuntimeError("db"), invite),
            ("blocked by the admin", opened, learner(status="blocked"), invite),
            ("closed", closed, learner(), INVITE),
            ("a tester", testers, learner(1), add),
            ("not a tester", testers, learner(2), invite),
        ):
            with self.subTest(name):
                self.assertEqual(self.goes(settings_obj, f"/i/{CODE}", actor=actor), target)
        self.assertEqual(self.goes(opened, f"/i/{CODE.upper()}", method="HEAD"), invite)
        # The session ended, but this browser had HSK AI: the page lets the learner choose.
        self.assertEqual(self.goes(opened, f"/i/{CODE}", known=True), invite + "&known=1")
        self.assertEqual(self.goes(opened, f"/i/{CODE}", actor=learner(), known=True), add)
        self.assertEqual(self.goes(closed, f"/i/{CODE}", known=True), INVITE)

    def test_anything_that_is_not_a_code_goes_to_the_plain_page_without_a_read(self):
        for path in ("/i/7f3a9c2", "/i/7f3a9c210", "/i/zzzzzzzz", "/i/%22%3E%3Cscript%3E", "/i/7f3a9c21%0A"):
            with self.subTest(path):
                self.assertEqual(self.goes(settings(), path, actor=learner()), "/apps")
                self.sessions.assert_not_called()

    def test_the_certificate_is_the_one_every_release_is_checked_against(self):
        from app.config import Settings
        workflows = Path(__file__).resolve().parents[1] / ".github" / "workflows"
        ours = Settings.model_fields["ANDROID_APP_LINK_SHA256"].default
        self.assertEqual(app_link_fingerprints(SimpleNamespace(ANDROID_APP_LINK_SHA256=ours)), [ours])
        for name in ("android-release.yml",):
            with self.subTest(name):
                self.assertIn(ours.replace(":", "").lower(), (workflows / name).read_text(encoding="utf-8").lower())

    def test_android_opens_the_links_only_for_a_named_certificate(self):
        def links(value):
            return self.client(settings(ANDROID_APP_LINK_SHA256=value)).get("/.well-known/assetlinks.json").json()

        self.assertEqual(links(""), [])
        self.assertEqual(links("not-a-certificate"), [])
        (link,) = links(f" {SHA.lower()} , broken")
        self.assertEqual(link["target"], {"namespace": "android_app", "package_name": "com.pomp.hskai",
                                          "sha256_cert_fingerprints": [SHA]})


class RatingRefTests(unittest.TestCase):
    def test_rows_are_named_only_while_friends_is_open(self):
        def board():
            return {"leaderboard": [{"telegram_id": 5, "user_id": 2, "xp": 10}, {"telegram_id": None, "user_id": 3}]}

        self.assertEqual(add_rating_refs(board(), learner(), settings(COURSE_FRIENDS_ENABLED=False)), board())
        rows = add_rating_refs(board(), learner(), settings())["leaderboard"]
        self.assertEqual([row["challenge_ref"] for row in rows],
                         [challenge_ref(5, "link-secret", user_id=2), challenge_ref(None, "link-secret", user_id=3)])
        named = {"leaderboard": [{"challenge_ref": "named-before", "xp": 10}]}
        self.assertEqual(add_rating_refs(named, learner(), settings())["leaderboard"][0]["challenge_ref"], "named-before")


class BotStartTests(unittest.IsolatedAsyncioTestCase):
    async def start(self, args, known, *, settings_obj=None):
        """Returns (code the bot opened, the payload used for a referral or None)."""
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=1001, first_name="Ali", full_name="Ali", username="ali", language_code="uz"),
            chat=SimpleNamespace(id=1001, type="private"), answer=AsyncMock(), bot=SimpleNamespace())
        state = SimpleNamespace(clear=AsyncMock(), update_data=AsyncMock(), set_state=AsyncMock())
        stop = RuntimeError("the ordinary start goes on here")
        with patch.object(start, "UserRepository") as users, patch.object(start, "OnboardingService") as onboarding, \
                patch.object(start, "ReferralRepository") as referrals, \
                patch.object(start, "settings", settings_obj or settings()):
            users.return_value.get_by_telegram_id = AsyncMock(return_value=known)
            onboarding.return_value.get_or_create_user = AsyncMock(side_effect=stop)
            try:
                await start.cmd_start(message, state, SimpleNamespace(commit=AsyncMock()), SimpleNamespace(args=args))
            except RuntimeError as error:
                self.assertIs(error, stop)
            created = onboarding.return_value.get_or_create_user.await_args
            referrals.return_value.create.assert_not_called()
        opened = None
        if message.answer.await_args and "reply_markup" in message.answer.await_args.kwargs:
            (row,) = message.answer.await_args.kwargs["reply_markup"].inline_keyboard
            if getattr(row[0], "web_app", None):
                opened = parse_qs(urlsplit(row[0].web_app.url).query).get("friend", [None])[0]
        return opened, created

    async def test_a_learner_gets_the_button_and_never_a_referral(self):
        self.assertEqual(await self.start(f"fr_{CODE}", learner()), (CODE, None))

    async def test_a_new_account_keeps_the_invite(self):
        opened, created = await self.start(f"fr_{CODE}", None)
        self.assertIsNone(opened)
        self.assertIn(CODE, repr(created))
        self.assertNotIn("fr_", repr(created))

    async def test_everything_else_is_an_ordinary_start_without_the_code(self):
        closed = settings(COURSE_FRIENDS_ENABLED=False)
        for name, args, known, settings_obj in (
            ("closed", f"fr_{CODE}", learner(), closed),
            ("not onboarded", f"fr_{CODE}", learner(level=None), None),
            ("broken code", "fr_7f3a", learner(), None),
            ("broken code, new account", "fr_zzzzzzzz", None, None),
        ):
            with self.subTest(name):
                opened, created = await self.start(args, known, settings_obj=settings_obj)
                self.assertIsNone(opened)
                self.assertNotIn("7f3a", repr(created))
                self.assertNotIn("zzzz", repr(created))
