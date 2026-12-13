"""Purpose-bound private exercise evidence. No XP, progress or quota writes.

Adapters commit before returning any question, key or verdict. The content
compiler is a later package: absent private, source-matched material gives
base, never a question copied from the key-exposed legacy lesson bundle.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
from pathlib import Path
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Annotated, Literal
from uuid import UUID, uuid4, uuid5

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import delete, func, select

from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.repositories.course_progress_repo import CourseProgressRepository
from app.services.course_adaptive_lesson_service import _grade
from app.services.course_levels import content_level
from app.services.course_learning_loop_content import ReceiptPresentation, content_digest, load_part_content, review_fingerprints
from app.services.course_learning_loop_service import (
    DELIVERY_VERSION, LATE_SECONDS, OBSERVATION_EVENTS, OBSERVATION_PENDING_MAX_MS, OBSERVATION_REASONS, PLAN_EVENT,
    CourseLearningLoopService, EXPERIMENT_ID, RUN_SOURCE, RECEIPT_EVENT_NAMES, _utc, has_capability,
)
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_knowledge_collection_service import assessment_target, schedule_assessment, word_form_key
from app.services.course_v3_parts import total_parts
from app.services.entitlements.lesson_access import LessonAccessService
from app.services.entitlements.state import EntitlementState, resolve_state
from app.services.monitoring.backend import report_server_failure

logger = logging.getLogger(__name__)

Purpose = Literal["formative", "mission", "probe_immediate", "probe_delayed"]
PROBE_PURPOSES = frozenset({"probe_immediate", "probe_delayed"})
RECEIPT_EVENTS = RECEIPT_EVENT_NAMES
RETENTION_DAYS = 90
START_SECONDS = 45
MODE_MAX_AGE = 15
BASE = {"ok": True, "enabled": False, "receipt": None}
ROOT = Path(__file__).resolve().parents[1]
PRIVATE_CONTENT = ROOT / "course_content" / "learning_loop"
COURSE_CONTENT = ROOT / "static" / "course_v3_data"
Identifier = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_.:-]+$")]
ShortText = Annotated[str, Field(min_length=1, max_length=700)]


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class ReceiptError(Exception):
    def __init__(self, code: str, status_code: int = 409):
        super().__init__(code)
        self.code, self.status_code = code, status_code


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class ReceiptQuestion(_Strict):
    prompt: ShortText
    pinyin: str = Field(default="", max_length=700)
    translation: str = Field(default="", max_length=700)
    options: list[ShortText] | None = Field(default=None, min_length=2, max_length=8)
    answer_index: int | None = Field(default=None, ge=0, le=7)
    tokens: list[Annotated[str, Field(min_length=1, max_length=200)]] | None = Field(default=None, min_length=1, max_length=30)
    answer_tokens: list[Annotated[str, Field(min_length=1, max_length=200)]] | None = Field(default=None, min_length=1, max_length=30)
    explanation: str = Field(default="", max_length=600)

    @model_validator(mode="after")
    def valid_key(self):
        if self.options is not None:
            if self.tokens is not None or self.answer_tokens is not None or self.answer_index is None or self.answer_index >= len(self.options):
                raise ValueError("invalid choice key")
        elif not self.tokens or self.answer_index is not None or sorted(self.tokens) != sorted(self.answer_tokens or []):
            raise ValueError("invalid token key")
        return self

    def public(self):
        # Explicit projection: no explanation, key, correct flag or arbitrary
        # compiler fields can cross this boundary before answer/reveal.
        return self.model_dump(include={"prompt", "pinyin", "translation", "options", "tokens"}, exclude_none=True)


class ReceiptSnapshot(_Strict):
    version: Literal[1]
    item_id: Identifier
    purpose: Purpose
    objective_id: Identifier
    response_mode: Literal["recognition_choice", "listening_choice", "tiles"]
    rubric_version: Identifier
    source_sha: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    source_refs: list[Identifier] = Field(min_length=1, max_length=12)
    # Compiled repetitions share a stable task identity across parts. Legacy
    # receipts retain their original per-part identity without reinterpretation.
    exposure_id: Identifier | None = None
    language: Literal["uz", "ru", "tj"]
    # Only formative practice may opt into the existing local-grade path.
    key_exposed: bool = False
    question: ReceiptQuestion
    presentation: ReceiptPresentation | None = None

    @model_validator(mode="after")
    def coherent(self):
        if self.key_exposed and self.purpose != "formative":
            raise ValueError("verified receipts cannot expose a key")
        if (self.response_mode == "tiles") != (self.question.tokens is not None):
            raise ValueError("response mode/key mismatch")
        if self.presentation is not None:
            model = self.presentation.turns[self.presentation.target_turn_index]
            if self.presentation.target_turn_index == 0 and (
                    self.purpose != "mission" or self.rubric_version != "word_recognition_v1"
                    or self.response_mode != "recognition_choice" or self.source_refs != [model.source_ref]
                    or self.question.prompt != model.translation or self.question.options.count(model.zh) != 1
                    or self.question.options[self.question.answer_index] != model.zh):
                raise ValueError("word mission model/key mismatch")
            target = model.zh
            expected = ("".join(self.question.answer_tokens or []) if self.question.tokens is not None
                        else self.question.options[self.question.answer_index])
            def clean(text):
                return re.sub(r"[\s，。！？、；：,.!?;:]", "", text)
            if clean(target) != clean(expected):
                raise ValueError("presentation model/key mismatch")
            prefix = self.presentation.turns[:self.presentation.target_turn_index]
            if self.presentation.family == "scene" and any(clean(target) in clean(turn.zh) for turn in prefix):
                raise ValueError("scene prefix exposes the model")
        return self

    def exposure_key(self, level, lesson_order):
        # A new UUID, locale, purpose, source/rubric revision or mode label
        # cannot make the same task's known key unseen. Truly new compiled
        # tasks need new item identities; source/mode provenance stays in facts.
        identity = [self.exposure_id] if self.exposure_id else [level, lesson_order, self.item_id]
        return EXPERIMENT_ID + ":exposed:" + _digest(_json(identity))


def load_receipt_snapshot(*, level: str, lesson_order: int, language: str, item_id: str, purpose: str):
    """Private compiler output only, bound to the exact original source bytes.

    The companion compiler pins agent-reviewed source material. Missing or
    stale content falls back; no task is inferred from an exposed legacy key.
    """
    if level not in {"hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"} or language not in {"uz", "ru", "tj"}:
        return None
    path = PRIVATE_CONTENT / level / f"lesson_{lesson_order}_{language}.json"
    if not path.is_file():
        return None
    if path.stat().st_size > 65536:
        raise ValueError("receipt sidecar too large")
    bundle = json.loads(path.read_text(encoding="utf-8"))
    version = bundle.get("version")
    fields = {"version", "source_sha", "tasks"} | ({"review_sha", "p3_sha", "digest"} if version == 2 else set())
    if set(bundle) != fields or type(version) is not int or version not in {1, 2}:
        raise ValueError("invalid receipt bundle")
    if version == 2:
        if bundle["digest"] != content_digest({key: value for key, value in bundle.items() if key != "digest"}):
            raise ValueError("receipt content digest changed")
        sidecar = load_part_content(level=level, lesson_order=lesson_order, root=ROOT.parent)
        words = sidecar is not None and sidecar.content_version == "learning_loop_words_v1"
        if (bundle["review_sha"], bundle["p3_sha"]) != review_fingerprints(ROOT.parent, words=words):
            return None
        # Treatment tasks and common probes are separate lists: a probe ID can
        # never be issued as a scene/mission, nor a treatment task as a probe.
        allowed = () if sidecar is None else sidecar.probe_task_ids if purpose in PROBE_PURPOSES else sidecar.available_task_ids
        if sidecar is None or sidecar.can_do is None or item_id not in allowed:
            return None
    tasks = bundle["tasks"]
    if not isinstance(tasks, list) or len(tasks) > 24:
        raise ValueError("invalid receipt task count")
    source = COURSE_CONTENT / level / f"lesson_{lesson_order:02d}.json"
    if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != bundle["source_sha"]:
        return None
    parsed = [ReceiptSnapshot.model_validate(task) for task in tasks]
    matches = [task for task in parsed if task.item_id == item_id and task.purpose == purpose and task.language == language]
    if len(matches) != 1 or matches[0].source_sha != bundle["source_sha"]:
        return None
    return matches[0]


class LearningLoopModeCache:
    """Process-local, hard-expiry sample, dated BEFORE the DB read.

    No stale-while-revalidate, polling, positive disk cache or receipt-time
    refresh. A slow read or lock/access work exceeding the budget gives base.
    """
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.sample = None
        self._last_clock = None
        self._lock = asyncio.Lock()

    def fresh(self, sample):
        now = self.clock()
        reset = self._last_clock is not None and now < self._last_clock
        self._last_clock = now
        if reset:
            self.sample = None
            return False
        return bool(sample and sample[0] == os.getpid() and 0 <= now - sample[1] <= MODE_MAX_AGE)

    async def get(self, session):
        if self.fresh(self.sample):
            return self.sample
        async with self._lock:
            if not self.fresh(self.sample):
                started = self.clock()
                config = await CourseLearningLoopService(session).get_settings()
                sample = (os.getpid(), started, config)
                self.sample = sample if self.fresh(sample) else None
            return self.sample


class CourseExerciseReceiptService:
    def __init__(self, session, *, mode_cache, snapshot_loader=load_receipt_snapshot, now=None):
        self.session = session
        self.mode_cache = mode_cache
        self.snapshot_loader = snapshot_loader
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.loop = CourseLearningLoopService(session)

    async def _owner(self, user_id):
        user = await self.session.scalar(select(User).where(User.id == user_id)
            .with_for_update(key_share=True).execution_options(populate_existing=True))
        if user is None or resolve_state(user) == EntitlementState.BLOCKED:
            raise ReceiptError("learning_loop_access_denied", 403)
        return user

    async def _access(self, user, level, lesson_order):
        # Match the existing private lesson-content contract. No reservation
        # is spent here: Free/pending/expired still need the real lesson start.
        if content_level(user.level) != level or not 1 <= lesson_order <= total_parts(level):
            raise ReceiptError("learning_loop_context_changed", 403)
        progress = await CourseProgressRepository(self.session).get_by_user_id(user.id)
        completed = int(progress.completed_lessons_count or 0) if progress and progress.level == level else 0
        if lesson_order > completed + 1:
            raise ReceiptError("learning_loop_lesson_locked", 403)
        if level == "hsk1" and str(user.level or "").strip().lower() == "beginner":
            foundation = await CourseMiniAppProfileService(self.session).foundation_status(user)
            if foundation.get("required") and not foundation.get("completed"):
                raise ReceiptError("android_foundation_required", 403)
        access = await LessonAccessService(self.session).status(user, level=level,
            lesson_order=lesson_order, completed=completed, consume=False)
        if not access.get("allowed"):
            raise ReceiptError("learning_loop_access_denied", 403)
        unlimited = access.get("unlimited") or resolve_state(user) in {EntitlementState.PRO_ACTIVE, EntitlementState.TEMP_ACCESS}
        if lesson_order > completed and not access.get("idempotent") and not access.get("policy_free") and not unlimited:
            raise ReceiptError("lesson_start_required", 403)

    def _snapshot(self, row):
        if _digest(row.snapshot_json) != row.snapshot_digest:
            raise ReceiptError("learning_loop_snapshot_invalid")
        snapshot = ReceiptSnapshot.model_validate_json(row.snapshot_json)
        if snapshot.purpose != row.purpose or snapshot.language != row.language or snapshot.key_exposed != row.key_exposed:
            raise ReceiptError("learning_loop_snapshot_invalid")
        return snapshot

    def _public(self, row):
        snapshot = self._snapshot(row)
        question = snapshot.question.model_dump(exclude_none=True) if row.key_exposed else snapshot.question.public()
        result = {"ok": True, "enabled": True, "receipt": {
            "id": row.id, "request_id": row.request_id, "purpose": row.purpose,
            "start_by": _utc(row.start_by).isoformat(), "expires_at": _utc(row.expires_at).isoformat(),
            "started": row.started_at is not None, "key_exposed": row.key_exposed,
            "question": question}}
        if snapshot.presentation is not None:
            result["receipt"]["presentation"] = snapshot.presentation.before_answer()
        return result

    async def _fact(self, row, stage, stamp, *, session_id=None, **verdict):
        snapshot = self._snapshot(row)
        probe = {}
        if row.purpose in PROBE_PURPOSES:
            if stage == "issued":
                probe = await probe_evidence(self.session, row.user_id, snapshot,
                    level=row.level, lesson_order=row.lesson_order, stamp=_utc(row.created_at))
            else:
                # Freeze phase/anchor at issue, including across source edits or
                # private-anchor expiry. Never reconstruct it from today's data.
                raw = await self.session.scalar(select(Event.payload_json).where(Event.user_id == row.user_id,
                    Event.event_name == "learning_loop_receipt_issued",
                    Event.dedupe_key == f"{EXPERIMENT_ID}:receipt:{row.id}:issued").limit(1))
                stored = json.loads(raw) if raw else {}
                probe = {key: stored[key] for key in PROBE_EVIDENCE_KEYS if key in stored}
        await self.loop._fact(row.user_id, "learning_loop_receipt_" + stage,
            snapshot.exposure_key(row.level, row.lesson_order) if stage == "key_exposed" else f"{EXPERIMENT_ID}:receipt:{row.id}:{stage}", {
                "version": 1, "purpose": row.purpose, "client": row.client,
                "objective_id": snapshot.objective_id, "response_mode": snapshot.response_mode,
                "rubric_version": snapshot.rubric_version, "source_sha": snapshot.source_sha,
                "snapshot_digest": row.snapshot_digest, "key_exposed": row.key_exposed,
                **probe, **verdict}, stamp, session_id=session_id,
            level=row.level, lesson_order=row.lesson_order)

    async def _exposed(self, snapshot, user_id, level, lesson_order):
        return await self.session.scalar(select(Event.id).where(Event.user_id == user_id,
            Event.event_name == "learning_loop_receipt_key_exposed",
            Event.dedupe_key == snapshot.exposure_key(level, lesson_order)).limit(1)) is not None

    async def _word_exposed(self, row, snapshot, target):
        if target is None:
            return False
        return await self.session.scalar(select(Event.id).where(Event.user_id == row.user_id,
            Event.event_name == "learning_loop_receipt_key_exposed",
            Event.dedupe_key == word_form_key(target, snapshot.response_mode)).limit(1)) is not None

    async def _expose_word(self, row, snapshot, target, stamp):
        if target is not None:
            await self.loop._fact(row.user_id, "learning_loop_receipt_key_exposed",
                word_form_key(target, snapshot.response_mode),
                {"version": 1, "purpose": row.purpose, "response_mode": snapshot.response_mode, "word_form": True}, stamp)

    async def issue(self, user, *, request_id, level, lesson_order, language, item_id, purpose, client, capability,
                    preallocated_id=None):
        # Internal planner boundary only; the public request model forbids it.
        # The server may allocate an opaque UUID before receipt-seeded choice,
        # then persist that exact seed. Retries still return the stored winner.
        if preallocated_id is not None and not isinstance(preallocated_id, UUID):
            raise ReceiptError("learning_loop_receipt_id_invalid", 422)
        if not has_capability(capability):
            return dict(BASE)
        sample = await self.mode_cache.get(self.session)
        if (not self.mode_cache.fresh(sample) or sample[2] is None
                or sample[2].for_time(_utc(self.now())).mode != "ab" or sample[2].veto):
            return dict(BASE)
        owner = await self._owner(user.id)
        fingerprint = _digest(_json([level, lesson_order, language, item_id, purpose, client, capability]))
        existing = await self.session.scalar(select(Receipt).where(Receipt.user_id == owner.id, Receipt.request_id == request_id))
        stamp = _utc(self.now())
        if existing:
            if existing.request_digest != fingerprint:
                raise ReceiptError("learning_loop_request_conflict")
            if stamp >= _utc(existing.expires_at):
                raise ReceiptError("learning_loop_receipt_expired", 410)
            if existing.started_at is not None:
                return self._public(existing)
            if stamp >= _utc(existing.start_by):
                return dict(BASE)
        if not self.mode_cache.fresh(sample):
            return dict(BASE)
        assignment, invalid = await self.loop._assignment(owner.id)
        if invalid or assignment is None or assignment.activated_at != sample[2].activated_at:
            return dict(BASE)
        if purpose in {"formative", "mission"} and assignment.arm != "treatment":
            return dict(BASE)
        await self._access(owner, level, lesson_order)
        if existing:
            return self._public(existing) if self.mode_cache.fresh(sample) else dict(BASE)
        if purpose in PROBE_PURPOSES and not await probe_admissible(self.session, owner.id, assignment,
                level=level, lesson_order=lesson_order, item_id=item_id, purpose=purpose, now=_utc(self.now())):
            return dict(BASE)  # Only the frozen policy's own item, in its own window.
        snapshot = self.snapshot_loader(level=level, lesson_order=lesson_order, language=language, item_id=item_id, purpose=purpose)
        if snapshot is None:
            return dict(BASE)
        if (snapshot.item_id, snapshot.purpose, snapshot.language) != (item_id, purpose, language):
            raise ReceiptError("learning_loop_snapshot_invalid")
        if not snapshot.key_exposed and await self._exposed(snapshot, owner.id, level, lesson_order):
            return dict(BASE)
        pending = await self.session.scalar(select(Receipt).where(Receipt.user_id == owner.id, Receipt.slot_open.is_(True)))
        stamp = _utc(self.now())
        if pending and _utc(pending.start_by) > stamp:
            return dict(BASE)
        if not self.mode_cache.fresh(sample):
            return dict(BASE)
        if pending:
            pending.slot_open = False
            await self.session.flush()
        raw = snapshot.model_dump_json()
        row = Receipt(id=str(preallocated_id or uuid4()), user_id=owner.id, request_id=request_id, request_digest=fingerprint,
            purpose=purpose, level=level, lesson_order=lesson_order, language=language, client=client,
            capability=capability, snapshot_json=raw, snapshot_digest=_digest(raw),
            assignment_json=assignment.model_dump_json(), slot_open=True, key_exposed=snapshot.key_exposed,
            created_at=stamp, start_by=stamp + timedelta(seconds=START_SECONDS),
            expires_at=stamp + timedelta(days=RETENTION_DAYS), revealed_at=stamp if snapshot.key_exposed else None)
        target = assessment_target(row, snapshot, include_probes=True)
        if not snapshot.key_exposed and await self._word_exposed(row, snapshot, target):
            return dict(BASE)
        if not self.mode_cache.fresh(sample):
            return dict(BASE)
        self.session.add(row)
        await self.session.flush()
        # Server issue time belongs to this delivery, independent of the
        # original assignment. Keep common measurement free of treatment tags.
        delivery = {"delivery_version": DELIVERY_VERSION} if purpose not in PROBE_PURPOSES else {}
        await self._fact(row, "issued", stamp, **delivery)
        if row.key_exposed:
            await self._fact(row, "key_exposed", stamp)
            await self._expose_word(row, snapshot, target, stamp)
        return self._public(row)

    async def _owned_receipt(self, user, receipt_id, purpose, client):
        owner = await self._owner(user.id)
        row = await self.session.scalar(select(Receipt).where(Receipt.id == receipt_id, Receipt.user_id == owner.id).with_for_update())
        if row is None:
            raise ReceiptError("learning_loop_receipt_not_found", 404)
        if row.purpose != purpose or row.client != client:
            raise ReceiptError("learning_loop_receipt_purpose_mismatch")
        if _utc(self.now()) >= _utc(row.expires_at):
            raise ReceiptError("learning_loop_receipt_expired", 410)
        self._snapshot(row)
        return owner, row

    async def start(self, user, *, receipt_id, purpose, client):
        owner, row = await self._owned_receipt(user, receipt_id, purpose, client)
        if row.started_at is None:
            if _utc(self.now()) >= _utc(row.start_by):
                raise ReceiptError("learning_loop_start_expired", 410)
            await self._access(owner, row.level, row.lesson_order)
            stamp = _utc(self.now())
            # Recheck after potentially slow access work; response arrival
            # cannot move this deadline. The client also checks send age.
            if stamp >= _utc(row.start_by):
                raise ReceiptError("learning_loop_start_expired", 410)
            row.started_at, row.slot_open = stamp, False
            await self._fact(row, "started", stamp)
        return {"ok": True, "started": True}

    async def shown(self, user, *, receipt_id, purpose, client, session_id):
        # A separate acknowledgement after successful rendering. Issue/start
        # alone never supplies shown-family history or a delivery outcome.
        owner, row = await self._owned_receipt(user, receipt_id, purpose, client)
        if row.started_at is None:
            raise ReceiptError("learning_loop_not_started")
        snapshot = self._snapshot(row)
        is_probe = row.purpose in PROBE_PURPOSES
        if snapshot.presentation is None and not is_probe:
            return {"ok": True, "shown": False}
        first = await self.session.scalar(select(Event.id).where(Event.user_id == row.user_id,
            Event.event_name == "learning_loop_receipt_shown",
            Event.dedupe_key == f"{EXPERIMENT_ID}:receipt:{row.id}:shown").limit(1))
        if first is None and not is_probe:
            from app.services.course_learning_loop_result_service import record_result_baseline
            await record_result_baseline(self.session, owner, row, session_id=str(session_id),
                mode_cache=self.mode_cache, stamp=_utc(self.now()))
        await self._fact(row, "shown", _utc(self.now()), session_id=str(session_id),
            family="probe" if is_probe else snapshot.presentation.family,
            level=row.level, lesson_order=row.lesson_order)
        return {"ok": True, "shown": True}

    async def reveal(self, user, *, receipt_id, purpose, client):
        _, row = await self._owned_receipt(user, receipt_id, purpose, client)
        if row.started_at is None:
            raise ReceiptError("learning_loop_not_started")
        if row.revealed_at is None:
            row.revealed_at = _utc(self.now())
            await self._fact(row, "revealed", row.revealed_at)
            await self._fact(row, "key_exposed", row.revealed_at)
            snapshot = self._snapshot(row)
            await self._expose_word(row, snapshot, assessment_target(row, snapshot, include_probes=True), row.revealed_at)
        snapshot = self._snapshot(row)
        result = {"ok": True, "feedback": snapshot.question.model_dump(exclude_none=True)}
        if snapshot.presentation is not None:
            result["presentation"] = snapshot.presentation.after_answer()
        return result

    async def audio_line(self, user, *, receipt_id, purpose, client, part, index=0):
        """Speaker role and Chinese text of one line this owner can already see.

        Read-only: no fact, event or grade. Scene prefix turns are disclosed
        by issue; the model and continuation only after the first answer or a
        recorded reveal, so an unseen mission model never leaves the server.
        The client names a line by position only, never by text or voice.
        """
        _, row = await self._owned_receipt(user, receipt_id, purpose, client)
        presentation = self._snapshot(row).presentation
        if presentation is None:
            raise ReceiptError("learning_loop_audio_unavailable", 404)
        if part == "turn":
            lines = presentation.before_answer()["turns"]
        else:
            if row.first_response_at is None and row.revealed_at is None:
                raise ReceiptError("learning_loop_not_revealed")
            after = presentation.after_answer()
            lines = [after["model"]] if part == "model" else after["continuation"]
        if not 0 <= index < len(lines):
            raise ReceiptError("learning_loop_audio_unavailable", 404)
        return lines[index]["speaker"], lines[index]["zh"]

    async def answer(self, user, *, receipt_id, purpose, client, answer):
        # The existing User-first NO KEY UPDATE lock also serializes word
        # writes across different receipts, before the receipt row lock.
        owner, row = await self._owned_receipt(user, receipt_id, purpose, client)
        if row.started_at is None:
            raise ReceiptError("learning_loop_not_started")
        valid = type(answer) is int or (isinstance(answer, list) and 1 <= len(answer) <= 30
            and all(type(value) is str and 0 < len(value) <= 200 for value in answer))
        graded = _grade(self._snapshot(row).question.model_dump(exclude_none=True), answer) if valid else None
        if graded is None:
            raise ReceiptError("learning_loop_answer_invalid", 422)
        response = _json(answer)
        if row.first_response_at is not None:
            if row.response_json != response:
                raise ReceiptError("learning_loop_answer_conflict")
            return json.loads(row.verdict_json)
        stamp = _utc(self.now())
        snapshot = self._snapshot(row)
        target = assessment_target(row, snapshot)
        word_target = assessment_target(row, snapshot, include_probes=True) if target is None else target
        unaided = row.revealed_at is None and not row.key_exposed and not await self._exposed(
            snapshot, row.user_id, row.level, row.lesson_order) and not await self._word_exposed(row, snapshot, word_target)
        result = {"ok": True, "correct": graded[0], "unaided": unaided,
                  "verified": bool(unaided and graded[0]), "feedback": graded[1]}
        if snapshot.presentation is not None:
            result["presentation"] = snapshot.presentation.after_answer()
        row.first_response_at, row.response_json, row.verdict_json = stamp, response, _json(result)
        await schedule_assessment(self.session, owner, target, mode=snapshot.response_mode,
            correct=graded[0], unaided=unaided)
        # Minimal durable provenance is committed in the same transaction,
        # before private answer/snapshot retention cleanup can remove it.
        await self._fact(row, "answered", stamp, correct=graded[0], unaided=unaided,
                         verified=result["verified"], **({"collection": target} if target else {}))
        from app.services.course_learning_loop_result_service import record_demonstration
        await record_demonstration(self.session, row, snapshot, correct=graded[0], unaided=unaided, stamp=stamp)
        await self._fact(row, "key_exposed", stamp)
        await self._expose_word(row, snapshot, word_target, stamp)
        return result


    async def observe(self, user, *, receipt_id, purpose, client, kind, reason, pending_ms=0):
        """A passive client observation of an owned receipt (design D14).

        Exit, audio and fallback facts never change the receipt, grading,
        progress or rewards, so a failure here cannot roll back any study.
        The fact is stamped at server acceptance; the device's outbox age is
        kept only as a bounded `pending_s`, so a late or replayed fact cannot
        move itself into an earlier window. One fact per receipt and reason.
        """
        if reason not in OBSERVATION_REASONS.get(kind, ()):
            raise ReceiptError("learning_loop_observation_invalid", 422)
        if type(pending_ms) is not int or not 0 <= pending_ms <= OBSERVATION_PENDING_MAX_MS:
            raise ReceiptError("learning_loop_observation_invalid", 422)
        _, row = await self._owned_receipt(user, receipt_id, purpose, client)
        snapshot = self._snapshot(row)
        if kind != "fallback" and row.started_at is None:
            raise ReceiptError("learning_loop_not_started")
        if kind == "audio" and snapshot.presentation is None:
            raise ReceiptError("learning_loop_audio_unavailable", 404)
        stage = ("answered" if row.first_response_at is not None else "revealed" if row.revealed_at is not None
                 else "started" if row.started_at is not None else "issued")
        pending_s = pending_ms // 1000
        await self.loop._fact(row.user_id, OBSERVATION_EVENTS[kind],
            f"{EXPERIMENT_ID}:receipt:{row.id}:{kind}:{reason}", {
                "version": 1, "purpose": row.purpose, "client": row.client, "reason": reason, "stage": stage,
                "family": snapshot.presentation.family if snapshot.presentation is not None else "probe",
                "objective_id": snapshot.objective_id, "response_mode": snapshot.response_mode,
                "pending_s": pending_s, "pending": "late" if pending_s >= LATE_SECONDS else "prompt"},
            _utc(self.now()))
        return {"ok": True, "recorded": True}


PLAN_MODE_CACHE = LearningLoopModeCache()
PLAN_SEED_NAMESPACE = UUID("6f1d2a4e-58b1-4c1e-9a43-0d6b0a5c7e21")
FAMILY_PURPOSE = {"scene": "formative", "mission": "mission"}


def plan_seed(user_id, assignment, level, lesson_order):
    """Server-only planning seed, stable per enrolled account and part.

    Reload/resume and the completion-time next-part promise see the same
    receipt-seeded choice. Issued receipts keep their own random identities;
    family provenance comes from the frozen receipt snapshot, not this seed.
    """
    return uuid5(PLAN_SEED_NAMESPACE, _json([EXPERIMENT_ID, user_id,
        _utc(assignment.ab_enrolled_at).isoformat(), level, lesson_order]))


# D10 common measurement, frozen and identical in both arms. One eligible part
# in PROBE_SHARE is sampled by the arm-independent plan seed. Its first three
# seeded probe items measure application right after teaching, then recall in
# the 24-48 h and 6-8 d windows after that immediate probe was issued, each on
# an item never answered or revealed before. A lesson read carries at most one
# probe; the immediate one goes first because it opens both later windows.
PROBE_SHARE = 8
PROBE_ITEMS = 3
PROBE_WINDOWS = ((timedelta(hours=24), timedelta(hours=48)), (timedelta(days=6), timedelta(days=8)))
PROBE_ANCHOR_LIMIT = 16


def _probe_draw(seed, label):
    return int(hashlib.sha256(_json(["learning_loop_probe_v1", str(seed), label]).encode()).hexdigest()[:16], 16)


def probe_policy_items(seed, content):
    """() or the sampled part's (immediate, 24-48 h, 6-8 d) probe item IDs.

    Depends only on the enrolled account, part and compiled material, never on
    the arm, history or client. Parts without three items are not eligible.
    """
    ids = list(content.probe_task_ids) if content is not None and content.can_do is not None else []
    if len(ids) < PROBE_ITEMS or _probe_draw(seed, "sample") % PROBE_SHARE:
        return ()
    return tuple(sorted(ids, key=lambda item: (_probe_draw(seed, item), item))[:PROBE_ITEMS])


PROBE_EVIDENCE_KEYS = ("probe_unit", "probe_window", "probe_anchor_us")


def _epoch_us(stamp):
    return (_utc(stamp) - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(microseconds=1)


async def probe_evidence(session, user_id, snapshot, *, level, lesson_order, stamp):
    """Answer-free unit identity and server-time window, frozen before grading.

    Multiple issue attempts/locales for the same policy item share one unit.
    No source prompt, answer, translation or word identity enters the metadata.
    """
    anchor = await _probe_anchor(session, user_id, level, lesson_order)
    if snapshot.purpose == "probe_immediate":
        window = "immediate"
        anchor = anchor or stamp
    elif _window_open(anchor, 1, stamp):
        window = "next_day"
    elif _window_open(anchor, 2, stamp):
        window = "next_week"
    else:
        return {}  # Legacy/synthetic evidence is unknown, never guessed.
    unit = _digest(_json(["learning_loop_probe_v1", level, lesson_order, snapshot.objective_id,
        snapshot.source_sha, snapshot.rubric_version, snapshot.response_mode, window]))
    return {"probe_unit": unit, "probe_window": window, "probe_anchor_us": _epoch_us(anchor)}


async def _probe_anchor(session, user_id, level, lesson_order):
    """When the part's immediate probe was first issued, or None."""
    return await session.scalar(select(func.min(Receipt.created_at)).where(Receipt.user_id == user_id,
        Receipt.purpose == "probe_immediate", Receipt.level == level, Receipt.lesson_order == lesson_order))


