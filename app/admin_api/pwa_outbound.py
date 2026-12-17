"""Reviewed bounded audiences, one stored body, and at-most-once provider attempts."""
import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import JSONResponse
from pydantic import Field, ValidationError, field_validator, model_validator
from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.orm import load_only

from app.admin_api.pwa_access_grants import CommandError, StepId
from app.admin_api.pwa_approval import _utc
from app.admin_api.pwa_google_transport import _PRIVATE_HEADERS, _reply
from app.admin_api.pwa_partners import _authenticate
from app.admin_api.pwa_payment_review import PositiveId, StrictModel
from app.admin_api.pwa_read import read_transaction
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME, _authorized_pwa_owner
from app.admin_api.pwa_step_up import _enabled, _locked_session, consume_step_up_in_mutation, operation_digest
from app.admin_api.pwa_webauthn_transport import _body, _guard_post
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_outbound import (AdminPwaOutboundJob as Job,AdminPwaOutboundRecipient as Recipient,
    AdminPwaOutboundEvent,AdminPwaOutboundDestinationClaim as Claim)
from app.admin_api import pwa_outbound_destinations as destinations_policy
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.user import User
from app.repositories.user_repo import UserRepository
from app.services.bot_block_status_service import BotBlockStatusService

logger=logging.getLogger(__name__)
LANGS=('uz','ru','tj')
MAX_AUDIENCE=1000


def _hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


class MessageTexts(StrictModel):
    uz: Annotated[str,Field(min_length=2,max_length=3500)]
    ru: Annotated[str,Field(min_length=2,max_length=3500)]
    tj: Annotated[str,Field(min_length=2,max_length=3500)]

    @field_validator('uz','ru','tj')
    @classmethod
    def valid_copy(cls,value):
        value=value.strip();value.encode('utf-8')
        if len(value)<2 or len(value.encode('utf-16-le'))//2>3500 or any(ord(c)<32 and c not in '\n\r\t' for c in value):
            raise ValueError('Invalid bounded message copy')
        return value


class MessageFilters(StrictModel):
    languages: Annotated[list[Literal['uz','ru','tj']],Field(max_length=3)]=Field(default_factory=list)
    status: Literal['free','trial','active','expired']|None=None
    track: Literal['hsk20','hsk30']|None=None
    level: Literal['beginner','hsk1','hsk2','hsk3','hsk4','nhsk1','nhsk2','nhsk3']|None=None
    mode: Literal['qa','course']|None=None
    payment_status: Literal['none','pending','approved','rejected']|None=None
    payment_method: Literal['visa','alipay','wechat']|None=None
    plan: Literal['10_days','1_month','3_months']|None=None
    discount: Literal['eligible','used','none']|None=None
    course_promo: Literal['sent','not_sent']|None=None
    activity: Literal['active_7d','inactive_7d','new_7d']|None=None
    # §7 shared platform membership (Penpot "Платформа: …" audience chip).
    platforms: Annotated[list[Literal['pwa','android','telegram']],Field(max_length=3)]=Field(default_factory=list)

    @field_validator('languages')
    @classmethod
    def unique_languages(cls,value):
        if len(value)!=len(set(value)):raise ValueError('Duplicate language')
        return sorted(value)

    @field_validator('platforms')
    @classmethod
    def unique_platforms(cls,value):
        if len(value)!=len(set(value)):raise ValueError('Duplicate platform')
        return [item for item in ('pwa','android','telegram') if item in value]


class MessageScope(StrictModel):
    kind: Literal['direct','broadcast','test']
    user_id: PositiveId|None=None
    filters: MessageFilters=Field(default_factory=MessageFilters)
    # O6–O8: Telegram = Bot chat; Android = Play and Direct together. A
    # Telegram-only job keeps the original recipient-only contract.
    destinations: Annotated[list[Literal['telegram','pwa','android']],Field(min_length=1,max_length=3)]=Field(
        default_factory=lambda:['telegram'])
    delivery: Literal['once','all_selected']='once'

    @field_validator('destinations')
    @classmethod
    def canonical_destinations(cls,value):
        if len(value)!=len(set(value)):raise ValueError('Duplicate destination')
        return [d for d in destinations_policy.DESTINATIONS if d in value]

    @model_validator(mode='after')
    def exact_scope(self):
        if (self.kind=='direct')!=(self.user_id is not None):raise ValueError('Direct message requires canonical target')
        if self.kind!='broadcast' and self.filters!=MessageFilters():raise ValueError('Filters apply only to broadcast')
        return self

    @property
    def scoped(self):
        return self.destinations!=['telegram']


class PrepareMessage(MessageScope):
    texts: MessageTexts


class PreviewMessage(MessageScope):
    """Penpot "Юборишдан олдин": counts only, no copy, proof or job."""


class MessageCommand(PrepareMessage):
    audience_hash: Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]
    audience_count: Annotated[int,Field(strict=True,ge=1,le=MAX_AUDIENCE)]

    def operation(self):
        scope=self.model_dump(exclude={'texts'})
        return {'action':'broadcast.send','target':'direct-'+str(self.user_id) if self.kind=='direct' else self.kind,
                'payload':scope|{'content_hash':_hash(self.texts.model_dump())}}


class ExecuteMessage(MessageCommand):
    step_up_id: StepId


class MessageRead(StrictModel):
    job_id: StepId|None=None
    before_id: StepId|None=None

    @model_validator(mode='after')
    def distinct_read(self):
        if self.job_id and self.before_id:raise ValueError('Choose job or page')
        return self


