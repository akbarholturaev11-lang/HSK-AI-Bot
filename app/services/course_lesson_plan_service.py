"""Dars rejasi: onboarding uzunligi + rasmli talaffuz kartochkalari (UIUX-008).

Server darsning o'zini O'ZGARTIRMAYDI. U dars JSON'iga `lesson_plan`
qo'shadi, klientlar (PWA/Mini App `course-v3.html` va Android) esa:

* `omit` dagi `(section_no, card_no)` kartalarni ko'rsatmaydi — `material_ref`
  asl pozitsiyadan hisoblanadi, shuning uchun server qayta baholashi va P3
  overlay'lari buzilmaydi;
* `picture_review` so'zlarini bitta dars qadami sifatida, ustma-ust
  kartochkalar ko'rinishida chiqaradi;
* `writing` dagi kartani ko'rsatilgan oddiy karta O'RNIDA chizdiradi, yozdiradi
  yoki eshitib terdiradi (ALR-42).

Uzunlik o'quvchining onboardingdagi "Kuniga necha daqiqa?" javobiga
(`daily_minutes`) va maqsadiga bog'liq. Faqat `practice`/`retention_review`
dagi qo'shimcha mashqlar qisqartiriladi; yangi so'z o'rgatish, grammatika,
dialog, N1 tekshiruvlari va exit-ticket doim qoladi.

Rasmli kartaga faqat O'RGANILGAN so'zlar kiradi: avval joriy darsning oldingi
qismlari, keyin shu darajaning oldingi darslari. Aniq rasm (tasdiqlangan
`data/lesson_picture_words.json`) topilmagan so'z umuman ishlatilmaydi.

Bu funksiya hech qachon darsni yiqitmaydi: istalgan xato -> reja yo'q ->
klientlar asl darsni ko'rsatadi.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from math import isfinite
from pathlib import Path
from typing import Any, Iterable, TYPE_CHECKING
from uuid import UUID

from sqlalchemy import or_, select

from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.services.course_v3_parts import total_parts
from app.services.onboarding_goal_selection import read_onboarding_goals
from app.services.pinyin_syllables import HANZI, syllables, toneless

if TYPE_CHECKING:
    from app.services.course_learning_loop_content import PartLearningLoopContent


logger = logging.getLogger(__name__)

PLAN_VERSION = 1
COURSE_V3_DATA_ROOT = Path(__file__).resolve().parents[1] / "static" / "course_v3_data"
PICTURE_WORDS_PATH = Path(__file__).resolve().parent / "data" / "lesson_picture_words.json"

# Onboarding: "Kuniga necha daqiqa vaqtingiz bor?" -> dars qismining
# uzunligi (oddiy karta birliklarida). Bugungi qism 11-18 karta (mediana 18).
UNITS_BY_MINUTES = {5: 14, 10: 18, 15: 21, 20: 24, 30: 27}
PICTURE_CAP_BY_MINUTES = {5: 4, 10: 6, 15: 8, 20: 10, 30: 10}
DEFAULT_MINUTES = 10
MAX_PICTURES = 10

# Maqsad uzunlikni ham suradi: imtihonga tayyorlanuvchi to'liqroq mashq oladi,
# sayohatchi/so'zlashuv — qisqaroq va amaliyroq dars.
GOAL_UNIT_SHIFT = {
    "hsk_exam": 2.0,
    "study_china": 1.0,
    "work_china": 0.0,
    "daily_communication": -1.0,
    "travel": -2.0,
}
DEFAULT_GOAL = "hsk_exam"

# Maqsad -> ko'nikma vazni (0..3). Qiymatlar `DailyPlanService.GOAL_WEIGHTS`
# ruhida: so'zlashuv maqsadlari gapirish/tinglashni, imtihon esa tinglash,
# lug'at va grammatikani ko'taradi.
GOAL_SKILL_WEIGHTS = {
    "hsk_exam": {"listening": 2.6, "vocabulary": 2.4, "grammar": 2.4, "speaking": 0.8},
    "daily_communication": {"speaking": 3.0, "listening": 2.6, "vocabulary": 1.6, "grammar": 1.0},
    "travel": {"speaking": 2.8, "listening": 2.4, "vocabulary": 2.0, "grammar": 0.8},
    "work_china": {"speaking": 2.4, "listening": 2.2, "grammar": 1.8, "vocabulary": 1.6},
    "study_china": {"grammar": 2.4, "vocabulary": 2.2, "listening": 2.2, "speaking": 1.6},
}
FOCUS_TO_SKILL = {
    "speaking": "speaking",
    "listening": "listening",
    "vocabulary": "vocabulary",
    "grammar": "grammar",
}
FOCUS_BOOST = 1.5          # DailyPlanService.PRIOR_WEIGHT bilan bir xil
REVIEW_BONUS = 0.3         # oldingi darslarni takrorlash qiymati
REPEAT_DECAY = 0.6         # bir xil ko'nikmaning har keyingi kartasi
PICTURE_COST = 0.5         # rasmli karta oddiy kartaning yarmi vaqt oladi
PICTURE_VALUE = 0.4        # va oddiy mashqdan yengilroq
PICTURE_DECAY = 0.85

TRIMMABLE_PURPOSES = frozenset({"practice", "retention_review"})
EXIT_PURPOSES = frozenset({"learning_exit_check", "learning_repair_bank", "exit_ticket"})
CARD_SKILL = {
    "pronunciation": "speaking",
    "listening_choice": "listening",
    "meaning_guess": "vocabulary",
    "translation_choice": "vocabulary",
    "hanzi_choice": "vocabulary",
    "pinyin_choice": "vocabulary",
    "match_pairs": "vocabulary",
    "quick_quiz": "vocabulary",
    "sentence_builder": "grammar",
    "reverse_builder": "grammar",
    "gap_fill": "grammar",
    "dialog_cloze": "grammar",
}

# Cards that make the learner draw, type or assemble (openspec/changes/
# course-lesson-formats). A card stands in for an ordinary one, so a lesson never
# gets longer: a drawing or a typed word for one of these recognition cards, the
# blocks for a listening card. The payload carries the strokes: one source for
# the web and Android, nothing more to fetch.
STROKES_ROOT = Path(__file__).resolve().parents[2] / "android/app/src/main/assets/strokes"
WRITING_VERSION = 1
WRITING_REPLACES = frozenset({
    "meaning_guess", "translation_choice", "hanzi_choice", "pinyin_choice", "quick_quiz",
})
# A character of one stroke is not a drawing, one of eleven is a test of patience.
WRITING_STROKES = range(2, 11)
WRITING_RECALL_MIN_STROKES = 4
WRITING_COMFORT = 6          # of the possible characters, the closest to six strokes
WRITING_GAP = 2              # cards between two drawings
WRITING_LOOK_BACK = 6        # parts to look back for a character to recall
WRITING_KINDS = ("trace", "recall", "type", "blocks")
WRITING_TYPE_FROM = 4        # a level's first parts ask for no Chinese keyboard yet
WRITING_TYPE_CHARS = range(1, 5)
# A single block is no puzzle, a whole sentence of single characters is a chore.
BLOCKS_ANSWER = range(2, 7)
BLOCKS_EXTRA = 3             # blocks that do not belong to the answer

PROBE_POLICY = "learning_loop_probe_v1"
# A probe-only context has no part material to pin; the planner checks no
# content against it, and this value can never equal a real source digest.
NO_CONTENT_SHA = "0" * 64
PROBE_PURPOSES = frozenset({"probe_immediate", "probe_delayed"})
PROBE_LEVELS = frozenset({"hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"})


@dataclass(frozen=True)
class PlannedProbe:
    """One common probe chosen by the arm-independent receipt-side policy.

    Only its identity crosses into the plan: no prompt, option or key. A
    delayed probe names the earlier part it measures, not the current one.
    """
    item_id: str
    purpose: str
    level: str
    lesson_order: int

    @property
    def ref(self) -> str:
        return "probe:" + self.item_id

    def valid(self) -> bool:
        return (self.purpose in PROBE_PURPOSES and self.level in PROBE_LEVELS
                and type(self.lesson_order) is int and 1 <= self.lesson_order <= 999
                and isinstance(self.item_id, str)
                and re.fullmatch(r"[a-z0-9_]+(\.[a-z0-9_]+)*\.probe\.[0-9]{1,4}", self.item_id) is not None
                and len(self.ref) <= 120)


@dataclass(frozen=True)
class LearningLoopPlanContext:
    """Internal input from the receipt owner, never a request-body contract.

    Authorization/access, the source SHA and admissible IDs belong to the
    caller. Planning neither issues a receipt nor grants permission to show it.
    Reservations include actual common probes/adaptive work/audio, not estimates
    inferred from a missing history. One picture deck consumes one insert slot.
    """
    receipt_id: str
    content: PartLearningLoopContent | None
    source_sha: str
    admissible_task_ids: frozenset[str] = frozenset()
    authorized: bool = False
    language: str = "uz"
    shown_families: tuple[str, ...] = ()
    weak_modes: frozenset[str] = frozenset()
    reserved_units: float = 0
    reserved_slots: int = 0
    retrieval_reserved: bool = False
    retrieval_ref: str | None = None
    # Common measurement (D2/D10) reaches both arms. A control context carries
    # only the probe: no content, task or history, and no treatment choice.
    treatment: bool = True
    probe: PlannedProbe | None = None


def _loop_context_valid(context, level, order, teaching_refs):
    if not isinstance(context, LearningLoopPlanContext) or context.authorized is not True:
        return False
    try:
        UUID(context.receipt_id)
        if (context.language not in {"uz", "ru", "tj"} or not re.fullmatch(r"[0-9a-f]{64}", context.source_sha)
                or type(context.reserved_slots) is not int or not 0 <= context.reserved_slots <= 2
                or type(context.reserved_units) not in (int, float)
                or not isfinite(context.reserved_units) or context.reserved_units < 0
                or type(context.retrieval_reserved) is not bool
                or context.reserved_slots and not context.retrieval_reserved
                or context.retrieval_reserved and (not context.reserved_slots or context.reserved_units < 1
                    or not isinstance(context.retrieval_ref, str)
                    or not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,120}", context.retrieval_ref))):
            return False
        probe = context.probe
        if type(context.treatment) is not bool or probe is not None and (
                not isinstance(probe, PlannedProbe) or not probe.valid() or not context.retrieval_reserved
                or context.retrieval_ref != probe.ref or context.reserved_slots < 1 or context.reserved_units < 1
                or probe.purpose == "probe_immediate" and (probe.level, probe.lesson_order) != (level, order)):
            return False
        if not context.treatment and (probe is None or context.content is not None
                or context.admissible_task_ids or context.shown_families or context.weak_modes):
            return False
        content = context.content
        if content is None:
            return not context.admissible_task_ids
        from app.services.course_learning_loop_content import PartLearningLoopContent
        return (isinstance(content, PartLearningLoopContent)
            and (content.level, content.lesson_order, content.source_sha) == (level, order, context.source_sha)
            and context.admissible_task_ids <= set(content.available_task_ids)
            and (probe is None or probe.purpose != "probe_immediate" or probe.item_id in content.probe_task_ids)
            and (content.can_do is None or set(content.can_do.required_teaching_refs) <= set(teaching_refs)))
    except (ValueError, TypeError, AttributeError):
        return False


def _loop_item(context, weights):
    content = context.content
    if content is None or content.can_do is None:
        return None
    objective = content.can_do
    history = context.shown_families[:24]
    candidates = []
    for family in ("scene", "mission"):
        item_id = objective.id + "." + family
        if item_id not in context.admissible_task_ids:
            continue
        skill = {"tiles": "grammar", "recognition_choice": "vocabulary", "listening_choice": "listening"}[objective.response_mode]
        weight = (weights["listening"] + weights["speaking"]) / 2 if family == "scene" else weights[skill]
        weight /= 1 + sum(0.9 ** index for index, seen in enumerate(history) if seen == family)
        if objective.response_mode in context.weak_modes:
            weight *= 1.5 if family == "mission" else 1.1
        candidates.append((item_id, family, max(weight, 0.05)))
    if not candidates:
        return None
    # A weighted, receipt-seeded tie among safe modes of the same objective.
    # Missing history has a real cold-start mix, not an always-first family.
    seed = f"loop_plan_v1|{context.receipt_id}|{context.source_sha}"
    point = int(hashlib.sha256(seed.encode()).hexdigest()[:16], 16) / 2**64
    point *= sum(weight for _, _, weight in candidates)
    chosen = candidates[-1]
    for candidate in candidates:
        point -= candidate[2]
        if point < 0:
            chosen = candidate
            break
    return {"item_id": chosen[0], "family": chosen[1], "objective_id": objective.id,
            "response_mode": objective.response_mode, "rubric_version": objective.rubric_version,
            "source_sha": context.source_sha}


async def learning_loop_plan_context(session, *, user_id, receipt_id, content, source_sha,
                                     admissible_task_ids, authorized=False, language="uz", now=None,
                                     reserved_units=0, reserved_slots=0, retrieval_reserved=False,
                                     retrieval_ref=None, probe=None):
    """At most 24 owned passive facts, six shown sessions, 30 days; no writes.

    Only explicit post-start display acknowledgements count as shown. Issued,
    started, hidden and failed-to-load items never provide family history.
    Weakness requires a server-graded, first unaided negative response with the
    current objective/source/rubric/mode, not a local answer or legacy box.
    """
    if authorized is not True:
        return None  # OFF/control callers never touch history SQL.
    from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
    from app.services.course_learning_loop_service import RUN_SOURCE, _payload_word
    purpose = _payload_word(session.get_bind().dialect.name, "purpose")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("aware planning time required")
    rows = (await session.execute(select(Event.event_name, Event.session_id, Event.payload_json)
        .where(Event.user_id == user_id, Event.source == RUN_SOURCE,
            Event.event_name.in_(("learning_loop_receipt_shown", "learning_loop_receipt_answered")),
            # Probe diagnostics cannot evict scene/mission history before the
            # bounded read. Missing legacy purpose still gets Python validation.
            or_(purpose.is_(None), purpose.notin_(("probe_immediate", "probe_delayed"))),
            Event.created_at >= now - timedelta(days=30), Event.created_at <= now)
        .order_by(Event.created_at.desc(), Event.id.desc()).limit(24))).all()
    history, sessions, weak = [], set(), set()
    objective = content.can_do if content else None
    for name, session_id, raw in rows:
        try:
            if not isinstance(raw, str) or len(raw) > 2048:
                continue
            fact = json.loads(raw)
            if not isinstance(fact, dict) or type(fact.get("version")) is not int or fact["version"] != 1:
                continue
            if name == "learning_loop_receipt_shown" and session_id and fact.get("family") in {"scene", "mission"}:
                if session_id not in sessions and len(sessions) >= 6:
                    continue
                sessions.add(session_id)
                history.append(fact["family"])
            elif (name == "learning_loop_receipt_answered" and objective
                    and fact.get("objective_id") == objective.id and fact.get("source_sha") == source_sha
                    and fact.get("rubric_version") == objective.rubric_version
                    and fact.get("response_mode") == objective.response_mode
                    and fact.get("correct") is False and fact.get("unaided") is True
                    and fact.get("key_exposed") is False):
                weak.add(objective.response_mode)
        except (ValueError, TypeError):
            continue
    return LearningLoopPlanContext(receipt_id=str(receipt_id), content=content, source_sha=source_sha,
        admissible_task_ids=frozenset(admissible_task_ids), authorized=True, language=language,
        shown_families=tuple(history), weak_modes=frozenset(weak), reserved_units=reserved_units,
        reserved_slots=reserved_slots, retrieval_reserved=retrieval_reserved, retrieval_ref=retrieval_ref,
        probe=probe)


# ------------------------------------------------------------------ data ---

@lru_cache(maxsize=1)
def _picture_index() -> dict[str, dict[str, str]]:
    """level -> {hanzi: emoji}. Faqat tasdiqlangan, bir ma'noli rasmlar."""
    raw = json.loads(PICTURE_WORDS_PATH.read_text(encoding="utf-8"))
    index: dict[str, dict[str, str]] = {}
    for entry in raw.get("words") or []:
        zh = str(entry.get("zh") or "").strip()
        emoji = str(entry.get("emoji") or "").strip()
        if not zh or not emoji:
            continue
        for level in entry.get("levels") or []:
            index.setdefault(str(level), {})[zh] = emoji
    return index


