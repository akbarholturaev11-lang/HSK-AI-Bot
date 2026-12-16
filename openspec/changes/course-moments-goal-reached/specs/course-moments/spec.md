## ADDED Requirements

### Requirement: Reaching the streak goal is a once-only moment with the credited XP

When an award credits the learner's streak goal XP, the server SHALL plan a `goal_reached` moment keyed `goal-reached:<streak start>:<n>` that carries the credited XP and only the goals larger than `n` as next choices. Every client SHALL show the XP from the payload and nothing else. Once `shown` is reported, the moment SHALL NOT be offered again.

#### Scenario: The 7-day goal is reached

- **WHEN** a learner with a 7-day goal completes a lesson on the seventh day of the streak and the server credits 35 goal XP
- **THEN** the lesson result carries `goal_reached` with key `goal-reached:<start>:7`, `xp` 35 and next choices 14, 30 and 50
- **AND** the client shows «Maqsadga yetdingiz!» with «+35 XP» and the CTA «Keyingi maqsad»

#### Scenario: Choosing the next goal

- **WHEN** the learner picks 14 on the next-goal screen
- **THEN** the goal is saved as 14 and `moment_completed` is recorded once with `action="goal"` and `goal=14`

#### Scenario: No XP, no moment

- **WHEN** the award credits no goal XP
- **THEN** no `goal_reached` moment is planned

### Requirement: A new longest streak is a once-only record moment

The server SHALL plan a `record` moment when the streak is 7 days or more and longer than the longest streak before the award, once per streak run, and not on the day the goal is reached.

#### Scenario: Day after the goal

- **WHEN** a learner whose longest streak was 7 reaches day 8
- **THEN** a `record` moment keyed `record:<day>:8` with `previous_longest` 7 is offered, and the client shows «Yangi rekord: 8 kun!»

#### Scenario: Once per run

- **WHEN** the same streak reaches day 9
- **THEN** no second record moment is planned

### Requirement: The same milestone on every client

The Telegram Mini App, the iPhone PWA and the Android app SHALL show a milestone in place of the daily moment on the day it is earned, and on the course home when it was earned elsewhere, with the same UZ / RU / TJ copy.

#### Scenario: Earned on another device

- **WHEN** the goal was reached in the Mini App and the learner opens the Android course home the same day
- **THEN** Android shows the goal reached moment once and reports `shown`