class RunMessage(StrictModel):
    job_id: StepId


class PrepareMessageControl(RunMessage):
    operation: Literal['resume','close']


class MessageControlCommand(PrepareMessageControl):
    expected_hash: Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]

    def operation_payload(self):
        return {'action':'broadcast.control','target':self.job_id,'payload':self.model_dump()}


class ExecuteMessageControl(MessageControlCommand):
    step_up_id: StepId


def recipient_hash(user):
    return _hash([user.id,user.telegram_id,user.status,user.language,user.full_name,user.username,
        _utc(user.bot_blocked_at).isoformat() if user.bot_blocked_at else None,
        _utc(user.bot_unblocked_at).isoformat() if user.bot_unblocked_at else None])


def _deliverable(user,settings_obj,*,test=False):
    return bool(user and user.telegram_id and user.telegram_id>0 and user.status!='blocked'
        and not BotBlockStatusService.is_bot_blocked(user)
        and (test or user.telegram_id not in settings_obj.admin_id_list))


async def _audience(db,request,actor,settings_obj,*,lock=False):
    scoped=getattr(request,'scoped',False)
    if scoped:
        unavailable=set(request.destinations)-set(destinations_policy.available_destinations(settings_obj))
        if unavailable:raise CommandError('admin_pwa_message_destination_unavailable',409)
    if request.kind=='broadcast':
        names={'track':'course_track','mode':'learning_mode','plan':'selected_plan_type',
               'discount':'discount_filter','course_promo':'course_promo_filter','activity':'activity_filter'}
        args={names.get(key,key):value for key,value in request.filters.model_dump().items()}
        users=await UserRepository(db).get_filtered_users(**args,delivery_admin_ids=settings_obj.admin_id_list,
            limit=MAX_AUDIENCE+1,for_update=lock,
            delivery_reachable=destinations_policy.reachable_clause(request.destinations,settings_obj) if scoped else None)
    else:
        target=actor.user_id if request.kind=='test' else request.user_id
        query=select(User).where(User.id==target).options(load_only(User.id,User.telegram_id,User.status,
            User.language,User.full_name,User.username,User.bot_blocked_at,User.bot_unblocked_at))
        query=query.execution_options(populate_existing=True)
        user=await db.scalar(query.with_for_update() if lock else query)
        if scoped:
            users=[user] if user is not None and user.status!='blocked' and (request.kind=='test'
                or not user.telegram_id or user.telegram_id not in settings_obj.admin_id_list) else []
        else:users=[user] if _deliverable(user,settings_obj,test=request.kind=='test') else []
    if len(users)>MAX_AUDIENCE:raise CommandError('admin_pwa_message_too_many_targets',400)
    chosen={}
    if scoped and users:
        targets=await destinations_policy.destination_targets(db,users,request.destinations,settings_obj,
            deliverable_telegram=lambda user:_deliverable(user,settings_obj,test=request.kind=='test'))
        chosen={user.id:destinations_policy.choose(targets[user.id],request.destinations,request.delivery) for user in users}
        users=[user for user in users if chosen[user.id]]
    if not users:raise CommandError('admin_pwa_message_no_targets',409)
    snapshots=[{'user_id':user.id,'snapshot_hash':recipient_hash(user),
        'language':user.language if user.language in LANGS else 'tj'}|({'destinations':chosen[user.id]} if scoped else {})
        for user in users]
    return snapshots,_hash(snapshots)


def destination_counts(snapshots):
    counts={}
    for snapshot in snapshots:
        for item in snapshot.get('destinations',()):
            counts[item['destination']]=counts.get(item['destination'],0)+1
    return counts


async def prepare_message(db,*,session_cookie,request,settings_obj):
    if not _enabled(settings_obj):raise CommandError('not_found',404)
    async with read_transaction(db):
        actor=await _authenticate(db,session_cookie,settings_obj)
        snapshots,digest=await _audience(db,request,actor,settings_obj)
        command=MessageCommand(**request.model_dump(),audience_hash=digest,audience_count=len(snapshots))
    return {'operation':command.operation(),'execute_payload':command.model_dump(),
        'current':{'new_job':True},'proposed':{'kind':command.kind,'user_id':command.user_id,
            'audience_count':len(snapshots),'texts':command.texts.model_dump(),'filters':command.filters.model_dump(),
            'destinations':command.destinations,'delivery':command.delivery,
            'destination_counts':destination_counts(snapshots) if command.scoped else {'telegram':len(snapshots)}}}


async def preview_message(db,*,session_cookie,request,settings_obj):
    """Read-only audience counts for the editor card; bounded like prepare."""
    if not _enabled(settings_obj):raise CommandError('not_found',404)
    async with read_transaction(db):
        actor=await _authenticate(db,session_cookie,settings_obj)
        if request.kind=='broadcast':
            names={'track':'course_track','mode':'learning_mode','plan':'selected_plan_type',
                   'discount':'discount_filter','course_promo':'course_promo_filter','activity':'activity_filter'}
            args={names.get(key,key):value for key,value in request.filters.model_dump().items()}
            matched=[user for user in await UserRepository(db).get_filtered_users(**args,limit=MAX_AUDIENCE+1)
                     if user.status!='blocked']
            matched_count=len(matched)
        else:
            target=actor.user_id if request.kind=='test' else request.user_id
            user=await db.get(User,target)
            matched_count=int(user is not None and user.status!='blocked')
        try:
            snapshots,_=await _audience(db,request,actor,settings_obj)
            deliverable=len(snapshots)
            deliveries=sum(len(item.get('destinations',()))for item in snapshots) if request.scoped else deliverable
        except CommandError as exc:
            if str(exc)=='admin_pwa_message_no_targets':deliverable=deliveries=0
            elif str(exc)=='admin_pwa_message_too_many_targets':deliverable=deliveries=MAX_AUDIENCE+1
            else:raise
    capped=matched_count>MAX_AUDIENCE or deliverable>MAX_AUDIENCE
    return {'preview':{'matched':min(matched_count,MAX_AUDIENCE+1),'deliverable':min(deliverable,MAX_AUDIENCE+1),
        'excluded':None if capped else max(matched_count-deliverable,0),
        'deliveries':min(deliveries,MAX_AUDIENCE*3+1),'capped':capped,'limit':MAX_AUDIENCE}}