@lru_cache(maxsize=16)
def _level_parts(level: str) -> tuple[tuple[int, int, tuple[dict, ...]], ...]:
    """Darajadagi har qism: (order, source_lesson, active_words). Deploy bilan o'zgaradi."""
    parts = []
    for order in range(1, total_parts(level) + 1):
        path = COURSE_V3_DATA_ROOT / level / f"lesson_{order:02d}.json"
        try:
            lesson = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        words = tuple(
            {
                "zh": str(w.get("zh") or "").strip(),
                "pinyin": str(w.get("pinyin") or "").strip(),
                "meaning": w.get("meaning") if isinstance(w.get("meaning"), dict) else {},
            }
            for w in (lesson.get("active_words") or [])
            if isinstance(w, dict) and str(w.get("zh") or "").strip()
        )
        parts.append((order, int(lesson.get("source_lesson") or 0), words))
    return tuple(parts)


def learned_picture_words(level: str, lesson_order: int, source_lesson: int) -> list[dict]:
    """Rasmi bor o'rganilgan so'zlar, ustuvorlik tartibida (ko'pi bilan 10).

    1) joriy darsning oldingi qismlari (eng yaqini birinchi);
    2) shu darajaning oldingi darslari (eng yaqini birinchi).
    Joriy qism va keyingi qismlar so'zlari — hali o'rganilmagan, kirmaydi.
    """
    pictures = _picture_index().get(level) or {}
    if not pictures:
        return []
    earlier = [p for p in _level_parts(level) if p[0] < int(lesson_order)]
    same = sorted((p for p in earlier if source_lesson and p[1] == source_lesson), key=lambda p: -p[0])
    other = sorted((p for p in earlier if not (source_lesson and p[1] == source_lesson)), key=lambda p: -p[0])
    out: list[dict] = []
    seen_words: set[str] = set()
    seen_images: set[str] = set()
    for _, _, words in [*same, *other]:
        for word in words:
            zh = word["zh"]
            image = pictures.get(zh)
            if not image or zh in seen_words or image in seen_images:
                continue
            seen_words.add(zh)
            seen_images.add(image)
            out.append({
                "zh": zh,
                "pinyin": word["pinyin"],
                "meaning": {k: str(v) for k, v in word["meaning"].items() if k in ("uz", "ru", "tj")},
                "image": image,
            })
            if len(out) >= MAX_PICTURES:
                return out
    return out


