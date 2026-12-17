"""Bounded partner applications and exact shared-service status decisions."""
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import logging
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import JSONResponse
from pydantic import Field, TypeAdapter, ValidationError, ValidationInfo, field_validator, model_validator
from sqlalchemy import func, select, text
from sqlalchemy.orm import load_only

from app.admin_api.pwa_access_grants import CommandError, StepId
from app.admin_api.pwa_approval import _utc
from app.admin_api.pwa_google_transport import _PRIVATE_HEADERS, _reply
from app.admin_api.pwa_payment_review import PositiveId, StrictModel
from app.admin_api.pwa_read import read_transaction
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME, _authorized_pwa_owner, authenticate_admin_pwa_session
from app.admin_api.pwa_step_up import _enabled, consume_step_up_in_mutation, operation_digest
from app.admin_api.pwa_webauthn_transport import _body, _guard_post
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.bot_setting import BotSetting
from app.db.models.partner import Partner
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.partner_service import (
    PARTNER_COMMISSION_MODE_KEY, PARTNER_COMMISSION_PERCENT_KEY, PARTNER_COMMISSION_USD_KEY,
    PARTNER_MIN_PAYOUT_USD_KEY, PARTNER_SIGNUP_BONUS_USD_KEY, PARTNER_USD_CNY_RATE_KEY,
    PARTNER_USDT_TJS_RATE_KEY, PartnerService,
)
from app.bot.utils.i18n import t

logger = logging.getLogger(__name__)
_STATES = {'approve': 'pending', 'reject': 'pending', 'block': 'active', 'unblock': 'blocked'}

# One canonical settings domain; legacy BotSettingRepository writers use
# the same advisory lock on each key, including a not-yet-inserted row.
_SETTING_FIELDS = (
    ('commission_mode', PARTNER_COMMISSION_MODE_KEY, 'get_commission_mode', 'set_commission_mode', None),
    ('commission_percent', PARTNER_COMMISSION_PERCENT_KEY, 'get_commission_percent', 'set_commission_percent', 2),
    ('commission_fixed_usd', PARTNER_COMMISSION_USD_KEY, 'get_commission_usd', 'set_commission_usd', 2),
    ('signup_bonus_usd', PARTNER_SIGNUP_BONUS_USD_KEY, 'get_signup_bonus_usd', 'set_signup_bonus_usd', 2),
    ('min_payout_usd', PARTNER_MIN_PAYOUT_USD_KEY, 'get_min_payout_usd', 'set_min_payout_usd', 2),
    ('usd_tjs_rate', PARTNER_USDT_TJS_RATE_KEY, 'get_usdt_tjs_rate', 'set_usdt_tjs_rate', 4),
    ('usd_cny_rate', PARTNER_USD_CNY_RATE_KEY, 'get_usd_cny_rate', 'set_usd_cny_rate', 4),
)
_SETTING_KEYS = tuple(sorted(key for _, key, *_ in _SETTING_FIELDS))
_OLD_EDITOR_MAX = Decimal('100000')
_Decimal2 = Annotated[str, Field(pattern=r'^[0-9]{1,6}(?:\.[0-9]{1,2})?$', max_length=9)]
_Decimal4 = Annotated[str, Field(pattern=r'^[0-9]{1,6}(?:\.[0-9]{1,4})?$', max_length=11)]


class PartnerRead(StrictModel):
    kind: Literal['settings'] | None = None
    before_id: PositiveId | None = None
    partner_id: PositiveId | None = None
    status: Literal['pending', 'active', 'blocked', 'rejected'] | None = None

    @model_validator(mode='after')
    def distinct_read(self):
        if self.kind == 'settings' and any(value is not None for value in (
                self.partner_id, self.before_id, self.status)):
            raise ValueError('Choose partner settings or account data')
        if self.partner_id is not None and (self.before_id is not None or self.status is not None):
            raise ValueError('Choose detail or page')
        return self


class PreparePartner(StrictModel):
    partner_id: PositiveId
    operation: Literal['approve', 'reject', 'block', 'unblock']


