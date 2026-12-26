"""Source-bound learning projections, with bounded detailed-history calculations."""
from datetime import timedelta

from sqlalchemy import and_, case, func, or_, select, union, union_all

from app.admin_api.pwa_analytics import _known, home_overview_metrics
from app.admin_api.pwa_metrics import _window, overall_activity_metrics
from app.admin_api.pwa_read import _iso, _user_segment_clause
from app.db.models.ai_usage import AIUsageEvent
from app.db.models.conversion_funnel_event import ConversionFunnelEvent as Funnel
from app.db.models.course_miniapp_event import (
    SMART_PRACTICE_SCORED, SMART_PRACTICE_STARTED, CourseMiniAppEvent as Event,
)
from app.db.models.course_word_mastery import WORD_MASTERY_INTERVALS
from app.db.models.course_word_review_daily import (
    REVIEW_EVIDENCE_RETENTION_DAYS, SERVER_GRADED_SOURCES, CourseWordReviewDaily as Review,
)
from app.db.models.message import Message
from app.db.models.user import User
from app.db.models.payment import Payment
from app.services.admin_miniapp_service import _payment_user_join
from app.db.models.voice_practice_session import VoicePracticeSession as Voice
from app.services.admin_analytics_identity import analytics_user_join
from app.services.practice_section_opens import (
    EVENT_NAME as PRACTICE_OPEN_EVENT, HUB_CARDS, SECTIONS as PRACTICE_SECTIONS, SOURCES as PRACTICE_SOURCES,
)
from app.services.admin_miniapp_service import (
    _activation_funnel, _duration_seconds, _lesson_attempt_durations, lesson_session_column,
    _client_session_rows, _miniapp_session_durations, _payment_attempt_funnel,
    SERVER_SESSION_PREFIXES, SESSION_ANCHOR_EVENTS,
)
from app.services.course_miniapp_admin_analytics_service import (
    FOUNDATION_FUNNEL_EVENT_NAMES, build_foundation_metrics,
)

DETAIL_LIMIT = 5000
PAYLOAD_LIMIT = 4096
# D5 return evidence: an app open on any client, or a learning outcome the
# server writes itself. Client-writable starts, passive views, feedback
# reservations and bare Voice start/end rows are not on the list. The Android
# lesson open is server-only (R1: no client route accepts the name), so it is
# evidence here exactly as in the Android R4 series.
RETURN_OPEN_EVENTS = ('miniapp_opened', 'android_app_opened', 'desktop_app_opened', 'desktop_active_day')
RETURN_LEARNING_EVENTS = ('lesson_completed', 'book_lesson_completed', 'section_attempt_scored',
    'test_completed', 'training_completed', SMART_PRACTICE_STARTED, SMART_PRACTICE_SCORED,
    'mistake_review_answered', 'mistake_review_completed', 'android_lesson_started')
# One server usage row per spoken Voice turn, written in the turn's own commit
# (`voice_practice_service`: reply for turn mode, audio/evaluation for live).
# Their time is the turn's time; a reused session's `started_at` is not (#31).
# AI feature users: Telegram Q&A (qa) and the Android tutor's answer
# (assistant_answer, one row per answered question; its speech-to-text and
# image steps write their own sources and are not separate uses).
AI_FEATURE_SOURCES = ('qa', 'assistant_answer')
VOICE_TURN_USAGE_SOURCES = ('voice_practice_reply', 'voice_live_audio', 'voice_live_evaluation')


def ratio(numerator, denominator):
    return round(100*numerator/denominator, 2) if denominator else None


ACTIVATION_EVENTS = ('onboarding_completed', 'lesson_started', 'android_lesson_started',
                     'section_completed', 'lesson_completed', 'book_lesson_completed')


def activation_query(*conditions, since, now):
    """Rows of the activation funnel: (event, account, time, payload prefix).

    Only accounts with an onboarding anchor under the same conditions are
    read: the funnel ignores every other account, and their lesson rows would
    only fill the detail limit."""
    # Uncorrelated: the inner FROM shadows the outer tables, so `conditions`
    # bind to the anchor row exactly as they bind to each funnel row.
    onboarded = (select(User.id).select_from(Event).join(User, owner(Event))
        .where(Event.event_name == 'onboarding_completed', *conditions,
               *_window(Event.created_at, since, now)).correlate(None))
    return (select(Event.event_name, User.id, Event.created_at, func.substr(Event.payload_json, 1, PAYLOAD_LIMIT+1))
        .select_from(Event).join(User, owner(Event)).where(Event.event_name.in_(ACTIVATION_EVENTS),
            User.id.in_(onboarded), *conditions, *_window(Event.created_at, since, now))
        .order_by(Event.created_at, Event.id))


