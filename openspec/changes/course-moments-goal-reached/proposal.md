# Proposal

## Why

Owner brief 2026-12-15 (execution queue T4, ALR-18). A learner who reaches the streak goal they chose, or beats their longest streak, should see that day marked, with the XP the server really credited and an easy way to pick a bigger goal. It has to look the same in the Telegram Mini App, the iPhone PWA and the Android app.

## What Changes

- **Server.** `course_moments.plan_milestone` runs in the same award that credits the goal XP:
  - `goal_reached` when `goal_xp > 0`. Its key is `goal-reached:<streak start>:<n>`. The payload has `streak`, `xp` (the credited goal XP) and `next_choices` (only the goals larger than `n`).
  - `record` when the streak is 7 or more, is longer than `longest_streak` before this award, and the goal was not reached the same day. It is planned once per streak run, with key `record:<day>:<n>` and `previous_longest`.
  - Both are once-only, are offered on the day they are earned (the lesson result and the course home), and are acknowledged through the existing preferences call. `goal_reached` takes `shown`, `goal` and `close`; `record` takes `shown` and `close`.
  - `moment_shown` and `moment_completed` carry `kind`.
- **Telegram Mini App and iPhone PWA.** `course-moments.js` draws both in the T1 layout:
  - the panda line «Maqsadga yetdingiz!» with a big «+{xp} XP», or «Yangi rekord: {n} kun!»;
  - the CTA «Keyingi maqsad» opens the goal screen with the larger choices only.
- **Android.** The same moments in `IgniteScene` and `GoalScene`, with the same rules, from the server's payload.
- **Copy.** UZ / RU / TJ word for word from the plan.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `course-moments`: adds the goal reached and record moments.

## Impact

- **Server:** `app/services/course_moments.py`, `app/services/course_gamification_service.py`, `app/api/miniapp_preferences.py` (key pattern). No migration and no new route.
- **Web:** `app/static/course_v3_data/course-moments.js`, the module token in `course-v3.html`.
- **Android:** `CourseMomentDto`, `StreakMomentPlan.kt`, `StreakMoments.kt`, three `moments.xml` files.
- **Compatibility:** older clients ignore the new moment kinds; the daily moment still shows for them.
