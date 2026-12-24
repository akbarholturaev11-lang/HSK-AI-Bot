# Proposal

## Why

A learner who loses a long streak loses the reason to come back: today the count starts from one and a week of work looks wasted. The goals end at 50 days, a return after a long pause gives nothing but the ordinary result, and the streak page shows a single week as a table. Owner's plan A2, A3 and A4, mock-up B approved on 2026-12-24.

## What Changes

- **Win the streak back.** A streak of 3 days or more that breaks can be won back with 3 lessons in 3 local days, by every learner, with no payment. The Pro repair of one break a month stays as it is.
- **Goals after 50 days.** 75, 100, 150, 200, 250, 300 and 365 days at 7 XP a day. A reached goal renews the flame: the learner swipes it up and it lands in a new colour.
- **The day of a return.** After 8 days or more without study the Panda says hello, and the first lesson and every lesson of the next 10 minutes count twice.
- **The streak window.** Today on top, a whole month with the kept days, the goal, the record and the reserve, on the web and on Android.
- Five new sounds, the same rows for the web and Android.

## Capabilities

### New Capabilities

- `course-streak-journey`

### Modified Capabilities

None. With the switch off the streak, its goals, the calendar and the XP are what they were.

## Impact

- **Server:** `course_streak_journey.py` (what is open, the return, the month), the counting in `course_streak_freeze.py` beside the Pro repair, the moments in `course_moments.py`. Two facts in `moment_state` and one block in `streak_freeze_state`; no new table.
- **Migration 0182:** only widens the check on `course_miniapp_profiles.streak_target_days`. The downgrade sets a goal above 50 back to 50.
- **API:** `streak_journey` in the award and in the course map; one read-only month for each host: `POST /api/v3/streak/month`, `POST /api/v3/pwa/streak/month`, `GET /api/v3/android/course/streak-month`.
- **Web:** `course-streak.js` and `.css`, loaded only when the map has `streak_journey`.
- **Android:** `StreakJourneyScenes.kt`, `StreakWindow.kt`, `StreakCourseCards.kt`.
- **Switch:** `COURSE_STREAK_JOURNEY_ENABLED` (default off) and `COURSE_STREAK_JOURNEY_ALLOWLIST`, which works while the first is off.
- **Unchanged:** prices, Pro rights, the freeze, lesson progress, the daily goal, reminders, widgets, Practice and the bottom menu.
