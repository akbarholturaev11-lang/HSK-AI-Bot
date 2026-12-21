# Spec Delta

## Purpose

A reward the learner earns today but can only use tomorrow, so the next day has a reason to open the course. It is real (server-credited XP), once a day, and the same on every client.

## ADDED Requirements

### Requirement: The first lesson of a day earns one reward for tomorrow

When the server setting `COURSE_TOMORROW_REWARD_ENABLED` is on, the first completed lesson of a local day SHALL create one locked reward. It SHALL be valid only on the learner's next local day. Its default kind is double XP on the first lesson of that day (owner decision D7). At most one SHALL exist at a time, and it SHALL expire unused at the end of that day.

#### Scenario: Earned on Tuesday

- **WHEN** a learner completes the first lesson on Tuesday
- **THEN** the result shows a locked reward that opens on Wednesday, and a second lesson on Tuesday creates no second reward

#### Scenario: Used on Wednesday

- **WHEN** the learner completes the first lesson on Wednesday
- **THEN** the server credits double the lesson XP once, the reward is marked used, and Wednesday's first lesson earns Thursday's reward

#### Scenario: Missed day

- **WHEN** the learner does not study on Wednesday
- **THEN** the reward expires and nothing is credited later

### Requirement: Every client shows the same reward state

The course progress SHALL return `tomorrow_reward` `{kind, opens_on, state}`, where `state` is `locked`, `ready`, `used` or `expired`, or `null`. The lesson result and the course home SHALL show it in the Telegram Mini App, the iPhone PWA and Android with short UZ / RU / TJ copy. Older clients SHALL ignore the field.

#### Scenario: Course home on Wednesday morning

- **WHEN** the learner opens the course home on Wednesday before any lesson
- **THEN** the reward is shown as ready, with one short line
