# Tasks

ALR-20. Owner brief 2026-12-15. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `course_recap`: the week on a Monday, the month on the 1st (the month wins), 2 or more active days, once, not on the year's day; facts from `course_year_review.period_facts`; the home chain is pending moment, year, recap.
  Evidence (2026-12-15): `tests/test_course_recap.py` (period rules, reports, year-day exclusion, report model, home flow, preferences reports and dedupe) with the year review and moments tests: SQLite and PostgreSQL (scratch 127.0.0.1:55439): 73 passed.
- [x] 1.2 `week:` / `month:` keys on the moment acknowledgement (preferences pattern, Telegram and Android), `moment_shown` / `moment_completed` with `kind: "recap"` and `period`; the year's `shown` stores `year_day`.
  Evidence: same run; the year review tests are unchanged and pass.

## 2. Web (Telegram Mini App and PWA)

- [x] 2.1 `course-moments.js`: recap copy in UZ/RU/TJ, `validRecap`, `recapCards`, `recapShareText`, `renderRecap` on the year's story cards; the course home tries the recap after the year; module token refreshed.
  Evidence: `tests/test_course_recap_cards.py` runs the shipped module in Node (exact strings in three languages, zero cards skipped, Russian plurals, real-number share text, broken moments draw nothing): 7 passed; `course-v3.html` stays 11345 lines.
- [ ] 2.2 Browser e2e `tests/e2e/test_course_recap.py` (written, not run) in the Telegram host and the PWA (Chromium and WebKit), screenshots under `/mnt/project-files/hsk-ai/emotional-moments/t7/`.

## 3. Android

- [x] 3.1 DTO fields; `StoryCardsScreen` shared by the year and `RecapScreen`; `RecapPlan`; `MainActivity` shows the recap after the year, idle only; `moments_recap.xml` in three languages in res and the localization source.
  Evidence: the Android CI Python checks all pass from `android/`; `i18n_build_all_catalogs.py --check`: 0 stale (94 artifacts, 72 Android files).
- [ ] 3.2 JVM tests in `RecapPlanTest` (5, written, not run) and `YearReviewPlanTest`; `assembleDirectDebug`; the year's `YearReviewScreenTest` instrumentation test after the pager refactor; screenshots.

## 4. Regression

- [x] 4.1 Targeted run on this branch (course, i18n, Android parity, preferences, desktop course, Telegram SDK, PWA and HSK 3.0 map tests; SQLite and PostgreSQL scratch): 2378 passed, 112 skipped, 1 failed. The failure is the known baseline `test_pwa_course_runtime::test_changed_anchor_preserves_the_working_inline_fallback`.

## Blocked

- 2.2: Playwright browsers cannot be downloaded in the executor's environment (pending local run).
- 3.2: the Android SDK and Gradle dependencies cannot be downloaded in the executor's environment (pending local run).

## What to run locally

1. `pytest tests/e2e/test_course_recap.py tests/e2e/test_pwa_course_moments.py` (and with `PWA_E2E_ENGINE=webkit`), copying the screenshots from pytest's tmp folders; then by hand: on a Monday, as a learner who studied on 2 or more days last week, open the course home; check the recap's cards (label «07.12–13.12», the days, lessons, XP, words, streak and share cards), share and close; reload and check it does not come back. Repeat in RU and TJ. Screenshots to `/mnt/project-files/hsk-ai/emotional-moments/t7/`.
2. The same on the 1st for the month (label «11.2026»).
3. `cd android && ./gradlew :app:testDirectDebugUnitTest --tests 'com.pomp.hskai.feature.moments.*'`
4. `cd android && ./gradlew :app:assembleDirectDebug` and `./gradlew :app:connectedDirectDebugAndroidTest --tests '*YearReviewScreenTest'` (the year's pager was refactored).
5. On an emulator, the Android recap as in step 1.
