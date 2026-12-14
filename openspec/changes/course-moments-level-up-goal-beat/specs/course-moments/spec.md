## ADDED Requirements

### Requirement: The award reports the daily goal crossing

The XP award SHALL include `daily_goal_reached` with the learner's resolved daily goal (`goal`) and today's XP after the award (`xp`) when this award took today's XP from below the goal to the goal or above, and SHALL set it to null otherwise.

#### Scenario: The second lesson of the day reaches the goal

- **WHEN** a learner with a daily goal of 30 XP has 20 XP today and completes a lesson that awards 20 XP
- **THEN** the award reports `daily_goal_reached` as `{goal: 30, xp: 40}`

#### Scenario: A later lesson the same day

- **WHEN** the same learner completes another lesson that day
- **THEN** the award reports `daily_goal_reached` as null

### Requirement: The lesson result shows the daily goal beat

The Telegram Mini App, the PWA and Android SHALL show a short beat with «Bugungi maqsad bajarildi!» / «Цель на сегодня выполнена!» / «Мақсади имрӯза иҷро шуд!» and the server's `xp` and `goal` when a lesson completion reports `daily_goal_reached`, and SHALL show nothing when it is missing, not positive or below the goal.

#### Scenario: A completion with the crossing

- **WHEN** a lesson completion reports `daily_goal_reached` `{goal: 30, xp: 40}` in Uzbek
- **THEN** the beat reads «Bugungi maqsad bajarildi!» with «40 / 30 XP»

### Requirement: Finishing a level opens a level-up moment

When the lesson that finishes a level reports a released next level, the Telegram Mini App and the PWA SHALL show a full-screen moment with the panda and «{level} ochildi!» / «Открыт {level}!» / «{level} кушода шуд!», and SHALL keep the old level card when the moment cannot be drawn or the next level is pending release.

#### Scenario: HSK 1 finished

- **WHEN** the last HSK 1 lesson completes and the server reports `next_level` `hsk2` in Russian
- **THEN** the moment reads «Открыт HSK 2!» and its button continues to the streak screen or the course
