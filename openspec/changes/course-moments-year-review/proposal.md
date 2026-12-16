# Proposal

## Why

Owner brief 2026-12-15 (execution queue T3, ALR-19). The learner sees a 2026 year in review, built only from their own course activity, in the last days of the year. It has to land before 2026-12-27 and look the same in the Telegram Mini App, the iPhone PWA and the Android app.

## What Changes

- **Server.**
  - New service `app/services/course_year_review.py`, computed on read from existing tables only:
    - active days, lessons, total XP, longest streak in the year;
    - new words (distinct `zh` in `course_word_mastery` created in the learner's local year);
    - current level, most active month, persona.
  - Three read-only endpoints: `POST /api/v3/year-review` (Telegram initData), `POST /api/v3/pwa/year-review` (PWA cookie + CSRF) and `GET /api/v3/android/course/year-review` (bearer).
  - `course_moments` gains the once-only moment `year:YYYY`. Its acknowledgement takes `shown`, `share`, `close` and `done` with a `card`, and is recorded as `moment_shown` / `moment_completed` with `kind="year"`.
  - The course home (`progress.moment`) offers it from 12-20 to 01-10 when the learner has 3 or more active days, after any pending ignition.
- **Telegram Mini App and iPhone PWA.** `course-moments.js` adds full-screen story cards:
  - a «N / T» pager, tap or swipe to the next card (swipe right goes back), a share button on every card;
  - a reveal card opened by a swipe up, then the persona and the share card with four tiles;
  - a zero value is skipped.
- **Android.** The same cards in Compose (`YearReviewScreen`), offered on the course home, built and tested only.
- **Copy.** UZ / RU / TJ word for word from the plan. Russian uses plural forms.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `course-moments`: adds the year in review moment.

## Impact

- **Server:** `app/services/course_year_review.py` (new), `app/services/course_moments.py`, `app/api/miniapp_preferences.py`, `app/api/pwa_auth.py`, `app/api/android_course.py`, `app/services/android_course_service.py`, `app/services/desktop_course_service.py`, `app/main.py`, `app/services/monitoring/catalog.py`. No migration.
- **Web:** `app/static/course_v3_data/course-moments.js`, one path entry in `course-v3.html`.
- **Android:** `data/api/AndroidYearReviewApi.kt`, `data/repository/YearReviewRepository.kt`, `feature/moments/YearReviewPlan.kt` and `YearReviewScreen.kt`, `MainActivity`, DTOs and three string files.
- **Compatibility:** older clients ignore a `year` moment kind; an older APK never asks for the review.
