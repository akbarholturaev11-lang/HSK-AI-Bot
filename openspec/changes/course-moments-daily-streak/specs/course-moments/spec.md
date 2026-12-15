## ADDED Requirements

### Requirement: Every streak day after a lesson is shown in the moments layout

When a completed lesson extends the learner's streak to `n` and no server ignition moment takes over, the web course SHALL show the moments layout already lit. The count SHALL roll from `n - 1` to `n`, the panda SHALL type the day's line, and the week SHALL mark only the server's active days, with today last. The client SHALL NOT report anything to the server for this screen.

#### Scenario: Sixth day in Russian

- **WHEN** a learner completes a lesson and the server returns `streak = 6`, `previous_streak = 5` and `streak_updated = true`
- **THEN** the screen shows 5 rolling to 6, the label «дней в ударе!», the line «Горжусь вами!» and the button «Я вернусь!»
- **AND** no preferences call is sent

#### Scenario: Second day

- **WHEN** the streak becomes 2
- **THEN** the line is «Qaytishingizni bilardim! Ertaga ham kutaman.» in Uzbek and the button is «Qaytaman!»

#### Scenario: Checkpoint lesson

- **WHEN** the completed lesson is a checkpoint and the learner presses the button
- **THEN** the existing next step opens: the next part, or for a free learner the access boundary

#### Scenario: Day already counted

- **WHEN** the server returns `streak_updated = false` or a duplicate completion
- **THEN** no streak screen is shown
