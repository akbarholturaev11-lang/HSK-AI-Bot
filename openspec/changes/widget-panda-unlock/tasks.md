# Tasks

ALR-22. Owner brief 2026-12-15. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `course_widget_looks`: 19 looks, one unlock per streak day in `award`, seed from `longest_streak`, state in `moment_state["widget"]`; snapshot and Android/desktop map progress carry `widget_looks` and `widget_special`.
  Evidence (2026-12-15): `tests/test_course_widget_looks.py` (rules, the 19-row pin against `WidgetArt.kt`, the award flow, specials): SQLite 10 passed, 2 skipped; with PostgreSQL (scratch 127.0.0.1:55439) widget looks, streak freeze and moments: 63 passed.
- [x] 1.2 Report key `widget-look:<day>` on the moment acknowledgement (preferences pattern), `moment_shown` / `moment_completed` with `kind: "widget_look"`, once.
  Evidence: `tests/test_android_course_api.py::test_map_carries_the_widget_looks_and_the_unlock_report` passes; after the merge of T1–T5, the i18n, asset, HSK 3.0 map, coverage contract, widget, freeze, moments and Android course API tests: 755 passed, 15 skipped (PostgreSQL on). `check_analytics_coverage.py --mode pull_request`: valid.

## 2. Android

- [x] 2.1 DTOs and domain fields; `WidgetSnapshot` carries the count, the newest day and the special; `WidgetArt.UNLOCK_ORDER`; `WidgetVisualState` picks only unlocked looks, features the newest one on its day and the next, and shows the three specials; `WidgetLookUnlockScreen` with carousel; `MainActivity` shows it after every other moment; strings in three languages in res and the localization source; install prompt rewritten.
  Evidence: the Android CI Python checks all pass from `android/` (strings 2586 in uz/ru/tg), `sync_profile_avatar_drawables.mjs --check` passes, `i18n_build_all_catalogs.py --check`: 0 stale.
- [ ] 2.2 JVM tests in `WidgetLooksTest` (7, written, not run); `assembleDirectDebug`; widget and unlock screen screenshots on an emulator, UZ/RU/TJ, saved under `/mnt/project-files/hsk-ai/emotional-moments/t6/`.

## Follow-up fixes

2026-12-15: full unit suite on this branch (T1–T6 together, head 67f05cdc before the CI test fix and the main merge): 6104 passed, 1133 skipped, 15 failed. All 15 are known: the baseline `test_pwa_course_runtime::test_changed_anchor_preserves_the_working_inline_fallback` and 14 in `tests/test_native_account_rehearsal.py`, which fail the same way on the merge base b5199c29 (Python 3.12 comprehension scoping). Not from this work.

## Blocked

- 2.2: the Android SDK and Gradle dependencies cannot be downloaded in the executor's environment (pending local run).

## What to run locally

1. `cd android && ./gradlew :app:testDirectDebugUnitTest --tests 'com.pomp.hskai.widget.*'`
2. `cd android && ./gradlew :app:assembleDirectDebug`
3. On an emulator, as a learner with a streak: finish a lesson, open the course home and check the unlock screen once (newest look large, unlocked looks in colour, locked in grey, «Davom etish»), then the widget on the home screen. Repeat in RU and TJ. Screenshots to `/mnt/project-files/hsk-ai/emotional-moments/t6/`.
4. Check the three specials on the widget: a new account after its first lesson, a learner back after 8 or more days, and a learner who missed a day with no freeze (before today's lesson).
