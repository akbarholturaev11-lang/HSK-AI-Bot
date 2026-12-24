from pathlib import Path
import re
import unittest


CHARACTER_ASSETS = {
    "hsk-character-pack.css": "text/css",
    "hsk-character-motion.css": "text/css",
    "hsk-lesson-presentation.css": "text/css",
    "hsk-scene-background.css": "text/css",
    "hsk-character-pack.js": "application/javascript",
    "hsk-character-motion.js": "application/javascript",
    "hsk-lesson-presentation.js": "application/javascript",
    "hsk-study-preparing.js": "application/javascript",
    "hsk-scene-settings.js": "application/javascript",
}

# NXT-019: the Pro panda of the shared inline Pro sheet. The Telegram course
# loads it lazily, only when a limit opens the sheet (the PWA gets it from the
# server's injected HTML); it is not part of the lesson's character set.
TELEGRAM_INLINE_PRO_ASSETS = {
    "hsk-pro-panda.css": "text/css",
    "hsk-pro-panda.js": "application/javascript",
}

# The shared card shell (owner, 2026-12-22): loaded lazily and only while the
# server's `card_shell` is on, on the course and on the practice pages.
CARD_SHELL_ASSETS = {
    "hsk-lesson-shell.css": "text/css",
    "hsk-lesson-shell.js": "application/javascript",
    "hsk-lesson-rhythm.js": "application/javascript",
    "hsk-panda-scenes.js": "application/javascript",
    "hsk-panda-results.js": "application/javascript",
    "hsk-result.js": "application/javascript",
    # A character drawn in a lesson; loaded only when the plan brings one.
    "hsk-writing-card.css": "text/css",
    "hsk-writing-card.js": "application/javascript",
}

# The dock the standalone practice pages share. Serving these is allowlisted
# exactly like the lesson's, so a file added to the folder is not reachable
# until someone says so.
PRACTICE_COACH_ASSETS = {
    "hsk-practice-coach.css": "text/css",
    "hsk-practice-coach.js": "application/javascript",
}

# Which character each practice page hands the coach, by CAST role.
PRACTICE_PAGES = {
    "course_v3_mistakes.html": "rabbit",
    "course_v3_recognition.html": "crane",
    "course_v3_pronunciation.html": "monkey",
}


