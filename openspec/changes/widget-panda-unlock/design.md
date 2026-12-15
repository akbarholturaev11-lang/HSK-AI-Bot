# Design

## Context

T6 (ALR-22). The widget (`widget/WidgetVisualState.kt`, `WidgetArt.kt`) chose a look per state from a pool, and named three specials that no code path set. The streak moves only in `CourseGamificationService.award`; moments are acknowledged through the preferences calls (T1–T5).

## Decisions

Where the plan left a choice open, the option below was chosen as the closest fit to the owner's rules (server-decided numbers, nothing promised that the widget does not do, one path for every host).

- **19 unlockable looks.** Variant 0 of each widget state is the base; the other variants are unlocked one per streak day in `WidgetArt.UNLOCK_ORDER`. `MORNING` is left out because it is used only for access states. The server's `LOOKS_TOTAL` and the Kotlin list are pinned together by a server test that parses `WidgetArt.kt`.
- **The counter lives in `moment_state["widget"]`.** No migration. Learners who studied before this change are seeded from `longest_streak` (capped at 19), so a long-time learner is not sent back to zero.
- **One unlock per streak day.** Counted in `award` on the first study of a day that continues or starts a streak, like the streak itself.
- **The unlock screen has its own key, `widget-look:<day>`.** It never blocks another moment: on the Android course home it shows only when no streak, year, goal, freeze or repair moment is waiting, and only once (`shown`, then `close`).
- **The newest look is featured on its day and the next.** Otherwise the widget picks among the unlocked looks for its state by a stable hash of the day, so it changes daily without random numbers.
- **Shared rendered image.** The launcher and install preview both use `WidgetPandaArt.bitmap`. Only a fresh, eligible, actually unlocked variant uses the carousel WebP, decoded at widget size. Existing atlas poses stay in place for the base look, special states, partial-study safety, operational states, returning learners and legacy caches.
- **Specials come from the server.** `new_user` (first streak day ever) and `comeback` (a new run after a gap of `COMEBACK_AFTER_DAYS` or more) only on the day of that study; `streak_broken {streak}` when today's shown streak is 0 and the stored run ended less than `COMEBACK_AFTER_DAYS` (8) days ago and no freeze covers the gap. The widget shows `STREAK_BROKEN` only before today's lesson and the other two only after it.
- **The install prompt promises only what the widget shows:** the panda that follows the day, the streak count, and a new panda each streak day. Its timing is unchanged.
- **Web untouched.** The widget is Android only; the Telegram Mini App and the PWA ignore the new fields, so `course-v3.html` and `course-moments.js` do not change.
