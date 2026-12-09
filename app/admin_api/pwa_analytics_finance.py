"""Aggregate-only finance and source lineage; no raw payment history export."""
from datetime import timedelta

from sqlalchemy import Float, String, and_, case, cast, func, literal, or_, select

from app.admin_api.pwa_analytics import _known
from app.admin_api.pwa_metrics import _window
from app.db.models.ai_usage import AIUsageEvent as Usage
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.services.admin_analytics_identity import analytics_user_join
from app.services.public_site_analytics_service import SIGNUP_DECLARED_SOURCES
from app.db.models.lava import LavaInvoice
from app.db.models.payment import Payment
from app.db.models.portfolio import PortfolioTransaction as Ledger
from app.db.models.public_site_traffic import PublicSiteTrafficDaily as Traffic, PUBLIC_SITE_TRAFFIC_SOURCES
from app.db.models.subscription_entry_event import SubscriptionEntryEvent as Entry
from app.db.models.user import User
from app.services.admin_miniapp_service import _payment_user_join
from app.services.hsk30_unlock_service import HSK30_UNLOCK_PLAN_TYPE
from app.services.subscription_currency_service import DEFAULT_USD_CNY_RATE, DEFAULT_VISA_LOCAL_RATES
from app.services.subscription_entry_analytics_service import SubscriptionEntryAnalyticsService as Sources

TJS_RATE=float(DEFAULT_VISA_LOCAL_RATES['tjs'])
CNY_RATE=float(DEFAULT_USD_CNY_RATE)
SOURCE_KEYS=tuple(sorted(set(Sources.SOURCE_LABELS)|set(Sources.SOURCE_GROUP_LABELS)|
    {s for values in Sources.SOURCE_GROUP_ALIASES.values() for s in values}))
TIERS=('free','paid_estimate','legacy_estimate','unpriced')
PAYMENT_PLATFORM_SOURCES = {
    "android": ("android",),
    "telegram": ("miniapp", "telegram_bot"),
    "iphone_pwa": ("iphone_pwa", "pwa"),
}
LAVA_PLATFORM_SOURCES = {"android": "android", "telegram": "miniapp", "iphone_pwa": "pwa"}


def source_group(column):
    groups=Sources.SOURCE_GROUP_ALIASES
    return case(*[(column.in_(tuple(aliases)),key) for key,aliases in groups.items()],
        (column.like('android_%'),'android_subscription'),(column.like('desktop_%'),'desktop_subscription'),
        (column.in_(tuple(k for k in SOURCE_KEYS if 'limit' in k)),'limits'),
        (column.in_(tuple(k for k in SOURCE_KEYS if 'voice' in k)),'voice'),
        (column.in_(tuple(k for k in SOURCE_KEYS if 'course' in k or k.startswith('v3_'))),'course'),
        else_='unknown')


def currency_key():
    value=func.lower(func.trim(Payment.currency))
    return case((value.in_(('tjs','somoni','сомони')),'TJS'),(value.in_(('usd','$')),'USD'),
        (value.in_(('cny','¥','yuan','юань')),'CNY'),(value=='uzs','UZS'),(value=='rub','RUB'),else_='unknown')


def usd_expression():
    key=currency_key()
    # lava.top keeps the exact decimal charge (e.g. 7.90) in local_amount;
    # the integer amount column would add/lose cents.
    lava_exact=and_(Payment.payment_method=='lava',Payment.local_currency=='USD',key=='USD',
        Payment.local_amount.is_not(None))
    return case((lava_exact,cast(Payment.local_amount,Float)),
        (key=='TJS',cast(Payment.amount,Float)/TJS_RATE),(key=='USD',cast(Payment.amount,Float)),
        (key=='CNY',cast(Payment.amount,Float)/CNY_RATE),
        (Payment.base_amount>0,cast(Payment.base_amount,Float)/TJS_RATE),else_=None)


def approved_history(now):
    # Namespaced retained histories cannot collide with canonical account IDs.
    owner=case((User.id.is_not(None),literal('user:')+cast(User.id,String)),
        (Payment.user_telegram_id.is_not(None),literal('legacy:')+cast(Payment.user_telegram_id,String)),
        else_=literal('payment:')+cast(Payment.id,String))
    at=func.coalesce(Payment.reviewed_at,Payment.submitted_at)
    return select(Payment.id.label('id'),User.id.label('account'),owner.label('owner'),
        at.label('at'),Payment.submitted_at.label('submitted'),usd_expression().label('usd'),
        currency_key().label('currency'),Payment.amount.label('amount'),
        Payment.source.label('source'),
        case((Payment.payment_method=='lava','lava'),else_='manual').label('channel'),
        func.row_number().over(partition_by=owner,order_by=(at,Payment.id)).label('sequence'))\
        .select_from(Payment).outerjoin(User,_payment_user_join()).where(
            Payment.payment_status=='approved',Payment.plan_type!=HSK30_UNLOCK_PLAN_TYPE,at<=now).subquery()


