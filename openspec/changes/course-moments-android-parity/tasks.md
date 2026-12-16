# Tasks

T2 (Android parity for ALR-16, ALR-16b and ALR-17). Owner brief 2026-12-15. A checkbox records verified local evidence only. Build and test only: no release, no publishing.

## 1. Server

- [x] 1.1 `course_moments.record_ack` shared by the Telegram/PWA preferences call and the Android study preferences call; `AndroidStudyPreferencesRequest` accepts `streak_target_days` (7/14/30/50) and `moment`; the response returns `streak_target_days`; a goal-only call leaves the study answers untouched; an unknown goal is 422.
  Evidence (2026-12-15): `tests/test_android_course_api.py`, `tests/test_android_daily_goal_sync.py`, `tests/test_course_moments.py` and `tests/test_miniapp_preferences_api.py`: 134 passed, 4 skipped on SQLite; 138 passed on the scratch PostgreSQL 16 (127.0.0.1:55439).

## 2. Android

- [x] 2.1 DTOs (`moment`, `goal_xp`, `progress.moment`, `bot_username`, request `streak_target_days` + `moment`), mapper and `StudyPreferencesRepository.reportMoment`.
- [x] 2.2 `feature/moments`: `StreakMomentPlan.kt` (decisions) and `StreakMoments.kt` (ignition, goal and daily screens); wired into the lesson result, the practice streak step and the course home; copy in `values`, `values-ru` and `values-tg`.
  Evidence: the repository's static checks pass on the changed tree: `check_named_arguments.py` (3082 callables), `check_unresolved_references.py` (478 files), `check_interface_fakes.py` (31), `check_flavor_parity.py`, `check_strings_translated.py` (2556 strings in uz/ru/tg), `check_palette_matches_miniapp.py`.
- [x] 2.3 Tests written: JVM `app/src/test/.../feature/moments/StreakMomentPlanTest.kt` (DTO parsing, ignition/daily decisions, ledger, line rotation, Russian plural, share link, highlight, the acknowledgement request body, a refused save) and direct-flavour UI `app/src/androidTestDirect/.../feature/moments/StreakMomentScreenTest.kt` (ignition with the goal step, a later day).
- [ ] 2.4 Run the JVM tests, the UI tests, lint and the direct build; take the emulator screenshots (pending local run).

## Follow-up fixes

- [x] `moments.xml` (UZ/RU/TJ) was authored only under `res/`, so the canonical Android catalog had no owner for it. It now lives in `localization/android/main/values{,-ru,-tg}/moments.xml` and the Android manifest; the catalog counts (66 Android files, 88 artifacts) and the `hsk_course_streak_display_many` call count (2: the celebration and the moment week row) follow.
  Evidence (2026-12-15): found by the T3 full unit suite; `i18n_build_all_catalogs.py --check`: 0 stale; `tests/test_i18n_all_catalogs.py`, `test_i18n_android_catalog_adoption.py`, `test_i18n_android_remaining_exact_copy_adoption.py`: 19 passed.

## Blocked

- 2.4: the Android SDK cannot be downloaded in the executor's environment (its network settings do not allow the SDK host), so Gradle cannot build or test the app here. The tests are written but were not run; the owner will run them locally over the whole stack at the end. Required CI (`android-ci.yml`) also runs them on the PR.

## What to run locally

From `android/`:

```
./gradlew :app:testDirectDebugUnitTest :app:testPlayDebugUnitTest --tests 'com.pomp.hskai.feature.moments.*'
./gradlew :app:lintDirectDebug :app:lintPlayDebug :app:assembleDirectDebug
./gradlew :app:connectedDirectDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class=com.pomp.hskai.feature.moments.StreakMomentScreenTest
```

Screenshots (Pixel 8 emulator, direct build, a scratch account): the ignition before and after the swipe, the goal step with 14 days chosen, and a later streak day, in Uzbek; the ignition in Russian and the goal step in Tajik. Save them under `/mnt/project-files/hsk-ai/emotional-moments/t2/`.

## 3. Acceptance

- [ ] 3.1 Required CI; owner review of the screens and copy on a device.
