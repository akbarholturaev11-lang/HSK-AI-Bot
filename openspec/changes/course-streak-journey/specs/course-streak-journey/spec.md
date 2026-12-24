## ADDED Requirements

### Requirement: A lost streak can be won back with lessons

While the streak journey is open for a learner, the server SHALL open a way back when a streak of at least `COURSE_STREAK_EARNBACK_MIN_STREAK` days breaks and no freeze covers the gap. The learner SHALL get the streak back after `COURSE_STREAK_EARNBACK_LESSONS` accepted lessons within `COURSE_STREAK_EARNBACK_DAYS` local days, the first one included. Practice SHALL keep the day but not count as a lesson.

#### Scenario: Three lessons in two days

- **WHEN** a 12-day streak broke and the learner finishes two lessons on the day of the return and one the next day
- **THEN** the streak is 14, the missed days are marked as returned in the calendar, and the lesson carries `earnback_done` with key `earnback-done:<day>` once

#### Scenario: The days are over

- **WHEN** the learner has finished two lessons and three days have passed
- **THEN** the way back closes, the new streak goes on from its own count, and nothing is announced

#### Scenario: Practice

- **WHEN** the learner only practises on a day of the way back
- **THEN** the day belongs to the streak and the number of lessons stays

#### Scenario: Pro repair

- **WHEN** a Pro learner uses the monthly repair while the way back is open
- **THEN** the way back closes and no later lesson restores anything a second time

### Requirement: Goals go on after 50 days and renew the flame

While the journey is open, the server SHALL accept the goals 75, 100, 150, 200, 250, 300 and 365 and credit 7 XP a day for each, once. While it is closed, a goal above 50 SHALL be refused with 422. A client SHALL show the flame in the colour of the last goal behind the learner and SHALL change it only after the learner's swipe, tap or key.

#### Scenario: Fifty days

- **WHEN** the streak reaches the goal of 50 days
- **THEN** 350 XP is credited, the learner renews the flame, and 75, 100 and 150 days are offered

### Requirement: The day of a return counts twice for ten minutes

While the journey is open, the first lesson after 8 or more days without study SHALL count twice, and so SHALL every lesson of the next 10 minutes by the server's clock. A repeated request SHALL credit nothing again, and the bonus SHALL NOT be multiplied with the 2× of Quests. The greeting SHALL be offered once, before that lesson, and no recap SHALL open by itself on that day.

#### Scenario: A lesson in the eleventh minute

- **WHEN** a lesson ends 11 minutes after the first one
- **THEN** it gives its ordinary XP

### Requirement: The streak window shows a month of the learner's own days

Every host SHALL read a month only for its own signed-in learner and SHALL refuse a future month. Study days, days kept by a freeze and days given back SHALL be told apart, also to a screen reader. When the month cannot be read, the window SHALL keep this week's days and offer to ask again.

#### Scenario: Closed

- **WHEN** the journey is closed for the learner
- **THEN** the month answers 404, the course map has no `streak_journey`, and the earlier streak page opens