async def _owned_job(db,job_id,actor,*,lock=False):
    query=select(Job).where(Job.id==job_id,Job.actor_user_id==actor.user_id,
        Job.expires_at>datetime.now(timezone.utc)).execution_options(populate_existing=True)
    job=await db.scalar(query.with_for_update() if lock else query)
    if job is None:raise CommandError('admin_pwa_message_missing',404)
    return job


async def _job_view(db,job):
    counts=dict((await db.execute(select(Recipient.status,func.count()).where(Recipient.job_id==job.id)
        .group_by(Recipient.status))).all())
    retained=sum(counts.values())
    if retained>job.audience_count:raise CommandError('admin_pwa_message_state_unavailable',503)
    counts['removed']=job.audience_count-retained
    body=json.loads(job.body_json)
    by_destination={}
    if body.get('scoped'):
        for destination,status,count in (await db.execute(select(Claim.destination,Claim.status,func.count())
                .where(Claim.job_id==job.id).group_by(Claim.destination,Claim.status))).all():
            by_destination.setdefault(destination,{})[status]=count
    stale=bool(job.status=='running' and job.started_at is not None
        and _utc(job.started_at)<=datetime.now(timezone.utc)-timedelta(minutes=2))
    return {'job_id':job.id,'kind':job.kind,'user_id':job.target_user_id,'status':job.status,
        'audience_count':job.audience_count,'counts':counts,'expires_at':_utc(job.expires_at).isoformat(),
        'can_control':job.status=='ready' or stale or bool(job.status=='complete' and counts.get('uncertain')),
        'stale':stale,'can_stop':job.status in ('ready','running'),
        'texts':body['texts'],'filters':body['filters'],
        'destinations':body.get('destinations',['telegram']),'delivery':body.get('delivery','once'),
        'destination_counts':by_destination,
        'not_before':_utc(job.not_before).isoformat() if job.not_before else None,
        'can_run':job.not_before is None or _utc(job.not_before)<=datetime.now(timezone.utc)}


async def read_messages(db,*,session_cookie,request,settings_obj):
    if not _enabled(settings_obj):raise CommandError('not_found',404)
    async with read_transaction(db):
        actor=await _authenticate(db,session_cookie,settings_obj)
        if request.job_id:
            job=await _owned_job(db,request.job_id,actor);result=await _job_view(db,job)
            stored=await db.scalar(select(AdminPwaSession.token_hash).where(AdminPwaSession.id==job.session_id))
            result['session_current']=stored==hashlib.sha256(session_cookie.encode()).hexdigest()
            return {'job':result}
        query=select(Job.id,Job.kind,Job.status,Job.audience_count).where(Job.actor_user_id==actor.user_id,
            Job.expires_at>datetime.now(timezone.utc))
        if request.before_id:query=query.where(Job.id<request.before_id)
        rows=(await db.execute(query.order_by(Job.id.desc()).limit(31))).all()
        items=[{'job_id':r.id,'kind':r.kind,'status':r.status,'audience_count':r.audience_count} for r in rows[:30]]
    return {'items':items,'next_before_id':items[-1]['job_id'] if len(rows)>30 else None}


async def execute_message(db,*,session_cookie,request,settings_obj):
    if not _enabled(settings_obj):raise CommandError('not_found',404)
    command=MessageCommand.model_validate(request.model_dump(exclude={'step_up_id'}));operation=command.operation()
    async with db.begin():
        if db.get_bind().dialect.name=='postgresql':
            await db.execute(text("SET LOCAL lock_timeout = '5000'"));await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        if not await consume_step_up_in_mutation(db,session_cookie=session_cookie,step_up_id=request.step_up_id,
                                                settings_obj=settings_obj,**operation):
            raise CommandError('admin_pwa_step_up_denied',403)
        step=await db.get(AdminPwaStepUp,request.step_up_id);session=await db.get(AdminPwaSession,step.session_id)
        from app.admin_api.pwa_sessions import AdminPwaActor
        user=await db.get(User,step.user_id);actor=AdminPwaActor(user.id,user.telegram_id,'webauthn')
        snapshots,digest=await _audience(db,command,actor,settings_obj,lock=True)
        if (not _enabled(settings_obj) or not await _authorized_pwa_owner(db, user, settings_obj, now=datetime.now(timezone.utc), lock=True) or session.revoked_at is not None
                or min(_utc(step.expires_at),_utc(session.expires_at))<=datetime.now(timezone.utc)):
            raise CommandError('admin_pwa_step_up_denied',403)
        if digest!=command.audience_hash or len(snapshots)!=command.audience_count:
            raise CommandError('confirmation_changed',409)
        job_id=str(uuid4());now=datetime.now(timezone.utc)
        db.add(AdminPwaCommandAudit(id=job_id,step_up_id=step.id,actor_user_id=user.id,target_user_id=command.user_id,
            action=operation['action'],target=operation['target'],payload_hash=operation_digest(**operation),
            result_json=json.dumps({'kind':command.kind,'audience_count':len(snapshots),'audience_hash':digest,
                                   'content_hash':operation['payload']['content_hash'],
                                   'destinations':command.destinations,'delivery':command.delivery})))
        await db.flush()
        job=await enqueue_reviewed_message(db,command_id=job_id,actor_user_id=user.id,session_id=session.id,
            target_user_id=command.user_id,kind=command.kind,texts=command.texts.model_dump(),
            filters=command.filters.model_dump(),snapshots=snapshots,digest=digest,now=now,
            scope={'destinations':command.destinations,'delivery':command.delivery} if command.scoped else None)
        result=await _job_view(db,job);result['session_current']=True
    return {'command_id':job_id,'job':result}


