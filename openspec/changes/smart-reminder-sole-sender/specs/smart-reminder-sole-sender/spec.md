## ADDED Requirements

### Requirement: Smart is the only study reminder

The server SHALL send study reminders only through Smart Reminder and SHALL NOT run the legacy daily course reminder, the evening goal/streak and unfinished-lesson reminders, the D1 recovery reminder or the Android study wake; the rating message, the weekly progress report and transactional notices SHALL keep working.

#### Scenario: Learner with an open goal in the evening

- **WHEN** the background scheduler runs for a learner who has not studied today
- **THEN** no legacy study message is sent, and only Smart may remind them

#### Scenario: Rating change

- **WHEN** a learner drops in the weekly rating
- **THEN** the rating message is still sent

### Requirement: Day-one admission

Smart admission SHALL review a held account on the next admission pass without a waiting period, so a new learner is covered from the first day.

#### Scenario: New account

- **WHEN** a new account in an open cohort with a reachable channel is held
- **THEN** the next admission pass admits it to Smart
