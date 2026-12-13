"""Private source-bound Learning Loop material; presentation is answer-safe.

No permissions, progress, telemetry or UI styling live here. The planner and
authenticated adapters remain responsible for admission and commit boundaries.
"""
from __future__ import annotations

import hashlib
import re
import json
from pathlib import Path
import unicodedata
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

LOCALES = ("uz", "ru", "tj")
LEVELS = ("hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3")
Text = Annotated[str, Field(min_length=1, max_length=700)]
Reference = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_.:-]+$")]
# Reviewed source location of a scene (place only, never an answer-bearing
# state such as weather) and the canonical cast member who plays the partner.
Setting = Literal["classroom", "cafe", "restaurant", "library", "home", "street",
                  "shop", "office", "park", "sport", "travel"]
CAST = ("panda", "monkey", "crane", "rabbit", "dragon")
Partner = Literal["panda", "monkey", "crane", "rabbit", "dragon"]


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def content_digest(value) -> str:
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


class StrictContent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class LocalizedText(StrictContent):
    uz: Text
    ru: Text
    tj: Text

    @model_validator(mode="after")
    def normalized_copy(self):
        if any(not value.strip() or unicodedata.normalize("NFC", value) != value
               for value in (self.uz, self.ru, self.tj)):
            raise ValueError("learning copy must be nonblank NFC in every locale")
        return self

    def at(self, language):
        if language not in LOCALES:
            raise ValueError("unsupported learning content locale")
        return getattr(self, language)


class PresentedTurn(StrictContent):
    source_ref: Reference
    speaker: Literal["A", "B"]
    zh: Text
    pinyin: Text
    translation: Text


class ReceiptPresentation(StrictContent):
    family: Literal["scene", "mission"]
    scene_label: Text
    turns: list[PresentedTurn] = Field(min_length=1, max_length=6)
    target_turn_index: int = Field(ge=0, le=5)
    # Optional: receipts stored before staging keep validating unchanged.
    setting: Setting | None = None
    partner: Partner | None = None

    @model_validator(mode="after")
    def valid_pause(self):
        if self.target_turn_index == 0:
            # One private lexical model. No fabricated first speaker or scene.
            if (self.family != "mission" or len(self.turns) != 1
                    or not re.fullmatch(r"active_words\.(0|[1-9][0-9]{0,3})", self.turns[0].source_ref)):
                raise ValueError("invalid word mission")
            return self
        if self.target_turn_index >= len(self.turns) or len({turn.speaker for turn in self.turns}) != 2:
            raise ValueError("a source scene needs two roles and a real pause")
        return self

    def before_answer(self):
        # Mission framing lives in question.prompt. Its model stays private.
        # Scene prefix includes the pedagogy-required Hanzi/pinyin/meaning,
        # with neither the target nor any later answer-bearing turn.
        visible = self.turns[:self.target_turn_index] if self.family == "scene" else []
        staged = {key: value for key, value in (("setting", self.setting), ("partner", self.partner)) if value}
        return {"family": self.family, "scene_label": self.scene_label, **staged,
                "learner_speaker": self.turns[self.target_turn_index].speaker,
                "turns": [turn.model_dump(exclude={"source_ref"}) for turn in visible]}

    def after_answer(self):
        return {"model": self.turns[self.target_turn_index].model_dump(exclude={"source_ref"}),
                "continuation": [turn.model_dump(exclude={"source_ref"})
                                 for turn in self.turns[self.target_turn_index + 1:]]}


class CanDoMaterial(StrictContent):
    id: Reference
    statement: LocalizedText
    scene: LocalizedText
    task_ids: list[Reference] = Field(min_length=1, max_length=4)
    required_teaching_refs: list[Reference] = Field(min_length=1, max_length=24)
    response_mode: Literal["recognition_choice", "tiles"]
    rubric_version: Reference
    model: dict[str, Text]

    @model_validator(mode="after")
    def complete_model(self):
        if set(self.model) != {"zh", "pinyin", *LOCALES}:
            raise ValueError("complete original model and all locales required")
        return self


