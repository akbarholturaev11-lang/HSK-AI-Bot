# Proposal

## Why

Owner brief 2026-12-15 (execution queue T2): the Telegram Mini App and the iPhone PWA now have the streak ignition (ALR-16), the goal step (ALR-17) and the daily streak moment (ALR-16b). The Android app still shows the old flame screen, never sends the moment's acknowledgement and cannot save a streak goal. One account should see the same moment, the same numbers and the same words on every client.

## What Changes

- **Server.**
  - `POST /api/v3/android/preferences/study` accepts `streak_target_days` (7, 14, 30 or 50) and `moment` (`{key, action}`), alone or with the study answers. The response returns `streak_target_days`.
  - The acknowledgement and its analytics move into one shared helper, `course_moments.record_ack`, used by the Telegram/PWA path and the Android path.
- **Android data.**
  - The gamification snapshot parses `moment` and `goal_xp`; the course map parses `progress.moment` and `bot_username`. Every field is defaulted.
  - `StudyPreferencesRepository.reportMoment(key, action, streakTargetDays)` sends the acknowledgement and the goal through the same call.
- **Android screens.** New `feature/moments`, one to one with `course-moments.js`:
  - **Ignition:** dark screen, swipe up (tap as fallback), spark, the lit flame, count roll, the panda's arrival and typed line, the week, share and the button.
  - **Goal:** three flames that grow and heat with the choice, four cards with the server's «+XP», the button disabled until a choice, «Keyinroq» only after a failed save.
  - **Daily streak:** the T1 layout already lit, with the T1 copy.
  - Wired into the lesson result (in place of `CelebrationScene.STREAK`), the practice result's streak step, and the course home when a server moment is still pending.
  - Copy in `res/values`, `res/values-ru` and `res/values-tg`, word for word as the web.
  - Share uses the Android share sheet with the same text and `https://t.me/<bot>` when the server names the bot.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `course-moments` (from `course-moments-streak-start` and `course-moments-daily-streak`): the Android app shows the same moments and saves the same goal.

## Impact

- **Server:** `app/api/android_course.py`, `app/api/miniapp_preferences.py`, `app/services/android_course_service.py`, `app/services/course_moments.py`. No migration.
- **Android:** `feature/moments` (new), the lesson and practice celebrations, `MainActivity`, DTOs, mapper, repository and three string files.
- **Tests:** `tests/test_android_course_api.py`, `tests/test_android_daily_goal_sync.py`, `tests/test_course_moments.py`; JVM `StreakMomentPlanTest`; direct-flavour UI `StreakMomentScreenTest`.
- **Compatibility:** an older APK sends neither field and keeps working; a newer APK against an older server simply sees no moment. No release or publishing in this change.
