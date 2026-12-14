## ADDED Requirements

### Requirement: A freeze keeps a streak when the reserve covers the whole gap

The server SHALL keep a reserve of 0 to 2 streak freezes per learner. When a learner studies after missing days and the reserve covers every missed day, the server SHALL use one freeze per missed day, continue the streak and plan a once-only `freeze_used` moment keyed `freeze-used:<day>`. When the reserve does not cover the whole gap, the streak SHALL break and the reserve SHALL stay.

#### Scenario: One missed day with one freeze

- **WHEN** a learner with a 5-day streak and 1 freeze misses one day and studies the next
- **THEN** the streak becomes 6, the reserve becomes 0, and the lesson result carries `freeze_used` with key `freeze-used:<day>`
- **AND** the client shows «Muzlatish seriyangizni saqlab qoldi!» with the missed day in ice in the week row

#### Scenario: A gap longer than the reserve

- **WHEN** a learner with 1 freeze misses two days
- **THEN** the streak restarts at 1 and the freeze is kept

### Requirement: A completed week earns a freeze

The server SHALL add one freeze, up to 2, on the day a streak run reaches 7 days, and every client SHALL show «+1 muzlatish» on that day.

#### Scenario: The seventh day

- **WHEN** a learner with no freezes reaches a 7-day streak
- **THEN** the award returns `freeze_earned` 1 and the reserve becomes 1

### Requirement: A Pro learner can repair one break a month

The server SHALL offer a paid learner one repair per calendar month within 48 hours after the missed day ends, and SHALL restore the streak only when the learner sends `streak_repair: true` on the preferences call. Free learners and requests outside the window SHALL get 409 `streak_repair_unavailable`.

#### Scenario: Pro repair

- **WHEN** a paid learner's 9-day streak broke two days ago and they press «Tiklash»
- **THEN** the streak is 9 again, the offer disappears, and the next lesson makes it 10

#### Scenario: Free learner

- **WHEN** a free learner sends `streak_repair: true`
- **THEN** the server answers 409 and nothing changes

### Requirement: The path chest gives a freeze while the reserve has room

Each hundred XP SHALL open one chest. The chest SHALL give one freeze (`reward_type: "freeze"`) while the reserve is below 2 and XP otherwise, and every client SHALL show «+1 muzlatish» for a freeze. Snapshots SHALL NOT carry `energy`.

#### Scenario: Chest with room in the reserve

- **WHEN** a learner with 0 freezes opens a ready chest
- **THEN** the reserve becomes 1, no XP is added, and the same chest cannot be opened again