class PartnerCommand(PreparePartner):
    expected_hash: Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]
    notice_user_id: PositiveId | None = None
    notice_hash: Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')] | None = None

    @model_validator(mode='after')
    def exact_notice_scope(self):
        if (self.notice_user_id is None) != (self.notice_hash is None):
            raise ValueError('Incomplete partner notice commitment')
        if self.operation not in {'approve', 'reject'} and self.notice_user_id is not None:
            raise ValueError('Partner state changes do not send application notices')
        return self

    def operation_payload(self):
        return {'action': 'partners.update', 'target': str(self.partner_id), 'payload': self.model_dump()}


class ExecutePartner(PartnerCommand):
    step_up_id: StepId


class PartnerSettingsValues(StrictModel):
    commission_mode: Literal['percent', 'fixed']
    commission_percent: _Decimal2
    commission_fixed_usd: _Decimal2
    signup_bonus_usd: _Decimal2
    min_payout_usd: _Decimal2
    usd_tjs_rate: _Decimal4
    usd_cny_rate: _Decimal4

    @field_validator('commission_percent', 'commission_fixed_usd', 'signup_bonus_usd',
                     'min_payout_usd', 'usd_tjs_rate', 'usd_cny_rate')
    @classmethod
    def legacy_value_bounds(cls, value: str, info: ValidationInfo) -> str:
        amount = Decimal(value)
        field = info.field_name
        precision = 4 if field in {'usd_tjs_rate', 'usd_cny_rate'} else 2
        # Zero is accepted by the old editor only for the commission and
        # signup-bonus fields. A stored zero minimum would read as USD 5,
        # not disable the minimum: reject it rather than report false success.
        needs_positive = field in {'min_payout_usd', 'usd_tjs_rate', 'usd_cny_rate'}
        cap = Decimal(100) if field == 'commission_percent' else _OLD_EDITOR_MAX
        if (needs_positive and amount <= 0) or amount > cap:
            raise ValueError('Outside the legacy partner settings bounds')
        return f'{amount:.{precision}f}'


class PreparePartnerSettings(StrictModel):
    kind: Literal['settings']
    settings: PartnerSettingsValues


class PartnerSettingsCommand(PreparePartnerSettings):
    expected_hash: Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]

    def operation_payload(self):
        return {'action': 'partners.update', 'target': 'settings', 'payload': self.model_dump()}


class ExecutePartnerSettings(PartnerSettingsCommand):
    step_up_id: StepId


_PREPARE = TypeAdapter(PreparePartner | PreparePartnerSettings)
_EXECUTE = TypeAdapter(ExecutePartner | ExecutePartnerSettings)


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, separators=(',', ':')).encode()).hexdigest()


async def _settings_revision(db, *, lock=False):
    if lock:
        repo = BotSettingRepository(db)
        for key in _SETTING_KEYS:
            await repo.lock_key(key)
    query = select(BotSetting.key, BotSetting.value, BotSetting.updated_at).where(
        BotSetting.key.in_(_SETTING_KEYS)).order_by(BotSetting.key)
    rows = (await db.execute(query.with_for_update() if lock else query)).all()
    found = {key: (value, updated_at) for key, value, updated_at in rows}
    return _hash({key: found.get(key) for key in _SETTING_KEYS})


async def _partner_settings_values(db):
    service = PartnerService(db)
    fields = {}
    try:
        for name, _, getter, _, precision in _SETTING_FIELDS:
            value = await getattr(service, getter)()
            if precision is None:
                fields[name] = value
                continue
            if not value.is_finite() or abs(value) > _OLD_EDITOR_MAX:
                raise ValueError('Invalid stored partner decimal')
            formatted = f'{value:.{precision}f}'
            if Decimal(formatted) != value:
                raise ValueError('Stored value would lose precision')
            fields[name] = formatted
        return PartnerSettingsValues.model_validate(fields).model_dump()
    except (ArithmeticError, ValueError) as exc:
        raise CommandError('admin_pwa_partner_settings_unavailable', 503) from exc


def _public(row):
    return {'id': row.id, 'status': row.status, 'promotion_channel': row.promotion_channel[:2000],
            'audience_size': row.audience_size, 'contact_username': row.contact_username,
            'created_at': _utc(row.created_at).isoformat()}


