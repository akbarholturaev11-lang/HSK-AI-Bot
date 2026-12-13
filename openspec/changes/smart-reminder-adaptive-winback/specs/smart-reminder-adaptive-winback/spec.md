## ADDED Requirements

### Requirement: Rhythm-aware reminder situations

A Smart study reminder SHALL classify the learner's rhythm from verified study days of the last 28 local days and SHALL use the `slipping` situation for a learner who studied on three or more days the previous week and fewer this week, and the `habit` situation for an intermittent learner, while a lapse of eight or more days keeps `long_break` and a live streak at risk keeps `streak`.

#### Scenario: A habit is slipping

- **WHEN** a learner studied on four days last week and on one day this week, and has no streak at risk
- **THEN** the reminder uses a `slipping` variant and opens the next lesson

#### Scenario: An intermittent learner

- **WHEN** a learner studies on one to three days a week and was last seen three days ago
- **THEN** the reminder uses a `habit` variant instead of `comeback`

#### Scenario: A lapsed learner

- **WHEN** the last study day was eight or more days ago
- **THEN** the reminder keeps the `long_break` copy and the ordinary daily cadence

### Requirement: Outcome by situation

The Admin PWA Smart readout SHALL show, for the last 30 local days, the number of reminders that reached a channel per situation and how many of them were followed by verified study, and SHALL mark the readout as off when analysis observation is disabled.

#### Scenario: Owner compares messages

- **WHEN** the owner opens the Smart notification drawer
- **THEN** each situation shows reminders, verified study after the reminder and its share, with Admin custom text as its own row
