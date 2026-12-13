## ADDED Requirements

### Requirement: Fast, continuous habit time

The approved Smart habit preset SHALL learn a study time from two study days within one 60-minute window, SHALL vote with the latest seven study days and require at least half of them, and SHALL resolve equally strong clusters to the one with the newest study day.

#### Scenario: Second study day

- **WHEN** a learner studied at 20:10 and 20:40 on two days
- **THEN** the next reminder uses the learned evening time instead of 21:00

#### Scenario: Changed routine

- **WHEN** a learner who studied at 21:00 for weeks studies at about 08:00 on four of the latest seven study days
- **THEN** the reminder time moves to the morning

### Requirement: No personal-gap wait

In ordinary mode a Smart study reminder SHALL be eligible on every local day without study, within one per day and seven per week, regardless of the learner's usual gap between study days.

#### Scenario: Every third day learner

- **WHEN** a learner studies every third day and studied yesterday
- **THEN** today is eligible for a reminder
