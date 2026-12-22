# Spec Delta

## Purpose

Lesson cards that make a learner write, assemble, type and listen to characters in different ways, so a lesson stays varied and the learner feels they are really learning to write Chinese. They use the lesson's existing frame, grading and progress rules.

## ADDED Requirements

### Requirement: A guided tracing card shows the model and the stroke order

A trace card SHALL show a grey model of the character, mark the start and direction of the next stroke, and turn a correctly drawn stroke dark before moving the marker to the next. The check button SHALL stay disabled until every stroke is drawn.

#### Scenario: First stroke

- **WHEN** the card opens
- **THEN** the model is shown in grey, the marker sits at the start of stroke one, and the check button is disabled

#### Scenario: Wrong stroke

- **WHEN** the learner draws a stroke in the wrong place or direction
- **THEN** the stroke fades away, the marker stays, and the miss is counted

### Requirement: A missing-strokes card is deferred, not failed, after repeated misses

After the configured number of misses the card SHALL show a short hint. After a larger number it SHALL be skipped with a calm message, show the finished character, and be offered again later in the same lesson. A skipped card SHALL NOT remove a heart.

#### Scenario: Skipped card returns

- **WHEN** a learner skips a missing-strokes card at card 6 of 12
- **THEN** it appears again before the lesson ends, and the lesson result counts it only if it is then completed

### Requirement: A build card assembles a character from components

A build card SHALL show a target area split by component position and two or more component tiles. A tile dropped in its place SHALL stay there, a tile in the wrong place SHALL return. The check button SHALL enable only when every place is filled.

#### Scenario: Two components

- **WHEN** the learner places the top and bottom tiles correctly
- **THEN** the check button enables and the result panel appears after checking

### Requirement: A type card compares the typed characters exactly

A type card SHALL show the characters with an audio button, accept the device keyboard, and compare the typed text to the answer ignoring spaces and punctuation, in simplified characters only. When no pinyin keyboard is available the learner SHALL be able to skip the card for this lesson.

#### Scenario: Typed correctly

- **WHEN** the learner types the shown characters
- **THEN** the card is correct and the usual correct panel appears

### Requirement: A syllable-block card plays normal and slow audio and builds the answer

The card SHALL offer a normal and a slow audio button, a answer row and a bank of notched blocks. A block moved to the answer leaves a grey placeholder in the bank. A «can't listen» action SHALL skip listening cards for the current lesson only.

#### Scenario: Slow audio

- **WHEN** the learner taps the slow button
- **THEN** the same phrase plays at a lower speed and the card state does not change

### Requirement: Every format records its result in the existing learning evidence

Each card SHALL write its result (correct, wrong, deferred, skipped) through the existing per-learner daily review evidence, and SHALL NOT change grading, hearts, lesson order or progress saving of other cards.

#### Scenario: Deferred card

- **WHEN** a card is deferred and later completed
- **THEN** one result for the card is recorded, with the final outcome
