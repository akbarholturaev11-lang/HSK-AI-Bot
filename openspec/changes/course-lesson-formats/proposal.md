# Proposal

## Why

Lessons that all look alike get boring (owner brief, 2026-12-22). A lesson teaches characters but never lets the learner write one: the pencil only plays an animation. New card kinds add variety and make the learner produce, not only recognise.

## What Changes

New card kinds in the shared card shell, each in the place of an ordinary card, so a lesson never gets longer:

- **Trace** (this change, PR 1): the learner follows every stroke of a new character; an arrow shows where a stroke starts.
- **Missing strokes** (PR 1): part of a character from an earlier lesson is there, the learner adds the rest.
- **Type hanzi** and **syllable blocks** (PR 2, not started).
- Building a character from parts is postponed: it needs licensed component data that no other card needs.

## Capabilities

### New Capabilities

- `course-hanzi-formats`: the card kinds, their states, the return of a skipped card.

### Modified Capabilities

None.

## Impact

- **Server:** `course_lesson_plan_service` adds `writing` to the lesson plan it already sends. No migration, no new endpoint, no change in the generated course data.
- **Web:** `hsk-writing-card.js` and `.css`, loaded only when a plan brings a drawing; `course-v3.html` places it.
- **Android:** `LessonWriting.kt`; the stroke check and the finger input are the ones the dictionary's writing screen already has.
- **Unchanged:** hearts, score, the run of right answers, mistakes, XP, progress, resume points and the length of the lesson.
- **Switch:** `COURSE_WRITING_CARDS_ENABLED`, `_ROLLOUT_PERCENT` (default 0), `_ALLOWLIST`. Off: the plan carries no `writing` and both apps show the ordinary card.
- **Not covered:** handwriting recognition, tone drawing.
