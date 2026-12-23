# Spec Delta

## Purpose

When the Trial or Pro ends, the learner sees their own real result and an easy free way on instead of a threat.

## ADDED Requirements

### Requirement: The last Trial days show the learner's result

With 2 days left, on the last day and at the first opening after the end, the app SHALL show the words and lessons of the Trial days, taken from the learner's real progress. The number of messages SHALL NOT grow. The second button SHALL let the learner go on for free.

#### Scenario: The learner studied

- **WHEN** the last day comes and the learner has learned words during the Trial
- **THEN** the screen shows that number, the finished lessons and that Pro closes tomorrow

#### Scenario: The learner did not study

- **WHEN** no lesson was finished during the Trial
- **THEN** the app invites to one lesson and does not sell

#### Scenario: Russian number forms

- **WHEN** the counts are 1, 2, 5 and 21 in Russian
- **THEN** the words take the right form: слово, слова, слов, слово

#### Scenario: Google Play

- **WHEN** the screen is shown in the Play version
- **THEN** it has no payment button

### Requirement: The Pro ending notice is true and personal

A learner whose Pro does not renew by itself SHALL be told 3 days and 1 day before the end, and only 1 day before for a 10-day plan. The notice SHALL name the date and the words learned in that period.

#### Scenario: The payment repeats by itself

- **WHEN** the learner's subscription renews automatically
- **THEN** no ending notice is sent

#### Scenario: Extended in time

- **WHEN** the learner pays again after the first notice
- **THEN** the second notice for the old date is not sent