# --------------------------------------------------------------- weights ---

def _mix(goal: str, goals: Iterable[str], table: dict[str, Any], default):
    """`DailyPlanService._goal_weights` qoidasi: asosiy 60%, qolganlari 40%."""
    primary = goal if goal in table else DEFAULT_GOAL
    others = [g for g in goals if g in table and g != primary]
    base = table[primary]
    if not others:
        return base
    share = 0.4 / len(others)
    if isinstance(base, dict):
        return {
            key: 0.6 * base.get(key, 0.0) + share * sum(table[g].get(key, 0.0) for g in others)
            for key in base
        }
    return 0.6 * base + share * sum(table[g] for g in others)


def skill_weights(goal: str, goals: Iterable[str], focus: str | None) -> dict[str, float]:
    weights = dict(_mix(goal, goals, GOAL_SKILL_WEIGHTS, None))
    skill = FOCUS_TO_SKILL.get(str(focus or ""))
    if skill:
        weights[skill] = weights.get(skill, 0.0) + FOCUS_BOOST
    return weights


def budget_units(minutes: int, goal: str, goals: Iterable[str]) -> float:
    base = UNITS_BY_MINUTES.get(int(minutes or 0), UNITS_BY_MINUTES[DEFAULT_MINUTES])
    return base + float(_mix(goal, goals, GOAL_UNIT_SHIFT, 0.0))


