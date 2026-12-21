# Spec Delta

## Purpose

In-lesson feedback that keeps a learner engaged without slowing them down. It covers short beats for correct runs, a progress bar that warms with the run, a personal best run, a perfect-lesson reaction and a calm line on early mistakes. It is the same on the Telegram Mini App, the iPhone PWA and Android.

## ADDED Requirements

### Requirement: Correct-run beats appear at fixed counts and never block input

The lesson SHALL show a run beat when the current run of correct answers reaches 5, 10, 15, 20 or 25. In a lesson with more than 25 graded cards, it SHALL also show a beat at every later multiple of 5. A beat SHALL appear inside the answer feedback bar, last at most 1.2 seconds and never delay or lock the next input. Its only character SHALL be the Panda. With reduced motion, the beat SHALL be shown without movement.

#### Scenario: Fifth correct answer in a row

- **WHEN** a learner answers the fifth card in a row correctly
- **THEN** the feedback bar shows one short run line with «5» for at most 1.2 seconds
- **AND** the Continue button works at once

#### Scenario: No overlay

- **WHEN** any run beat is shown
- **THEN** no full-screen overlay appears and no character other than the Panda is drawn

#### Scenario: Sixth correct answer

- **WHEN** the run reaches 6
- **THEN** no beat is shown

### Requirement: The lesson progress bar shows the run's heat

The lesson progress bar SHALL show four heat levels from the current correct run:

- neutral below 3;
- warm from 3;
- hot from 5;
- burning from 10.

A wrong answer SHALL return it to neutral. The screen-edge glow SHALL no longer be shown.

#### Scenario: Heat rises and resets

- **WHEN** the run goes 0, 3, 5, 10 and then a wrong answer comes
- **THEN** the bar shows neutral, warm, hot, burning and then neutral again

### Requirement: A broken run of five or more is named once, quietly

When a wrong answer ends a run of 5 or more, the wrong-answer feedback SHALL add one short secondary line, with the verdict and the correction unchanged. It SHALL add no overlay and no sound beyond the existing wrong-answer sound.

#### Scenario: A run of seven breaks

- **WHEN** the learner answers wrongly after 7 correct answers in a row
- **THEN** the feedback bar shows the usual verdict and correction plus one short line about the lost run

### Requirement: The learner's best run is kept by the server and celebrated once per lesson

The server SHALL keep each learner's longest run of correct answers in one lesson, and SHALL return it with the course progress. A lesson completion SHALL report its longest run. The server SHALL accept the reported run only when it is at most the number of graded cards. When the current run exceeds a saved best of 10 or more, the lesson SHALL show one "new best run" beat, at most once per lesson.

#### Scenario: Beating a best of 12

- **WHEN** a learner whose best run is 12 reaches 13 correct answers in a row
- **THEN** one "new best run" beat is shown in the feedback bar
- **AND** the beats at 14 and later in that lesson are ordinary run beats only

#### Scenario: Saved after the lesson

- **WHEN** that lesson completes with a longest run of 15
- **THEN** the next course progress returns a best run of 15

#### Scenario: Impossible value

- **WHEN** a completion reports a longest run of 40 for 20 graded cards
- **THEN** the server keeps the previous best run

### Requirement: A perfect lesson has its own reaction

A lesson completed with zero mistakes and at least 5 graded cards SHALL show a distinct perfect-lesson reaction in the lesson result, before any streak moment. It SHALL be based only on the server-confirmed result.

#### Scenario: No mistakes

- **WHEN** a lesson of 12 graded cards ends with 0 mistakes
- **THEN** the result shows the perfect-lesson reaction once, then the usual chain continues

### Requirement: Early mistakes get one calm line

The first wrong answer SHALL get one calm Panda line in the feedback bar in two cases:

- in each of a learner's first three completed lessons;
- in the first lesson after a comeback (8 or more idle days).

It SHALL be shown at most once per lesson, and grading SHALL not change.

#### Scenario: First mistake of a new learner

- **WHEN** a learner on their second lesson makes the first mistake
- **THEN** the feedback bar shows the calm line once, with the usual correction

### Requirement: The run continues through the day's lessons

A correct-answer run SHALL continue from one lesson into the learner's next lesson on the same local day. A wrong answer SHALL reset it, and so SHALL the start of a new local day. The server SHALL keep the current run with its local day, return them with the course progress, and accept a new value only from a completed lesson.

#### Scenario: Second lesson of the day

- **WHEN** a learner ends a lesson with a run of 8 and starts another lesson the same local day
- **THEN** the first correct answer of the new lesson makes the run 9

#### Scenario: Next day

- **WHEN** the same learner starts a lesson on the next local day
- **THEN** the run starts from 0

### Requirement: Quitting a lesson shows the real time left

When the learner tries to leave a lesson before its end, the lesson SHALL show a prompt with:

- the Panda in a sad pose;
- the remaining time in whole minutes, estimated from the remaining cards (at least 1);
- «Davom etish» as the primary action and «Chiqish» as the secondary one.

Leaving SHALL keep the saved lesson progress.

#### Scenario: Six cards left

- **WHEN** a learner presses back with six cards left and an average of 20 seconds per card
- **THEN** the prompt says that about 2 minutes are left, and «Davom etish» returns to the same card

### Requirement: Listening can be skipped for the current lesson

A listening card SHALL offer a skip that turns off listening cards for the rest of the current lesson only, as the speaking skip already does. A skipped card SHALL not count as a mistake.

#### Scenario: Learner on a bus

- **WHEN** the learner taps the listening skip
- **THEN** no further listening card appears in this lesson, and the next lesson includes listening again

### Requirement: The lesson result shows three real numbers

The lesson result SHALL show a short end beat, then:

- the Panda;
- a one-word headline;
- three cards: the XP credited by the server, the accuracy, and the time spent.

Each card SHALL carry a one-word label chosen by its value. Two or three Panda variants SHALL exist per outcome band. The existing moment chain SHALL follow unchanged.

#### Scenario: 92 % in 5:34

- **WHEN** a lesson ends with 37 XP credited, 92 % accuracy and 5:34
- **THEN** the cards show 37, 92 % and 5:34 with labels from the accuracy and time bands, and the daily streak moment follows
