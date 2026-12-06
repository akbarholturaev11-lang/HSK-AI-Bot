"""NXT-001 4.6: the Inbox reads the Smart template once per page, not once per row.

A Smart reminder row keeps its variant key (D33). When the learner reads the
feed in another language, `list_for_user` rebuilds the same variant in that
language. Since #349 it read the template once per Smart row: the default
8-row page read in another language issued 9 statements, the 20-row cap 21.
The page must read the template once and show exactly the texts the per-row
lookup showed, in UZ, RU and TJ, for library, custom and disabled templates.

SQLite runs always. Set PWA_PARITY_TEST_DATABASE_URL to repeat every check on
real PostgreSQL in a disposable schema.
"""
import os
import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import event, select, text, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models.course_user_notification import CourseUserNotification
from app.db.models.notification_template import NotificationTemplate
from app.db.models.user import User
from app.services.course_notification_service import MAX_FEED_ITEMS, CourseNotificationService
from app.services.generated.notification_i18n import NOTIFICATION_MESSAGES
from app.services.notification_template_service import KEY_SMART_STUDY
from app.services.smart_reminder_messages import resolve_for_feed

PG_URL = os.environ.get("PWA_PARITY_TEST_DATABASE_URL", "")
SMART_USER, PLAIN_USER = 1, 2
ROWS = 20  # the feed's hard cap; every route asks for the default MAX_FEED_ITEMS (8)
PAGES = (None, ROWS)  # the default page and the cap
LANGUAGES = ("uz", "ru", "tj")
# Every pool, so each situation's copy is checked; row 0 has no key and
# shows the default Smart text.
VARIANTS = (None, "daily.v1", "streak.v2", "comeback.v3", "long_break.v4", "daily.v8",
            "streak.v6", "comeback.v8", "long_break.v10")


def smart_params(n):
    params = {"template_service": KEY_SMART_STUDY, "lesson": n, "streak": n % 5}
    key = VARIANTS[n % len(VARIANTS)]
    return params if key is None else params | {"content_key": key}


async def per_row_payloads(session, user, limit):
    """The feed as #349 built it: one template read per Smart row."""
    rows = (await session.execute(
        select(CourseUserNotification)
        .where(CourseUserNotification.user_id == user.id)
        .order_by(CourseUserNotification.created_at.desc(), CourseUserNotification.id.desc())
        .limit(limit or MAX_FEED_ITEMS)
    )).scalars().all()
    lang = user.language
    result = []
    for row in rows:
        rendered = None
        params = row.params if isinstance(row.params, dict) else {}
        if params.get("template_service") == KEY_SMART_STUDY and row.language != lang:
            resolved = await resolve_for_feed(session, params, lang)
            text = str((resolved or {}).get("text") or "")
            if text:
                fields = {k: v for k, v in params.items() if k != "template_service" and not k.startswith("_")}
                rendered = text.format(**fields)
        result.append(CourseNotificationService.payload(row, lang, rendered=rendered))
    return result