async def enqueue_reviewed_message(db,*,command_id,actor_user_id,session_id,target_user_id,kind,
                                   texts,filters,snapshots,digest,photo_file_id=None,video_file_id=None,campaign=None,now=None,not_before=None,
                                   scope=None):
    """Internal only: caller atomically owns exact proof and command audit.

    A provider reference is accepted only from another server-validated
    command (currently owned payout proof), never from a browser payload.
    """
    if not 1<=len(snapshots)<=MAX_AUDIENCE:raise ValueError('Invalid reviewed audience')
    if photo_file_id and video_file_id:raise ValueError('One reviewed media asset only')
    now=now or datetime.now(timezone.utc)
    body={'kind':kind,'user_id':target_user_id,'texts':texts,'filters':filters}
    if photo_file_id:body['photo_file_id']=photo_file_id
    if video_file_id:body['video_file_id']=video_file_id
    if campaign:body['campaign']=campaign
    if scope:
        # Scoped claims exist only for this editor's text messages; campaign,
        # payout and media jobs keep their established Telegram contract.
        if campaign or photo_file_id or video_file_id:raise ValueError('Scoped destinations are text messages only')
        body|={'scoped':True,'destinations':scope['destinations'],'delivery':scope['delivery']}
    job=Job(id=command_id,actor_user_id=actor_user_id,session_id=session_id,target_user_id=target_user_id,
        kind=kind,status='ready',body_json=json.dumps(body,ensure_ascii=False),audience_hash=digest,
        audience_count=len(snapshots),created_at=now,expires_at=now+timedelta(hours=1),not_before=not_before)
    db.add(job);await db.flush()
    await db.execute(insert(Recipient),[{key:value for key,value in snapshot.items() if key!='destinations'}
        |{'job_id':command_id,'status':'pending'} for snapshot in snapshots])
    if scope:
        claims=[{'job_id':command_id,'user_id':snapshot['user_id'],'destination':item['destination'],
                 'target_hash':item['target_hash'],'status':'pending'}
                for snapshot in snapshots for item in snapshot['destinations']]
        if not claims or any(not snapshot.get('destinations') for snapshot in snapshots):
            raise ValueError('Every scoped recipient needs one signed destination')
        await db.execute(insert(Claim),claims)
    return job


@dataclass(frozen=True)
class OutboundMessage:
    user_id:int
    telegram_id:int|None
    language:str
    text:str
    photo_file_id:str|None=None
    reply_markup:dict|None=None
    video_file_id:str|None=None
    notice_key:str|None=None
    phone_body:str|None=None
    notice_campaign_id:int|None=None
    notice_destinations:tuple|None=None


async def _lock_dispatch_principal(db, job_id, expected_status, settings_obj):
    # The hint is not a claim. Match interactive lock order: session and
    # canonical User/authority before Job/Recipient, then recheck the hint.
    hint = (await db.execute(select(Job.actor_user_id, Job.session_id).where(
        Job.id == job_id, Job.status == expected_status,
    ))).one_or_none()
    if hint is None:
        return None
    session = await db.scalar(select(AdminPwaSession).where(AdminPwaSession.id == hint.session_id)
        .options(load_only(AdminPwaSession.id, AdminPwaSession.user_id, AdminPwaSession.auth_method,
                           AdminPwaSession.revoked_at, AdminPwaSession.expires_at))
        .with_for_update().execution_options(populate_existing=True))
    if (session is None or session.user_id != hint.actor_user_id
            or session.auth_method != 'webauthn' or session.revoked_at is not None):
        return None
    user = await db.scalar(select(User).where(User.id == hint.actor_user_id)
        .options(load_only(User.id, User.telegram_id, User.status))
        .with_for_update().execution_options(populate_existing=True))
    if not await _authorized_pwa_owner(db, user, settings_obj, now=datetime.now(timezone.utc), lock=True):
        return None
    return session


def _dispatch_principal_allowed(principal, job, settings_obj, now):
    return (
        _enabled(settings_obj) and principal is not None
        and job.session_id == principal.id and job.actor_user_id == principal.user_id
        and min(_utc(principal.expires_at), _utc(job.expires_at)) > now
    )


