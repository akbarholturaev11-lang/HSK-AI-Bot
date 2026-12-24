# Spec Delta

## Purpose

Lesson cards in which the learner writes, types or assembles characters, in the frame and with the progress rules every lesson card has.

## ADDED Requirements

### Requirement: A new card stands in for an ordinary card

The server SHALL place a drawing or a typed word only on a recognition card, and blocks only on a listening card, of a practice or review section that the lesson plan kept and that checks no objective. The lesson SHALL keep its number of cards, its material references and its resume points. A client that cannot show the card SHALL show the ordinary one.

#### Scenario: The switch is off

- **WHEN** `COURSE_WRITING_CARDS_ENABLED` is off, or the learner is outside the rollout
- **THEN** the lesson plan carries no `writing` and the lesson is exactly the previous one

#### Scenario: One kind is taken out

- **WHEN** `COURSE_WRITING_CARDS_KINDS` does not name a kind
- **THEN** no lesson brings that kind and the others stay

#### Scenario: Damaged data

- **WHEN** a drawing has no strokes, unequal strokes and centre lines, blocks cannot say their phrase, or the place is not in the lesson
- **THEN** the ordinary card is shown

#### Scenario: A measured lesson

- **WHEN** the part has a Learning Loop plan
- **THEN** no drawing is added

### Requirement: Tracing leads the finger along every stroke

The trace card SHALL show the whole character in grey, the next stroke in blue with an arrow at its start, and SHALL turn a stroke dark once it is drawn. A stroke in the wrong place, shape or direction SHALL fade and SHALL NOT move the card on.

#### Scenario: The wrong end

- **WHEN** the learner draws the right stroke from its other end
- **THEN** the stroke is refused and the card says to start from the other end

#### Scenario: A touch

- **WHEN** the finger touches the square without drawing a line, or a system gesture takes the touch away
- **THEN** it is not counted as a try

### Requirement: Three wrong tries are enough

After three wrong tries at one stroke the card SHALL draw that stroke itself and SHALL go on to the next one.

#### Scenario: The third miss

- **WHEN** the learner misses the same stroke for the third time
- **THEN** the stroke is drawn, the finger waits meanwhile, and the next stroke starts with three new tries

### Requirement: Missing strokes are added to a known character

The missing-strokes card SHALL open with half of the strokes drawn, SHALL hide the character in its word until it is finished, and SHALL NOT show an arrow.

#### Scenario: Finished

- **WHEN** the last missing stroke is drawn
- **THEN** the character appears in its word and the panel offers to continue

### Requirement: A drawing is never graded

A drawing SHALL NOT change the score, hearts, the run of right answers, mistakes, XP or review evidence, whatever is drawn.

#### Scenario: Every stroke was missed

- **WHEN** the card had to draw every stroke
- **THEN** the lesson's numbers are the same as before the card

### Requirement: A skipped drawing comes back once

A skipped drawing SHALL come back once, a few cards later and before the final checks, in front of an ordinary card. It SHALL NOT come back when no other card would stand between, or when it is skipped again.

#### Scenario: Skipped

- **WHEN** the learner skips a drawing on card 1 of 12
- **THEN** it is shown again before card 5, and card 5 follows it

### Requirement: A typed word is compared exactly and never graded

The type card SHALL show the word with an audio button, accept the phone's own keyboard, and compare the characters exactly, without spaces and marks. It SHALL NOT change the score, hearts, the run of right answers, mistakes, XP or review evidence. After the first wrong word it SHALL show the pinyin; after the third it SHALL write the word itself and go on.

#### Scenario: The keyboard is not switched yet

- **WHEN** the learner checks a word written in Latin letters
- **THEN** the card says to switch the keyboard and no try is counted

#### Scenario: No pinyin keyboard

- **WHEN** the learner says that the phone has no pinyin keyboard
- **THEN** the ordinary card is shown in the same place, and this phone gets no type card for 30 days

### Requirement: Blocks are a listening card

The blocks card SHALL play the phrase of the listening card it stands in for, at normal and at slow speed, and SHALL take an answer put together from syllables. It SHALL be graded, muted and reported as that listening card. A used block SHALL keep its place in the bank.

#### Scenario: The wrong order

- **WHEN** the learner checks a full line that is not the phrase
- **THEN** a heart is lost, the right phrase is shown, and the mistake is recorded for the listening card with the chosen blocks

#### Scenario: The learner cannot listen now

- **WHEN** the learner taps «I can't listen now»
- **THEN** the card is passed without a mistake, like every other listening card of this lesson

#### Scenario: A phrase that does not split

- **WHEN** a phrase has digits or letters, or its pinyin does not give exactly one syllable per character
- **THEN** the ordinary listening card is shown
