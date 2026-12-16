# Tasks

ALR-18. Owner brief 2026-12-15. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `course_moments.plan_milestone` in the award that credits the goal XP; `pending_moment` and `acknowledge` for the new kinds; the preferences key pattern.
  Evidence (2026-12-15): `tests/test_course_moments.py` (planning rules, once-only reports, key pattern, and the award flow goal reached → next goal → record).
  - SQLite, with `test_course_moments_daily`, `test_course_moments_milestones_web`, `test_daily*`, `test_miniapp_preferences_api`, `test_android_daily_goal_sync`, `test_course_year_review*` and `test_i18n_miniapp_inline_adoption`: 128 passed, 12 skipped.
  - PostgreSQL (scratch database on 127.0.0.1:55439), `test_course_moments`, `test_course_year_review`, `test_android_daily_goal_sync` and `test_miniapp_preferences_api`: 85 passed.

## 2. Telegram Mini App + iPhone PWA

- [x] 2.1 `course-moments.js`: goal reached with the credited XP, record, next-goal screen with the larger choices only; lesson and course home hooks; module token and reviewed baseline refreshed.
  Evidence (2026-12-15):
  - `node --check` passes.
  - `tests/test_course_moments_milestones_web.py` (exact copy in three languages, which moments are drawn, lesson and home hooks, Android copy matches): 4 passed.
  - A scratch jsdom run of the shipped module (not committed) drew the UZ goal reached, RU record and TJ goal reached, reported `shown` and `goal`, offered only 14, 30 and 50 with the server's XP, and did not replay.
  - `i18n_build_all_catalogs.py --check`: 0 stale. `check_analytics_coverage.py --mode pull_request`: valid.
- [ ] 2.2 Browser checks in the Telegram host and the PWA (Chromium and WebKit), UZ/RU/TJ; screenshots.

## 3. Android

- [x] 3.1 `CourseMomentDto` fields, `StreakMoment` kinds `GOAL_REACHED` and `RECORD`, milestone handling after a lesson and on the course home, XP badge, next-goal CTA and screen, strings in three languages.
  Evidence: the Android CI Python checks all pass, run from `android/` (`check_interface_fakes`, `check_named_arguments`, `check_flavor_parity`, `check_play_release_contract`, `check_strings_translated`, `check_palette_matches_miniapp`, `check_stroke_assets`, `check_dictionary_assets`, `check_unresolved_references`), plus `sync_profile_avatar_drawables.mjs --check`.
- [ ] 3.2 JVM tests in `StreakMomentPlanTest` (written, not run); `assembleDirectDebug`; emulator screenshots.

## Follow-up fixes

- [x] Full unit suite on the T4 branch (cefb7f6b, scratch worktree): 6063 passed, 1124 skipped, 19 failed. Every failure outside the merge-base set (14 `test_native_account_rehearsal`, `test_pwa_course_runtime::test_changed_anchor_preserves_the_working_inline_fallback`) came from T1–T3 and is fixed there and merged here: the `course-moments.js` route, the canonical Android source for the moment copy, and the HSK 3.0 map test. This branch adds its own `moments.xml` lines to the localization source.
  Evidence (2026-12-15): `i18n_build_all_catalogs.py --check`: 0 stale; the i18n, HSK 3.0 map, asset and coverage contract tests: 80 passed, 1 skipped; analytics check valid.

## Blocked

- 2.2: Playwright browsers cannot be downloaded in the executor's environment (pending local run).
- 3.2: the Android SDK and Gradle dependencies cannot be downloaded in the executor's environment (pending local run).

## What to run locally

```
python -m pytest tests/test_course_moments.py tests/test_course_moments_milestones_web.py tests/test_miniapp_preferences_api.py tests/test_android_daily_goal_sync.py -q
```

Browser check: give a test learner a 7-day goal and 6 streak days, then finish a lesson in the Telegram host and the PWA (Chromium and WebKit). Check «Maqsadga yetdingiz!» with the XP the result returned, tap «Keyingi maqsad», pick 14. The next day, finish a lesson and check «Yangi rekord: 8 kun!». Repeat in RU and TJ.

From `android/`:

```
./gradlew :app:testDirectDebugUnitTest :app:testPlayDebugUnitTest --tests 'com.pomp.hskai.feature.moments.*'
./gradlew :app:lintDirectDebug :app:lintPlayDebug :app:assembleDirectDebug
```

Screenshots: goal reached with XP, the next-goal screen and the record, in Uzbek (Telegram host, PWA and Android) plus Russian and Tajik. Save them under `/mnt/project-files/hsk-ai/emotional-moments/t4/`.

## 4. Acceptance

- [ ] 4.1 Required CI; owner review of the copy and the XP badge.
