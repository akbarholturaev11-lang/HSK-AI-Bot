# Proposal

## Why

Owner decision 2026-12-14 (execution queue T5, ALR-05 + ALR-10). A missed day should not always wipe a streak the learner built: a small reserve of freezes keeps it, the learner earns them back by studying, and a Pro learner can repair one break a month. The path chest still rewarded random XP and showed a dead `energy` value; it should give a freeze while the reserve has room. Every number on screen must be the server's, in the Telegram Mini App, the iPhone PWA and the Android app.

## What Changes

- **Server (migration `0171_course_streak_freeze`).**
  - `course_miniapp_profiles.streak_freezes` (0..2, check constraint on PostgreSQL) and `streak_freeze_state` (JSON text: kept days, the last break, the repair month, the opened chest).
  - `award`: when the reserve covers the whole gap since the last study day, one freeze is used per missed day, the streak continues as if yesterday was kept, and a `freeze_used` moment is planned (`freeze-used:<day>`, with `streak`, `days`, `remaining`). A larger gap breaks the streak and keeps the freezes.
  - +1 freeze when a run reaches 7 days (once per run), up to 2. The award returns `freeze_used` and `freeze_earned`.
  - Pro: one repair per calendar month, within 48 hours after the missed day ends, as an explicit `streak_repair: true` on the existing preferences calls (Telegram, PWA, Android). Free learners and closed windows get 409 `streak_repair_unavailable`.
  - Snapshot: `streak_freezes` `{count, max, days}` and `streak_repair` `{streak, until}` or null; a gap the reserve covers keeps the shown streak. `energy` is removed.
  - Chest (ALR-10): one chest per hundred XP; it gives a freeze (`reward_type: "freeze"`) while the reserve is below 2, otherwise XP as before.
- **Telegram Mini App and iPhone PWA.** `course-moments.js` draws the freeze moment in the T1 layout, the kept days in ice in the moment's week row, «+1 muzlatish» on the day one is earned, the Pro repair offer on the course home, and the chest's freeze reward.
- **Android.** The same moment, ice days, earned badge, chest reward and repair dialog, from the server's payload.
- **Copy.** UZ / RU / TJ word for word from the plan; the repair copy is new in all three.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `course-moments`: adds the freeze moment, the earned freeze, the Pro repair and the chest freeze.

## Impact

- **Server:** `app/services/course_streak_freeze.py` (new), `course_gamification_service.py`, `course_moments.py`, `miniapp_preferences.py`, `pwa_auth.py`, `android_course.py`, `android_course_service.py`, `desktop_course_service.py`, `main.py`, the profile model, migration 0171. No new route.
- **Web:** `course-moments.js`, same-line edits in `course-v3.html` (chest reward, streak data passed on), module token.
- **Android:** gamification and progress DTOs, `StreakMomentPlan.kt`, `StreakMoments.kt`, `StreakRepairDialog.kt` (new), `CourseViewModel`/`CourseScreen` (chest), `MainActivity` (repair offer), `StudyPreferencesRepository.repairStreak`, three `moments.xml` files.
- **Compatibility:** older clients ignore the new fields and moment kind; the Android DTO keeps its `energy` default.
