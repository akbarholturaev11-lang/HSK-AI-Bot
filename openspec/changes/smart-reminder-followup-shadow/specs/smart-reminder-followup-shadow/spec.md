## ADDED Requirements

### Requirement: Follow-up decisions are measured before any delivery

For each study job whose reminder used the `slipping` copy, the system SHALL record exactly one shadow decision three hours after the first delivered contact: a candidate when the learner has not studied since, has not ignored three days in a row, has not turned reminders off or paused them, and the due time is before 22:00 local, outside quiet hours and within the local day; otherwise a suppression with its reason. It SHALL NOT send anything.

#### Scenario: Slipping learner who has not studied

- **WHEN** a slipping reminder was delivered at 18:00 local and the learner has not studied by 21:00
- **THEN** one `followup_shadow_candidate` fact is recorded at 21:00 and no message, job or attempt is created

#### Scenario: Learner studied after the first contact

- **WHEN** the learner completed a lesson 40 minutes after the first contact
- **THEN** one `followup_shadow_suppressed` fact with reason `studied_since_contact` is recorded
