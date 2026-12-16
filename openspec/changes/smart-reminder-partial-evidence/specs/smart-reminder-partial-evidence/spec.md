## ADDED Requirements

### Requirement: Partial evidence never silences ordinary reminders

In ordinary (observed) mode, when the observed reader supplied bounded positive evidence for the account and window, a Smart study reminder SHALL NOT be refused because the strict lesson/practice verifier could not corroborate some history rows. Strict calibrations without that evidence SHALL keep refusing with `cadence_source_coverage_limited`.

#### Scenario: Voice session in the history

- **WHEN** a learner's last 30 days contain a voice session, a mistake review or a lesson of a previous level, and the learner has not studied today
- **THEN** today's reminder is eligible at the personal time

#### Scenario: Study today from any source

- **WHEN** the observed reader sees learning today, including a voice session
- **THEN** today's reminder is suppressed with `personal_cadence_cooldown`

### Requirement: Habit time learns from corroborated days

The habit time SHALL be voted from corroborated lesson/practice study days even when other history rows are uncorroborated or of an unsupported type. A truncated or unknown history window SHALL keep the saved or default time.

#### Scenario: Learner who also uses voice

- **WHEN** a learner completed lessons at about 20:00 on two days and also has voice sessions
- **THEN** the reminder time adapts to about 20:00 instead of staying at 21:00