def activation_values(rows, *, now):
    """(activation, direct_activation): lesson start within 2 minutes of the
    onboarding anchor, for every cohort and for `direct_start_v1`."""
    if rows is None:
        return None, None
    funnel = _activation_funnel(rows, now=now)
    def values(cohort):
        return {'eligible': cohort['lesson_started_eligible'], 'started': cohort['lesson_started_2m'],
                'percent': ratio(cohort['lesson_started_2m'], cohort['lesson_started_eligible'])}
    direct = funnel['variants'].get('direct_start_v1')
    return values(funnel), values(direct) if direct else None


def owner(model, telegram_column='telegram_id'):
    return and_(analytics_user_join(model, telegram_column=telegram_column),
        or_(model.user_id.is_not(None), getattr(model, telegram_column)>0))


async def bounded_rows(db, query, *, payload_index=None):
    """A sentinel refuses incomplete metrics. Never silently calculate a sample."""
    rows=(await db.execute(query.limit(DETAIL_LIMIT+1))).all()
    if len(rows)>DETAIL_LIMIT:
        return None
    if payload_index is not None and any(len(row[payload_index] or '')>=PAYLOAD_LIMIT+1 for row in rows):
        return None
    return [tuple(row) for row in rows]


def shift(db, column, days):
    if db.get_bind().dialect.name=='postgresql':
        return column+timedelta(days=days)
    return func.datetime(column, f'+{days} days')


def returned_accounts(account, *conditions, evidence):
    """Accounts with any of the `evidence` EXISTS clauses, as a subquery.

    Each clause is its own WHERE EXISTS, which PostgreSQL plans as a semi-join
    over the whole cohort. Inside an aggregate FILTER (or OR-ed together) an
    EXISTS runs once per account: all time on 1M events took 8 s per window and
    hit the 5 s statement timeout (audit 2026-11-13). The union counts an
    account once."""
    selects=[select(account).where(*conditions,clause) for clause in evidence]
    return (selects[0] if len(selects)==1 else union(*selects)).subquery()


async def _cohort_returns(db, evidence, *, since, now, windows=(1,7), member=None):
    """Accounts registered in the matured cohort, and those with evidence in
    their Dn window (24n to 24n+24 h after registration). One query per window.
    `evidence(low, high)` returns EXISTS clauses correlated to `User`;
    `member(low)`, when given, an EXISTS an account needs to be in the
    cohort at all; `low` is the start of its window."""
    result={}
    for days in windows:
        end=now-timedelta(days=days+1)
        start=end-(now-since) if since else None
        cohort=(User.created_at<=end,*([User.created_at>start] if start else []),
                *([member(shift(db,User.created_at,days))] if member else []))
        returned=returned_accounts(User.id,*cohort,
            evidence=evidence(shift(db,User.created_at,days),shift(db,User.created_at,days+1)))
        eligible,count=(await db.execute(select(select(func.count(User.id)).where(*cohort).scalar_subquery(),
            select(func.count()).select_from(returned).scalar_subquery()))).one()
        result[f'd{days}']={'eligible':eligible,'returned':count,'percent':ratio(count,eligible),
            'cohort_start':start.isoformat() if start else None,'cohort_end':end.isoformat()}
    return result


async def retention(db, *, since, now):
    """`course_open`: a Mini App or PWA course-map open (A3 + A4), among
    registered accounts that opened the course map at least once by `now`.
    Android-, Desktop- and bot-only accounts never write `miniapp_opened`;
    in the cohort they could only lower the rate."""
    def opened(*window):
        return select(Event.id).where(owner(Event), Event.event_name=='miniapp_opened',
            *window, Event.created_at<=now).correlate(User).exists()
    return await _cohort_returns(db, lambda low, high: (opened(Event.created_at>=low, Event.created_at<high),),
        since=since, now=now, member=lambda low: opened())