# ------------------------------------------------------------------ plan ---

def _protected(card: dict) -> bool:
    return bool(card.get("objective_id") or card.get("learning_objective") or card.get("learning_retry"))


def _anchor(sections: list[tuple[int, str]]) -> dict | None:
    """Rasmli deck joyi: retention_review oldidan, aks holda oxirgi oddiy bo'lim oxiri."""
    for number, purpose in sections:
        if purpose in EXIT_PURPOSES:
            break
        if purpose == "retention_review":
            return {"section_no": number, "position": "start"}
    regular = [number for number, purpose in sections if purpose not in EXIT_PURPOSES]
    if not regular:
        return None
    return {"section_no": regular[-1], "position": "end"}


def _study_segments(lesson, level, order, omit, minutes, goal, goals):
    """Split the delivered sequence without renumbering a single card.

    The first segment starts at deck entry. Subsequent segments start on
    material refs, so client-only basics, picture decks and repairs cannot
    move a boundary past its original card. Keep final checks together.
    """
    omitted = {(item["section_no"], item["card_no"]) for item in omit}
    # The daily preference is a pacing target, never a hard timer. Keep the
    # established goal adjustment and a minimum coherent group of four.
    target = max(4, round(minutes + _mix(goal, goals, GOAL_UNIT_SHIFT, 0.0)))
    blocks = []
    cost = len(lesson.get("basics") or [])
    for si, section in enumerate(lesson.get("sections") or [], 1):
        number = section.get("section_no") or si
        purpose = section.get("section_purpose")
        if purpose in EXIT_PURPOSES:
            break
        for ci, card in enumerate(section.get("cards") or [], 1):
            if (number, ci) in omitted:
                continue
            # Keep each new word together with its immediate guided practice.
            if not blocks or ci == 1 or purpose != "intro" or card.get("type") == "active_word":
                blocks.append([f"lesson:{level}:{order}:section:{number}:card:{ci}", 0])
            blocks[-1][1] += 1
    starts = []
    for index, (ref, size) in enumerate(blocks):
        if index and cost >= 2 and cost + size > target:
            starts.append(ref)
            cost = 0
        cost += size
    # A final isolated card belongs with the preceding group.
    if starts and cost == 1:
        starts.pop()
    return starts


