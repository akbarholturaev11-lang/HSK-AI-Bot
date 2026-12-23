"""Smart reminder situation, rotation and catalog-backed rendering (D33)."""
from datetime import date, datetime, timedelta, timezone
import unittest
from uuid import uuid4

from sqlalchemy import event, insert, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.notification_template import NotificationTemplate
from app.db.models.user import User
from app.services.notification_template_service import KEY_SMART_STUDY
from app.services.smart_reminder_messages import (
    ATTEMPT, JOB, POOLS, REVIEW_MIN_WORDS, RHYTHM_DAYS, MessageFacts, choose, is_key, last_sent_days,
    library_text, load_facts, opens_practice, resolve_for_feed, rhythm, situation, smart_study_content,
    study_days,
)

TODAY = date(2026, 11, 22)


class PureSelectionTests(unittest.TestCase):
    def facts(self, days_ago=None, streak=0):
        return MessageFacts(TODAY, None if days_ago is None else TODAY - timedelta(days=days_ago), streak)

    def test_situation_precedence_and_boundaries(self):
        cases = ((None, 0, "daily"), (0, 5, "daily"), (1, 1, "daily"), (1, 2, "streak"),
                 (2, 9, "comeback"), (7, 0, "comeback"), (8, 0, "long_break"), (40, 0, "long_break"))
        for days_ago, streak, expected in cases:
            with self.subTest(days_ago=days_ago, streak=streak):
                self.assertEqual(situation(self.facts(days_ago, streak)), expected)
        self.assertEqual(situation(MessageFacts()), "daily")

    def test_a_streak_a_freeze_keeps_alive_is_a_streak_not_a_comeback(self):
        frozen = MessageFacts(TODAY, TODAY - timedelta(days=2), 5, 9, frozen=True)
        self.assertEqual(situation(frozen), "streak")
        self.assertEqual(situation(MessageFacts(TODAY, TODAY - timedelta(days=3), 5, frozen=True)), "streak")
        self.assertEqual(situation(MessageFacts(TODAY, TODAY - timedelta(days=2), 1, frozen=True)), "comeback")

    def test_copy_that_says_yesterday_is_left_out_on_a_frozen_day(self):
        from app.services.smart_reminder_messages import POOLS, SAYS_YESTERDAY
        usual, frozen = (set(), set())
        for user_id in range(200):
            usual.add(choose("streak", user_id=user_id, local_day=TODAY, last_sent={}))
            frozen.add(choose("streak", user_id=user_id, local_day=TODAY, last_sent={}, without=SAYS_YESTERDAY))
        self.assertEqual(usual, {f"streak.v{n}" for n in range(1, POOLS["streak"] + 1)})
        self.assertEqual(frozen, usual - SAYS_YESTERDAY)
        # Every streak variant that names yesterday, in any language, is on the list.
        words = {"uz": "kecha", "ru": "вчера", "tj": "дирӯз"}
        for key in usual:
            named = any(word in library_text(key, lang, streak=5).lower() for lang, word in words.items())
            self.assertEqual(named, key in SAYS_YESTERDAY, key)

    def test_review_replaces_only_daily_and_needs_due_words_and_a_practice_channel(self):
        def facts(days_ago, streak, words):
            return MessageFacts(TODAY, None if days_ago is None else TODAY - timedelta(days=days_ago), streak, words)
        cases = ((None, 0, 3, "review"), (1, 1, 5, "review"), (1, 1, 2, "daily"), (1, 2, 9, "streak"),
                 (3, 0, 9, "comeback"), (9, 0, 9, "long_break"), (0, 0, REVIEW_MIN_WORDS, "review"))
        for days_ago, streak, words, expected in cases:
            with self.subTest(days_ago=days_ago, streak=streak, words=words):
                self.assertEqual(situation(facts(days_ago, streak, words)), expected)
        self.assertEqual(situation(facts(None, 0, 40), allow_review=False), "daily")

    def rhythm_facts(self, gap=None, *, ago=(), streak=0, due=0):
        last = None if gap is None else TODAY - timedelta(days=gap)
        return MessageFacts(TODAY, last, streak, due, tuple(TODAY - timedelta(days=n) for n in ago))

    def test_rhythm_boundaries(self):
        last_week = (7, 8, 9)
        cases = (
            ((1,) + last_week, "slipping"),            # 3 days last week, 1 now: drop of 2
            ((1, 2) + last_week, "intermittent"),      # 3 -> 2 is ordinary noise, never 4 a week
            ((1, 2, 3, 4), "regular"),                 # 4 days this week
            ((1,) + last_week + (10,), "slipping"),    # 4 -> 1
            ((1, 15, 16, 17, 18, 22, 23, 24, 25, 26), "slipping"),  # two-week drop: average of weeks 2-3
            ((2, 9, 16, 23), "intermittent"),          # once a week
            ((3,), "new"),                             # one study day
            ((), "new"),
            ((1, 28, 29, 30, 31), "new"),              # older than 28 days is ignored
            ((-1, -2, 1), "new"),                      # future days are ignored
        )
        for ago, expected in cases:
            with self.subTest(ago=ago):
                self.assertEqual(rhythm(self.rhythm_facts(min((n for n in ago if n >= 0), default=None), ago=ago)), expected)
        self.assertEqual(rhythm(self.rhythm_facts(8, ago=(8, 9, 10))), "lapsed")
        self.assertEqual(rhythm(MessageFacts()), "new")

    def test_rhythm_situations_and_their_precedence(self):
        slipping = (8, 9, 10)
        cases = (
            (self.rhythm_facts(9, ago=(9, 10, 11, 12)), "long_break"),
            (self.rhythm_facts(1, ago=(1, 2) + slipping + (11,), streak=2), "streak"),     # a live streak wins
            (self.rhythm_facts(1, ago=(1,) + slipping), "slipping"),
            (self.rhythm_facts(3, ago=(3,) + slipping), "slipping"),                        # before comeback
            (self.rhythm_facts(3, ago=(3, 10, 17)), "habit"),                               # intermittent comeback
            (self.rhythm_facts(3, ago=(3,)), "comeback"),                                   # new learner
            (self.rhythm_facts(3, ago=(3, 4, 5, 6)), "comeback"),                           # regular learner
            (self.rhythm_facts(1, ago=(1, 9, 16), due=REVIEW_MIN_WORDS), "review"),         # due words first
            (self.rhythm_facts(1, ago=(1, 9, 16)), "habit"),
            (self.rhythm_facts(1, ago=(1, 9, 16), due=9), "habit"),                          # where Practice cannot open
            (self.rhythm_facts(1, ago=(1, 2, 3, 4)), "daily"),
        )
        for index, (facts, expected) in enumerate(cases):
            with self.subTest(case=index):
                allow = not (index == 9)
                self.assertEqual(situation(facts, allow_review=allow), expected)

    def test_only_review_keys_open_practice(self):
        self.assertTrue(opens_practice("review.v6"))
        for key in ("daily.v1", "streak.v2", "review.v7", "review", None, "custom"):
            self.assertFalse(opens_practice(key), key)

    def test_review_copy_fills_the_word_count_and_names_no_lesson(self):
        for lang in ("uz", "ru", "tj"):
            text = library_text("review.v1", lang, streak=0, words=7)
            with self.subTest(lang=lang):
                self.assertIn("7", text)
                self.assertNotIn("{words}", text)
                self.assertNotIn("{lesson}", text)

    def test_no_repeat_until_the_whole_pool_was_used_then_least_recent(self):
        for pool, size in POOLS.items():
            sent, picked = {}, []
            for n in range(size * 2):
                day = TODAY + timedelta(days=n)
                key = choose(pool, user_id=7, local_day=day, last_sent=sent)
                picked.append(key)
                sent[key] = day
            with self.subTest(pool=pool):
                self.assertEqual(len(set(picked[:size])), size)
                self.assertEqual(picked[size:], picked[:size])  # least recently sent first

    def test_choice_is_stable_per_account_day_and_differs_between_accounts(self):
        first = choose("daily", user_id=1, local_day=TODAY, last_sent={})
        self.assertEqual(first, choose("daily", user_id=1, local_day=TODAY, last_sent={}))
        starts = {choose("long_break", user_id=n, local_day=TODAY, last_sent={}) for n in range(1, 40)}
        self.assertGreater(len(starts), 3)

    def test_keys_are_bounded_to_known_pools(self):
        self.assertTrue(is_key("long_break.v10"))
        for bad in ("long_break.v11", "daily.v0", "streak.v7", "custom", None, 5, "daily.v1 "):
            self.assertFalse(is_key(bad), bad)

    def test_missing_catalog_variant_falls_back_without_sending_an_empty_title(self):
        from unittest.mock import patch
        from app.services.generated.notification_i18n import NOTIFICATION_MESSAGES
        with patch.dict(NOTIFICATION_MESSAGES["uz"], {"smart.msg.daily.v1.title": ""}), \
                self.assertLogs("app.services.smart_reminder_messages", "WARNING") as logs:
            self.assertIsNone(library_text("daily.v1", "uz", streak=0))
        self.assertIn("smart_catalog_missing", logs.output[0])

    def test_library_text_keeps_lesson_for_the_caller_and_fills_streak(self):
        text = library_text("streak.v3", "ru", streak=12)
        self.assertTrue(text.startswith("<b>"))
        self.assertIn("12", text)
        self.assertIn("{lesson}", text)
        self.assertNotIn("{streak}", text)


