"""Lenta for the owner, from `story_part_progress` itself: do learners finish, continue and come back, what do
they say about it, which series hold people, and what changed for everybody when the new tabs opened."""
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import aliased

from app.admin_api.pwa_analytics_learning import _verified_use, owner, ratio
from app.admin_api.pwa_metrics import _window
from app.config import settings
from app.db.models.bot_feedback import BotFeedback
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.payment import Payment
from app.db.models.story_series import StoryPartProgress as Row
from app.db.models.user import User
from app.db.models.voice_practice_session import VoicePracticeSession as Voice
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services import course_training_hub, story_content, story_feedback, story_interest
from app.services.admin_miniapp_service import _payment_user_join
from app.services.miniapp_hint_service import CHANGE_HINT_STORIES, HINT_DEDUPE_PREFIX, HINT_EVENT_NAME
from app.services.practice_section_opens import EVENT_NAME as OPENED, SOURCES as OPENED_FROM

PLATFORMS = ('telegram', 'iphone_pwa', 'android')
SERIES_LIMIT = 20
# The clients as the record of a seen window names them (`MiniAppHintService.dismiss`).
SEEN_ON = {'telegram': 'course_v3', 'iphone_pwa': 'course_v3_pwa', 'android': 'android'}
ANSWERED_ON = {'telegram': 'telegram_bot', 'iphone_pwa': 'iphone_pwa', 'android': 'android'}
LESSONS = ('lesson_completed', 'book_lesson_completed', 'android_lesson_completed')
PRACTICE = ('training_started', 'training_completed', 'android_practice_started', 'android_practice_completed',
            'practice_attempt_scored', 'test_started', 'test_completed', 'mistake_review_started', 'mistake_review_completed')
TABS = ('hub', 'stories')
COMPARED_DAYS = 28