async def return_retention(db, *, since, now):
    """D5: any verified return on any client; one account counts once."""
    def evidence(low, high):
        window=(Event.event_name.in_(RETURN_OPEN_EVENTS+RETURN_LEARNING_EVENTS),
            Event.created_at>=low, Event.created_at<high, Event.created_at<=now)
        # `owner(Event)` as two EXISTS: with its OR the planner intersects the
        # created_at index for every account (EXPLAIN ANALYZE, task 5.1).
        owned=select(Event.id).where(Event.user_id==User.id, *window).correlate(User).exists()
        legacy=select(Event.id).where(Event.user_id.is_(None), Event.telegram_id==User.telegram_id,
            Event.telegram_id>0, *window).correlate(User).exists()
        # Voice auto-starts and can end with no turn: only a spoken turn counts,
        # at its own time. A session counts as a whole only when it started and
        # ended inside the window, so none of its turns can fall outside it.
        turn=(AIUsageEvent.source.in_(VOICE_TURN_USAGE_SOURCES), AIUsageEvent.created_at>=low,
            AIUsageEvent.created_at<high, AIUsageEvent.created_at<=now)
        voice_turn=select(AIUsageEvent.id).where(AIUsageEvent.user_id==User.id, *turn).correlate(User).exists()
        legacy_turn=select(AIUsageEvent.id).where(AIUsageEvent.user_id.is_(None),
            AIUsageEvent.user_telegram_id==User.telegram_id, AIUsageEvent.user_telegram_id>0, *turn).correlate(User).exists()
        voice=select(Voice.id).where(owner(Voice,'user_telegram_id'), Voice.turn_count>0,
            Voice.started_at>=low, Voice.ended_at.is_not(None), Voice.ended_at<high,
            Voice.ended_at<=now).correlate(User).exists()
        return owned, legacy, voice_turn, legacy_turn, voice
    # ALR-02: D14 and D30 on this cross-app series only; the legacy course-open
    # series and the platform return series keep D1 and D7.
    return await _cohort_returns(db, evidence, since=since, now=now, windows=RETURN_WINDOWS)


# ALR-02: lifecycle from the same D5 evidence over rolling 24-hour days.
RETURN_WINDOWS = (1, 7, 14, 30)
LIFECYCLE_DAYS = 30
LIFECYCLE_STATES = ('new', 'current', 'reactivated', 'at_risk', 'dormant')


def _verified_use(now, low, *, user_id=None):
    """(account, time) rows of D5 evidence in [low, now], one UNION ALL
    branch per owner path, so each is a range scan without an OR join."""
    names=RETURN_OPEN_EVENTS+RETURN_LEARNING_EVENTS
    event=(Event.event_name.in_(names), Event.created_at>=low, Event.created_at<=now)
    turn=(AIUsageEvent.source.in_(VOICE_TURN_USAGE_SOURCES), AIUsageEvent.created_at>=low, AIUsageEvent.created_at<=now)
    voice=(Voice.turn_count>0, Voice.started_at>=low, Voice.ended_at.is_not(None), Voice.ended_at<=now)
    # Scope at each source, not only after aggregating the global union.
    def scope(column):
        return (column==user_id,) if user_id is not None else ()
    return union_all(
        select(Event.user_id.label('account'), Event.created_at.label('at')).where(Event.user_id.is_not(None), *event, *scope(Event.user_id)),
        select(User.id, Event.created_at).select_from(Event).join(User, and_(Event.user_id.is_(None),
            Event.telegram_id==User.telegram_id, Event.telegram_id>0)).where(*event, *scope(User.id)),
        select(AIUsageEvent.user_id, AIUsageEvent.created_at).where(AIUsageEvent.user_id.is_not(None), *turn, *scope(AIUsageEvent.user_id)),
        select(User.id, AIUsageEvent.created_at).select_from(AIUsageEvent).join(User, and_(
            AIUsageEvent.user_id.is_(None), AIUsageEvent.user_telegram_id==User.telegram_id,
            AIUsageEvent.user_telegram_id>0)).where(*turn, *scope(User.id)),
        select(Voice.user_id, Voice.ended_at).where(Voice.user_id.is_not(None), *voice, *scope(Voice.user_id)),
        select(User.id, Voice.ended_at).select_from(Voice).join(User, and_(Voice.user_id.is_(None),
            Voice.user_telegram_id==User.telegram_id, Voice.user_telegram_id>0)).where(*voice, *scope(User.id)),
    ).subquery('verified_use')


