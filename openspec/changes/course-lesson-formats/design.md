# Design

## Context

**Existing pieces** (`origin/main` `0d083b604`):

- **Cards.** `course_v3_data` is generated (`gen_course_v3_from_seed.py`); card types include `active_word`, `pronunciation`, `listening_choice`, `match_pairs`, `hanzi_choice`, `sentence_builder`, `gap_fill` and `dialog_cloze`. The web renderers are in `course-v3.html`.
- **Writer.** The dictionary page bundles `HanziWriter` (quiz, leniency, hint after misses). Lessons open it from the pencil button.
- **Stroke data.** 1,055 characters in hanzi-writer-data shape (`strokes`, `medians`) in `hsk-extra.js` and in Android `assets/strokes`, kept in sync by `android/tools/build_stroke_assets.py` and checked by `check_stroke_assets.py`.
- **Coverage.** Of 1,114 distinct hanzi in the course data, 1,055 have stroke data (94.7 %; 99.4 % of occurrences).
- **Deferral.** The adaptive in-lesson repair queue (UIUX-007, flag off) can bring a card back later.
- **Evidence.** `course_word_review_daily` (ALR-01) stores per-learner daily results.

**Reference** (research notes outside git): the frame geometry, colours, states and timings measured from the Duolingo frames, and the HSK AI prototypes drawn with the real Panda.

## Goals / Non-Goals

**Goals:**

- Add five formats that look and behave like the reference layout, with HSK AI colours and the Panda.
- Reuse the stroke data, the writer, the card frame, the repair queue and the evidence table.

**Non-Goals:**

- Machine-learning handwriting recognition, tone drawing, a new curriculum.
- Changing hearts, grading, card order or progress saving of existing cards.

## Decisions

### 1. One drawing component, two clients

**Choice.**

- Web: one `canvas` module with pointer events, shared by F1 and F2. The strokes come from the existing data and are compared with `HanziWriter`'s `quiz` rules.
- Android: a Compose `Canvas` reading `assets/strokes`, with the same median-based rules.

**Why.** The data and the library already exist. A second source would drift.

**Check first.** How the dictionary page configures the quiz (leniency, hint count) is read in Stage 0 before copying any value.

### 2. Deferral reuses the repair queue

**Choice.** A skipped F2 card is pushed to a later position in the same lesson by the existing queue. If the queue flag is off, a simple «move to end» is used.

**Why.** It is the same idea (repeat later, free of hearts), and no second queue is needed.

### 3. Component data is curated at first

**Choice.**

- `gen_course_v3_from_seed.py` takes an optional `components` field per character (parts and their positions).
- It starts with 100–200 high-frequency characters.
- F3 cards appear only for characters that have it.

**Why.** There is no component data in the repository. Importing a dictionary only after its licence is verified (open question).

### 4. Typing needs a graceful exit

**Choice.** F4 offers a «no pinyin keyboard» action that skips the card for the lesson. On Telegram, the bottom panel follows `visualViewport` so the keyboard never covers it.

### 5. Syllable blocks extend listening

**Choice.** A new `syllable_tap` card uses the existing phrase audio (`/api/v3/tts`, with prefetch), a slow variant at a lower playback speed, and distractors from the same lesson. It is added next to `listening_choice`, not instead of it.

### 6. Visual system

**Choice.** Use the existing tokens (cinnabar, jade, gold, blue, divider, paper). Wrong and brand colours share the cinnabar family, so the wrong state also uses a ✕ and text, as `.fbar.no` already does. The Panda uses `idle`, `talk`, `correct` and `wrong` only; the guide forbids a crying Panda, so the quit prompt uses `wrong` (helping).

## Risks / Trade-offs

**Touch conflicts in Telegram.** Drawing can scroll or close the Mini App.

*Mitigation:* `touch-action: none` on the canvas, vertical swipes disabled while a drawing card is open, and a real-device check in Stage 1.

**Stroke tolerance.** Too strict feels unfair, too lax teaches nothing.

*Mitigation:* start from the library defaults and tune on logged results (ALR-01 evidence), no hearts at stake in F2.

**Content volume.** Each format needs data per character.

*Mitigation:* start with characters that already have stroke data and add the missing 59 (numerals first).

**Lesson length.** New cards must not make lessons longer.

*Mitigation:* they replace an existing card of the same objective, not add to the count.