def build_lesson_plan(
    lesson: dict,
    *,
    level: str,
    lesson_order: int,
    minutes: int,
    goal: str,
    goals: Iterable[str] = (),
    focus: str | None = None,
    seed: str = "",
    picture_words: list[dict] | None = None,
    learning_loop: LearningLoopPlanContext | None = None,
) -> dict | None:
    """Sof funksiya: dars + o'quvchi sozlamalari -> reja yoki None."""
    goals = tuple(goals or ())
    weights = skill_weights(goal, goals, focus)
    budget = budget_units(minutes, goal, goals)

    section_list: list[tuple[int, str]] = []
    protected = 0
    teaching_refs = []
    probe_anchor = None
    checkpoint_retrieval = None
    loop_requested = isinstance(learning_loop, LearningLoopPlanContext) and learning_loop.authorized is True
    optional: list[dict] = []
    for index, section in enumerate(lesson.get("sections") or [], start=1):
        if not isinstance(section, dict):
            continue
        number = int(section.get("section_no") or index)
        purpose = str(section.get("section_purpose") or "")
        section_list.append((number, purpose))
        for card_no, card in enumerate(section.get("cards") or [], start=1):
            if not isinstance(card, dict):
                continue
            skill = CARD_SKILL.get(str(card.get("type") or ""))
            if purpose in TRIMMABLE_PURPOSES and skill and not _protected(card):
                optional.append({
                    "section_no": number, "card_no": card_no, "skill": skill,
                    "review": purpose == "retention_review",
                    "position": len(optional),
                })
            else:
                protected += 1
                if loop_requested:
                    teaching_refs.append(f"lesson:{level}:{lesson_order}:section:{number}:card:{card_no}")
                    if purpose not in EXIT_PURPOSES:
                        # A probe follows the part's last protected teaching
                        # card, which is never omitted, and precedes exit checks.
                        probe_anchor = teaching_refs[-1]
                        # Checkpoints have a protected dialog quiz instead of
                        # a retention_review section. Count that real recall
                        # opportunity without inserting or trimming a card.
                        if (lesson.get("checkpoint") is True and purpose == "dialog"
                                and card.get("type") in {"quick_quiz", "gap_fill", "dialog_cloze", "listening_choice"}
                                and type(card.get("correct_index")) is int):
                            checkpoint_retrieval = probe_anchor
    protected += len(((lesson.get("exit_ticket") or {}).get("cards")) or [])

    cap = PICTURE_CAP_BY_MINUTES.get(int(minutes or 0), PICTURE_CAP_BY_MINUTES[DEFAULT_MINUTES])
    anchor = _anchor(section_list)
    candidates = list(picture_words or [])[:min(cap, MAX_PICTURES)] if anchor else []

    remaining = budget - protected
    chosen: set[int] = set()
    used_skill: dict[str, int] = {}
    pictures = 0
    loop = None
    inserts = 0
    effective_minutes = minutes if minutes in UNITS_BY_MINUTES else DEFAULT_MINUTES
    slot_limit = 1 if effective_minutes <= 10 else 2
    context = learning_loop if _loop_context_valid(learning_loop, level, lesson_order, teaching_refs) else None
    probe = context.probe if context is not None else None
    reservations_fit = context is not None and (probe is None or probe_anchor is not None) and (
        context.reserved_units <= max(remaining, 0) and context.reserved_slots <= slot_limit)
    if context is not None and not context.treatment and not reservations_fit:
        # Control receives only common measurement. Without an admitted probe
        # it keeps the exact pinned composition, pictures included.
        context = None
    if context is not None:
        loop = {"version": 1, "items": [], "non_delivery": "no_budget" if context.treatment else None,
                "slot_limit": slot_limit, "reservations_admitted": reservations_fit,
                "reserved_units": 0, "reserved_slots": 0}
        retrieval_ref = None
        if reservations_fit:
            remaining -= context.reserved_units
            inserts = context.reserved_slots
            loop.update(reserved_units=context.reserved_units, reserved_slots=inserts)
            retrieval_ref = context.retrieval_ref if context.retrieval_reserved else None
            if probe is not None:
                # Identity and position only: the key, prompt and options stay
                # behind the receipt. Both arms get the same fields and place.
                loop["probe"] = {"item_id": probe.item_id, "purpose": probe.purpose, "level": probe.level,
                    "lesson_order": probe.lesson_order, "ref": probe.ref, "policy": PROBE_POLICY,
                    "anchor": {"after_ref": probe_anchor}}
        elif probe is not None:
            loop["probe_non_delivery"] = "no_anchor" if probe_anchor is None else "no_budget"
        # Preserve one actual retention opportunity before any novelty. This
        # does not invent a review task where the original part has none.
        reviews = [item for item in optional if item["review"]] if context.treatment else []
        if retrieval_ref is None and remaining >= 1 and reviews:
            def priority(item):
                tie = f"{context.receipt_id}|review|{item['section_no']}|{item['card_no']}"
                return (weights[item["skill"]], hashlib.sha256(tie.encode()).hexdigest())
            review = max(reviews, key=priority)
            chosen.add(review["position"])
            used_skill[review["skill"]] = 1
            remaining -= 1
            retrieval_ref = f"lesson:{level}:{lesson_order}:section:{review['section_no']}:card:{review['card_no']}"
            # Existing picture consumers already understand end-of-section.
            anchor = {"section_no": review["section_no"], "position": "end"}
        if context.treatment and retrieval_ref is None:
            retrieval_ref = checkpoint_retrieval
        loop["retrieval_ref"] = retrieval_ref
        item = _loop_item(context, weights) if context.treatment else None
        if not context.treatment:
            pass  # No treatment exists to deliver or to report as missing.
        elif not reservations_fit:
            loop["non_delivery"] = "reservation_budget"
        elif retrieval_ref is None:
            loop["non_delivery"] = "no_retrieval"
        elif item is None:
            loop["non_delivery"] = "unavailable"
        elif inserts >= slot_limit:
            loop["non_delivery"] = "reserved_slots"
        elif remaining >= 1:
            after = probe_anchor if retrieval_ref == checkpoint_retrieval else retrieval_ref
            loop.update(items=[item], non_delivery=None, anchor={"after_ref": after})
            remaining -= 1
            inserts += 1
            if item["family"] == "mission":
                loop["can_do"] = context.content.for_admitted_plan(level=level, lesson_order=lesson_order,
                    source_sha=context.source_sha, task_ids=[item["item_id"]],
                    teaching_refs=teaching_refs, language=context.language)
    speak = weights.get("speaking", 0.0)
    while True:
        best = None  # (value per unit, -position, kind, item)
        for item in optional:
            if item["position"] in chosen or remaining < 1:
                continue
            value = (weights.get(item["skill"], 0.0) + (REVIEW_BONUS if item["review"] else 0.0))
            value *= REPEAT_DECAY ** used_skill.get(item["skill"], 0)
            key = (value, -item["position"])
            if best is None or key > best[0]:
                best = (key, "card", item)
        if (pictures < len(candidates) and remaining >= PICTURE_COST
                and (loop is None or loop["retrieval_ref"] and (pictures > 0 or inserts < slot_limit))):
            value = PICTURE_VALUE * speak * (PICTURE_DECAY ** pictures) / PICTURE_COST
            key = (value, -10**6)  # teng bo'lsa dars kartasi ustun
            if best is None or key > best[0]:
                best = (key, "picture", None)
        if best is None:
            break
        if best[1] == "picture":
            if pictures == 0:
                inserts += 1
            pictures += 1
            remaining -= PICTURE_COST
        else:
            item = best[2]
            chosen.add(item["position"])
            used_skill[item["skill"]] = used_skill.get(item["skill"], 0) + 1
            remaining -= 1

    omit = [
        {"section_no": item["section_no"], "card_no": item["card_no"]}
        for item in optional if item["position"] not in chosen
    ]
    deck = candidates[:pictures]
    if deck:
        random.Random(f"{seed}|{level}|{lesson_order}").shuffle(deck)
    if not omit and not deck and loop is None:
        return None
    plan: dict[str, Any] = {
        "version": PLAN_VERSION,
        "daily_minutes": int(minutes or DEFAULT_MINUTES),
        "omit": omit,
    }
    if deck:
        plan["picture_review"] = {"anchor": anchor, "words": deck}
    if loop is not None:
        loop["used_units"] = round(budget - protected - remaining, 4)
        loop["used_insert_slots"] = inserts
        if context.treatment and context.content is not None:
            from app.services.course_learning_loop_service import DELIVERY_VERSION
            loop["delivery_version"] = DELIVERY_VERSION
            loop["segment_starts"] = _study_segments(
                lesson, level, lesson_order, omit, effective_minutes, goal, goals)
        plan["learning_loop"] = loop
    return plan