class InboxSmartFeedChecks:
    postgres = False
    engine = None

    async def asyncSetUp(self):
        if self.postgres:
            self.schema = "inbox_smart_" + uuid4().hex
            self.engine = create_async_engine(
                PG_URL, connect_args={"server_settings": {"search_path": self.schema}})
            async with self.engine.begin() as connection:
                await connection.execute(text("CREATE SCHEMA " + self.schema))
        else:
            self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        now = datetime.now(timezone.utc)
        async with self.sessions() as session:
            for uid in (SMART_USER, PLAIN_USER):
                session.add(User(id=uid, telegram_id=900_000 + uid, full_name=f"Reader {uid}",
                                 language="uz", level="hsk1", status="active",
                                 created_at=now, last_active_at=now))
            await session.flush()
            for n in range(ROWS):
                at = now - timedelta(hours=n)
                # Stored as sent: Uzbek text, like a Telegram delivery.
                session.add(CourseUserNotification(
                    user_id=SMART_USER, telegram_id=900_000 + SMART_USER, key=KEY_SMART_STUDY,
                    source="smart_reminder", language="uz", title="Tuk-tuk", body=f"{n}-dars kutyapti",
                    params=smart_params(n), action="course", created_at=at))
                session.add(CourseUserNotification(
                    user_id=PLAIN_USER, telegram_id=900_000 + PLAIN_USER, key="lesson_time",
                    source="telegram_reminder", language="uz", title="Dars vaqti keldi",
                    body="O'tgan darsda 3 ta so'z.", action="course", created_at=at,
                    params={"template": "course_reminder_text", "vocab": 3, "dialogues": 2}))
            await session.commit()

    async def asyncTearDown(self):
        if self.postgres:
            async with self.engine.begin() as connection:
                await connection.execute(text("DROP SCHEMA IF EXISTS " + self.schema + " CASCADE"))
        await self.engine.dispose()

    async def read(self, uid, lang, limit=None):
        """The page in `lang`, the statements it issued, and the per-row reference."""
        async with self.sessions() as session:
            await session.execute(update(User).where(User.id == uid).values(language=lang))
            await session.commit()
        async with self.sessions() as session:
            user = await session.get(User, uid)
            statements = []

            def count(conn, cursor, statement, parameters, context, executemany):
                statements.append(statement)

            event.listen(self.engine.sync_engine, "before_cursor_execute", count)
            try:
                service = CourseNotificationService(session)
                page = await (service.list_for_user(user) if limit is None
                              else service.list_for_user(user, limit=limit))
            finally:
                event.remove(self.engine.sync_engine, "before_cursor_execute", count)
            reference = await per_row_payloads(session, user, limit)
        return page, statements, reference

    async def set_template(self, **values):
        async with self.sessions() as session:
            session.add(NotificationTemplate(key=KEY_SMART_STUDY, **values))
            await session.commit()

    async def check_every_language(self, expect_rebuilt):
        for limit in PAGES:
            for lang in LANGUAGES:
                page, statements, reference = await self.read(SMART_USER, lang, limit)
                with self.subTest(limit=limit, lang=lang):
                    self.assertEqual(len(page), limit or MAX_FEED_ITEMS)
                    self.assertEqual(page, reference)
                    # Same language: the stored copy, no template read. Another
                    # language: one template read for the whole page.
                    self.assertEqual(len(statements), 1 if lang == "uz" else 2, statements)
                    if lang != "uz":
                        self.assertEqual(sum("notification_templates" in s for s in statements), 1)
                        expect_rebuilt(lang, page)

    async def test_library_variants_match_the_per_row_lookup_with_one_template_read(self):
        def rebuilt(lang, page):
            messages = NOTIFICATION_MESSAGES[lang]
            for n, item in enumerate(page):
                key = VARIANTS[n % len(VARIANTS)]
                if key is None:
                    continue
                body = messages[f"smart.msg.{key}.body"].format(lesson=n, streak=n % 5)
                self.assertIn(body, item["body"])

        await self.check_every_language(rebuilt)

    async def test_admin_custom_text_wins_where_set(self):
        await self.set_template(enabled=True, text_ru="Свой текст {lesson}")

        def rebuilt(lang, page):
            for n, item in enumerate(page):
                if lang == "ru":
                    self.assertEqual(item["body"], f"Свой текст {n}")
                else:
                    self.assertNotIn("Свой текст", item["body"])

        await self.check_every_language(rebuilt)

    async def test_disabled_template_keeps_the_stored_body(self):
        await self.set_template(enabled=False)

        def rebuilt(lang, page):
            for n, item in enumerate(page):
                self.assertEqual(item["body"], f"{n}-dars kutyapti")

        await self.check_every_language(rebuilt)

    async def test_a_page_without_smart_rows_issues_one_statement(self):
        for limit in PAGES:
            for lang in LANGUAGES:
                page, statements, reference = await self.read(PLAIN_USER, lang, limit)
                with self.subTest(limit=limit, lang=lang):
                    self.assertEqual(len(page), limit or MAX_FEED_ITEMS)
                    self.assertEqual(page, reference)
                    self.assertEqual(len(statements), 1, statements)


class SQLiteInboxSmartFeedTests(InboxSmartFeedChecks, unittest.IsolatedAsyncioTestCase):
    pass


@unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "PWA_PARITY_TEST_DATABASE_URL not set")
class PostgreSQLInboxSmartFeedTests(InboxSmartFeedChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
