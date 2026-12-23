# Spec Delta

## Purpose

A longer goal that gathers the day's quests into a month, so one missed day does not erase progress and the month ends with something to keep.

## ADDED Requirements

### Requirement: Each completed quest adds one point to the month

The server SHALL add one point to the learner's monthly challenge for every completed daily quest, once per quest. The month SHALL follow the learner's local calendar, and points SHALL NOT carry over.

#### Scenario: Three quests in a day

- **WHEN** a learner completes all three quests on the 5th
- **THEN** the month shows 3 more points

### Requirement: The month ends with a badge at a fixed threshold

The threshold SHALL be set per month by the server (default 20 points). Reaching it SHALL award the month badge once and plan a once-only moment. Reaching half of it SHALL plan one short midway beat. Falling short SHALL NOT remove anything.

#### Scenario: Badge

- **WHEN** a learner reaches the threshold on the 18th
- **THEN** the month badge is awarded, the badge moment is offered once, and later points still count for the record

### Requirement: Previous months stay visible

The Quests tab SHALL show the month's badge row for the current year, with earned badges in colour and the rest greyed.

#### Scenario: Two badges

- **WHEN** a learner earned October and November
- **THEN** those two are coloured and December shows its progress
