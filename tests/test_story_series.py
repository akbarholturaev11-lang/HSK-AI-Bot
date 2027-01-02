"""Lenta: the rules, on SQLite here and on PostgreSQL in test_story_series_postgres.py."""
import gzip
import json
import unittest
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sqlalchemy import event, func, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.db.models  # noqa: F401  (register every table)
from app.admin_api.pwa_analytics_cache import AnalyticsRequest, section_projection
from app.admin_api.pwa_analytics_stories import new_look_metrics
from app.admin_api.pwa_feedback_analytics import FeedbackAnalyticsRequest, feedback_analytics
from app.api.story_series import AskRequest, FeedRequest, FinishRequest, SeenRequest, StartRequest, WordsRequest
from app.db.base import Base
from app.db.models.assistant import AssistantConversation, AssistantRequest
from app.db.models.bot_feedback import BotFeedback
from app.db.models.conversion_funnel_event import ConversionFunnelEvent
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_mistake import CourseMistake
from app.db.models.course_progress import CourseProgress
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.course_word_review_daily import CourseWordReviewDaily
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.message import Message
from app.db.models.story_series import StoryPartProgress, StoryPartView, UserWord
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.repositories.user_repo import UserRepository
from app.services import course_training_hub, story_content, story_interest
from app.services.assistant_service import AssistantError
from app.services.course_access_policy_service import COURSE_ACCESS_POLICY_KEY
from app.services.course_word_mastery_service import local_today
from app.services.entitlements.limits_config import ENTITLEMENT_LIMITS_KEY
from app.services.miniapp_hint_service import CHANGE_HINT_STORIES, MiniAppHintService
from app.services.practice_section_opens import record_practice_open
from app.services.story_series_service import StoryError, StorySeriesService
from tests.test_story_content import demo

ALI, BEK = 1, 2
FIRE = "fire-mountain"
MEDIA = "https://media.test"


def settings(**kwargs):
    return SimpleNamespace(**{"COURSE_STORIES_ENABLED": True, "COURSE_STORIES_ALLOWLIST": "",
                              "COURSE_STORIES_MEDIA_URL": MEDIA + "/", "PRO_OFFER_DOORS": "", "PRO_OFFER_ALLOWLIST": "",
                              **kwargs})


def film(name=FIRE, *, parts=5, levels=("hsk2", "nhsk2"), without=()):
    """The demo part as a series of several parts."""
    series = demo()
    first = series.parts[0]
    first.words = {word: row for word, row in first.words.items() if word not in without}
    series.id, series.hidden, series.levels = name, False, list(levels)
    series.parts = [first.model_copy(update={"n": number, "video": f"{name}/{number}-0123456789ab.mp4",
                                             "light": f"{name}/{number}-ba9876543210.mp4",
                                             "poster": f"{name}/{number}-0123456789ab.webp"}, deep=True)
                    for number in range(1, parts + 1)]
    return series


