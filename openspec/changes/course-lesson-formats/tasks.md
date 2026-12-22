# Tasks

ALR-42. Owner brief 2026-12-22. This file is the only checklist. Research and prototypes are in `docs/learning-retention/duolingo-research/` (in the repository).

## Ground rules

- One format per PR, from the latest `main`. Telegram Mini App, iPhone PWA and Android (Direct and Play) ship together. Play keeps only Play-allowed code.
- Every visible change is approved in Penpot by the owner before code. The HTML prototypes are the starting point for the drawing.
- Copy is short (ALR-23) and in UZ / RU / TJ in the canonical catalogs.
- The Panda is the only character. Colours come from the existing tokens.
- A checkbox means verified local evidence only.

## 0. Before any code

- [ ] 0.1 Read how the dictionary page uses `HanziWriter` (quiz settings, leniency, hint count) and record the values here.
- [ ] 0.2 Confirm the licence of the stroke data source and of any component data before adding more. Record the answer.
- [ ] 0.3 Add stroke data for the 59 missing characters (numerals first) from the same source, and re-run `check_stroke_assets.py`.
- [ ] 0.4 Real-device check on Telegram (iOS and Android) that a canvas can be drawn on without scrolling or closing the Mini App.
- [ ] 0.5 Owner decisions: the miss thresholds for hint and skip (proposal 3 and 6), and whether a skipped F2 card counts as a miss in the evidence.

## 1. F1 and F2 — drawing

- [ ] 1.1 Penpot drawing of both formats and the skip state at 320, 390 and 430 px. Owner approval.
- [ ] 1.2 Generator: `trace_guided` and `missing_strokes` cards for characters with stroke data. Generator tests.
- [ ] 1.3 Web canvas module and the two renderers, with the stroke rules from 0.1.
- [ ] 1.4 Android Compose `Canvas` and the two cards.
- [ ] 1.5 Deferral of a skipped card to later in the lesson, hearts untouched. Results written to the SRS evidence.
- [ ] 1.6 Verification:
  - e2e in both web hosts (Chromium, WebKit);
  - Android JVM tests;
  - the guards (i18n catalogs, analytics coverage, stroke assets);
  - a finger test on a real device by the owner.

## 2. F4 — type hanzi

- [ ] 2.1 Penpot drawing. Owner approval.
- [ ] 2.2 Generator card, web and Android input, exact comparison, the «no pinyin keyboard» skip.
- [ ] 2.3 Verification: keyboard open on Telegram leaves the bottom panel visible; e2e and Android tests.

## 3. F5 — syllable-block listening

- [ ] 3.1 Penpot drawing. Owner approval.
- [ ] 3.2 Generator: syllable split and distractors; slow audio variant; prefetch.
- [ ] 3.3 Web and Android cards; the lesson-wide «can't listen» skip.
- [ ] 3.4 Verification: audio plays at both speeds (logcat or browser media events), e2e and Android tests.

## 4. F3 — build a character

- [ ] 4.1 Component data for 100–200 characters (curated), with the source and licence recorded.
- [ ] 4.2 Penpot drawing. Owner approval.
- [ ] 4.3 Generator, web and Android cards, tile placement and return.
- [ ] 4.4 Verification: e2e and Android tests.

## 5. Close-out

- [ ] 5.1 Update the ALR context catalog and log. Run `openspec validate course-lesson-formats`.

## Workflow follow-up

- Each PR is merged only after mandatory CI and the owner's approval. The merge is a production deploy.
- Android reaches learners only with the next APK release.
