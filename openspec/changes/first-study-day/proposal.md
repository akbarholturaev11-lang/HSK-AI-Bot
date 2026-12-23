# Proposal

## Why

Owner decision 2026-12-23: a new learner's first day must run without a gap — the last onboarding step, the first lesson, the day-1 streak screen. Read on `main` `671c32ca1`:

- after «Nimaga urg'u beraylik?» an extra slide said «Ajoyib! Birinchi darsingizga kirishamiz!», but the next step was the streak goal, not a lesson;
- on the Telegram Mini App a learner who chose HSK 3.0 landed on the course map instead of in a lesson;
- Starter 0, the first lesson of everyone who starts from zero, wrote only an event, so it started no streak and those learners never saw the day-1 screen.

## What Changes

- **T1.** The `ready` slide is removed from the web Li onboarding and from Android, with its text in UZ/RU/TJ. The question about the focus leads straight to the next step; the iPhone PWA keeps its real `loadLesson` preparation. The closing slide with «Birinchi darsni boshlash» stays.
- **T2.** After onboarding the lesson the server names opens by itself on every client and on both HSK tracks. When only the save was confirmed, the current lesson comes from the authenticated map; no lesson number is guessed. A refused level and the placement test behave as before.
- **T3.** The first completion of Starter 0 takes the ordinary award path once (activity `foundation`, the XP of a finished course part plus the day's bonus). The same `ignite` moment then appears once, before the first lesson opens. The very first finished lesson, Starter 0 included, is not followed by an ad, the widget look's unlock screen or the widget offer; the look's screen and the offer wait for the next finished lesson.

## Capabilities

### New Capabilities

- `learner-onboarding`: how onboarding hands the learner to the first lesson.

### Modified Capabilities

- `course-moments`: Starter 0 starts the streak; what may follow the first finished lesson.

## Impact

- **Backend:** `complete_foundation` returns `gamification` next to `foundation`; `course_widget_looks` holds the first look's screen. No migration, no new route, no new event name, no flag.
- **Web:** `course-v3.html` reads every award in one function; `course-moments.js` can continue to a given step.
- **Android:** `FoundationActivity` draws the existing streak screen; visible after the next release.
- **Compatibility:** older clients ignore `gamification`; an older server sends none and the lesson opens as before. Desktop is unchanged.