async def dispatch_message_batch(*,job_id,session_factory,settings_obj,emit,limit=10):
    """No database connection spans IO; attempting is never automatically retried."""
    if not _enabled(settings_obj) or emit is None:return False
    async with session_factory() as db:
        async with db.begin():
            principal = await _lock_dispatch_principal(db, job_id, 'ready', settings_obj)
            job = await db.scalar(select(Job).where(Job.id == job_id).with_for_update()
                                  .execution_options(populate_existing=True))
            now = datetime.now(timezone.utc)
            if (job is None or job.status != 'ready'
                    or not _dispatch_principal_allowed(principal, job, settings_obj, now)):
                return False
            if job.not_before is not None and _utc(job.not_before) > now:
                return False
            run_token=str(uuid4());job.status='running';job.run_token=run_token;job.started_at=now
            body=json.loads(job.body_json);copies=body['texts'];photo_file_id=body.get('photo_file_id')
            campaign=body.get('campaign');video_file_id=body.get('video_file_id');scoped=bool(body.get('scoped'))
    for _ in range(min(max(limit,1),10)):
        scoped_destinations=()
        message = None
        claim_invalidated = False
        async with session_factory() as db:
            async with db.begin():
                principal = await _lock_dispatch_principal(db, job_id, 'running', settings_obj)
                state = (await db.execute(select(
                    Job.status.label('job_status'), Job.run_token, Job.kind, Job.expires_at,
                    Job.actor_user_id, Job.session_id,
                ).where(Job.id == job_id).with_for_update(of=Job))).one_or_none()
                if state is None or state.job_status!='running' or state.run_token!=run_token:
                    if state is not None and state.job_status=='closed' and campaign and campaign['kind']=='discount':
                        from app.admin_api.pwa_campaigns import finish_campaign_job
                        await finish_campaign_job(db,campaign,closed=True)
                    return False
                now=datetime.now(timezone.utc)
                if not _dispatch_principal_allowed(principal, state, settings_obj, now):
                    await db.execute(update(Job).where(Job.id==job_id,Job.run_token==run_token).values(status='ready',run_token=None))
                    return False
                selected=(await db.execute(select(Recipient,User).join(User,User.id==Recipient.user_id).where(
                    Recipient.job_id==job_id,Recipient.status=='pending').order_by(Recipient.user_id).limit(1)
                    .options(load_only(User.id,User.telegram_id,User.status,User.language,User.full_name,
                        User.username,User.bot_blocked_at,User.bot_unblocked_at,User.level,
                        User.payment_status,User.payment_method,User.end_date))
                    .with_for_update(of=Recipient,skip_locked=True))).one_or_none()
                if selected is None:break
                recipient,user=selected
                campaign_allowed=True
                if campaign:
                    from app.admin_api.pwa_campaigns import campaign_recipient_allowed
                    campaign_allowed=await campaign_recipient_allowed(db,campaign,user,settings_obj)
                discount_notice=bool(campaign and campaign['kind']=='discount')
                if scoped:
                    # Recheck each signed destination; a changed or vanished
                    # target is skipped and never replaced by another one.
                    claims=(await db.execute(select(Claim).where(Claim.job_id==job_id,Claim.user_id==user.id,
                        Claim.status=='pending').order_by(Claim.destination).with_for_update())).scalars().all()
                    same_recipient=recipient_hash(user)==recipient.snapshot_hash
                    current=(await destinations_policy.destination_targets(db,[user],[c.destination for c in claims],
                        settings_obj,deliverable_telegram=lambda u:_deliverable(u,settings_obj,test=state.kind=='test'),
                        now=now))[user.id] if same_recipient and user.status!='blocked' else {}
                    live=[c for c in claims if c.destination in current and current[c.destination][0]==c.target_hash]
                    for claim in claims:
                        if claim in live:claim.status='attempting';claim.attempted_at=now
                        else:claim.status='skipped';claim.finished_at=now
                    if not live:
                        recipient.status='skipped';recipient.finished_at=now
                        continue
                    recipient.status='attempting';recipient.attempted_at=now
                    scoped_destinations=tuple(c.destination for c in live)
                    message=OutboundMessage(user.id,user.telegram_id,recipient.language,copies[recipient.language])
                elif discount_notice:
                    from app.admin_api.pwa_discount_notices import notice_recipient_hash
                    same_recipient=notice_recipient_hash(user)==recipient.snapshot_hash
                    deliverable=campaign_allowed  # Shared canonical Android/TG reachability, never fabricate TG.
                else:
                    same_recipient=recipient_hash(user)==recipient.snapshot_hash
                    deliverable=_deliverable(user,settings_obj,test=state.kind=='test')
                if scoped:pass
                elif not deliverable or not same_recipient or not campaign_allowed:
                    recipient.status='skipped';recipient.finished_at=now
                    if campaign:
                        from app.admin_api.pwa_campaigns import record_campaign_attempt
                        await record_campaign_attempt(db,campaign,campaign.get('targets',{}).get(str(user.id),user.telegram_id),'skipped')
                else:
                    recipient.status='attempting';recipient.attempted_at=now
                    markup=None
                    if campaign:
                        from app.admin_api.pwa_campaigns import record_campaign_attempt
                        await record_campaign_attempt(db,campaign,campaign.get('targets',{}).get(str(user.id),user.telegram_id),'attempting')
                        if campaign['kind']=='release':
                            from app.bot.keyboards.release_feedback import release_feedback_rating_keyboard
                            markup=release_feedback_rating_keyboard(campaign['campaign_id'],recipient.language).model_dump(mode='json')
                        elif campaign['kind'] in ('ad','discount'):
                            markup=campaign.get('buttons',{}).get(recipient.language)
                    message=OutboundMessage(user.id,user.telegram_id,recipient.language,copies[recipient.language],photo_file_id,markup,video_file_id,
                        'discount_offer' if discount_notice else None,
                        campaign['phone_texts'][recipient.language] if discount_notice else None,
                        campaign['campaign_id'] if discount_notice else None,
                        tuple(campaign['notify_destinations']) if discount_notice and campaign.get('notify_destinations') else None)
                # The legacy delivery UPDATE (and the recipient flush) can wait
                # even after Job/Recipient locks. The principal and target stay
                # locked: check the current clock before committing either
                # evidence row, and never hand an invalidated claim to IO.
                # Scoped destination claims follow the same rule.
                await db.flush()
                if not _dispatch_principal_allowed(principal, state, settings_obj, datetime.now(timezone.utc)):
                    await db.rollback()
                    claim_invalidated = True
            if claim_invalidated:
                # The rollback kept both claim records unchanged. Release only
                # this run; do not reopen a concurrently stopped/replaced job.
                async with db.begin():
                    await db.execute(update(Job).where(
                        Job.id == job_id, Job.status == 'running', Job.run_token == run_token,
                    ).values(status='ready', run_token=None))
                return False
        if message is None:
            continue
        if scoped:
            await _dispatch_scoped(job_id=job_id,message=message,destinations=scoped_destinations,
                session_factory=session_factory,settings_obj=settings_obj,emit=emit)
            await asyncio.sleep(.1)
            continue
        status='uncertain'
        provider_result=None
        try:
            provider_result=await asyncio.wait_for(emit(message),timeout=5)
            status='attempted'
        except Exception:
            logger.warning('Admin PWA outbound attempt requires operator review')
        async with session_factory() as db:
            async with db.begin():
                await db.execute(update(Recipient).where(Recipient.job_id==job_id,Recipient.user_id==message.user_id,
                    Recipient.status=='attempting').values(status=status,finished_at=datetime.now(timezone.utc)))
                if campaign:
                    from app.admin_api.pwa_campaigns import record_campaign_attempt
                    await record_campaign_attempt(db,campaign,campaign.get('targets',{}).get(str(message.user_id),message.telegram_id),
                        'sent' if status=='attempted' else status,provider_result)
        await asyncio.sleep(.1)
    async with session_factory() as db:
        async with db.begin():
            pending=await db.scalar(select(Recipient.user_id).where(Recipient.job_id==job_id,Recipient.status=='pending').limit(1))
            finished=await db.execute(update(Job).where(Job.id==job_id,Job.status=='running',Job.run_token==run_token)
                .values(status='ready' if pending else 'complete',run_token=None))
            if not finished.rowcount and campaign and campaign['kind']=='discount':
                from app.admin_api.pwa_campaigns import finish_campaign_job
                await finish_campaign_job(db,campaign,closed=True)
            if finished.rowcount and not pending and campaign:
                from app.admin_api.pwa_campaigns import finish_campaign_job
                await finish_campaign_job(db,campaign)
    return True


