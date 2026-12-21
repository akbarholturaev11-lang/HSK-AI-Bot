## ADDED Requirements

### Requirement: A planned moment reaches the learner on any supported path

A moment planned by an award SHALL be offered in two places:

- in the lesson result of every lesson path that can produce that award, including the first lesson started from onboarding;
- on the course home until the learner's local day ends or it is acknowledged.

The server SHALL record when a planned moment expires unshown, so undelivered moments can be counted by platform and path. The once-only rule SHALL not change.

#### Scenario: First lesson from onboarding

- **WHEN** a new learner finishes the first lesson that onboarding opened, on the Telegram Mini App
- **THEN** the ignition moment is shown after the lesson result

#### Scenario: Expired unshown

- **WHEN** a learner's local day ends while an ignition is still pending
- **THEN** one expiry fact with platform and path is recorded and the moment is not offered later

### Requirement: Goals continue as a ladder after 50 days

After a goal is reached, the next-goal choices SHALL be the next three rungs larger than the reached goal, taken from 7, 14, 30, 50, 75, 100, 150, 200, 250, 300 and 365. Each rung above 50 SHALL credit 7 XP per day of the rung when reached (owner decision D3). The first goal picked on day one of a first streak SHALL offer only 7, 14 and 30.

#### Scenario: 50 days reached

- **WHEN** a learner reaches the 50-day goal
- **THEN** the next-goal screen offers 75, 100 and 150 with their XP

#### Scenario: Day one

- **WHEN** a learner picks a goal right after the first ignition
- **THEN** only 7, 14 and 30 are offered

### Requirement: Ladder days look like milestones

The daily streak moment SHALL use its milestone style on these streak days: 3, 7, 14, 30, 50, 75, 100, 125, 150, 200, 250, 300 and 365. It SHALL use the same priority rules as today, and SHALL not add a second moment.

#### Scenario: Day 100

- **WHEN** the streak reaches 100 with no goal or record moment that day
- **THEN** the daily streak moment uses the milestone style

### Requirement: A comeback day keeps the lesson end short

On the day of a comeback ignition (8 or more idle days), the lesson-end chain SHALL show at most the ignition and the goal step. The week or month recap and any Trial offer SHALL wait for a later day.

#### Scenario: Return after two weeks

- **WHEN** a learner returns after 14 idle days and finishes a lesson on a Monday
- **THEN** the ignition and goal step are shown and the weekly recap is not shown that day
