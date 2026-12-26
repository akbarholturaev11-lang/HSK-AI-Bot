"""Lenta: which part comes next, who may start it, and what its end tells the word schedule.

Plan: ``openspec/changes/story-series-training-hub``. Content is in ``story_content``.
Watching, looking a word up and saving it move nothing in the course: only the
first answer of a part's check reaches ``course_word_mastery``. There is no XP
and no streak here.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from random import Random
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import func, select
from starlette.background import BackgroundTask

from app.db.models.assistant import AssistantConversation
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.story_series import StoryPartProgress, UserWord
from app.db.models.user import User
from app.services import course_training_hub, pro_offer, story_content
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

    # ---------- feed ----------

    async def feed(self, user, *, language: str | None = None, series: str | None = None, part: int | None = None,
                   channel: str | None = None) -> dict:
        """The series one after another and everything the screen needs for two parts.

        ``series`` puts one first (a swipe, the next part), with ``part`` it opens there (watching again).
        """
        self._require_open(user)
        lang = _language(user, language)
        mine: dict[str, dict[int, StoryPartProgress]] = {}
        for row in await self.session.scalars(select(StoryPartProgress).where(StoryPartProgress.user_id == user.id)):
            mine.setdefault(row.series, {})[row.part] = row
        order = await self._order(user, mine)
        if series is not None:
            chosen, _ = self._find(series, part or next((one.n for item in self._series() if item.id == series
                                                         for one in item.shown), 1))
            order = [chosen, *(one for one in order if one.id != chosen.id)]
        limit = await self._limit(user, channel, lang)
        left = limit["remaining"]  # None: without a limit

        layers = []
        if order:
            first, watched = order[0], mine.get(order[0].id, {})
            start = part or self._next(first, watched) or first.shown[0].n
            for one in [one for one in first.shown if one.n >= start][:SHOWN_PARTS]:
                allowed = one.n in watched or left is None or left > 0
                if one.n not in watched and left:
                    left -= 1
                layers.append(story_content.layer(first, one, lang, self.media, closed=not allowed))
        words = {word for one in layers for word in one["words"]}
        new, due = await self._states(user, order[0], layers) if order else ([], [])
        saved = set(await self.session.scalars(select(UserWord.word).where(
            UserWord.user_id == user.id, UserWord.word.in_(words), UserWord.saved_at.is_not(None)))) if words else set()
        return {
            "ok": True, "limit": limit, "saved": sorted(saved), "new": new, "due": due, "parts": layers,
            "series": [self._card(one, mine.get(one.id, {}), lang) for one in order[:SHOWN_SERIES]],
        }

    @staticmethod
    def _next(series: Series, watched: dict[int, StoryPartProgress]) -> int | None:
        return next((part.n for part in series.shown
                     if part.n not in watched or watched[part.n].finished_at is None), None)

    def _card(self, series: Series, watched: dict[int, StoryPartProgress], lang: str) -> dict:
        upcoming = self._next(series, watched)
        picture = next(part for part in series.shown if part.n == (upcoming or series.shown[0].n))
        return {"series": series.id, "zh": series.zh, "title": getattr(series.title, lang), "next": upcoming,
                "parts": [part.n for part in series.shown], "poster": f"{self.media}/{picture.poster}",
                "ratio": story_content.ratio(picture), "credit": f"{series.source.owner} · {series.source.license}",
                "done": [part.n for part in series.shown if part.n in watched and watched[part.n].finished_at]}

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

    async def _order(self, user, mine) -> list[Series]:
        """The series in progress, then the ones of the learner's level, then what is watched to the end."""
        level = normalize_level(getattr(user, "level", None))
        available = [one for one in self._series() if self._preview or one.id in mine or level in one.levels]
        if len(available) < 2:
            return available
        known, due = await self._knowledge(user)

        def place(series: Series) -> tuple:
            watched = mine.get(series.id, {})
            upcoming = self._next(series, watched)
            if watched:
                latest = max(row.finished_at or row.started_at for row in watched.values())
                return (2 if upcoming is None else 0, -latest.timestamp(), 0, series.id)
            part = next(one for one in series.shown if one.n == upcoming)
            words = [story_content.rows(part, word) for word in part.words]
            share = sum(known.issuperset(rows) for rows in words) / len(words)
            low, high = COMFORTABLE
            return (1, max(low - share, share - high, 0), -sum(not due.isdisjoint(rows) for rows in words), series.id)

        return sorted(available, key=place)

    # ---------- one part ----------

    async def start(self, user, *, series: str, part: int, language: str | None = None,
                    channel: str | None = None) -> dict:
        """Opens a part. A new one is counted by the day's limit; a started one is free for good."""
        self._require_open(user)
        item, piece = self._find(series, part)
        lang = _language(user, language)
        await self._lock(user)
        row, left = await self._row(user, item, piece), None
        if row is None:
            before = [one for one in item.shown if one.n < piece.n]
            if before:
                previous = await self._row(user, item, before[-1])
                if previous is None or previous.finished_at is None:
                    raise StoryError("story_part_order")
            limit = await self._limit(user, channel, lang, start=True)
            if not limit["allowed"]:
                await pro_offer.attach(self.session, self.settings, user, limit, "story_part", client={
                    "telegram": pro_offer.TELEGRAM, "iphone_pwa": pro_offer.PWA,
                }.get(self.surface) or pro_offer.android_client(channel))
                return limit
            _, _, offset = await CourseWordMasteryService(self.session).context(user)
            row = StoryPartProgress(
                user_id=user.id, series=item.id, part=piece.n, platform=self.surface, day=local_today(offset),
                started_at=_now(), check_word=await self._check_word(user, piece))
            self.session.add(row)
            await self.session.flush()
            left = limit["remaining"] and limit["remaining"] - 1  # the decision was made before this row
        asked, words = self._question(user, item, piece, row)
        return {"ok": True, "video": f"{self.media}/{piece.video}", "answered": row.correct is not None,
                "remaining": left,
                "check": {"word": asked, "options": [getattr(piece.words[word].g, lang) for word in words]}}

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
