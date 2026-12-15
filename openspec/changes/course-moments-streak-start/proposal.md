# Proposal

## Why

Owner brief 2026-12-15 (ALR-15/16/17): learners should *feel* a new streak and commit to a goal at the right time, like Duolingo's "swipe up to light the flame" and its goal screen, which it shows again when a learner returns after a long break. Today every streak day uses the same flame screen. The 7/14/30/50 goal is asked once in onboarding, never again, and the screens after a lesson are chained by hand with no shared rule.

## What Changes

- **One arbiter (ALR-15, first slice).** When an award starts a streak at 1, the server records one pending *moment* on the learner's profile:
  - `ignite`, with its trigger: `first`, `restart` or `comeback` (≥ 8 idle days, the Smart `long_break` threshold);
  - whether to ask for the goal.
  It is returned in the gamification snapshot and on the course map until the learner's local day ends or the client acknowledges it, so it is shown once on any device. Acknowledging uses the existing preferences call (Telegram and PWA), which also saves the chosen goal, and records `moment_shown` / `moment_completed`.
- **Ignition (ALR-16).** After the lesson result, in place of that day's flame screen:
  - the learner swipes up (or taps) to light the flame;
  - the count rolls to 1, the panda appears with one line, and the week row marks today.
- **Goal (ALR-17).** The goal is asked straight after ignition when there is no goal, or after a restart or comeback. The screens match Duolingo one to one (owner); only the bottom button keeps the brand colour. In place of gems, each choice shows the real XP the server credits when the streak reaches the goal: 35, 140, 210 or 350 XP.
- Telegram Mini App and iPhone PWA ship together (`course-v3.html` plus a `course-moments.js` module). Android follows in the next APK using the same server decision.

## Capabilities

### New Capabilities

- `course-moments`: server-decided, once-only full-screen learner moments.

### Modified Capabilities

None.

## Impact

- **Backend:**
  - migration `0170` adds `course_miniapp_profiles.moment_state` (small JSON text, one per learner, bounded);
  - `course_moments.py`;
  - award/snapshot and map payload;
  - preferences ack;
  - two passive analytics events.
- **Web:** new `course_v3_data/course-moments.js`, hooks in `course-v3.html`, UZ/RU/TJ copy.
- **Compatibility:** old clients ignore the new `moment` key (Android JSON ignores unknown keys). Lessons, payments, Pro, progress and the ordinary flame screen are unchanged on other days.