class CourseCharacterAssetWiringTests(unittest.TestCase):
    def test_course_references_only_existing_versioned_character_assets(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        root = Path("app/static/assets/characters")

        # `\\?` ortiqcha ekranlash edi: u "ixtiyoriy teskari chiziq" degani,
        # `?` belgisi emas — shuning uchun `?v=` hech qachon mos kelmasdi va
        # bu da'vo tug'ilganidan beri bo'sh to'plamni solishtirib yiqilardi.
        refs = set(
            re.findall(r"/assets/characters/([^?\"']+)\?v=[^\"']+", html)
        )
        self.assertEqual(refs, set(CHARACTER_ASSETS) | set(TELEGRAM_INLINE_PRO_ASSETS) | set(CARD_SHELL_ASSETS))

        for filename in {**CHARACTER_ASSETS, **TELEGRAM_INLINE_PRO_ASSETS, **CARD_SHELL_ASSETS}:
            with self.subTest(filename=filename):
                self.assertTrue((root / filename).is_file())
                self.assertIn(f"/assets/characters/{filename}?v=", html)

    def test_fastapi_route_allowlists_every_character_asset(self):
        source = Path("app/main.py").read_text(encoding="utf-8")
        self.assertIn('@app.get("/assets/characters/{filename}")', source)
        self.assertIn("COURSE_CHARACTER_ASSETS", source)

        for filename, media_type in {**CHARACTER_ASSETS, **TELEGRAM_INLINE_PRO_ASSETS, **CARD_SHELL_ASSETS}.items():
            with self.subTest(filename=filename):
                self.assertIn(f'"{filename}": "{media_type}"', source)

        self.assertIn(
            'f"app/static/assets/characters/{filename}"',
            source,
        )

    def test_lesson_cards_have_a_persistent_character_coach(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")

        self.assertIn('id="f-coach-dock"', html)
        self.assertIn('id="f-coach"', html)
        self.assertIn('renderLessonCoach(c,"idle")', html)
        self.assertIn("reactLessonCoach(card,ok,reaction)", html)

        # The coach speaks the card's own instruction rather than standing
        # alone beside a name tag. The line is MOVED, not copied: the source
        # `.qq` is hidden, or the same sentence would sit on screen twice.
        self.assertIn('id="f-coach-bubble"', html)
        self.assertIn("function syncLessonCoachLine()", html)
        self.assertIn('q.style.display="none"', html)
        self.assertIn("Promise.resolve().then(syncLessonCoachLine)", html)
        self.assertNotIn("f-coach-label", html)
        self.assertIn('t==="_dialogue"', html)
        self.assertIn('t==="sentence_builder"', html)
        self.assertIn('return"monkey"', html)

    def test_unlock_animation_only_follows_a_real_progress_transition(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")

        self.assertIn(
            'if(nextWasLocked&&next&&next.status!=="locked")'
            'window._pendingCourseUnlockOrder=Number(next.n)||0',
            html,
        )
        self.assertIn(
            'if(wasLocked&&target&&target.status!=="locked")'
            'window._pendingCourseUnlockOrder=Number(target.n)||0',
            html,
        )
        self.assertIn("applyLocalProgress(d.completed_lessons_count)", html)

    def test_practice_coach_assets_exist_and_are_allowlisted(self):
        root = Path("app/static/assets/characters")
        source = Path("app/main.py").read_text(encoding="utf-8")

        for filename, media_type in PRACTICE_COACH_ASSETS.items():
            with self.subTest(filename=filename):
                self.assertTrue((root / filename).is_file())
                # Without this line the file 404s and the coach silently
                # never appears — the pages guard on `window.PracticeCoach`.
                self.assertIn(f'"{filename}": "{media_type}"', source)

    def test_every_practice_page_loads_and_wires_the_coach(self):
        needed = set(PRACTICE_COACH_ASSETS) | {
            "hsk-scene-background.css",
            "hsk-character-pack.css",
            "hsk-character-motion.css",
            "hsk-character-pack.js",
            "hsk-character-motion.js",
            # The shared panda loading screen every practice page shows while
            # its first item loads (see test_miniapp_practice_presentation_restore).
            "hsk-study-preparing.js",
        }

        for page, character in PRACTICE_PAGES.items():
            html = Path("app/static") / page
            source = html.read_text(encoding="utf-8")
            with self.subTest(page=page):
                refs = set(
                    re.findall(
                        r"/assets/characters/([^?\"']+)\?v=[^\"']+",
                        source,
                    )
                )
                self.assertEqual(needed, refs)

                # Mounted, reacted to, and closed out — a dock that is only
                # created is a character that never moves.
                self.assertIn("PracticeCoach.init(", source)
                self.assertIn("PracticeCoach.idle(", source)
                self.assertIn("PracticeCoach.answer(", source)
                self.assertIn("PracticeCoach.finish(", source)
                self.assertIn(character, source)

    def test_the_hsk_exam_never_gets_a_coach(self):
        """An exam withholds the verdict until the end.

        A coach that reacts to an answer would hand over the answer, so the
        HSK exams deliberately have no character. The placement test shares
        the page but not the rule: it shows the right answer after every
        question, so a coach there gives nothing away — which is exactly the
        split Android draws in `PracticeCharacters.kt`.

        Asserting on the page as a whole would therefore be wrong now; the
        two renderers are what has to differ.
        """
        source = Path("app/static/course_v3_test.html").read_text(encoding="utf-8")

        def body(name: str) -> str:
            """The source of one top-level `function name(` up to the next."""
            start = source.index(f"function {name}(")
            rest = source[start + 1:]
            end = rest.find("\nfunction ")
            return rest if end < 0 else rest[:end]

        # In the shared card shell the Panda asks the question in a calm pose.
        # It still never reacts: nothing here may tell right from wrong.
        exam = body("exRender")
        self.assertIn('classList.contains("hsk-shell")', exam[:exam.index("PracticeCoach.init(")])
        for reaction in ("PracticeCoach.answer", "PracticeCoach.show", "PracticeCoach.celebrate", "PracticeCoach.finish"):
            self.assertNotIn(reaction, exam)
        self.assertNotIn("PracticeCoach", body("exPick"))
        # The exam is over here: the shared card shell ends it like a lesson
        # (owner, 2026-12-22). Nothing else of the coach belongs to it.
        ending = body("renderExamResult")
        self.assertIn("PracticeCoach.result(", ending)
        self.assertEqual(set(re.findall(r"PracticeCoach\.(\w+)", ending)), {"result"})

        placement = body("pRender")
        self.assertIn("PracticeCoach.init(", placement)
        self.assertIn('PracticeCoach.idle("panda"', placement)
        self.assertIn("PracticeCoach.beside(", placement)

    def test_the_shared_coach_climbs_the_same_ladder_as_the_lesson(self):
        source = Path(
            "app/static/assets/characters/hsk-practice-coach.js"
        ).read_text(encoding="utf-8")

        # Four in a row turns a jump into a celebration, exactly like
        # `hskReactionFor` on Android and the lesson's own reaction ladder.
        self.assertIn('if (ok && run >= 4) return "celebrate";', source)
        self.assertIn('return ok ? "jump" : "wrong";', source)

        # A reaction with no text of its own must KEEP what the bubble was
        # saying. Forwarding the absent argument blanks the bubble and leaves
        # the character standing alone — the exact look this layout replaced.
        self.assertIn("if (arguments.length > 2) show(id, reaction, text);", source)
        self.assertIn("else show(id, reaction);", source)

        # The closing thresholds mirror PracticeCompletionOutcome.reaction.
        self.assertIn('if (percent >= 90) return { id: "dragon"', source)
        self.assertIn('if (percent >= 70) return { id: "panda"', source)
        self.assertIn('if (percent >= 50) return { id: "panda"', source)
        self.assertIn('return { id: "rabbit"', source)

    def test_the_panda_scenes_draw_the_one_canonical_panda(self):
        """A scene moves joints; the body, face and colours are the pack's own."""
        folder = Path("app/static/assets/characters")

        pack = (folder / "hsk-character-pack.js").read_text(encoding="utf-8")
        scenes = (folder / "hsk-panda-scenes.js").read_text(encoding="utf-8")
        for shape in (
            "M31 96 q-6 -28 9 -39 h22 q16 10 9 39 q-20 9 -40 0z",
            "M28 94 q-4 -26 9 -35 h26 q13 9 9 35 q-22 8 -44 0z",
            "M62 14 q17 13 16 28 q-2 18 -19 25 q12 -18 3 -53z",
            "M46 49 q4 -3 8 0 q-2 4 -4 4 q-2 0 -4 -4z",
        ):
            with self.subTest(shape=shape):
                self.assertIn(shape, pack)
                # Same path, written with SVG's shorter repeated commands.
                numbers = re.findall(r"-?\d+(?:\.\d+)?", shape)
                found = [re.findall(r"-?\d+(?:\.\d+)?", d) for d in re.findall(r'd="(M[^"]+)"', scenes)]
                self.assertIn(numbers, found)
        for attributes in ('cx="50" cy="40" r="29"', 'cx="28" cy="18" r="12"', 'cx="72" cy="18" r="12"',
                           'cx="50" cy="53" rx="11" ry="8"', 'cx="50" cy="80" rx="14" ry="10"',
                           'cx="30" cy="50" rx="4.5" ry="3"', 'rx="5.2" ry="6"', 'rx="3.3" ry="4.25"'):
            with self.subTest(attributes=attributes):
                self.assertIn(attributes, pack)
                self.assertIn(attributes, scenes)
        for colour in ("#29241F", "#FFFDF7", "#D9BE94", "#FFF2D9", "#9A4036", "#F2B4BC"):
            self.assertIn(colour, pack)
            self.assertIn(colour, scenes)

    def test_character_route_does_not_use_a_generic_static_mount(self):
        source = Path("app/main.py").read_text(encoding="utf-8")
        route = source.split(
            '@app.get("/assets/characters/{filename}")',
            1,
        )[1].split('@app.get("/assets/install/{filename}")', 1)[0]

        self.assertIn("COURSE_CHARACTER_ASSETS.get(filename)", route)
        self.assertIn('status_code=404', route)


if __name__ == "__main__":
    unittest.main()