def _lifecycle_week_counts(now, *, user_id=None):
    day=timedelta(days=1)
    use=_verified_use(now, now-LIFECYCLE_DAYS*day, user_id=user_id)
    bucket=case(*[(use.c.at>=now-(k+1)*day, k) for k in range(LIFECYCLE_DAYS)])
    days=select(use.c.account, bucket.label('k')).distinct().subquery('use_days')
    def count_days(low, high):
        return func.sum(case((and_(days.c.k>=low, days.c.k<high), 1), else_=0))
    return select(days.c.account, count_days(0,1).label('d0'), count_days(0,7).label('w0'),
        count_days(7,14).label('w1'), count_days(14,21).label('w2')).group_by(days.c.account).subquery('use_weeks')


def _lifecycle_states(now, w0, w1, used):
    new=User.created_at>now-timedelta(days=7)
    older=~new
    return {
        'new': new,
        'current': and_(older, w0>0, w1>0),
        'reactivated': and_(older, w0>0, w1==0),
        'at_risk': and_(older, w0==0, used),
        'dormant': and_(older, ~used),
    }


async def learner_lifecycle_for(db, user_id, now):
    """Read one canonical account's state with the same D5 evidence, never global counts."""
    if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id < 1:
        return None
    per=_lifecycle_week_counts(now,user_id=user_id)
    w0, w1=(func.coalesce(per.c[name],0) for name in ('w0','w1'))
    states=_lifecycle_states(now,w0,w1,per.c.account.is_not(None))
    state=case(*[(condition,key) for key,condition in states.items()])
    return await db.scalar(select(state).select_from(User).outerjoin(per,per.c.account==User.id)
                           .where(User.id==user_id,User.created_at<=now))


async def learner_lifecycle(db, *, now):
    """ALR-02: every account registered by `now` in exactly one state, from
    verified use (D5) in the last 30 rolling 24-hour days. Day k of a row is
    the k with now-(k+1)*24h <= t < now-k*24h (t = now is day 0); week 0 is
    days 0-6, week 1 days 7-13, week 2 days 14-20. One statement: distinct
    (account, day) pairs, per-account day counts, one aggregate over users."""
    day=timedelta(days=1)
    per=_lifecycle_week_counts(now)
    d0, w0, w1, w2=(func.coalesce(per.c[name],0) for name in ('d0','w0','w1','w2'))
    used=per.c.account.is_not(None)
    predicates=_lifecycle_states(now,w0,w1,used)
    settled=User.created_at<=now-14*day
    count=lambda *conditions: func.count(User.id).filter(and_(*conditions))
    row=(await db.execute(select(func.count(User.id), count(predicates['new']),
        count(predicates['current']), count(predicates['current'], w0<w1), count(predicates['reactivated']),
        count(predicates['at_risk']), count(predicates['dormant']),
        count(d0>0), count(w0>0), count(used),
        count(settled, w1>0, w2>0), count(settled, w1>0, w2>0, w0>0),
        count(settled, w1==0), count(settled, w1==0, w0>0))
        .select_from(User).outerjoin(per, per.c.account==User.id).where(User.created_at<=now))).one()
    (accounts, new_n, current, declining, reactivated, at_risk, dormant, dau, wau, mau,
     current_base, current_kept, lapsed_base, lapsed_back)=(int(value or 0) for value in row)
    states=dict(zip(LIFECYCLE_STATES, (new_n, current, reactivated, at_risk, dormant)))
    return {
        'accounts': accounts,
        'states': {key: {'accounts': value, 'percent': ratio(value, accounts)} for key, value in states.items()},
        'declining': {'accounts': declining, 'percent': ratio(declining, current)},
        'active': {'dau': dau, 'wau': wau, 'mau': mau, 'dau_mau_percent': ratio(dau, mau)},
        'current_retention': {'eligible': current_base, 'retained': current_kept, 'percent': ratio(current_kept, current_base)},
        'reactivation': {'eligible': lapsed_base, 'returned': lapsed_back, 'percent': ratio(lapsed_back, lapsed_base)},
        'window_days': LIFECYCLE_DAYS, 'as_of': now.isoformat(),
    }


