## MODIFIED Requirements

### Requirement: Neutral frame contract
The frame SHALL carry only stable keys: state, small and medium card, icon variant, action, whether a clock runs
to local midnight (`countdown`), and the recompute minute. It SHALL carry no platform resource id, intent, activity or account identifier. Every
client maps the keys to its own resources and SHALL pass the shared golden cases.

#### Scenario: Shared golden cases
- **WHEN** a client adapter projects the facts of each case in `home_presence_v1.json`
- **THEN** its frame equals the frozen frame, key for key

#### Scenario: Unknown key from a newer catalog
- **WHEN** a client meets a pose, line or icon key it does not know
- **THEN** it falls back to its default resource for that slot and never crashes

### Requirement: Presence state priority
The state SHALL be picked in this fixed order:
1. access: signed out, stale, foundation;
2. first lesson;
3. secured today: milestone, comeback, new streak, secured;
4. last hour: from 23:00 local time, for a streak that ends tonight while the countdown is open;
5. repair offer;
6. lesson paused, unless the learner is in a return band;
7. frozen yesterday, until the engine's evening step;
8. no streak, by return band;
9. otherwise the engine urgency.

#### Scenario: Secured today wins over the clock
- **WHEN** today is secured and the engine is in its late band
- **THEN** the state is in the secured family and no risk is shown

#### Scenario: Repair offer with a lost streak
- **WHEN** the streak is 0 and a Pro repair offer is open until today or later
- **THEN** the state is `repairable` and the line carries the streak that can be restored, also when a
  lesson was left open

#### Scenario: Freeze yesterday, risk tonight
- **WHEN** yesterday was kept by a freeze, today is not secured and the engine is in its evening band or
  later
- **THEN** the state is the engine urgency, and the calendar still marks yesterday as a freeze

#### Scenario: Open lesson after a long break
- **WHEN** a lesson was left open and the learner is in a return band
- **THEN** the state is `inactive_N`, and the tap opens the same lesson

#### Scenario: The last hour
- **WHEN** it is 23:00, the streak is 7, today is not secured, no freeze is in reserve and the countdown is
  open
- **THEN** the state is `last_hour`: the running time stands in place of the line, the number and the five
  days stay, and a lesson left open is what the tap returns to

#### Scenario: The last hour never breaks a rest
- **WHEN** the same learner has a rest or a quiet time tonight, or reminders are only switched off
- **THEN** a rest or a quiet time shows the ordinary state, and switched off reminders still show the last hour

### Requirement: Personal time, no fixed hours
Urgency SHALL come only from the engine's states and the learner's personal study minute. Inside study
time, the steps are 0.33, 0.66 and 0.85 of the span to midnight. No fixed clock hour SHALL raise the
urgency, except the last hour before local midnight (23:00) of a streak that ends tonight while the
countdown is open; the recompute minute SHALL then include 1380.

#### Scenario: No study time known
- **WHEN** the engine is in its neutral phase
- **THEN** the frame's recompute minute is empty, and the state changes only with a new snapshot, the
  local midnight or a learner action

#### Scenario: Study time reached
- **WHEN** the study minute is 1200 (20:00) and the local time is 19:59
- **THEN** the recompute minutes are 1200, 1280, 1359 and 1404, then midnight

#### Scenario: A streak that ends tonight
- **WHEN** no study time is known, the countdown is open, the streak has no freeze and it is 21:00
- **THEN** the recompute minute is 1380, and midnight after it