async def lava_metrics(db, *, since, now, platform="overall"):
    """lava.top lifecycle counts. Refunded/chargeback payments are already
    excluded from approved revenue because their status is not approved."""
    scope = [] if platform == "overall" else [LavaInvoice.source == LAVA_PLATFORM_SOURCES[platform]]
    active=int(await db.scalar(select(func.count(LavaInvoice.id)).where(
        LavaInvoice.kind.in_(('first','external')),LavaInvoice.status=='paid',
        or_(LavaInvoice.subscription_status.is_(None),LavaInvoice.subscription_status=='active'),
        *scope)) or 0)
    row=(await db.execute(select(
        func.count().filter(and_(LavaInvoice.kind=='renewal',LavaInvoice.status=='paid',
                                 *_window(LavaInvoice.paid_at,since,now))),
        func.count().filter(and_(LavaInvoice.kind!='renewal',LavaInvoice.subscription_status=='cancelled',
                                 *_window(LavaInvoice.cancelled_at,since,now))),
        func.count().filter(and_(LavaInvoice.status=='refunded',*_window(LavaInvoice.revoked_at,since,now))),
        func.count().filter(and_(LavaInvoice.status.like('chargeback%'),
                                 *_window(LavaInvoice.updated_at,since,now)))).select_from(LavaInvoice).where(*scope))).one()
    return {'active_subscriptions':active,'renewals':int(row[0] or 0),'cancelled':int(row[1] or 0),
            'refunded':int(row[2] or 0),'chargebacks':int(row[3] or 0)}


