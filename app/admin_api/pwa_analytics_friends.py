"""Course friends for the owner, from `course_friendships` itself (Overall only)."""
from datetime import timedelta

from sqlalchemy import and_, func, select, union_all
from sqlalchemy.orm import aliased

from app.admin_api.pwa_analytics_learning import ratio
from app.admin_api.pwa_metrics import _window
from app.db.models.course_friendship import CourseFriendship as Pair
from app.db.models.course_xp_event import CourseXpEvent as Xp
from app.db.models.user import User
from app.services.course_friends_service import ENDED_RETENTION, FRIENDS, LEARNING_ACTIVITY_TYPES

SOURCES = ('rating', 'link')


async def friends_metrics(db, *, since, now):
    """Requests of the period and friendships as they are now.

    A pair is one row and belongs to no platform. Requests are read for at most
    the time an ended row is kept, so refused ones are not missing from the
    share of accepted ones. Counts only: no pair or learner leaves the queries.
    None while nobody has used Friends, never a made-up zero.
    """
    if await db.scalar(select(Pair.id).limit(1)) is None:
        return None
    start = max(since or now - ENDED_RETENTION, now - ENDED_RETENTION)
    accepted = and_(Pair.accepted_at >= Pair.requested_at, Pair.accepted_at <= now)
    asked = {source: (sent, yes) for source, sent, yes in (await db.execute(
        select(Pair.source, func.count(), func.count().filter(accepted))
        .where(*_window(Pair.requested_at, start, now)).group_by(Pair.source))).all()}
    by_source = [{'key': key, 'sent': sent, 'accepted': yes, 'percent': ratio(yes, sent)}
                 for key, (sent, yes) in ((key, asked.get(key, (0, 0))) for key in SOURCES)]
    sent, yes = (sum(row[key] for row in by_source) for key in ('sent', 'accepted'))

    people = union_all(*(select(column.label('account')).where(Pair.status == FRIENDS)
                         for column in (Pair.user_low_id, Pair.user_high_id))).subquery()
    friendships = await db.scalar(select(func.count()).select_from(Pair).where(Pair.status == FRIENDS))
    learners = await db.scalar(select(func.count(func.distinct(people.c.account))))
    active, with_friend = (await db.execute(select(
        func.count(), func.count().filter(User.id.in_(select(people.c.account))))
        .select_from(User).where(*_window(User.last_active_at, now - timedelta(days=30), now)))).one()

    # Both have a learning result on one day after they became friends.
    low, high = aliased(Xp), aliased(Xp)
    together = await db.scalar(select(func.count(func.distinct(Pair.id))).select_from(Pair)
        .join(low, low.user_id == Pair.user_low_id)
        .join(high, and_(high.user_id == Pair.user_high_id, high.activity_date == low.activity_date))
        .where(Pair.status == FRIENDS, *(condition for xp in (low, high) for condition in (
            xp.activity_type.in_(LEARNING_ACTIVITY_TYPES), xp.created_at >= Pair.accepted_at,
            *_window(xp.created_at, start, now)))))
    return {
        'since': start.isoformat(),
        'requests': {'sent': sent, 'accepted': yes, 'percent': ratio(yes, sent), 'by_source': by_source},
        'friendships': friendships, 'learners': learners,
        'active': {'accounts': active, 'with_friend': with_friend, 'percent': ratio(with_friend, active)},
        'studied_together': together,
    }