async def authorize_message_run(db,*,session_cookie,request,settings_obj):
    if not _enabled(settings_obj):raise CommandError('not_found',404)
    async with read_transaction(db):
        actor=await _authenticate(db,session_cookie,settings_obj);job=await _owned_job(db,request.job_id,actor)
        session_hash=await db.scalar(select(AdminPwaSession.token_hash).where(AdminPwaSession.id==job.session_id))
        if session_hash!=hashlib.sha256(session_cookie.encode()).hexdigest():
            raise CommandError('admin_pwa_message_new_session',409)
        if job.status!='ready':raise CommandError('confirmation_changed',409)
        if job.not_before is not None and _utc(job.not_before)>datetime.now(timezone.utc):
            raise CommandError('admin_pwa_campaign_schedule_invalid',409)
    return {'job_id':job.id,'accepted':True}


async def stop_message(db,*,session_cookie,request,settings_obj):
    """Cancellation only reduces an existing grant; ordinary live cookie + audit.

    No new recipient, text or retry is authorized. One already claimed attempt
    may finish; the next claim observes the stopped/fenced job under its lock.
    """
    if not _enabled(settings_obj):raise CommandError('not_found',404)
    async with db.begin():
        if db.get_bind().dialect.name=='postgresql':
            await db.execute(text("SET LOCAL lock_timeout = '5000'"));await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        pair=await _locked_session(db,session_cookie,settings_obj,datetime.now(timezone.utc))
        if pair is None:raise CommandError('admin_pwa_unauthorized',401)
        from app.admin_api.pwa_sessions import AdminPwaActor
        session,user=pair;actor=AdminPwaActor(user.id,user.telegram_id,'webauthn')
        job=await _owned_job(db,request.job_id,actor,lock=True)
        if (not _enabled(settings_obj) or not await _authorized_pwa_owner(db, user, settings_obj, now=datetime.now(timezone.utc), lock=True) or session.revoked_at is not None
                or _utc(session.expires_at)<=datetime.now(timezone.utc)):
            raise CommandError('admin_pwa_unauthorized',401)
        if job.status in ('ready','running'):
            job.status='closed';job.run_token=None
            await db.execute(update(Recipient).where(Recipient.job_id==job.id,Recipient.status=='pending')
                .values(status='skipped',finished_at=datetime.now(timezone.utc)))
            await db.execute(update(Claim).where(Claim.job_id==job.id,Claim.status=='pending')
                .values(status='skipped',finished_at=datetime.now(timezone.utc)))
            db.add(AdminPwaOutboundEvent(id=str(uuid4()),job_id=job.id,actor_user_id=actor.user_id,
                operation='stop',created_at=datetime.now(timezone.utc)))
            campaign=json.loads(job.body_json).get('campaign')
            if campaign:
                from app.admin_api.pwa_campaigns import finish_campaign_job
                await finish_campaign_job(db,campaign,closed=True)
            await db.flush()
        result=await _job_view(db,job)
    return {'job':result}


