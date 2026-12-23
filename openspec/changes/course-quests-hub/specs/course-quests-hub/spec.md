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
