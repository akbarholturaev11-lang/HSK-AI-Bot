# Spec Delta

## Purpose

A longer goal that gathers the daily chests into a month and ends with something to keep.

## ADDED Requirements

### Requirement: The month counts opened daily chests

The server SHALL count the learner's opened daily chests of the local calendar month, at most two for one day. Points SHALL NOT carry over.

#### Scenario: Full day

- **WHEN** the learner opens `first` and `all` on the 5th
- **THEN** the month grows by two

### Requirement: Twenty chests give the month badge

At 20 the server SHALL give the month badge once and offer its screen once. Falling short SHALL NOT take anything away.

#### Scenario: Badge

- **WHEN** the 20th chest of the month is opened
- **THEN** the badge screen follows the reward once and the page shows the badge in colour