async def _control_state(db,job):
    pending=(await db.execute(select(Recipient.user_id,Recipient.snapshot_hash).where(
        Recipient.job_id==job.id,Recipient.status=='pending').order_by(Recipient.user_id))).all()
    state=await _job_view(db,job)
    revision=_hash({'status':job.status,'run_token':job.run_token,'session_id':job.session_id,
        'body_hash':hashlib.sha256(job.body_json.encode()).hexdigest(),'counts':state['counts'],
        'not_before':state['not_before'],'expires_at':state['expires_at'],
        'pending':[(r.user_id,r.snapshot_hash) for r in pending]})
    return state,revision


async def prepare_message_control(db,*,session_cookie,request,settings_obj):
    if not _enabled(settings_obj):raise CommandError('not_found',404)
    async with read_transaction(db):
        actor=await _authenticate(db,session_cookie,settings_obj);job=await _owned_job(db,request.job_id,actor)
        current,revision=await _control_state(db,job)
        if not current['can_control'] or not (current['counts'].get('pending',0) or request.operation=='close'
                and (current['counts'].get('attempting',0) or current['counts'].get('uncertain',0))):
            raise CommandError('confirmation_changed',409)
        command=MessageControlCommand(**request.model_dump(),expected_hash=revision)
    return {'operation':command.operation_payload(),'current':current,
        'proposed':current|{'operation':command.operation,'status':'ready' if command.operation=='resume' else 'closed','stale':False}}


async def execute_message_control(db,*,session_cookie,request,settings_obj):
    if not _enabled(settings_obj):raise CommandError('not_found',404)
    command=MessageControlCommand.model_validate(request.model_dump(exclude={'step_up_id'}));operation=command.operation_payload()
    async with db.begin():
        if db.get_bind().dialect.name=='postgresql':
            await db.execute(text("SET LOCAL lock_timeout = '5000'"));await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        if not await consume_step_up_in_mutation(db,session_cookie=session_cookie,step_up_id=request.step_up_id,
                                                settings_obj=settings_obj,**operation):
            raise CommandError('admin_pwa_step_up_denied',403)
        step=await db.get(AdminPwaStepUp,request.step_up_id);session=await db.get(AdminPwaSession,step.session_id)
        from app.admin_api.pwa_sessions import AdminPwaActor
        user=await db.get(User,step.user_id);actor=AdminPwaActor(user.id,user.telegram_id,'webauthn')
        job=await _owned_job(db,command.job_id,actor,lock=True);current,revision=await _control_state(db,job)
        if (not _enabled(settings_obj) or not await _authorized_pwa_owner(db, user, settings_obj, now=datetime.now(timezone.utc), lock=True) or session.revoked_at is not None
                or min(_utc(step.expires_at),_utc(session.expires_at))<=datetime.now(timezone.utc)):
            raise CommandError('admin_pwa_step_up_denied',403)
        if revision!=command.expected_hash or not current['can_control'] or not (current['counts'].get('pending',0)
                or command.operation=='close' and (current['counts'].get('attempting',0) or current['counts'].get('uncertain',0))):
            raise CommandError('confirmation_changed',409)
        job.session_id=session.id;job.run_token=None;job.status='ready' if command.operation=='resume' else 'closed'
        if command.operation=='close':
            await db.execute(update(Recipient).where(Recipient.job_id==job.id,Recipient.status=='pending')
                .values(status='skipped',finished_at=datetime.now(timezone.utc)))
            await db.execute(update(Recipient).where(Recipient.job_id==job.id,Recipient.status=='attempting')
                .values(status='uncertain',finished_at=datetime.now(timezone.utc)))
            await db.execute(update(Claim).where(Claim.job_id==job.id,Claim.status=='pending')
                .values(status='skipped',finished_at=datetime.now(timezone.utc)))
            await db.execute(update(Claim).where(Claim.job_id==job.id,Claim.status=='attempting')
                .values(status='uncertain',finished_at=datetime.now(timezone.utc)))
            campaign=json.loads(job.body_json).get('campaign')
            if campaign:
                from app.admin_api.pwa_campaigns import finish_campaign_job
                await finish_campaign_job(db,campaign,closed=True)
        audit_id=str(uuid4())
        db.add(AdminPwaCommandAudit(id=audit_id,step_up_id=step.id,actor_user_id=user.id,target_user_id=job.target_user_id,
            action=operation['action'],target=operation['target'],payload_hash=operation_digest(**operation),
            result_json=json.dumps({'operation':command.operation,'before_hash':revision,'pending':current['counts'].get('pending',0)})))
        await db.flush();result=await _job_view(db,job);result['session_current']=True
    return {'command_id':audit_id,'job':result}


