"""Manual ledger entries with exact amounts, existing conversion and one-use proof."""
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import logging
import math
import re
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import Field, TypeAdapter, ValidationError, field_validator, model_validator
from sqlalchemy import func, select, text

from app.admin_api.pwa_access_grants import CommandError, StepId
from app.admin_api.pwa_approval import _utc
from app.admin_api.pwa_google_transport import _PRIVATE_HEADERS, _reply
from app.admin_api.pwa_payment_review import PositiveId, StrictModel
from app.admin_api.pwa_read import read_transaction
from app.admin_api.pwa_statistics_export import MAX_EXPORT_BYTES
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME, _authorized_pwa_owner, authenticate_admin_pwa_session
from app.admin_api.pwa_step_up import _enabled, consume_step_up_in_mutation, operation_digest
from app.admin_api.pwa_webauthn_transport import _body, _guard_post
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.portfolio import PortfolioTransaction
from app.db.models.user import User
from app.services.portfolio_service import PortfolioService

logger=logging.getLogger(__name__)


class PortfolioRead(StrictModel):
    before_id: PositiveId | None = None
    transaction_id: PositiveId | None = None
    include_read_only: bool = False

    @model_validator(mode='after')
    def no_detail_pagination(self):
        if self.transaction_id is not None and (self.before_id is not None or self.include_read_only):
            raise ValueError('Choose ledger detail or list')
        return self


EXPENSE_CATEGORIES=('fixed','variable','acquisition','investment')


class PreparePortfolio(StrictModel):
    transaction_type: Literal['profit','expense']
    amount_minor: Annotated[int,Field(strict=True,ge=1,le=100_000_000)]
    currency: Literal['USD','TJS','CNY']
    note: Annotated[str,Field(min_length=2,max_length=300)]
    # §9.3: an expense may carry one category; income never does.
    category: Literal['fixed','variable','acquisition','investment'] | None = None

    @model_validator(mode='after')
    def category_only_for_expense(self):
        if self.category is not None and self.transaction_type!='expense':
            raise ValueError('Only an expense has a category')
        return self

    @field_validator('note')
    @classmethod
    def clean_note(cls,value):
        value=value.strip();value.encode('utf-8')
        if len(value)<2 or any(ord(c)<32 and c not in '\n\r\t' for c in value):
            raise ValueError('Invalid ledger note')
        return value


class PortfolioCommand(PreparePortfolio):
    expected_usd: Annotated[str,Field(max_length=40,pattern=r'^[0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?$')]

    def operation(self):
        return {'action':'portfolio.add','target':'manual','payload':self.model_dump()}


class ExecutePortfolio(PortfolioCommand):
    step_up_id: StepId


class PreparePortfolioCorrection(StrictModel):
    kind: Literal['correct','reverse']
    transaction_id: PositiveId
    replacement: PreparePortfolio | None = None

    @model_validator(mode='after')
    def exact_adjustment(self):
        if (self.kind=='correct') != (self.replacement is not None):
            raise ValueError('Supply replacement only when correcting a ledger entry')
        return self


class PortfolioCorrectionCommand(PreparePortfolioCorrection):
    expected_hash: Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]
    expected_usd: Annotated[str,Field(max_length=40,pattern=r'^[0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?$')] | None

    def operation(self):
        return {'action':'portfolio.add','target':PortfolioService.correction_target(self.transaction_id),
                'payload':self.model_dump()}


class ExecutePortfolioCorrection(PortfolioCorrectionCommand):
    step_up_id: StepId