# ALR-01: a learner enters the learner-weighted mean only after this many
# on-time reviews, so one lucky answer does not weigh as much as a month.
KNOWLEDGE_MIN_REVIEWS = 5
KNOWN_TIMINGS = ('early', 'due', 'late', 'break')


def _recall(correct, wrong, **extra):
    reviews = correct + wrong
    return {'reviews': reviews, 'correct': correct, 'percent': ratio(correct, reviews), **extra}


def _graded_by(source):
    if source == 'practice':
        return 'client'
    return 'server' if source in SERVER_GRADED_SOURCES else 'unknown'


async def knowledge_retention(db, *, since, now):
    """ALR-01 Knowledge Retention from the bounded SRS review evidence.

    Headline: recall at on-time scheduled reviews (box 1 or higher, timing
    `due`). Review days are the learner's local days; the window uses UTC
    dates, so a day at either edge can shift by one. Grouped counts only: no
    learner identity or word leaves the queries. None when the period has no
    evidence, never a fabricated zero.
    """
    window = [Review.review_day <= now.date(), *([Review.review_day >= since.date()] if since else [])]
    groups = (await db.execute(select(Review.source, Review.box_before, Review.timing,
        func.sum(Review.correct_count), func.sum(Review.wrong_count)).where(*window)
        .group_by(Review.source, Review.box_before, Review.timing))).all()
    if not groups:
        return None
    on_time = and_(Review.timing == 'due', Review.box_before >= 1)
    learners = (await db.execute(select(func.count(func.distinct(Review.user_id)),
        func.count(func.distinct(Review.user_id)).filter(on_time),
        *(func.count(func.distinct(Review.user_id)).filter(Review.timing == 'due', Review.box_before == box)
          for box in range(1, len(WORD_MASTERY_INTERVALS)))).where(*window))).one()
    # First retained day of the whole table (the key leads with the day): how
    # much history a long window can hold, at most the retention period.
    first_day = await db.scalar(select(func.min(Review.review_day)))
    per_learner = (select(func.sum(Review.correct_count).label('correct'), func.sum(Review.wrong_count).label('wrong'))
        .where(*window, on_time).group_by(Review.user_id)
        .having(func.sum(Review.correct_count + Review.wrong_count) >= KNOWLEDGE_MIN_REVIEWS).subquery())
    weighted, mean = (await db.execute(select(func.count(),
        func.avg(100.0 * per_learner.c.correct / (per_learner.c.correct + per_learner.c.wrong))))).one()

    def total(match):
        correct = sum(int(c or 0) for source, box, timing, c, w in groups if match(source, box, timing))
        wrong = sum(int(w or 0) for source, box, timing, c, w in groups if match(source, box, timing))
        return correct, wrong

    def due(box=None, source=None):
        return total(lambda s, b, t: t == 'due' and b >= 1 and (box is None or b == box)
                     and (source is None or s == source))

    known = sum(total(lambda s, b, t: t in KNOWN_TIMINGS))
    early = sum(total(lambda s, b, t: t == 'early'))
    sources = sorted({source for source, *_ in groups})
    return {
        'on_time': _recall(*due(), learners=learners[1]),
        'learner_mean': {'learners': weighted, 'min_reviews': KNOWLEDGE_MIN_REVIEWS,
                         'percent': round(float(mean), 2) if weighted and mean is not None else None},
        'by_interval': [_recall(*due(box=box), box=box, days=WORD_MASTERY_INTERVALS[box], learners=learners[1 + box])
                        for box in range(1, len(WORD_MASTERY_INTERVALS))],
        'late_return': _recall(*total(lambda s, b, t: t in ('late', 'break'))),
        'new_words': _recall(*total(lambda s, b, t: t == 'new')),
        'early_share': {'early': early, 'known_reviews': known, 'percent': ratio(early, known)},
        'by_source': [_recall(*due(source=source), source=source, graded_by=_graded_by(source))
                      for source in sources],
        'learners': learners[0], 'collected_since': first_day.isoformat() if first_day else None,
        'retention_days': REVIEW_EVIDENCE_RETENTION_DAYS,
    }


