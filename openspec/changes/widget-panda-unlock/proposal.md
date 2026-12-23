# Proposal

> Replaced on 2026-12-23 by `widget-panda-collection` for the looks, their order, the unlock screen and the look selection. The special states stay as described here.

## Why

Execution queue T6 (ALR-22). The Android home screen widget already has many panda looks and three special states (`NEW_USER`, `COMEBACK`, `STREAK_BROKEN`) that nothing ever emits. The owner wants every streak day to unlock one more widget look, a reference screen that shows it once, and the widget to really use what was unlocked. The install prompt promised more than the widget shows, so it must promise only the panda and the streak.

## What Changes

- **Server.**
  - `app/services/course_widget_looks.py` (new): 19 unlockable looks; one more per streak day (`unlock_on_award`), seeded from `longest_streak` for learners who studied before this change; the state lives in `moment_state["widget"]`, so there is no migration.
  - The snapshot and the Android/desktop map progress carry `widget_looks` `{unlocked, total, newest_day, moment_key}` and `widget_special` (`new_user`, `comeback`, `streak_broken {streak}` or null), both decided by the server.
  - A once-only report key `widget-look:<day>` on the existing moment acknowledgement (preferences calls); `moment_shown` / `moment_completed` with `kind: "widget_look"`.
- **Android.**
  - `WidgetLookUnlockScreen`: the owner's reference screen, shown once on the course home after every other moment, with the newest look large, a carousel (unlocked in colour, locked in grey) and «Davom etish».
  - The widget picks only unlocked looks, features the newest look on its day and the next, and shows the three server specials with their own copy.
  - `widget_description`, `widget_prompt_body` and `widget_prompt_installed_body` now promise only a panda that follows the day, the streak, and a new panda each streak day.
- **Copy.** UZ / RU / TJ word for word from the plan for the unlock screen; the special lines and the rewritten prompt are new in all three.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `course-moments`: adds the widget look unlock and the server-fed widget specials.

## Impact

- **Server:** `course_widget_looks.py` (new), `course_gamification_service.py`, `desktop_course_service.py`, `course_moments.py`, `miniapp_preferences.py`. No new route, no migration.
- **Android:** `CourseDto.kt`, domain `Course.kt`, `CourseMapper`, `WidgetState.kt`, `WidgetRefreshBridge`, `WidgetArt.kt`, `WidgetVisualState.kt`, `WidgetLookUnlockScreen.kt` (new), `MainActivity`, `widget_duolingo.xml` and `widget_strings.xml` in three languages (res and localization source).
- **Web:** none; the widget is Android only. The Telegram Mini App and the PWA ignore the new fields.
- **Compatibility:** older Android builds ignore the new fields; a widget with no count from the server keeps every look, as before.
