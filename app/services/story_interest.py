"""Lenta: which series people stay with, and what that does to the feed.

The measure is the share of a video that was watched, 100 % at its end. A learner
has one voice for a series, the average of the parts they met, so nobody who
watches a lot outweighs the others; the accounts that check Lenta have none.
With few voices a share proves little, so it is pulled to the average of all
series until more people have met this one. Plan:
``openspec/changes/story-series-training-hub``, section 5a of the design.
"""
from __future__ import annotations

from time import monotonic
from typing import Callable, Iterable, NamedTuple
from weakref import WeakKeyDictionary

from sqlalchemy import func, select

from app.db.models.story_series import StoryPartView
from app.services.story_content import LEVELS, Series

CAUTION = 5  # an average series counts as so many voices beside the real ones
JUDGED = 5  # with fewer voices a series is new: nobody says yet whether it is good
GOOD, DULL = 0.6, 0.4  # the same lines as in the owner's decision table (design, section 7)
NEW_EVERY = 3  # every third place belongs to a new series, so that it gets its chance
MANY = 40  # a level with more series than this is full; a feed names no more of them either
CERTAIN = 10  # nobody takes a series out on fewer voices
REMEMBERED = 600  # seconds the numbers of all learners are used before they are read again

NEW, LIKED, FAIR, BORING = "new", "good", "fair", "dull"


class Interest(NamedTuple):
    voices: int  # the learners who met the series
    share: float  # how much of it they watched on average, 0-1
    score: float  # the same, careful while the voices are few

    @property
    def state(self) -> str:
        if self.voices < JUDGED:
            return NEW
        return LIKED if self.score >= GOOD else BORING if self.score < DULL else FAIR


class Interests(NamedTuple):
    known: dict[str, Interest]
    average: float  # of all voices; a series nobody has met is expected to be like the others

    def of(self, series_id: str) -> Interest:
        return self.known.get(series_id) or Interest(0, self.average, self.average)


_kept: WeakKeyDictionary = WeakKeyDictionary()  # engine -> (when it was read, the numbers)


def _checking(settings_obj) -> list[int]:
    listed = str(getattr(settings_obj, "COURSE_STORIES_ALLOWLIST", "") or "").replace(" ", "").split(",")
    return [int(one) for one in listed if one.isdigit()]


async def read(session, settings_obj) -> Interests:
    """The numbers of this moment, for Admin and for ``recent``."""
    each = (select(StoryPartView.series, func.avg(StoryPartView.share).label("share"))
            .where(StoryPartView.user_id.not_in(_checking(settings_obj)))
            .group_by(StoryPartView.user_id, StoryPartView.series).subquery())
    rows = [(series, voices, float(share) / 100) for series, voices, share in await session.execute(
        select(each.c.series, func.count(), func.avg(each.c.share)).group_by(each.c.series))]
    everybody = sum(voices for _, voices, _ in rows)
    average = sum(voices * share for _, voices, share in rows) / everybody if everybody else GOOD
    return Interests({series: Interest(voices, share, (voices * share + CAUTION * average) / (voices + CAUTION))
                      for series, voices, share in rows}, average)


async def recent(session, settings_obj) -> Interests:
    """The same for a feed: it reads every learner's rows, so one reading serves all feeds of some minutes."""
    engine = session.get_bind()
    at, numbers = _kept.get(engine, (None, None))
    if at is None or monotonic() - at > REMEMBERED:
        numbers = await read(session, settings_obj)
        _kept[engine] = monotonic(), numbers
    return numbers


def taken_out(series: Iterable[Series], interests: Interests) -> set[str]:
    """What leaves the feed of a full level: its most boring series, one for each that is too many.

    Nothing is deleted: with fewer series, or with ``keep`` in its file, a series is back at once.
    """
    series, gone = list(series), set()
    for level in LEVELS:
        own = [one for one in series if level in one.levels]
        boring = sorted((found.score, one.id) for one in own if not one.keep
                        and (found := interests.of(one.id)).voices >= CERTAIN and found.state == BORING)
        gone.update(name for _, name in boring[:max(0, len(own) - MANY)])
    return gone


def arranged(series: Iterable[Series], interests: Interests, fit: Callable[[Series], tuple]) -> list[Series]:
    """Series that are new to a learner, all of one level: the better ones first, every third place for one that nobody
    can judge yet, the boring ones last. ``fit`` says how well the words suit the learner; the smallest comes first,
    and it decides between series of nearly the same interest."""
    groups: dict[str, list[tuple]] = {NEW: [], LIKED: [], BORING: []}
    for one in series:
        found = interests.of(one.id)
        groups[LIKED if found.state == FAIR else found.state].append((-round(found.score, 1), *fit(one), one.id, one))
    new, known, boring = (sorted(group, key=lambda row: row[:-1]) for group in groups.values())
    order: list[tuple] = []
    while new or known:
        turn = new if new and (not known or len(order) % NEW_EVERY == NEW_EVERY - 1 or new[0][:-1] < known[0][:-1]) else known
        order.append(turn.pop(0))
    return [row[-1] for row in order + boring]
