"""Treatment-only descriptive evidence; never a knowledge outcome or reward.

Reads are bounded and do not write history. Word claims require an exact
source-bound word task; sentence/mission success cannot certify its words.
Receipt snapshots and answers expire separately from the passive verdict fact.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select

from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_mistake import CourseMistake
from app.db.models.course_word_mastery import CourseWordMastery
from app.services.course_daily_window import local_day_key
from app.services.course_learning_loop_service import (
    Assignment, CourseLearningLoopService, EXPERIMENT_ID, RUN_SOURCE, _utc, assignment_bucket, has_capability,
)
from app.services.course_levels import COURSE_LEVEL_SPECS, content_level, level_spec
from app.services.course_v3_parts import total_parts
from app.services.course_v3_vocab import word_keys_for_part, words_for_exact_level
from app.services.course_v3_word_index import word_position
from app.services.course_word_mastery_service import CourseWordMasteryService, SEED_SOURCES
from app.services.entitlements.state import EntitlementState, resolve_state
from app.services.monitoring.backend import report_server_failure

logger = logging.getLogger(__name__)
SOURCE_ROOT = Path(__file__).resolve().parents[1] / "static/course_v3_data"
MAX_WORDS = 2000
FACT_LIMIT = 2000
COMPLETION_LIMIT = 1000
MODES = ("recognition_choice", "listening_choice", "tiles", "pronunciation")
# Text-only private word rubrics prove no listening or pronunciation. Those
# need a reviewed audio-bound contract in the later media/client integration.
SKILLS = {"recognition_choice": "recognition", "tiles": "tiles"}
BASE = {"ok": True, "enabled": False, "collection": None}
COMPLETION_SOURCES = ("course_v3", "android_course", "desktop_course")


def word_scope(word):
    """Keep different senses/source meanings separate, including after updates."""
    value = [word["zh"], word["pinyin"], {lang: word["meaning"][lang] for lang in ("uz", "ru", "tj")}]
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def word_form_key(target, mode):
    raw = json.dumps([target["word_scope"], mode, target["form"]], separators=(",", ":"))
    return EXPERIMENT_ID + ":wordform:" + hashlib.sha256(raw.encode()).hexdigest()


def assessment_target(row, snapshot, *, include_probes=False):
    """Private compiler boundary: one exact vocab ref, not words in a sentence.

    Existing scene/mission packs reference dialogue turns and therefore do not
    produce word claims. Source drift cannot attach a new meaning to a verdict.
    No client correctness, text parsing or substring extraction is used.
    """
    purposes = {"formative", "mission"} | ({"probe_immediate", "probe_delayed"} if include_probes else set())
    if row.purpose not in purposes or snapshot.response_mode not in SKILLS:
        return None
    if len(snapshot.source_refs) != 1 or not re.fullmatch(r"active_words\.(0|[1-9][0-9]{0,3})", snapshot.source_refs[0]):
        return None
    if row.level not in COURSE_LEVEL_SPECS or not 1 <= row.lesson_order <= total_parts(row.level):
        return None
    try:
        assignment = Assignment.model_validate_json(row.assignment_json)
        if (assignment.arm != "treatment" and not include_probes) or assignment.bucket != assignment_bucket(row.user_id):
            return None
        path = SOURCE_ROOT / row.level / f"lesson_{row.lesson_order:02d}.json"
        if path.stat().st_size > 2 * 1024 * 1024:
            return None
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != snapshot.source_sha:
            return None
        word = json.loads(raw)["active_words"][int(snapshot.source_refs[0].split(".")[1])]
        zh = word["zh"]
        if not isinstance(zh, str) or not 0 < len(zh) <= 16 or not word_position(zh, row.level):
            return None
        question = snapshot.question
        if snapshot.response_mode == "tiles":
            valid = "".join(question.answer_tokens or []) == zh and question.prompt == word["meaning"][row.language]
            form = "meaning_to_tiles"
        else:
            answer = question.options[question.answer_index]
            meaning = word["meaning"][row.language]
            valid = (question.prompt == zh and answer == meaning) or (question.prompt == meaning and answer == zh)
            form = "word_to_meaning" if question.prompt == zh else "meaning_to_word"
        if not valid:
            return None
        return {"version": 1, "word": zh, "word_scope": word_scope(word), "level": row.level,
            "lesson_order": row.lesson_order, "skill": SKILLS[snapshot.response_mode],
            # A renamed UUID/item, option shuffle or translation cannot turn
            # the same question form into unseen equivalent recall evidence.
            "form": form,
            "item": hashlib.sha256(snapshot.exposure_key(row.level, row.lesson_order).encode()).hexdigest()}
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None


async def schedule_assessment(session, user, target, *, mode, correct, unaided):
    # Current receipt graders assess no pronunciation. Other modes must not
    # update the recognition SRS or borrow its due date. Probes never get here.
    if not target or mode != "recognition_choice" or not unaided:
        return
    try:
        async with session.begin_nested():
            offset = await session.scalar(select(CourseMiniAppProfile.timezone_offset_minutes)
                .where(CourseMiniAppProfile.user_id == user.id))
            written = await CourseWordMasteryService(session).apply_results(user,
                skill="recognition", results=[{"hanzi": target["word"], "correct": correct}],
                timezone_offset_minutes=offset or 0, level=target["level"], source="learning_loop")
            if written != 1:
                raise RuntimeError("word_schedule_unavailable")
    except Exception:
        # A failed optional SRS write cannot roll back an accepted answer.
        # Retried accepted receipts return their first verdict, without replay.
        logger.warning("Learning Loop word scheduling unavailable")
        report_server_failure("lessons", "server_exception", "v3_loop_mastery")


def _assessment(event, vocabulary):
    try:
        prefix, opaque, stage = (event.dedupe_key or "").rsplit(":", 2)
        if prefix != EXPERIMENT_ID + ":receipt" or stage != "answered" or str(UUID(opaque)) != opaque:
            return None
        data = json.loads(event.payload_json)
        target = data["collection"]
        if len(event.payload_json) > 4096 or set(target) != {"version", "word", "word_scope", "level", "lesson_order", "skill", "item", "form"}:
            return None
        mode = data["response_mode"]
        if (type(data["version"]) is not int or data["version"] != 1 or type(target["version"]) is not int
                or target["version"] != 1 or data["purpose"] not in {"formative", "mission"}
                or mode not in SKILLS or target["skill"] != SKILLS[mode]
                or not all(type(data[k]) is bool for k in ("correct", "unaided", "verified", "key_exposed"))
                or data["verified"] != (data["correct"] and data["unaided"])
                or (data["key_exposed"] and data["unaided"])
                or not re.fullmatch(r"[0-9a-f]{64}", data["source_sha"])
                or not re.fullmatch(r"[0-9a-f]{64}", target["item"])
                or target["form"] not in ({"meaning_to_tiles"} if mode == "tiles" else {"word_to_meaning", "meaning_to_word"})
                or not isinstance(data["rubric_version"], str) or not 0 < len(data["rubric_version"]) <= 120
                or type(target["lesson_order"]) is not int
                or not 1 <= target["lesson_order"] <= total_parts(target["level"])):
            return None
        word = vocabulary.get(target["word"])
        if word is None or target["level"] not in word["levels"]:
            return False  # Legitimate evidence outside this band's scope.
        if target["word_scope"] != word_scope(word):
            return None
        return {"word": target["word"], "mode": mode, "item": target["item"],
            "rubric": data["rubric_version"], "form": target["form"], "correct": data["correct"], "unaided": data["unaided"],
            "at": _utc(event.created_at)}
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _mode_projection(facts, due_on, today):
    # Preserve earned, dated evidence; show a later assessed difficulty too.
    assessed = [fact for fact in facts if fact["unaided"]]
    latest = assessed[-1] if assessed else None
    recall = None
    first_by_scope = {}
    seen_items = set()
    seen_forms = set()
    for fact in assessed:
        form = (fact["rubric"], fact["form"])
        if fact["item"] in seen_items or form in seen_forms:
            continue
        seen_items.add(fact["item"])
        seen_forms.add(form)
        if not fact["correct"]:
            continue
        earlier = first_by_scope.setdefault(fact["rubric"], fact)
        gap = (fact["at"] - earlier["at"]).total_seconds()
        if earlier["item"] != fact["item"] and earlier["form"] != fact["form"] and gap >= 24 * 3600:
            recall = {"at": fact["at"].isoformat(), "interval_seconds": int(gap)}
    success = next((fact for fact in reversed(assessed) if fact["correct"]), None)
    status = ("task_difficulty" if latest and not latest["correct"] else "delayed_recall" if recall
              else "task_success" if success else "unassessed")
    return {"status": status, "last_assessment": None if latest is None else {
                "at": latest["at"].isoformat(), "correct": latest["correct"]},
            "last_success_at": success["at"].isoformat() if success else None,
            "delayed_recall": recall, "last_practice_at": facts[-1]["at"].isoformat() if facts else None,
            "due_on": due_on.isoformat() if due_on else None, "due_for_review": bool(due_on and due_on <= today)}


class CourseKnowledgeCollectionService:
    def __init__(self, session, *, mode_cache, now=None):
        self.session, self.mode_cache = session, mode_cache
        self.now = now or (lambda: datetime.now(timezone.utc))

    async def project(self, user, *, capability, after=None, limit=20, _confirmed_level=None):
        if not has_capability(capability) or resolve_state(user) == EntitlementState.BLOCKED:
            return dict(BASE)
        loop = CourseLearningLoopService(self.session)
        sample = await self.mode_cache.get(self.session)
        if (not self.mode_cache.fresh(sample) or sample[2] is None
                or sample[2].for_time(_utc(self.now())).mode != "ab" or sample[2].veto):
            return dict(BASE)
        assignment, invalid = await loop._assignment(user.id)
        if invalid or assignment is None or assignment.arm != "treatment" or assignment.activated_at != sample[2].activated_at:
            return dict(BASE)
        # Only the internal confirmed-result reader supplies the original band
        # after an authoritative completion advanced the account. The public
        # collection body forbids every level/identity override.
        level = _confirmed_level if _confirmed_level is not None else content_level(user.level, default="")
        spec = level_spec(level)
        if spec is None or not total_parts(level):
            return dict(BASE)
        now = _utc(self.now())
        band_levels = [item.key for item in COURSE_LEVEL_SPECS.values()
            if item.track == spec.track and not item.entry_alias and item.band <= spec.band and total_parts(item.key)]
        completed_rows = list((await self.session.execute(select(Event.level, Event.lesson_order)
            .where(Event.user_id == user.id, Event.event_name == "lesson_completed",
                Event.source.in_(COMPLETION_SOURCES), Event.level.in_(band_levels),
                Event.created_at <= now, Event.lesson_order >= 1)
            .group_by(Event.level, Event.lesson_order).order_by(Event.level, Event.lesson_order)
            .limit(COMPLETION_LIMIT + 1))).all())
        completed = {(lv, part) for lv, part in completed_rows[:COMPLETION_LIMIT] if part <= total_parts(lv)}
        earlier = [lv for lv in band_levels if lv != level]
        complete_earlier = bool(earlier) and len(completed_rows) <= COMPLETION_LIMIT and all(
            (lv, part) in completed for lv in earlier for part in range(1, total_parts(lv) + 1))
        levels = band_levels if complete_earlier else [level]
        vocabulary = {}
        level_vocabulary_total = 0
        for lv in [level, *[lv for lv in levels if lv != level]]:
            source_words = words_for_exact_level(lv)
            if lv == level:
                level_vocabulary_total = len(source_words)
            if not source_words:
                raise ValueError("collection_content_unavailable")
            for word in source_words:
                if word["zh"] in vocabulary:
                    # Do not silently merge another sense of the same word.
                    if word_scope(vocabulary[word["zh"]]) == word_scope(word):
                        vocabulary[word["zh"]]["levels"].append(lv)
                elif len(vocabulary) <= MAX_WORDS:
                    vocabulary[word["zh"]] = {**word, "levels": [lv]}
        word_limit = len(vocabulary) > MAX_WORDS
        vocabulary = dict(list(vocabulary.items())[:MAX_WORDS])
        vocabulary_version = hashlib.sha256(json.dumps(
            sorted((zh, word_scope(word)) for zh, word in vocabulary.items()),
            separators=(",", ":"),
        ).encode()).hexdigest()
        words = list(vocabulary)
        offset = await self.session.scalar(select(CourseMiniAppProfile.timezone_offset_minutes)
            .where(CourseMiniAppProfile.user_id == user.id))
        today = datetime.fromisoformat(local_day_key(offset or 0, now)).date()
        mastery = list((await self.session.execute(select(CourseWordMastery.zh, CourseWordMastery.skill, CourseWordMastery.due_on)
            .where(CourseWordMastery.user_id == user.id, CourseWordMastery.zh.in_(words),
                CourseWordMastery.skill.in_(("recognition", "pronunciation")))
            .order_by(CourseWordMastery.id).limit(MAX_WORDS * 2 + 1))).all())
        mistakes = list((await self.session.execute(select(CourseMistake.correct_answer, CourseMistake.source,
            func.max(CourseMistake.last_seen_at)).where(CourseMistake.user_id == user.id,
                CourseMistake.source.in_(SEED_SOURCES), CourseMistake.correct_answer.in_(words),
                CourseMistake.wrong_count > 0, CourseMistake.last_seen_at <= now)
            .group_by(CourseMistake.correct_answer, CourseMistake.source).limit(MAX_WORDS * len(SEED_SOURCES)))).all())
        events = list((await self.session.execute(select(Event.id, Event.dedupe_key, Event.created_at,
            func.substr(Event.payload_json, 1, 4097).label("payload_json")).where(Event.user_id == user.id,
            Event.source == RUN_SOURCE, Event.event_name == "learning_loop_receipt_answered",
            Event.payload_json.contains('"collection":'),
            Event.created_at >= assignment.ab_enrolled_at, Event.created_at <= now)
            .order_by(Event.created_at.desc(), Event.id.desc()).limit(FACT_LIMIT + 1))).all())
        facts = {}
        invalid_facts = False
        for event in reversed(events[:FACT_LIMIT]):
            fact = _assessment(event, vocabulary)
            if fact:
                facts.setdefault((fact["word"], fact["mode"]), []).append(fact)
            elif fact is None and '"collection"' in (event.payload_json or ""):
                invalid_facts = True
        schedules = {(row.zh, row.skill): row.due_on for row in mastery}
        met = {row.zh for row in mastery} | {word for word, _, _ in mistakes}
        # Only actual confirmed parts, not a cursor/onboarding/skip-test prefix.
        for lv, part in completed:
            if lv in levels:
                met.update(word_keys_for_part(lv, part) & vocabulary.keys())
        met |= {zh for zh, _ in facts}
        mistake_history = {}
        for zh, source, stamp in mistakes:
            mistake_history.setdefault(zh, {})[source] = _utc(stamp).isoformat()
        language = user.language if user.language in {"uz", "ru", "tj"} else "uz"
        items = []
        counts = {mode: {"assessed_words": 0, "delayed_recall_words": 0} for mode in MODES}
        level_coverage = {"level": level, "vocabulary_words": 0, "exposed_words": 0,
            "vocabulary_words_total": level_vocabulary_total,
            "skill_counts": {mode: {"assessed_words": 0, "delayed_recall_words": 0} for mode in MODES}}
        for zh, word in sorted(vocabulary.items()):
            in_level = level in word["levels"]
            level_coverage["vocabulary_words"] += int(in_level)
            level_coverage["exposed_words"] += int(in_level and zh in met)
            modes = {mode: _mode_projection(facts.get((zh, mode), []), schedules.get((zh,
                "recognition" if mode == "recognition_choice" else "pronunciation" if mode == "pronunciation" else "")), today)
                for mode in MODES}
            for mode, value in modes.items():
                counts[mode]["assessed_words"] += int(value["last_assessment"] is not None)
                counts[mode]["delayed_recall_words"] += int(value["delayed_recall"] is not None)
                if in_level:
                    level_coverage["skill_counts"][mode]["assessed_words"] += int(value["last_assessment"] is not None)
                    level_coverage["skill_counts"][mode]["delayed_recall_words"] += int(value["delayed_recall"] is not None)
            if zh in met:
                items.append({"zh": zh, "pinyin": word["pinyin"], "translation": word["meaning"][language],
                    "exposure": "recorded", "modes": modes,
                    "mistake_history": mistake_history.get(zh, {})})
        limit = max(1, min(50, int(limit)))
        for value in counts.values():
            value["unassessed_exposed_words"] = len(items) - value["assessed_words"]
        level_coverage["denominator_complete"] = level_coverage["vocabulary_words"] == level_vocabulary_total
        page = [item for item in items if after is None or item["zh"] > after][:limit + 1]
        if not self.mode_cache.fresh(sample):
            return dict(BASE)
        return {"ok": True, "enabled": True, "collection": {
            "scope": {"level": level, "levels": levels,
                "vocabulary_version": vocabulary_version,
                "kind": "current_and_confirmed_earlier_bands" if complete_earlier else "current_band",
                "earlier_band_history": "complete" if complete_earlier else "unknown" if earlier else "not_applicable",
                "vocabulary_limit_reached": word_limit, "receipt_history": "bounded" if len(events) > FACT_LIMIT else "retained",
                "completion_history": "bounded" if len(completed_rows) > COMPLETION_LIMIT else "retained",
                "invalid_provenance": invalid_facts, "counts_are": "observed_lower_bounds",
                "knowledge_outcome": False},
            "vocabulary_words": len(vocabulary), "exposed_words": len(items), "skill_counts": counts,
            "level_coverage": level_coverage,
            "items": page[:limit], "next_after": page[limit - 1]["zh"] if len(page) > limit else None}}