async def stories_metrics(db, *, since, now, platform=None):
    """Parts started in the period and what became of them, for all clients or for one.

    A part belongs to the client it was started on. Counts only: no learner and
    no word leaves the queries. None before the first part, never a made-up zero.
    """
    mine = () if platform is None else (Row.platform == platform,)
    if await db.scalar(select(Row.user_id).where(Row.started_at <= now, *mine).limit(1)) is None:
        return None
    period = (*_window(Row.started_at, since, now), *mine)
    answered = Row.correct.is_not(None)
    counts = (func.count(func.distinct(Row.user_id)), func.count(), func.count(Row.finished_at),
              func.count().filter(answered), func.count().filter(and_(answered, Row.correct)))

    def told(learners, started, finished, answers, right):
        return {'learners': learners, 'started': started, 'finished': finished,
                'finish_percent': ratio(finished, started), 'answers': answers, 'right_percent': ratio(right, answers)}

    everybody = told(*(await db.execute(select(*counts).where(*period))).one())
    clients = {row[0]: told(*row[1:]) for row in (await db.execute(
        select(Row.platform, *counts).where(*period).group_by(Row.platform))).all()}

    # The first part decides: was it watched to the end, and did the second one follow?
    following = aliased(Row)
    first = (await db.execute(
        select(Row.series, func.count().label('started'), func.count(Row.finished_at),
               func.count(following.user_id).filter(Row.finished_at.is_not(None)))
        .outerjoin(following, and_(following.user_id == Row.user_id, following.series == Row.series,
                                   following.part == 2, following.started_at <= now))
        .where(Row.part == 1, *period).group_by(Row.series)
        .order_by(func.count().desc(), Row.series))).all()
    started, finished = (sum(row[index] for row in first) for index in (1, 2))
    # A clip that is whole by itself has no second part, so nobody could go on: it is left out of that share.
    whole = {one.id for one in story_content.published() if len(one.shown) == 1}
    followed, continued = (sum(row[index] for row in first if row[0] not in whole) for index in (2, 3))

    # The learner's first day in Lenta and the next day with a new part.
    # A calendar day is over in every time zone after two.
    days = (select(Row.user_id, func.min(Row.day).label('day')).where(Row.started_at <= now, *mine)
            .group_by(Row.user_id).subquery())
    later = (select(func.min(Row.day)).where(Row.user_id == days.c.user_id, Row.day > days.c.day, *mine)
             .correlate(days).scalar_subquery().label('later'))
    cohort = [days.c.day <= (now - timedelta(days=2)).date(), *([days.c.day >= since.date()] if since else [])]
    pairs = select(days.c.day, later).where(*cohort).subquery()
    came = (await db.execute(
        select(pairs.c.day, pairs.c.later, func.count()).group_by(pairs.c.day, pairs.c.later))).all()
    eligible = sum(learners for *_, learners in came)
    returned = sum(learners for day, again, learners in came if again == day + timedelta(days=1))
    titles = story_content.names()

    # The window «new section», shown once, and the learners who opened Lenta with its button: nothing
    # else on the course home opens it, the tab says `tab`.
    async def people(*which):
        return await db.scalar(select(func.count(func.distinct(Event.user_id))).where(
            *which, *_window(Event.created_at, since, now))) or 0

    clients_of = (lambda names: list(names.values()) if platform is None else [names.get(platform)])
    seen = await people(Event.event_name == HINT_EVENT_NAME, Event.source.in_(clients_of(SEEN_ON)),
                        Event.dedupe_key.startswith(f'{HINT_DEDUPE_PREFIX}{CHANGE_HINT_STORIES}:', autoescape=True))
    tried = await people(Event.event_name == OPENED, Event.source.in_(clients_of(OPENED_FROM)),
                         Event.payload_json == '{"section":"stories","entry":"course"}')

    # What they say about it: the answers of the shared feedback with the topic Lenta.
    mine = () if platform is None else (BotFeedback.submitted_platform == ANSWERED_ON.get(platform),)
    said = (await db.execute(select(BotFeedback.liked_code, BotFeedback.disliked_code, func.count()).where(
        BotFeedback.topic == story_feedback.TOPIC, BotFeedback.status == 'completed', *mine,
        *_window(BotFeedback.completed_at, since, now)).group_by(BotFeedback.liked_code, BotFeedback.disliked_code))).all()

    def answers_of(side):
        found = {}
        for row in said:
            code = (row[side] or '').removeprefix(f'{story_feedback.TOPIC}_')
            found[code] = found.get(code, 0) + row[2]
        return [{'code': code, 'learners': found[code]} for code in sorted(found, key=lambda one: (-found[one], one))]

    return {
        **everybody,
        'feedback': {'learners': sum(row[2] for row in said), 'liked': answers_of(0), 'disliked': answers_of(1)},
        'first_part': {'started': started, 'finished': finished, 'percent': ratio(finished, started),
                       'continued': continued, 'continue_percent': ratio(continued, followed)},
        'next_day': {'eligible': eligible, 'returned': returned, 'percent': ratio(returned, eligible)},
        'window': {'seen': seen, 'opened': tried, 'percent': ratio(tried, seen)},
        'by_platform': [{'key': key, **clients[key]} for key in PLATFORMS if key in clients],
        'by_series': [{'title': titles.get(series, series), 'started': begun,
                       'finish_percent': ratio(ended, begun), 'continue_percent': None if series in whole else ratio(onward, ended)}
                      for series, begun, ended, onward in first[:SERIES_LIMIT]],
    }


async def interest_metrics(db):
    """How much of each series people watch: the numbers the feed is ordered by, over every client and all time.

    The series people stay with come first; those with too few learners to judge come last.
    """
    shown, titles = story_content.published(), story_content.names()
    interests = await story_interest.read(db, settings)
    gone = story_interest.taken_out(shown, interests)
    found = sorted(((one, interests.of(one.id)) for one in shown),
                   key=lambda row: (row[1].state == story_interest.NEW, -row[1].score, -row[1].voices, row[0].id))
    return [{'title': titles.get(one.id, one.id), 'learners': interest.voices,
             'watched_percent': round(100 * interest.share, 1) if interest.voices else None,
             'state': 'out' if one.id in gone else interest.state} for one, interest in found]