class PartLearningLoopContent(StrictContent):
    version: Literal[1]
    level: Literal["hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"]
    track: Literal["hsk20", "hsk30"]
    lesson_order: int = Field(ge=1, le=10000)
    source_sha: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    content_version: Literal["learning_loop_content_v1", "learning_loop_words_v1"]
    can_do: CanDoMaterial | None = None
    available_task_ids: list[Reference] = Field(default_factory=list, max_length=24)
    # Common measurement (4.1): word-meaning probes for both arms. Separate from
    # the treatment task list, so a probe can never be admitted as a scene/mission.
    probe_task_ids: list[Reference] = Field(default_factory=list, max_length=8)
    next_question: LocalizedText | None = None
    next_task_id: Reference | None = None
    next_source_sha: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None
    fallback_reason: Literal["unreviewed", "no_coherent_scene", "teaching_unavailable", "unsupported_task"] | None = None

    @model_validator(mode="after")
    def coherent(self):
        if self.track != ("hsk30" if self.level.startswith("nhsk") else "hsk20"):
            raise ValueError("track/level mismatch")
        if (self.can_do is None) != (self.fallback_reason is not None):
            raise ValueError("unavailable content needs an explicit fallback")
        if self.can_do is not None and not set(self.can_do.task_ids) <= set(self.available_task_ids):
            raise ValueError("a promise needs its actual mission task")
        if self.can_do is None and (self.available_task_ids or self.probe_task_ids):
            raise ValueError("unavailable content cannot advertise tasks")
        if set(self.probe_task_ids) & set(self.available_task_ids) or len(set(self.probe_task_ids)) != len(self.probe_task_ids):
            raise ValueError("a probe is not a treatment task")
        if self.next_question is not None and (not self.next_task_id or not self.next_source_sha):
            raise ValueError("a next question needs its target task and source")
        return self

    def for_admitted_plan(self, *, level, lesson_order, source_sha, task_ids, teaching_refs, language):
        """Projection only for the actual server-admitted task and teaching.

        An empty slot/changed course/source gives title fallback, not an
        ability claim. This is not an entitlement decision or a new API.
        """
        item = self.can_do
        if ((level, lesson_order, source_sha) != (self.level, self.lesson_order, self.source_sha)
                or item is None or not set(item.task_ids) & set(task_ids)
                or not set(item.required_teaching_refs) <= set(teaching_refs)):
            return None
        return {"id": item.id, "statement": item.statement.at(language),
                "scene": item.scene.at(language), "response_mode": item.response_mode,
                "rubric_version": item.rubric_version}

    def next_for_admitted_plan(self, *, next_content, task_ids, teaching_refs, language):
        if (not self.next_question or not self.next_task_id or next_content is None
                or next_content.level != self.level or next_content.lesson_order != self.lesson_order + 1
                or next_content.source_sha != self.next_source_sha
                or next_content.can_do is None or self.next_task_id not in next_content.can_do.task_ids
                or self.next_task_id not in task_ids):
            return None
        admitted = next_content.for_admitted_plan(level=next_content.level,
            lesson_order=next_content.lesson_order, source_sha=next_content.source_sha,
            task_ids=task_ids, teaching_refs=teaching_refs, language=language)
        return self.next_question.at(language) if admitted else None


WORD_REVIEW_PATH = "localization/lessons/learning_loop_words.json"


def review_fingerprints(root, *, words=False):
    catalog = (root / "localization/lessons/learning_loop_objectives.json").read_bytes()
    if words:
        catalog += b"\0" + (root / WORD_REVIEW_PATH).read_bytes()
    return (hashlib.sha256(catalog).hexdigest(),
            hashlib.sha256((root / "localization/lessons/nhsk2_grammar_uz_ru_tj.tsv").read_bytes()).hexdigest())


def load_part_content(*, level, lesson_order, root=None):
    root = root or Path(__file__).resolve().parents[2]
    if level not in LEVELS or type(lesson_order) is not int or lesson_order < 1:
        return None
    path = root / f"app/course_content/learning_loop/{level}/lesson_{lesson_order}_sidecar.json"
    if not path.is_file():
        return None
    if path.stat().st_size > 65536:
        raise ValueError("learning-loop sidecar too large")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if set(raw) != {"content", "digest", "review_sha", "p3_sha"}:
        raise ValueError("invalid learning-loop sidecar envelope")
    words = raw["content"].get("content_version") == "learning_loop_words_v1"
    if (raw["review_sha"], raw["p3_sha"]) != review_fingerprints(root, words=words):
        return None
    if raw["digest"] != content_digest(raw["content"]):
        raise ValueError("learning-loop content digest changed")
    value = PartLearningLoopContent.model_validate(raw["content"])
    source = root / f"app/static/course_v3_data/{level}/lesson_{lesson_order:02d}.json"
    if ((value.level, value.lesson_order) != (level, lesson_order) or not source.is_file()
            or hashlib.sha256(source.read_bytes()).hexdigest() != value.source_sha):
        return None
    return value
