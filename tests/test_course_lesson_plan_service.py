"""UIUX-008: dars uzunligi rejasi va rasmli talaffuz kartochkalari.

Server darsni o'zgartirmaydi — faqat `lesson_plan` qo'shadi. Bu testlar
quyidagilarni qotiradi:

* uzunlik onboarding daqiqasi va maqsadga moslashadi;
* qisqartirishda yangi so'z, grammatika, dialog, N1 va exit-ticket qoladi;
* qolgan mashqlar maqsad/fokusga mos keladi;
* rasmli kartaga faqat O'RGANILGAN va aniq rasmi bor so'z kiradi;
* flag OFF bo'lsa javob baytma-bayt eski.
"""

import copy
import json
import unittest
from dataclasses import replace
from uuid import UUID
from collections import Counter
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.services import course_lesson_plan_service as plan_service
from app.services.course_lesson_plan_service import (
    EXIT_PURPOSES,
    MAX_PICTURES,
    PICTURE_CAP_BY_MINUTES,
    TRIMMABLE_PURPOSES,
    budget_units,
    build_lesson_plan,
    card_shell_fields,
    enabled_for,
    learned_picture_words,
    WRITING_REPLACES,
    WRITING_STROKES,
    lesson_plan_for,
    rollout_bucket,
    skill_weights,
    with_lesson_plan,
    writing_cards,
    writing_word,
)
from app.services.course_v3_parts import total_parts
from app.services.pinyin_syllables import characters, toneless


def _card(card_type, **extra):
    return {"type": card_type, **extra}


def _lesson():
    """Kichik, lekin real tuzilmali qism: 6 himoyalangan + 10 ixtiyoriy karta."""
    return {
        "source_lesson": 3,
        "sections": [
            {"section_no": 1, "section_purpose": "intro", "cards": [
                _card("word_intro"), _card("word_intro"),
            ]},
            {"section_no": 2, "section_purpose": "grammar", "cards": [
                _card("grammar_rule"), _card("sentence_builder"),
            ]},
            {"section_no": 3, "section_purpose": "practice", "cards": [
                _card("pronunciation"),
                _card("listening_choice"),
                _card("sentence_builder"),
                _card("translation_choice"),
                _card("pronunciation"),
                _card("gap_fill"),
                _card("meaning_guess", objective_id="obj-1"),  # N1: himoyalangan
            ]},
            {"section_no": 4, "section_purpose": "retention_review", "cards": [
                _card("listening_choice"),
                _card("hanzi_choice"),
                _card("reverse_builder"),
                _card("pronunciation"),
            ]},
            {"section_no": 5, "section_purpose": "learning_exit_check", "cards": [
                _card("meaning_guess"),
            ]},
        ],
        "exit_ticket": {"cards": [_card("quick_quiz")]},
    }


def _words(count):
    return [
        {"zh": f"字{i}", "pinyin": f"zi{i}", "meaning": {"uz": f"s{i}"}, "image": chr(0x1F400 + i)}
        for i in range(count)
    ]


def _cards_by_ref(lesson):
    out = {}
    for index, section in enumerate(lesson["sections"], start=1):
        number = int(section.get("section_no") or index)
        for card_no, card in enumerate(section.get("cards") or [], start=1):
            out[(number, card_no)] = (section.get("section_purpose"), card)
    return out


def _kept_types(lesson, plan):
    omitted = {(o["section_no"], o["card_no"]) for o in (plan or {}).get("omit", [])}
    return [
        card["type"]
        for ref, (purpose, card) in _cards_by_ref(lesson).items()
        if purpose in TRIMMABLE_PURPOSES and ref not in omitted
    ]


class LessonLengthBudgetTests(unittest.TestCase):
    def test_budget_follows_the_onboarding_minutes(self):
        values = [budget_units(m, "work_china", ()) for m in (5, 10, 15, 20, 30)]
        self.assertEqual(values, sorted(values))
        self.assertLess(values[0], values[-1])

    def test_goal_shifts_the_length_too(self):
        self.assertGreater(budget_units(10, "hsk_exam", ()), budget_units(10, "travel", ()))
        self.assertGreater(
            budget_units(10, "study_china", ()), budget_units(10, "daily_communication", ())
        )

    def test_unknown_minutes_fall_back_to_ten(self):
        self.assertEqual(budget_units(7, "work_china", ()), budget_units(10, "work_china", ()))
        self.assertEqual(budget_units(0, "work_china", ()), budget_units(10, "work_china", ()))

    def test_secondary_goals_mix_like_the_daily_plan(self):
        mixed = budget_units(10, "hsk_exam", ("hsk_exam", "travel"))
        self.assertLess(mixed, budget_units(10, "hsk_exam", ()))
        self.assertGreater(mixed, budget_units(10, "travel", ()))

    def test_focus_raises_its_skill(self):
        base = skill_weights("hsk_exam", (), None)
        focused = skill_weights("hsk_exam", (), "speaking")
        self.assertGreater(focused["speaking"], base["speaking"])
        self.assertEqual(focused["grammar"], base["grammar"])