async def _application_notice(db, row, operation, *, lock=False):
    if operation not in {'approve', 'reject'}:
        return None
    statement = select(User).where(User.telegram_id == row.user_telegram_id).options(
        load_only(User.id, User.telegram_id, User.status, User.language, User.full_name, User.username,
            User.bot_blocked_at, User.bot_unblocked_at)
    ).execution_options(populate_existing=True)
    user = await db.scalar(statement.with_for_update() if lock else statement)
    if user is None:
        return None
    from app.admin_api.pwa_outbound import LANGS, recipient_hash

    key = 'partner_approved_notification' if operation == 'approve' else 'partner_rejected_notification'
    texts = {language: t(key, language) for language in LANGS}
    language = user.language if user.language in LANGS else 'tj'
    snapshot_hash = recipient_hash(user)
    snapshot = {'user_id': user.id, 'snapshot_hash': snapshot_hash, 'language': language}
    digest = _hash({'user_id': user.id, 'snapshot_hash': snapshot_hash, 'language': language, 'texts': texts})
    return {'user': user, 'snapshot': snapshot, 'texts': texts, 'hash': digest}


async def _state(db, partner_id, *, lock=False):
    if lock:
        await BotSettingRepository(db).lock_key(PARTNER_SIGNUP_BONUS_USD_KEY)
    statement = select(Partner).where(Partner.id == partner_id).execution_options(populate_existing=True)
    row = await db.scalar(statement.with_for_update() if lock else statement)
    if row is None:
        raise CommandError('admin_pwa_partner_missing', 404)
    setting = await BotSettingRepository(db).get_record(PARTNER_SIGNUP_BONUS_USD_KEY)
    service = PartnerService(db)
    bonus = await service.get_signup_bonus_usd()
    if not bonus.is_finite() or bonus < 0 or bonus >= 10_000_000_000:
        raise CommandError('admin_pwa_partner_bonus_unavailable', 503)
    credit = await service.repo.get_signup_bonus(row.id)
    raw = {column.name: getattr(row, column.name) for column in Partner.__table__.columns}
    raw['bonus_setting'] = None if setting is None else (setting.value, setting.updated_at)
    raw['bonus_credit'] = None if credit is None else (credit.id, credit.amount_usd, credit.is_locked)
    projected = _public(row) | {'signup_bonus_usd': str(bonus if not row.signup_bonus_granted_at and credit is None else 0)}
    return row, projected, _hash(raw)


async def _authenticate(db, cookie, settings_obj):
    actor = await authenticate_admin_pwa_session(db, cookie, settings_obj)
    if actor is None or actor.auth_method != 'webauthn':
        raise CommandError('admin_pwa_unauthorized', 401)
    return actor


async def read_partners(db, *, session_cookie, request, settings_obj):
    if not _enabled(settings_obj):
        raise CommandError('not_found', 404)
    async with read_transaction(db):
        await _authenticate(db, session_cookie, settings_obj)
        if request.kind == 'settings':
            return {'settings': await _partner_settings_values(db),
                    'revision_hash': await _settings_revision(db)}
        if request.partner_id is not None:
            _, partner, _ = await _state(db, request.partner_id)
            return {'partner': partner}
        query = select(Partner.id, Partner.status, func.substr(Partner.contact_username, 1, 128).label('contact'))
        if request.before_id is not None:
            query = query.where(Partner.id < request.before_id)
        if request.status is not None:
            query = query.where(Partner.status == request.status)
        rows = (await db.execute(query.order_by(Partner.id.desc()).limit(31))).all()
        items = [{'id': r.id, 'status': r.status, 'contact_username': r.contact} for r in rows[:30]]
    return {'items': items, 'next_before_id': items[-1]['id'] if len(rows) > 30 else None}


async def prepare_partner(db, *, session_cookie, request, settings_obj):
    if not _enabled(settings_obj):
        raise CommandError('not_found', 404)
    async with read_transaction(db):
        await _authenticate(db, session_cookie, settings_obj)
        if isinstance(request, PreparePartnerSettings):
            current = await _partner_settings_values(db)
            proposed = request.settings.model_dump()
            if current == proposed:
                raise CommandError('admin_pwa_partner_settings_unchanged', 409)
            revision = await _settings_revision(db)
            command = PartnerSettingsCommand(**request.model_dump(), expected_hash=revision)
            return {'operation': command.operation_payload(),
                    'current': current | {'revision_hash': revision}, 'proposed': proposed}
        row, current, revision = await _state(db, request.partner_id)
        if current['status'] != _STATES[request.operation]:
            raise CommandError('confirmation_changed', 409)
        notice = await _application_notice(db, row, request.operation)
        command = PartnerCommand(**request.model_dump(), expected_hash=revision,
            notice_user_id=notice['user'].id if notice else None,
            notice_hash=notice['hash'] if notice else None)
    proposed = {'id': command.partner_id, 'operation': command.operation,
                'status': {'approve': 'active', 'reject': 'rejected', 'block': 'blocked', 'unblock': 'active'}[command.operation],
                'signup_bonus_usd': current['signup_bonus_usd'] if command.operation == 'approve' else '0'}
    proposed['notice_count'] = 1 if notice else 0
    if notice:
        proposed['notice_user_id'] = notice['user'].id
        proposed['notice_texts'] = notice['texts']
    return {'operation': command.operation_payload(), 'current': current, 'proposed': proposed}


