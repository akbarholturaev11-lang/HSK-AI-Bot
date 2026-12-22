# Spec Delta

## Purpose

Small daily goals that give every learner something concrete to finish today, stay realistic for new and returning learners, and pay real rewards. The server decides everything and every client shows the same state.

## ADDED Requirements

### Requirement: The learner type decides how many quests are assigned

The server SHALL assign quests once per local day:

- 1 quest to a new learner and to a returning learner (8 or more idle days);
- 2 quests on a new learner's second day;
- 3 quests to every other learner.

The set SHALL stay the same for the whole local day, and a quest that can no longer be completed SHALL be replaced by one of the same slot.

#### Scenario: Regular learner

- **WHEN** a learner with an active streak opens the course on a new local day
- **THEN** the server returns 3 quests and the same 3 on every later request that day

#### Scenario: Returning learner

- **WHEN** a learner returns after 14 idle days
- **THEN** only 1 easy quest is assigned

### Requirement: Quests are drawn from real HSK AI activity

Each quest SHALL belong to a slot (easy, core, hard) and name a measurable action that HSK AI already records. Quests that overlap, such as two accuracy thresholds or two lesson counts, SHALL NOT be assigned together. A quest SHALL be assigned only when the learner can finish it today.

#### Scenario: No listening quest without listening cards

- **WHEN** a learner's current lesson has no listening card and listening is switched off
- **THEN** no listening quest is assigned

### Requirement: Progress and completion are counted by the server

Quest progress SHALL be counted from server-confirmed activity (lesson completion, XP awards, AI Voice and mistake review results), never from a client value. A completed quest SHALL be completed once, and a duplicate request SHALL NOT count twice.

#### Scenario: Two lessons

- **WHEN** a learner with a «2 lessons» quest completes the second lesson
- **THEN** the quest is complete, one chest becomes available, and a repeated completion request does not change it

### Requirement: Rewards are real and bounded

A chest SHALL give one of: XP, a streak freeze while the reserve is below its maximum, or tomorrow's reward. It SHALL NOT give a currency that does not exist in HSK AI. The reward SHALL be credited by the server when the chest is opened, once.

#### Scenario: Reserve full

- **WHEN** the freeze reserve is full and a chest would give a freeze
- **THEN** it gives XP instead

### Requirement: The set resets at local midnight

At the start of the learner's next local day, unfinished quests SHALL expire without penalty and a new set SHALL be assigned. The timer shown to the learner SHALL be the time left to local midnight.

#### Scenario: Evening

- **WHEN** it is 20:00 local time
- **THEN** the timer shows 4 hours