class LessonPlanTrimTests(unittest.TestCase):
    def _plan(self, minutes, goal, **kwargs):
        return build_lesson_plan(
            _lesson(), level="hsk1", lesson_order=8, minutes=minutes, goal=goal,
            seed="42", **kwargs,
        )

    def test_short_day_trims_only_extra_practice(self):
        lesson = _lesson()
        plan = self._plan(5, "travel")
        self.assertIsNotNone(plan)
        self.assertTrue(plan["omit"])
        refs = _cards_by_ref(lesson)
        for item in plan["omit"]:
            purpose, card = refs[(item["section_no"], item["card_no"])]
            self.assertIn(purpose, TRIMMABLE_PURPOSES)
            self.assertNotIn("objective_id", card)

    def test_grammar_dialog_exit_and_n1_cards_are_never_omitted(self):
        plan = self._plan(5, "travel")
        omitted = {(o["section_no"], o["card_no"]) for o in plan["omit"]}
        self.assertNotIn((2, 2), omitted)  # grammar bo'limidagi builder
        self.assertNotIn((3, 7), omitted)  # objective_id
        self.assertNotIn((5, 1), omitted)  # exit check
        self.assertFalse({ref for ref in omitted if ref[0] in (1, 2, 5)})

    def test_longer_day_keeps_more_cards(self):
        short = self._plan(5, "work_china")
        long = self._plan(30, "work_china")
        self.assertGreater(len(short["omit"]), len((long or {}).get("omit", [])))

    def _omitted_types(self, plan):
        refs = _cards_by_ref(_lesson())
        return [refs[(o["section_no"], o["card_no"])][1]["type"] for o in (plan or {}).get("omit", [])]

    def test_kept_cards_match_the_learner_goal(self):
        grammar = {"sentence_builder", "gap_fill", "reverse_builder"}
        talk = self._omitted_types(self._plan(5, "daily_communication"))
        exam = self._omitted_types(self._plan(5, "hsk_exam"))
        # So'zlashuv maqsadi grammatika mashqlarini birinchi bo'lib qisqartiradi,
        # imtihon maqsadi esa gapirish takrorini.
        self.assertGreaterEqual(sum(t in grammar for t in talk), 2)
        self.assertEqual(sum(t in grammar for t in exam), 0)
        self.assertEqual(set(exam), {"pronunciation"})

    def test_focus_keeps_more_of_that_skill(self):
        plain = self._omitted_types(self._plan(5, "daily_communication"))
        focused = self._omitted_types(self._plan(5, "daily_communication", focus="speaking"))
        self.assertIn("pronunciation", plain)
        self.assertNotIn("pronunciation", focused)

    def test_kept_practice_fits_the_budget(self):
        lesson = _lesson()
        for minutes in (5, 10, 15, 20, 30):
            for goal in plan_service.GOAL_UNIT_SHIFT:
                plan = build_lesson_plan(
                    lesson, level="hsk1", lesson_order=8, minutes=minutes, goal=goal,
                    picture_words=_words(10),
                )
                total = len(_cards_by_ref(lesson)) + 1  # + exit ticket
                kept = total - len((plan or {}).get("omit", []))
                pictures = len(((plan or {}).get("picture_review") or {}).get("words", []))
                used = kept + 0.5 * pictures
                self.assertLessEqual(used, max(budget_units(minutes, goal, ()), 7) + 0.5)

    def test_long_day_with_nothing_to_trim_returns_no_plan(self):
        self.assertIsNone(self._plan(30, "hsk_exam"))

    def test_plan_is_deterministic(self):
        first = self._plan(15, "travel", picture_words=_words(10))
        second = self._plan(15, "travel", picture_words=_words(10))
        self.assertEqual(first, second)

    def test_source_lesson_is_not_mutated(self):
        lesson = _lesson()
        before = copy.deepcopy(lesson)
        build_lesson_plan(lesson, level="hsk1", lesson_order=8, minutes=5, goal="travel",
                          picture_words=_words(6))
        self.assertEqual(before, lesson)


