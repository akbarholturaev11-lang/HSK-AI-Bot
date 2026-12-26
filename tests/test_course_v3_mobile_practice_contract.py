"""Regression contracts for the Telegram Mini App lesson and practice layout."""

import unittest
from pathlib import Path


SOURCE = (Path(__file__).resolve().parents[1] / "app/static/course-v3.html").read_text(encoding="utf-8")


class CourseMobilePracticeContractTests(unittest.TestCase):
    def test_question_card_stays_in_scrollable_body(self):
        start = SOURCE.index("function syncLessonCoachLine(){")
        end = SOURCE.index("function renderLessonCoach(card,mood){", start)
        coach = SOURCE[start:end]
        self.assertIn('dock.classList.remove("beside")', coach)
        self.assertIn('dock.classList.toggle("question"', coach)
        self.assertNotIn("slot.appendChild(material[i])", coach)
        self.assertIn(".fbody{flex:1;min-height:0;overflow-y:auto;", SOURCE)

    def test_mobile_question_is_readable_and_options_scroll(self):
        self.assertIn(".fbody .qcard{width:100%;min-width:0}", SOURCE)
        self.assertIn("qask\u0027+(/[\\u3400-\\u9fff]/.test(p)?", SOURCE)
        self.assertIn("@media(max-width:390px),(max-height:740px)", SOURCE)
        self.assertIn(".fbody .opt{min-height:50px;", SOURCE)

    def test_russian_question_does_not_force_chinese_serif(self):
        self.assertIn('qask\'+(/[\\u3400-\\u9fff]/.test(p)?" han":"")+', SOURCE)

    def test_preparing_asset_failure_does_not_block_practice(self):
        self.assertIn("function renderStudyPreparing(){", SOURCE)
        self.assertIn('typeof window.HSKStudyPreparing.render==="function"', SOURCE)
        self.assertIn('class="hsk-study-preparing"', SOURCE)
        # Both practice entry points render the fallback directly into their
        # stage after the server-side access check succeeds.
        self.assertIn('el("rc-body").innerHTML=renderStudyPreparing();', SOURCE)
        self.assertIn('el("pr-stage").innerHTML=renderStudyPreparing();', SOURCE)
        # The iPhone PWA practice layer (b4768bdf) shows the same placeholder
        # while its iframe loads; the framed practice page enforces its own gate.
        # NXT-001 2.8 (decision 9): Voice shows it at once, the three word
        # pages only after 300 ms, and the Test and Mistakes centres never.
        self.assertIn('entry.className="pwa-practice-entry";'
                      'entry.innerHTML=word||PRACTICE_COVER[kind]?"":renderStudyPreparing();', SOURCE)
        self.assertIn('entry.insertAdjacentHTML("afterbegin",renderStudyPreparing());current.pandaAt=Date.now();'
                      'requestAnimationFrame(function(){current.pandaAt=Date.now()})},300)', SOURCE)
        self.assertEqual(SOURCE.count('=renderStudyPreparing();'), 2)

    def test_unauthenticated_practice_cannot_skip_the_server_gate(self):
        # A missing/expired Telegram initData must never open a free practice.
        self.assertIn("function showPracticeAuthRequired(elementId){", SOURCE)
        self.assertEqual(SOURCE.count('if(!INIT_DATA){showPracticeAuthRequired("rc-body");return}'), 2)
        self.assertEqual(SOURCE.count('if(!INIT_DATA){showPracticeAuthRequired("pr-stage");return}'), 2)
        self.assertNotIn('if(!INIT_DATA){start();return}', SOURCE)
        # The panda appears only after an approved server-side gate (two
        # Telegram stages) or as the PWA iframe loading layer, whose framed
        # practice page performs the same server gate itself.
        self.assertEqual(SOURCE.count('=renderStudyPreparing();'), 2)
        self.assertEqual(SOURCE.count('renderStudyPreparing()'), 5)  # definition, 2 stages, PWA entry x2

    def test_hsk30_practice_rechecks_stale_denial(self):
        start = SOURCE.index("  show:function(s,ratingSource){")
        end = SOURCE.index("    var previous=SCREEN;", start)
        show = SOURCE[start:end]
        self.assertIn('if(s==="mashq"&&!practiceAllowed(', show)
        gate = SOURCE[SOURCE.index("function practiceAllowed(retry){"):]
        gate = gate[:gate.index("\n}\n")]
        self.assertIn("courseTrackStatus(true)", gate)
        self.assertIn("if(refreshed&&refreshed.allowed)", gate)
        self.assertIn("renderHsk30AccessGate(loaded)", gate)
        self.assertIn("if(MASHQ_ACCESS_PENDING)return", gate)


if __name__ == "__main__":
    unittest.main()
