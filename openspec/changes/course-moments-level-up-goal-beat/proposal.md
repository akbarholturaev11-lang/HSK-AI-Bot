# Proposal

## Why

Execution queue T8 (ALR-21). Two moments already exist in a plainer form: the lesson that finishes an HSK level shows the old "level" card, and reaching the daily XP goal passes without a word. The owner wants the level-up as its own full-screen moment with the panda, and a short beat the first time today's XP reaches the daily goal, with only the server's numbers.

## What Changes

- **Server.** The XP award adds `daily_goal_reached: {goal, xp}` on the award that first takes today's XP from below the learner's daily goal (`daily_goal_xp`, or the goal derived from the daily minutes) to the goal or above, and `null` otherwise. Today's XP only grows, so this happens at most once a day; a duplicate award never sets it.
- **Web (Telegram Mini App and PWA, one module).**
  - `HSKMoments.levelUp(label)` draws a full-screen moment with the panda: «{level} ochildi!» / «Открыт {level}!» / «{level} кушода шуд!». The lesson-end call in `course-v3.html` tries it first (same line) and keeps the old "level" card as the fallback; a pending, unreleased next level keeps the old card.
  - `HSKMoments.capture` shows a short beat when the lesson completion carries `daily_goal_reached`: «Bugungi maqsad bajarildi!» / «Цель на сегодня выполнена!» / «Мақсади имрӯза иҷро шуд!» with «{xp} / {goal} XP», once per local day.
- **Android.** `CourseGamificationDto.dailyGoalReached`; the lesson result shows the same beat (`DailyGoalBeat`, `moments_goal.xml` in three languages).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `course-moments`: adds the HSK level-up moment and the daily goal beat.

## Impact

- **Server:** `course_gamification_service.py` (one snapshot field). No new route, no migration, no new analytics event.
- **Web:** `course-moments.js`, its `?v=` token and the level-up call in `course-v3.html` (same lines; the file stays 11345 lines).
- **Android:** `CourseGamificationDto.kt`, `DailyGoalBeat.kt` (new), `LessonCompletionCelebration.kt`, `moments_goal.xml` in three languages (res and localization source).
- **Compatibility:** older clients ignore the new field; a host without the module keeps the old level card.