async def purge_expired_message_jobs(db,*,limit=100,now=None):
    if type(limit) is not int or not 1<=limit<=1000:raise ValueError('Invalid retention page')
    keys=(await db.scalars(select(Job.id).where(Job.expires_at<=(now or datetime.now(timezone.utc)))
        .order_by(Job.expires_at,Job.id).limit(limit).with_for_update(skip_locked=True))).all()
    if not keys:return 0
    for job in (await db.scalars(select(Job).where(Job.id.in_(keys)))).all():
        campaign=json.loads(job.body_json).get('campaign')
        if campaign:
            from app.admin_api.pwa_campaigns import finish_campaign_job
            await finish_campaign_job(db,campaign,closed=True)
    await db.execute(delete(Recipient).where(Recipient.job_id.in_(keys)))
    await db.execute(delete(Job).where(Job.id.in_(keys)))
    return len(keys)


async def _dispatch_scoped(*,job_id,message,destinations,session_factory,settings_obj,emit):
    """One account's committed claims; each adapter runs without an open transaction."""
    outcomes={}
    for destination in destinations:
        outcome='uncertain'
        try:
            if destination=='telegram':
                await asyncio.wait_for(emit(message),timeout=5);outcome='attempted'
            elif destination=='pwa':
                outcome=await destinations_policy.deliver_pwa(session_factory,user_id=message.user_id,
                    language=message.language,text=message.text,settings_obj=settings_obj)
            else:
                outcome=await destinations_policy.deliver_android(session_factory,user_id=message.user_id,
                    language=message.language,text=message.text,settings_obj=settings_obj)
        except Exception:
            logger.warning('Admin PWA scoped attempt requires operator review')
        outcomes[destination]=outcome
    values=set(outcomes.values())
    overall='attempted' if 'attempted' in values else 'uncertain' if 'uncertain' in values else 'skipped'
    async with session_factory() as db:
        async with db.begin():
            finished=datetime.now(timezone.utc)
            for destination,outcome in outcomes.items():
                await db.execute(update(Claim).where(Claim.job_id==job_id,Claim.user_id==message.user_id,
                    Claim.destination==destination,Claim.status=='attempting').values(status=outcome,finished_at=finished))
            await db.execute(update(Recipient).where(Recipient.job_id==job_id,Recipient.user_id==message.user_id,
                Recipient.status=='attempting').values(status=overall,finished_at=finished))


def create_message_drainer(*,settings_obj,session_factory,emit,drain_batches=100):
    slots=asyncio.Semaphore(2)
    async def send_batch(job_id):
        async with slots:
            for _ in range(min(max(drain_batches,1),100)):
                processed=await dispatch_message_batch(job_id=job_id,session_factory=session_factory,settings_obj=settings_obj,emit=emit)
                if not processed:return
                async with session_factory() as db:
                    status=await db.scalar(select(Job.status).where(Job.id==job_id))
                if status!='ready':return
    return send_batch


def create_admin_pwa_outbound_router(*,settings_obj,session_factory,emit=None,drain_batches=100,drainer=None):
    router=APIRouter(tags=['admin-pwa-outbound'])
    send_batch=drainer or create_message_drainer(settings_obj=settings_obj,session_factory=session_factory,
        emit=emit,drain_batches=drain_batches)
    async def handle(request,task,schema):
        failure=_guard_post(request,settings_obj)
        if failure is not None:return failure
        cookie=request.cookies.get(ADMIN_PWA_COOKIE_NAME,'')
        if not cookie:return _reply(401,'admin_pwa_unauthorized')
        try:parsed=schema.model_validate(await _body(request,64*1024))
        except ValidationError:return _reply(400,'admin_pwa_invalid_payload')
        try:
            async with session_factory() as db:
                result=await task(db,session_cookie=cookie,request=parsed,settings_obj=settings_obj)
        except CommandError as exc:return _reply(exc.status,str(exc))
        except Exception:
            logger.error('Admin PWA outbound command unavailable');return _reply(503,'admin_pwa_command_unavailable')
        return result
    def reply(result):
        return result if isinstance(result,JSONResponse) else JSONResponse({'ok':True,**result},headers=_PRIVATE_HEADERS)
    @router.post('/api/admin/v1/messages/read')
    async def read(request:Request):return reply(await handle(request,read_messages,MessageRead))
    @router.post('/api/admin/v1/messages/prepare')
    async def prepare(request:Request):return reply(await handle(request,prepare_message,PrepareMessage))
    @router.post('/api/admin/v1/messages/preview')
    async def preview(request:Request):return reply(await handle(request,preview_message,PreviewMessage))
    @router.post('/api/admin/v1/messages/save')
    async def save(request:Request,background:BackgroundTasks):
        result=await handle(request,execute_message,ExecuteMessage)
        if not isinstance(result,JSONResponse) and emit is not None:
            background.add_task(send_batch,result['job']['job_id'])
        return reply(result)
    @router.post('/api/admin/v1/messages/run')
    async def run(request:Request,background:BackgroundTasks):
        result=await handle(request,authorize_message_run,RunMessage)
        if not isinstance(result,JSONResponse) and emit is not None:
            background.add_task(send_batch,result['job_id'])
        return reply(result)
    @router.post('/api/admin/v1/messages/stop')
    async def stop(request:Request):return reply(await handle(request,stop_message,RunMessage))
    @router.post('/api/admin/v1/messages/prepare-control')
    async def prepare_control(request:Request):return reply(await handle(request,prepare_message_control,PrepareMessageControl))
    @router.post('/api/admin/v1/messages/control')
    async def control(request:Request,background:BackgroundTasks):
        result=await handle(request,execute_message_control,ExecuteMessageControl)
        if not isinstance(result,JSONResponse) and result['job']['status']=='ready' and emit is not None:
            background.add_task(send_batch,result['job']['job_id'])
        return reply(result)
    return router