def _window_open(anchor, index, now):
    start, end = PROBE_WINDOWS[index - 1]
    return anchor is not None and _utc(anchor) + start <= now < _utc(anchor) + end


async def _probe_unseen(receipts, user_id, assignment, *, level, lesson_order, item_id, purpose, language):
    """Whether this probe could still count as unseen for this account.

    Its own key, and the same word in the same question form from any other
    receipt, must never have been answered or revealed.
    """
    snapshot = load_receipt_snapshot(level=level, lesson_order=lesson_order, language=language,
        item_id=item_id, purpose=purpose)
    if snapshot is None or snapshot.key_exposed or await receipts._exposed(snapshot, user_id, level, lesson_order):
        return False
    row = SimpleNamespace(user_id=user_id, purpose=purpose, level=level, lesson_order=lesson_order,
        language=language, assignment_json=assignment.model_dump_json())
    return not await receipts._word_exposed(row, snapshot, assessment_target(row, snapshot, include_probes=True))


async def common_probe(session, user_id, assignment, *, level, lesson_order, content, language, now, receipts):
    """The one common probe this lesson read may carry, for either arm, or None."""
    from app.services.course_lesson_plan_service import PlannedProbe
    items = probe_policy_items(plan_seed(user_id, assignment, level, lesson_order), content)
    if items and await _probe_unseen(receipts, user_id, assignment, level=level, lesson_order=lesson_order,
            item_id=items[0], purpose="probe_immediate", language=language):
        return PlannedProbe(items[0], "probe_immediate", level, lesson_order)
    # Delayed recall measures an earlier part of the current level whose own
    # immediate probe opened a window that is open now; the soonest to close
    # goes first. Older or newer anchors cannot be in any window.
    first = func.min(Receipt.created_at)
    anchors = (await session.execute(select(Receipt.lesson_order, first)
        .where(Receipt.user_id == user_id, Receipt.purpose == "probe_immediate", Receipt.level == level)
        .group_by(Receipt.lesson_order)
        .having(first > now - PROBE_WINDOWS[-1][1], first <= now - PROBE_WINDOWS[0][0])
        .order_by(first, Receipt.lesson_order).limit(PROBE_ANCHOR_LIMIT))).all()
    due = []
    for order, anchor in anchors:
        earlier = probe_policy_items(plan_seed(user_id, assignment, level, order),
            load_part_content(level=level, lesson_order=order))
        for index in range(1, len(earlier)):
            if _window_open(anchor, index, now):
                due.append((_utc(anchor) + PROBE_WINDOWS[index - 1][1], order, earlier[index]))
    for _, order, item_id in sorted(due):
        if await _probe_unseen(receipts, user_id, assignment, level=level, lesson_order=order,
                item_id=item_id, purpose="probe_delayed", language=language):
            return PlannedProbe(item_id, "probe_delayed", level, order)
    return None