async def practice_section_use(db, *, since, now, platform=None):
    """Quests hub Stage 1: opened Practice sections per learner, one statement.

    `returned` counts learners who opened the section on two or more UTC days.
    `from_hub` counts learners who reached it from the Practice screen, so its
    share of `hub` learners is comparable between the Practice cards. `platform` narrows
    to that route's own `source`. `training_since` is the first voice call opened from a
    card: from then on Practice and AI Voice are one tab, Trenirovka, for some learners,
    so the voice row has a share and `hub` counts both. None before the first record: a client that
    does not report yet must not read as zero use."""
    sources=[PRACTICE_SOURCES[platform]] if platform else list(PRACTICE_SOURCES.values())
    recorded=(Event.event_name==PRACTICE_OPEN_EVENT,Event.source.in_(sources))
    first=await db.scalar(select(func.min(Event.created_at)).where(*recorded,Event.created_at<=now))
    if first is None:
        return None
    training_since=await db.scalar(select(func.min(Event.created_at)).where(*recorded,Event.created_at<=now,
        Event.payload_json=='{"section":"voice","entry":"hub"}'))
    cards=HUB_CARDS|({'voice'} if training_since else set())
    # The writer sets `user_id` and builds the payload with `section` first.
    section=case(*[(Event.payload_json.startswith(f'{{"section":"{key}",',autoescape=True),key)
                   for key in PRACTICE_SECTIONS],else_=None)
    learner=(select(Event.user_id.label('account'),section.label('section'),func.count(Event.id).label('opens'),
            func.count(func.distinct(func.date(Event.created_at))).label('days'),
            func.count(Event.id).filter(Event.payload_json.endswith('"entry":"hub"}',autoescape=True)).label('hub'))
        .where(*recorded,Event.user_id.is_not(None),*_window(Event.created_at,since,now))
        .group_by(Event.user_id,section)).subquery()
    rows=(await db.execute(select(learner.c.section,func.count(),func.sum(learner.c.opens),
            func.count().filter(learner.c.days>=2),func.count().filter(learner.c.hub>0))
        .where(learner.c.section.is_not(None)).group_by(learner.c.section))).all()
    found={key:values for key,*values in rows}
    visitors=int(found.get('hub',(0,))[0])
    sections=[]
    for key in PRACTICE_SECTIONS:
        learners,opens,returned,from_hub=(int(value or 0) for value in found.get(key,(0,0,0,0)))
        sections.append({'key':key,'learners':learners,'opens':opens,'returned':returned,
            'from_hub':from_hub if key in cards else None,
            'hub_percent':ratio(from_hub,visitors) if key in cards else None})
    return {'sections':sections,'collected_since':_iso(first),'training_since':_iso(training_since)}


def foundation_summary(rows, *, now):
    if rows is None:
        return None
    f=build_foundation_metrics(rows,now=now)
    return {'started_users':f['started_users'],'completed_users':f['completed_users'],
        'completion_percent':ratio(f['completed_users'],f['started_users']),
        'first_attempt':{'objectives':f['first_attempt']['objectives'],'correct':f['first_attempt']['correct'],
            'percent':ratio(f['first_attempt']['correct'],f['first_attempt']['objectives'])},
        'checkpoint':{'eligible':f['checkpoint_to_paywall']['checkpoint_users'],'reached':f['checkpoint_to_paywall']['paywall_users'],
            'percent':ratio(f['checkpoint_to_paywall']['paywall_users'],f['checkpoint_to_paywall']['checkpoint_users'])},
        'parts':[{'part':v['part'],'completed_users':v['completed_users']} for v in f['parts']]}


def foundation_query(*conditions, since, now):
    return (select(Event.event_name,User.id,Event.source,Event.level,
        Event.lesson_order,func.substr(Event.payload_json,1,PAYLOAD_LIMIT+1),Event.created_at)
        .select_from(Event).join(User,owner(Event)).where(Event.event_name.in_(FOUNDATION_FUNNEL_EVENT_NAMES),
            *conditions,*_window(Event.created_at,since,now)).order_by(Event.created_at,Event.id))