async def _execute_partner_settings(db, *, session_cookie, request, settings_obj):
    command = PartnerSettingsCommand.model_validate(request.model_dump(exclude={'step_up_id'}))
    operation = command.operation_payload()
    async with db.begin():
        if db.get_bind().dialect.name == 'postgresql':
            await db.execute(text("SET LOCAL lock_timeout = '5000'"))
            await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        if not await consume_step_up_in_mutation(db, session_cookie=session_cookie,
                step_up_id=request.step_up_id, settings_obj=settings_obj, **operation):
            raise CommandError('admin_pwa_step_up_denied', 403)
        revision = await _settings_revision(db, lock=True)
        step = await db.get(AdminPwaStepUp, request.step_up_id)
        session = await db.get(AdminPwaSession, step.session_id, populate_existing=True)
        actor = await db.get(User, step.user_id, populate_existing=True)
        if (not _enabled(settings_obj) or actor is None or not await _authorized_pwa_owner(db, actor, settings_obj, now=datetime.now(timezone.utc), lock=True)
                or session is None or session.revoked_at is not None
                or min(_utc(step.expires_at), _utc(session.expires_at)) <= datetime.now(timezone.utc)):
            raise CommandError('admin_pwa_step_up_denied', 403)
        if revision != command.expected_hash:
            raise CommandError('confirmation_changed', 409)
        current = await _partner_settings_values(db)
        proposed = command.settings.model_dump()
        changed = [name for name, *_ in _SETTING_FIELDS if proposed[name] != current[name]]
        if not changed:
            raise CommandError('admin_pwa_partner_settings_unchanged', 409)
        service = PartnerService(db)
        for name, _, _, setter, precision in _SETTING_FIELDS:
            if name in changed:
                value = proposed[name] if precision is None else Decimal(proposed[name])
                await getattr(service, setter)(value)
        updated_revision = await _settings_revision(db)
        audit_id = str(uuid4())
        db.add(AdminPwaCommandAudit(id=audit_id, step_up_id=step.id, actor_user_id=actor.id, target_user_id=None,
            action=operation['action'], target=operation['target'], payload_hash=operation_digest(**operation),
            result_json=json.dumps({'kind': 'settings', 'changed_fields': changed,
                                    'before_hash': revision, 'after_hash': updated_revision})))
        await db.flush()
    return {'command_id': audit_id, 'settings': proposed, 'revision_hash': updated_revision}


