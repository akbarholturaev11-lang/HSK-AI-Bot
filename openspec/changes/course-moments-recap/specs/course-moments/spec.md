## ADDED Requirements

### Requirement: The course home offers a weekly and a monthly recap

The server SHALL offer a recap as the course home's moment when no pending moment and no year in review is offered: on a Monday for the week that ended the day before (key `week:<monday of that week>`), and on the 1st for the month that ended the day before (key `month:<yyyy-mm>`, preferred when the 1st is a Monday). The moment SHALL carry `kind: "recap"`, `period`, `start`, `end` and the learner's own `days`, `lessons`, `xp`, `words` and `longest_streak` for that period.

#### Scenario: A Monday after a week with lessons

- **WHEN** a learner who studied on 7, 8 and 10 December 2026 opens the course home on Monday 14 December 2026
- **THEN** the map's moment is the recap `week:2026-12-07` for 7 to 13 December with `days` 3

### Requirement: The recap is offered once and only after real study

The server SHALL offer the recap only when the learner studied on at least 2 days of the period, only until a client reports it shown, and not on a day the year in review was shown.

#### Scenario: One day studied

- **WHEN** the learner studied on only one day of that week
- **THEN** no recap is offered

#### Scenario: The year was shown today

- **WHEN** the learner was shown the year in review earlier that Monday
- **THEN** no recap is offered that day

### Requirement: The recap is drawn with the year's story cards on every host

The Telegram Mini App, the PWA and Android SHALL draw the recap as story cards: the period's label, the non-zero facts (the streak only when it is 2 days or more) and a share card, with the copy in UZ, RU and TJ, and SHALL report `shown`, `share`, `close` and `done` with the card. The server SHALL record `moment_shown` once and `moment_completed` with `kind: "recap"` and `period`.

#### Scenario: Reported once

- **WHEN** a client reports `shown` twice and `share` twice from the same card for `week:2026-12-07`
- **THEN** one `moment_shown` and one `moment_completed` share event are recorded, and the recap is not offered again