class StorageChecks:
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")

        @event.listens_for(self.engine.sync_engine, "connect")
        def foreign_keys(dbapi, _):
            dbapi.execute("PRAGMA foreign_keys=ON")
        async with self.engine.begin() as c:
            await c.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.now = datetime(2026, 11, 22, 14, tzinfo=timezone.utc)
        async with self.sessions.begin() as s:
            s.add_all([User(id=1, telegram_id=3001, status="free"),
                       User(id=2, telegram_id=3002, status="free")])

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def job(self, s, user_id, day, *, key=None, started=True):
        start = datetime.combine(day, datetime.min.time(), timezone.utc)
        job_id = str(uuid4())
        await s.execute(insert(JOB).values(
            id=job_id, user_id=user_id, local_day=day, timezone_name="Etc/UTC", day_start_utc=start,
            day_end_utc=start + timedelta(days=1), scheduled_at=start + timedelta(hours=12),
            expires_at=start + timedelta(hours=14), policy_version="qa-v1", state="pending",
            course_key="hsk1", lesson_order=5, content_key=key))
        if started:
            await s.execute(insert(ATTEMPT).values(
                id=str(uuid4()), job_id=job_id, attempt_key=str(uuid4()), channel="telegram",
                state="provider_accepted", prepared_at=start, started_at=start + timedelta(hours=12),
                expires_at=start + timedelta(hours=14)))
        return job_id

    async def row(self, s, job_id):
        return (await s.execute(select(JOB).where(JOB.c.id == job_id))).mappings().one()

    async def test_last_sent_is_owner_scoped_and_ignores_unsent_or_current_jobs(self):
        async with self.sessions.begin() as s:
            await self.job(s, 1, TODAY - timedelta(days=3), key="daily.v2")
            await self.job(s, 1, TODAY - timedelta(days=1), key="daily.v2")
            await self.job(s, 1, TODAY - timedelta(days=2), key="daily.v5", started=False)
            await self.job(s, 2, TODAY - timedelta(days=1), key="daily.v3")
            current = await self.job(s, 1, TODAY, key="daily.v4")
            self.assertEqual(await last_sent_days(s, 1, exclude_job_id=current),
                             {"daily.v2": TODAY - timedelta(days=1)})

    async def test_profile_streak_and_last_day_match_the_app(self):
        async with self.sessions.begin() as s:
            self.assertEqual(await load_facts(s, 1, now=self.now), MessageFacts())
            s.add(CourseMiniAppProfile(user_id=1, current_streak=9, timezone_offset_minutes=0,
                                       last_activity_date=TODAY - timedelta(days=1)))
            await s.flush()
            self.assertEqual(await load_facts(s, 1, now=self.now), MessageFacts(TODAY, TODAY - timedelta(days=1), 9))
            profile = await s.scalar(select(CourseMiniAppProfile))
            profile.last_activity_date = TODAY - timedelta(days=4)
            await s.flush()
            self.assertEqual((await load_facts(s, 1, now=self.now)).streak, 0)  # expired streak

    async def test_a_frozen_run_is_told_like_the_app_shows_it(self):
        from app.services.course_gamification_service import CourseGamificationService
        async with self.sessions.begin() as s:
            profile = CourseMiniAppProfile(user_id=1, current_streak=5, timezone_offset_minutes=0,
                                           last_activity_date=TODAY - timedelta(days=2), streak_freezes=1)
            s.add(profile)
            for missed, freezes, streak in ((1, 1, 5), (1, 0, 0), (2, 1, 0), (2, 2, 5)):
                with self.subTest(missed=missed, freezes=freezes):
                    profile.last_activity_date = TODAY - timedelta(days=missed + 1)
                    profile.streak_freezes = freezes
                    await s.flush()
                    facts = await load_facts(s, 1, now=self.now)
                    self.assertEqual((facts.streak, facts.frozen), (streak, bool(streak)))
                    self.assertEqual(facts.streak, CourseGamificationService.visible_streak(profile, TODAY))
            content = await smart_study_content(
                s, 1, await self.row(s, await self.job(s, 1, TODAY, started=False)), "uz", now=self.now)
            self.assertTrue(content.content_key.startswith("streak."))
            self.assertEqual(content.streak, 5)

    async def test_key_is_chosen_once_and_reused_in_every_language(self):
        async with self.sessions.begin() as s:
            s.add(CourseMiniAppProfile(user_id=1, current_streak=4, timezone_offset_minutes=0,
                                       last_activity_date=TODAY - timedelta(days=1)))
            job_id = await self.job(s, 1, TODAY, started=False)
            first = await smart_study_content(s, 1, await self.row(s, job_id), "uz", now=self.now)
            self.assertTrue(first.content_key.startswith("streak."))
            self.assertEqual((await self.row(s, job_id))["content_key"], first.content_key)
            again = await smart_study_content(s, 1, await self.row(s, job_id), "tj", now=self.now)
            self.assertEqual(again.content_key, first.content_key)
            self.assertEqual(again.params(5), {"template_service": KEY_SMART_STUDY, "lesson": 5,
                                               "content_key": first.content_key, "streak": 4})
            feed = await resolve_for_feed(s, again.params(5), "ru")
            self.assertEqual(feed["text"], library_text(first.content_key, "ru", streak=4))

    async def due(self, s, user_id, *words, days_ago=0, skill="recognition", box=1):
        for zh in words:
            s.add(CourseWordMastery(user_id=user_id, skill=skill, zh=zh, box=box,
                                    due_on=TODAY - timedelta(days=days_ago), correct_count=1, wrong_count=0,
                                    last_result_at=self.now))
        await s.flush()

    async def test_due_words_are_distinct_local_day_owner_scoped_and_capped(self):
        from app.services import smart_reminder_messages as messages
        async with self.sessions.begin() as s:
            s.add(CourseMiniAppProfile(user_id=1, current_streak=0, timezone_offset_minutes=0,
                                       last_activity_date=TODAY - timedelta(days=1)))
            await self.due(s, 1, "你", "好", days_ago=2)
            await self.due(s, 1, "你", skill="pronunciation")          # same word, other skill
            await self.due(s, 1, "我", days_ago=-1)                    # due tomorrow
            await self.due(s, 2, "他", "她", "它")                      # another account
            self.assertEqual((await load_facts(s, 1, now=self.now)).due_words, 2)
            await self.due(s, 1, "们")
            self.assertEqual((await load_facts(s, 1, now=self.now)).due_words, 3)
            original = messages.REVIEW_COUNT_CAP
            messages.REVIEW_COUNT_CAP = 2
            try:
                self.assertEqual((await load_facts(s, 1, now=self.now)).due_words, 2)
            finally:
                messages.REVIEW_COUNT_CAP = original

    async def test_review_key_is_stored_with_the_count_and_refused_where_practice_cannot_open(self):
        async with self.sessions.begin() as s:
            s.add(CourseMiniAppProfile(user_id=1, current_streak=0, timezone_offset_minutes=0,
                                       last_activity_date=TODAY - timedelta(days=1)))
            await self.due(s, 1, "你", "好", "我", "们")
            old_apk = await self.job(s, 1, TODAY - timedelta(days=1), started=False)
            plain = await smart_study_content(s, 1, await self.row(s, old_apk), "uz", now=self.now, allow_review=False)
            self.assertTrue(plain.content_key.startswith("daily."))
            job_id = await self.job(s, 1, TODAY, started=False)
            review = await smart_study_content(s, 1, await self.row(s, job_id), "ru", now=self.now)
            self.assertTrue(review.content_key.startswith("review."))
            self.assertTrue(review.opens_practice)
            self.assertIn("4", review.text)
            self.assertEqual(review.params(5), {"template_service": KEY_SMART_STUDY, "lesson": 5,
                                                "content_key": review.content_key, "streak": 0, "words": 4})
            feed = await resolve_for_feed(s, review.params(5), "tj")
            self.assertEqual(feed["text"], library_text(review.content_key, "tj", streak=0, words=4))
            # The stored review key on a device that cannot open Practice: default text, no key.
            fallback = await smart_study_content(s, 1, await self.row(s, job_id), "uz", now=self.now, allow_review=False)
            self.assertIsNone(fallback.content_key)
            self.assertFalse(fallback.opens_practice)
            # Reviewed elsewhere before a retry: no stale count is promised.
            await s.execute(CourseWordMastery.__table__.delete())
            stale = await smart_study_content(s, 1, await self.row(s, job_id), "uz", now=self.now)
            self.assertIsNone(stale.content_key)

    async def xp(self, s, user_id, days_ago, *, kind="lesson", xp=10, ref=None):
        day = TODAY - timedelta(days=days_ago)
        s.add(CourseXpEvent(user_id=user_id, activity_type=kind, activity_ref=ref or f"{kind}:{user_id}:{days_ago}:{xp}",
                            xp=xp, activity_date=day, week_start=day - timedelta(days=day.weekday())))
        await s.flush()

    async def test_study_days_are_owner_scoped_learning_only_and_bounded(self):
        async with self.sessions.begin() as s:
            for n, days_ago in enumerate((0, 1, 1, 8, RHYTHM_DAYS - 1, RHYTHM_DAYS, -1)):
                await self.xp(s, 1, days_ago, ref=f"lesson:{n}")              # two units on one day count once
            await self.xp(s, 1, 1, kind="training", ref="t1")                 # same day, other unit
            await self.xp(s, 1, 2, kind="reward_chest")                       # a reward is not study
            await self.xp(s, 1, 3, xp=0)                                      # no positive XP
            await self.xp(s, 2, 4)                                            # another account
            days = await study_days(s, 1, today=TODAY)
        self.assertEqual(days, tuple(TODAY - timedelta(days=n) for n in (RHYTHM_DAYS - 1, 8, 1, 0)))

    async def test_a_fading_habit_gets_slipping_copy_with_the_lesson(self):
        async with self.sessions.begin() as s:
            s.add(CourseMiniAppProfile(user_id=1, current_streak=0, timezone_offset_minutes=0,
                                       last_activity_date=TODAY - timedelta(days=3)))
            for days_ago in (3, 8, 9, 10, 11):
                await self.xp(s, 1, days_ago)
            job_id = await self.job(s, 1, TODAY, started=False)
            content = await smart_study_content(s, 1, await self.row(s, job_id), "uz", now=self.now)
            self.assertTrue(content.content_key.startswith("slipping."))
            self.assertIn("{lesson}", content.text)
            self.assertFalse(content.opens_practice)
            self.assertEqual((await self.row(s, job_id))["content_key"], content.content_key)

    async def test_admin_custom_text_wins_per_language_and_disabled_stops(self):
        async with self.sessions.begin() as s:
            s.add(NotificationTemplate(key=KEY_SMART_STUDY, enabled=True, text_ru="Свой текст {lesson}"))
            job_id = await self.job(s, 1, TODAY, started=False)
            custom = await smart_study_content(s, 1, await self.row(s, job_id), "ru", now=self.now)
            self.assertEqual((custom.text, custom.content_key), ("Свой текст {lesson}", None))
            self.assertIsNone((await self.row(s, job_id))["content_key"])
            library = await smart_study_content(s, 1, await self.row(s, job_id), "uz", now=self.now)
            self.assertTrue(is_key(library.content_key))
            template = await s.scalar(select(NotificationTemplate))
            template.enabled = False
            await s.flush()
            self.assertIsNone(await smart_study_content(s, 1, await self.row(s, job_id), "uz", now=self.now))


class SQLiteMessageStorageTests(StorageChecks, unittest.IsolatedAsyncioTestCase):
    pass


if __name__ == "__main__":
    unittest.main()


class SituationContractTests(unittest.TestCase):
    def test_alr12b_analysis_situations_match_the_message_pools(self):
        from app.db.models.smart_reminder_analysis import SITUATIONS
        from app.services.smart_reminder_messages import POOLS, situation_of
        self.assertEqual(set(SITUATIONS), {"none"} | set(POOLS))
        self.assertEqual(situation_of("slipping.v2"), "slipping")
        for key in (None, "", "custom", "slipping.v99", "slipping.v0", "daily"):
            self.assertEqual(situation_of(key), "none")
