# Proposal

## Why

Execution queue T7 (ALR-20). The owner wants a short look back at the learner's own week and month, using the year in review's story cards (T3) and only real facts from the server.

## What Changes

- **Server.**
  - `app/services/course_recap.py` (new): on a Monday, the week that ended the day before (`week:<monday of that week>`); on the 1st, the month that ended the day before (`month:<yyyy-mm>`); offered only with 2 or more active days, once, and never on a day the year in review was shown.
  - `course_year_review.period_facts` counts any period the way the year is counted (days, lessons, XP, words, longest streak); the year's numbers are unchanged.
  - The course home's moment chain is: today's pending moment, then the year in review, then the recap. The recap moment carries its facts, so there is no new route and no migration.
  - The moment acknowledgement accepts `week:` and `month:` keys (`shown`, `share`, `close`, `done`, with the card); `moment_shown` / `moment_completed` with `kind: "recap"` and `period`. Showing the year in review now also stores the local day (`moment_state["year_day"]`).
- **Web (Telegram Mini App and PWA, one module).** `course-moments.js` draws the recap with the year's story cards after the year check on the course home.
- **Android.** The year's pager becomes `StoryCardsScreen`, used by `YearReviewScreen` and the new `RecapScreen`; `RecapPlan` mirrors the web's card rules; `MainActivity` shows the recap after the year, idle only.
- **Copy.** New lines in UZ / RU / TJ (intro, days, streak, closing and share text, for the week and the month); lessons, XP, words and the tiles reuse the year's copy.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `course-moments`: adds the week's and the month's recap.

## Impact

- **Server:** `course_recap.py` (new), `course_year_review.py`, `course_moments.py`, `miniapp_preferences.py`. No new route, no migration.
- **Web:** `course-moments.js` and its `?v=` token in `course-v3.html` (same line).
- **Android:** `CourseGamificationDto.kt`, `YearReviewScreen.kt`, `RecapPlan.kt`, `RecapScreen.kt` (new), `MainActivity.kt`, `moments_recap.xml` in three languages (res and localization source).
- **Compatibility:** older clients ignore a `recap` moment, as they ignore other kinds they do not know.