async def learning_metrics(db, *, period, since, now):
    # Historical detail intentionally retains the existing 30-day all-time cap.
    detail_since=since or now-timedelta(days=30)
    paid=_user_segment_clause('paid',now=now)
    denominators=(await db.execute(select(func.count(User.id).filter(paid),func.count(User.id).filter(~paid))
        .where(User.created_at<=now))).one()
    features=[]
    groups=(('lessons',Event,('lesson_started','android_lesson_started','section_started')),
        ('tests',Event,('test_started','test_completed')),('practice',Event,('training_started','training_completed','android_practice_started','android_practice_completed')),
        ('mistakes',Event,('mistake_review_started','mistake_review_completed')),
        ('ai',AIUsageEvent,None),('voice',Voice,None))
    for key,model,names in groups:
        column=Voice.started_at if model is Voice else model.created_at
        tid='user_telegram_id' if model in (AIUsageEvent,Voice) else 'telegram_id'
        conditions=_window(column,detail_since,now)
        if names:conditions.append(model.event_name.in_(names))
        # Telegram Q&A writes source qa; the Android tutor writes assistant_answer once per answer.
        if model is AIUsageEvent:conditions.append(model.source.in_(AI_FEATURE_SOURCES))
        values=(await db.execute(select(func.count(func.distinct(User.id)).filter(paid),
            func.count(func.distinct(User.id)).filter(~paid)).select_from(model).join(User,owner(model,tid))
            .where(*conditions,User.created_at<=now))).one()
        features.append({'key':key,'paid':values[0],'free':values[1]})
    # No message contents, provider histories, answers or corrections are read.
    messages,chat_users=(await db.execute(select(func.count(Message.id),func.count(func.distinct(Message.user_id)))
        .where(Message.role=='user',Message.content_type=='text',*_window(Message.created_at,detail_since,now)))).one()
    voice_rows=await bounded_rows(db,select(Voice.started_at,Voice.ended_at).where(
        Voice.status=='completed',Voice.turn_count>0,Voice.ended_at<=now,*_window(Voice.started_at,detail_since,now)))
    durations=[seconds for start,end in voice_rows for seconds in [_duration_seconds(start,end)] if seconds] if voice_rows is not None else None
    # Only Mini App sessions (ids the client sent); server-made ids are not sessions.
    # Restrict before the sentinel read: unrelated server IDs must not exhaust
    # the client-session limit. Canonical ownership also joins legacy anchors.
    client_sessions=select(User.id.label('account'),Event.session_id.label('session'))\
        .select_from(Event).join(User,owner(Event)).where(
            Event.event_name.in_(SESSION_ANCHOR_EVENTS),Event.session_id.is_not(None),Event.session_id!='',
            *[~Event.session_id.startswith(prefix,autoescape=True) for prefix in SERVER_SESSION_PREFIXES],
            *_window(Event.created_at,detail_since,now)).distinct().subquery()
    session_rows=await bounded_rows(db,select(User.id,Event.session_id,Event.event_name,Event.created_at)
        .select_from(Event).join(User,owner(Event)).join(client_sessions,and_(
            client_sessions.c.account==User.id,client_sessions.c.session==Event.session_id)).where(
            *_window(Event.created_at,detail_since,now)).order_by(Event.created_at,Event.id))
    sessions,session_durations=_miniapp_session_durations(_client_session_rows(session_rows)) if session_rows is not None else (None,None)
    # Android starts pair with the next Android completion of the same lesson
    # (lesson_session_column); every other start still pairs by session.
    lesson_rows=await bounded_rows(db,select(User.id,Event.level,Event.lesson_id,Event.lesson_order,lesson_session_column(Event),
        Event.event_name,Event.created_at).select_from(Event).join(User,owner(Event)).where(
            Event.event_name.in_(('lesson_started','android_lesson_started','lesson_completed','book_lesson_completed')),
            *_window(Event.created_at,detail_since-timedelta(hours=8),now)).order_by(Event.created_at,Event.id))
    lesson_durations=_lesson_attempt_durations(lesson_rows,completion_since=detail_since) if lesson_rows is not None else None
    activation_rows=await bounded_rows(db,activation_query(since=detail_since,now=now),payload_index=3)
    activation,direct_activation=activation_values(activation_rows,now=now)
    foundation_rows=await bounded_rows(db,foundation_query(since=detail_since,now=now),payload_index=5)
    foundation=foundation_summary(foundation_rows,now=now)
    completed=select(User.id,Event.level,Event.lesson_order).select_from(Event).join(User,owner(Event)).where(
        Event.event_name.in_(('lesson_completed','book_lesson_completed','android_lesson_completed')),Event.lesson_order.is_not(None),
        *_window(Event.created_at,since,now)).distinct().subquery()
    completed_lessons=int(await db.scalar(select(func.count()).select_from(completed)) or 0)
    result=await overall_activity_metrics(db,since=since,now=now)
    result.update({'retention':await retention(db,since=since,now=now),
        'return_retention':await return_retention(db,since=since,now=now),
        'knowledge_retention':await knowledge_retention(db,since=since,now=now),
        'lifecycle':await learner_lifecycle(db,now=now),'features':features,
        'practice_sections':await practice_section_use(db,since=detail_since,now=now),
        'feature_denominators':{'paid':denominators[0],'free':denominators[1]},'activation':activation,
        'direct_activation':direct_activation,'completed_user_lessons':completed_lessons,
        'foundation':foundation,'chat':{'messages':messages,'accounts':chat_users,'average':round(messages/chat_users,2) if chat_users else None},
        'voice_minutes':round(sum(durations)/60,2) if durations is not None else None,
        'session_seconds':round(sum(session_durations)/len(session_durations)) if session_durations else None,
        'sessions':sessions,'lesson_seconds':round(sum(lesson_durations)/len(lesson_durations)) if lesson_durations else None,
        'timed_lessons':len(lesson_durations) if lesson_durations is not None else None,
        'detail_since':detail_since.isoformat(),'detail_row_limit':DETAIL_LIMIT,
        'detail_limited':any(v is None for v in (durations,session_rows,lesson_rows,activation_rows,foundation_rows))})
    return result


