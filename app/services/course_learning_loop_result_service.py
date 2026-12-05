"""Optional confirmed-result data, never a lesson grade or learning outcome.

Only accepted, shown mission receipts support practice. Demonstrations are
deduped passive facts; models stay in private receipts and reviewed sidecars.
Collection changes compare a server snapshot from the first shown item, not
an invented lesson-start total. Renderers/capability activation are separate.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import datetime, timezone
from uuid import UUID
from types import SimpleNamespace

from sqlalchemy import func, select

from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.repositories.user_repo import UserRepository
from app.services.course_knowledge_collection_service import CourseKnowledgeCollectionService
from app.services.course_learning_loop_content import content_digest, load_part_content
from app.services.course_learning_loop_service import (
    Assignment, CourseLearningLoopService, EXPERIMENT_ID, _utc, assignment_bucket, has_capability,
    RESULT_EVENT_NAMES,
)
from app.services.course_levels import content_level, COURSE_LEVEL_SPECS
from app.services.monitoring.backend import report_server_failure

DEMONSTRATED_EVENT, BASELINE_EVENT = RESULT_EVENT_NAMES
RESULT_EVENTS = RESULT_EVENT_NAMES
ROW_LIMIT = 24
RESULT_PROJECTION_TIMEOUT_SECONDS = 2.0


def valid_demonstration(key, value):
    try:
        return (set(value) == {"version", "can_do", "material_version", "response_mode", "source_sha", "rubric_version", "level", "lesson_order"}
            and type(value["version"]) is int and value["version"] == 1
            and value["response_mode"] in {"recognition_choice", "tiles"}
            and value["level"] in COURSE_LEVEL_SPECS
            and type(value["lesson_order"]) is int and 1 <= value["lesson_order"] <= 10000
            and all(isinstance(value[k], str) and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,120}", value[k]) for k in ("can_do", "rubric_version"))
            and all(isinstance(value[k], str) and re.fullmatch(r"[0-9a-f]{64}", value[k]) for k in ("source_sha", "material_version"))
            and demonstration_key(value) == key)
    except (ValueError, KeyError, TypeError):
        return False


def mission_target(row, snapshot, content=None):
    if (row.purpose != "mission" or snapshot.presentation is None
            or snapshot.presentation.family != "mission" or not has_capability(row.capability)):
        return None
    assignment = Assignment.model_validate_json(row.assignment_json)
    if assignment.arm != "treatment" or assignment.bucket != assignment_bucket(row.user_id):
        return None
    content = content or load_part_content(level=row.level, lesson_order=row.lesson_order)
    objective = content.can_do if content else None
    if (objective is None or content.source_sha != snapshot.source_sha
            or snapshot.item_id not in objective.task_ids or snapshot.objective_id != objective.id
            or snapshot.response_mode != objective.response_mode or snapshot.rubric_version != objective.rubric_version):
        return None
    model = snapshot.presentation.turns[snapshot.presentation.target_turn_index]
    if (model.zh != objective.model["zh"] or model.pinyin != objective.model["pinyin"]
            or model.translation != objective.model[row.language]):
        return None
    version = content_digest([content.content_version, objective.id, objective.model,
                              objective.response_mode, objective.rubric_version,
                              objective.statement.model_dump(), objective.scene.model_dump()])
    return {"version": 1, "can_do": objective.id, "material_version": version,
        "response_mode": snapshot.response_mode, "source_sha": snapshot.source_sha,
        "rubric_version": snapshot.rubric_version, "level": row.level, "lesson_order": row.lesson_order}


def demonstration_key(target):
    return EXPERIMENT_ID + ":demonstrated:" + content_digest([
        target["can_do"], target["response_mode"], target["material_version"]])


async def record_demonstration(session, row, snapshot, *, correct, unaided, stamp):
    if (not correct or not unaided or row.purpose != "mission" or snapshot.presentation is None
            or snapshot.presentation.family != "mission"):
        return
    try:
        async with session.begin_nested():
            target = mission_target(row, snapshot)
            if target:
                await CourseLearningLoopService(session)._fact(row.user_id, DEMONSTRATED_EVENT,
                    demonstration_key(target), target, stamp)
                if await session.scalar(select(Event.id).where(Event.user_id == row.user_id,
                        Event.event_name == DEMONSTRATED_EVENT, Event.dedupe_key == demonstration_key(target)).limit(1)) is None:
                    raise RuntimeError("mission_evidence_unavailable")
    except Exception:
        report_server_failure("lessons", "server_exception", "v3_loop_result_evidence")


def baseline_key(*, client, level, lesson_order, session_id):
    return EXPERIMENT_ID + ":resultbase:" + content_digest([client, level, lesson_order, session_id])


def collection_summary(value):
    if value is None:
        return None
    return {key: value[key] for key in ("scope", "vocabulary_words", "exposed_words", "skill_counts", "level_coverage")}


def _collection_change(before, current):
    if not before or not current:
        return None
    a, b = before["scope"], current["scope"]
    if any(type(value[key]) is not int or value[key] < 0 for value in (before, current)
           for key in ("vocabulary_words", "exposed_words")):
        return None
    identity = ("level", "levels", "kind", "vocabulary_version", "earlier_band_history")
    if (any(a.get(key) != b.get(key) for key in identity)
            or any(scope.get("vocabulary_limit_reached") or scope.get("invalid_provenance")
                or scope.get("receipt_history") != "retained" or scope.get("completion_history") != "retained"
                for scope in (a, b))
            or before["vocabulary_words"] != current["vocabulary_words"]):
        return None
    difference = {"exposed_words": current["exposed_words"] - before["exposed_words"], "skill_counts": {}}
    for mode, counts in current["skill_counts"].items():
        if any(type(values[key]) is not int or values[key] < 0
               for values in (counts, before["skill_counts"][mode])
               for key in ("assessed_words", "delayed_recall_words")):
            return None
        difference["skill_counts"][mode] = {key: counts[key] - before["skill_counts"][mode][key]
            for key in ("assessed_words", "delayed_recall_words")}
    values = [difference["exposed_words"], *[n for counts in difference["skill_counts"].values() for n in counts.values()]]
    return difference if all(type(n) is int and n >= 0 for n in values) else None


def collection_change(before, current):
    try:
        return _collection_change(before, current)
    except (ValueError, KeyError, TypeError):
        return None


async def record_result_baseline(session, user, row, *, session_id, mode_cache, stamp):
    """Called once before the first owned shown acknowledgement in a session."""
    if row.purpose not in {"formative", "mission"} or content_level(user.level, default="") != row.level:
        return
    try:
        async with session.begin_nested():
            key = baseline_key(client=row.client, level=row.level, lesson_order=row.lesson_order, session_id=session_id)
            if await session.scalar(select(Event.id).where(Event.user_id == user.id,
                    Event.event_name == BASELINE_EVENT, Event.dedupe_key == key).limit(1)):
                return
            value = await CourseKnowledgeCollectionService(session, mode_cache=mode_cache,
                now=lambda: stamp).project(user, capability=row.capability, limit=1)
            summary = collection_summary(value["collection"])
            if summary is not None:
                await CourseLearningLoopService(session)._fact(user.id, BASELINE_EVENT, key,
                    {"version": 1, "level": row.level, "lesson_order": row.lesson_order,
                     "client": row.client, "collection": summary}, stamp, session_id=session_id)
                if await session.scalar(select(Event.id).where(Event.user_id == user.id,
                        Event.event_name == BASELINE_EVENT, Event.dedupe_key == key).limit(1)) is None:
                    raise RuntimeError("result_baseline_unavailable")
    except Exception:
        report_server_failure("lessons", "server_exception", "v3_loop_result_baseline")


class CourseLearningLoopResultService:
    def __init__(self, session, *, mode_cache, now=None):
        self.session, self.mode_cache = session, mode_cache
        self.now = now or (lambda: datetime.now(timezone.utc))

    async def project(self, user, *, level, lesson_order, session_id, client, capability,
                      duplicate=False, next_content=None, next_task_ids=(), next_teaching_refs=()):
        if duplicate or not has_capability(capability) or client not in {"telegram", "iphone_pwa", "android"}:
            return None
        try:
            if str(UUID(session_id)) != session_id:
                return None
        except (ValueError, TypeError, AttributeError):
            return None
        # A real committed completion, not a cursor, client score or skip test.
        source = "android_course" if client == "android" else "course_v3"
        confirmed = await self.session.scalar(select(Event.created_at).where(Event.user_id == user.id,
            Event.source == source, Event.event_name == "lesson_completed", Event.level == level,
            Event.lesson_order == lesson_order, Event.session_id == session_id).limit(1))
        if confirmed is None:
            return None
        now = _utc(self.now())
        if _utc(confirmed) > now:
            return None
        value = await CourseKnowledgeCollectionService(self.session, mode_cache=self.mode_cache,
            now=lambda: now).project(user, capability=capability, limit=1, _confirmed_level=level)
        if not value["enabled"]:
            return None
        sample = self.mode_cache.sample
        assignment, invalid = await CourseLearningLoopService(self.session)._assignment(user.id)
        if invalid or assignment is None:
            return None
        language = user.language if user.language in {"uz", "ru", "tj"} else "uz"
        current = collection_summary(value["collection"])
        material = load_part_content(level=level, lesson_order=lesson_order)
        rows = list((await self.session.execute(select(
            Receipt.id, Receipt.user_id, Receipt.client, Receipt.level, Receipt.lesson_order,
            Receipt.language, Receipt.capability, Receipt.purpose, Receipt.snapshot_digest,
            Receipt.assignment_json, Receipt.key_exposed, Receipt.revealed_at, Receipt.first_response_at,
            func.substr(Receipt.snapshot_json, 1, 65537).label("snapshot_json"),
            func.substr(Receipt.verdict_json, 1, 16385).label("verdict_json"),
        ).select_from(Receipt).join(Event,
            Event.dedupe_key == EXPERIMENT_ID + ":receipt:" + Receipt.id + ":shown")
            .where(Receipt.user_id == user.id, Receipt.client == client, Receipt.level == level,
                Receipt.lesson_order == lesson_order, Receipt.purpose == "mission",
                Receipt.first_response_at >= assignment.ab_enrolled_at,
                Receipt.first_response_at <= confirmed, Receipt.expires_at > now,
                Event.user_id == user.id, Event.source == EXPERIMENT_ID,
                Event.event_name == "learning_loop_receipt_shown", Event.session_id == session_id)
            .order_by(Receipt.first_response_at.desc(), Receipt.id).limit(ROW_LIMIT + 1))).mappings().all())
        mission = None
        if material is not None and len(rows) <= ROW_LIMIT:
            for values in rows:
                row = SimpleNamespace(**values)
                # Private snapshot integrity and current reviewed mapping are
                # checked again; a changed/expired source is a topic fallback.
                from app.services.course_exercise_receipt_service import ReceiptSnapshot
                if (len(row.snapshot_json) > 65536 or len(row.verdict_json) > 16384
                        or hashlib.sha256(row.snapshot_json.encode()).hexdigest() != row.snapshot_digest):
                    continue
                snapshot = ReceiptSnapshot.model_validate_json(row.snapshot_json)
                if Assignment.model_validate_json(row.assignment_json) != assignment:
                    continue
                target = mission_target(row, snapshot, material)
                verdict = json.loads(row.verdict_json)
                if (target is None or any(type(verdict.get(k)) is not bool for k in ("correct", "unaided", "verified"))
                        or verdict["verified"] != (verdict["correct"] and verdict["unaided"])
                        or verdict["unaided"] and (row.key_exposed or row.revealed_at is not None
                            and _utc(row.revealed_at) <= _utc(row.first_response_at))):
                    continue
                demonstrated_row = (await self.session.execute(select(Event.created_at, Event.dedupe_key,
                    func.substr(Event.payload_json, 1, 4097)).where(Event.user_id == user.id,
                    Event.source == EXPERIMENT_ID, Event.event_name == DEMONSTRATED_EVENT,
                    Event.dedupe_key == demonstration_key(target), Event.created_at >= assignment.ab_enrolled_at,
                    Event.created_at <= now).limit(1))).first()
                demonstrated = None
                if demonstrated_row and len(demonstrated_row[2]) <= 4096:
                    fact = json.loads(demonstrated_row[2])
                    if valid_demonstration(demonstrated_row[1], fact):
                        demonstrated = demonstrated_row[0]
                objective = material.can_do
                mission = {"can_do": objective.id, "statement": objective.statement.at(language),
                    "scene": objective.scene.at(language), "response_mode": target["response_mode"],
                    "material_version": target["material_version"], "assessed_at": _utc(row.first_response_at).isoformat(),
                    "status": "demonstrated_in_task_mode" if verdict["verified"] and demonstrated else "practised",
                    "demonstrated_at": _utc(demonstrated).isoformat() if demonstrated else None,
                    "earlier_demonstration_at": _utc(demonstrated).isoformat()
                        if demonstrated and _utc(demonstrated) < _utc(row.first_response_at) else None,
                    "example": {"zh": objective.model["zh"], "pinyin": objective.model["pinyin"],
                                "translation": objective.model[language]}}
                break
        baseline = (await self.session.execute(select(Event.created_at, func.substr(Event.payload_json, 1, 8193)).where(
            Event.user_id == user.id, Event.source == EXPERIMENT_ID, Event.event_name == BASELINE_EVENT,
            Event.dedupe_key == baseline_key(client=client, level=level, lesson_order=lesson_order, session_id=session_id),
            Event.created_at >= assignment.ab_enrolled_at,
            Event.created_at <= confirmed).limit(1))).first()
        stored = baseline[1] if baseline else None
        before = None
        if stored and len(stored) <= 8192:
            data = json.loads(stored)
            if (isinstance(data, dict) and type(data.get("version")) is int and data["version"] == 1
                    and type(data.get("lesson_order")) is int
                    and (data.get("level"), data.get("lesson_order"), data.get("client")) == (level, lesson_order, client)):
                before = data.get("collection")
        profile = await self.session.scalar(
            select(CourseMiniAppProfile.goal).where(CourseMiniAppProfile.user_id == user.id))
        goal = profile if profile in {"hsk_exam", "daily_communication", "travel", "work_china", "study_china"} else "hsk_exam"
        mode_counts = list((await self.session.execute(select(Event.dedupe_key,
            func.substr(Event.payload_json, 1, 4097), Event.created_at).where(Event.user_id == user.id,
            Event.source == EXPERIMENT_ID, Event.event_name == DEMONSTRATED_EVENT,
            Event.created_at >= assignment.ab_enrolled_at, Event.created_at <= now)
            .order_by(Event.created_at.desc(), Event.id.desc()).limit(2001))).all())
        counts = {mode: 0 for mode in ("recognition_choice", "tiles", "listening_choice", "pronunciation")}
        last_demonstrated = {mode: None for mode in counts}
        seen, invalid_history = set(), False
        for key, raw, stamp in mode_counts[:2000]:
            try:
                fact = json.loads(raw) if len(raw) <= 4096 else None
            except (TypeError, ValueError):
                fact = None
            if not isinstance(fact, dict) or not valid_demonstration(key, fact):
                invalid_history = True
                continue
            if key not in seen:
                seen.add(key)
                counts[fact["response_mode"]] += 1
                if last_demonstrated[fact["response_mode"]] is None:
                    last_demonstrated[fact["response_mode"]] = _utc(stamp).isoformat()
        question = material.next_for_admitted_plan(next_content=next_content,
            task_ids=next_task_ids, teaching_refs=next_teaching_refs, language=language) if material else None
        if not self.mode_cache.fresh(sample):
            return None
        difference = collection_change(before, current)
        return {"version": 1, "mission": mission,
            "mission_fallback": None if mission else "bounded_history" if len(rows) > ROW_LIMIT else "topic_only",
            "goal": {"kind": goal, "emphasis": "recognition_coverage" if goal == "hsk_exam" else "demonstrated_tasks",
                     "recognition_coverage": current["level_coverage"], "demonstrated_by_mode": counts,
                     "last_demonstrated_at_by_mode": last_demonstrated,
                     "invalid_history": invalid_history, "counts_are": "observed_lower_bounds",
                     "history": "bounded" if len(mode_counts) > 2000 else "retained"},
            "collection": {"current": current, "change": difference,
                           "change_window": "since_first_shown" if difference is not None else None,
                           "baseline_at": _utc(baseline[0]).isoformat() if difference is not None else None,
                           "as_of": now.isoformat(),
                           "missing_change_reason": None if difference is not None else "no_comparable_snapshot"},
            "continue": {"question": question, "fallback": None if question else "next_part_title"},
            "knowledge_outcome": False}


async def attach_learning_loop_result(session, user, result, *, level, lesson_order, session_id, client, capability,
                                      next_content=None, next_task_ids=(), next_teaching_refs=()):
    if not has_capability(capability) or result.get("ok") is not True or result.get("duplicate"):
        return result
    try:
        # Optional data follows the already committed official result. It never
        # rewrites the durable completion/replay payload or creates enrollment.
        from app.services.course_exercise_receipt_service import LearningLoopModeCache
        # A concurrent owner operation must not make optional feedback hold the
        # already committed result behind the general database command timeout.
        async with asyncio.timeout(RESULT_PROJECTION_TIMEOUT_SECONDS):
            owner = await UserRepository(session).get_by_user_id(user.id, lock=True)
            value = await CourseLearningLoopResultService(session, mode_cache=LearningLoopModeCache()).project(owner,
                level=level, lesson_order=lesson_order, session_id=session_id, client=client, capability=capability,
                next_content=next_content, next_task_ids=next_task_ids, next_teaching_refs=next_teaching_refs)
            if value is not None:
                if len(json.dumps(value, ensure_ascii=False).encode()) > 16384:
                    raise ValueError("learning_loop_result_size")
                return {**result, "learning_loop_result": value}
        return result
    except Exception:
        report_server_failure("lessons", "server_exception", "v3_loop_result")
        return result