class LearningLoopPlanTests(unittest.TestCase):
    def context(self, seed=1, **changes):
        from app.services.course_learning_loop_content import PartLearningLoopContent
        local = {lang: "Synthetic fixture" for lang in ("uz", "ru", "tj")}
        refs = [f"lesson:hsk1:8:section:{sn}:card:{cn}" for (sn, cn), (_, card) in _cards_by_ref(_lesson()).items()
                if sn not in (3, 4) or plan_service._protected(card)]
        content = PartLearningLoopContent.model_validate(dict(version=1, level="hsk1", track="hsk20",
            lesson_order=8, source_sha="a"*64, content_version="learning_loop_content_v1",
            available_task_ids=["loop.fixture.scene", "loop.fixture.mission"],
            probe_task_ids=["loop.fixture.probe.2", "loop.fixture.probe.5", "loop.fixture.probe.7"], can_do=dict(
                id="loop.fixture", statement=local, scene=local, task_ids=["loop.fixture.mission"],
                required_teaching_refs=refs, response_mode="tiles", rubric_version="source_response_v1",
                model={"zh": "我在学校工作。", "pinyin": "Wǒ zài xuéxiào gōngzuò.", **local})))
        context = plan_service.LearningLoopPlanContext(receipt_id=str(UUID(int=seed)), content=content,
            source_sha="a"*64, admissible_task_ids=frozenset(content.available_task_ids), authorized=True)
        return replace(context, **changes)

    def plan(self, context, minutes=5, goal="travel", lesson=None, **changes):
        return build_lesson_plan(lesson or _lesson(), level="hsk1", lesson_order=8, minutes=minutes,
            goal=goal, picture_words=_words(10), learning_loop=context, **changes)

    PROBE = plan_service.PlannedProbe("loop.fixture.probe.2", "probe_immediate", "hsk1", 8)

    def probe_context(self, treatment=True, probe=None):
        probe = probe or self.PROBE
        reserved = dict(reserved_units=1, reserved_slots=1, retrieval_reserved=True, retrieval_ref=probe.ref, probe=probe)
        if treatment:
            return self.context(**reserved)
        return plan_service.LearningLoopPlanContext(receipt_id=str(UUID(int=7)), content=None,
            source_sha=plan_service.NO_CONTENT_SHA, authorized=True, treatment=False, **reserved)

    def test_common_probe_takes_the_only_short_slot_equally_in_both_arms(self):
        source = _lesson(); before = copy.deepcopy(source)
        treatment = self.plan(self.probe_context(), lesson=source)
        control = self.plan(self.probe_context(treatment=False), lesson=source)
        for plan in (treatment, control):
            loop = plan["learning_loop"]
            # Identity and place only; the last protected teaching card, before exit checks.
            self.assertEqual(loop["probe"], {"item_id": "loop.fixture.probe.2", "purpose": "probe_immediate",
                "level": "hsk1", "lesson_order": 8, "ref": "probe:loop.fixture.probe.2",
                "policy": plan_service.PROBE_POLICY, "anchor": {"after_ref": "lesson:hsk1:8:section:3:card:7"}})
            for private in ("options", "answer", "prompt", "pinyin", "translation", "key"):
                self.assertNotIn(private, json.dumps(loop))
            # The probe is the slot: no scene, mission, promise or picture deck is appended.
            self.assertEqual(loop["items"], [])
            self.assertEqual((loop["reserved_slots"], loop["used_insert_slots"]), (1, 1))
            self.assertNotIn("can_do", loop)
            self.assertNotIn("picture_review", plan)
            omitted = {(x["section_no"], x["card_no"]) for x in plan["omit"]}
            kept = sum(1 for (sn, cn), (_, card) in _cards_by_ref(source).items()
                if sn in (3, 4) and not plan_service._protected(card) and (sn, cn) not in omitted)
            self.assertLessEqual(7 + kept + loop["reserved_units"], budget_units(5, "travel", ()))
            for ref, (_, card) in _cards_by_ref(source).items():
                if ref[0] not in (3, 4) or plan_service._protected(card):
                    self.assertNotIn(ref, omitted)
        # Equal burden and timing: the same cards, the same probe, the same place.
        self.assertEqual(treatment["omit"], control["omit"])
        self.assertEqual(treatment["learning_loop"]["non_delivery"], "reserved_slots")
        self.assertIsNone(control["learning_loop"]["non_delivery"])
        self.assertEqual(source, before)

    def test_long_session_puts_the_treatment_after_the_probe_and_control_gets_only_the_probe(self):
        treatment = self.plan(self.probe_context(), minutes=20)["learning_loop"]
        control = self.plan(self.probe_context(treatment=False), minutes=20)["learning_loop"]
        self.assertEqual(treatment["probe"], control["probe"])
        self.assertEqual(len(treatment["items"]), 1)
        self.assertEqual(treatment["anchor"], {"after_ref": "probe:loop.fixture.probe.2"})
        self.assertEqual(treatment["used_insert_slots"], 2)
        self.assertEqual(control["items"], [])
        self.assertNotIn("anchor", control)
        self.assertNotIn("can_do", control)

    def test_control_without_an_admitted_probe_keeps_the_exact_base_plan(self):
        full = _lesson(); full["sections"][0]["cards"] += [_card("word_intro") for _ in range(20)]
        self.assertEqual(self.plan(self.probe_context(treatment=False), lesson=full), self.plan(None, lesson=full))
        loop = self.plan(self.probe_context(), lesson=full)["learning_loop"]
        self.assertEqual((loop["probe_non_delivery"], loop["non_delivery"]), ("no_budget", "reservation_budget"))
        self.assertNotIn("probe", loop)
        # No protected teaching card to follow: no probe, base composition for control.
        bare = _lesson(); bare["sections"] = bare["sections"][2:]
        bare["sections"][0]["cards"] = bare["sections"][0]["cards"][:-1]
        self.assertEqual(self.plan(self.probe_context(treatment=False), lesson=bare), self.plan(None, lesson=bare))
        only_probe = replace(self.probe_context(), content=None, admissible_task_ids=frozenset())
        loop = self.plan(only_probe, lesson=bare)["learning_loop"]
        self.assertEqual(loop["probe_non_delivery"], "no_anchor")
        self.assertNotIn("probe", loop)

    def test_probe_context_must_match_its_reservation_part_and_material(self):
        base = self.plan(None)
        control = self.probe_context(treatment=False)
        for context in (
            replace(self.probe_context(), retrieval_ref="probe:other"),
            self.probe_context(probe=plan_service.PlannedProbe("loop.fixture.probe.9", "probe_immediate", "hsk1", 8)),
            self.probe_context(probe=plan_service.PlannedProbe("loop.fixture.probe.2", "probe_immediate", "hsk1", 9)),
            self.probe_context(probe=plan_service.PlannedProbe("../probe.2", "probe_immediate", "hsk1", 8)),
            self.probe_context(probe=plan_service.PlannedProbe("loop.fixture.probe.2", "formative", "hsk1", 8)),
            replace(self.probe_context(), treatment="yes"),
            replace(self.probe_context(), reserved_units=0.5),
            replace(control, admissible_task_ids=frozenset({"loop.fixture.scene"})),
            replace(control, content=self.context().content),
            replace(control, weak_modes=frozenset({"tiles"})),
            replace(control, probe=None, retrieval_ref="probe:anything"),
        ):
            with self.subTest(context=context):
                self.assertEqual(self.plan(context), base)
        # A delayed probe names its own earlier part and may follow any part.
        delayed = plan_service.PlannedProbe("hsk1.other_part.v1.probe.4", "probe_delayed", "hsk1", 3)
        for treatment in (True, False):
            probe = self.plan(self.probe_context(treatment, probe=delayed))["learning_loop"]["probe"]
            self.assertEqual((probe["purpose"], probe["lesson_order"]), ("probe_delayed", 3))

    def test_absent_unauthorized_or_changed_context_keeps_the_exact_base_plan(self):
        base = self.plan(None)
        for context in (self.context(authorized=False), self.context(source_sha="b"*64),
                        self.context(receipt_id="not-a-receipt"), self.context(reserved_units=float("nan")),
                        self.context(admissible_task_ids=frozenset({"unknown.mission"})),
                        self.context(retrieval_reserved=True, reserved_units=1, reserved_slots=1)):
            self.assertEqual(self.plan(context), base)
        changed = copy.deepcopy(_lesson()); changed["sections"][0]["cards"].pop()
        self.assertEqual(self.plan(self.context(), lesson=changed), self.plan(None, lesson=changed))

    def test_short_treatment_keeps_retrieval_and_source_refs_before_novelty(self):
        source = _lesson(); before = copy.deepcopy(source)
        plan = self.plan(self.context(), lesson=source)
        loop = plan["learning_loop"]
        self.assertEqual(len(loop["items"]), 1)
        self.assertEqual(loop["used_insert_slots"], 1)
        self.assertEqual(loop["anchor"]["after_ref"], loop["retrieval_ref"])
        sn, cn = map(int, loop["retrieval_ref"].split(":section:")[1].split(":card:"))
        self.assertEqual(sn, 4)
        omitted = {(x["section_no"], x["card_no"]) for x in plan["omit"]}
        self.assertNotIn((sn, cn), omitted)
        self.assertNotIn("picture_review", plan)
        self.assertEqual(source, before)
        self.assertLessEqual(loop["used_units"], budget_units(5, "travel", ()) - 7)
        for ref, (_, card) in _cards_by_ref(source).items():
            if ref[0] not in (3, 4) or plan_service._protected(card):
                self.assertNotIn(ref, omitted)

    def test_common_probe_uses_the_only_slot_without_appending_mission_or_pictures(self):
        context = self.context(reserved_slots=1, reserved_units=1, retrieval_reserved=True,
                               retrieval_ref="probe:" + str(UUID(int=42)))
        plan = self.plan(context)
        self.assertEqual(plan["learning_loop"]["items"], [])
        self.assertEqual(plan["learning_loop"]["non_delivery"], "reserved_slots")
        self.assertNotIn("can_do", plan["learning_loop"])
        self.assertNotIn("picture_review", plan)

    def test_long_plan_counts_reservations_pictures_and_tasks_under_one_budget(self):
        for slots in (0, 1, 2):
            context = self.context(reserved_slots=slots, reserved_units=slots+0.5,
                retrieval_reserved=bool(slots), retrieval_ref="probe:fixture" if slots else None)
            plan = self.plan(context, minutes=20)
            loop = plan["learning_loop"]
            self.assertLessEqual(loop["used_insert_slots"], 2)
            pictures = len(plan.get("picture_review", {}).get("words", []))
            optional_kept = sum(1 for (sn, cn), (_, card) in _cards_by_ref(_lesson()).items()
                if sn in (3, 4) and not plan_service._protected(card)
                and {"section_no": sn, "card_no": cn} not in plan["omit"])
            actual = 7 + optional_kept + pictures * plan_service.PICTURE_COST + len(loop["items"]) + loop["reserved_units"]
            self.assertLessEqual(actual, budget_units(20, "travel", ()))

    def test_no_retrieval_or_protected_capacity_has_no_task_or_ability_claim(self):
        no_review = _lesson(); no_review["sections"][3]["cards"] = []
        plan = self.plan(self.context(), lesson=no_review)
        self.assertEqual(plan["learning_loop"]["non_delivery"], "no_retrieval")
        self.assertFalse(plan["learning_loop"]["items"])
        self.assertNotIn("can_do", plan["learning_loop"])
        self.assertNotIn("picture_review", plan)
        full = _lesson(); full["sections"][0]["cards"] += [_card("word_intro") for _ in range(20)]
        plan = self.plan(self.context(), lesson=full)
        self.assertFalse(plan["learning_loop"]["items"])
        self.assertNotIn("can_do", plan["learning_loop"])

    def test_receipt_seed_has_cold_start_mix_and_history_is_not_an_always_first_rule(self):
        def families(**changes):
            return Counter(self.plan(self.context(seed=n, **changes))["learning_loop"]["items"][0]["family"]
                           for n in range(1, 81))
        cold = families()
        self.assertEqual(set(cold), {"scene", "mission"})
        self.assertGreater(families(shown_families=("mission",)*24)["scene"], cold["scene"])
        self.assertGreater(families(weak_modes=frozenset({"tiles"}))["mission"], cold["mission"])
        self.assertEqual(families(weak_modes=frozenset({"listening_choice"})), cold)
        context = self.context()
        self.assertEqual(self.plan(context), self.plan(context))

    def test_only_admitted_mission_fulfils_can_do_without_disclosing_the_model(self):
        for family in ("scene", "mission"):
            context = self.context(admissible_task_ids=frozenset({"loop.fixture."+family}))
            loop = self.plan(context)["learning_loop"]
            self.assertEqual(loop["items"][0]["family"], family)
            self.assertEqual("can_do" in loop, family == "mission")
            for private in ("model", "answer_index", "answer_tokens", "我在学校工作", "Wǒ zài"):
                self.assertNotIn(private, json.dumps(loop, ensure_ascii=False))

    def test_all_746_real_parts_keep_core_refs_and_budget_when_loop_is_requested(self):
        import hashlib
        from app.services.course_learning_loop_content import LEVELS, load_part_content
        checked = offered = 0
        for level in LEVELS:
            for path in sorted((plan_service.COURSE_V3_DATA_ROOT / level).glob("lesson_*.json")):
                raw = path.read_bytes(); lesson = json.loads(raw); order = lesson["lesson_id"]
                content = load_part_content(level=level, lesson_order=order)
                for minutes, goal in ((5, "travel"), (20, "hsk_exam")):
                    context = plan_service.LearningLoopPlanContext(receipt_id=str(UUID(int=order)),
                        content=content, source_sha=hashlib.sha256(raw).hexdigest(),
                        admissible_task_ids=frozenset(content.available_task_ids), authorized=True)
                    plan = build_lesson_plan(lesson, level=level, lesson_order=order, minutes=minutes,
                        goal=goal, learning_loop=context,
                        picture_words=learned_picture_words(level, order, lesson["source_lesson"]))
                    loop = plan["learning_loop"]
                    omitted = {(x["section_no"], x["card_no"]) for x in plan["omit"]}
                    protected = len(lesson.get("exit_ticket", {}).get("cards", []))
                    for si, section in enumerate(lesson["sections"], 1):
                        for ci, card in enumerate(section["cards"], 1):
                            ref = (section.get("section_no", si), ci)
                            optional = (section.get("section_purpose") in TRIMMABLE_PURPOSES
                                and card.get("type") in plan_service.CARD_SKILL and not plan_service._protected(card))
                            if not optional:
                                protected += 1
                                self.assertNotIn(ref, omitted)
                    self.assertLessEqual(loop["used_insert_slots"], 1 if minutes==5 else 2)
                    if loop["items"]:
                        offered += 1
                        self.assertTrue(loop["retrieval_ref"])
                        self.assertLessEqual(protected+loop["used_units"], budget_units(minutes, goal, ()))
                    self.assertEqual(path.read_bytes(), raw)
                checked += 1
        self.assertEqual(checked, 746)
        self.assertGreater(offered, 0)

    def test_treatment_pacing_preserves_all_746_required_sequences_at_every_goal_and_time(self):
        from app.services.course_learning_loop_content import LEVELS, load_part_content
        from app.services.course_learning_loop_service import DELIVERY_VERSION
        checked = 0
        for level in LEVELS:
            for order in range(1, total_parts(level) + 1):
                lesson = json.loads((plan_service.COURSE_V3_DATA_ROOT / level / f"lesson_{order:02}.json").read_bytes())
                content = load_part_content(level=level, lesson_order=order)
                ctx = plan_service.LearningLoopPlanContext(receipt_id=str(UUID(int=order)),
                    content=content, source_sha=content.source_sha, authorized=True,
                    admissible_task_ids=frozenset(content.available_task_ids))
                required = content.can_do.required_teaching_refs
                offerable = False
                for goal in plan_service.GOAL_UNIT_SHIFT:
                    sizes = {}
                    for minutes in plan_service.UNITS_BY_MINUTES:
                        plan = build_lesson_plan(lesson, level=level, lesson_order=order, minutes=minutes,
                            goal=goal, learning_loop=ctx)
                        loop = plan["learning_loop"]
                        self.assertEqual(loop["delivery_version"], DELIVERY_VERSION)
                        offerable |= bool(loop["items"])
                        omitted = {(o["section_no"], o["card_no"]) for o in plan["omit"]}
                        refs = [f"lesson:{level}:{order}:section:{sn}:card:{cn}"
                            for sn, cn in _cards_by_ref(lesson) if (sn, cn) not in omitted]
                        offsets = [0] + [refs.index(r) for r in loop["segment_starts"]] + [len(refs)]
                        self.assertEqual(offsets, sorted(set(offsets)))
                        groups = [refs[a:b] for a, b in zip(offsets, offsets[1:])]
                        self.assertEqual([r for group in groups for r in group if r in required], required)
                        sizes[minutes] = len(groups)
                        if loop["items"]:
                            self.assertIn(loop["retrieval_ref"], refs)
                            self.assertIn(loop["anchor"]["after_ref"], refs)
                    self.assertGreater(sizes[5], sizes[20], (level, order, goal))
                self.assertTrue(offerable, (level, order))
                checked += 1
        self.assertEqual(checked, 746)

    def test_real_probe_parts_place_one_equal_probe_after_teaching_in_both_arms(self):
        import hashlib
        from app.services.course_learning_loop_content import LEVELS, load_part_content
        probed = fit = unfit = 0
        for level in LEVELS:
            for path in sorted((plan_service.COURSE_V3_DATA_ROOT / level).glob("lesson_*.json")):
                raw = path.read_bytes(); lesson = json.loads(raw); order = lesson["lesson_id"]
                content = load_part_content(level=level, lesson_order=order)
                if content is None or len(content.probe_task_ids) < 3:
                    continue
                probe = plan_service.PlannedProbe(content.probe_task_ids[0], "probe_immediate", level, order)
                reserved = dict(reserved_units=1, reserved_slots=1, retrieval_reserved=True,
                                retrieval_ref=probe.ref, probe=probe)
                arms = {
                    "treatment": plan_service.LearningLoopPlanContext(receipt_id=str(UUID(int=order)),
                        content=content, source_sha=hashlib.sha256(raw).hexdigest(),
                        admissible_task_ids=frozenset(content.available_task_ids), authorized=True, **reserved),
                    "control": plan_service.LearningLoopPlanContext(receipt_id=str(UUID(int=order)), content=None,
                        source_sha=plan_service.NO_CONTENT_SHA, authorized=True, treatment=False, **reserved),
                }
                words = learned_picture_words(level, order, lesson["source_lesson"])
                for minutes in (5, 20):
                    plans = {arm: build_lesson_plan(lesson, level=level, lesson_order=order, minutes=minutes,
                        goal="travel", learning_loop=context, picture_words=words) for arm, context in arms.items()}
                    if "probe" not in plans["treatment"]["learning_loop"]:
                        # Protected teaching fills the budget: nothing is appended
                        # in either arm, and control keeps its exact base plan.
                        unfit += 1
                        self.assertEqual(plans["treatment"]["learning_loop"]["probe_non_delivery"], "no_budget")
                        self.assertEqual(plans["treatment"]["learning_loop"]["items"], [])
                        self.assertEqual(plans["control"], build_lesson_plan(lesson, level=level, lesson_order=order,
                            minutes=minutes, goal="travel", picture_words=words))
                        continue
                    fit += 1
                    for arm, plan in plans.items():
                        loop = plan["learning_loop"]
                        with self.subTest(level=level, order=order, minutes=minutes, arm=arm):
                            self.assertEqual(loop["probe"]["item_id"], probe.item_id)
                            sn, cn = map(int, loop["probe"]["anchor"]["after_ref"].split(":section:")[1].split(":card:"))
                            section = next(x for i, x in enumerate(lesson["sections"], 1) if x.get("section_no", i) == sn)
                            self.assertNotIn(section.get("section_purpose"), plan_service.EXIT_PURPOSES)
                            self.assertNotIn({"section_no": sn, "card_no": cn}, plan["omit"])
                            self.assertLessEqual(loop["used_insert_slots"], 1 if minutes == 5 else 2)
                            if minutes == 5:
                                self.assertEqual(loop["items"], [])
                    if minutes == 5:
                        self.assertEqual(plans["treatment"]["omit"], plans["control"]["omit"])
                        self.assertEqual(plans["treatment"]["learning_loop"]["probe"], plans["control"]["learning_loop"]["probe"])
                probed += 1
        self.assertGreaterEqual(probed, 200)
        # 2026-12-07: 337 of 420 part/minute plans place the probe; the other 83
        # (short sessions whose protected teaching fills the budget) record no_budget.
        self.assertGreater(fit, 0)
        self.assertGreater(unfit, 0)


