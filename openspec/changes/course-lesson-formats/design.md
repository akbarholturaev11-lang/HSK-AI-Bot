# Design

## Context

Checked in code on 2026-12-24 (`e0345ddba`):

- The server already sends an optional `lesson_plan` with a lesson: cards to leave out and a picture deck. Clients apply it without renumbering, so material references, regrading and resume points stay valid.
- Android's dictionary already lets the learner write with a finger. `StrokeMatcher` is a port of hanzi-writer's check (MIT). The earlier note "drawing is written from scratch" was wrong.
- The web only plays the animation; `quiz()` is not used.
- 1,055 characters have stroke data in the Android assets, which the server ships too. Of the seven courses every part has a new or an earlier character that can be drawn, so the 59 characters without data are not needed for this change.

## Decisions

### 1. The plan brings the card, the generated lessons stay as they are

`lesson_plan.writing = {version: 1, cards: [{mode, section_no, card_no, char, zh, pinyin, meaning, given, strokes, medians}]}`, at most three cards, about 3 KB. `type` and `blocks` carry their own fields instead of strokes.

- `section_no` and `card_no` name an ordinary card that stays in the lesson. A client that knows drawings shows the drawing in its place; an older client shows the ordinary card. The lesson has the same number of cards either way.
- The strokes travel with the plan: one source for both apps and nothing more to fetch. Android's offline copy of a lesson has no plan, as before, and shows the ordinary cards.

### 2. Which character, in which place

- **Trace:** a new character of this part. Characters that are new to the level come first, then those closest to six strokes, from two to ten.
- **Missing strokes:** the character an earlier part would trace, at least four strokes; half of them are given.
- **Place:** only recognition cards (`meaning_guess`, `translation_choice`, `hanzi_choice`, `pinyin_choice`, `quick_quiz`) of `practice` and `retention_review` that the plan kept and that check no objective.
- **How many:** one for a five-minute learner, otherwise two when there are more than two cards between them; with room for one, trace and missing strokes take turns.

A part with a Learning Loop plan gets none: its composition is being measured.

### 3. Never graded

Like the picture deck and the pronunciation card, a drawing moves no score, heart, run or mistake. A traced character is not proof that a word is known, so nothing is written to the review evidence; the earlier draft of this spec asked for that. What is recorded: `card_seen` and `interaction_completed` with `card_type` `writing_trace` or `writing_recall` (web; Android sends no card events today).

### 4. One stroke rule

The thresholds are hanzi-writer's defaults, the same numbers in `hsk-writing-card.js` and `StrokeMatcher.kt`; a contract test compares them and the words. After three wrong tries the card draws the stroke and goes on. Both apps show the right stroke's real shape instead of the finger's line.

### 5. A skipped card comes back once

Three cards later, before the final checks and before the last card, in front of an ordinary card and outside the queue, so resume points do not move. Skipped again, or with no card in between, it is gone.

### 6. Typing asks for nothing the phone does not have

- **Which word:** a new word of the part, one to four characters, two or more first; not in the first three parts of a level. It takes turns with the missing strokes, so a part has at most two written cards.
- **The keyboard:** Android's field asks for a Chinese layout (`hintLocales`); Gboard on the Android 16 emulator switched to 拼音 by itself, with nothing set up. The web can only mark the field as Chinese (`lang`).
- **No keyboard:** one tap brings the ordinary card back in the same place, and this phone is not asked again for 30 days.
- **The check:** the characters exactly, without spaces and marks. Letters alone mean a keyboard that is not switched yet: a hint, not a try. After the first wrong word the pinyin appears; after the third the card writes the word. Never graded, like a drawing: copying a word that is in sight says nothing about knowing it.
- **On the web** the lesson shrinks to `visualViewport` while the field has the keyboard, so the button stays in sight.

### 7. Blocks are the listening card itself

- **Place:** the first practice or review listening card whose phrase has two to six characters: 343 of the 746 parts. The sound, the answer and the explanation are that card's, so it is graded like it: score, heart, run, and a mistake with the blocks the learner chose. "I can't listen now" passes it too.
- **Syllables** come from the lesson's own pinyin (`services/pinyin_syllables.py`): exactly one syllable per character in exactly one way, or no card. Checked on every word and listening phrase of the seven courses: 5,879 split, 41 refused (digits, letters, two readings, no pinyin).
- **Wrong blocks:** three characters the learner has met, none with a sound of the answer in any tone.
- **Slow:** the same recording at 0.75.

## Risks

- **The keyboard in Telegram and on iPhone.** The layout was checked with a simulated keyboard only. *Not checked on a real phone.*
- **Touch in Telegram.** Drawing down could minimise the Mini App. The page already turns that swipe off on the course tab, and the square takes every touch. *Not checked on a real phone.*
- **Tolerance.** Too strict feels unfair. The switch opens for the owner first; `strokes_missed` and `strokes_shown` tell whether to loosen it.
- **Licence.** hanzi-writer is MIT (`desktop/licenses/`). The stroke data comes from hanzi-writer-data under the Arphic Public License and has shipped in the dictionary since before this change; its attribution file is still missing (task 1.2).