# ----------------------------------------------------------------- writing ---

@lru_cache(maxsize=512)
def _strokes(char: str) -> dict | None:
    """The bundled strokes of one character, or None when we have none."""
    if len(char) != 1 or not "\u4e00" <= char <= "\u9fff":
        return None
    try:
        raw = json.loads((STROKES_ROOT / f"{ord(char)}.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    strokes, medians = raw.get("strokes"), raw.get("medians")
    if not isinstance(strokes, list) or not isinstance(medians, list) or len(strokes) != len(medians):
        return None
    return {"strokes": strokes, "medians": medians}


def writing_word(level: str, lesson_order: int, *, min_strokes: int = 0) -> dict | None:
    """The one new character of a part that is worth drawing, always the same."""
    parts = _level_parts(level)
    words = next((part[2] for part in parts if part[0] == int(lesson_order)), ())
    known = {char for part in parts if part[0] < int(lesson_order) for word in part[2] for char in word["zh"]}
    best = None  # ((met before, distance from a comfortable size, place in the part), word, char)
    place = 0
    for word in words:
        for char in word["zh"]:
            place += 1
            data = _strokes(char)
            count = len(data["strokes"]) if data else 0
            if count not in WRITING_STROKES or count < min_strokes:
                continue
            key = (char in known, abs(count - WRITING_COMFORT), place)
            if best is None or key < best[0]:
                best = (key, word, char)
    return {"char": best[2], **best[1]} if best else None


def typing_word(level: str, lesson_order: int, *, but: str = "") -> dict | None:
    """The new word of a part to type; `but` is the word that is drawn already."""
    if int(lesson_order) < WRITING_TYPE_FROM:
        return None
    words = [
        word for word in next((part[2] for part in _level_parts(level) if part[0] == int(lesson_order)), ())
        if len(word["zh"]) in WRITING_TYPE_CHARS and all(HANZI.fullmatch(char) for char in word["zh"])
    ]
    # Two characters or more are a word to look for in the keyboard's list.
    return min(words, key=lambda word: (word["zh"] == but, len(word["zh"]) < 2), default=None)


@lru_cache(maxsize=1024)
def _part_blocks(level: str, lesson_order: int) -> tuple[tuple[str, str], ...]:
    """The characters of a part's new words, each with its own syllable."""
    words = next((part[2] for part in _level_parts(level) if part[0] == int(lesson_order)), ())
    return tuple(dict.fromkeys(pair for word in words for pair in syllables(word["zh"], word["pinyin"]) or ()))


def listening_blocks(card: dict, *, level: str, lesson_order: int, seed: str) -> dict | None:
    """The phrase of a listening card as blocks to put in order, or None.

    The wrong blocks are characters the learner has met. None of them sounds
    like a block of the answer, not even in another tone: the ear could not
    tell them apart, and a tone changes in connected speech.
    """
    zh = str(card.get("audio_text") or "").strip()
    pinyin = str(card.get("pinyin") or "") or next(
        (word["pinyin"] for part in _level_parts(level) for word in part[2] if word["zh"] == zh), "")
    answer = syllables(zh, pinyin)
    if not answer or len(answer) not in BLOCKS_ANSWER:
        return None
    if len({syllable for _, syllable in answer}) < len(set(answer)):
        return None  # two characters that sound the same: the order cannot be heard
    sounds = {toneless(syllable) for _, syllable in answer}
    extra: list[tuple[str, str]] = []
    rng = random.Random(seed)
    for back in range(int(lesson_order), 0, -1):
        pool = list(_part_blocks(level, back))
        rng.shuffle(pool)
        for char, syllable in pool:
            if len(extra) < BLOCKS_EXTRA and toneless(syllable) not in sounds:
                sounds.add(toneless(syllable))
                extra.append((char, syllable))
        if len(extra) == BLOCKS_EXTRA:
            break
    if not extra:
        return None
    bank = [*answer, *extra]
    rng.shuffle(bank)
    if bank[:len(answer)] == answer:
        bank.reverse()
    return {
        "zh": zh, "pinyin": pinyin,
        "answer": [char for char, _ in answer],
        "blocks": [{"zh": char, "pinyin": syllable} for char, syllable in bank],
    }


def writing_cards(lesson: dict, plan: dict | None, *, level: str, lesson_order: int,
                  minutes: int, kinds: Iterable[str] = WRITING_KINDS) -> list[dict]:
    """The new cards of a part, each in the place of a card the plan kept.

    Up to two in which the learner writes: `trace` follows the strokes of a new
    character of this part; the second one takes turns from part to part between
    `recall`, the missing strokes of a character of an earlier part, and `type`,
    a new word on the phone's keyboard. With room for one, all three take turns.
    And one `blocks`: what a listening card says, put together from syllables.
    """
    kinds = frozenset(kinds)
    omitted = {(item["section_no"], item["card_no"]) for item in (plan or {}).get("omit") or []}
    slots, heard, shown = [], None, 0  # (place in the delivered lesson, section, card)
    for index, section in enumerate(lesson.get("sections") or [], start=1):
        if not isinstance(section, dict):
            continue
        number = int(section.get("section_no") or index)
        purpose = str(section.get("section_purpose") or "")
        for card_no, card in enumerate(section.get("cards") or [], start=1):
            if not isinstance(card, dict) or (number, card_no) in omitted:
                continue
            shown += 1
            if purpose not in TRIMMABLE_PURPOSES or _protected(card):
                continue
            if card.get("type") in WRITING_REPLACES:
                slots.append((shown, number, card_no))
            elif card.get("type") == "listening_choice" and "blocks" in kinds and heard is None:
                blocks = listening_blocks(card, level=level, lesson_order=lesson_order,
                                          seed=f"{level}:{lesson_order}:{number}:{card_no}")
                heard = blocks and {"mode": "blocks", "section_no": number, "card_no": card_no, **blocks}
    cards = [_written(mode, slot, word) for mode, slot, word in _written_places(
        slots, kinds, level=level, lesson_order=int(lesson_order), minutes=minutes)]
    return [*cards, heard] if heard else cards


def _written_places(slots: list[tuple[int, int, int]], kinds: frozenset, *, level: str,
                    lesson_order: int, minutes: int) -> list[tuple[str, tuple[int, int, int], dict]]:
    """Which of the written cards a part has: (mode, place, word)."""
    if not slots:
        return []
    fresh = writing_word(level, lesson_order)
    earlier = None
    for back in range(1, WRITING_LOOK_BACK + 1):
        earlier = writing_word(level, lesson_order - back, min_strokes=WRITING_RECALL_MIN_STROKES)
        if earlier and (fresh is None or earlier["char"] != fresh["char"]):
            break
        earlier = None
    first, last = slots[0], slots[-1]
    two = "trace" in kinds and fresh and minutes > min(UNITS_BY_MINUTES) and last[0] - first[0] > WRITING_GAP
    words = {
        "trace": fresh, "recall": earlier,
        "type": typing_word(level, lesson_order, but=fresh["zh"] if two else ""),
    }
    turns = [mode for mode in (("recall", "type") if two else ("recall", "trace", "type"))
             if mode in kinds and words[mode]]
    mode = turns[lesson_order % len(turns)] if turns else None
    if two:
        return [("trace", first, fresh), *([(mode, last, words[mode])] if mode else [])]
    return [(mode, first if mode == "trace" else last, words[mode])] if mode else []


def _written(mode: str, slot: tuple[int, int, int], word: dict) -> dict:
    card = {
        "mode": mode, "section_no": slot[1], "card_no": slot[2], "zh": word["zh"], "pinyin": word["pinyin"],
        "meaning": {key: str(value) for key, value in word["meaning"].items() if key in ("uz", "ru", "tj")},
    }
    if mode == "type":
        return card
    data = _strokes(word["char"])
    # `given`: how many strokes are already there when the card opens.
    return {**card, "char": word["char"], "given": len(data["strokes"]) // 2 if mode == "recall" else 0, **data}


def _with_writing(plan: dict | None, lesson: dict, settings_obj, *, user_id: int, level: str,
                  lesson_order: int, minutes: int) -> dict | None:
    """The plan with the new cards; the plan as it was on any doubt.

    A part with a Learning Loop plan keeps its measured composition.
    """
    if (plan or {}).get("learning_loop") is not None or not enabled_for(
            settings_obj, user_id, prefix="COURSE_WRITING_CARDS", salt="course-writing-cards"):
        return plan
    try:
        named = str(getattr(settings_obj, "COURSE_WRITING_CARDS_KINDS", "") or ",".join(WRITING_KINDS))
        cards = writing_cards(lesson, plan, level=level, lesson_order=lesson_order, minutes=minutes,
                              kinds=[kind.strip() for kind in named.split(",")])
    except Exception:  # noqa: BLE001 — yangi karta darsni yiqitmaydi
        logger.exception("Writing cards failed for %s/%s", level, lesson_order)
        return plan
    if not cards:
        return plan
    base = plan or {"version": PLAN_VERSION, "daily_minutes": int(minutes or DEFAULT_MINUTES), "omit": []}
    return {**base, "writing": {"version": WRITING_VERSION, "cards": cards}}


# ----------------------------------------------------------------- rollout ---

def rollout_bucket(user_id: int, salt: str = "course-lesson-plan") -> int:
    digest = hashlib.sha256(f"{salt}:{int(user_id)}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % 100


def enabled_for(settings_obj, user_id: int, *, prefix: str = "COURSE_LESSON_PLAN",
                salt: str = "course-lesson-plan") -> bool:
    if not bool(getattr(settings_obj, f"{prefix}_ENABLED", False)):
        return False
    allow = {
        part.strip()
        for part in str(getattr(settings_obj, f"{prefix}_ALLOWLIST", "") or "").split(",")
        if part.strip()
    }
    if str(int(user_id)) in allow:
        return True
    try:
        percent = int(getattr(settings_obj, f"{prefix}_ROLLOUT_PERCENT", 100))
    except (TypeError, ValueError):
        percent = 0
    return rollout_bucket(user_id, salt) < max(0, min(100, percent))


CARD_SHELL_VERSION = 2


def card_shell_fields(settings_obj, user_id: int, *, run: dict | None = None) -> dict:
    """Course map fields for the shared card look. Empty = the previous look.

    `run` is the learner's run of correct answers (`course_moments.run_view`);
    a client reports a lesson's run only when the map carries it.
    """
    if not enabled_for(settings_obj, user_id, prefix="COURSE_CARD_SHELL", salt="course-card-shell"):
        return {}
    return {"card_shell": CARD_SHELL_VERSION, **({"run": run} if run is not None else {})}


async def lesson_plan_for(session, settings_obj, *, user_id: int, level: str,
                          lesson_order: int, lesson: dict,
                          learning_loop: LearningLoopPlanContext | None = None) -> dict | None:
    """O'quvchi uchun reja. Har qanday xato -> None (asl dars)."""
    try:
        if not user_id or not enabled_for(settings_obj, int(user_id)):
            return None
        profile = (await session.execute(
            select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == int(user_id))
        )).scalar_one_or_none()
        goal = str(getattr(profile, "goal", "") or DEFAULT_GOAL)
        goals = read_onboarding_goals(getattr(profile, "goals_json", None), primary_goal=goal)
        minutes = int(getattr(profile, "daily_minutes", None) or DEFAULT_MINUTES)
        focus = getattr(profile, "preferred_focus", None)
        words = learned_picture_words(level, lesson_order, int(lesson.get("source_lesson") or 0))
        plan = build_lesson_plan(
            lesson, level=level, lesson_order=lesson_order, minutes=minutes,
            goal=goal, goals=goals, focus=focus, seed=str(int(user_id)),
            picture_words=words,
            learning_loop=learning_loop,
        )
        return _with_writing(plan, lesson, settings_obj, user_id=int(user_id), level=level,
                             lesson_order=lesson_order, minutes=minutes)
    except Exception:  # noqa: BLE001 — reja hech qachon darsni yiqitmaydi
        logger.exception("Lesson plan failed for user %s %s/%s", user_id, level, lesson_order)
        return None


def with_lesson_plan(lesson: dict, plan: dict | None) -> dict:
    """Reja bo'lsa darsning NUSXASIga qo'shadi; manba dict o'zgarmaydi."""
    if not plan:
        return lesson
    copy = dict(lesson)
    copy["lesson_plan"] = plan
    return copy