async def probe_admissible(session, user_id, assignment, *, level, lesson_order, item_id, purpose, now):
    """Issue-time check that a probe is the one the frozen policy assigns.

    A client cannot pick another part's item, sample an unsampled part or open
    a delayed item outside its window; the measurement stays the policy's.
    """
    items = probe_policy_items(plan_seed(user_id, assignment, level, lesson_order),
        load_part_content(level=level, lesson_order=lesson_order))
    if purpose == "probe_immediate":
        return bool(items) and item_id == items[0]
    if item_id not in items[1:]:
        return False
    return _window_open(await _probe_anchor(session, user_id, level, lesson_order), items.index(item_id), now)


async def learning_loop_lesson_context(session, user, *, level, lesson_order, capability,
                                       mode_cache=None, now=None):
    """Authorized planner input for an already access-checked lesson read.

    A capable member of either arm under a fresh `ab` sample may receive the
    common probe. Only treatment receives scene/mission admission, which
    requires current private material for the learner's locale and an
    unexposed mission key. Every failure is the unchanged base lesson.
    """
    if (not has_capability(capability) or not getattr(user, "id", None)
            or content_level(getattr(user, "level", None)) != level):
        return None
    try:
        cache = mode_cache or PLAN_MODE_CACHE
        sample = await cache.get(session)
        if (not cache.fresh(sample) or sample[2] is None
                or sample[2].for_time(_utc(now or datetime.now(timezone.utc))).mode != "ab" or sample[2].veto):
            return None
        assignment, invalid = await CourseLearningLoopService(session)._assignment(user.id)
        if invalid or assignment is None or assignment.activated_at != sample[2].activated_at:
            return None
        content = load_part_content(level=level, lesson_order=lesson_order)
        language = user.language if user.language in {"uz", "ru", "tj"} else "uz"
        receipts = CourseExerciseReceiptService(session, mode_cache=cache)
        stamp = _utc(now or datetime.now(timezone.utc))
        probe = await common_probe(session, user.id, assignment, level=level, lesson_order=lesson_order,
            content=content, language=language, now=stamp, receipts=receipts)
        reserved = dict(reserved_units=1, reserved_slots=1, retrieval_reserved=True,
            retrieval_ref=probe.ref, probe=probe) if probe else {}
        if assignment.arm != "treatment":
            from app.services.course_lesson_plan_service import NO_CONTENT_SHA, LearningLoopPlanContext
            if probe is None or not cache.fresh(sample):
                return None
            # Existing + probe: no content, task, history or treatment choice.
            return LearningLoopPlanContext(receipt_id=str(plan_seed(user.id, assignment, level, lesson_order)),
                content=None, source_sha=NO_CONTENT_SHA, authorized=True, language=language,
                treatment=False, **reserved)
        if content is None or content.can_do is None:
            content = None
        admissible = []
        for item_id in content.available_task_ids if content else ():
            purpose = FAMILY_PURPOSE.get(item_id.rsplit(".", 1)[-1])
            snapshot = purpose and load_receipt_snapshot(level=level, lesson_order=lesson_order,
                language=language, item_id=item_id, purpose=purpose)
            if not snapshot or snapshot.source_sha != content.source_sha:
                continue
            if not snapshot.key_exposed and await receipts._exposed(snapshot, user.id, level, lesson_order):
                continue  # A known mission key can no longer be offered as unseen.
            admissible.append(item_id)
        if not cache.fresh(sample):
            return None
        if not admissible and content is not None and content.content_version == "learning_loop_words_v1":
            # A previously revealed word cannot be tested as unseen again.
            # Keep pacing for the remaining deck without issuing another key.
            from app.services.course_lesson_plan_service import LearningLoopPlanContext
            return LearningLoopPlanContext(receipt_id=str(plan_seed(user.id, assignment, level, lesson_order)),
                content=content, source_sha=content.source_sha, authorized=True, language=language, **reserved)
        if not admissible and probe is None:
            return None
        if not admissible:
            # Treatment with nothing of its own to admit here still carries the
            # common probe in the same slot and place as control.
            from app.services.course_lesson_plan_service import NO_CONTENT_SHA, LearningLoopPlanContext
            return LearningLoopPlanContext(receipt_id=str(plan_seed(user.id, assignment, level, lesson_order)),
                content=None, source_sha=NO_CONTENT_SHA, authorized=True, language=language, **reserved)
        from app.services.course_lesson_plan_service import learning_loop_plan_context
        return await learning_loop_plan_context(session, user_id=user.id,
            receipt_id=plan_seed(user.id, assignment, level, lesson_order), content=content,
            source_sha=content.source_sha, admissible_task_ids=admissible, authorized=True,
            language=language, now=stamp, **reserved)
    except Exception:
        logger.warning("Learning Loop plan admission unavailable; base lesson retained")
        report_server_failure("lessons", "server_exception", "v3_loop_plan")
        return None


