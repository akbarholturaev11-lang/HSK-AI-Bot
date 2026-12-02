## Purpose

Define account-local eligibility and unfinished-goal handling across the shared Smart reminder transports.

## ADDED Requirements

### Requirement: Ordinary daily eligibility
Ordinary Smart reminders SHALL become eligible on each local day with an unfinished daily goal and plan, including the first day after study and days with partial progress. Historical study intervals SHALL NOT postpone the first or later ordinary opportunity. Consent, ownership, access, pause, quiet hours and rollout gates SHALL take precedence. At most one channel SHALL own the account's local-day reminder.

#### Scenario: Daily opportunity for an infrequent learner
- **WHEN** an otherwise eligible learner studied yesterday on a one-day, two-day or longer rhythm and has an unfinished goal and plan
- **THEN** the scheduler can reserve today at the first available time in the manual, habit, saved, 21:00 local hierarchy.

#### Scenario: Partial progress and completed targets
- **WHEN** partial activity occurs before dispatch
- **THEN** the transport rechecks the goal and plan, allowing the existing reminder only while both remain unfinished and all delivery guards pass.

#### Scenario: Multiple destinations or unknown delivery
- **WHEN** multiple channels are available or an external attempt has an unknown outcome
- **THEN** frozen ownership prevents a second account-day job and an unknown external attempt cannot be replayed or moved to another channel.

#### Scenario: Learner away for a month
- **WHEN** a consenting learner remains eligible throughout a month-long break
- **THEN** each local day independently permits one ordinary reminder at the personal time, with the existing situation selection.

#### Scenario: Learner turns reminders off
- **WHEN** the learner turns reminders OFF or loses channel permission
- **THEN** the corresponding account or channel cannot send.