class StoryRules:
    """The rules; a subclass brings the database."""

    async def seed(self):
        async with self.sessions() as db, db.begin():
            for uid in (ALI, BEK):
                db.add(User(id=uid, telegram_id=1000 + uid, status="free", language="uz", level="hsk2",
                            learning_mode="course", trial_used=True))
            await db.flush()
            for uid in (ALI, BEK):
                db.add(CourseProgress(user_id=uid, level="hsk2", completed_lessons_count=80, current_step="intro",
                                      waiting_for="none", homework_status="none"))
        self.show(film())
        story_interest._kept.clear()  # an engine of the test before can stand at the same address

    def show(self, *series):
        """The published series of this test."""
        change = patch.object(story_content, "published", return_value=tuple(series))
        change.start()
        self.addCleanup(change.stop)

    async def call(self, uid, command, *, surface="telegram", settings_obj=None, **body):
        """One request, through the body the route accepts, as the route runs it."""
        model = {"feed": FeedRequest, "start": StartRequest, "finish": FinishRequest, "seen": SeenRequest,
                 "words": WordsRequest, "ask": AskRequest}[command]
        payload = model.model_validate(body).model_dump()
        if command in ("finish", "seen", "words"):
            payload.pop("language")
        async with self.sessions() as db:
            service = StorySeriesService(db, settings_obj or settings(), surface=surface, session_factory=self.sessions)
            result = await getattr(service, command)(await db.get(User, uid), **payload)
            await db.commit()
        if service.background:
            await service.background()
        return result

    async def refused(self, code, uid, command, *, status=409, **body):
        with self.assertRaises((StoryError, AssistantError)) as caught:
            await self.call(uid, command, **body)
        error = caught.exception
        self.assertEqual((error.code, getattr(error, "status_code", None) or error.status), (code, status))
        return error

    async def watch(self, uid, part, *, answer=None, series=FIRE, **body):
        started = await self.call(uid, "start", series=series, part=part)
        self.assertTrue(started["ok"], started)
        return await self.call(uid, "finish", series=series, part=part, answer=answer, **body)

    async def left(self, uid, part=1, *, series=FIRE, seconds=10, place=None):
        """The learner leaves a video before its end: swiped away, or with ``place`` Lenta was closed in it."""
        return await self.call(uid, "seen", parts=[{"series": series, "part": part, "seconds": seconds,
                                                    **({} if place is None else {"place": place})}])

    async def order(self, uid=ALI):
        """The series of the feed, and behind the bar those that do not come by themselves."""
        cards = (await self.call(uid, "feed"))["series"]
        return [[card["series"] for card in cards if (card["left"] or card["next"] is None) == behind] for behind in (False, True)]

    async def answer_index(self, uid, part, *, right, series=FIRE):
        check = (await self.call(uid, "start", series=series, part=part))["check"]
        meaning = film().parts[0].words[check["word"]].g.uz
        index = check["options"].index(meaning)
        return index if right else (index + 1) % len(check["options"])

    async def yesterday(self, uid):
        """What was watched so far was watched a day before."""
        async with self.sessions() as db, db.begin():
            for row in await db.scalars(select(StoryPartProgress).where(StoryPartProgress.user_id == uid)):
                row.started_at -= timedelta(days=1)
                row.finished_at = row.finished_at and row.finished_at - timedelta(days=1)
                row.day -= timedelta(days=1)

    async def change(self, uid, **values):
        async with self.sessions() as db, db.begin():
            await db.execute(update(User).where(User.id == uid).values(**values))

    async def setting(self, key, value):
        async with self.sessions() as db, db.begin():
            await BotSettingRepository(db).set(key, json.dumps(value))

    async def rows(self, model, *conditions):
        async with self.sessions() as db:
            return list(await db.scalars(select(model).where(*conditions)))

    async def count(self, model):
        async with self.sessions() as db:
            return await db.scalar(select(func.count()).select_from(model))

    # ------------------------------------------------------------ the switch

    async def test_closed_for_everybody_but_the_list_and_never_for_a_blocked_account(self):
        closed = settings(COURSE_STORIES_ENABLED=False, COURSE_STORIES_ALLOWLIST=str(BEK))
        for command, body in (("feed", {}), ("start", dict(series=FIRE, part=1)), ("finish", dict(series=FIRE, part=1)),
                              ("seen", dict(parts=[dict(series=FIRE, part=1, seconds=3)])), ("words", {}), ("ask", dict(series=FIRE, part=1, line=0, id=str(uuid4()), text="?"))):
            await self.refused("stories_closed", ALI, command, status=404, settings_obj=closed, **body)
        self.assertEqual(len((await self.call(BEK, "feed", settings_obj=closed))["series"]), 1)
        await self.change(BEK, status="blocked")
        await self.refused("stories_closed", BEK, "feed", status=404)

    async def test_the_accounts_that_check_a_clip_see_it_hidden_and_of_any_level(self):
        with patch.object(story_content, "published", side_effect=lambda preview=False: (film(),) if preview else ()):
            await self.change(BEK, level="hsk4")
            for body in ({}, {"series": FIRE, "part": 1}):
                self.assertEqual(len((await self.call(BEK, "feed", settings_obj=settings(COURSE_STORIES_ALLOWLIST=str(BEK)), **body))["parts"]), 2)
            self.assertEqual((await self.call(BEK, "feed"))["series"], [])
            await self.refused("story_not_found", BEK, "start", status=404, series=FIRE, part=1)

    async def test_what_the_screen_draws_from(self):
        """The states of the words, the poster of a closed part, what is left, and words outside the dictionary."""
        async with self.sessions() as db, db.begin():
            db.add(CourseWordMastery(user_id=ALI, skill="recognition", zh="今天", box=1, due_on=date(2020, 1, 1)))
        with patch("app.services.story_series_service.taught_words", return_value=[
                (word, 1) for word in film().parts[0].words if word not in ("担心", "不行")] + [("不", 1)]):
            feed = await self.call(ALI, "feed")
        self.assertEqual((feed["new"], feed["due"]), (["不行", "担心"], ["今天"]))  # 行 is not taught yet
        self.assertEqual([(await self.call(ALI, "start", series=FIRE, part=1))["remaining"] for _ in range(2)], [2, None])
        await self.setting(ENTITLEMENT_LIMITS_KEY, {"version": 1, "plans": {"FREE": {
            "story.part": {"limit": 1, "window": "daily"}}}})
        closed = (await self.call(ALI, "feed"))["parts"][1]
        self.assertEqual((closed["video"], closed["poster"]), (None, f"{MEDIA}/{FIRE}/2-0123456789ab.webp"))
        await self.call(ALI, "words", word="热")
        own = await self.call(ALI, "words", word="不行")
        self.assertEqual((own["saved"], list(own["described"])), (["不行", "热"], ["不行"]))
        self.assertEqual(set(own["described"]["不行"]), {"p", "m"})

    async def test_nothing_is_shown_without_a_media_host_or_a_series_of_the_level(self):
        bare = settings(COURSE_STORIES_MEDIA_URL="")
        self.assertEqual((await self.call(ALI, "feed", settings_obj=bare))["series"], [])
        await self.refused("story_not_found", ALI, "start", status=404, settings_obj=bare, series=FIRE, part=1)
        await self.change(ALI, level="hsk4")
        empty = await self.call(ALI, "feed")
        self.assertEqual((empty["ok"], empty["series"], empty["parts"]), (True, [], []))

    # -------------------------------------------------------- one part after another

    async def test_the_feed_opens_where_the_learner_stopped(self):
        first = await self.call(ALI, "feed", language="ru")
        self.assertEqual(first["series"], [{"series": FIRE, "zh": "火焰山", "title": "Огненная гора", "next": 1,
                                            "parts": [1, 2, 3, 4, 5], "done": [], "left": False, "ratio": 1.184, "credit": "HSK AI · own drawing",
                                            "poster": f"{MEDIA}/{FIRE}/1-0123456789ab.webp"}])
        self.assertEqual([(part["part"], part["video"]) for part in first["parts"]],
                         [(number, f"{MEDIA}/{FIRE}/{number}-0123456789ab.mp4") for number in (1, 2)])
        self.assertEqual(first["parts"][0]["lines"][1]["tr"], "Сегодня ещё жарче, чем вчера.")
        ended = await self.watch(ALI, 1)
        self.assertEqual((ended["next"], ended["correct"], ended["right"]), (2, None, None))
        await self.watch(ALI, 2)
        await self.yesterday(ALI)
        back = await self.call(ALI, "feed")
        self.assertEqual((back["series"][0]["next"], back["series"][0]["done"], [part["part"] for part in back["parts"]]),
                         (3, [1, 2], [3, 4]))
        again = await self.call(ALI, "feed", series=FIRE, part=1)  # watching again
        self.assertEqual([part["part"] for part in again["parts"]], [1, 2])

    async def test_parts_go_in_order_and_a_hidden_one_is_passed_by(self):
        await self.refused("story_part_order", ALI, "start", series=FIRE, part=2)
        await self.call(ALI, "start", series=FIRE, part=1)
        await self.refused("story_part_order", ALI, "start", series=FIRE, part=2)
        await self.refused("story_not_started", ALI, "finish", series=FIRE, part=2)
        await self.refused("story_not_found", ALI, "start", status=404, series=FIRE, part=6)
        series = film()
        series.parts[1].hidden = True
        self.show(series)
        self.assertEqual((await self.call(ALI, "finish", series=FIRE, part=1))["next"], 3)
        self.assertTrue((await self.call(ALI, "start", series=FIRE, part=3))["ok"])
        await self.refused("story_not_found", ALI, "start", status=404, series=FIRE, part=2)

    async def test_the_order_of_the_feed(self):
        easy = film("easy-words", without=("比", "更", "别", "可以", "帮", "忙", "担心", "不行"))  # all are known
        self.show(film("watched-all", parts=1), film("in-progress"), film("other-level", levels=("hsk3",)),
                  easy, film("comfortable"), film("with-due-words"))
        with_due = film("with-due-words")
        for series in story_content.published():
            if series.id == "comfortable":
                series.parts[0].words = {word: row for word, row in series.parts[0].words.items() if word != "今天"}
        self.assertEqual(len(with_due.parts[0].words), 25)
        await self.watch(ALI, 1, series="watched-all")
        await self.call(ALI, "start", series="in-progress", part=1)
        await self.left(ALI, series="in-progress", place=10)
        async with self.sessions() as db, db.begin():
            db.add(CourseWordMastery(user_id=ALI, skill="recognition", zh="今天", box=1, due_on=date(2020, 1, 1)))
        feed = await self.call(ALI, "feed")
        self.assertEqual([card["series"] for card in feed["series"]],
                         ["in-progress", "with-due-words", "comfortable", "easy-words", "watched-all"])
        self.assertEqual(feed["series"][-1]["next"], None)
        swiped = await self.call(ALI, "feed", series="easy-words")
        self.assertEqual([swiped["series"][0]["series"], swiped["parts"][0]["series"]], ["easy-words"] * 2)

    async def test_a_level_also_gets_the_series_of_the_level_beside_it(self):
        """The owner, 2026-12-27: HSK 1 also gets the series of HSK 2, HSK 4 those of HSK 3, each in its own course."""
        self.show(film("for-two"), film("for-three", levels=("hsk3", "nhsk3")))
        for level, expected in (("beginner", ["for-two"]), ("hsk1", ["for-two"]), ("hsk2", ["for-two"]),
                                ("hsk3", ["for-three"]), ("hsk4", ["for-three"]), ("hsk4b", ["for-three"]),
                                ("nbeginner", ["for-two"]), ("nhsk1", ["for-two"]), ("nhsk2", ["for-two"]),
                                ("nhsk3", ["for-three"])):
            with self.subTest(level=level):
                await self.change(ALI, level=level)
                feed = await self.call(ALI, "feed")
                self.assertEqual([card["series"] for card in feed["series"]], expected)
                self.assertEqual(len(feed["parts"]), 2)
        # With the same words the series of the level itself goes first; the level above does not get it.
        self.show(film("beside"), film("own", levels=("hsk1", "nhsk1")))
        for level, expected in (("hsk1", ["own", "beside"]), ("hsk2", ["beside"])):
            await self.change(ALI, level=level)
            self.assertEqual([card["series"] for card in (await self.call(ALI, "feed"))["series"]], expected)

    async def test_forty_series_at_most_and_the_size_and_reads_of_a_feed(self):
        self.show(*(film(f"series-{number}") for number in range(45)))
        for number in (1, 2):
            await self.watch(ALI, number, series="series-3")
        reads = []

        def seen(_connection, _cursor, sql, *_rest):
            reads.append(sql)

        event.listen(self.engine.sync_engine, "before_cursor_execute", seen)
        feed = await self.call(ALI, "feed", language="ru")
        event.remove(self.engine.sync_engine, "before_cursor_execute", seen)
        self.assertEqual((len(feed["series"]), len(feed["parts"])), (40, 2))
        # The learner row of the sign-in is one of them; the number does not grow with the series.
        # One of them, what people stay with, is read once in ten minutes for everybody.
        self.assertLessEqual(len([sql for sql in reads if sql.startswith("SELECT")]), 12, reads)
        self.assertLess(len(gzip.compress(json.dumps(feed, ensure_ascii=False).encode())), 40_000)

    # ------------------------------------------------------------ nothing comes back (the owner, 2027-01-02)

    async def test_a_video_that_was_swiped_away_does_not_come_back(self):
        self.show(film("film-a"), film("film-b"), film("film-c"))
        self.assertEqual(await self.order(), [["film-a", "film-b", "film-c"], []])
        await self.call(ALI, "start", series="film-a", part=1)
        self.assertEqual(await self.order(), [["film-b", "film-c"], ["film-a"]], "also when an older app does not tell how it was left")
        await self.left(ALI, series="film-a", seconds=12)
        self.assertEqual(await self.order(), [["film-b", "film-c"], ["film-a"]])
        # It can still be asked for, and watched to its end it is a series in progress like any other.
        self.assertEqual((await self.call(ALI, "feed", series="film-a"))["parts"][0]["part"], 1)
        await self.watch(ALI, 1, series="film-a")
        self.assertEqual(await self.order(), [["film-a", "film-b", "film-c"], []])
        self.assertEqual((await self.call(ALI, "feed"))["parts"][0]["part"], 2)
        self.assertEqual(await self.order(BEK), [["film-a", "film-b", "film-c"], []])

    async def test_a_video_lenta_was_closed_in_goes_on_from_its_second(self):
        self.show(film("film-a"), film("film-b"), film("film-c"))
        await self.call(ALI, "start", series="film-b", part=1)
        await self.left(ALI, series="film-b", seconds=14, place=17)
        feed = await self.call(ALI, "feed")
        self.assertEqual(([card["series"] for card in feed["series"]], [part.get("place") for part in feed["parts"]]),
                         (["film-b", "film-a", "film-c"], [17, None]))
        await self.left(ALI, series="film-b", seconds=3)  # opened once more and closed at once
        self.assertEqual(await self.order(), [["film-a", "film-c"], ["film-b"]])
        self.assertNotIn("place", (await self.call(ALI, "feed", series="film-b"))["parts"][0])

    async def test_a_video_passed_by_waits_behind_the_new_ones_and_is_not_offered_a_third_time(self):
        self.show(film("film-a"), film("film-b"), film("film-c"))
        for _ in range(2):  # the same visit, told twice
            await self.left(ALI, series="film-a", seconds=3)
        self.assertEqual(await self.order(), [["film-b", "film-c", "film-a"], []])
        self.assertEqual(await self.count(StoryPartProgress), 0, "it is no started part and takes nothing of the limit")
        self.assertEqual((await self.call(ALI, "feed"))["limit"]["remaining"], 3)
        async with self.sessions() as db, db.begin():
            view = await db.get(StoryPartView, (ALI, "film-a", 1))
            view.seen_at -= timedelta(days=1)
        await self.left(ALI, series="film-a", seconds=2)
        self.assertEqual(await self.order(), [["film-b", "film-c"], ["film-a"]])
        view, = await self.rows(StoryPartView)
        self.assertEqual((view.passed, view.place, view.share), (2, None, round(300 / film().parts[0].seconds)))

    async def test_the_end_of_a_part_wins_over_what_is_told_late(self):
        await self.watch(ALI, 1)
        await self.left(ALI, 1, seconds=5)
        await self.left(ALI, 1, seconds=5, place=5)
        view, = await self.rows(StoryPartView)
        self.assertEqual((view.share, view.place, view.passed), (100, None, 0))
        self.assertEqual((await self.call(ALI, "feed"))["series"][0]["done"], [1])
        # A part that is hidden by now is passed over, the others are kept.
        await self.call(ALI, "seen", parts=[{"series": "gone", "part": 1, "seconds": 9}, {"series": FIRE, "part": 2, "seconds": 400}])
        self.assertEqual({(row.series, row.part): row.share for row in await self.rows(StoryPartView)}, {(FIRE, 1): 100, (FIRE, 2): 100})

    async def test_scenes_watched_in_an_older_edition_do_not_come_back(self):
        """The films got longer parts under new names on 2026-12-27."""
        editions = {"film": {1: {("short", 1): 0.45, ("short", 2): 0.55}, 2: {("short", 3): 1.0}}}
        self.show(film("film", parts=3), film("new"))
        async with self.sessions() as db, db.begin():
            db.add_all([StoryPartProgress(user_id=ALI, series="short", part=part, platform="telegram", day=date(2026, 12, 26), check_word="热",
                                          started_at=datetime(2026, 12, 26, tzinfo=timezone.utc), finished_at=finished)
                        for part, finished in ((1, datetime(2026, 12, 26, tzinfo=timezone.utc)), (2, None), (3, datetime(2026, 12, 26, tzinfo=timezone.utc)))])
        with patch.object(story_content, "editions", side_effect=lambda name: editions.get(name, {})):
            card = next(card for card in (await self.call(ALI, "feed"))["series"] if card["series"] == "film")
            self.assertEqual((card["done"], card["next"]), ([2], 1), "half of the scenes is not the part")
            async with self.sessions() as db, db.begin():
                (await db.get(StoryPartProgress, (ALI, "short", 2))).finished_at = datetime(2026, 12, 26, tzinfo=timezone.utc)
            feed = await self.call(ALI, "feed")
            self.assertEqual((feed["series"][0]["series"], feed["series"][0]["done"], feed["parts"][0]["part"]), ("film", [1, 2], 3))
            self.assertTrue((await self.call(ALI, "start", series="film", part=3))["ok"], "the parts before it are known")
            # Watching again is free, also when this edition has no record yet and the day's parts are spent.
            for part in (1, 2):
                await self.call(ALI, "start", series="new", part=part)
                await self.call(ALI, "finish", series="new", part=part)
            again = await self.call(ALI, "feed", series="film", part=1)
            self.assertEqual((again["limit"]["remaining"], [part["video"] is None for part in again["parts"]]), (0, [False, False]))
            self.assertEqual((await self.call(ALI, "start", series="film", part=1))["remaining"], None)
            self.assertTrue((await self.call(ALI, "finish", series="film", part=1, answer=0))["ok"])
            async with self.sessions() as db:
                row = await db.get(StoryPartProgress, (ALI, "film", 1))
                self.assertEqual((row.day, row.correct is None, (await db.get(StoryPartView, (ALI, "film", 1))).share), (date(2026, 12, 26), False, 100))

    # ------------------------------------------------------------ what people stay with

    async def voices(self, **shares):
        """Learners who watched so many per cent of a series, one after another."""
        async with self.sessions() as db, db.begin():
            people = max(len(found) for found in shares.values())
            known = set(await db.scalars(select(User.id)))
            db.add_all([User(id=uid, telegram_id=5000 + uid, status="free", language="uz", level="hsk2", learning_mode="course")
                        for uid in range(100, 100 + people) if uid not in known])
            await db.flush()
            db.add_all([StoryPartView(user_id=100 + n, series=series, part=1, share=share, passed=0)
                        for series, found in shares.items() for n, share in enumerate(found)])
        story_interest._kept.clear()

    async def test_the_series_people_stay_with_come_first_and_the_boring_ones_last(self):
        self.show(*(film(name) for name in ("bad", "good", "new-one", "new-two", "ok", "so-so")))
        await self.voices(good=[100] * 9, ok=[90] * 9, bad=[5] * 9, **{"so-so": [50] * 9, "new-one": [10] * 2})
        self.assertEqual((await self.order())[0], ["good", "ok", "new-two", "so-so", "new-one", "bad"])
        # The learner's own level goes before every interest.
        self.show(film("good"), film("own", levels=("hsk1", "nhsk1")))
        await self.change(ALI, level="hsk1")
        self.assertEqual((await self.order())[0], ["own", "good"])

    async def test_one_learner_is_one_voice_and_a_checking_account_is_none(self):
        await self.watch(ALI, 1)
        await self.call(ALI, "start", series=FIRE, part=2)
        await self.call(BEK, "start", series=FIRE, part=1)
        async with self.sessions() as db:
            found = await story_interest.read(db, settings())
            self.assertEqual((found.of(FIRE).voices, found.of(FIRE).share, found.average), (2, 0.25, 0.25))
            self.assertEqual((found.of("unknown").voices, found.of("unknown").score), (0, 0.25))
            alone = await story_interest.read(db, settings(COURSE_STORIES_ALLOWLIST=f"{BEK}, 77"))
            self.assertEqual((alone.of(FIRE).voices, alone.of(FIRE).share), (1, 0.5))

    async def test_the_numbers_are_read_once_for_many_feeds(self):
        with patch.object(story_interest, "read", wraps=story_interest.read) as read:
            for uid in (ALI, BEK, ALI):
                await self.call(uid, "feed")
            self.assertEqual(read.await_count, 1)
            with patch.object(story_interest, "REMEMBERED", -1):
                await self.call(ALI, "feed")
            self.assertEqual(read.await_count, 2)

    async def test_a_boring_series_leaves_only_a_full_level(self):
        self.show(*(film(name) for name in ("bad", "good", "worse", "young")))
        await self.voices(good=[100] * 12, bad=[20] * 12, worse=[5] * 12, young=[0] * 9)
        await self.call(BEK, "start", series="worse", part=1)
        self.assertIn("worse", (await self.order())[0])
        for many, gone in ((3, {"worse"}), (2, {"worse", "bad"}), (1, {"worse", "bad"})):
            with patch.object(story_interest, "MANY", many):
                story_interest._kept.clear()
                self.assertEqual(set((await self.order())[0]), {"bad", "good", "worse", "young"} - gone, many)
        with patch.object(story_interest, "MANY", 3):
            self.assertEqual((await self.order(BEK))[1], ["worse"], "who has begun it keeps it")
            kept = [film(name) for name in ("bad", "good", "worse", "young")]
            kept[2].keep = True
            self.show(*kept)
            self.assertEqual(set((await self.order())[0]), {"good", "worse", "young"}, "the owner can keep one")

    # ------------------------------------------------------------ the daily limit

    async def test_three_new_parts_a_day_and_what_was_started_stays_open(self):
        for number in (1, 2, 3):
            await self.watch(ALI, number)
        refused = await self.call(ALI, "start", series=FIRE, part=4)
        self.assertEqual((refused["ok"], refused["error"], refused["limit"], refused["remaining"], "offer" in refused),
                         (False, "free_feature_limit_reached", 3, 0, False))
        self.assertTrue(refused["reset_at"])
        self.assertEqual(len(await self.rows(StoryPartProgress)), 3)
        self.assertEqual((await self.call(ALI, "feed"))["limit"]["error"], "free_feature_limit_reached")
        await self.call(ALI, "start", series=FIRE, part=4)
        hits = await self.rows(ConversionFunnelEvent, ConversionFunnelEvent.event_name == "limit_hit")
        self.assertEqual([row.source.split(":")[0] for row in hits], ["story.part"])  # once a day
        feed = await self.call(ALI, "feed")
        self.assertEqual([(part["part"], part["video"]) for part in feed["parts"]], [(4, None), (5, None)])
        self.assertTrue(all(part["video"] for part in (await self.call(ALI, "feed", series=FIRE, part=1))["parts"]))
        self.assertTrue((await self.call(ALI, "start", series=FIRE, part=2))["ok"])
        self.assertTrue((await self.call(BEK, "start", series=FIRE, part=1))["ok"])
        await self.yesterday(ALI)
        self.assertTrue((await self.call(ALI, "start", series=FIRE, part=4))["ok"])

    async def test_the_part_that_reaches_the_limit_is_finished_and_answered(self):
        for number in (1, 2):
            await self.watch(ALI, number)
        self.assertEqual((await self.watch(ALI, 3, answer=await self.answer_index(ALI, 3, right=True)))["correct"], True)

    async def test_the_last_free_part_brings_the_refusal_of_the_next_one(self):
        self.assertNotIn("limit", await self.call(ALI, "start", series=FIRE, part=1))
        await self.call(ALI, "finish", series=FIRE, part=1, answer=0)
        await self.watch(ALI, 2)
        door = settings(PRO_OFFER_DOORS="story_part")
        last = await self.call(ALI, "start", series=FIRE, part=3, settings_obj=door)
        self.assertEqual((last["ok"], last["remaining"]), (True, 0))
        self.assertEqual(await self.rows(ConversionFunnelEvent, ConversionFunnelEvent.event_name == "limit_hit"), [])  # not asked yet
        await self.call(ALI, "finish", series=FIRE, part=3, answer=0)
        refused = await self.call(ALI, "start", series=FIRE, part=4, settings_obj=door)
        self.assertEqual({**last["limit"], "recorded": None}, {**refused, "recorded": None})
        self.assertEqual(refused["offer"]["door"], "story_part")
        self.assertEqual((await self.call(ALI, "feed", settings_obj=door))["limit"]["offer"], refused["offer"])
        self.assertNotIn("limit", await self.call(ALI, "start", series=FIRE, part=3, settings_obj=door))

    async def test_a_feed_shows_only_as_many_new_videos_as_are_left(self):
        for number in (1, 2):
            await self.watch(ALI, number)
        feed = await self.call(ALI, "feed")
        self.assertEqual((feed["limit"]["remaining"], [bool(part["video"]) for part in feed["parts"]]), (1, [True, False]))

    async def test_the_limit_of_every_access(self):
        now = datetime.now(timezone.utc)
        later, earlier = now + timedelta(days=3), now - timedelta(days=3)
        trial = dict(status="trial", trial_used=True, pro_trial_started_at=now - timedelta(days=1), pro_trial_ends_at=later)
        pro = dict(status="active", payment_status="approved", end_date=later, pro_trial_ends_at=None)
        for name, values, limit in (("trial", trial, 10), ("pro", pro, None), ("expired", {**pro, "end_date": earlier}, 3)):
            with self.subTest(name):
                await self.change(ALI, **values)
                self.assertEqual((await self.call(ALI, "feed"))["limit"]["limit"], limit)

    async def test_the_owners_number_and_free_for_a_while(self):
        await self.setting(ENTITLEMENT_LIMITS_KEY, {"version": 1, "plans": {"FREE": {
            "practice.*": {"limit": 1, "window": "daily"}}}})
        self.assertEqual((await self.call(ALI, "feed"))["limit"]["limit"], 3)  # saved before Lenta existed
        await self.setting(ENTITLEMENT_LIMITS_KEY, {"version": 1, "plans": {"FREE": {
            "story.part": {"limit": 1, "window": "daily"}}}})
        await self.watch(ALI, 1)
        self.assertFalse((await self.call(ALI, "start", series=FIRE, part=2))["ok"])
        await self.setting(COURSE_ACCESS_POLICY_KEY, {"mode": "free_until", "free_until": (
            datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})
        self.assertTrue((await self.call(ALI, "start", series=FIRE, part=2))["ok"])
        self.assertIsNone((await self.call(ALI, "feed"))["limit"]["limit"])

    async def test_the_offer_at_the_limit(self):
        await self.setting(ENTITLEMENT_LIMITS_KEY, {"version": 1, "plans": {"FREE": {
            "story.part": {"limit": 0, "window": "daily"}}}})
        self.assertEqual((await self.call(ALI, "start", series=FIRE, part=1))["error"], "free_feature_limit_reached")
        await self.setting(ENTITLEMENT_LIMITS_KEY, {"version": 1, "plans": {"FREE": {
            "story.part": {"limit": 1, "window": "daily"}}}})
        await self.watch(ALI, 1)
        door = settings(PRO_OFFER_DOORS="story_part")

        async def asked(settings_obj=door, **body):
            return await self.call(ALI, "start", series=FIRE, part=2, settings_obj=settings_obj, **body)

        self.assertNotIn("offer", await asked(settings()))  # closed until the owner opens it
        offer = (await asked())["offer"]
        self.assertEqual((offer["door"], offer["offer"], offer["free_path"], offer["back_to"], "video" in offer),
                         ("story_part", "price", "wait", "stories", False))
        await self.change(ALI, trial_used=False)
        with patch("app.services.pro_offer.trial_unused", AsyncMock(return_value=True)):
            self.assertEqual((await asked(surface="iphone_pwa"))["offer"]["offer"], "trial")
        self.assertIn("offer", await asked(surface="android", channel="direct"))
        for body in ({"channel": "play"}, {}):  # a build that names no channel is Google Play
            play = await asked(surface="android", **body)
            self.assertNotIn("offer", play)
            self.assertFalse(play["paywall"]["checkout_allowed"])

    # ------------------------------------------------------------ what a part teaches

    async def test_the_first_answer_is_the_only_one_that_counts(self):
        wrong = await self.answer_index(ALI, 1, right=False)
        right = await self.answer_index(ALI, 1, right=True)
        for _ in range(2):  # sent again after a lost answer
            self.assertEqual(await self.call(ALI, "finish", series=FIRE, part=1, answer=wrong),
                             {"ok": True, "correct": False, "right": right, "next": 2})
        self.assertTrue((await self.call(ALI, "finish", series=FIRE, part=1, answer=right))["correct"])
        self.assertTrue((await self.call(ALI, "start", series=FIRE, part=1))["answered"])
        self.assertEqual([row.correct for row in await self.rows(StoryPartProgress)], [False])
        word, = await self.rows(CourseWordMastery)
        self.assertEqual((word.zh, word.skill, word.box, word.wrong_count, word.correct_count), ("热", "recognition", 0, 1, 0))
        evidence, = await self.rows(CourseWordReviewDaily)
        self.assertEqual((evidence.source, evidence.timing, evidence.wrong_count), ("story", "new", 1))

    async def test_a_right_answer_moves_a_due_word_and_not_an_early_one(self):
        today = local_today(0)
        async with self.sessions() as db, db.begin():
            db.add_all([CourseWordMastery(user_id=uid, skill="recognition", zh="热", box=1, due_on=due)
                        for uid, due in ((ALI, today), (BEK, today + timedelta(days=2)))])
        for uid in (ALI, BEK):
            await self.watch(uid, 1, answer=await self.answer_index(uid, 1, right=True))
        self.assertEqual({row.user_id: (row.box, row.due_on) for row in await self.rows(CourseWordMastery)},
                         {ALI: (2, today + timedelta(days=3)), BEK: (1, today + timedelta(days=2))})

    async def test_hsk30_words_count_in_their_own_course(self):
        await self.change(ALI, level="nhsk2")
        await self.watch(ALI, 1, answer=await self.answer_index(ALI, 1, right=True))
        self.assertEqual([(row.zh, row.box) for row in await self.rows(CourseWordMastery)], [("热", 1)])

    async def test_looking_saving_and_an_unanswered_end_move_nothing(self):
        await self.watch(ALI, 1, lookups={"热": 5, "学校": 3})
        await self.call(ALI, "words", word="热")
        for model in (CourseWordMastery, CourseMistake, CourseXpEvent, CourseWordReviewDaily, CourseMiniAppEvent):
            self.assertEqual(await self.count(model), 0, model)
        self.assertEqual([(row.word, row.lookups) for row in await self.rows(UserWord)], [("热", 5)])  # not 学校
        await self.call(ALI, "finish", series=FIRE, part=1, lookups={"热": 9})  # the end sent again
        self.assertEqual([(row.word, row.lookups) for row in await self.rows(UserWord)], [("热", 5)])
        # The check stays open: a later answer is still the first one.
        await self.call(ALI, "finish", series=FIRE, part=1, lookups={"热": 9}, answer=await self.answer_index(ALI, 1, right=True))
        self.assertEqual([row.correct for row in await self.rows(StoryPartProgress)], [True])

    async def test_a_word_looked_up_three_times_is_asked_later(self):
        await self.watch(ALI, 1, lookups={"担心": 2, "太": 9})
        self.assertEqual((await self.call(ALI, "start", series=FIRE, part=2))["check"]["word"], "热")
        await self.call(ALI, "finish", series=FIRE, part=2, lookups={"担心": 1})
        self.assertEqual((await self.call(ALI, "start", series=FIRE, part=3))["check"]["word"], "担心")
        # The question of a started part does not change under the learner.
        self.assertEqual((await self.call(ALI, "start", series=FIRE, part=2))["check"]["word"], "热")
        await self.call(ALI, "finish", series=FIRE, part=3, answer=await self.answer_index(ALI, 3, right=True))
        await self.yesterday(ALI)
        self.assertEqual((await self.call(ALI, "start", series=FIRE, part=4))["check"]["word"], "热")

    async def test_the_answers_are_mixed_but_the_same_at_every_request(self):
        orders = set()
        for uid in (ALI, BEK):
            first = (await self.call(uid, "start", series=FIRE, part=1))["check"]
            self.assertEqual((await self.call(uid, "start", surface="android", series=FIRE, part=1))["check"], first)
            self.assertEqual(sorted(first["options"]), ["issiq", "kecha", "xavotir"])
            self.assertEqual((first["word"], first["options"][first["right"]]), ("热", "issiq"), "judged at once on the client")
            orders.add(tuple(first["options"]))
            await self.call(uid, "finish", series=FIRE, part=1)
            orders.add(tuple((await self.call(uid, "start", series=FIRE, part=2))["check"]["options"]))
        self.assertGreater(len(orders), 1)

    async def test_a_changed_text_keeps_a_started_part_answerable(self):
        await self.call(ALI, "start", series=FIRE, part=1)
        series = film()
        series.parts[0].check = ["昨天", "担心", "帮"]
        self.show(series)
        check = (await self.call(ALI, "start", series=FIRE, part=1))["check"]
        self.assertEqual(check["word"], "昨天")
        done = await self.call(ALI, "finish", series=FIRE, part=1, answer=check["options"].index("kecha"))
        self.assertTrue(done["correct"])

    # ------------------------------------------------------------ saved words

    async def test_saved_words_belong_to_the_account(self):
        self.assertEqual((await self.call(ALI, "words"))["saved"], [])
        for word in ("热", "不行", "学校"):  # a story's own word and any word of the dictionary
            last = await self.call(ALI, "words", surface="android", word=word)
        self.assertEqual(last["saved"], ["学校", "不行", "热"])
        self.assertEqual((await self.call(ALI, "words", surface="iphone_pwa", word="学校"))["saved"], last["saved"])
        self.assertEqual((await self.call(BEK, "words"))["saved"], [])
        self.assertEqual((await self.call(ALI, "feed"))["saved"], ["不行", "热"])
        self.assertEqual((await self.call(ALI, "words", word="不行", saved=False))["saved"], ["学校", "热"])
        await self.call(ALI, "words", word="你", saved=False)  # was never saved
        self.assertEqual(len(await self.rows(UserWord)), 3)
        await self.refused("story_word_unknown", ALI, "words", status=422, word="<b>")

    async def test_the_limit_of_saved_words_is_said(self):
        with patch("app.services.story_series_service.MAX_SAVED", 2):
            for word in ("热", "学校"):
                await self.call(ALI, "words", word=word)
            await self.refused("saved_words_full", ALI, "words", word="你")
            await self.call(ALI, "words", word="热")  # saved already
            await self.call(ALI, "words", word="热", saved=False)
            self.assertEqual((await self.call(ALI, "words", word="你"))["saved"], ["你", "学校"])

    async def test_a_deleted_account_leaves_no_row(self):
        for uid in (ALI, BEK):
            await self.watch(uid, 1, lookups={"热": 1})
            await self.call(uid, "words", word="学校")
        async with self.sessions() as db:
            await UserRepository(db).delete_by_user_id(ALI)
            await db.commit()
        for model in (StoryPartProgress, StoryPartView, UserWord):
            self.assertEqual({row.user_id for row in await self.rows(model)}, {BEK})

    # ------------------------------------------------------------ a typed question

    def ai(self, *answers):
        """The AI provider; every other step is the real one."""
        replies = [SimpleNamespace(content=json.dumps({"text": one, "actions": []})) if isinstance(one, str) else one
                   for one in answers]
        change = patch("app.services.assistant_service.AIService")
        service = change.start()
        self.addCleanup(change.stop)
        service.return_value._language_name.return_value = "Uzbek"
        service.return_value.complete_messages_with_usage = AsyncMock(side_effect=replies)
        usage = patch("app.services.assistant_service.AssistantService.record_usage", AsyncMock())
        usage.start()
        self.addCleanup(usage.stop)
        return service.return_value.complete_messages_with_usage

    async def ask(self, uid=ALI, id=None, **body):
        return await self.call(uid, "ask", id=id or str(uuid4()),
                               **{"series": FIRE, "part": 1, "line": 1, "text": "Nega 更?", **body})

    async def test_a_question_is_answered_once_with_the_line_it_is_about(self):
        ai = self.ai("更 — yanada.", "Ha.")
        await self.call(ALI, "start", series=FIRE, part=1)
        one = str(uuid4())
        self.assertEqual((await self.ask(id=one, word="更"))["status"], "processing")
        for _ in range(2):
            self.assertEqual(await self.ask(id=one, word="更"),
                             {"ok": True, "status": "completed", "error": None, "text": "更 — yanada."})
        self.assertEqual(ai.await_count, 1)
        told = json.loads(json.loads(ai.await_args.kwargs["messages"][-1]["content"])["current_screen"]["details"])
        self.assertEqual((told["current_line"], told["word"][:2], len(told["lines_so_far"])), ("今天比昨天更热。", ["更", "gèng"], 2))
        await self.ask(text="Yana misol?")  # the next question knows the first
        self.assertEqual([one["role"] for one in ai.await_args.kwargs["messages"]], ["system", "user", "assistant", "user"])
        self.assertEqual([row.title for row in await self.rows(AssistantConversation)], ["Olovli tog‘ · 1"])
        self.assertEqual(await self.count(CourseWordMastery), 0)

    async def test_only_a_started_part_and_only_the_learners_own_question(self):
        ai = self.ai("Javob.", "Boshqa javob.")
        await self.refused("story_not_started", ALI, "ask", id=str(uuid4()), series=FIRE, part=1, line=0, text="?")
        for uid in (ALI, BEK):
            await self.call(uid, "start", series=FIRE, part=1)
        one = str(uuid4())
        await self.ask(id=one)
        other = await self.ask(BEK, id=one)  # the same id on another account is another question
        self.assertEqual((other["status"], ai.await_count), ("processing", 2))
        for body in ({"line": 7}, {"word": "学校"}):
            await self.refused("story_not_found", ALI, "ask", status=404, id=str(uuid4()),
                               **{"series": FIRE, "part": 1, "line": 0, "text": "?", **body})
        await self.refused("assistant_request_conflict", ALI, "ask", id=one, series=FIRE, part=1, line=0, text="Boshqa savol")

    async def test_the_ai_limit_of_the_account_holds_and_ready_answers_do_not_need_it(self):
        self.ai("Javob.")
        await self.call(ALI, "start", series=FIRE, part=1)
        async with self.sessions() as db, db.begin():
            db.add_all([Message(user_id=ALI, role="user", content="?", content_type="text") for _ in range(5)])
        error = await self.refused("free_feature_limit_reached", ALI, "ask", status=403,
                                   id=str(uuid4()), series=FIRE, part=1, line=0, text="?")
        self.assertEqual((error.details["action"], error.details["limit"]), ("ai.text", 5))
        self.assertEqual(await self.count(AssistantRequest), 0)
        self.assertTrue((await self.call(ALI, "feed"))["parts"][0]["lines"][0]["ask"])

    async def test_a_failed_answer_is_said_and_can_be_asked_again(self):
        self.ai(RuntimeError("provider text"), "Javob.")
        await self.call(ALI, "start", series=FIRE, part=1)
        one = str(uuid4())
        with self.assertLogs("app.services.assistant_service", "WARNING") as logs:
            await self.ask(id=one)
        self.assertNotIn("provider text", " ".join(logs.output))
        self.assertEqual(await self.ask(id=one),
                         {"ok": True, "status": "failed", "error": "assistant_unavailable", "text": None})
        two = str(uuid4())
        await self.ask(id=two)
        self.assertEqual((await self.ask(id=two))["text"], "Javob.")


    # ------------------------------------------------------------ the window «new section»

    async def window(self, uid, *, now=None, **changes):
        async with self.sessions() as db:
            hints = await MiniAppHintService(db).hints_for(await db.get(User, uid), now=now, settings_obj=settings(**changes))
        return next((hint for hint in hints if hint["key"] == CHANGE_HINT_STORIES), None)

    async def close(self, uid, client="course_v3"):
        async with self.sessions() as db:
            self.assertTrue(await MiniAppHintService(db).dismiss(await db.get(User, uid), CHANGE_HINT_STORIES, client=client))
            await db.commit()

    async def joined(self, uid, **ago):
        await self.change(uid, created_at=datetime.now(timezone.utc) - timedelta(**ago))

    async def test_lenta_is_shown_once_as_a_new_section(self):
        self.assertIsNone(await self.window(ALI))  # the first day belongs to the first lesson
        await self.joined(ALI, days=2)
        shown = await self.window(ALI)
        self.assertEqual((shown["section"], shown["title"], shown["action"], shown["image"]),
                         ("stories", "Yangi bo‘lim: Lenta", "Sinab ko‘rish", f"{MEDIA}/{FIRE}/1-0123456789ab.webp"))
        for language, title, action in (("ru", "Новый раздел: Лента", "Попробовать"), ("tj", "Бахши нав: Лента", "Санҷида дидан")):
            await self.change(ALI, language=language)
            shown = await self.window(ALI)
            self.assertEqual((shown["title"], shown["action"]), (title, action))
        await self.close(ALI)
        # Once for the account, on every device and for good.
        self.assertIsNone(await self.window(ALI, now=datetime.now(timezone.utc) + timedelta(days=400)))

    async def test_nobody_is_called_to_a_lenta_that_is_closed_empty_or_known(self):
        for uid in (ALI, BEK):
            await self.joined(uid, days=2)
        self.assertIsNone(await self.window(ALI, COURSE_STORIES_ENABLED=False))
        self.assertIsNone(await self.window(ALI, COURSE_STORIES_MEDIA_URL=""))
        await self.change(ALI, level="hsk4")  # no series for this level
        self.assertIsNone(await self.window(ALI))
        await self.change(ALI, level="hsk2")
        await self.call(ALI, "start", series=FIRE, part=1)  # found it without the window
        self.assertIsNone(await self.window(ALI))
        # An account on the list checks the window before everybody, although it has watched.
        self.assertIsNotNone(await self.window(ALI, COURSE_STORIES_ENABLED=False, COURSE_STORIES_ALLOWLIST=str(ALI)))
        self.assertIsNone(await self.window(BEK, COURSE_STORIES_ENABLED=False, COURSE_STORIES_ALLOWLIST=str(ALI)))
        await self.change(BEK, status="blocked")
        self.assertIsNone(await self.window(BEK))

    # ------------------------------------------------------------ the owner's numbers

    async def test_admin_sees_how_many_the_window_brought(self):
        await self.watch(ALI, 1)
        self.assertEqual((await self.admin())[0]["window"], {"seen": 0, "opened": 0, "percent": None})
        await self.close(ALI)
        await self.close(BEK, client="android")
        async with self.sessions() as db, db.begin():
            for uid, client, entry in ((ALI, "telegram", "course"), (BEK, "android", "tab")):
                await record_practice_open(db, user=await db.get(User, uid), client=client, section="stories",
                                           entry=entry, opening_id=uuid4().hex)
        self.assertEqual((await self.admin())[0]["window"], {"seen": 2, "opened": 1, "percent": 50.0})
        self.assertEqual((await self.admin("telegram"))[0]["window"], {"seen": 1, "opened": 1, "percent": 100.0})

    async def test_admin_sees_what_learners_say_about_lenta(self):
        await self.watch(ALI, 1)
        self.assertEqual((await self.admin())[0]["feedback"], {"learners": 0, "liked": [], "disliked": []})
        now = datetime.now(timezone.utc)
        async with self.sessions() as db, db.begin():
            for uid, client, liked, disliked, topic in (
                    (ALI, "telegram_bot", "stories_story", "stories_fast", "stories"), (BEK, "android", "stories_story", "stories_none", "stories"),
                    (ALI, "telegram_bot", "course", "price", None)):  # the ordinary answer stays in its own numbers
                db.add(BotFeedback(user_id=uid, language="uz", topic=topic, status="completed", liked_code=liked,
                                   disliked_code=disliked, submitted_platform=client, completed_at=now))
            db.add(BotFeedback(user_id=3, language="uz", topic="stories", status="pending", liked_code="stories_text"))
        self.assertEqual((await self.admin())[0]["feedback"], {
            "learners": 2, "liked": [{"code": "story", "learners": 2}],
            "disliked": [{"code": "fast", "learners": 1}, {"code": "none", "learners": 1}]})
        self.assertEqual((await self.admin("telegram"))[0]["feedback"]["disliked"], [{"code": "fast", "learners": 1}])
        async with self.sessions() as db:
            found = await feedback_analytics(db, FeedbackAnalyticsRequest(source="bot"), now=now + timedelta(minutes=1))
        self.assertEqual(found["sources"][0]["categories"], [{"category": "price", "count": 1}])

    async def test_admin_sees_which_series_hold_people(self):
        self.show(*(film(name) for name in ("bad", "good", "nobody", "so-so", "young")))
        await self.voices(good=[100] * 12, bad=[5] * 12, young=[100] * 2, **{"so-so": [50] * 12})
        await self.watch(ALI, 1, series="good")

        async def shown():
            async with self.sessions() as db:
                view = await section_projection(db, AnalyticsRequest(section="course", period="weekly", platform="overall"), section="course")
            return [(row["title"], row["learners"], row["watched_percent"], row["state"]) for row in view["metrics"]["stories_interest"]]

        rows = [("good", 13, 100.0, "good"), ("so-so", 12, 50.0, "fair"), ("bad", 12, 5.0, "dull"), ("young", 2, 100.0, "new"), ("nobody", 0, None, "new")]
        self.assertEqual(await shown(), rows)
        with patch.object(story_interest, "MANY", 4):
            self.assertEqual(await shown(), [(*row[:3], "out") if row[0] == "bad" else row for row in rows])

    async def test_admin_compares_equal_days_before_and_after_the_opening(self):
        now = datetime(2027, 1, 20, 9, tzinfo=timezone.utc)

        async def look(moment=now):
            async with self.sessions() as db:
                return await new_look_metrics(db, now=moment)

        async def open_(at, **changes):
            async with self.sessions() as db, db.begin():
                await course_training_hub.remember_opening(db, settings(**changes), now=at)

        await open_(now, COURSE_STORIES_ENABLED=False)
        self.assertIsNone(await look())  # not opened for everybody
        opened = datetime(2027, 1, 8, 15, tzinfo=timezone.utc)
        await open_(opened)
        await open_(now)  # a later start does not move the day
        first = await look(opened + timedelta(days=1))
        self.assertEqual((first["opened_at"], first["days"], first["after"]), (opened.isoformat(), 0, None))

        def used(uid, day, name, **more):
            return CourseMiniAppEvent(user_id=uid, event_name=name, source="course_v3", dedupe_key=uuid4().hex,
                                      created_at=datetime(2027, 1, day, 12, tzinfo=timezone.utc), **more)
        async with self.sessions() as db, db.begin():
            db.add_all([used(ALI, 1, "miniapp_opened"), used(ALI, 2, "lesson_completed", level="hsk2", lesson_order=1),
                        used(BEK, 7, "miniapp_opened"),
                        used(ALI, 8, "lesson_completed", level="hsk2", lesson_order=2),  # the day of the change is on neither side
                        used(ALI, 12, "miniapp_opened"),  # older than one whole week of the eleven days
                        used(ALI, 13, "lesson_completed", level="hsk2", lesson_order=3), used(ALI, 13, "lesson_completed", level="hsk2", lesson_order=3),
                        used(ALI, 14, "lesson_completed", level="hsk2", lesson_order=4), used(ALI, 14, "training_started"),
                        used(ALI, 19, "miniapp_opened"), used(BEK, 20, "miniapp_opened")])  # today is not over
            db.add_all([CourseMiniAppEvent(user_id=uid, event_name="practice_section_opened", source="practice_telegram", dedupe_key=uuid4().hex,
                                           payload_json='{"section":"stories","entry":"tab"}', created_at=datetime(2027, 1, day, 12, tzinfo=timezone.utc))
                        for uid, day in ((ALI, 13), (ALI, 14), (BEK, 14))])  # Bek is not an active learner of that week: a share stays under 100 %
        found = await look()
        self.assertEqual(found["days"], 7)
        self.assertEqual({key: found["before"][key] for key in ("learners", "per_day", "days_each", "lesson_percent", "lessons_each", "practice_percent")},
                         {"learners": 2, "per_day": 0.4, "days_each": 1.5, "lesson_percent": 50.0, "lessons_each": 0.5, "practice_percent": 0.0})
        self.assertEqual({key: found["after"][key] for key in ("learners", "per_day", "days_each", "lesson_percent", "lessons_each", "practice_percent", "buyer_percent")},
                         {"learners": 1, "per_day": 0.4, "days_each": 3.0, "lesson_percent": 100.0, "lessons_each": 2.0, "practice_percent": 100.0, "buyer_percent": 0.0})
        self.assertEqual(found["sections"], [{"key": "hub", "learners": 0, "percent": 0.0, "returned_percent": None},
                                             {"key": "stories", "learners": 1, "percent": 100.0, "returned_percent": 100.0}])
        self.assertEqual((await look(opened + timedelta(days=300)))["days"], 28)

    async def admin(self, platform="overall", days=30):
        async with self.sessions() as db:
            view = await section_projection(db, AnalyticsRequest(
                section="course", period={7: "weekly", 30: "monthly", None: "all_time"}[days], platform=platform), section="course")
        return view["metrics"].get("stories"), view["metric_states"]["stories"]

    async def test_admin_sees_who_finishes_continues_and_comes_back(self):
        self.assertEqual(await self.admin(), (None, {"state": "unavailable", "reason": "no_data"}))
        await self.watch(ALI, 1, answer=await self.answer_index(ALI, 1, right=False))
        await self.call(BEK, "start", surface="android", series=FIRE, part=1)
        for _ in range(3):
            await self.yesterday(ALI)
        today, state = await self.admin()
        self.assertEqual(state, {"state": "available", "reason": None})
        self.assertEqual((today["learners"], today["started"], today["finish_percent"], today["right_percent"]), (2, 2, 50.0, 0.0))
        self.assertEqual(today["first_part"], {"started": 2, "finished": 1, "percent": 50.0, "continued": 0, "continue_percent": 0.0})
        self.assertEqual(today["next_day"], {"eligible": 1, "returned": 0, "percent": 0.0})  # Bek's day is not over
        await self.watch(ALI, 2, answer=await self.answer_index(ALI, 2, right=True))
        async with self.sessions() as db, db.begin():
            row = await db.get(StoryPartProgress, (ALI, FIRE, 2))
            row.day, row.started_at = row.day - timedelta(days=1), row.started_at - timedelta(days=1)
        # Back after two days is not back on the next day.
        self.assertEqual((await self.admin())[0]["next_day"], {"eligible": 1, "returned": 0, "percent": 0.0})
        async with self.sessions() as db, db.begin():
            row = await db.get(StoryPartProgress, (ALI, FIRE, 2))
            row.day, row.started_at = row.day - timedelta(days=1), row.started_at - timedelta(days=1)
        later, _ = await self.admin()
        self.assertEqual((later["next_day"]["percent"], later["first_part"]["continue_percent"], later["right_percent"]),
                         (100.0, 100.0, 50.0))
        self.assertEqual([(row["key"], row["started"]) for row in later["by_platform"]], [("telegram", 2), ("android", 1)])
        self.assertEqual(later["by_series"], [{"title": "火焰山", "started": 2, "finish_percent": 50.0, "continue_percent": 100.0}])
        self.assertEqual((await self.admin("android"))[0]["started"], 1)
        self.assertEqual((await self.admin("iphone_pwa")), (None, {"state": "unavailable", "reason": "no_data"}))
        async with self.sessions() as db, db.begin():  # long ago: outside the week, inside all time
            await db.execute(update(StoryPartProgress).values(
                started_at=datetime(2026, 1, 5, tzinfo=timezone.utc), day=date(2026, 1, 5)))
        self.assertEqual((await self.admin(days=7))[0]["started"], 0)
        self.assertEqual((await self.admin(days=None))[0]["started"], 3)
        # A clip of one part has nothing after it: watching it does not lower the share of those who went on.
        self.show(film(), film("whole-clip", parts=1))
        await self.watch(BEK, 1, series="whole-clip")
        clip, _ = await self.admin(days=None)
        self.assertEqual((clip["first_part"]["finished"], clip["first_part"]["continue_percent"]), (2, 100.0))
        self.assertEqual({row["title"]: row["continue_percent"] for row in clip["by_series"]}, {"火焰山": 100.0, "whole-clip": None})


class StoryRulesTests(StoryRules, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        await self.seed()

    async def asyncTearDown(self):
        await self.engine.dispose()


if __name__ == "__main__":
    unittest.main()