def plan_observation(context, plan) -> dict | None:
    """The offered/non-delivery summary of one authorized loop read, or None.

    Both arms compute the probe reservation identically; control keeps its
    exact base plan when the probe does not fit, so its unplaced probe is
    `not_placed` and only treatment reports a delivery reason. Item ids,
    keys, prompts and history never enter the fact.
    """
    if context is None:
        return None
    loop = (plan or {}).get("learning_loop") if isinstance(plan, dict) else None
    loop = loop if isinstance(loop, dict) else {}
    probe = "none" if context.probe is None else "placed" if isinstance(loop.get("probe"), dict) else "not_placed"
    if not context.treatment:
        treatment, family = "none", None
    elif not loop:
        treatment, family = "no_plan", None
    elif loop.get("items"):
        treatment, family = "placed", loop["items"][0].get("family")
    else:
        treatment, family = str(loop.get("non_delivery") or "unavailable"), None
    return {"version": 1, "arm": "treatment" if context.treatment else "control", "probe": probe,
            "probe_purpose": context.probe.purpose if context.probe is not None else None,
            "probe_reason": loop.get("probe_non_delivery") if probe == "not_placed" else None,
            "treatment": treatment, "family": family, "slot_limit": loop.get("slot_limit")}


async def record_plan_observation(session, user_id, context, plan, *, client, level, lesson_order, now=None):
    """Commit one passive plan fact after the lesson response is already built.

    Called only where the read has nothing of its own left uncommitted (the
    Mini App/PWA content read and Android start after its own commit). Any
    failure is logged without details and rolled back; the lesson is
    returned unchanged either way. Deduped per account, part and probe item.
    """
    try:
        payload = plan_observation(context, plan)
        if payload is None or not user_id:
            return False
        payload["client"] = client
        if context.treatment and ((plan or {}).get("learning_loop") or {}).get("delivery_version") == DELIVERY_VERSION:
            payload["delivery_version"] = DELIVERY_VERSION
        probe = context.probe.item_id if context.probe is not None else "-"
        key = RUN_SOURCE + ":plan:" + _digest(_json([level, int(lesson_order), probe]))[:32]
        stamp = _utc(now or datetime.now(timezone.utc))
        if context.probe is not None:
            item = context.probe
            snapshot = load_receipt_snapshot(level=item.level, lesson_order=item.lesson_order,
                language=context.language, item_id=item.item_id, purpose=item.purpose)
            if snapshot is not None:
                payload.update(await probe_evidence(session, int(user_id), snapshot,
                    level=item.level, lesson_order=item.lesson_order, stamp=stamp))
                payload["response_mode"] = snapshot.response_mode
        await CourseLearningLoopService(session)._fact(int(user_id), PLAN_EVENT, key, payload, stamp,
            level=level, lesson_order=int(lesson_order))
        await session.commit()
        return True
    except Exception:
        logger.warning("Learning Loop plan observation unavailable; lesson unchanged")
        try:
            await session.rollback()
        except Exception:
            logger.warning("Learning Loop plan observation rollback unavailable")
        return False