class LearningLoopHistoryOffTests(unittest.IsolatedAsyncioTestCase):
    async def test_off_does_not_read_history(self):
        session = AsyncMock()
        result = await plan_service.learning_loop_plan_context(session, user_id=1,
            receipt_id=str(UUID(int=1)), content=None, source_sha="a"*64,
            admissible_task_ids=(), authorized=False)
        self.assertIsNone(result)
        session.execute.assert_not_awaited()


class PictureDeckTests(unittest.TestCase):
    def test_deck_respects_the_minutes_cap_and_ten_card_limit(self):
        for minutes, cap in PICTURE_CAP_BY_MINUTES.items():
            plan = build_lesson_plan(
                _lesson(), level="hsk1", lesson_order=8, minutes=minutes,
                goal="daily_communication", picture_words=_words(12),
            )
            words = ((plan or {}).get("picture_review") or {}).get("words", [])
            self.assertLessEqual(len(words), min(cap, MAX_PICTURES))
            self.assertEqual(len({w["zh"] for w in words}), len(words))

    def test_speaking_learners_get_pictures(self):
        plan = build_lesson_plan(
            _lesson(), level="hsk1", lesson_order=8, minutes=20,
            goal="daily_communication", picture_words=_words(10),
        )
        self.assertGreaterEqual(len(plan["picture_review"]["words"]), 4)

    def test_deck_uses_only_given_words(self):
        given = _words(8)
        plan = build_lesson_plan(
            _lesson(), level="hsk1", lesson_order=8, minutes=30,
            goal="travel", picture_words=given,
        )
        self.assertTrue(set(w["zh"] for w in plan["picture_review"]["words"]) <= {w["zh"] for w in given})

    def test_anchor_is_before_retention_review(self):
        plan = build_lesson_plan(
            _lesson(), level="hsk1", lesson_order=8, minutes=20,
            goal="travel", picture_words=_words(6),
        )
        self.assertEqual(plan["picture_review"]["anchor"], {"section_no": 4, "position": "start"})

    def test_anchor_without_review_is_the_last_regular_section(self):
        lesson = _lesson()
        lesson["sections"] = [s for s in lesson["sections"] if s["section_purpose"] != "retention_review"]
        plan = build_lesson_plan(
            lesson, level="hsk1", lesson_order=8, minutes=20,
            goal="travel", picture_words=_words(6),
        )
        self.assertEqual(plan["picture_review"]["anchor"], {"section_no": 3, "position": "end"})

    def test_no_words_means_no_deck(self):
        plan = build_lesson_plan(
            _lesson(), level="hsk1", lesson_order=8, minutes=5, goal="travel", picture_words=[],
        )
        self.assertNotIn("picture_review", plan)


