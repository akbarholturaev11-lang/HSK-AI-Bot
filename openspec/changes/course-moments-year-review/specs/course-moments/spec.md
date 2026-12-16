## ADDED Requirements

### Requirement: The year in review shows only the learner's own numbers

The server SHALL compute the year in review on read from the learner's own course activity, and every number on a card SHALL come from that computation. A card whose value is zero SHALL NOT be shown. The review endpoints SHALL be read-only and SHALL return no review outside the window from December 20 to January 10.

#### Scenario: Numbers from the learner's own rows

- **WHEN** a learner with 3 active days, 3 lessons and 60 XP in 2026 opens the year in review on December 21
- **THEN** the review returns key `year:2026`, days 3, lessons 3 and XP 60
- **AND** no other learner's activity changes those numbers

#### Scenario: Outside the window

- **WHEN** the review is requested on December 10
- **THEN** no review is returned and nothing is written

#### Scenario: A zero is skipped

- **WHEN** the learner learned no new words this year
- **THEN** the words card is not shown and the share card's tiles are the first four non-zero facts

### Requirement: The year in review is offered once on the course home

The course home SHALL offer the moment `year:YYYY` only inside the window and only when the learner has 3 or more active days in the year, and only after any pending streak ignition. Once `shown` is reported it SHALL NOT be offered again. Share reports SHALL be recorded once per card; close and done once.

#### Scenario: Too few active days

- **WHEN** a learner with 2 active days opens the course home on December 22
- **THEN** no year moment is offered

#### Scenario: Shown once

- **WHEN** the client reports `shown` for `year:2026`
- **THEN** the course home no longer offers it, and `moment_shown` is recorded once with `kind="year"`

#### Scenario: Share from a card

- **WHEN** the learner shares from the XP card twice
- **THEN** `moment_completed` with `action="share"` and `card="xp"` is recorded once

### Requirement: The same story on every client

The Telegram Mini App, the iPhone PWA and the Android app SHALL show the same cards in the same order with the same UZ / RU / TJ copy: intro, the non-zero facts, level, reveal (opened by a swipe up), persona and share.

#### Scenario: Russian plural

- **WHEN** a Russian-speaking learner has 21 active days
- **THEN** the days card reads «В этом году вы занимались 21 день.»