async def execute_partner(db, *, session_cookie, request, settings_obj):
    if not _enabled(settings_obj):
        raise CommandError('not_found', 404)
    if isinstance(request, ExecutePartnerSettings):
        return await _execute_partner_settings(db, session_cookie=session_cookie, request=request, settings_obj=settings_obj)
    command = PartnerCommand.model_validate(request.model_dump(exclude={'step_up_id'}))
    operation = command.operation_payload()
    async with db.begin():
        if db.get_bind().dialect.name == 'postgresql':
            await db.execute(text("SET LOCAL lock_timeout = '5000'"))
            await db.execute(text("SET LOCAL statement_timeout = '8000'"))
        if not await consume_step_up_in_mutation(db, session_cookie=session_cookie, step_up_id=request.step_up_id,
                                                settings_obj=settings_obj, **operation):
            raise CommandError('admin_pwa_step_up_denied', 403)
        step = await db.get(AdminPwaStepUp, request.step_up_id)
        session = await db.get(AdminPwaSession, step.session_id)
        actor = await db.get(User, step.user_id)
        row, before, revision = await _state(db, command.partner_id, lock=True)
        if (not _enabled(settings_obj) or not await _authorized_pwa_owner(db, actor, settings_obj, now=datetime.now(timezone.utc), lock=True) or session.revoked_at is not None
                or min(_utc(step.expires_at), _utc(session.expires_at)) <= datetime.now(timezone.utc)):
            raise CommandError('admin_pwa_step_up_denied', 403)
        if revision != command.expected_hash or row.status != _STATES[command.operation]:
            raise CommandError('confirmation_changed', 409)
        notice = await _application_notice(db, row, command.operation, lock=True)
        if ((notice is None) != (command.notice_user_id is None)
                or notice is not None and (notice['user'].id != command.notice_user_id
                    or notice['hash'] != command.notice_hash)):
            raise CommandError('confirmation_changed', 409)
        actor = await db.scalar(select(User).where(User.id == actor.id).execution_options(populate_existing=True))
        if (not _enabled(settings_obj) or actor is None or not await _authorized_pwa_owner(db, actor, settings_obj, now=datetime.now(timezone.utc), lock=True)
                or session.revoked_at is not None
                or min(_utc(step.expires_at), _utc(session.expires_at)) <= datetime.now(timezone.utc)):
            raise CommandError('admin_pwa_step_up_denied', 403)
        service = PartnerService(db)
        if command.operation == 'approve':
            await service.approve(row, actor.telegram_id)
        elif command.operation == 'reject':
            await service.repo.set_status(row, 'rejected', actor.telegram_id)
        elif command.operation == 'block':
            await service.block(row, actor.telegram_id)
        else:
            await service.unblock(row, actor.telegram_id)
        audit_id = str(uuid4())
        db.add(AdminPwaCommandAudit(id=audit_id, step_up_id=step.id, actor_user_id=actor.id, target_user_id=None,
            action=operation['action'], target=operation['target'], payload_hash=operation_digest(**operation),
            result_json=json.dumps({'operation': command.operation, 'status': row.status, 'before_hash': revision,
                'signup_bonus_usd': before['signup_bonus_usd'] if command.operation == 'approve' else '0',
                'notice_queued': notice is not None})))
        await db.flush()
        if notice is not None:
            from app.admin_api.pwa_outbound import enqueue_reviewed_message
            await enqueue_reviewed_message(db, command_id=audit_id, actor_user_id=actor.id,
                session_id=session.id, target_user_id=notice['user'].id, kind='direct',
                texts=notice['texts'], filters={}, snapshots=[notice['snapshot']],
                digest=_hash([notice['snapshot']]))
        result = _public(row)
    return {'command_id': audit_id, 'partner': result, 'job_id': audit_id if notice is not None else None,
        'notice_queued': notice is not None}


def create_admin_pwa_partners_router(*, settings_obj, session_factory, drainer=None):
    router = APIRouter(tags=['admin-pwa-partners'])
    async def handle(request, task, validate, *, background=None):
        failure = _guard_post(request, settings_obj)
        if failure is not None:
            return failure
        cookie = request.cookies.get(ADMIN_PWA_COOKIE_NAME, '')
        if not cookie:
            return _reply(401, 'admin_pwa_unauthorized')
        try:
            parsed = validate(await _body(request, 4096))
        except ValidationError:
            return _reply(400, 'admin_pwa_invalid_payload')
        try:
            async with session_factory() as db:
                result = await task(db, session_cookie=cookie, request=parsed, settings_obj=settings_obj)
        except CommandError as exc:
            return _reply(exc.status, str(exc))
        except Exception:
            logger.error('Admin PWA partner command unavailable')
            return _reply(503, 'admin_pwa_command_unavailable')
        if background is not None and drainer is not None and result.get('job_id'):
            background.add_task(drainer, result['job_id'])
        return JSONResponse({'ok': True, **result}, headers=_PRIVATE_HEADERS)
    @router.post('/api/admin/v1/partners/read')
    async def read(request: Request):
        return await handle(request, read_partners, PartnerRead.model_validate)
    @router.post('/api/admin/v1/partners/prepare')
    async def prepare(request: Request):
        return await handle(request, prepare_partner, _PREPARE.validate_python)
    @router.post('/api/admin/v1/partners/save')
    async def save(request: Request, background: BackgroundTasks):
        return await handle(request, execute_partner, _EXECUTE.validate_python, background=background)
    return router
