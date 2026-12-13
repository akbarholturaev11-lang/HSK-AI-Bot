"""Default-OFF allocation foundation; map metadata never authorizes treatment.

The authenticated adapter owns the transaction and commits before returning.
Receipt authorization, renderers and outcome analysis are subsequent packages.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import case, func, literal, select
from sqlalchemy.exc import IntegrityError

from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.user_access_state_service import UserAccessStateService
from app.services.monitoring.backend import report_server_failure

logger = logging.getLogger(__name__)
EXPERIMENT_ID = "learning_loop_v1"
# The short pilot is closed. Keep its client capability, allocation seed
# and answer-exposure fences. Only the paced run owns this clock and facts.
DELIVERY_VERSION = "paced_words_v1"
RUN_SOURCE = "learning_loop_" + DELIVERY_VERSION
SETTINGS_KEY = "course_" + RUN_SOURCE
EXPERIMENT_DURATION = timedelta(days=28)
FINAL_REPORT_DELAY = timedelta(days=45)
CAPABILITY_HEADER = "X-HSK-Course-Capabilities"
ASSIGNED_EVENT = "learning_loop_assigned"
SHADOW_EVENT = "learning_loop_shadow_seen"
FALLBACK_EVENT = "learning_loop_fallback"
EVENT_NAMES = (ASSIGNED_EVENT, SHADOW_EVENT, FALLBACK_EVENT)
RECEIPT_EVENT_NAMES = tuple("learning_loop_receipt_" + stage for stage in ("issued", "started", "shown", "revealed", "answered", "key_exposed"))
RESULT_EVENT_NAMES = ("learning_loop_mission_demonstrated", "learning_loop_result_baseline")
# 4.2 observations (design D14). The plan fact is one passive offered or
# non-delivery record per account, part and planned probe; the receipt
# observations come from the client and carry only a closed reason.
PLAN_EVENT = "learning_loop_plan_observed"
OBSERVATION_REASONS = {
    "exit": ("lesson_closed", "app_closed"),
    "audio": ("role", "plain"),
    "fallback": ("start_expired", "start_failed", "render_failed", "answer_unavailable"),
}
OBSERVATION_EVENTS = {kind: "learning_loop_receipt_" + kind for kind in OBSERVATION_REASONS}
OBSERVATION_EVENT_NAMES = (PLAN_EVENT,) + tuple(OBSERVATION_EVENTS.values())
PLAN_PROBE = ("placed", "not_placed", "none")
PLAN_TREATMENT = ("placed", "no_budget", "reservation_budget", "no_retrieval", "unavailable",
                  "reserved_slots", "no_plan", "none")
# A client may hold an observation in its outbox this long (process death,
# offline). Reports count it at the server-accepted time, never the device's.
OBSERVATION_PENDING_MAX_MS = 36 * 60 * 60 * 1000
LATE_SECONDS = 60
ASSIGNMENT_KEY = RUN_SOURCE + ":assigned:v1"
ALLOCATION_SEED = "learning_loop_v1:allocation:1"
BASELINE_REVISION = "434c7af3b557dd147ff1977abf7c13d7d4e985cd"
CONTENT_VERSION = DELIVERY_VERSION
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
    policy_version: Annotated[int, Field(ge=1, le=1)] | None = 1

    def for_time(self, stamp: datetime) -> LearningLoopSettings:
        """Effective OFF outside the original calendar window; never renew T0.

        Keep the persisted setting/revision intact. Read paths can project OFF
        without a scheduler, while a signed OFF command still persists normally.
        """
        if self.mode == "ab" and self.activated_at is not None:
            elapsed = _utc(stamp)-_utc(self.activated_at)
            if self.policy_version != 1 or not timedelta(0) <= elapsed < EXPERIMENT_DURATION:
                return self.model_copy(update={"mode": "off"})
        return self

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
            if value.model_fields_set == set(cls.model_fields)-{"policy_version"}:
                # Recognize the original stored shape without certifying a
                # historical activation under a protocol it never froze.
                return value.model_copy(update={"policy_version": None})
            return value if value.model_fields_set == set(cls.model_fields) else None
        except (ValidationError, ValueError):
            return None


class BusinessBaseline(_Strict):
    history: Literal["retained_ledger", "unknown"]
    trial_used: bool
    sales_arm: Literal["control", "treatment", "unassigned", "non_ab", "unknown"]


class Assignment(_Strict):
    experiment_id: Literal["learning_loop_v1"] = EXPERIMENT_ID
    version: Annotated[int, Field(ge=1, le=2)] = 1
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
    purchase_eligibility: Literal["unknown", "eligible", "prior_paid"] = "unknown"
    business: BusinessBaseline | None = None

    @model_validator(mode="after")
    def coherent(self):
        if self.ab_enrolled_at < self.activated_at:
            raise ValueError("learning_loop_before_activation")
        if self.arm != ("treatment" if self.bucket < 50 else "control"):
            raise ValueError("learning_loop_arm_conflict")
        if self.version == 1 and (self.business is not None or self.purchase_eligibility != "unknown"):
            raise ValueError("learning_loop_legacy_business")
        if self.version == 2 and (self.business is None
                or self.business.model_fields_set != set(BusinessBaseline.model_fields)
                or (self.purchase_eligibility == "eligible" and self.business.history != "retained_ledger")):
            raise ValueError("learning_loop_incomplete_business")
        return self

    def complete(self):
        # Original v1 bytes have no business field. Never rewrite or infer a
        # baseline for them; explicit null from v1 serializers is also valid.
        fields = set(type(self).model_fields)
        return (self.model_fields_set == fields or
                (self.version == 1 and self.model_fields_set == fields - {"business"}))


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
        if (update.mode == "ab" and not update.veto and current.activated_at is not None
                and (current.policy_version != 1 or stamp-_utc(current.activated_at) >= EXPERIMENT_DURATION)):
            raise ValueError("learning_loop_invalid_settings")
        if update.mode == "ab" and current.activated_at is None:
            # A signed OFF repair of corrupt/missing settings cannot silently
            # restart an experiment whose original enrollment already exists.
            prior = await self.session.scalar(select(Event.id).where(
                Event.source == RUN_SOURCE, Event.event_name == ASSIGNED_EVENT).limit(1))
            if prior is not None:
                raise ValueError("learning_loop_invalid_settings")
        changed = (update.mode, update.veto) != (current.mode, current.veto)
        result = LearningLoopSettings(
            **update.model_dump(), revision=current.revision + int(changed),
            activated_at=current.activated_at or (stamp if update.mode == "ab" else None),
            policy_version=current.policy_version if current.activated_at else 1,
        )
        await self.settings.set(SETTINGS_KEY, result.model_dump_json())
        return result

    async def _assignment(self, user_id: int):
        # Two rows are sufficient to detect conflicting evidence; never load
        # account history or accept a Telegram alias as the canonical owner.
        rows = (await self.session.scalars(select(Event).where(
            Event.user_id == user_id, Event.event_name == ASSIGNED_EVENT,
            Event.source != EXPERIMENT_ID,  # closed pilot only, still reject unknown sources
        ).order_by(Event.id).limit(2))).all()
        if not rows:
            return None, False
        row = rows[0]
        try:
            data = Assignment.model_validate_json(row.payload_json or "")
            valid = (len(rows) == 1 and row.source == RUN_SOURCE
                     and data.complete()
                     and row.dedupe_key == ASSIGNMENT_KEY
                     and row.user_id == user_id
                     and data.bucket == assignment_bucket(user_id)
                     and _utc(row.created_at) == data.ab_enrolled_at)
            return (data, False) if valid else (None, True)
        except (ValidationError, ValueError, TypeError):
            return None, True

    async def _fact(self, user_id: int, name: str, key: str, payload: dict, stamp: datetime, *, session_id=None,
                    level=None, lesson_order=None):
        if await self.session.scalar(select(Event.id).where(
            Event.user_id == user_id, Event.event_name == name, Event.dedupe_key == key,
        ).limit(1)):
            return
        try:
            async with self.session.begin_nested():
                self.session.add(Event(user_id=user_id, telegram_id=None, event_name=name,
                    source=RUN_SOURCE, dedupe_key=key, created_at=stamp, session_id=session_id,
                    level=level, lesson_order=lesson_order,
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
        config = config.for_time(_utc(now or datetime.now(timezone.utc)))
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
        if config is not None:
            config = config.for_time(_utc(now or datetime.now(timezone.utc)))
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
                    f"{RUN_SOURCE}:fallback:{config.revision}:{stamp.date()}:{reason}",
                    {"reason": reason, "client": client, "revision": config.revision}, stamp)
            return None
        if config.mode == "shadow" and data is None:
            bucket = assignment_bucket(user.id, shadow=True)
            await self._fact(user.id, SHADOW_EVENT,
                f"{RUN_SOURCE}:shadow:{config.revision}:{stamp.date()}",
                {"shadow_seen_at": stamp.isoformat(), "client": client, "revision": config.revision,
                 "preview_arm": "treatment" if bucket < 50 else "control"}, stamp)
            return None
        if data is None:
            if (not config.activated_at or stamp < config.activated_at
                    or not user.created_at or _utc(user.created_at) > stamp):
                return None
            bucket = assignment_bucket(user.id)
            from app.services.course_learning_loop_business_service import business_baseline
            eligibility, business = await business_baseline(self.session, user, now=stamp)
            candidate = Assignment(arm="treatment" if bucket < 50 else "control", bucket=bucket,
                version=2, purchase_eligibility=eligibility, business=BusinessBaseline(**business),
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


def _payload_word(dialect: str, name: str):
    """A top-level server-written `"name":"word"` value, or NULL.

    Every learning-loop writer stores compact sorted JSON built on the server,
    so the field is matched exactly; anything else stays NULL and is counted
    as unrecognized rather than guessed.
    """
    if dialect == "postgresql":
        return func.substring(Event.payload_json, literal(f'"{name}":"([a-z_]{{1,40}})"'))
    value = func.json_extract(Event.payload_json, f"$.{name}")
    return case((func.json_valid(Event.payload_json) == 1,
                 case((func.json_type(Event.payload_json, f"$.{name}") == "text", value))))


async def delivery_counts(db, *, since: datetime, now: datetime) -> dict:
    """Complete grouped aggregates of the 4.2 observations; no detail rows.

    Plans are offered/non-delivery facts per arm; receipt observations are
    counted by kind and closed reason at their server-accepted time. These are
    coverage facts, not delivery success, exposure or learning outcomes.
    """
    dialect = db.get_bind().dialect.name
    window = (Event.source == RUN_SOURCE, Event.created_at >= since, Event.created_at <= now)
    arm, probe, treatment = (_payload_word(dialect, key) for key in ("arm", "probe", "treatment"))
    by_arm = (await db.execute(select(arm, func.count(), func.count(func.distinct(Event.user_id)))
        .join(User, User.id == Event.user_id).where(Event.event_name == PLAN_EVENT, *window)
        .group_by(arm))).all()
    combos = (await db.execute(select(arm, probe, treatment, func.count())
        .join(User, User.id == Event.user_id).where(Event.event_name == PLAN_EVENT, *window)
        .group_by(arm, probe, treatment))).all()
    plans, unrecognized = {}, 0
    for name in ("treatment", "control"):
        plans[name] = {"facts": 0, "accounts": 0, "probe": {key: 0 for key in PLAN_PROBE}}
        if name == "treatment":
            plans[name]["delivery"] = {key: 0 for key in PLAN_TREATMENT if key != "none"}
    for name, facts, accounts in by_arm:
        if name in plans:
            plans[name].update(facts=facts, accounts=accounts)
    for name, probe_state, delivery, facts in combos:
        if name not in plans or probe_state not in PLAN_PROBE:
            unrecognized += facts
            continue
        plans[name]["probe"][probe_state] += facts
        if name == "treatment":
            if delivery in plans[name]["delivery"]:
                plans[name]["delivery"][delivery] += facts
            else:
                unrecognized += facts
    reason, pending = _payload_word(dialect, "reason"), _payload_word(dialect, "pending")
    rows = (await db.execute(select(Event.event_name, reason, pending, func.count())
        .join(User, User.id == Event.user_id)
        .where(Event.event_name.in_(tuple(OBSERVATION_EVENTS.values())), *window)
        .group_by(Event.event_name, reason, pending))).all()
    accounts = dict((await db.execute(select(Event.event_name, func.count(func.distinct(Event.user_id)))
        .join(User, User.id == Event.user_id)
        .where(Event.event_name.in_(tuple(OBSERVATION_EVENTS.values())), *window)
        .group_by(Event.event_name))).all())
    observations = {kind: {"facts": 0, "accounts": accounts.get(name, 0),
                           "reasons": {key: 0 for key in OBSERVATION_REASONS[kind]}}
                    for kind, name in OBSERVATION_EVENTS.items()}
    late = 0
    kinds = {name: kind for kind, name in OBSERVATION_EVENTS.items()}
    for name, why, delay, facts in rows:
        bucket = observations[kinds[name]]
        if why not in bucket["reasons"] or delay not in ("prompt", "late"):
            unrecognized += facts
            continue
        bucket["facts"] += facts
        bucket["reasons"][why] += facts
        late += facts if delay == "late" else 0
    return {"plans": plans, "observations": observations, "late_observations": late,
            "unrecognized_facts": unrecognized, "time_basis": "server_accepted"}


async def allocation_counts(db, *, since: datetime, now: datetime) -> dict:
    """At most eleven aggregate rows, full window; no 5,000-row detail cutoff.

    These are storage/coverage diagnostics, not validated ITT or efficacy.
    The outcome report remains unavailable until task 4.3.
    """
    rows = (await db.execute(select(Event.event_name, func.count(), func.count(func.distinct(Event.user_id)))
        .join(User, User.id == Event.user_id).where(Event.source == RUN_SOURCE,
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
            "outcomes": None, "treatment_delivery": await delivery_counts(db, since=since, now=now)}