FUNNEL_TRANSPORTS = {'android': 'android', 'telegram': 'telegram', 'iphone_pwa': 'iphone_pwa'}


def checkout_transport(platform):
    """Server-set payload marker of an opening. Caller text is JSON-escaped, so
    a quoted key cannot be injected through mode, source or attempt values."""
    return Funnel.payload_json.like(f'%"transport": "{FUNNEL_TRANSPORTS[platform]}"%')


async def funnel_metrics(db, *, since, now, platform='overall'):
    scoped=platform!='overall'
    # Activity families have no platform predicate; a platform view omits them.
    result={} if scoped else await overall_activity_metrics(db,since=since,now=now)
    names=('checkout_opened','payment_screenshot_submitted','payment_approved')
    payment_owner=select(Payment.id).where(Payment.id==Funnel.payment_id,_payment_user_join(),
        (Funnel.event_name!='payment_approved') | (Payment.payment_status=='approved')).correlate(Funnel,User).exists()
    # Only a base opening starts an attempt; stage, receipt and approval rows
    # attach to that owner's attempt, so scoping the opening scopes the attempt.
    opening=[or_(Funnel.event_name!='checkout_opened',Funnel.payload_json.like('%"stage":%'),
        checkout_transport(platform))] if scoped else []
    rows=await bounded_rows(db,select(Funnel.event_name,User.id,Funnel.payment_id,
        func.substr(Funnel.payload_json,1,PAYLOAD_LIMIT+1),Funnel.created_at)
        .select_from(Funnel).join(User,owner(Funnel)).where(Funnel.event_name.in_(names),
            (Funnel.event_name=='checkout_opened') | payment_owner,*opening,
            *_window(Funnel.created_at,since,now)).order_by(Funnel.created_at,Funnel.id),payload_index=3)
    if scoped:
        # Rows written before the route-owned marker stay in Overall only.
        first=await db.scalar(select(func.min(Funnel.created_at)).where(
            Funnel.event_name=='checkout_opened',checkout_transport(platform),Funnel.created_at<=now))
        result['attributed_since']={'attempt_funnel':first.isoformat() if first else None}
    if rows is None:
        result['attempt_funnel']=None
    else:
        f=_payment_attempt_funnel(rows)
        steps=[{'key':s['key'],'accounts':s['users']} for s in f['steps']]
        result['attempt_funnel']={'attempts':f['attempts'],'collecting':f['collecting'],'steps':steps,
            'drops':[{'from':a['key'],'to':b['key'],'lost':max(0,a['accounts']-b['accounts']),
                'percent':ratio(max(0,a['accounts']-b['accounts']),a['accounts'])} for a,b in zip(steps,steps[1:])]}
    return result
