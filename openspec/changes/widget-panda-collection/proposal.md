# Proposal

## Why

Owner decision 2026-12-23 (handoff §12): the widget's 19 unlockable looks were built from a few shared Panda poses and most of them belonged to the waiting, late and danger states, so a learner who studied rarely saw what was earned. They are replaced by 20 scenes of their own, each showing Panda and the streak's flame, drawn when today's lesson is done. The owner approved the scenes and the two screens the same day (E14, E15 on the mock-up branch).

This replaces the unlock rules, the unlock screen and the look selection of `widget-panda-unlock` (ALR-22). Its special states (`new_user`, `comeback`, `streak_broken`) stay.

## What Changes

- **The collection:** 17 daily scenes, one per streak day in a fixed order, and 3 for a special lesson: in the morning, in the evening, and on the return after a freeze. Each scene is kept with the day it was opened.
- **The widget** draws an open scene once today's lesson is done: the new one on its own day, all the open ones in turn afterwards. Its other drawings are open to everybody.
- **E14, the new scene's screen**, at a lesson's end where the reminder asks are open, otherwise on the course home as before. For a phone without a widget it is also a widget offer.
- **E15, the collection's page**, from the widget's row in Settings.
- **Nobody loses a day:** `n` looks of before open the first `min(n, 17)` daily scenes.

## Capabilities

### Modified Capabilities

- `course-moments`: the requirements "Each streak day unlocks one widget look", "The unlock screen shows once" and "The widget uses only what was unlocked and what the server says".
- `course-reminder-optin`: the new scene's screen stands in the queue of the widget offers.

## Impact

- **Server:** `course_widget_looks.py`, the award in `course_gamification_service.py`, `course_moments.py`, `course_optin.py`, the report key in `miniapp_preferences.py`. State stays in `moment_state["widget"]`. No migration, no new route, no new event name.
- **Android:** `widget/WidgetScenes.kt`, `feature/optin/WidgetSceneScreens.kt`, the square widget, Settings. The 2×1 and 4×2 widgets are unchanged (owner: «Hozirgisi qolsin»).
- **An older Android app** expects a total of 19. It then shows no unlock screen and keeps every one of its drawings in play; nothing breaks. A new app with an older server draws no scene and leaves the Settings row as it was.
- **PWA, Telegram, Desktop:** no widget there. `widget_looks` travels on the shared snapshot and is not drawn.
- **No flag.** Like ALR-22, the collection has none. Only the offer on E14 and its place at a lesson's end wait for `COURSE_REMINDER_OPTIN_ENABLED`.