async def money_metrics(db, *, since, now, platform="overall"):
    history=approved_history(now)
    where=_window(history.c.at,since,now)
    if platform != "overall":
        # Keep the canonical first-payment history across platforms. Only the
        # final cohort is scoped, so switching clients cannot restart renewals.
        where.append(history.c.source.in_(PAYMENT_PLATFORM_SOURCES[platform]))
    # Averages divide USD revenue only by the payments and payers it contains:
    # an unpriced payment is counted separately, never as a $0 sale (#34).
    priced=history.c.usd.is_not(None)
    count,payers,known_payers,revenue,unpriced,renewals,priced_payers=(await db.execute(select(func.count(),
        func.count(func.distinct(history.c.owner)),func.count(func.distinct(history.c.account)),
        func.coalesce(func.sum(history.c.usd),0),func.count().filter(history.c.usd.is_(None)),
        func.count().filter(history.c.sequence>1),
        func.count(func.distinct(case((priced,history.c.owner))))).where(*where))).one()
    priced_count=count-unpriced
    currencies=(await db.execute(select(history.c.currency,func.sum(history.c.amount),func.count())
        .where(*where).group_by(history.c.currency))).all()
    # Second checkout path: manual receipt vs lava.top auto-subscription.
    channels=(await db.execute(select(history.c.channel,func.count(),func.coalesce(func.sum(history.c.usd),0),
        func.count().filter(history.c.sequence>1)).where(*where).group_by(history.c.channel))).all()
    lava=await lava_metrics(db,since=since,now=now,platform=platform)
    elapsed=(func.extract('epoch',history.c.at-User.created_at) if db.get_bind().dialect.name=='postgresql'
        else (func.julianday(history.c.at)-func.julianday(User.created_at))*86400)
    first_delay=await db.scalar(select(func.avg(elapsed)).select_from(history).join(User,User.id==history.c.account)
        .where(history.c.sequence==1,history.c.at>=User.created_at,*where))
    new_accounts=int(await db.scalar(select(func.count()).select_from(history).where(history.c.sequence==1,
        history.c.account.is_not(None),*where)) or 0)
    revenue=float(revenue)
    payments = {'new_paying_accounts':new_accounts,
        'first_payment_seconds':round(float(first_delay)) if first_delay is not None else None,
        'revenue_usd':round(revenue,4),'unpriced_payments':unpriced,'payments':count,'paying_histories':payers,
        'canonical_payers':known_payers,'renewal_payments':renewals,'first_payments':count-renewals,
        'renewal_percent':round(100*renewals/count,2) if count else None,
        'arppu_usd':round(revenue/priced_payers,4) if priced_payers else None,
        'average_payment_usd':round(revenue/priced_count,4) if priced_count else None,
        'currencies':[{'currency':key,'amount':int(amount),'payments':n} for key,amount,n in currencies if key!='unknown'],
        'unknown_currency_payments':sum(n for key,amount,n in currencies if key=='unknown'),
        'channels':[{'channel':key,'payments':n,'usd':round(float(usd or 0),4),'renewal_payments':repeat}
            for key,n,usd,repeat in sorted(channels,key=lambda row:row[0])],
        'lava':lava,
        'usd_basis':{'tjs_per_usd':TJS_RATE,'cny_per_usd':CNY_RATE,'fallback':'stored base_amount TJS',
            'estimate':True,'ai':'stored cost_usd at event write; not provider invoice'},
        'grains':{'payer':'canonical account or separate retained orphan history','renewal':'approved subscription payment after first historical payment; not cohort churn'}}
    if platform != "overall":
        # AI costs, the ledger and active-account denominators have no trusted
        # client dimension. Do not query them or emit Overall values here.
        return payments

    ai=(await db.execute(select(func.count(),func.coalesce(func.sum(Usage.cost_usd),0),
        func.coalesce(func.sum(Usage.total_tokens),0)).where(*_window(Usage.created_at,since,now)))).one()
    # Validate model names as product identifiers, never echo arbitrary stored text.
    import re
    tier=_known(Usage.billing_tier,TIERS)
    groups=(await db.execute(select(Usage.model,tier,func.count(),
        func.sum(Usage.total_tokens),func.sum(Usage.cost_usd)).where(*_window(Usage.created_at,since,now))
        .group_by(Usage.model,tier).limit(65))).all()
    breakdown=None if len(groups)>64 else [{'model':model if re.fullmatch(r'(?:gemini|gpt|o[134]|text-embedding|whisper|tts)[a-zA-Z0-9._:-]{0,70}',model or '') else 'unknown',
        'tier':tier,'requests':n,'tokens':int(tokens or 0),'usd':round(float(cost or 0),8)} for model,tier,n,tokens,cost in groups]
    tag=func.lower(func.coalesce(Ledger.source,'')+' '+func.coalesce(Ledger.note,''))
    marketing=and_(Ledger.transaction_type=='expense',or_(*[tag.like(pattern) for pattern in
        ('%marketing%','%reklama%','%реклама%','%ads%','%target%','%таргет%','%cac%','%smm%','%traffic%')]))
    manual,expense,tagged=(await db.execute(select(
        func.coalesce(func.sum(Ledger.amount_usd).filter(and_(Ledger.transaction_type=='profit',Ledger.source=='manual_profit')),0),
        func.coalesce(func.sum(Ledger.amount_usd).filter(Ledger.transaction_type=='expense'),0),
        func.coalesce(func.sum(Ledger.amount_usd).filter(marketing),0))
        .where(*_window(Ledger.created_at,since,now)))).one()
    active_since=since or now-timedelta(days=30)
    active=int(await db.scalar(select(func.count()).select_from(User).where(
        *_window(User.last_active_at,active_since,now))) or 0)
    ai_cost=float(ai[1])
    return {**payments, 'tagged_marketing_usd':round(float(tagged),4),
        'tagged_cac_usd':round(float(tagged)/new_accounts,4) if tagged and new_accounts else None,
        'ai_usd':round(ai_cost,8),'ai_requests':ai[0],'tokens':int(ai[2]),'ai_models':breakdown,
        'manual_profit_usd':round(float(manual),4),'expense_usd':round(float(expense),4),
        'net_usd':round(revenue+float(manual)-float(expense)-ai_cost,4),
        'arpu_usd':round(revenue/active,4) if active else None,'active_denominator':active}