async def _habits(db, low, high):
    """What the active learners of [low, high) did, for all clients together, in one statement.
    Everybody counted is one of those active learners, so no share can pass 100 %."""
    until, days = high - timedelta(microseconds=1), (high - low).days
    used = _verified_use(until, low)
    active = select(used.c.account, func.count(func.distinct(func.date(used.c.at))).label('days')).group_by(used.c.account).cte('active')
    they = User.id.in_(select(active.c.account))

    def of(model, *which, on=None):
        return select(func.count(func.distinct(User.id))).select_from(model).join(User, owner(model) if on is None else on).where(
            *which, they).scalar_subquery()

    done = (select(User.id, Event.level, Event.lesson_order).select_from(Event).join(User, owner(Event))
            .where(Event.event_name.in_(LESSONS), Event.lesson_order.is_not(None), *_window(Event.created_at, low, until), they)
            .distinct().subquery())
    # One row of a learner and a new tab: on how many days it was opened.
    tab = case(*[(Event.payload_json.startswith(f'{{"section":"{key}",', autoescape=True), key) for key in TABS])
    opens = (select(Event.user_id, tab.label('tab'), func.count(func.distinct(func.date(Event.created_at))).label('days'))
             .where(Event.event_name == OPENED, Event.source.in_(OPENED_FROM.values()), tab.is_not(None),
                    *_window(Event.created_at, low, until), Event.user_id.in_(select(active.c.account)))
             .group_by(Event.user_id, tab).subquery())
    visits = [select(func.count()).select_from(opens).where(opens.c.tab == key, opens.c.days >= often).scalar_subquery()
              for key in TABS for often in (1, 2)]
    learners, learner_days, finishers, lessons, practised, calls, buyers, *tabs = (await db.execute(select(
        select(func.count()).select_from(active).scalar_subquery(),
        select(func.coalesce(func.sum(active.c.days), 0)).scalar_subquery(),
        select(func.count(func.distinct(done.c.id))).scalar_subquery(), select(func.count()).select_from(done).scalar_subquery(),
        of(Event, Event.event_name.in_(PRACTICE), *_window(Event.created_at, low, until)),
        of(Voice, Voice.turn_count > 0, *_window(Voice.started_at, low, until), on=owner(Voice, 'user_telegram_id')),
        of(Payment, Payment.payment_status == 'approved',
           *_window(func.coalesce(Payment.reviewed_at, Payment.submitted_at), low, until), on=_payment_user_join()),
        *visits))).one()
    learner_days = int(learner_days)
    each = (lambda total: round(total / learners, 2) if learners else None)
    return {'learners': learners, 'per_day': round(learner_days / days, 1), 'days_each': each(learner_days),
            'lesson_percent': ratio(finishers, learners), 'lessons_each': each(lessons),
            'practice_percent': ratio(practised, learners), 'call_percent': ratio(calls, learners),
            'buyer_percent': ratio(buyers, learners),
            'tabs': [{'key': key, 'learners': tabs[2 * n], 'percent': ratio(tabs[2 * n], learners),
                      'returned_percent': ratio(tabs[2 * n + 1], tabs[2 * n])} for n, key in enumerate(TABS)]}


async def new_look_metrics(db, *, now):
    """Lenta and Trenirovka opened for everybody: the same number of whole days before and after, four weeks at most.

    The day of the change belongs to neither side, and from the first week on only whole weeks are compared,
    because a Sunday is not a Monday. None before the opening.
    """
    kept = await BotSettingRepository(db).get(course_training_hub.OPENED_AT)
    if kept is None:
        return None
    at = datetime.fromisoformat(kept).astimezone(timezone.utc)
    opened, today = (datetime.combine(moment.astimezone(timezone.utc).date(), time(), timezone.utc) for moment in (at, now))
    days = min((today - opened).days - 1, COMPARED_DAYS)
    days -= days % 7 if days > 7 else 0
    told = {'opened_at': at.isoformat(), 'days': max(days, 0), 'before': None, 'after': None, 'sections': []}
    if days < 1:
        return told
    span = timedelta(days=days)
    told['before'], told['after'] = await _habits(db, opened - span, opened), await _habits(db, today - span, today)
    told['before'].pop('tabs')  # the tabs of that time were others
    told['sections'] = told['after'].pop('tabs')
    return told
