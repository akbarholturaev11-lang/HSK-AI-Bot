"""Lenta: which video comes next, who may start it, and what its end tells the word schedule.

Plan: ``openspec/changes/story-series-training-hub``. Content is in ``story_content``.
Watching, looking a word up and saving it move nothing in the course: only the
first answer of a part's check reaches ``course_word_mastery``. There is no XP
and no streak here.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from random import Random
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import func, select
from starlette.background import BackgroundTask

from app.db.models.assistant import AssistantConversation
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.story_series import StoryPartProgress, StoryPartView, UserWord
from app.db.models.user import User
from app.services import course_training_hub, pro_offer, story_content, story_interest
from app.services.assistant_service import AssistantInput, AssistantService, ScreenContext, process_request
from app.services.course_access_policy_service import CourseAccessPolicyService
from app.services.course_v3_word_index import normalize_level, taught_words
from app.services.course_word_mastery_service import CourseWordMasteryService, local_today
from app.services.entitlements import actions as A
from app.services.entitlements.engine import EntitlementEngine
from app.services.story_content import LANGUAGES, OPTIONS, Part, Series

SHOWN_SERIES = 40
SHOWN_PARTS = 2
COMFORTABLE = (0.85, 0.95)  # the share of known words a learner can follow
MAX_SAVED = 500
ASK_AGAIN_AFTER = 3  # lookups of a word that make it the word of a later check
MAX_LOOKUPS = 99
PASSED_BY = 2  # a video swiped away on so many visits does not come by itself any more, even if it never counted as started
ONE_VISIT = timedelta(minutes=10)  # what is told twice within it is one time
MAX_PASSED = 99
# The turns of the feed. What a learner has met moves behind what is new to them, and the last two never come by themselves.
GOES_ON, UNSEEN, GLANCED, LEFT, WATCHED = range(5)
HANZI = re.compile(r"[\u3400-\u9fff]{1,16}")


class StoryError(RuntimeError):
    def __init__(self, code: str, status_code: int = 409):
        super().__init__(code)
        self.code, self.status_code = code, status_code


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _language(user, language: str | None) -> str:
    chosen = language or getattr(user, "language", None)
    return chosen if chosen in LANGUAGES else "ru"


def _moment(value: datetime | None) -> float:
    """SQLite gives the time back without its zone."""
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).timestamp() if value else 0.0


class _History:
    """What a learner has done with the videos, and which of them may still come by itself (the owner, 2027-01-02:
    a watched video never comes back)."""

    def __init__(self, rows, views):
        self.rows: dict[str, dict[int, StoryPartProgress]] = {}
        self.views = {(view.series, view.part): view for view in views}
        for row in rows:
            self.rows.setdefault(row.series, {})[row.part] = row
        self.finished = {(row.series, row.part) for mine in self.rows.values() for row in mine.values() if row.finished_at}

    def of(self, series: Series) -> dict[int, StoryPartProgress]:
        return self.rows.get(series.id, {})

    def older(self, series: Series, part: int) -> StoryPartProgress | None:
        """The last record of an older edition of the film, under another name, when the scenes of this part were watched in it."""
        found = {one: share for one, share in story_content.editions(series.id).get(part, {}).items() if one in self.finished}
        if not found or sum(found.values()) < story_content.SAME_SCENES:
            return None
        return max((self.rows[name][number] for name, number in found), key=lambda row: _moment(row.finished_at))

    def done(self, series: Series) -> list[int]:
        """The parts watched to their end, in this edition or an older one."""
        return [part.n for part in series.shown if (series.id, part.n) in self.finished or self.older(series, part.n)]

    def next(self, series: Series) -> int | None:
        done = self.done(series)
        return next((part.n for part in series.shown if part.n not in done), None)

    def place(self, series_id: str, part: int) -> int | None:
        """The second to go on from: Lenta was closed in the middle of this video."""
        view = self.views.get((series_id, part))
        return view.place if view and (series_id, part) not in self.finished else None

    def turn(self, series: Series) -> int:
        upcoming = self.next(series)
        if upcoming is None:
            return WATCHED
        view = self.views.get((series.id, upcoming))
        if upcoming in self.of(series):  # started and not finished: closed in the middle, or swiped away
            return GOES_ON if self.place(series.id, upcoming) is not None else LEFT
        if view is not None:  # it was on the screen for a moment
            return LEFT if view.passed >= PASSED_BY else GLANCED
        return GOES_ON if self.done(series) else UNSEEN

    def latest(self, series: Series) -> float:
        return max((_moment(one) for row in self.of(series).values() for one in (row.finished_at, row.started_at)), default=0.0)


class StorySeriesService:
    def __init__(self, session, settings_obj, *, surface: str, session_factory=None):
        self.session, self.settings = session, settings_obj
        self.surface, self.session_factory = surface, session_factory
        self.media = str(getattr(settings_obj, "COURSE_STORIES_MEDIA_URL", "") or "").rstrip("/")
        self.background: BackgroundTask | None = None  # what runs after the answer is sent
        self._preview = False
        self._known: tuple[set[str], set[str]] | None = None

    # ---------- shared ----------

    def _series(self) -> tuple[Series, ...]:
        """Without a media host there is nothing to play, so there is no series."""
        return story_content.published(self._preview) if self.media else ()

    def _require_open(self, user) -> None:
        if not course_training_hub.is_open(self.settings, user):
            raise StoryError("stories_closed", 404)
        self._preview = course_training_hub.is_listed(self.settings, user)

    def _find(self, series_id: str, number: int) -> tuple[Series, Part]:
        for series in self._series():
            if series.id == series_id:
                for part in series.shown:
                    if part.n == number:
                        return series, part
        raise StoryError("story_not_found", 404)

    async def _lock(self, user) -> None:
        """All devices of the account wait here before a limit or an answer is counted."""
        await self.session.execute(select(User.id).where(User.id == user.id).with_for_update())

    async def _row(self, user, series: Series, part: Part) -> StoryPartProgress | None:
        return await self.session.get(StoryPartProgress, (user.id, series.id, part.n), populate_existing=True)

    async def _view(self, user, series: Series, part: Part) -> StoryPartView:
        """The learner's one row about this video. The caller holds the learner's lock."""
        view = await self.session.get(StoryPartView, (user.id, series.id, part.n), populate_existing=True)
        if view is None:
            view = StoryPartView(user_id=user.id, series=series.id, part=part.n, share=0, passed=0)
            self.session.add(view)
        return view

    async def _history(self, user) -> _History:
        return _History(*[list(await self.session.scalars(select(model).where(model.user_id == user.id)))
                          for model in (StoryPartProgress, StoryPartView)])

    async def _limit(self, user, channel: str | None, lang: str, *, start: bool = False) -> dict:
        """The daily limit of new parts, in the shape every other limit has."""
        if (await CourseAccessPolicyService(self.session).get_policy()).free_active:
            # «Free for a while» opens Lenta as it opens the lessons and the practice.
            return {"ok": True, "allowed": True, "policy_free": True, "limit": None, "remaining": None,
                    "window": "none", "reset_at": None}
        engine = EntitlementEngine(self.session)
        checkout = self.surface != "android" or channel == "direct"
        decision = (await engine.consume(user, A.STORY_PART, checkout_allowed=checkout, limit_hit_in_transaction=True)
                    if start else await engine.check(user, A.STORY_PART, checkout_allowed=checkout))
        return decision.as_dict(language=lang)

    async def _spent(self, user, channel: str | None, limit: dict) -> dict:
        """The refusal of a new part with what the limit window offers. It also goes out ahead of the refusal, so that
        window is ready before the learner asks for the part."""
        await pro_offer.attach(self.session, self.settings, user, limit, "story_part", client={
            "telegram": pro_offer.TELEGRAM, "iphone_pwa": pro_offer.PWA,
        }.get(self.surface) or pro_offer.android_client(channel))
        return limit

    # ---------- feed ----------

    async def feed(self, user, *, language: str | None = None, series: str | None = None, part: int | None = None,
                   channel: str | None = None) -> dict:
        """The series one after another and everything the screen needs for two parts.

        ``series`` puts one first (a swipe, the next part), with ``part`` it opens there (watching again).
        """
        self._require_open(user)
        lang = _language(user, language)
        mine = await self._history(user)
        order = await self._order(user, mine)
        if series is not None:
            chosen, _ = self._find(series, part or next((one.n for item in self._series() if item.id == series
                                                         for one in item.shown), 1))
            order = [chosen, *(one for one in order if one.id != chosen.id)]
        limit = await self._limit(user, channel, lang)
        left = limit["remaining"]  # None: without a limit
        if not limit["allowed"]:
            await self._spent(user, channel, limit)

        layers = []
        if order:
            first, started = order[0], {*mine.of(order[0]), *mine.done(order[0])}
            start = part or mine.next(first) or first.shown[0].n
            for one in [one for one in first.shown if one.n >= start][:SHOWN_PARTS]:
                allowed = one.n in started or left is None or left > 0
                if one.n not in started and left:
                    left -= 1
                place = mine.place(first.id, one.n)
                layers.append({**story_content.layer(first, one, lang, self.media, closed=not allowed),
                               **({"place": place} if place else {})})
        words = {word for one in layers for word in one["words"]}
        new, due = await self._states(user, order[0], layers) if order else ([], [])
        saved = set(await self.session.scalars(select(UserWord.word).where(
            UserWord.user_id == user.id, UserWord.word.in_(words), UserWord.saved_at.is_not(None)))) if words else set()
        return {
            "ok": True, "limit": limit, "saved": sorted(saved), "new": new, "due": due, "parts": layers,
            "series": [self._card(one, mine, lang) for one in order[:SHOWN_SERIES]],
        }

    def _card(self, series: Series, mine: _History, lang: str) -> dict:
        upcoming = mine.next(series)
        picture = next(part for part in series.shown if part.n == (upcoming or series.shown[0].n))
        return {"series": series.id, "zh": series.zh, "title": getattr(series.title, lang), "next": upcoming,
                "parts": [part.n for part in series.shown], "poster": f"{self.media}/{picture.poster}",
                "ratio": story_content.ratio(picture), "credit": story_content.credit(series),
                "done": mine.done(series), "left": mine.turn(series) == LEFT}

    async def _knowledge(self, user) -> tuple[set[str], set[str]]:
        """The words the course has taught this learner so far, and those that wait for a review."""
        if self._known is None:
            _, current_part, offset = await CourseWordMasteryService(self.session).context(user)
            due = await self.session.scalars(select(CourseWordMastery.zh).where(
                CourseWordMastery.user_id == user.id, CourseWordMastery.due_on <= local_today(offset)))
            known = {word for word, _ in taught_words(normalize_level(getattr(user, "level", None)), current_part)}
            self._known = known, set(due)
        return self._known

    async def _states(self, user, series: Series, layers: list[dict]) -> tuple[list[str], list[str]]:
        """Which words of the shown parts are new to this learner and which wait for a review."""
        known, due = await self._knowledge(user)
        shown = {one["part"] for one in layers}
        words = {word: set(story_content.rows(part, word)) for part in series.shown if part.n in shown for word in part.words}
        waiting = sorted(word for word, rows in words.items() if rows & due)
        return sorted(word for word, rows in words.items() if not rows <= known and word not in waiting), waiting

    async def _order(self, user, mine: _History) -> list[Series]:
        """What the learner goes on with, then what is new to them, then what they only glanced at; behind it what they
        left and what is watched to the end, which a client shows only when it is asked to."""
        level = normalize_level(getattr(user, "level", None))
        interests = await story_interest.recent(self.session, self.settings)
        gone = story_interest.taken_out(self._series(), interests)
        available = [one for one in self._series() if self._preview or one.id in mine.rows
                     or story_content.fits(one, level) and one.id not in gone]
        if len(available) < 2:
            return available
        known, due = await self._knowledge(user)

        def fit(series: Series) -> tuple:
            part = next(one for one in series.shown if one.n == mine.next(series))
            words = [story_content.rows(part, word) for word in part.words]
            share = sum(known.issuperset(rows) for rows in words) / len(words)
            low, high = COMFORTABLE
            return max(low - share, share - high, 0), -sum(not due.isdisjoint(rows) for rows in words)

        turns: dict[int, list[Series]] = {turn: [] for turn in (GOES_ON, UNSEEN, GLANCED, LEFT, WATCHED)}
        for one in sorted(available, key=lambda one: (-mine.latest(one), one.id)):
            turns[mine.turn(one)].append(one)
        for turn in (UNSEEN, GLANCED):
            turns[turn] = [one for beside in (False, True) for one in story_interest.arranged(
                (one for one in turns[turn] if (level not in one.levels) == beside), interests, fit)]
        return [one for some in turns.values() for one in some]

    # ---------- one part ----------

    async def start(self, user, *, series: str, part: int, language: str | None = None,
                    channel: str | None = None) -> dict:
        """Opens a part. A new one is counted by the day's limit; a started one is free for good, and so is one that was
        watched in an older edition: it takes over the days of that record."""
        self._require_open(user)
        item, piece = self._find(series, part)
        lang = _language(user, language)
        await self._lock(user)
        row, left, last = await self._row(user, item, piece), None, {}
        mine = await self._history(user) if row is None else None
        if mine and (older := mine.older(item, piece.n)):
            row = StoryPartProgress(
                user_id=user.id, series=item.id, part=piece.n, platform=older.platform, day=older.day,
                started_at=older.started_at, finished_at=older.finished_at, check_word=await self._check_word(user, piece))
            self.session.add(row)
            (await self._view(user, item, piece)).share = 100
            await self.session.flush()
        if row is None:
            before = [one.n for one in item.shown if one.n < piece.n]
            if before and before[-1] not in mine.done(item):
                raise StoryError("story_part_order")
            limit = await self._limit(user, channel, lang, start=True)
            if not limit["allowed"]:
                return await self._spent(user, channel, limit)
            _, _, offset = await CourseWordMasteryService(self.session).context(user)
            row = StoryPartProgress(
                user_id=user.id, series=item.id, part=piece.n, platform=self.surface, day=local_today(offset),
                started_at=_now(), check_word=await self._check_word(user, piece))
            self.session.add(row)
            (await self._view(user, item, piece)).seen_at = _now()
            await self.session.flush()
            left = limit["remaining"] and limit["remaining"] - 1  # the decision was made before this row
            if left == 0:
                last = {"limit": await self._spent(user, channel, await self._limit(user, channel, lang))}
        asked, words = self._question(user, item, piece, row)
        return {"ok": True, **story_content.films(piece, self.media), "answered": row.correct is not None,
                "remaining": left, **last,
                "check": {"word": asked, "options": [getattr(piece.words[word].g, lang) for word in words],
                          "right": words.index(asked)}}  # a client says at once whether an answer is right

    async def _check_word(self, user, piece: Part) -> str:
        """The author's word, or one of the check's words the learner keeps looking up."""
        asked = await self.session.scalar(select(UserWord.word).where(
            UserWord.user_id == user.id, UserWord.word.in_(piece.check), UserWord.lookups >= ASK_AGAIN_AFTER,
        ).order_by(UserWord.lookups.desc(), UserWord.word).limit(1))
        return asked or piece.check[0]

    @staticmethod
    def _question(user, item: Series, piece: Part, row: StoryPartProgress) -> tuple[str, list[str]]:
        """The asked word and the answers, in one order for the learner on every device and request."""
        # The text of a part can change after the learner has started it.
        asked = row.check_word if row.check_word in piece.check else piece.check[0]
        words = [asked, *(word for word in piece.check if word != asked)][:OPTIONS]
        Random(f"{user.id}:{item.id}:{piece.n}").shuffle(words)
        return asked, words

    async def finish(self, user, *, series: str, part: int, answer: int | None = None,
                     lookups: dict[str, int] | None = None) -> dict:
        """The end of a part: its lookups once and its first answer once, however often it is sent."""
        self._require_open(user)
        item, piece = self._find(series, part)
        await self._lock(user)
        row = await self._row(user, item, piece)
        if row is None:
            raise StoryError("story_not_started")
        if row.finished_at is None:
            row.finished_at = _now()
            view = await self._view(user, item, piece)
            view.share, view.place, view.seen_at = 100, None, row.finished_at
            await self._count_lookups(user, {
                word: times for word, times in (lookups or {}).items() if word in piece.words})
        asked, words = self._question(user, item, piece, row)
        right = words.index(asked)
        correct = None if answer is None else answer == right
        if correct is not None and row.correct is None:
            row.correct = correct
            await self._learned(user, asked, correct)
        await self.session.flush()
        following = next((one.n for one in item.shown if one.n > piece.n), None)
        return {"ok": True, "correct": correct, "right": right if answer is not None else None, "next": following}

    async def seen(self, user, *, parts: list[dict]) -> dict:
        """What became of videos that are not watched to their end: how much was played, and how each was left.

        ``place`` is the second Lenta was closed at; without it the video was swiped away. It is told behind
        the learner's back and may come twice or late, so the end of a part, told by ``finish``, always wins.
        """
        self._require_open(user)
        await self._lock(user)
        for one in parts:
            try:
                item, piece = self._find(one["series"], one["part"])
            except StoryError:  # hidden in the meantime
                continue
            row = await self._row(user, item, piece)
            if row is not None and row.finished_at is not None:
                continue
            view, now = await self._view(user, item, piece), _now()
            view.share = max(view.share, min(100, round(100 * one["seconds"] / piece.seconds)))
            view.place = one["place"]
            if one["place"] is None and (not view.passed or now.timestamp() - _moment(view.seen_at) > ONE_VISIT.total_seconds()):
                view.passed = min(view.passed + 1, MAX_PASSED)
            view.seen_at = now
            await self.session.flush()
        return {"ok": True}

    async def _count_lookups(self, user, lookups: dict[str, int]) -> None:
        rows = {row.word: row for row in await self.session.scalars(select(UserWord).where(
            UserWord.user_id == user.id, UserWord.word.in_(list(lookups))))} if lookups else {}
        for word, times in lookups.items():
            row = rows.get(word)
            if row is None:
                row = UserWord(user_id=user.id, word=word, lookups=0)
                self.session.add(row)
            row.lookups, row.looked_at = min(row.lookups + times, MAX_LOOKUPS), _now()

    async def _learned(self, user, word: str, correct: bool) -> None:
        mastery = CourseWordMasteryService(self.session)
        level, _, offset = await mastery.context(user)
        await mastery.apply_results(user, skill="recognition", results=[{"hanzi": word, "correct": correct}],
                                    timezone_offset_minutes=offset, level=level, source="story")
        if correct:
            row = await self.session.get(UserWord, (user.id, word))
            if row is not None:
                row.lookups = 0

    # ---------- the learner's words ----------

    async def words(self, user, *, word: str | None = None, saved: bool = True) -> dict:
        """The saved words, the newest first; with ``word`` it is saved or taken out before."""
        self._require_open(user)
        if word is not None:
            # The course's names of people and places are not in the dictionary, but they have a page in it.
            if not HANZI.fullmatch(word) and word not in story_content.dictionary():
                raise StoryError("story_word_unknown", 422)
            await self._lock(user)
            row = await self.session.get(UserWord, (user.id, word), populate_existing=True)
            if saved and (row is None or row.saved_at is None):
                count = await self.session.scalar(select(func.count()).select_from(UserWord).where(
                    UserWord.user_id == user.id, UserWord.saved_at.is_not(None)))
                if count >= MAX_SAVED:
                    raise StoryError("saved_words_full")
                if row is None:
                    row = UserWord(user_id=user.id, word=word, lookups=0)
                    self.session.add(row)
                row.saved_at = _now()
            elif not saved and row is not None:
                row.saved_at = None
            await self.session.flush()
        found = await self.session.scalars(select(UserWord.word).where(
            UserWord.user_id == user.id, UserWord.saved_at.is_not(None),
        ).order_by(UserWord.saved_at.desc(), UserWord.word))
        saved = list(found)
        own = {word: part.words[word] for series in self._series() for part in series.shown
               for word in part.words if word in saved and word not in story_content.dictionary()}
        return {"ok": True, "saved": saved, "described": {
            word: {"p": row.p, "m": row.m.model_dump()} for word, row in own.items()}}

    # ---------- a typed question ----------

    async def ask(self, user, *, id, series: str, part: int, line: int, text: str, word: str | None = None,
                  language: str | None = None) -> dict:
        """A question about a line, answered by the assistant under the learner's AI text limit.

        The client repeats the same request until the status is no longer ``processing``:
        one id is one question, and it is counted once.
        """
        self._require_open(user)
        item, piece = self._find(series, part)
        if line >= len(piece.lines) or (word is not None and word not in piece.words):
            raise StoryError("story_not_found", 404)
        if await self._row(user, item, piece) is None:
            raise StoryError("story_not_started")
        lang = _language(user, language)
        title = f"{getattr(item.title, lang)} · {piece.n}"
        chat = await self._conversation(user, item, piece, title)
        told = {"cartoon": item.zh, "lines_so_far": [[one.zh, getattr(one.tr, lang)] for one in piece.lines[:line + 1]],
                "current_line": piece.lines[line].zh}
        if word is not None:
            told["word"] = [word, piece.words[word].p, getattr(piece.words[word].m, lang)]
        data = AssistantInput(client_message_id=id, text=text, context=ScreenContext(
            screen="story", title=title, details=json.dumps(told, ensure_ascii=False)[:8000],
            material_ref=f"story:{item.id}:{piece.n}:{line}"))
        assistant = AssistantService(self.session, self.settings)
        row, fresh = await assistant.reserve(user, chat, data)
        if fresh:
            self.background = BackgroundTask(
                process_request, self.session_factory, row.id, data, (b"", "", ""), self.settings)
        else:
            row = await assistant.get_request(user.id, id)  # closes a question that ran out of time
        return {"ok": True, "status": row.status, "error": row.error or None,
                "text": json.loads(row.response_json or "{}").get("text") or None}

    async def _conversation(self, user, item: Series, piece: Part, title: str) -> str:
        """One conversation per learner and part, so that a second question knows the first."""
        await self._lock(user)
        chat = str(uuid5(NAMESPACE_URL, f"hskai:story:{user.id}:{item.id}:{piece.n}"))
        if await self.session.get(AssistantConversation, chat) is None:
            self.session.add(AssistantConversation(id=chat, user_id=user.id, title=title[:100]))
            await self.session.flush()
        return chat
