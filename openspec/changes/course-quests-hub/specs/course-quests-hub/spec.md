# Spec Delta

## Purpose

One page for the goals longer than a day: the week and the month.

## ADDED Requirements

### Requirement: The page shows only the month and the week

The Quests page SHALL show the month and the weekly quest. It SHALL NOT show the day's tasks, their state or the day's XP.

#### Scenario: Opened after a lesson

- **WHEN** the learner opens the page after finishing a task
- **THEN** they see the month and the week, and the daily list stays only on Course

### Requirement: The weekly quest is shared with the Panda

The weekly quest SHALL be one XP goal for the learner and the Panda together. The page SHALL show both shares and tell the Panda's pace. The week SHALL follow the learner's local calendar, and its chest SHALL be given once.

#### Scenario: Goal reached

- **WHEN** both shares together reach the goal
- **THEN** the weekly chest is ready on the page

### Requirement: The way in covers nothing

Course SHALL show the chest tile in the place of the 2026 badge and the badge under it. They SHALL NOT cover a Panda, a lesson node or its label at any scroll position. The tile and the page SHALL appear together. The bottom menu and Practice SHALL NOT change.

#### Scenario: Narrow phone

- **WHEN** Course is scrolled from top to bottom at 320 px
- **THEN** the tile and the badge cover no Panda, node or label

### Requirement: A friend can take the Panda's place

While a week is shared with a friend (`course-friends`, `course-friend-quest`), the weekly quest SHALL show the friend's share instead of the Panda's, and its chest SHALL be the same weekly chest, given once to each. When the shared week ends early, the learner's own week with the Panda SHALL be shown again with everything they earned in it.

#### Scenario: The friend leaves

- **WHEN** a shared week ends early
- **THEN** the page shows the week with the Panda, and the weekly chest can still be earned once

### Requirement: A lesson today doubles tomorrow's first lesson

The first lesson of a local day SHALL give its XP twice when the learner finished a lesson on the day before. This SHALL happen once a day and SHALL be told on the day before. The second half SHALL NOT move the streak or count as study. Missing a day SHALL cost nothing.

#### Scenario: Two days in a row

- **WHEN** a learner finished a lesson yesterday and finishes the first lesson of today
- **THEN** its XP is given twice, the result says «2× XP», and the next lesson of today gives its ordinary XP

#### Scenario: Two lessons at the same moment

- **WHEN** two first lessons of the day finish at the same moment
- **THEN** only one of them is doubled

#### Scenario: A missed day

- **WHEN** the learner had no lesson yesterday
- **THEN** today's first lesson gives its ordinary XP, and the page offers the reward for tomorrow again
