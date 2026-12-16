# Design

## Context

T8 (ALR-21). The lesson that finishes a level calls `App.showLevelUp("level", d)` in `course-v3.html` and loads the next level 2.2 s later. The daily goal (`daily_goal_xp`, else derived from the daily minutes) is stored on the profile and today's XP (`daily_xp`) is in every gamification snapshot, but nothing marks the moment the goal is reached.

## Decisions

Where the plan left a choice open, the option below was chosen as the closest fit to the owner's rules (server-decided numbers, no estimates, one path for every host).

- **The server decides the crossing.** `CourseGamificationService.daily_goal_crossed` compares today's XP before and after this award (the lesson's XP plus any streak goal bonus it credited) with the resolved daily goal. Clients never compare XP themselves, so no client can show a beat from a stale or local number.
- **One local day per learner.** A learner may raise the goal after crossing it. The existing moment JSON stores just the latest crossing date; duplicate awards still return early. Under the learner lock the award reuses the snapshot's daily XP query before the normal profile flush, so there is no extra query or profile write. The web also deduplicates replays in the current session.
- **No analytics event.** The beat is a short confirmation, not a once-only moment with a report; the XP events already record the award. The analytics coverage check is run on the commit.
- **The beat shows where lessons end.** Only a lesson completion carries the award, so only the lesson result (web toast and Android result screen) shows the beat. Other XP sources (practice, review) award through other paths and are out of scope for this task.
- **Web beat form.** A small toast at the top (`role="status"`, `aria-live="polite"`), 2.6 s, tap to dismiss, no motion under reduced motion. It does not block the lesson-end screens that follow.
- **Level-up moment.** Full screen on the existing `#levelup` overlay in the year review's style (blue background, panda `celebrate`, one big line, one button). The button is «Davom etish» / «Продолжить» / «Идома» (the plan gives no button wording; these are the app's own continue words). After it, an extended streak goes to the streak screen as before; otherwise the overlay closes. The next level still loads after 2.2 s as before.
- **Fallbacks.** The host tries `HSKMoments.levelUp(courseLevelLabel(next))` and keeps `App.showLevelUp("level", d)` when the module is missing or cannot draw. A next level that is pending release keeps the old card, because nothing is unlocked yet.
- **Android level-up is out of scope here.** Android's lesson completion has no `next_level` (the old "level" variant does not exist there), so there is nothing to replace; adding a level-end flow on Android would be new behaviour, not a replacement. Recorded for a later task. The daily goal beat is on Android.
- **Copy.** The plan's lines are used word for word. «{xp} / {goal} XP» uses the server's two numbers.
