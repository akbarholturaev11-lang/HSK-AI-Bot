# Proposal

## Why

Owner brief 2026-12-22: lessons that all look alike get boring, and a wider range of formats raises variety and perceived value. The new screens follow the reference app's layout and rhythm, with only HSK AI's own Panda and interface colours. It is split from `course-engagement-mechanics` so each stays small and testable.

**Evidence** (local, outside git because the repository is public): `research-local/duolingo-engagement/LESSON_FORMATS_DESIGN.md`, reference frames K61–K99, measurements in `catalogs/measurements.json`, and runnable prototypes `Prototypes/lesson-formats.html` drawn with the real Panda and HSK AI tokens.

**What HSK AI already has** (checked in code, 2026-12-22):

- Lessons: word, choice, listening choice, match pairs, sentence builders, gap fill, dialogue and speaking cards.
- A pencil button in lessons (`writebtn`) opens a stroke writer from the dictionary.
- `HanziWriter` is bundled in the dictionary page (`hsk-lugat.html`), with `quiz`, `leniency` and `showHintAfterMisses` in the library.
- Stroke data for 1,055 characters already ships (`hsk-extra.js`, Android `assets/strokes`).
- Coverage: 1,055 of the 1,114 distinct hanzi in the course data (94.7 %; 99.4 % of all occurrences). The 59 missing include simple numerals (三 二 五 六 四 七 八 九).

**What is missing:** no graded writing card in a lesson, no component assembly, no hanzi typing, no syllable-block listening.

## What Changes

Five new card formats, each reusing existing data:

- **F1 trace guided:** a grey model character, a first-stroke arrow, and strokes turn dark as they are drawn.
- **F2 missing strokes:** part of the character is drawn, the learner adds the rest. After repeated misses the card is deferred to later in the same lesson.
- **F3 build character:** assemble a character from component tiles.
- **F4 type hanzi:** type the shown characters with the device's pinyin keyboard.
- **F5 syllable-block listening:** play normal or slow audio, then build the answer from notched blocks.

All five:

- use the lesson's existing frame (top bar, title, bottom panel, one primary button);
- keep grading, hearts and mastery rules unchanged;
- write each result to the existing SRS evidence (ALR-01);
- ship on the Telegram Mini App, the iPhone PWA and Android Direct and Play together.

## Capabilities

### New Capabilities

- `course-hanzi-formats`: the five card formats, their states, deferral and skips.

### Modified Capabilities

None under `openspec/specs/`.

## Impact

- **Content generator:** `scripts/gen_course_v3_from_seed.py` gains the new card types and component data. The generated `course_v3_data` is never hand-edited.
- **Web:** `app/static/course-v3.html` card renderers and a canvas module. The dictionary's stroke data is shared rather than copied.
- **Android:** `feature/lesson` card composables, reading the existing `assets/strokes`.
- **Server:** the lesson-completion payload carries the new card types as ordinary results. No migration is expected.
- **Analytics:** existing card events with the new `card_type` values.
- **Copy:** UZ / RU / TJ in the canonical catalogs.
- **Excluded:** handwriting recognition by machine learning, tone drawing, a new curriculum.
- **Risk:** touch drawing inside Telegram can collide with the page's scroll and close gestures, and the keyboard can cover the bottom panel. Both are tested early (Stage 1).
- **Rollback:** each format sits behind a content flag. With it off the lesson plan simply omits the card.