class PrepareOwnerTime(StrictModel):
    """§9.3 non-cash owner time for one week; never part of cash totals."""
    kind: Literal['owner_time']
    week_start: Annotated[str,Field(pattern=r'^20[0-9]{2}-[01][0-9]-[0-3][0-9]$')]
    hours_centi: Annotated[int,Field(strict=True,ge=1,le=16_800)]
    hourly_minor: Annotated[int,Field(strict=True,ge=1,le=100_000_000)] | None = None
    currency: Literal['USD','TJS','CNY'] | None = None

    @model_validator(mode='after')
    def exact_week_and_value(self):
        try:
            day=datetime.strptime(self.week_start,'%Y-%m-%d').date()
        except ValueError:
            raise ValueError('Invalid week') from None
        if day.weekday()!=0 or day>datetime.now(timezone.utc).date():
            raise ValueError('A week starts on a past or current Monday')
        if (self.hourly_minor is None)!=(self.currency is None):
            raise ValueError('An hourly value needs its currency')
        return self


class OwnerTimeCommand(PrepareOwnerTime):
    expected_usd: Annotated[str,Field(max_length=40,pattern=r'^[0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?$')]

    def operation(self):
        return {'action':'portfolio.add','target':'owner_time','payload':self.model_dump()}


class ExecuteOwnerTime(OwnerTimeCommand):
    step_up_id: StepId


_PREPARE=TypeAdapter(PreparePortfolio | PreparePortfolioCorrection | PrepareOwnerTime)
_EXECUTE=TypeAdapter(ExecutePortfolio | ExecutePortfolioCorrection | ExecuteOwnerTime)


def _time_usd(db,request):
    if request.hourly_minor is None:
        return '0'
    rate=PortfolioService(db).amount_to_usd(request.hourly_minor/100,request.currency)
    if rate is None or not math.isfinite(rate) or rate<=0:
        raise CommandError('admin_pwa_conversion_unavailable',503)
    return format(rate*request.hours_centi/100,'.17g')


def _usd(db,request):
    value=PortfolioService(db).amount_to_usd(request.amount_minor/100,request.currency)
    if value is None or not math.isfinite(value) or value<=0:
        raise CommandError('admin_pwa_conversion_unavailable',503)
    return format(value,'.17g')


async def _authenticate(db,cookie,settings_obj):
    actor=await authenticate_admin_pwa_session(db,cookie,settings_obj)
    if actor is None or actor.auth_method!='webauthn':
        raise CommandError('admin_pwa_unauthorized',401)
    return actor


def _manual_row_projection(row, *, corrected, note):
    usd=row.amount_usd
    return {'id':row.id,'transaction_type':row.transaction_type,'source':row.source,
            'amount':str(row.original_amount) if row.original_amount is not None and math.isfinite(row.original_amount) else None,
            'currency':row.original_currency,'amount_usd':format(usd,'.17g') if math.isfinite(usd) else None,
            'category':row.expense_category,
            'note':(note or '')[:300],'note_truncated':len(note or '')>300,
            'created_at':_utc(row.created_at).isoformat(),
            'can_correct':PortfolioService.open_manual_row(row) and row.id not in corrected,
            'corrected':row.id in corrected,'reversal':row.source in PortfolioService.MANUAL_SOURCES and usd<0}