class LearnedPictureWordsTests(unittest.TestCase):
    """Real kurs ma'lumotlari: faqat o'rganilgan, rasmi aniq so'zlar."""

    @staticmethod
    def _active(level, order):
        lesson = json.loads(
            (plan_service.COURSE_V3_DATA_ROOT / level / f"lesson_{order:02d}.json").read_text("utf-8")
        )
        return lesson, {w["zh"] for w in lesson.get("active_words") or []}

    def test_first_part_has_no_deck(self):
        for level in ("hsk1", "nhsk1"):
            self.assertEqual(learned_picture_words(level, 1, 1), [])

    def test_words_come_only_from_earlier_parts(self):
        index = plan_service._picture_index()
        for level in ("hsk1", "hsk2", "hsk3", "nhsk1", "nhsk2"):
            total = total_parts(level)
            for order in range(2, total + 1, max(1, total // 12)):
                lesson, _ = self._active(level, order)
                words = learned_picture_words(level, order, int(lesson.get("source_lesson") or 0))
                earlier = set()
                for prior in range(1, order):
                    earlier |= self._active(level, prior)[1]
                self.assertLessEqual(len(words), MAX_PICTURES)
                self.assertEqual(len({w["zh"] for w in words}), len(words))
                self.assertEqual(len({w["image"] for w in words}), len(words))
                for word in words:
                    self.assertIn(word["zh"], earlier, f"{level}/{order}: {word['zh']}")
                    self.assertEqual(index[level][word["zh"]], word["image"])
                    self.assertTrue(word["pinyin"])
                    self.assertTrue(set(word["meaning"]) <= {"uz", "ru", "tj"})

    def test_current_lesson_parts_come_first(self):
        level = "hsk2"
        for order in range(3, total_parts(level) + 1):
            lesson, _ = self._active(level, order)
            source = int(lesson.get("source_lesson") or 0)
            same = set()
            for prior in range(1, order):
                prior_lesson, active = self._active(level, prior)
                if int(prior_lesson.get("source_lesson") or 0) == source:
                    same |= active
            pictured = same & set(plan_service._picture_index()[level])
            if len(pictured) < 2:
                continue
            words = learned_picture_words(level, order, source)
            self.assertIn(words[0]["zh"], same)
            return
        self.skipTest("hsk2 da bir darsning ikki rasmli qismi topilmadi")


class PictureCatalogGuardTests(unittest.TestCase):
    """`lesson_picture_words.json` qo'lda tasdiqlangan: har rasm aniq bitta so'z."""

    def setUp(self):
        self.raw = json.loads(plan_service.PICTURE_WORDS_PATH.read_text("utf-8"))

    def test_every_word_exists_in_its_course_level(self):
        for entry in self.raw["words"]:
            for level in entry["levels"]:
                course_words = set()
                for order in range(1, total_parts(level) + 1):
                    lesson = json.loads(
                        (plan_service.COURSE_V3_DATA_ROOT / level / f"lesson_{order:02d}.json")
                        .read_text("utf-8")
                    )
                    course_words |= {w["zh"] for w in lesson.get("active_words") or []}
                self.assertIn(entry["zh"], course_words, f"{entry['zh']} not in {level}")

    def test_one_image_means_one_word_per_level(self):
        seen = {}
        for entry in self.raw["words"]:
            self.assertTrue(entry["emoji"].strip())
            for level in entry["levels"]:
                key = (level, entry["emoji"])
                self.assertNotIn(key, seen, f"{entry['zh']} and {seen.get(key)} share {entry['emoji']}")
                seen[key] = entry["zh"]

    def test_no_duplicate_words(self):
        counts = Counter(entry["zh"] for entry in self.raw["words"])
        self.assertEqual([zh for zh, n in counts.items() if n > 1], [])


class RolloutTests(unittest.TestCase):
    def _settings(self, **values):
        base = {
            "COURSE_LESSON_PLAN_ENABLED": True,
            "COURSE_LESSON_PLAN_ROLLOUT_PERCENT": 100,
            "COURSE_LESSON_PLAN_ALLOWLIST": "",
        }
        base.update(values)
        return SimpleNamespace(**base)

    def test_flag_off_disables_everyone(self):
        settings = self._settings(COURSE_LESSON_PLAN_ENABLED=False, COURSE_LESSON_PLAN_ALLOWLIST="7")
        self.assertFalse(enabled_for(settings, 7))
        self.assertFalse(enabled_for(SimpleNamespace(), 7))

    def test_allowlist_wins_over_zero_percent(self):
        settings = self._settings(COURSE_LESSON_PLAN_ROLLOUT_PERCENT=0, COURSE_LESSON_PLAN_ALLOWLIST="7, 9")
        self.assertTrue(enabled_for(settings, 7))
        self.assertFalse(enabled_for(settings, 8))

    def test_percent_uses_a_stable_bucket(self):
        settings = self._settings(COURSE_LESSON_PLAN_ROLLOUT_PERCENT=50)
        for user_id in range(1, 50):
            self.assertEqual(enabled_for(settings, user_id), rollout_bucket(user_id) < 50)

    def test_card_shell_has_its_own_switch_and_is_absent_when_off(self):
        plan_only = self._settings()
        self.assertEqual(card_shell_fields(plan_only, 7), {})
        shell = SimpleNamespace(COURSE_CARD_SHELL_ENABLED=True, COURSE_CARD_SHELL_ROLLOUT_PERCENT=0,
                                COURSE_CARD_SHELL_ALLOWLIST="7")
        self.assertEqual(card_shell_fields(shell, 7), {"card_shell": 2})
        self.assertEqual(card_shell_fields(shell, 8), {})
        self.assertFalse(enabled_for(shell, 7))
        half = SimpleNamespace(COURSE_CARD_SHELL_ENABLED=True, COURSE_CARD_SHELL_ROLLOUT_PERCENT=50,
                               COURSE_CARD_SHELL_ALLOWLIST="")
        on = {uid for uid in range(1, 200) if card_shell_fields(half, uid)}
        self.assertTrue(50 < len(on) < 150)
        self.assertNotEqual(on, {uid for uid in range(1, 200) if rollout_bucket(uid) < 50})


class WritingCardTests(unittest.TestCase):
    """ALR-42: a card to draw, type or assemble stands in for a card of a real part."""

    @classmethod
    def setUpClass(cls):
        cls.parts = []
        for level in ("hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"):
            for order in range(1, total_parts(level) + 1):
                path = plan_service.COURSE_V3_DATA_ROOT / level / f"lesson_{order:02d}.json"
                lesson = json.loads(path.read_text(encoding="utf-8"))
                for minutes in (5, 10):
                    plan = build_lesson_plan(lesson, level=level, lesson_order=order, minutes=minutes, goal="hsk_exam",
                                             seed="7", picture_words=[])
                    cards = writing_cards(lesson, plan, level=level, lesson_order=order, minutes=minutes)
                    cls.parts.append((level, order, minutes, lesson, plan, cards))

    @staticmethod
    def drawn(cards):
        return [card for card in cards if card["mode"] in ("trace", "recall")]

    def test_every_part_has_a_written_card_in_the_place_of_a_kept_practice_card(self):
        for level, order, minutes, lesson, plan, cards in self.parts:
            with self.subTest(level=level, order=order, minutes=minutes):
                written = [card for card in cards if card["mode"] != "blocks"]
                self.assertIn(len(written), (1,) if minutes == 5 else (1, 2))
                self.assertLessEqual(len(cards) - len(written), 1)
                omitted = {(item["section_no"], item["card_no"]) for item in (plan or {}).get("omit") or []}
                sections = {section.get("section_no") or i: section
                            for i, section in enumerate(lesson["sections"], 1)}
                places = {(card["section_no"], card["card_no"]) for card in cards}
                self.assertEqual(len(places), len(cards))
                self.assertFalse(places & omitted)
                for card in cards:
                    section = sections[card["section_no"]]
                    original = section["cards"][card["card_no"] - 1]
                    self.assertIn(section["section_purpose"], TRIMMABLE_PURPOSES)
                    self.assertIn(original["type"], ("listening_choice",) if card["mode"] == "blocks" else WRITING_REPLACES)
                    self.assertFalse(original.get("objective_id") or original.get("learning_objective"))

    def test_the_character_is_new_or_already_met_and_has_its_strokes(self):
        for level, order, minutes, lesson, _, cards in self.parts:
            own = "".join(word["zh"] for word in lesson.get("active_words") or [])
            earlier = "".join(word["zh"] for part in plan_service._level_parts(level) if part[0] < order for word in part[2])
            for card in self.drawn(cards):
                with self.subTest(level=level, order=order, minutes=minutes, mode=card["mode"]):
                    self.assertIn(card["char"], own if card["mode"] == "trace" else earlier)
                    self.assertIn(card["char"], card["zh"])
                    self.assertIn(len(card["strokes"]), WRITING_STROKES)
                    self.assertEqual(len(card["strokes"]), len(card["medians"]))
                    self.assertTrue(all(card["meaning"].get(language) for language in ("uz", "ru", "tj")), card["zh"])
                    self.assertEqual(card["given"], len(card["strokes"]) // 2 if card["mode"] == "recall" else 0)

    def test_every_kind_appears_and_two_never_draw_the_same_character(self):
        kinds = Counter(card["mode"] for *_, cards in self.parts for card in cards)
        self.assertEqual(set(kinds), set(plan_service.WRITING_KINDS))
        self.assertGreater(min(kinds.values()), sum(kinds.values()) * .15, kinds)
        for level, order, _, _, _, cards in self.parts:
            self.assertEqual(len({card["char"] for card in self.drawn(cards)}), len(self.drawn(cards)), (level, order))

    def test_a_typed_word_is_a_new_one_and_never_comes_in_the_first_parts(self):
        for level, order, _, lesson, _, cards in self.parts:
            for card in (card for card in cards if card["mode"] == "type"):
                with self.subTest(level=level, order=order):
                    self.assertGreaterEqual(order, plan_service.WRITING_TYPE_FROM)
                    self.assertIn(card["zh"], [word["zh"] for word in lesson["active_words"]])
                    self.assertRegex(card["zh"], "^[\u4e00-\u9fff]{1,4}$")
                    self.assertTrue(card["pinyin"])
                    self.assertEqual(set(card), {"mode", "section_no", "card_no", "zh", "pinyin", "meaning"})

    def test_blocks_say_the_phrase_of_their_card_and_no_wrong_one_sounds_alike(self):
        for level, order, _, lesson, _, cards in self.parts:
            for card in (card for card in cards if card["mode"] == "blocks"):
                with self.subTest(level=level, order=order):
                    section = next(s for i, s in enumerate(lesson["sections"], 1) if (s.get("section_no") or i) == card["section_no"])
                    self.assertEqual(section["cards"][card["card_no"] - 1]["audio_text"], card["zh"])
                    self.assertEqual("".join(card["answer"]), characters(card["zh"]))
                    bank = [block["zh"] for block in card["blocks"]]
                    extra = list((Counter(bank) - Counter(card["answer"])).elements())
                    self.assertEqual(len(bank), len(card["answer"]) + len(extra))
                    self.assertTrue(1 <= len(extra) <= plan_service.BLOCKS_EXTRA)
                    self.assertNotEqual(bank[:len(card["answer"])], card["answer"])
                    sound = {block["zh"]: toneless(block["pinyin"]) for block in card["blocks"]}
                    self.assertFalse({sound[char] for char in extra} & {sound[char] for char in card["answer"]})
                    # Only characters this learner has met by now.
                    met = {char for part in plan_service._level_parts(level) if part[0] <= order for word in part[2] for char in word["zh"]}
                    self.assertLessEqual(set(extra), met)

    def test_the_same_part_always_brings_the_same_cards(self):
        for level, order, minutes, lesson, plan, cards in self.parts[::40]:
            self.assertEqual(cards, writing_cards(lesson, plan, level=level, lesson_order=order, minutes=minutes))

    def test_one_kind_can_be_taken_out(self):
        for gone in plan_service.WRITING_KINDS:
            left = [kind for kind in plan_service.WRITING_KINDS if kind != gone]
            seen = Counter(card["mode"] for level, order, minutes, lesson, plan, _ in self.parts[::7]
                           for card in writing_cards(lesson, plan, level=level, lesson_order=order, minutes=minutes, kinds=left))
            self.assertEqual(set(seen), set(left))

    def test_the_payload_stays_small(self):
        sizes = [len(json.dumps(cards, ensure_ascii=False)) for *_, cards in self.parts]
        self.assertLess(max(sizes), 12_000)
        self.assertLess(sum(sizes) / len(sizes), 4_000)

    def test_a_character_without_strokes_is_never_chosen(self):
        with patch.object(plan_service, "_strokes", return_value=None):
            self.assertIsNone(writing_word("hsk1", 2))
            lesson = next(part[3] for part in self.parts if part[:2] == ("hsk1", 2))
            cards = writing_cards(lesson, None, level="hsk1", lesson_order=2, minutes=10)
            self.assertEqual(self.drawn(cards), [])
        for unsafe in ("", "ab", "a", "..", "你好", "/"):
            self.assertIsNone(plan_service._strokes(unsafe))

    def test_the_switch_the_measured_lesson_and_a_failure_keep_the_plan(self):
        lesson = next(part[3] for part in self.parts if part[:2] == ("nhsk1", 12))
        kwargs = {"user_id": 7, "level": "nhsk1", "lesson_order": 12, "minutes": 10}
        plan = {"version": 1, "daily_minutes": 10, "omit": []}
        off = SimpleNamespace(COURSE_WRITING_CARDS_ENABLED=False, COURSE_WRITING_CARDS_ALLOWLIST="7")
        on = SimpleNamespace(COURSE_WRITING_CARDS_ENABLED=True, COURSE_WRITING_CARDS_ROLLOUT_PERCENT=0,
                             COURSE_WRITING_CARDS_ALLOWLIST="7")
        with_writing = plan_service._with_writing
        self.assertIs(with_writing(plan, lesson, SimpleNamespace(), **kwargs), plan)
        self.assertIs(with_writing(plan, lesson, off, **kwargs), plan)
        self.assertIs(with_writing(plan, lesson, on, **{**kwargs, "user_id": 8}), plan)
        measured = {**plan, "learning_loop": {"version": 1}}
        self.assertIs(with_writing(measured, lesson, on, **kwargs), measured)
        with patch.object(plan_service, "writing_cards", side_effect=RuntimeError), self.assertLogs(plan_service.logger, "ERROR"):
            self.assertIs(with_writing(plan, lesson, on, **kwargs), plan)
        drawn = with_writing(plan, lesson, on, **kwargs)
        self.assertNotIn("writing", plan)
        self.assertEqual(drawn["writing"]["version"], 1)
        on.COURSE_WRITING_CARDS_KINDS = " trace , unknown"
        self.assertEqual([card["mode"] for card in with_writing(plan, lesson, on, **kwargs)["writing"]["cards"]], ["trace"])
        # A part whose plan changes nothing still gets its drawing.
        alone = with_writing(None, lesson, on, **kwargs)
        self.assertEqual((alone["version"], alone["omit"]), (1, []))


class LessonPlanForTests(unittest.IsolatedAsyncioTestCase):
    def _settings(self, enabled=True):
        return SimpleNamespace(
            COURSE_LESSON_PLAN_ENABLED=enabled,
            COURSE_LESSON_PLAN_ROLLOUT_PERCENT=100,
            COURSE_LESSON_PLAN_ALLOWLIST="",
        )

    def _session(self, profile):
        return SimpleNamespace(
            execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: profile))
        )

    async def test_flag_off_never_touches_the_database(self):
        session = self._session(None)
        plan = await lesson_plan_for(
            session, self._settings(False), user_id=5, level="hsk1", lesson_order=8, lesson=_lesson(),
        )
        self.assertIsNone(plan)
        session.execute.assert_not_awaited()

    async def test_profile_minutes_and_goal_drive_the_plan(self):
        profile = SimpleNamespace(daily_minutes=5, goal="travel", goals_json=None, preferred_focus=None)
        with patch.object(plan_service, "learned_picture_words", return_value=_words(4)):
            plan = await lesson_plan_for(
                self._session(profile), self._settings(), user_id=5, level="hsk1",
                lesson_order=8, lesson=_lesson(),
            )
        self.assertEqual(plan["daily_minutes"], 5)
        self.assertTrue(plan["omit"])

    async def test_missing_profile_uses_defaults(self):
        with patch.object(plan_service, "learned_picture_words", return_value=[]):
            plan = await lesson_plan_for(
                self._session(None), self._settings(), user_id=5, level="hsk1",
                lesson_order=8, lesson=_lesson(),
            )
        self.assertIsNone(plan)  # 10 daqiqa + hsk_exam: kichik qism to'liq qoladi

    async def test_any_error_returns_the_original_lesson(self):
        session = SimpleNamespace(execute=AsyncMock(side_effect=RuntimeError("db down")))
        with self.assertLogs("app.services.course_lesson_plan_service", level="ERROR"):
            plan = await lesson_plan_for(
                session, self._settings(), user_id=5, level="hsk1", lesson_order=8, lesson=_lesson(),
            )
        self.assertIsNone(plan)

    def test_with_lesson_plan_copies(self):
        lesson = _lesson()
        self.assertIs(with_lesson_plan(lesson, None), lesson)
        merged = with_lesson_plan(lesson, {"version": 1, "omit": []})
        self.assertNotIn("lesson_plan", lesson)
        self.assertEqual(merged["lesson_plan"]["version"], 1)


class RealCourseDataPlanTests(unittest.TestCase):
    """Butun kurs bo'ylab: reja hech qachon himoyalangan kartaga tegmaydi."""

    def test_every_part_trims_only_extra_practice(self):
        for level in ("hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"):
            for order in range(1, total_parts(level) + 1):
                path = plan_service.COURSE_V3_DATA_ROOT / level / f"lesson_{order:02d}.json"
                if not path.exists():
                    continue
                lesson = json.loads(path.read_text("utf-8"))
                refs = _cards_by_ref(lesson)
                plan = build_lesson_plan(
                    lesson, level=level, lesson_order=order, minutes=5,
                    goal="daily_communication", seed="1",
                    picture_words=learned_picture_words(level, order, int(lesson.get("source_lesson") or 0)),
                )
                for item in (plan or {}).get("omit", []):
                    purpose, card = refs[(item["section_no"], item["card_no"])]
                    self.assertIn(purpose, TRIMMABLE_PURPOSES, f"{level}/{order}")
                    self.assertNotIn(purpose, EXIT_PURPOSES)
                    self.assertFalse(card.get("objective_id") or card.get("learning_objective"))
                    self.assertFalse(card.get("learning_retry"))


if __name__ == "__main__":
    unittest.main()
