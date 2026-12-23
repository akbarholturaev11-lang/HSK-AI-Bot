# Spec Delta

## Purpose

The daily plan on top of Course is the only daily list. Finishing its tasks earns at most two chests, opened in the same card.

## ADDED Requirements

### Requirement: The plan earns at most two chests a day

The server SHALL offer the chest `first` when the learner finishes the first task of the day's plan, and the chest `all` when every task the learner can open is finished. A task that is locked or needs an ad SHALL NOT hold `all` back. The server SHALL NOT create any other daily list, picker or counter.

#### Scenario: First task

- **WHEN** the learner finishes the first of four tasks
- **THEN** the chest `first` is ready and the plan still shows the same four tasks

#### Scenario: The rest is locked

- **WHEN** two of four tasks are finished and the other two are locked
- **THEN** the chest `all` is ready

### Requirement: Rewards are fixed

`first` SHALL give 5 XP. `all` SHALL give one streak freeze, or 10 XP when the reserve is full. When both are ready at the same time one opening SHALL give both. A chest SHALL NOT change the streak.

#### Scenario: One task in the plan

- **WHEN** the plan has one task and it is finished
- **THEN** one opening gives 5 XP and the reward of `all`

#### Scenario: Reserve full

- **WHEN** `all` is opened and the reserve is full
- **THEN** it gives 10 XP

### Requirement: A chest is given once

The server SHALL credit a chest once for its local day, also when the request is repeated or two requests arrive together, and when the plan is rebuilt during the day.

#### Scenario: Two requests at once

- **WHEN** two devices open the same chest at the same moment
- **THEN** one reward is credited and both see the chest as opened

### Requirement: The card has one main button

While a chest is ready the card SHALL show it on the finished step and its only main button SHALL open the chest, also when the plan is finished. After opening, the button SHALL lead to the next task.

#### Scenario: Plan finished

- **WHEN** the last task is finished and `all` is not opened
- **THEN** the card shows the button that opens the chest

### Requirement: The flag keeps today's look

While the flag is off for a learner, the card, Course, the menu and the 2026 badge SHALL look and work as before.

#### Scenario: Flag off

- **WHEN** a learner outside the allowlist finishes a task
- **THEN** no chest, tile or page appears and the server sends no quest state