async def platform_sources_metrics(db, *, platform, since, now):
    """R3. Entries recorded by this client's own routes (`Entry.client`), from
    the first one; this client's payments (`PAYMENT_PLATFORM_SOURCES`) are
    attributed to the nearest earlier entry on the same client, else unknown.
    Payments before the first entry are left out: no entry could match them.
    Public-site traffic is company-wide, so it is not a platform value."""
    boundary=await db.scalar(select(func.min(Entry.created_at)).where(Entry.client==platform,Entry.created_at<=now))
    result={'entries':None,'attribution':None,'attributed_since':{},
        'attribution_basis':'nearest entry recorded on the same platform at or before payment submission; descriptive, not causal'}
    if boundary is None:
        return result
    result['attributed_since']={'entries':boundary.isoformat(),'attribution':boundary.isoformat()}
    source=source_group(Entry.source)
    owner=case((Entry.user_id.is_not(None),literal('user:')+cast(Entry.user_id,String)),
        (User.id.is_not(None),literal('user:')+cast(User.id,String)),
        else_=literal('legacy:')+cast(Entry.telegram_id,String))
    rows=(await db.execute(select(source,func.count(),func.count(func.distinct(owner)))
        .select_from(Entry).outerjoin(User,and_(Entry.user_id.is_(None),Entry.telegram_id>0,User.telegram_id==Entry.telegram_id))
        .where(Entry.client==platform,*_window(Entry.created_at,since,now)).group_by(source))).all()
    prior=select(source_group(Entry.source)).where(Entry.client==platform,
        ((Entry.user_id==User.id) | (Entry.user_id.is_(None)&(Entry.telegram_id>0)&(Entry.telegram_id==User.telegram_id))),
        Entry.created_at<=Payment.submitted_at).order_by(Entry.created_at.desc(),Entry.id.desc()).limit(1).correlate(Payment,User).scalar_subquery()
    payment_source=func.coalesce(prior,'unknown')
    at=func.coalesce(Payment.reviewed_at,Payment.submitted_at)
    attribution=(await db.execute(select(payment_source.label('source'),func.count(Payment.id),func.sum(usd_expression()))
        .select_from(Payment).outerjoin(User,_payment_user_join()).where(Payment.payment_status=='approved',
            Payment.plan_type!=HSK30_UNLOCK_PLAN_TYPE,Payment.source.in_(PAYMENT_PLATFORM_SOURCES[platform]),
            Payment.submitted_at>=boundary,*_window(at,since,now)).group_by(payment_source))).all()
    result['entries']=[{'source':s,'visits':n,'histories':unique} for s,n,unique in rows]
    result['attribution']=[{'source':s,'payments':n,'usd':round(float(usd or 0),4)} for s,n,usd in attribution]
    return result


async def declared_signup_cohort(db, *, since, now):
    """Mature signup cohorts only; declared campaign labels are not visit attribution.

    Reuse the canonical ownership and approved subscription-payment definitions.
    Each account gets the same half-open seven-day observation window, across
    clients. Starts, retries, pending receipts and HSK3 unlocks do not count.
    No per-account results, raw labels or unique-visitor denominator leave SQL.
    """
    end = now - timedelta(days=7)
    start = end - (now - since) if since is not None else None
    source = User.signup_declared_source
    eligible = (
        source.in_(tuple(sorted(SIGNUP_DECLARED_SOURCES))),
        User.created_at <= end,
        *([User.created_at > start] if start is not None else []),
    )
    # Match existing learning analytics' server-written completion evidence.
    # Exclude legacy unowned rows without a positive Telegram identity.
    lesson_owner = and_(analytics_user_join(Event),
                        or_(Event.user_id.is_not(None), Event.telegram_id > 0))
    payment_at = func.coalesce(Payment.reviewed_at, Payment.submitted_at)
    first_paid = select(func.min(payment_at)).where(
        _payment_user_join(), Payment.payment_status == "approved",
        Payment.plan_type != HSK30_UNLOCK_PLAN_TYPE, payment_at <= now,
    ).correlate(User).scalar_subquery()

    def within_first_week(at):
        if db.get_bind().dialect.name == "postgresql":
            return and_(at >= User.created_at, at < User.created_at + timedelta(days=7))
        return and_(func.julianday(at) >= func.julianday(User.created_at),
                    func.julianday(at) < func.julianday(User.created_at) + 7)

    completed = select(Event.id).where(
        lesson_owner, Event.event_name.in_(("lesson_completed", "book_lesson_completed")),
        within_first_week(Event.created_at),
    ).correlate(User).exists()
    paid = within_first_week(first_paid)
    rows = (await db.execute(select(
        source, func.count(User.id), func.count(User.id).filter(completed),
        func.count(User.id).filter(paid),
    ).where(*eligible).group_by(source))).all()
    result = {
        "state": "available" if rows else "unavailable",
        "reason": None if rows else "no_mature_declared_accounts",
        "basis": "consented declared PWA signup campaign; not verified traffic attribution",
        "cohort_since_exclusive": start.isoformat() if start else None,
        "cohort_through_inclusive": end.isoformat(),
        "observation_days": 7,
        "rows": [],
    }
    for label, accounts, lessons, payments in sorted(rows):
        result["rows"].append({
            "source": label, "registered_accounts": int(accounts),
            "lesson_completed_accounts": int(lessons), "first_approved_pro_accounts": int(payments),
            "lesson_completion_percent": round(100 * lessons / accounts, 2),
            "first_approved_pro_percent": round(100 * payments / accounts, 2),
        })
    return result