def _correction_revision(row):
    values=(row.id,row.source,row.transaction_type,row.amount_usd,row.original_amount,row.original_currency,
            row.payment_id,row.admin_telegram_id,row.note,_utc(row.created_at).isoformat())
    return hashlib.sha256(json.dumps(values,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()


async def _ledger_row(db,transaction_id,*,lock=False):
    statement=select(PortfolioTransaction).where(PortfolioTransaction.id==transaction_id).execution_options(
        populate_existing=True)
    row=await db.scalar(statement.with_for_update() if lock else statement)
    if row is None:
        raise CommandError('admin_pwa_portfolio_missing',404)
    corrected=await PortfolioService(db).corrected_manual_ids((transaction_id,))
    return row, _manual_row_projection(row,corrected=corrected,note=row.note), _correction_revision(row)


def _correction_allowed(request,row,current):
    if not current['can_correct']:
        raise CommandError('admin_pwa_portfolio_read_only',409)
    proposal=request.replacement
    if proposal is not None and (proposal.transaction_type==row.transaction_type
            and row.original_amount==proposal.amount_minor/100
            and (row.original_currency or '').upper()==proposal.currency and row.note==proposal.note
            and row.expense_category==proposal.category):
        raise CommandError('admin_pwa_portfolio_unchanged',409)


async def read_portfolio(db,*,session_cookie,request,settings_obj):
    if not _enabled(settings_obj):
        raise CommandError('not_found',404)
    async with read_transaction(db):
        await _authenticate(db,session_cookie,settings_obj)
        if request.transaction_id is not None:
            _, row, revision=await _ledger_row(db,request.transaction_id)
            return {'transaction':row | {'revision_hash':revision}}
        # Existing summary/history helpers synchronize all approved payments.
        # This bounded projection deliberately performs no synchronization.
        sources=PortfolioService.MANUAL_SOURCES | ({'subscription_profit'} if request.include_read_only else set())
        query=select(PortfolioTransaction.id,PortfolioTransaction.transaction_type,PortfolioTransaction.source,
            PortfolioTransaction.payment_id,PortfolioTransaction.original_amount,PortfolioTransaction.original_currency,
            PortfolioTransaction.amount_usd,func.substr(PortfolioTransaction.note,1,301).label('note_preview'),
            PortfolioTransaction.expense_category,PortfolioTransaction.created_at).where(PortfolioTransaction.source.in_(sources))
        if request.before_id is not None:
            query=query.where(PortfolioTransaction.id<request.before_id)
        rows=(await db.execute(query.order_by(PortfolioTransaction.id.desc()).limit(31))).all()
        corrected=await PortfolioService(db).corrected_manual_ids(
            r.id for r in rows[:30] if PortfolioService.open_manual_row(r))
        items=[_manual_row_projection(r,corrected=corrected,note=r.note_preview) for r in rows[:30]]
    return {'items':items,'next_before_id':items[-1]['id'] if len(rows)>30 else None,
            'conversion_basis':'PortfolioService.amount_to_usd_internal_rates'}


async def prepare_portfolio(db,*,session_cookie,request,settings_obj):
    if not _enabled(settings_obj):
        raise CommandError('not_found',404)
    async with read_transaction(db):
        await _authenticate(db,session_cookie,settings_obj)
        if isinstance(request,PreparePortfolioCorrection):
            row,current,revision=await _ledger_row(db,request.transaction_id)
            _correction_allowed(request,row,current)
            amount=_usd(db,request.replacement) if request.replacement is not None else None
            command=PortfolioCorrectionCommand(**request.model_dump(),expected_hash=revision,expected_usd=amount)
            return {'operation':command.operation(),'current':current | {'revision_hash':revision}}
        if isinstance(request,PrepareOwnerTime):
            command=OwnerTimeCommand(**request.model_dump(),expected_usd=_time_usd(db,request))
            return {'operation':command.operation(),'current':{'new_entry':True}}
        command=PortfolioCommand(**request.model_dump(),expected_usd=_usd(db,request))
    return {'operation':command.operation(),'current':{'new_entry':True}}


async def _execute_correction(db,*,session_cookie,request,settings_obj):
    command=PortfolioCorrectionCommand.model_validate(request.model_dump(exclude={'step_up_id'}))
    operation=command.operation()
    async with db.begin():
        if db.get_bind().dialect.name=='postgresql':
            await db.execute(text("SET LOCAL lock_timeout = '5000'"))
            await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        if not await consume_step_up_in_mutation(db,session_cookie=session_cookie,step_up_id=request.step_up_id,
                                                settings_obj=settings_obj,**operation):
            raise CommandError('admin_pwa_step_up_denied',403)
        original,current,revision=await _ledger_row(db,command.transaction_id,lock=True)
        step=await db.get(AdminPwaStepUp,request.step_up_id)
        session=await db.get(AdminPwaSession,step.session_id,populate_existing=True)
        actor=await db.get(User,step.user_id,populate_existing=True)
        if (not _enabled(settings_obj) or actor is None or not await _authorized_pwa_owner(db, actor, settings_obj, now=datetime.now(timezone.utc), lock=True)
                or session is None or session.revoked_at is not None
                or min(_utc(step.expires_at),_utc(session.expires_at))<=datetime.now(timezone.utc)):
            raise CommandError('admin_pwa_step_up_denied',403)
        if revision!=command.expected_hash:
            raise CommandError('confirmation_changed',409)
        _correction_allowed(command,original,current)
        replacement=None
        if command.replacement is not None:
            proposed=command.replacement
            if _usd(db,proposed)!=command.expected_usd:
                raise CommandError('confirmation_changed',409)
            replacement={'transaction_type':proposed.transaction_type,'amount':proposed.amount_minor/100,
                         'currency':proposed.currency,'note':proposed.note,'category':proposed.category}
        applied=await PortfolioService(db).append_manual_correction(transaction_id=command.transaction_id,
            admin_telegram_id=actor.telegram_id,replacement=replacement)
        if applied is None:
            raise CommandError('confirmation_changed',409)
        reversal,corrected=applied
        if corrected is not None and format(corrected.amount_usd,'.17g')!=command.expected_usd:
            raise CommandError('confirmation_changed',409)
        audit_id=str(uuid4())
        result={'kind':command.kind,'original_id':original.id,'reversal_id':reversal.id,
                'replacement_id':corrected.id if corrected else None,
                'effective_at':_utc(original.created_at).isoformat()}
        db.add(AdminPwaCommandAudit(id=audit_id,step_up_id=step.id,actor_user_id=actor.id,target_user_id=None,
            action=operation['action'],target=operation['target'],payload_hash=operation_digest(**operation),
            result_json=json.dumps({**result,'before_hash':revision,'reversal_hash':_correction_revision(reversal),
                'replacement_hash':_correction_revision(corrected) if corrected else None},sort_keys=True)))
        await db.flush()
    return {'command_id':audit_id,'correction':result}


async def _execute_owner_time(db,*,session_cookie,request,settings_obj):
    command=OwnerTimeCommand.model_validate(request.model_dump(exclude={'step_up_id'}));operation=command.operation()
    async with db.begin():
        if db.get_bind().dialect.name=='postgresql':
            await db.execute(text("SET LOCAL lock_timeout = '5000'"))
            await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        if not await consume_step_up_in_mutation(db,session_cookie=session_cookie,step_up_id=request.step_up_id,
                                                settings_obj=settings_obj,**operation):
            raise CommandError('admin_pwa_step_up_denied',403)
        step=await db.get(AdminPwaStepUp,request.step_up_id);session=await db.get(AdminPwaSession,step.session_id)
        actor=await db.get(User,step.user_id)
        if (not _enabled(settings_obj) or not await _authorized_pwa_owner(db, actor, settings_obj, now=datetime.now(timezone.utc), lock=True) or session.revoked_at is not None
                or min(_utc(step.expires_at),_utc(session.expires_at))<=datetime.now(timezone.utc)):
            raise CommandError('admin_pwa_step_up_denied',403)
        if _time_usd(db,command)!=command.expected_usd:
            raise CommandError('confirmation_changed',409)
        week=datetime.strptime(command.week_start,'%Y-%m-%d').replace(tzinfo=timezone.utc)
        row=PortfolioTransaction(transaction_type='time',source='owner_time',amount_usd=float(command.expected_usd),
            original_amount=command.hourly_minor/100 if command.hourly_minor is not None else None,
            original_currency=command.currency,hours=command.hours_centi/100,admin_telegram_id=actor.telegram_id,
            note='owner time',created_at=week)
        db.add(row);await db.flush()
        result={'id':row.id,'kind':'owner_time','week_start':command.week_start,'hours_centi':command.hours_centi,
                'hourly_minor':command.hourly_minor,'currency':command.currency,'amount_usd':command.expected_usd}
        audit_id=str(uuid4())
        db.add(AdminPwaCommandAudit(id=audit_id,step_up_id=step.id,actor_user_id=actor.id,target_user_id=None,
            action=operation['action'],target=operation['target'],payload_hash=operation_digest(**operation),
            result_json=json.dumps(result,sort_keys=True)))
        await db.flush()
    return {'command_id':audit_id,'time':result}


async def execute_portfolio(db,*,session_cookie,request,settings_obj):
    if not _enabled(settings_obj):
        raise CommandError('not_found',404)
    if isinstance(request,ExecutePortfolioCorrection):
        return await _execute_correction(db,session_cookie=session_cookie,request=request,settings_obj=settings_obj)
    if isinstance(request,ExecuteOwnerTime):
        return await _execute_owner_time(db,session_cookie=session_cookie,request=request,settings_obj=settings_obj)
    command=PortfolioCommand.model_validate(request.model_dump(exclude={'step_up_id'}));operation=command.operation()
    async with db.begin():
        if db.get_bind().dialect.name=='postgresql':
            await db.execute(text("SET LOCAL lock_timeout = '5000'"))
            await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        if not await consume_step_up_in_mutation(db,session_cookie=session_cookie,step_up_id=request.step_up_id,
                                                settings_obj=settings_obj,**operation):
            raise CommandError('admin_pwa_step_up_denied',403)
        step=await db.get(AdminPwaStepUp,request.step_up_id);session=await db.get(AdminPwaSession,step.session_id)
        actor=await db.get(User,step.user_id)
        if (not _enabled(settings_obj) or not await _authorized_pwa_owner(db, actor, settings_obj, now=datetime.now(timezone.utc), lock=True) or session.revoked_at is not None
                or min(_utc(step.expires_at),_utc(session.expires_at))<=datetime.now(timezone.utc)):
            raise CommandError('admin_pwa_step_up_denied',403)
        if _usd(db,command)!=command.expected_usd:
            raise CommandError('confirmation_changed',409)
        row=await PortfolioService(db).add_manual_transaction(transaction_type=command.transaction_type,
            admin_telegram_id=actor.telegram_id,amount=command.amount_minor/100,currency=command.currency,note=command.note)
        if row is None or format(row.amount_usd,'.17g')!=command.expected_usd:
            raise CommandError('confirmation_changed',409)
        if command.transaction_type=='expense':
            row.expense_category=command.category
            await db.flush()
        result={'id':row.id,'transaction_type':command.transaction_type,'amount_minor':command.amount_minor,
                'currency':command.currency,'amount_usd':command.expected_usd,'note':command.note,
                'category':command.category}
        audit_id=str(uuid4())
        db.add(AdminPwaCommandAudit(id=audit_id,step_up_id=step.id,actor_user_id=actor.id,target_user_id=None,
            action=operation['action'],target=operation['target'],payload_hash=operation_digest(**operation),
            result_json=json.dumps({**{k:v for k,v in result.items() if k!='note'},
                'note_hash':hashlib.sha256(command.note.encode()).hexdigest()},sort_keys=True)))
        await db.flush()
    return {'command_id':audit_id,'transaction':result}


class EconomicsRead(StrictModel):
    days: Literal[30, 90] = 30


async def read_economics(db,*,session_cookie,request,settings_obj):
    """§9.2/9.4 read-only NXT-020 economics next to the owner ledger (no writes)."""
    from datetime import timedelta
    from app.services import business_economics as economics
    if not _enabled(settings_obj):
        raise CommandError('not_found',404)
    async with read_transaction(db):
        await _authenticate(db,session_cookie,settings_obj)
        now=datetime.now(timezone.utc)
        month=now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
        starts=[month]
        for _ in range(2):
            starts.append((starts[-1]-timedelta(days=1)).replace(day=1))
        cohorts=[(start,(start+timedelta(days=32)).replace(day=1)) for start in starts]
        since=now-timedelta(days=request.days)
        return {'days':request.days,'generated_at':now.isoformat(),
                'cash_flow':await economics.cash_flow(db,since=since,now=now),
                'partner_cac':await economics.partner_cac(db,since=since,now=now),
                'cohorts':await economics.revenue_ltv_by_cohort(db,cohorts=cohorts),
                'period':await economics.period_economics(db,since=since,now=now)}


class EconomicsExport(StrictModel):
    days: Literal[30,90]=30
    format: Literal['json','csv']


_CSV_NUMBER=re.compile(r'^-?[0-9]+(?:\.[0-9]+)?$')


def _csv_cell(value):
    """Spreadsheet-safe cell: numbers stay numbers; text never starts a formula."""
    if value is None:
        return ''
    if isinstance(value,bool):
        return 'true' if value else 'false'
    if isinstance(value,(int,float)):
        return value
    text=str(value)
    if _CSV_NUMBER.match(text):
        return text
    return "'"+text if text[:1] in ('=','+','-','@','\t','\r') else text


def render_economics_export(result,*,days,file_format):
    if file_format=='json':
        raw=json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
        media_type='application/json'
    else:
        output=io.StringIO(newline='');writer=csv.writer(output)
        writer.writerow(('metric','value'))
        def rows(path,value):
            if isinstance(value,dict):
                for key,child in value.items():
                    rows(f'{path}.{key}' if path else str(key),child)
            elif isinstance(value,list):
                for index,child in enumerate(value):
                    rows(f'{path}.{index}',child)
            else:
                writer.writerow((_csv_cell(path),_csv_cell(value)))
        rows('',result)
        raw=output.getvalue().encode('utf-8');media_type='text/csv'
    if len(raw)>MAX_EXPORT_BYTES:
        raise CommandError('admin_pwa_export_too_large',413)
    stamp=datetime.fromisoformat(result['generated_at']).strftime('%Y%m%dT%H%M%SZ')
    return Response(raw,media_type=media_type,headers={**_PRIVATE_HEADERS,
        'Content-Disposition':f'attachment; filename="hskai-economics-{days}d-{stamp}.{file_format}"'})


async def export_economics(db,*,session_cookie,request,settings_obj):
    """§9.4: the same owner-session figures as a file; no other data, no writes."""
    result=await read_economics(db,session_cookie=session_cookie,request=EconomicsRead(days=request.days),
                                settings_obj=settings_obj)
    return render_economics_export(result,days=request.days,file_format=request.format)


def create_admin_pwa_portfolio_router(*,settings_obj,session_factory):
    router=APIRouter(tags=['admin-pwa-portfolio'])
    async def handle(request,task,validate):
        failure=_guard_post(request,settings_obj)
        if failure is not None:
            return failure
        cookie=request.cookies.get(ADMIN_PWA_COOKIE_NAME,'')
        if not cookie:
            return _reply(401,'admin_pwa_unauthorized')
        try:
            parsed=validate(await _body(request,4096))
        except ValidationError:
            return _reply(400,'admin_pwa_invalid_payload')
        try:
            async with session_factory() as db:
                result=await task(db,session_cookie=cookie,request=parsed,settings_obj=settings_obj)
        except CommandError as exc:
            return _reply(exc.status,str(exc))
        except Exception:
            logger.error('Admin PWA ledger command unavailable')
            return _reply(503,'admin_pwa_command_unavailable')
        if isinstance(result,Response):
            return result
        return JSONResponse({'ok':True,**result},headers=_PRIVATE_HEADERS)
    @router.post('/api/admin/v1/portfolio/read')
    async def read(request:Request):
        return await handle(request,read_portfolio,PortfolioRead.model_validate)
    @router.post('/api/admin/v1/economics/read')
    async def economics_read(request:Request):
        return await handle(request,read_economics,EconomicsRead.model_validate)
    @router.post('/api/admin/v1/economics/export')
    async def economics_export(request:Request):
        return await handle(request,export_economics,EconomicsExport.model_validate)
    @router.post('/api/admin/v1/portfolio/prepare')
    async def prepare(request:Request):
        return await handle(request,prepare_portfolio,_PREPARE.validate_python)
    @router.post('/api/admin/v1/portfolio/save')
    async def save(request:Request):
        return await handle(request,execute_portfolio,_EXECUTE.validate_python)
    return router