def admitted_mission(plan, context):
    """Task/teaching evidence for a plan that actually admitted the mission."""
    loop = (plan or {}).get("learning_loop") or {}
    items = [item.get("item_id") for item in loop.get("items") or [] if item.get("family") == "mission"]
    objective = context.content.can_do if context and context.content else None
    if not items or not loop.get("can_do") or objective is None:
        return (), ()
    # build_lesson_plan projects can_do only after verifying these refs.
    return tuple(items), tuple(objective.required_teaching_refs)


NEXT_ADMISSION_SECONDS = 1.0


async def next_part_admission(session, user, settings_obj, *, level, lesson_order, capability):
    """The next part's actual admitted mission for the confirmed-result question.

    It runs the same planner and server seed the next lesson read will use, so a
    question is only projected when that plan really admits the mission and its
    teaching. Any miss, timeout or error keeps the existing next-part title.
    """
    empty = (None, (), ())
    if not has_capability(capability):
        return empty
    try:
        async with asyncio.timeout(NEXT_ADMISSION_SECONDS):
            following = lesson_order + 1
            if following > total_parts(level):
                return empty
            context = await learning_loop_lesson_context(session, user, level=level,
                lesson_order=following, capability=capability)
            if context is None:
                return empty
            path = COURSE_CONTENT / level / f"lesson_{following:02d}.json"
            lesson = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
            if not isinstance(lesson, dict) or lesson.get("lesson_id") != following:
                return empty
            from app.services.course_lesson_plan_service import lesson_plan_for
            plan = await lesson_plan_for(session, settings_obj, user_id=int(user.id), level=level,
                lesson_order=following, lesson=lesson, learning_loop=context)
            task_ids, teaching_refs = admitted_mission(plan, context)
            return (context.content, task_ids, teaching_refs) if task_ids else empty
    except Exception:
        logger.warning("Learning Loop next-part admission unavailable; title fallback retained")
        report_server_failure("lessons", "server_exception", "v3_loop_next")
        return empty


async def purge_expired_receipts(session, *, now, limit=1000):
    ids = list(await session.scalars(select(Receipt.id).where(Receipt.expires_at <= now)
        .order_by(Receipt.expires_at, Receipt.id).limit(max(1, min(limit, 1000)))
        .with_for_update(skip_locked=True)))
    if ids:
        await session.execute(delete(Receipt).where(Receipt.id.in_(ids)))
    return len(ids)


async def cleanup_receipt_retention(session_factory, *, now=None):
    """One bounded pass from the existing hourly retention loop, even OFF.

    Keep failures visible without preventing unrelated privacy cleanups. A
    failed pass is unavailable, never a fabricated zero removed rows.
    """
    try:
        async with session_factory() as session, session.begin():
            return await purge_expired_receipts(session, now=now or datetime.now(timezone.utc))
    except Exception:
        logger.warning("Learning Loop receipt retention unavailable")
        report_server_failure("lessons", "server_exception", "learning_loop_retention")
        return None