async def sources_metrics(db, *, since, now):
    # Collapse unknown/custom source text before it crosses the aggregate boundary.
    source=source_group(Entry.source)
    # Canonical entries need their canonical account in the unique key too.
    # The key uses Entry.user_id directly so contradictory transport metadata wins no ownership.
    owner=case((Entry.user_id.is_not(None),literal('user:')+cast(Entry.user_id,String)),
        (User.id.is_not(None),literal('user:')+cast(User.id,String)),
        else_=literal('legacy:')+cast(Entry.telegram_id,String))
    rows=(await db.execute(select(source,func.count(),func.count(func.distinct(owner)))
        .select_from(Entry).outerjoin(User,and_(Entry.user_id.is_(None),Entry.telegram_id>0,User.telegram_id==Entry.telegram_id))
        .where(*_window(Entry.created_at,since,now)).group_by(source))).all()
    # Existing finance definition: nearest entry at/before submission, with no
    # lookback cutoff. It is historical proximity, never a causal conversion rate.
    prior=select(source_group(Entry.source)).where(
        ((Entry.user_id==User.id) | (Entry.user_id.is_(None)&(Entry.telegram_id>0)&(Entry.telegram_id==User.telegram_id))),
        Entry.created_at<=Payment.submitted_at).order_by(Entry.created_at.desc(),Entry.id.desc()).limit(1).correlate(Payment,User).scalar_subquery()
    payment_source=func.coalesce(prior,'unknown')
    at=func.coalesce(Payment.reviewed_at,Payment.submitted_at)
    attribution=(await db.execute(select(payment_source.label('source'),func.count(Payment.id),func.sum(usd_expression()))
        .select_from(Payment).outerjoin(User,_payment_user_join()).where(Payment.payment_status=='approved',
            Payment.plan_type!=HSK30_UNLOCK_PLAN_TYPE,*_window(at,since,now)).group_by(payment_source))).all()
    traffic_start=now.date()-timedelta(days=(now-since).days-1) if since else None
    traffic=(await db.execute(select(Traffic.source,func.sum(Traffic.visits)).where(
        Traffic.visit_day<=now.date(),*([Traffic.visit_day>=traffic_start] if traffic_start else []))
        .group_by(Traffic.source))).all()
    return {'entries':[{'source':s,'visits':n,'histories':unique} for s,n,unique in rows],
        'attribution':[{'source':s,'payments':n,'usd':round(float(usd or 0),4)} for s,n,usd in attribution],
        'traffic':[{'source':s,'visits':int(n)} for s,n in traffic if s in PUBLIC_SITE_TRAFFIC_SOURCES],
        'attribution_basis':'nearest recorded entry at or before payment submission; all prior history; descriptive, not causal',
        'traffic_grain':'anonymous tagged public-site visits by UTC calendar visit_day; not users or registrations',
        'traffic_since':traffic_start.isoformat() if traffic_start else None,'traffic_timezone':'UTC',
        # Existing tagged entry counts are not a joined acquisition funnel.
        # Keep this contract machine-readable in the private aggregate export;
        # never manufacture a rate or count from independent denominators.
        'website_acquisition_coverage': {
            'tagged_entry_visits': {'state':'available','unit':'visits',
                'scope':'tagged home/download GETs; includes repeat requests; no unique visitors'},
            'organic_search_visits': {'state':'unavailable','reason':'not_instrumented'},
            'ai_referral_visits': {'state':'unavailable','reason':'not_instrumented'},
            'unique_visitors': {'state':'unavailable','reason':'not_instrumented'},
            'all_cta_clicks': {'state':'unavailable','reason':'not_instrumented'},
            'attributed_registrations': {'state':'unavailable','reason':'not_instrumented'},
            'attributed_first_lesson_completions': {'state':'unavailable','reason':'not_instrumented'},
            'attributed_first_paid_accounts': {'state':'unavailable','reason':'not_instrumented'},
            'visitor_to_paid_conversion': {'state':'unavailable','reason':'no_joined_cohort'},
            # The daily cache and R2 store retain snapshots after account erasure.
            # Keep exact cohort counts inside the SQL acceptance helper until
            # disclosure, retention and small-cohort protection are approved.
            'declared_signup_cohort': {'state':'unavailable',
                'reason':'privacy_acceptance_pending','rows':[]},
        }}
