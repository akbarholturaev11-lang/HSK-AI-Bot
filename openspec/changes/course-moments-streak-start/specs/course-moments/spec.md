## ADDED Requirements

### Requirement: A new streak is marked by one ignition moment

When an award starts a learner's streak at 1, the system SHALL return a single `ignite` moment, with its trigger and whether to ask for the streak goal, in the gamification snapshot and the course map. This SHALL last until the learner's local day ends or a client reports it shown. It SHALL NOT be returned again after that.

#### Scenario: Comeback after a long break

- **WHEN** a learner whose last activity was 12 days ago completes a lesson
- **THEN** the response carries `moment.kind = "ignite"`, `trigger = "comeback"` and `ask_goal = true`
- **AND** after the client reports it shown, neither the next award that day nor the course map returns it

#### Scenario: Continuing streak

- **WHEN** a learner with a 4-day streak completes the first lesson of the day
- **THEN** no moment is returned and the ordinary flame screen is shown

### Requirement: The streak goal is saved from the moment

The streak goal chosen in the moment SHALL be saved through the existing preferences call. That call SHALL record `moment_completed` with the chosen value and SHALL change nothing else.

#### Scenario: Goal picked after ignition

- **WHEN** the learner picks 14 days and confirms
- **THEN** `streak_target_days = 14` is saved and one `moment_completed` event with `goal = 14` is recorded
