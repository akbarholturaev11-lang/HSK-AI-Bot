## ADDED Requirements

### Requirement: Starter 0 counts as a study day once

The first completion of Starter 0 SHALL be credited through the same award as a lesson, with the reference `foundation:starter0_hsk1:v1`, and the answer SHALL carry the award's snapshot. A repeated completion from any client SHALL credit nothing and SHALL return the current snapshot.

#### Scenario: A learner who starts from zero

- **WHEN** a new learner finishes Starter 0
- **THEN** the streak is 1, the snapshot offers `ignite` with the trigger `first`, and the client shows it before the first lesson opens

#### Scenario: Sent again

- **WHEN** the same completion arrives again or from another device
- **THEN** no XP and no day are added, and `ignite` is offered only while no client has shown it

#### Scenario: The next lesson that day

- **WHEN** the learner finishes lesson 1 the same day
- **THEN** the streak stays 1 and the day-1 screen does not return

### Requirement: The first finished lesson ends with the day-1 streak alone

After a learner's very first finished lesson the clients SHALL NOT show an ad, a Pro offer, the widget offer or the widget look's unlock screen. The first look SHALL still be unlocked that day, and its screen SHALL be offered after the day's next award.

#### Scenario: Two lessons on the first day

- **WHEN** the learner finishes a first and then a second lesson on the first day
- **THEN** `widget_looks.moment_key` is null after the first and `widget-look:<day>` after the second
