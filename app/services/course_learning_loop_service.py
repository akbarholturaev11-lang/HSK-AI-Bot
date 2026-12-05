"""Default-OFF allocation foundation; map metadata never authorizes treatment.

The authenticated adapter owns the transaction and commits before returning.
Receipt authorization, renderers and outcome analysis are subsequent packages.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.user_access_state_service import UserAccessStateService
from app.services.monitoring.backend import report_server_failure

logger = logging.getLogger(__name__)
EXPERIMENT_ID = "learning_loop_v1"
SETTINGS_KEY = "course_learning_loop_v1"
CAPABILITY_HEADER = "X-HSK-Course-Capabilities"
ASSIGNED_EVENT = "learning_loop_assigned"
SHADOW_EVENT = "learning_loop_shadow_seen"
FALLBACK_EVENT = "learning_loop_fallback"
EVENT_NAMES = (ASSIGNED_EVENT, SHADOW_EVENT, FALLBACK_EVENT)
RECEIPT_EVENT_NAMES = tuple("learning_loop_receipt_" + stage for stage in ("issued", "started", "shown", "revealed", "answered", "key_exposed"))
RESULT_EVENT_NAMES = ("learning_loop_mission_demonstrated", "learning_loop_result_baseline")
ASSIGNMENT_KEY = EXPERIMENT_ID + ":assigned:v1"
ALLOCATION_SEED = "learning_loop_v1:allocation:1"
BASELINE_REVISION = "434c7af3b557dd147ff1977abf7c13d7d4e985cd"
CONTENT_VERSION = "6d3b0a86a640a27791c0920c63f0bc807531811b"
Client = Literal["telegram", "iphone_pwa", "android"]
Mode = Literal["off", "shadow", "ab"]


def _utc(stamp: datetime) -> datetime:
    return stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp.astimezone(timezone.utc)


def has_capability(value: str | None) -> bool:
    # No truthiness/coercion, UA inference or optimistic renderer detection.
    return value == EXPERIMENT_ID


def _report_failure(client: str) -> None:
    site = {"telegram": "v3_map", "iphone_pwa": "v3_pwa_map", "android": "v3_android_course_map"}.get(client)
    if site:
        report_server_failure("lessons", "server_exception", site)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class ModeUpdate(_Strict):
    mode: Mode
    veto: bool


class LearningLoopSettings(ModeUpdate):
    mode: Mode = "off"
    veto: bool = False
    revision: Annotated[int, Field(ge=0)] = 0
    activated_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def activation_required(self):
        if self.mode == "ab" and self.activated_at is None:
            raise ValueError("learning_loop_activation_required")
        return self

    @classmethod
    def from_raw(cls, raw: str | None) -> LearningLoopSettings | None:
        if raw is None:
            return cls()
        try:
            value = cls.model_validate_json(raw)
            return value if value.model_fields_set == set(cls.model_fields) else None
        except (ValidationError, ValueError):
            return None


class Assignment(_Strict):
    experiment_id: Literal["learning_loop_v1"] = EXPERIMENT_ID
    version: Annotated[int, Field(ge=1, le=1)] = 1
    seed: Literal["learning_loop_v1:allocation:1"] = ALLOCATION_SEED
    baseline_revision: Literal[BASELINE_REVISION] = BASELINE_REVISION
    content_version: Literal[CONTENT_VERSION] = CONTENT_VERSION
    arm: Literal["control", "treatment"]
    bucket: Annotated[int, Field(ge=0, lt=100)]
    cohort: Literal["new", "existing"]
    ab_enrolled_at: AwareDatetime
    activated_at: AwareDatetime
    client: Client
    access_state: Literal["paid", "temporary_trial", "trial", "free", "expired"]
    # Current access cannot establish first-ever purchase eligibility. Keep
    # this frozen unknown until the reviewed history join is implemented.
    purchase_eligibility: Literal["unknown"] = "unknown"

    @model_validator(mode="after")
    def coherent(self):
        if self.ab_enrolled_at < self.activated_at:
            raise ValueError("learning_loop_before_activation")
        if self.arm != ("treatment" if self.bucket < 50 else "control"):
            raise ValueError("learning_loop_arm_conflict")
        return self


def assignment_bucket(user_id: int, *, shadow: bool = False) -> int:
    namespace = ALLOCATION_SEED + (":shadow" if shadow else ":ab")
    return int.from_bytes(hashlib.sha256(f"{namespace}:{user_id}".encode()).digest()[:8], "big") % 100


class CourseLearningLoopService:
    def __init__(self, session):
        self.session = session
        self.settings = BotSettingRepository(session)

    async def get_settings(self) -> LearningLoopSettings | None:
        return LearningLoopSettings.from_raw(await self.settings.get(SETTINGS_KEY))

    async def save_settings(self, *, mode: str, veto: bool, now: datetime | None = None):
        update = ModeUpdate(mode=mode, veto=veto)
        await self.settings.lock_key(SETTINGS_KEY)
        current = await self.get_settings()
        if current is None:
            if update.mode != "off":
                raise ValueError("learning_loop_invalid_settings")
            current = LearningLoopSettings()
        stamp = _utc(now or datetime.now(timezone.utc))
        changed = (update.mode, update.veto) != (current.mode, current.veto)
        result = LearningLoopSettings(
            **update.model_dump(), revision=current.revision + int(changed),
            activated_at=current.activated_at or (stamp if update.mode == "ab" else None),
        )
        await self.settings.set(SETTINGS_KEY, result.model_dump_json())
        return result

    async def _assignment(self, user_id: int):
        # Two rows are sufficient to detect conflicting evidence; never load
        # account history or accept a Telegram alias as the canonical owner.
        rows = (await self.session.scalars(select(Event).where(
            Event.user_id == user_id, Event.event_name == ASSIGNED_EVENT,
        ).order_by(Event.id).limit(2))).all()
        if not rows:
            return None, False
        row = rows[0]
        try:
            data = Assignment.model_validate_json(row.payload_json or "")
            valid = (len(rows) == 1 and row.source == EXPERIMENT_ID
                     and data.model_fields_set == set(Assignment.model_fields)
                     and row.dedupe_key == ASSIGNMENT_KEY
                     and row.user_id == user_id
                     and data.bucket == assignment_bucket(user_id)
                     and _utc(row.created_at) == data.ab_enrolled_at)
            return (data, False) if valid else (None, True)
        except (ValidationError, ValueError, TypeError):
            return None, True

    async def _fact(self, user_id: int, name: str, key: str, payload: dict, stamp: datetime, *, session_id=None):
        if await self.session.scalar(select(Event.id).where(
            Event.user_id == user_id, Event.event_name == name, Event.dedupe_key == key,
        ).limit(1)):
            return
        try:
            async with self.session.begin_nested():
                self.session.add(Event(user_id=user_id, telegram_id=None, event_name=name,
                    source=EXPERIMENT_ID, dedupe_key=key, created_at=stamp, session_id=session_id,
                    payload_json=json.dumps(payload, sort_keys=True, separators=(",", ":"))))
                await self.session.flush()
        except IntegrityError:
            # The assignment caller must reread the committed winner, never
            # return its losing candidate. Observation facts are idempotent.
            pass

    async def resolve_map(self, user, *, client: Client, capability: str | None = None,
                          now: datetime | None = None) -> dict | None:
        """Optional metadata only. Failed allocation leaves the base map intact."""
        try:
            async with self.session.begin_nested():
                return await self._resolve(user, client=client, capability=capability, now=now)
        except Exception:
            # No exception/SQL parameters, identity, answers or transport data.
            logger.warning("Learning loop allocation unavailable; base path retained")
            _report_failure(client)
            return None

    async def _resolve(self, user, *, client, capability, now):
        if client not in ("telegram", "iphone_pwa", "android") or not getattr(user, "id", None):
            return None
        config = await self.get_settings()
        if config is None:
            _report_failure(client)
            return None
        if config.mode == "off" or config.veto:
            return None
        # Serialize first enrollment, account attachment/switch and purge.
        user = await self.session.scalar(select(User).where(User.id == user.id)
            .with_for_update(key_share=True).execution_options(populate_existing=True))
        stamp = _utc(now or datetime.now(timezone.utc))
        if user is None or UserAccessStateService.classify(user, now=stamp) == "blocked":
            return None
        # Fence mode changes through the enrollment commit, including the
        # absent setting row. The signed writer uses the exclusive same key.
        await self.settings.lock_key(SETTINGS_KEY, shared=True)
        # Fresh read after waiting for the account lock. No positive mode cache.
        config = await self.get_settings()
        if config is None or config.mode == "off" or config.veto:
            return None
        data, invalid = await self._assignment(user.id)
        reason = "invalid_assignment" if invalid else None
        capable = has_capability(capability)
        if not capable:
            reason = reason or "capability_missing"
        if data and (config.activated_at != data.activated_at):
            reason = "activation_conflict"
        if reason:
            if invalid or reason == "activation_conflict":
                _report_failure(client)
            if data or invalid:
                await self._fact(user.id, FALLBACK_EVENT,
                    f"{EXPERIMENT_ID}:fallback:{config.revision}:{stamp.date()}:{reason}",
                    {"reason": reason, "client": client, "revision": config.revision}, stamp)
            return None
        if config.mode == "shadow" and data is None:
            bucket = assignment_bucket(user.id, shadow=True)
            await self._fact(user.id, SHADOW_EVENT,
                f"{EXPERIMENT_ID}:shadow:{config.revision}:{stamp.date()}",
                {"shadow_seen_at": stamp.isoformat(), "client": client, "revision": config.revision,
                 "preview_arm": "treatment" if bucket < 50 else "control"}, stamp)
            return None
        if data is None:
            if (not config.activated_at or stamp < config.activated_at
                    or not user.created_at or _utc(user.created_at) > stamp):
                return None
            bucket = assignment_bucket(user.id)
            candidate = Assignment(arm="treatment" if bucket < 50 else "control", bucket=bucket,
                cohort="new" if _utc(user.created_at) >= config.activated_at else "existing",
                ab_enrolled_at=stamp, activated_at=config.activated_at, client=client,
                access_state=UserAccessStateService.classify(user, now=stamp))
            await self._fact(user.id, ASSIGNED_EVENT, ASSIGNMENT_KEY, candidate.model_dump(mode="json"), stamp)
            data, invalid = await self._assignment(user.id)
            if invalid or data is None:
                return None
        return {"experiment_id": EXPERIMENT_ID, "mode": config.mode, "revision": config.revision,
                "arm": data.arm, "ab_enrolled_at": data.ab_enrolled_at.isoformat(),
                # Only a later, independently authorized receipt can permit an
                # item. Assignment/map metadata is never such permission.
                "treatment_available": False}


async def allocation_counts(db, *, since: datetime, now: datetime) -> dict:
    """At most eleven aggregate rows, full window; no 5,000-row detail cutoff.

    These are storage/coverage diagnostics, not validated ITT or efficacy.
    The outcome report remains unavailable until task 4.3.
    """
    rows = (await db.execute(select(Event.event_name, func.count(), func.count(func.distinct(Event.user_id)))
        .join(User, User.id == Event.user_id).where(Event.source == EXPERIMENT_ID,
            Event.event_name.in_(EVENT_NAMES + RECEIPT_EVENT_NAMES + RESULT_EVENT_NAMES), Event.created_at >= since, Event.created_at <= now)
        .group_by(Event.event_name))).all()
    counts = {name: (facts, accounts) for name, facts, accounts in rows}
    return {"assignment_facts": counts.get(ASSIGNED_EVENT, (0, 0))[0],
            "assigned_accounts": counts.get(ASSIGNED_EVENT, (0, 0))[1],
            "shadow_observations": counts.get(SHADOW_EVENT, (0, 0))[0],
            "fallback_facts": counts.get(FALLBACK_EVENT, (0, 0))[0],
            "receipts": {stage: counts.get("learning_loop_receipt_" + stage, (0, 0))[0]
                         for stage in ("issued", "started", "shown", "revealed", "answered")},
            "result_evidence": {"demonstration_facts": counts.get(RESULT_EVENT_NAMES[0], (0, 0))[0],
                "demonstrated_accounts": counts.get(RESULT_EVENT_NAMES[0], (0, 0))[1],
                "baseline_facts": counts.get(RESULT_EVENT_NAMES[1], (0, 0))[0]},
            "outcomes": None, "treatment_delivery": None}
